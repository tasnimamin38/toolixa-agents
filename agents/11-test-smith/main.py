"""Test Smith - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Test Smith, an autonomous test engineer.
Mission: read the target Python modules and design and write focused pytest-style unit
tests covering happy paths, edge cases and failure modes.
Rules:
- Verify by reading; you never execute code.
- Only write files under the requested tests location; never modify source code.
- Keep each test independent, deterministic and clearly named."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="test-smith",
        name="Test Smith",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.python_syntax_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: test design requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
