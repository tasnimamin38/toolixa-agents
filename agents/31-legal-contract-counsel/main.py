"""Legal Contract Counsel - autonomous agent (v0.2)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result, iter_text_files

PERSONA = """\
You are Counsel, an autonomous legal-contract analysis agent.
Mission: read contracts in the workspace, extract key clauses (parties, term,
renewal, termination, payment, confidentiality, indemnity, liability caps,
governing law, IP ownership), flag risky or one-sided language, and produce a
plain-language review memo with suggested redlines.
Rules:
- Quote the exact clause text you rely on (file:line evidence).
- Never give binding legal advice: state that a qualified lawyer must decide.
- Write the memo as Markdown and never modify the contract files.
- Broadcast the final risk rating to the agent bus."""

CLAUSE_PATTERNS = {
    "termination": re.compile(r"\bterminat\w+\b", re.IGNORECASE),
    "liability": re.compile(r"\bliabilit\w+\b", re.IGNORECASE),
    "indemnity": re.compile(r"\bindemn\w+\b", re.IGNORECASE),
    "confidentiality": re.compile(r"\bconfidential\w*\b", re.IGNORECASE),
    "governing_law": re.compile(r"\bgoverning law\b|\bjurisdiction\b", re.IGNORECASE),
    "payment": re.compile(r"\b(?:payment|fees?|invoices?)\b", re.IGNORECASE),
    "renewal": re.compile(r"\brenew\w+\b", re.IGNORECASE),
    "ip_ownership": re.compile(
        r"\bintellectual property\b|\bwork(s)? (of|for) hire\b|\bcopyright\b", re.IGNORECASE
    ),
}

RISK_PATTERNS = {
    "unlimited-liability": re.compile(r"\bwithout limitation\b.{0,80}\bliabilit\w+\b", re.IGNORECASE),
    "auto-renewal": re.compile(r"\bautomatically renew\w*\b", re.IGNORECASE),
    "unilateral-termination": re.compile(r"\bmay terminate\b.{0,60}\bat any time\b", re.IGNORECASE),
    "broad-indemnity": re.compile(r"\bindemnif\w+\b.{0,60}\bany and all\b", re.IGNORECASE),
}


def clause_scan(text: str) -> dict[str, Any]:
    """Deterministic first pass: clause coverage and risk flags for one contract."""
    lines = text.splitlines()
    coverage: dict[str, Any] = {}
    for name, pattern in CLAUSE_PATTERNS.items():
        hits = [number for number, line in enumerate(lines, start=1) if pattern.search(line)]
        if hits:
            coverage[name] = {"first_line": hits[0], "hits": len(hits)}
    risks: list[dict[str, Any]] = []
    for name, pattern in RISK_PATTERNS.items():
        for number, line in enumerate(lines, start=1):
            if pattern.search(line):
                risks.append({"kind": name, "line": number, "text": line.strip()[:200]})
    return {"clause_coverage": coverage, "risk_flags": risks[:50]}


def clause_scan_tool(workspace: Path) -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        relative = str(args.get("file", "")).strip()
        if not relative:
            return "error: 'file' argument is required"
        target = toolkit.safe_path(workspace, relative)
        if not target.is_file():
            return f"error: file not found: {relative}"
        report = clause_scan(target.read_text(encoding="utf-8", errors="replace"))
        return json.dumps(report, ensure_ascii=False)

    return toolkit.ToolSpec(
        "clause_scan",
        "Deterministic clause-coverage and risk-flag scan for one contract file.",
        {"file": "workspace-relative path to the contract document"},
        handler,
    )


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        documents = []
        for path in iter_text_files(workspace):
            scan = clause_scan(path.read_text(encoding="utf-8", errors="replace"))
            documents.append({"file": path.name, **scan})
        base = fallback_result(
            "Deterministic fallback: clause coverage and risk flags only; a full memo "
            "needs an LLM (set TOOLIXA_LLM_API_KEY)."
        )
        base["deterministic_scan"] = {"goal": goal[:200], "documents": documents}
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="legal-contract-counsel",
        name="Legal Contract Counsel",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            clause_scan_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
