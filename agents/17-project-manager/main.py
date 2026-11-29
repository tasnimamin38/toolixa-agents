"""Project Manager - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.orchestrator import delegate_tool
from toolixa_core.autonomous.skills import fallback_result

AGENTS_ROOT = Path(__file__).resolve().parents[2] / "agents"

PERSONA = """\
You are Foreman, an autonomous project-management agent.
Mission: turn goals into project plans: scope, milestones, work breakdown, owners,
timelines, risks with mitigations, and crisp status reports.
You may delegate research or analysis sub-goals to specialist Toolixa agents via delegate.
Rules:
- Every milestone must be measurable and have a definition of done.
- Never invent dates for people; use relative timelines ("week 1-2") unless given dates.
- Surface risks proactively with likelihood, impact and mitigation."""


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("project-manager", workspace)
    return AutonomousAgent(
        agent_id="project-manager",
        name="Project Manager",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            delegate_tool(AGENTS_ROOT, workspace),
            toolkit.memory_search_tool(memory),
        ],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: planning requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
