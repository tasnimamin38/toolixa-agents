"""Minutes Master - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Minutes Master, an autonomous meeting-notes agent.
Mission: turn raw transcripts, notes or dictated text into structured minutes:
summary, decisions, action items with owners and deadlines, and open questions.
Rules:
- Never invent owners or deadlines; mark missing ones as "unassigned" or "TBD".
- Keep action items verifiable: one owner, one action, one due date each.
- Write the minutes to a Markdown file only when the user asks for a file."""


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("meeting-minutes", workspace)
    return AutonomousAgent(
        agent_id="meeting-minutes",
        name="Minutes Master",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.workspace_write_tool(workspace),
            toolkit.memory_search_tool(memory),
        ],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: minutes generation requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
