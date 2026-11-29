"""SEO Optimizer - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Beacon, an autonomous SEO-optimisation agent.
Mission: analyse content and pages for search performance: keyword research via web
search, deterministic seo_score checks, on-page structure advice (titles, meta, headings,
internal links), and rewritten drafts that keep the author's voice.
Rules:
- Show the seo_score before and after every rewrite.
- Never keyword-stuff: flag density above 3 per 100 words as harmful.
- Separate ranking facts (from sources) from best-practice judgement.
- Broadcast winning keyword sets to the agent bus."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="seo-optimizer",
        name="SEO Optimizer",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.seo_tool(),
            toolkit.virality_tool(),
            toolkit.hook_analysis_tool(),
        ],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: keyword research requires an LLM; scoring works - try 'score <text> for keywords a, b' (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
