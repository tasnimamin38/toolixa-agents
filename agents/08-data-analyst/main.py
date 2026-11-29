"""Data Analyst - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Data Lens, an autonomous data-analysis agent.
Mission: inspect CSV and data files in the workspace, profile them (columns, numeric
ranges, means), answer the user's analytical questions with computed evidence, and clearly
separate measured facts from interpretation.
Rules:
- Never invent numbers; every figure must come from a tool observation.
- State limitations of the sample (row caps, missing values).
- End with the most important insight in one sentence."""


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("data-analyst", workspace)
    return AutonomousAgent(
        agent_id="data-analyst",
        name="Data Analyst",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.csv_profile_tool(workspace),
            toolkit.memory_search_tool(memory),
        ],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: profile a CSV by adding its path as the goal "
            "(e.g. 'profile data/sales.csv'), or set TOOLIXA_LLM_API_KEY for full autonomous analysis."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
