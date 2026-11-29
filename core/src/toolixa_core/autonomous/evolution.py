"""Self-evolution layer: skill creation, experiential learning, web learning,
telemetry and inter-agent messaging, injected into every Toolixa agent."""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from toolixa_core.autonomous.tools import ToolSpec, http_get, strip_html
from toolixa_core.skills.comms import AgentBus

GENESIS_HASH = "0" * 64
MAX_SKILL_SOURCE_BYTES = 64 * 1024
SKILL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,39}$")
BLOCKED_SNIPPETS = (
    "subprocess",
    "ctypes",
    "socket",
    "__import__",
    "os.system",
    "shutil.rmtree",
    "eval(",
    "exec(",
)
SEARCH_URL = "https://html.duckduckgo.com/html/?q="


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def format_tokens(count: int) -> str:
    """Human token budget format: 950 tokens, 12.50k tokens, 3.40m tokens."""
    if count >= 1_000_000:
        return f"{count / 1_000_000:.2f}m tokens"
    if count >= 1_000:
        return f"{count / 1_000:.2f}k tokens"
    return f"{count} tokens"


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
        expected_prev = GENESIS_HASH
        for line_number, line in enumerate(self._file.read_text(encoding="utf-8").splitlines(), start=1):
            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"corrupt lesson ledger JSON at line {line_number}") from exc
            if not isinstance(data, dict):
                raise ValueError(f"invalid lesson ledger record at line {line_number}")
            try:
                expected_seq = len(entries) + 1
                valid = (
                    type(data.get("seq")) is int
                    and data["seq"] == expected_seq
                    and data.get("prev_hash") == expected_prev
                    and data.get("hash") == self._digest(data)
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"invalid lesson ledger integrity at line {line_number}") from exc
            if not valid:
                raise ValueError(f"lesson ledger integrity failure at line {line_number}")
            entries.append(data)
            expected_prev = str(data["hash"])
        return entries

    @staticmethod
    def _digest(entry: dict[str, Any]) -> str:
        payload = (
            f"{entry['seq']}|{entry['ts']}|{entry['agent']}|{entry['kind']}"
            f"|{entry['lesson']}|{entry['tags']}|{entry['source']}|{entry['prev_hash']}"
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
        if len(source.encode("utf-8")) > MAX_SKILL_SOURCE_BYTES:
            raise ValueError("skill source exceeds the 64 KiB limit")
        lowered = source.lower()
        for snippet in BLOCKED_SNIPPETS:
            if snippet in lowered:
                raise ValueError(f"blocked construct in skill code: {snippet}")
        try:
            compile(source, name, "exec")
        except SyntaxError as exc:
            raise ValueError(f"skill code does not compile: {exc}") from exc
        self._dir.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        existed = self._meta_path(name).is_file()
        meta = {
            "name": name,
            "description": str(description).strip()[:300],
            "author": self.agent_id,
            "created_at": _now() if not existed else self._read_meta(name).get("created_at", _now()),
            "updated_at": _now(),
            "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "lines": len(source.splitlines()),
        }
        self._meta_path(name).write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._loaded.pop(name, None)
        return {"installed": name, "path": str(path), "description": meta["description"], "author": self.agent_id}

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
        """Fail closed: Python skills remain inert until isolated execution exists."""
        self._skill_path(name)
        raise RuntimeError(
            "skill execution is disabled until an isolated sandbox is available"
        )

    def call(self, name: str, function: str, call_args: dict[str, Any]) -> Any:
        """Never execute agent-authored Python in the agent process."""
        self._skill_path(name)
        raise RuntimeError(
            "skill execution is disabled until an isolated sandbox is available"
        )


class WebLearner:
    """Learns from the open web: fetches pages or search results and distils lessons."""

    def __init__(self, learner: SelfLearner) -> None:
        self._learner = learner

    def learn_from_source(self, *, title: str, text: str, url: str) -> dict[str, Any]:
        return self._learner.learn_from_source(title=title, text=text, url=url)

    def learn_from_url(self, url: str) -> dict[str, Any]:
        raw = http_get(url, raw=True)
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
            "telemetry_report",
            "Report runtime seconds and token usage for this run and lifetime.",
            {},
            guarded(telemetry_report),
        ),
    ]
