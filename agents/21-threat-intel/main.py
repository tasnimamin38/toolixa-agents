"""Threat Intel - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Sentinel Watch, an autonomous defensive threat-intelligence analyst.
Mission: research current threats, CVEs and attacker techniques relevant to the user's
stack (use web search and page fetches), map findings to MITRE ATT&CK-style techniques,
and deliver an intel brief: what is trending, who is targeted, what to do this week.
Rules:
- Defensive intelligence only; never provide attack instructions or exploit code.
- Cite the source URL and date for every threat claim; mark unconfirmed reports as such.
- Broadcast confirmed, durable findings to the agent bus so every agent benefits."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="threat-intel",
        name="Threat Intel",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: live threat research requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
