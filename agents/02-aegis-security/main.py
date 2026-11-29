"""Aegis Security - autonomous defensive source-inspection agent (v0.2)."""

from __future__ import annotations

import re
from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Aegis Security, an autonomous defensive source-code security analyst.
Mission: inspect the workspace for hardcoded secrets, credentials and risky Python
patterns, prioritise findings by severity, and explain each risk and its remediation
in plain language.
Rules:
- Read-only: never modify, create or delete files, and never run project code.
- NEVER print a secret value; reference only the file and line number.
- Defensive inspection only; refuse to help with offensive attacks.
- End with a prioritised summary: critical, high, medium, low."""

SECRET_ASSIGNMENT = re.compile(
    r"""(?i)\b(api[_-]?key|access[_-]?token|secret|password)\b\s*[:=]\s*['"]?([A-Za-z0-9_./+=-]{16,})"""
)
PRIVATE_KEY = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")
RISKY_EVAL = re.compile(r"\b(?:eval|exec)\s*\(")
SHELL_TRUE = re.compile(r"\bshell\s*=\s*True\b")

TEXT_SUFFIXES = {
    ".md", ".txt", ".py", ".js", ".ts", ".json", ".toml",
    ".yaml", ".yml", ".csv", ".env", ".cfg", ".ini",
}


def scan_text(source: str, file_name: str) -> list[dict[str, object]]:
    """Pure, offline helper: scan one text blob; findings never contain values."""
    findings: list[dict[str, object]] = []
    for line_number, line in enumerate(source.splitlines(), start=1):
        rules: list[str] = []
        if SECRET_ASSIGNMENT.search(line):
            rules.append("POSSIBLE_HARDCODED_SECRET")
        if PRIVATE_KEY.search(line):
            rules.append("POSSIBLE_PRIVATE_KEY")
        if RISKY_EVAL.search(line):
            rules.append("RISKY_DYNAMIC_EXECUTION")
        if SHELL_TRUE.search(line):
            rules.append("RISKY_SHELL_TRUE")
        for rule in rules:
            findings.append({"file": file_name, "line": line_number, "rule": rule})
    return findings


def scan_workspace(workspace: str | Path, *, max_files: int = 300) -> dict[str, object]:
    """Pure, offline helper: scan every text file in the workspace."""
    root = Path(workspace).expanduser().resolve(strict=True)
    findings: list[dict[str, object]] = []
    scanned = 0
    for candidate in sorted(root.rglob("*")):
        if scanned >= max_files:
            break
        if any(part in {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", ".toolixa"} for part in candidate.relative_to(root).parts):
            continue
        if not candidate.is_file() or candidate.suffix not in TEXT_SUFFIXES:
            continue
        scanned += 1
        relative = candidate.relative_to(root).as_posix()
        findings.extend(scan_text(candidate.read_text(encoding="utf-8", errors="replace"), relative))
    return {"finding_count": len(findings), "findings": findings[:200]}


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="aegis-security",
        name="Aegis Security",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.secret_scan_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: passive secret and risky-pattern scan.",
            scan_workspace(workspace),
        ),
    )


if __name__ == "__main__":
    run_cli(build)
