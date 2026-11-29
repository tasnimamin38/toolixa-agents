"""Self-evolution layer: skill creation, experiential learning, web learning,
telemetry and inter-agent messaging, injected into every Toolixa agent."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from toolixa_core.autonomous.orchestrator import SIBLINGS
from toolixa_core.autonomous.plugins import PluginManager
from toolixa_core.autonomous.tools import ToolSpec, http_get, strip_html
from toolixa_core.skills.comms import AgentBus

GENESIS_HASH = "0" * 64
SKILL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,39}$")
ALLOWED_IMPORTS = {
    "base64",
    "bisect",
    "collections",
    "csv",
    "dataclasses",
    "datetime",
    "decimal",
    "fractions",
    "functools",
    "hashlib",
    "heapq",
    "itertools",
    "json",
    "math",
    "operator",
    "pathlib",
    "random",
    "re",
    "statistics",
    "string",
    "textwrap",
    "typing",
    "unicodedata",
}
FORBIDDEN_CALLS = {
    "__import__",
    "breakpoint",
    "compile",
    "delattr",
    "eval",
    "exec",
    "getattr",
    "globals",
    "input",
    "locals",
    "open",
    "setattr",
    "vars",
}
SEARCH_URL = "https://html.duckduckgo.com/html/?q="


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def utc_now() -> str:
    """Public UTC timestamp helper for traces and reports."""
    return _now()


def fetch_with_retry(url: str, *, attempts: int = 2) -> str:
    """Fetch a raw page with bounded retries; reuses the sandboxed http_get."""
    last: Exception | None = None
    for attempt in range(max(1, attempts)):
        try:
            return http_get(url, raw=True)
        except Exception as exc:  # noqa: BLE001 - retried, then reported by the caller
            last = exc
            if attempt < max(1, attempts) - 1:
                time.sleep(min(4.0, 0.5 * (2**attempt)))
    raise last if last is not None else RuntimeError("fetch failed")


def token_run_limit() -> int:
    """Optional per-run token ceiling from TOOLIXA_MAX_RUN_TOKENS; 0 disables it."""
    try:
        return max(0, int(os.environ.get("TOOLIXA_MAX_RUN_TOKENS", "0") or 0))
    except ValueError:
        return 0


def format_tokens(count: int) -> str:
    """Human token budget format: 950 tokens, 12.50k tokens, 3.40m tokens."""
    if count >= 1_000_000:
        return f"{count / 1_000_000:.2f}m tokens"
    if count >= 1_000:
        return f"{count / 1_000:.2f}k tokens"
    return f"{count} tokens"


def validate_skill_code(source: str) -> None:
    """AST-level safety gate for agent-created skills. Raises ValueError."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ValueError(f"skill code does not compile: {exc}") from exc
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root not in ALLOWED_IMPORTS:
                    raise ValueError(f"import not allowed in skills: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                raise ValueError("relative imports are not allowed in skills")
            root = (node.module or "").split(".")[0]
            if root not in ALLOWED_IMPORTS:
                raise ValueError(f"import not allowed in skills: {node.module}")
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                name = func.id
            elif isinstance(func, ast.Attribute):
                name = func.attr
            else:
                name = ""
            if name in FORBIDDEN_CALLS:
                raise ValueError(f"call not allowed in skills: {name}()")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                raise ValueError(f"dunder attribute access not allowed in skills: {node.attr}")
        elif isinstance(node, ast.Name):
            if node.id.startswith("__"):
                raise ValueError(f"dunder name not allowed in skills: {node.id}")


class RunTelemetry:
    """Tracks wall-clock runtime, steps, tool calls and token usage of one run."""

    def __init__(self, agent_id: str, workspace: Path) -> None:
        self.agent_id = agent_id
        self._file = Path(workspace) / ".toolixa" / "telemetry" / f"{agent_id}.jsonl"
        self.started = time.monotonic()
        self.run_id = ""
        self.llm_calls = 0
        self.tool_calls = 0
        self.steps = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def estimated_cost_usd(self) -> float:
        """Cost estimate from configurable per-million prices (gpt-4o-mini defaults)."""
        default_input = 0.15
        default_output = 0.60
        try:
            input_price = float(os.environ.get("TOOLIXA_PRICE_INPUT_PER_M", default_input))
        except ValueError:
            input_price = default_input
        try:
            output_price = float(os.environ.get("TOOLIXA_PRICE_OUTPUT_PER_M", default_output))
        except ValueError:
            output_price = default_output
        return self.prompt_tokens / 1_000_000 * input_price + self.completion_tokens / 1_000_000 * output_price

    def observe_llm(self, usage: dict[str, int]) -> None:
        self.llm_calls += 1
        self.prompt_tokens += int(usage.get("prompt_tokens", 0))
        self.completion_tokens += int(usage.get("completion_tokens", 0))

    def report(self) -> dict[str, Any]:
        elapsed = round(time.monotonic() - self.started, 3)
        tps = round(self.total_tokens / elapsed, 1) if elapsed > 0 else 0.0
        return {
            "agent_id": self.agent_id,
            "run_id": self.run_id,
            "runtime_seconds": elapsed,
            "llm_calls": self.llm_calls,
            "tool_calls": self.tool_calls,
            "steps": self.steps,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "total_tokens_human": format_tokens(self.total_tokens),
            "tokens_per_second": tps,
            "estimated_cost_usd": round(self.estimated_cost_usd(), 6),
        }

    def persist(self, request_id: str, status: str) -> dict[str, Any]:
        record = self.report()
        record.update({"request_id": request_id, "status": status, "ts": _now()})
        try:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            with self._file.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            pass
        return record

    def lifetime_totals(self) -> dict[str, Any]:
        runs = 0
        prompt = 0
        completion = 0
        seconds = 0.0
        if self._file.is_file():
            for line in self._file.read_text(encoding="utf-8").splitlines():
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(data, dict):
                    continue
                runs += 1
                prompt += int(data.get("prompt_tokens", 0))
                completion += int(data.get("completion_tokens", 0))
                seconds += float(data.get("runtime_seconds", 0.0))
        total = prompt + completion
        return {
            "runs": runs,
            "lifetime_tokens": total,
            "lifetime_tokens_human": format_tokens(total),
            "lifetime_runtime_seconds": round(seconds, 3),
        }


class SelfLearner:
    """Hermes-style experiential memory: a hash-chained ledger of learned lessons."""

    def __init__(self, agent_id: str, workspace: Path) -> None:
        self.agent_id = agent_id
        self._file = Path(workspace) / ".toolixa" / "learned" / "lessons.jsonl"

    def _entries(self) -> list[dict[str, Any]]:
        if not self._file.is_file():
            return []
        entries: list[dict[str, Any]] = []
        for line in self._file.read_text(encoding="utf-8").splitlines():
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                entries.append(data)
        return entries

    @staticmethod
    def _digest(entry: dict[str, Any]) -> str:
        payload = (
            f"{entry['seq']}|{entry['ts']}|{entry['agent']}|{entry['kind']}"
            f"|{entry['lesson']}|{entry['tags']}|{entry['source']}|{entry['dedup']}|{entry['prev_hash']}"
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def learn(
        self,
        lesson: str,
        *,
        kind: str = "task",
        tags: list[str] | None = None,
        source: str = "",
    ) -> dict[str, Any]:
        text = " ".join(str(lesson).split())
        if not text:
            raise ValueError("lesson must not be empty")
        entries = self._entries()
        dedup = hashlib.sha256(" ".join(text.lower().split()).encode("utf-8")).hexdigest()
        for existing in entries:
            if existing.get("dedup") == dedup:
                duplicate = dict(existing)
                duplicate["duplicate"] = True
                return duplicate
        prev_hash = str(entries[-1]["hash"]) if entries else GENESIS_HASH
        seq = int(entries[-1]["seq"]) + 1 if entries else 1
        entry: dict[str, Any] = {
            "seq": seq,
            "ts": _now(),
            "agent": self.agent_id,
            "kind": kind,
            "lesson": text[:2000],
            "tags": sorted(set(tags or []))[:8],
            "source": source[:300],
            "dedup": dedup,
            "prev_hash": prev_hash,
        }
        entry["hash"] = self._digest(entry)
        self._file.parent.mkdir(parents=True, exist_ok=True)
        with self._file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def learn_from_task(
        self,
        *,
        goal: str,
        answer: str,
        plan: list[str],
        tool_names: list[str],
        elapsed_seconds: float,
        status: str,
    ) -> dict[str, Any]:
        goal_clean = " ".join(str(goal).split())[:160]
        tools_used = ", ".join(dict.fromkeys(tool_names)) if tool_names else "direct reasoning"
        approach = "; ".join(str(step).strip() for step in plan[:3] if str(step).strip())
        if approach:
            lesson = (
                f"For goals like '{goal_clean}', the working approach was: {approach}. "
                f"Tools used: {tools_used}. Completed in {float(elapsed_seconds):.2f}s ({status})."
            )
        else:
            snippet = " ".join(str(answer).split())[:200] or "no output captured"
            lesson = (
                f"For goals like '{goal_clean}', the produced answer was: {snippet} "
                f"Tools used: {tools_used}. Completed in {float(elapsed_seconds):.2f}s ({status})."
            )
        words = [word.lower() for word in re.findall(r"[a-zA-Z]{4,}", goal_clean)]
        return self.learn(lesson, kind="task", tags=words[:5], source="self")

    def learn_from_source(
        self,
        *,
        title: str,
        text: str,
        url: str,
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        body = " ".join(strip_html(str(text)).split())
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if 40 <= len(s.strip()) <= 240]
        keywords = ("how", "because", "step", "use", "avoid", "best", "should", "must", "learn")
        ranked = sorted(sentences, key=lambda s: sum(k in s.lower() for k in keywords), reverse=True)
        picked = ranked[:4] or sentences[:2] or [body[:240]]
        lesson = f"Learned from '{title or url}': " + " ".join(picked)
        title_words = [word.lower() for word in re.findall(r"[a-zA-Z]{4,}", title or url)]
        merged = sorted(set((tags or []) + title_words))[:8]
        return self.learn(lesson[:2000], kind="web", tags=merged, source=str(url))

    def recall(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        words = [word.lower() for word in str(query).split() if len(word) > 2]
        scored: list[tuple[int, int, dict[str, Any]]] = []
        for entry in self._entries():
            content = str(entry.get("lesson", "")).lower()
            score = sum(1 for word in words if word in content)
            if score:
                scored.append((score, int(entry.get("seq", 0)), entry))
        scored.sort(key=lambda item: (-item[0], -item[1]))
        return [entry for _, _, entry in scored[: max(1, limit)]]

    def evolution_status(self, skills_created: int = 0) -> dict[str, Any]:
        entries = self._entries()
        by_kind: dict[str, int] = {}
        for entry in entries:
            kind = str(entry.get("kind", "task"))
            by_kind[kind] = by_kind.get(kind, 0) + 1
        lessons = len(entries)
        level = 1 + int((lessons + 5 * max(0, skills_created)) ** 0.5)
        return {
            "agent_id": self.agent_id,
            "lessons": lessons,
            "skills_created": max(0, skills_created),
            "evolution_level": level,
            "by_kind": by_kind,
        }

    def verify_chain(self) -> dict[str, Any]:
        entries = self._entries()
        expected_prev = GENESIS_HASH
        for entry in entries:
            if entry.get("prev_hash") != expected_prev or self._digest(entry) != entry.get("hash"):
                return {"valid": False, "broken_at_seq": entry.get("seq")}
            expected_prev = str(entry.get("hash"))
        return {"valid": True, "entries": len(entries)}


class SkillCreator:
    """Lets an agent write, validate, install and run its own new skills."""

    def __init__(self, agent_id: str, workspace: Path) -> None:
        self.agent_id = agent_id
        self._dir = Path(workspace) / ".toolixa" / "skills"
        self._loaded: dict[str, Any] = {}

    def _skill_path(self, name: str) -> Path:
        if not SKILL_NAME_RE.match(name):
            raise ValueError("skill name must be snake_case, 3-40 chars")
        return self._dir / f"{name}.py"

    def create(self, name: str, description: str, code: str) -> dict[str, Any]:
        path = self._skill_path(name)
        if not str(description).strip():
            raise ValueError("description must not be empty")
        source = str(code)
        if not source.strip():
            raise ValueError("code must not be empty")
        validate_skill_code(source)
        if path.is_file() or self._meta_path(name).is_file():
            raise ValueError(f"skill already installed: {name}; use skill_update")
        meta = {
            "name": name,
            "description": str(description).strip()[:300],
            "author": self.agent_id,
            "version": 1,
            "created_at": _now(),
            "updated_at": _now(),
            "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "lines": len(source.splitlines()),
            "history": [],
        }
        self._dir.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        self._meta_path(name).write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._loaded.pop(name, None)
        return {"installed": name, "path": str(path), "description": meta["description"], "author": self.agent_id}

    def update(self, name: str, code: str, changelog: str = "") -> dict[str, Any]:
        path = self._skill_path(name)
        old_meta = self._read_meta(name)
        if not path.is_file() or not old_meta:
            raise ValueError(f"skill not installed: {name}; use skill_create first")
        source = str(code)
        if not source.strip():
            raise ValueError("code must not be empty")
        validate_skill_code(source)
        version = int(old_meta.get("version", 1))
        history = list(old_meta.get("history", []))
        archive_dir = self._dir / "history"
        archive_dir.mkdir(parents=True, exist_ok=True)
        old_source = path.read_text(encoding="utf-8")
        archive = archive_dir / f"{name}.v{version}.py"
        archive.write_text(old_source, encoding="utf-8")
        history.append(
            {
                "version": version,
                "archived_at": _now(),
                "sha256": hashlib.sha256(old_source.encode("utf-8")).hexdigest(),
                "archive": str(archive),
                "changelog": str(changelog).strip()[:300],
            }
        )
        path.write_text(source, encoding="utf-8")
        meta = dict(old_meta)
        meta.update(
            {
                "version": version + 1,
                "updated_at": _now(),
                "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
                "lines": len(source.splitlines()),
                "history": history,
            }
        )
        self._meta_path(name).write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._loaded.pop(name, None)
        return {"updated": name, "version": meta["version"], "archived_versions": len(history)}

    def history(self, name: str) -> list[dict[str, Any]]:
        meta = self._read_meta(name)
        if not meta:
            raise ValueError(f"skill not installed: {name}")
        return list(meta.get("history", []))

    def export(self, name: str) -> dict[str, Any]:
        meta = self._read_meta(name)
        path = self._skill_path(name)
        if not path.is_file() or not meta:
            raise ValueError(f"skill not installed: {name}")
        return {"skill": meta, "code": path.read_text(encoding="utf-8")}

    def import_bundle(self, bundle: dict[str, Any]) -> dict[str, Any]:
        meta = bundle.get("skill") if isinstance(bundle, dict) else None
        code = bundle.get("code") if isinstance(bundle, dict) else None
        if not isinstance(meta, dict) or not isinstance(code, str):
            raise ValueError("bundle must contain 'skill' metadata and 'code'")
        return self.create(str(meta.get("name", "")), str(meta.get("description", "")), code)

    def _meta_path(self, name: str) -> Path:
        if not SKILL_NAME_RE.match(name):
            raise ValueError("skill name must be snake_case, 3-40 chars")
        return self._dir / f"{name}.json"

    def _read_meta(self, name: str) -> dict[str, Any]:
        path = self._meta_path(name)
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def list(self) -> list[dict[str, Any]]:
        if not self._dir.is_dir():
            return []
        metas = [self._read_meta(path.stem) for path in sorted(self._dir.glob("*.json"))]
        return [meta for meta in metas if meta]

    def load(self, name: str) -> Any:
        if name in self._loaded:
            return self._loaded[name]
        path = self._skill_path(name)
        if not path.is_file():
            raise ValueError(f"skill not installed: {name}")
        spec = importlib.util.spec_from_file_location(f"toolixa_dynamic_skill_{name}", path)
        if spec is None or spec.loader is None:
            raise ValueError(f"skill cannot be loaded: {name}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self._loaded[name] = module
        return module

    def call(self, name: str, function: str, call_args: dict[str, Any]) -> Any:
        module = self.load(name)
        target = getattr(module, str(function), None)
        if not callable(target):
            raise ValueError(f"skill '{name}' has no callable '{function}'")
        return target(**dict(call_args or {}))


class WebCache:
    """Tiny TTL cache for fetched web pages, stored under .toolixa/cache/web."""

    def __init__(self, workspace: Path, ttl_seconds: int = 3600) -> None:
        self._dir = Path(workspace) / ".toolixa" / "cache" / "web"
        self._ttl = max(0, int(ttl_seconds))

    def _path(self, url: str) -> Path:
        return self._dir / (hashlib.sha256(url.encode("utf-8")).hexdigest() + ".json")

    def get(self, url: str) -> str | None:
        path = self._path(url)
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None
        if self._ttl <= 0 or (time.time() - float(data.get("ts", 0))) > self._ttl:
            return None
        return str(data.get("text", "")) or None

    def put(self, url: str, text: str) -> None:
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            self._path(url).write_text(
                json.dumps({"url": url, "ts": time.time(), "text": str(text)[:200_000]}, ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError:
            pass


class WebLearner:
    """Learns from the open web: fetches pages or search results and distils lessons."""

    def __init__(self, learner: SelfLearner, workspace: Path | None = None, ttl_seconds: int = 3600) -> None:
        self._learner = learner
        self._cache = WebCache(workspace, ttl_seconds=ttl_seconds) if workspace is not None else None

    def learn_from_source(self, *, title: str, text: str, url: str) -> dict[str, Any]:
        return self._learner.learn_from_source(title=title, text=text, url=url)

    def learn_from_url(self, url: str) -> dict[str, Any]:
        raw = self._cache.get(url) if self._cache is not None else None
        if raw is None:
            raw = fetch_with_retry(url)
            if self._cache is not None:
                self._cache.put(url, raw)
        match = re.search(r"<title[^>]*>([^<]{1,200})</title>", raw, re.IGNORECASE)
        title = strip_html(match.group(1)).strip() if match else url
        return self._learner.learn_from_source(title=title, text=raw, url=url)

    def learn_from_search(self, query: str, limit: int = 2) -> dict[str, Any]:
        page = http_get(SEARCH_URL + quote_plus(query), raw=True)
        pairs = re.findall(r"""href=["']([^"'#]+)["'][^>]*>([^<]{1,200})""", page)
        learned: list[dict[str, Any]] = []
        for href, title in pairs[: max(1, limit)]:
            if not href.startswith("http"):
                continue
            try:
                learned.append(self.learn_from_url(href))
            except Exception as exc:  # noqa: BLE001 - one bad result must not stop learning
                learned.append({"url": href, "title": title, "error": str(exc)[:200]})
        if not learned:
            return {"query": query, "learned": [], "note": "no reachable results parsed"}
        return {"query": query, "learned": learned}


def persist_trace(workspace: Path, agent_id: str, request_id: str, payload: dict[str, Any]) -> str:
    """Persist a structured run trace under .toolixa/traces/<agent_id>/<request_id>.json."""
    directory = Path(workspace) / ".toolixa" / "traces" / agent_id
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{request_id}.json"
    body = dict(payload)
    body.update({"agent_id": agent_id, "request_id": request_id, "ts": _now()})
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(path)


def evolution_tools(agent: Any) -> list[ToolSpec]:
    """Build the self-evolution toolset injected into every Toolixa agent."""

    def guarded(handler: Any) -> Any:
        def wrapper(args: dict[str, Any]) -> str:
            try:
                return handler(args)
            except Exception as exc:  # noqa: BLE001 - surfaced to the model, not raised
                return f"error: {exc}"

        return wrapper

    def skill_create(args: dict[str, Any]) -> str:
        result = agent.skills.create(
            str(args.get("name", "")),
            str(args.get("description", "")),
            str(args.get("code", "")),
        )
        return json.dumps(result, ensure_ascii=False, indent=2)

    def skill_list(args: dict[str, Any]) -> str:
        return json.dumps({"skills": agent.skills.list()}, ensure_ascii=False, indent=2)

    def skill_run(args: dict[str, Any]) -> str:
        call_args = args.get("args")
        if not isinstance(call_args, dict):
            call_args = {}
        result = agent.skills.call(str(args.get("name", "")), str(args.get("function", "") or "run"), call_args)
        return json.dumps({"result": result}, ensure_ascii=False, indent=2, default=str)

    def skill_update(args: dict[str, Any]) -> str:
        result = agent.skills.update(
            str(args.get("name", "")),
            str(args.get("code", "")),
            str(args.get("changelog", "")),
        )
        return json.dumps(result, ensure_ascii=False, indent=2)

    def skill_history(args: dict[str, Any]) -> str:
        versions = agent.skills.history(str(args.get("name", "")))
        return json.dumps({"versions": versions}, ensure_ascii=False, indent=2)

    def skill_export(args: dict[str, Any]) -> str:
        bundle = agent.skills.export(str(args.get("name", "")))
        return json.dumps(bundle, ensure_ascii=False, indent=2)

    def skill_import(args: dict[str, Any]) -> str:
        bundle = args.get("bundle")
        if isinstance(bundle, str):
            bundle = json.loads(str(bundle))
        result = agent.skills.import_bundle(bundle if isinstance(bundle, dict) else {})
        return json.dumps(result, ensure_ascii=False, indent=2)

    def lesson_save(args: dict[str, Any]) -> str:
        tags = args.get("tags") or []
        if isinstance(tags, str):
            tags = [tag.strip() for tag in tags.split(",") if tag.strip()]
        entry = agent.learner.learn(
            str(args.get("lesson", "")),
            kind=str(args.get("kind", "manual")),
            tags=[str(tag) for tag in tags],
            source=str(args.get("source", "agent")),
        )
        return json.dumps(entry, ensure_ascii=False, indent=2)

    def lesson_recall(args: dict[str, Any]) -> str:
        try:
            limit = int(args.get("limit", 5) or 5)
        except (TypeError, ValueError):
            limit = 5
        hits = agent.learner.recall(str(args.get("query", "")), limit=limit)
        return json.dumps({"hits": hits}, ensure_ascii=False, indent=2)

    def evolution_status(args: dict[str, Any]) -> str:
        status = agent.learner.evolution_status(len(agent.skills.list()))
        return json.dumps(status, ensure_ascii=False, indent=2)

    def web_learn(args: dict[str, Any]) -> str:
        url = str(args.get("url", "")).strip()
        if not url.startswith(("http://", "https://")):
            return "error: provide an absolute http(s) url"
        entry = agent.web_learner.learn_from_url(url)
        return json.dumps(entry, ensure_ascii=False, indent=2)

    def learn_from_web(args: dict[str, Any]) -> str:
        query = str(args.get("query", "")).strip()
        if not query:
            return "error: empty query"
        result = agent.web_learner.learn_from_search(query, limit=2)
        return json.dumps(result, ensure_ascii=False, indent=2)

    def bus_send(args: dict[str, Any]) -> str:
        entry = AgentBus(agent.workspace).broadcast(
            agent.agent_id, str(args.get("kind", "note")), str(args.get("message", ""))
        )
        return json.dumps(entry, ensure_ascii=False, indent=2)

    def bus_inbox(args: dict[str, Any]) -> str:
        try:
            limit = int(args.get("limit", 10) or 10)
        except (TypeError, ValueError):
            limit = 10
        entries = AgentBus(agent.workspace).read(query=str(args.get("query", "")), limit=limit)
        return json.dumps({"messages": entries}, ensure_ascii=False, indent=2)

    def plugin_install(args: dict[str, Any]) -> str:
        result = agent.plugins.install(
            str(args.get("name", "")),
            str(args.get("description", "")),
            str(args.get("code", "")),
            str(args.get("version", "1.0.0")),
        )
        return json.dumps(result, ensure_ascii=False, indent=2)

    def plugin_list(args: dict[str, Any]) -> str:
        listing = agent.plugins.list()
        return json.dumps({"plugins": listing, "load_errors": agent.plugins.errors}, ensure_ascii=False, indent=2)

    def plugin_remove(args: dict[str, Any]) -> str:
        result = agent.plugins.remove(str(args.get("name", "")))
        return json.dumps(result, ensure_ascii=False, indent=2)

    def peer_list(args: dict[str, Any]) -> str:
        peers = [
            {"agent_id": peer, "directory": directory}
            for peer, directory in sorted(SIBLINGS.items())
        ]
        return json.dumps({"peers": peers}, ensure_ascii=False, indent=2)

    def telemetry_report(args: dict[str, Any]) -> str:
        current = agent.telemetry.report() if agent.telemetry is not None else {"note": "no run started yet"}
        current["lifetime"] = RunTelemetry(agent.agent_id, agent.workspace).lifetime_totals()
        return json.dumps(current, ensure_ascii=False, indent=2)

    return [
        ToolSpec(
            "skill_create",
            "Write, validate and install a new reusable Python skill module.",
            {"name": "snake_case skill name", "description": "what the skill does", "code": "full python module source"},
            guarded(skill_create),
        ),
        ToolSpec(
            "skill_list",
            "List every skill installed by you or other agents in this workspace.",
            {},
            guarded(skill_list),
        ),
        ToolSpec(
            "skill_run",
            "Run a function of an installed skill with JSON arguments.",
            {"name": "skill name", "function": "function name (default: run)", "args": "arguments object"},
            guarded(skill_run),
        ),
        ToolSpec(
            "skill_update",
            "Replace the code of an installed skill; the old version is archived.",
            {"name": "skill name", "code": "new full python module source", "changelog": "what changed"},
            guarded(skill_update),
        ),
        ToolSpec(
            "skill_history",
            "Show the version history of an installed skill.",
            {"name": "skill name"},
            guarded(skill_history),
        ),
        ToolSpec(
            "skill_export",
            "Export an installed skill as a portable bundle (metadata plus code).",
            {"name": "skill name"},
            guarded(skill_export),
        ),
        ToolSpec(
            "skill_import",
            "Install a skill bundle exported by any agent or workspace.",
            {"bundle": "bundle object or JSON string with 'skill' and 'code'"},
            guarded(skill_import),
        ),
        ToolSpec(
            "lesson_save",
            "Save a durable lesson you learned, with optional comma-separated tags.",
            {"lesson": "what you learned", "tags": "optional tags", "source": "where it came from"},
            guarded(lesson_save),
        ),
        ToolSpec(
            "lesson_recall",
            "Recall past lessons relevant to a query before starting similar work.",
            {"query": "topic keywords", "limit": "max hits (default 5)"},
            guarded(lesson_recall),
        ),
        ToolSpec(
            "evolution_status",
            "Show your lessons, created skills and current evolution level.",
            {},
            guarded(evolution_status),
        ),
        ToolSpec(
            "web_learn",
            "Fetch one web page and turn its content into a durable lesson.",
            {"url": "absolute http(s) url"},
            guarded(web_learn),
        ),
        ToolSpec(
            "learn_from_web",
            "Search the open web and distil the top results into lessons.",
            {"query": "search keywords"},
            guarded(learn_from_web),
        ),
        ToolSpec(
            "bus_send",
            "Broadcast a message or learned fact to all other agents.",
            {"message": "content to share", "kind": "entry kind (default note)"},
            guarded(bus_send),
        ),
        ToolSpec(
            "bus_inbox",
            "Read recent messages other agents broadcast to the bus.",
            {"query": "optional filter keywords", "limit": "max messages (default 10)"},
            guarded(bus_inbox),
        ),
        ToolSpec(
            "plugin_install",
            "Install a connector plugin that registers new tools for every agent.",
            {"name": "snake_case plugin name", "description": "what it connects", "code": "module source defining register()"},
            guarded(plugin_install),
        ),
        ToolSpec(
            "plugin_list",
            "List installed connector plugins and any load errors.",
            {},
            guarded(plugin_list),
        ),
        ToolSpec(
            "plugin_remove",
            "Remove an installed connector plugin.",
            {"name": "plugin name"},
            guarded(plugin_remove),
        ),
        ToolSpec(
            "peer_list",
            "List every other agent in the fleet you can message or delegate to.",
            {},
            guarded(peer_list),
        ),
        ToolSpec(
            "telemetry_report",
            "Report runtime seconds and token usage for this run and lifetime.",
            {},
            guarded(telemetry_report),
        ),
    ]
