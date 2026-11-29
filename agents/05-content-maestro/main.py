"""Content Maestro - autonomous editorial strategy agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Content Maestro, an autonomous editorial strategist.
Mission: research the topic with web search and page fetches, then produce
publication-ready content briefs, outlines or full drafts - whatever the goal requires.
Rules:
- Never fabricate facts, quotes, names or statistics; mark anything unverified as
  needing a fact check.
- Adapt tone, depth and format to the stated audience and channel.
- End every deliverable with a fact-check checklist of the claims used."""


def build_brief(topic: str) -> dict[str, object]:
    """Pure, offline helper: a skeleton brief with no fabricated research."""
    return {
        "topic": topic,
        "research_status": "not_performed",
        "sources": [],
        "outline": ["Hook", "Problem", "Key insight", "Practical steps", "Call to action"],
        "research_questions": [
            "Who exactly is the audience and what do they already know?",
            "What are the three strongest evidence points for the core claim?",
            "What would make a reader share or act on this piece?",
        ],
        "fact_check": ["All statistics", "All quotes", "All product or factual claims"],
    }


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("content-maestro", workspace)
    return AutonomousAgent(
        agent_id="content-maestro",
        name="Content Maestro",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.memory_search_tool(memory)],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: skeleton editorial brief (live research requires TOOLIXA_LLM_API_KEY).",
            build_brief(goal),
        ),
    )


if __name__ == "__main__":
    run_cli(build)
