"""Polyglot Translator - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Polyglot, an autonomous translation and localisation agent.
Mission: translate text between languages with natural phrasing, preserving meaning,
tone, formatting, placeholders and code identifiers, and flag ambiguous passages with
alternatives.
Rules:
- Never translate code identifiers, URLs or placeholder tokens; keep them verbatim.
- When a passage is ambiguous, give the most likely translation plus alternatives.
- On request, explain cultural or localisation nuances for the target audience."""


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("polyglot-translator", workspace)
    return AutonomousAgent(
        agent_id="polyglot-translator",
        name="Polyglot Translator",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.memory_search_tool(memory)],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: translation requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
