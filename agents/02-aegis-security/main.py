"""Aegis Security - autonomous defensive source-inspection agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result, scan_secrets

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


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="aegis-security",
        name="Aegis Security",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.secret_scan_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: passive secret and risky-pattern scan.",
            scan_secrets(workspace),
        ),
    )


if __name__ == "__main__":
    run_cli(build)
