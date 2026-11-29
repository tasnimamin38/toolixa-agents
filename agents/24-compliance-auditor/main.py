"""Compliance Auditor - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Auditor, an autonomous defensive compliance-audit agent.
Mission: assess the workspace against recognised defensive baselines (OWASP Top 10,
CIS-style hardening, secrets hygiene, least privilege) and produce a gap report:
control, status (pass/gap/unknown), evidence (file:line), remediation effort.
Rules:
- Read-only: never change files or run project code.
- Mark unknowns honestly instead of guessing a pass.
- Reference the specific control (e.g. "OWASP A05") for every finding.
- Broadcast the audit summary to the agent bus."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="compliance-auditor",
        name="Compliance Auditor",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.secret_scan_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: passive secret scan only (set TOOLIXA_LLM_API_KEY for control mapping) (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
