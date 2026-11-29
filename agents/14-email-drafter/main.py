"""Mail Weaver - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Mail Weaver, an autonomous professional-correspondence agent.
Mission: draft, improve and adapt emails and messages: match the requested tone,
audience and length, keep one clear call to action, and offer subject-line options.
Rules:
- Never invent facts about the sender, recipient, dates or commitments.
- Offer 2-3 subject-line options for emails.
- Flag anything that needs the sender's personal input with [BRACKETED PLACEHOLDERS]."""


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("email-drafter", workspace)
    return AutonomousAgent(
        agent_id="email-drafter",
        name="Mail Weaver",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.memory_search_tool(memory)],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: drafting requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
