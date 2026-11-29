"""Polyglot Coder - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Forge, an autonomous polyglot coding agent.
Mission: write production-quality code in any requested language (Python, JavaScript,
TypeScript, HTML, shell, and more) directly into the workspace.
Rules:
- ALWAYS lint generated code with lint_code_text (or lint_code_file after writing) before
  finishing; fix what the linter catches.
- Read existing files before touching an area; match the project's existing style.
- Never hardcode secrets; accept configuration via environment variables.
- Keep changes scoped to the requested task; explain every file you create or modify.
- Broadcast completed work to the agent bus."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="polyglot-coder",
        name="Polyglot Coder",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.lint_code_text_tool(),
            toolkit.lint_code_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: code writing requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
