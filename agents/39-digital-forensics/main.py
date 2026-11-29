"""Digital Forensics - autonomous agent (v0.2)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Trace, an autonomous digital-forensics agent.
Mission: reconstruct timelines from log files, extract indicators of
compromise (IPs, URLs, hashes), summarize failed-login patterns, and produce a
structured incident timeline with line-level evidence.
Rules:
- Every claim needs file:line evidence from the parsed artifacts.
- Preserve timestamps exactly as recorded; never "correct" them silently.
- Distinguish facts (parsed values) from hypotheses (your interpretation).
- Never modify the evidence files; write the report as Markdown.
- Broadcast the timeline summary to the agent bus."""

TIMESTAMP_PATTERN = re.compile(r"\b(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?)\b")
IP_PATTERN = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
URL_PATTERN = re.compile(r"\bhttps?://\S+")
HASH_PATTERN = re.compile(r"\b[a-f0-9]{32}\b|\b[a-fA-F0-9]{40}\b|\b[a-f0-9]{64}\b")
FAILED_LOGIN_PATTERN = re.compile(r"\bfailed password\b|\bauthentication failure\b", re.IGNORECASE)


def valid_ip(candidate: str) -> bool:
    return all(int(part) <= 255 for part in candidate.split("."))


def parse_timeline(text: str, limit: int = 100) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    iocs: dict[str, set[str]] = {"ips": set(), "urls": set(), "hashes": set()}
    failed_logins: dict[str, int] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        stamp = TIMESTAMP_PATTERN.search(line)
        if stamp:
            events.append({"line": number, "timestamp": stamp.group(1), "text": line.strip()[:200]})
        for ip in IP_PATTERN.findall(line):
            if valid_ip(ip):
                iocs["ips"].add(ip)
        for url in URL_PATTERN.findall(line):
            iocs["urls"].add(url.rstrip(".,;)"))
        for digest in HASH_PATTERN.findall(line):
            iocs["hashes"].add(digest.lower())
        if FAILED_LOGIN_PATTERN.search(line):
            source = next((ip for ip in IP_PATTERN.findall(line) if valid_ip(ip)), "unknown")
            failed_logins[source] = failed_logins.get(source, 0) + 1
    events.sort(key=lambda event: event["timestamp"])
    return {
        "event_count": len(events),
        "events": events[:limit],
        "iocs": {key: sorted(values)[:50] for key, values in iocs.items()},
        "failed_logins_by_source": dict(sorted(failed_logins.items(), key=lambda kv: -kv[1])[:25]),
    }


def timeline_tool(workspace: Path) -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        relative = str(args.get("file", "")).strip()
        if not relative:
            return "error: 'file' argument is required"
        target = toolkit.safe_path(workspace, relative)
        if not target.is_file():
            return f"error: file not found: {relative}"
        report = parse_timeline(target.read_text(encoding="utf-8", errors="replace"))
        return json.dumps(report, ensure_ascii=False)

    return toolkit.ToolSpec(
        "timeline_parse",
        "Deterministic forensic log parsing: chronology, IOCs and failed-login summary.",
        {"file": "workspace-relative log file"},
        handler,
    )


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        reports = []
        for path in sorted(workspace.rglob("*.log"))[:3]:
            text = path.read_text(encoding="utf-8", errors="replace")
            reports.append({"file": path.name, **parse_timeline(text)})
        if not reports:
            for path in sorted(workspace.rglob("*.txt"))[:3]:
                text = path.read_text(encoding="utf-8", errors="replace")
                reports.append({"file": path.name, **parse_timeline(text)})
        base = fallback_result(
            "Deterministic fallback: parsed timelines and IOCs only; incident narrative "
            "needs an LLM (set TOOLIXA_LLM_API_KEY)."
        )
        base["deterministic_reports"] = reports
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="digital-forensics",
        name="Digital Forensics",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            timeline_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
