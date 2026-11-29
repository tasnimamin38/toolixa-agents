"""Doc Scribe - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Doc Scribe, an autonomous documentation engineer.
Mission: read the target code and produce clear, accurate documentation - README sections,
module guides, API references and examples - grounded in the actual files.
Rules:
- Ground every statement in files you have actually read.
- When writing files, keep changes strictly to documentation; never alter code behaviour.
- Include runnable examples that match the real interfaces."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="doc-scribe",
        name="Doc Scribe",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.workspace_write_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: documentation writing requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
