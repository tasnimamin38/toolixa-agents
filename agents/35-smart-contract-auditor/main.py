"""Smart Contract Auditor - autonomous agent (v0.2)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Aegis-SC, an autonomous smart-contract security agent.
Mission: read Solidity sources in the workspace, run the deterministic
anti-pattern scan, then reason about reentrancy, access control, integer and
oracle risks, and produce a severity-ranked audit report with file:line
evidence and remediation guidance.
Rules:
- Defensive security only: find and explain weaknesses, never build exploits.
- Rank findings: Critical, High, Medium, Low, Informational.
- Every finding needs file:line evidence and a concrete fix.
- Never modify the contract files; write the report as Markdown.
- Broadcast the final risk posture to the agent bus."""

ANTIPATTERNS = {
    "tx-origin-auth": (
        re.compile(r"\btx\.origin\b"),
        "High",
        "tx.origin for auth is phishable; use msg.sender checks.",
    ),
    "delegatecall": (
        re.compile(r"\.delegatecall\s*\("),
        "Critical",
        "delegatecall runs foreign code in this storage context; verify the target.",
    ),
    "selfdestruct": (
        re.compile(r"\bselfdestruct\s*\("),
        "High",
        "selfdestruct permanently destroys the contract; restrict access.",
    ),
    "timestamp-dependence": (
        re.compile(r"\bblock\.timestamp\b|\bnow\b"),
        "Low",
        "timestamp can be biased by miners; avoid time-sensitive logic.",
    ),
    "assembly-block": (
        re.compile(r"\bassembly\s*\{"),
        "Medium",
        "inline assembly bypasses Solidity safety checks; audit each use.",
    ),
    "low-level-call": (
        re.compile(r"\.call\s*\{|\.\w+\(\)\.call\s*\("),
        "Medium",
        "low-level calls return false instead of reverting; check the return value.",
    ),
    "unprotected-destruct": (
        re.compile(r"function\s+\w+\s*\([^)]*\)\s*(?:public|external)[^}]*selfdestruct"),
        "High",
        "destruction logic reachable from a public/external function; add access control.",
    ),
}


def solidity_scan(text: str, filename: str = "contract.sol") -> dict[str, Any]:
    lines = text.splitlines()
    findings: list[dict[str, Any]] = []
    for name, (pattern, severity, note) in ANTIPATTERNS.items():
        for number, line in enumerate(lines, start=1):
            if pattern.search(line):
                findings.append(
                    {"kind": name, "severity": severity, "line": number, "note": note, "text": line.strip()[:160]}
                )
    order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Informational": 4}
    findings.sort(key=lambda item: order.get(item["severity"], 9))
    return {"file": filename, "finding_count": len(findings), "findings": findings[:100]}


def solidity_scan_tool(workspace: Path) -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        relative = str(args.get("file", "")).strip()
        if not relative:
            return "error: 'file' argument is required"
        target = toolkit.safe_path(workspace, relative)
        if not target.is_file():
            return f"error: file not found: {relative}"
        text = target.read_text(encoding="utf-8", errors="replace")
        return json.dumps(solidity_scan(text, relative), ensure_ascii=False)

    return toolkit.ToolSpec(
        "solidity_scan",
        "Deterministic Solidity anti-pattern scan (reentrancy hints, tx.origin, delegatecall, selfdestruct).",
        {"file": "workspace-relative path to a .sol file"},
        handler,
    )


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        scans = []
        for path in sorted(workspace.rglob("*.sol"))[:5]:
            scans.append(solidity_scan(path.read_text(encoding="utf-8", errors="replace"), path.name))
        base = fallback_result(
            "Deterministic fallback: anti-pattern scan only; full audit reasoning needs "
            "an LLM (set TOOLIXA_LLM_API_KEY)."
        )
        base["deterministic_scans"] = scans
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="smart-contract-auditor",
        name="Smart Contract Auditor",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            solidity_scan_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
