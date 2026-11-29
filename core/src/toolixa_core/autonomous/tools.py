"""Sandboxed tool registry and built-in tools for autonomous agents."""

from __future__ import annotations

import csv
import html as html_module
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote_plus, urlparse

MAX_WEB_CHARS = 20_000
MAX_READ_CHARS = 100_000
FETCH_TIMEOUT = 15.0

TEXT_SUFFIXES = {
    ".md", ".txt", ".py", ".js", ".ts", ".json", ".toml",
    ".yaml", ".yml", ".csv", ".env", ".cfg", ".ini",
}

SECRET_ASSIGNMENT = re.compile(
    r"""(?i)\b(api[_-]?key|access[_-]?token|secret|password)\b\s*[:=]\s*['"]?([A-Za-z0-9_./+=-]{16,})"""
)
PRIVATE_KEY = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")
RISKY_EVAL = re.compile(r"\b(?:eval|exec)\s*\(")
SHELL_TRUE = re.compile(r"\bshell\s*=\s*True\b")
TAG_RE = re.compile(r"<[^>]+>")


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """A named tool the agent may call, with a plain-Python handler."""

    name: str
    description: str
    parameters: dict[str, str]
    handler: Callable[[dict[str, Any]], str]

    def signature(self) -> str:
        params = ", ".join(self.parameters) if self.parameters else ""
        return f"{self.name}({params}) - {self.description}"


class ToolRegistry:
    """Named tool collection with duplicate detection."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def add(self, tool: ToolSpec) -> None:
        if tool.name in self._tools:
            raise ValueError(f"duplicate tool: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def signatures(self) -> list[str]:
        return [tool.signature() for tool in self._tools.values()]


def safe_path(workspace: Path, relative: str) -> Path:
    """Resolve a workspace-relative path and refuse directory traversal."""
    if not relative:
        return workspace.resolve()
    candidate = (workspace / relative).resolve()
    if not candidate.is_relative_to(workspace.resolve()):
        raise ValueError("path escapes the workspace sandbox")
    return candidate


def strip_html(text: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.S | re.I)
    return html_module.unescape(TAG_RE.sub(" ", text))


def http_get(url: str, *, max_chars: int = MAX_WEB_CHARS, raw: bool = False) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("only absolute http(s) URLs are allowed")
    request = urllib.request.Request(
        url, headers={"User-Agent": "ToolixaAgents/0.2 (+local)"}, method="GET"
    )
    with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        body = response.read(max_chars * 4).decode(charset, errors="replace")
    content_type = response.headers.get("Content-Type", "")
    if not raw and "html" in content_type:
        body = strip_html(body)
    return body[:max_chars]


def workspace_list_tool(workspace: Path) -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        root = safe_path(workspace, str(args.get("path", ".")))
        if not root.is_dir():
            return f"error: not a directory: {root.name}"
        entries = []
        for child in sorted(root.iterdir())[:200]:
            kind = "dir" if child.is_dir() else "file"
            entries.append(f"{kind} {child.name}")
        return "\n".join(entries) or "(empty)"

    return ToolSpec(
        "workspace_list",
        "List files in a workspace directory.",
        {"path": "relative directory path"},
        handler,
    )


def workspace_read_tool(workspace: Path) -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        target = safe_path(workspace, str(args.get("path", "")))
        if not target.is_file():
            return f"error: not a file: {target.name}"
        return target.read_text(encoding="utf-8", errors="replace")[:MAX_READ_CHARS]

    return ToolSpec(
        "workspace_read",
        "Read a text file inside the workspace.",
        {"path": "relative file path"},
        handler,
    )


def workspace_write_tool(workspace: Path) -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        target = safe_path(workspace, str(args.get("path", "")))
        if not target.name or target.is_dir():
            return "error: invalid file path"
        content = str(args.get("content", ""))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"wrote {len(content)} chars to {target.name}"

    return ToolSpec(
        "workspace_write",
        "Create or overwrite one text file inside the workspace.",
        {"path": "relative file path", "content": "file content"},
        handler,
    )


def python_syntax_tool(workspace: Path) -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        target = safe_path(workspace, str(args.get("path", "")))
        if not target.is_file():
            return f"error: not a file: {target.name}"
        try:
            compile(target.read_text(encoding="utf-8", errors="replace"), str(target), "exec")
        except SyntaxError as exc:
            return f"syntax error at line {exc.lineno}: {exc.msg}"
        return "syntax OK"

    return ToolSpec(
        "python_syntax_check",
        "Check one Python file for syntax errors.",
        {"path": "relative file path"},
        handler,
    )


def secret_scan_tool(workspace: Path) -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        root = safe_path(workspace, str(args.get("path", ".")))
        candidates = [root] if root.is_file() else sorted(root.rglob("*"))
        findings: list[str] = []
        for path in candidates[:300]:
            if path.suffix not in TEXT_SUFFIXES:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for number, line in enumerate(text.splitlines(), start=1):
                if SECRET_ASSIGNMENT.search(line) or PRIVATE_KEY.search(line):
                    findings.append(f"{path.relative_to(workspace)}:{number} (secret)")
                if RISKY_EVAL.search(line) or SHELL_TRUE.search(line):
                    findings.append(f"{path.relative_to(workspace)}:{number} (risky pattern)")
        return "\n".join(findings) or "no secrets or risky patterns found"

    return ToolSpec(
        "secret_scan",
        "Passively scan files for hardcoded secrets and risky patterns (values are never printed).",
        {"path": "relative path"},
        handler,
    )


def csv_profile_tool(workspace: Path) -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        target = safe_path(workspace, str(args.get("path", "")))
        if not target.is_file():
            return f"error: not a file: {target.name}"
        with target.open(newline="", encoding="utf-8", errors="replace") as handle:
            reader = csv.reader(handle)
            rows = [row for _, row in zip(range(200), reader)]
        if not rows:
            return "empty csv"
        header = rows[0]
        numeric: dict[int, list[float]] = {}
        for row in rows[1:]:
            for index, cell in enumerate(row):
                try:
                    numeric.setdefault(index, []).append(float(cell))
                except ValueError:
                    continue
        lines = [f"rows(sampled)={len(rows) - 1}", "columns=" + ", ".join(header)]
        for index, values in numeric.items():
            if values:
                name = header[index] if index < len(header) else f"col{index}"
                lines.append(
                    f"{name}: n={len(values)} min={min(values):.4g} "
                    f"max={max(values):.4g} mean={sum(values) / len(values):.4g}"
                )
        return "\n".join(lines)

    return ToolSpec(
        "csv_profile",
        "Profile a CSV file: columns and basic numeric stats (first 200 rows).",
        {"path": "relative csv path"},
        handler,
    )


def web_fetch_tool() -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        try:
            return http_get(str(args.get("url", "")))
        except Exception as exc:  # noqa: BLE001 - reported to the model, not raised
            return f"error: {exc}"

    return ToolSpec(
        "web_fetch",
        "Fetch a web page (http/https) and return readable text.",
        {"url": "absolute URL"},
        handler,
    )


def web_search_tool() -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        query = str(args.get("query", "")).strip()
        if not query:
            return "error: empty query"
        url = "https://html.duckduckgo.com/html/?q=" + quote_plus(query)
        try:
            page = http_get(url)
        except Exception as exc:  # noqa: BLE001 - reported to the model, not raised
            return f"error: search unavailable: {exc}"
        links = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page, flags=re.S)
        results = [f"- {strip_html(title).strip()}: {href}" for href, title in links[:8]]
        return "\n".join(results) or "no results parsed (the search endpoint may be blocking automated access)"

    return ToolSpec(
        "web_search",
        "Web search via the DuckDuckGo HTML endpoint; returns result titles and URLs.",
        {"query": "search query"},
        handler,
    )


def memory_search_tool(memory: Any) -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        hits = memory.recall(str(args.get("query", "")))
        return "\n---\n".join(hits) or "no memory hits"

    return ToolSpec(
        "memory_search",
        "Search this agent's own past session memory for relevant context.",
        {"query": "text to recall"},
        handler,
    )


def extract_links_tool() -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        text = str(args.get("text", ""))
        if not text and args.get("url"):
            try:
                text = http_get(str(args["url"]), raw=True)
            except Exception as exc:  # noqa: BLE001 - reported to the model, not raised
                return f"error: {exc}"
        links = re.findall(r'href=["\']([^"'#]+)["\']', text)
        return "\n".join(dict.fromkeys(links)) or "no links found"

    return ToolSpec(
        "extract_links",
        "Extract http(s) links from raw HTML text or a fetched page.",
        {"text": "raw text", "url": "optional URL to fetch"},
        handler,
    )


def builtin_tools(workspace: Path) -> list[ToolSpec]:
    """Default toolset: workspace inspection plus web access."""
    return [
        workspace_list_tool(workspace),
        workspace_read_tool(workspace),
        web_fetch_tool(),
        web_search_tool(),
    ]
