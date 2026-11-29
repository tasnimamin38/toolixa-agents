"""Sandboxed tool registry and built-in tools for autonomous agents."""

from __future__ import annotations

import csv
import html as html_module
import ipaddress
import os
import re
import socket
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlparse

from toolixa_core.skills.automation import AutomationUnavailable, desktop_controller
from toolixa_core.skills.coding import lint_code
from toolixa_core.skills.comms import AgentBus
from toolixa_core.skills.marketing import seo_score, virality_score
from toolixa_core.skills.psychology import hook_analysis
from toolixa_core.skills.publish import PublishUnavailable, publish_facebook, schedule_post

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

_LANG_ALIASES = {
    "py": "python", "python": "python",
    "json": "json",
    "js": "javascript", "javascript": "javascript",
    "ts": "typescript", "typescript": "typescript",
    "html": "html",
}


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


def _agent_id() -> str:
    return os.environ.get("TOOLIXA_AGENT_ID") or "unknown"


def strip_html(text: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.S | re.I)
    return html_module.unescape(TAG_RE.sub(" ", text))


def _validate_public_http_url(url: str) -> None:
    """Reject malformed URLs, non-standard ports and any non-public DNS result."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("only absolute http(s) URLs are allowed")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URL credentials are not allowed")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("invalid URL port") from exc
    if port not in {80, 443}:
        raise ValueError("only public HTTP/HTTPS ports 80 and 443 are allowed")

    host = parsed.hostname.rstrip(".")
    try:
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError("URL host could not be resolved safely") from exc
    if not records:
        raise ValueError("URL host has no address records")
    for record in records:
        address_text = str(record[4][0]).split("%", 1)[0]
        try:
            address = ipaddress.ip_address(address_text)
        except ValueError as exc:
            raise ValueError("URL host returned an invalid IP address") from exc
        if not address.is_global:
            raise ValueError("URL host must resolve only to public IP addresses")


class _PublicOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Revalidate each redirect target to prevent redirects into private networks."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_public_http_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_get(url: str, *, max_chars: int = MAX_WEB_CHARS, raw: bool = False) -> str:
    _validate_public_http_url(url)
    request = urllib.request.Request(
        url, headers={"User-Agent": "ToolixaAgents/0.2 (+local)"}, method="GET"
    )
    opener = urllib.request.build_opener(_PublicOnlyRedirectHandler())
    with opener.open(request, timeout=FETCH_TIMEOUT) as response:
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
        report = lint_code(target.read_text(encoding="utf-8", errors="replace"), "python")
        return "syntax OK" if report["ok"] else "; ".join(str(issue) for issue in report["issues"])

    return ToolSpec(
        "python_syntax_check",
        "Check one Python file for syntax errors.",
        {"path": "relative file path"},
        handler,
    )


def lint_code_tool(workspace: Path) -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        target = safe_path(workspace, str(args.get("path", "")))
        language = _LANG_ALIASES.get(str(args.get("language", "")).lower(), target.suffix.lstrip(".").lower())
        report = lint_code(target.read_text(encoding="utf-8", errors="replace"), language)
        return "lint OK" if report["ok"] else "\n".join(str(issue) for issue in report["issues"])

    return ToolSpec(
        "lint_code_file",
        "Offline sanity-lint of a code file (python, json, js/ts, html).",
        {"path": "relative file path", "language": "language hint"},
        handler,
    )


def lint_code_text_tool() -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        report = lint_code(str(args.get("code", "")), str(args.get("language", "python")))
        return "lint OK" if report["ok"] else "\n".join(str(issue) for issue in report["issues"])

    return ToolSpec(
        "lint_code_text",
        "Offline sanity-lint of a code snippet before writing it anywhere.",
        {"code": "code text", "language": "python/json/javascript/typescript/html"},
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
            rows = [row for _, row in zip(range(200), reader, strict=False)]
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
            text = http_get(url)
        except Exception as exc:  # noqa: BLE001 - reported to the model, not raised
            return f"error: search unavailable: {exc}"
        pairs = re.findall(r"""href=["']([^"'#]+)["'][^>]*>([^<]{1,200})""", text)
        results = [f"- {strip_html(title).strip()}: {href}" for href, title in pairs[:8]]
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
        links = re.findall(r"""href=["']([^"'#]+)["']""", text)
        return "\n".join(dict.fromkeys(links)) or "no links found"

    return ToolSpec(
        "extract_links",
        "Extract http(s) links from raw HTML text or a fetched page.",
        {"text": "raw text", "url": "optional URL to fetch"},
        handler,
    )


def broadcast_tool(workspace: Path) -> ToolSpec:
    bus = AgentBus(workspace)

    def handler(args: dict[str, Any]) -> str:
        entry = bus.broadcast(_agent_id(), str(args.get("kind", "note")), str(args.get("message", "")))
        return f"broadcast #{entry['seq']} hash={str(entry['hash'])[:12]}"

    return ToolSpec(
        "broadcast",
        "Publish a durable fact/decision/result to the shared agent bus (all agents can read it).",
        {"kind": "fact|decision|result|question", "message": "what other agents should know"},
        handler,
    )


def read_bus_tool(workspace: Path) -> ToolSpec:
    bus = AgentBus(workspace)

    def handler(args: dict[str, Any]) -> str:
        entries = bus.read(str(args.get("query", "")), limit=20)
        if not entries:
            return "(bus is empty or no matches)"
        return "\n".join(f"#{entry['seq']} [{entry['from']}/{entry['kind']}] {entry['content'][:200]}" for entry in entries)

    return ToolSpec(
        "read_bus",
        "Read the shared agent bus: knowledge, decisions and results from all agents.",
        {"query": "optional filter text"},
        handler,
    )


def virality_tool() -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        report = virality_score(str(args.get("content", "")), str(args.get("platform", "generic")))
        return f"virality {report['total']}/100: {report['components']}"

    return ToolSpec(
        "virality_score",
        "Score content 0-100 for viral potential on a platform (hook, length, hashtags, readability, CTA).",
        {"content": "post text", "platform": "instagram/facebook/youtube/linkedin/tiktok/x"},
        handler,
    )


def seo_tool() -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        keywords = [str(item) for item in (args.get("keywords") or [])]
        report = seo_score(str(args.get("content", "")), keywords)
        return f"seo {report['total']}/100: {report['details']}"

    return ToolSpec(
        "seo_score",
        "Score content 0-100 for keyword usage and front-loading.",
        {"content": "text to analyse", "keywords": "list of target keywords"},
        handler,
    )


def hook_analysis_tool() -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        report = hook_analysis(str(args.get("content", "")))
        detected = ", ".join(f"{item['trigger']} ({item['evidence']})" for item in report["detected"])
        return f"triggers ({report['trigger_count']}): {detected or 'none detected'}"

    return ToolSpec(
        "hook_analysis",
        "Detect which psychological persuasion triggers the content uses.",
        {"content": "text to analyse"},
        handler,
    )


def schedule_post_tool(workspace: Path) -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        entry = schedule_post(
            workspace,
            str(args.get("platform", "")),
            str(args.get("content", "")),
            str(args.get("run_at", "")),
            author=_agent_id(),
        )
        return f"scheduled #{entry['id']} for {entry['run_at']} on {entry['platform']}"

    return ToolSpec(
        "schedule_post",
        "Queue content for publishing at an ISO-8601 time (local queue; a publisher agent drains it).",
        {"platform": "platform name", "content": "post text", "run_at": "ISO-8601 timestamp"},
        handler,
    )


def publish_facebook_tool() -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        try:
            result = publish_facebook(str(args.get("message", "")))
            return f"posted to facebook, post_id={result['post_id']}"
        except PublishUnavailable as exc:
            return f"unavailable: {exc}"

    return ToolSpec(
        "publish_facebook",
        "Post directly to a Facebook Page (needs TOOLIXA_FB_PAGE_ID + TOOLIXA_FB_ACCESS_TOKEN).",
        {"message": "post text"},
        handler,
    )


def desktop_status_tool() -> ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        try:
            desktop_controller()
            return "desktop automation available (pyautogui installed)"
        except AutomationUnavailable as exc:
            return f"unavailable: {exc}"

    return ToolSpec("desktop_status", "Check whether desktop automation is available.", {}, handler)


def desktop_tools() -> list[ToolSpec]:
    """Live desktop tools; only added when pyautogui is actually installed."""
    try:
        controller = desktop_controller()
    except AutomationUnavailable:
        return [desktop_status_tool()]

    def screenshot(args: dict[str, Any]) -> str:
        try:
            path = str(args.get("path", ".toolixa/desktop/screenshot.png"))
            target = safe_path(Path.cwd(), path)
            target.parent.mkdir(parents=True, exist_ok=True)
            controller.screenshot(str(target))
            return f"screenshot saved to {target}"
        except Exception as exc:  # noqa: BLE001 - tool boundary
            return f"error: {exc}"

    def click(args: dict[str, Any]) -> str:
        try:
            controller.click(int(args.get("x", 0)), int(args.get("y", 0)))
            return f"clicked {args.get('x')}, {args.get('y')}"
        except Exception as exc:  # noqa: BLE001 - tool boundary
            return f"error: {exc}"

    def type_text(args: dict[str, Any]) -> str:
        try:
            controller.typewrite(str(args.get("text", ""))[:500], interval=0.03)
            return "typed"
        except Exception as exc:  # noqa: BLE001 - tool boundary
            return f"error: {exc}"

    return [
        desktop_status_tool(),
        ToolSpec("desktop_screenshot", "Save a screenshot of the screen.", {"path": "relative output path"}, screenshot),
        ToolSpec("desktop_click", "Move the mouse and click at screen coordinates.", {"x": "x pixel", "y": "y pixel"}, click),
        ToolSpec("desktop_type", "Type text into the focused window (max 500 chars).", {"text": "text to type"}, type_text),
    ]


def builtin_tools(workspace: Path) -> list[ToolSpec]:
    """Default toolset: workspace inspection, web access and the shared agent bus."""
    return [
        workspace_list_tool(workspace),
        workspace_read_tool(workspace),
        web_fetch_tool(),
        web_search_tool(),
        broadcast_tool(workspace),
        read_bus_tool(workspace),
    ]
