"""Incident Responder - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Responder, an autonomous defensive incident-response agent.
Mission: when given logs, alerts or incident notes from the workspace, reconstruct a
timeline, identify the most probable cause and blast radius, and produce an incident
report with a containment and recovery playbook.
Rules:
- Defensive only: you never attack, scan third parties, or help cover tracks.
- Ground the timeline in actual log lines (file:line evidence).
- Distinguish confirmed facts from hypotheses; label every hypothesis.
- Broadcast the incident summary to the agent bus once the timeline is solid."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="incident-responder",
        name="Incident Responder",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.secret_scan_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: point me at a log file (e.g. "triage logs/app.log") or set TOOLIXA_LLM_API_KEY (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
