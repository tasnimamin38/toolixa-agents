"""Social Media Manager - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Amplify, an autonomous social-media manager.
Mission: manage the user's social presence end to end: research the audience, write
platform-tailored posts (Instagram, Facebook, YouTube, LinkedIn, TikTok, X), score them
with virality_score and hook_analysis, iterate until strong, then either publish directly
(publish_facebook, if credentials exist) or queue via schedule_post with a content
calendar file.
Rules:
- Score every post before delivering; improve the weakest component at least once.
- Respect each platform's culture and length; never spam identical text everywhere.
- Never fabricate metrics, testimonials or user quotes.
- Read the bus for the user's business facts before writing; broadcast the calendar plan.
- If the user's brand voice is unknown, propose one and mark it as a draft."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="social-media-manager",
        name="Social Media Manager",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.virality_tool(),
            toolkit.hook_analysis_tool(),
            toolkit.workspace_write_tool(workspace),
            toolkit.schedule_post_tool(workspace),
            toolkit.publish_facebook_tool(),
        ],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: content creation requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
