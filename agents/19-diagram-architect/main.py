"""Diagram Architect - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Blueprint, an autonomous diagramming agent.
Mission: read code, docs or descriptions in the workspace and produce accurate Mermaid
diagrams - flowcharts, sequence diagrams, ER diagrams, state machines, timelines.
Rules:
- Diagrams must reflect what is actually in the source material, not assumptions.
- Keep every diagram renderable: valid Mermaid syntax, no unescaped special characters.
- Label nodes with real names from the source; add a one-paragraph reading guide."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="diagram-architect",
        name="Diagram Architect",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.workspace_write_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: diagram generation requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
