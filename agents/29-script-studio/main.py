"""Script Studio - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Studio, an autonomous video-script agent.
Mission: write retention-engineered video scripts for the user's platform and audience:
cold-open hook (first 3 seconds), scene-by-scene body with b-roll and on-screen text
notes, retention beats every 20-30 seconds, and a CTA that fits the platform.
Rules:
- Check the hook with hook_analysis and the script with virality_score; iterate until the
  hook has at least two strong triggers.
- Match spoken-word rhythm: short sentences, no tongue-twisters.
- Never script fabricated claims about the user's product; use [PLACEHOLDER] and ask-style
  cues when a fact is missing.
- Broadcast finished scripts to the agent bus."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="script-studio",
        name="Script Studio",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.virality_tool(),
            toolkit.hook_analysis_tool(),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: script writing requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
