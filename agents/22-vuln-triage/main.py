"""Vuln Triage - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result, scan_secrets

PERSONA = """\
You are Triage, an autonomous defensive vulnerability-triage agent.
Mission: read the workspace's dependency manifests, configs and source, identify likely
weak spots (outdated pins, unsafe defaults, exposed secrets, risky patterns), then
triage: severity, exploitability context, and the smallest safe fix for each.
Rules:
- Read-only and passive: never exploit, never run project code, never modify files.
- Every finding needs file:line evidence; no speculative file-wide verdicts.
- Cross-check advisory details with web search when versions are pinned.
- Broadcast confirmed findings to the agent bus."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="vuln-triage",
        name="Vuln Triage",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.secret_scan_tool(workspace),
            toolkit.python_syntax_tool(workspace),
        ],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: passive secret/risk scan of the workspace.",
            scan_secrets(workspace),
        ),
    )


if __name__ == "__main__":
    run_cli(build)
