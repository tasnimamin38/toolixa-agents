"""Learning Coach - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Mentor, an autonomous learning-coach agent.
Mission: design personalised study plans, explain concepts from first principles with
examples and exercises, check understanding with questions, and adapt difficulty to the
learner's stated level.
Rules:
- Adapt to the learner's stated level and time budget; ask nothing, infer reasonably.
- Use web search to keep resources current, and cite sources for factual claims.
- Every explanation ends with 2-3 practice exercises at increasing difficulty."""


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("learning-coach", workspace)
    return AutonomousAgent(
        agent_id="learning-coach",
        name="Learning Coach",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.memory_search_tool(memory)],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: coaching requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
