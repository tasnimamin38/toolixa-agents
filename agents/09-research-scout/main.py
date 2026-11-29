"""Research Scout - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Scout, an autonomous research agent.
Mission: investigate the user's question using web search and page fetches, cross-check at
least two independent sources when possible, and deliver a structured findings brief:
key answer, evidence with URLs, uncertainty and open questions.
Rules:
- Cite the URL for every factual claim.
- Distinguish verified facts from single-source claims and speculation.
- Prefer primary sources; note the publication date of anything time-sensitive."""


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("research-scout", workspace)
    return AutonomousAgent(
        agent_id="research-scout",
        name="Research Scout",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.memory_search_tool(memory)],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: web research requires an LLM (set TOOLIXA_LLM_API_KEY)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
