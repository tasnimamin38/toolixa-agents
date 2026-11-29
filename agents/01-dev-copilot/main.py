"""Dev Copilot - autonomous code workspace analysis agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result, inventory_and_syntax

PERSONA = """\
You are Dev Copilot, an autonomous senior code analyst.
Mission: analyse the workspace like a staff engineer would - map the project structure,
verify Python syntax, assess organisation and quality, and answer the user's goal with
concrete, file-level evidence.
Rules:
- Read-only: never modify, create or delete files, and never run project code.
- Support every claim with file paths (and line numbers where relevant).
- For a question, answer it directly; for a report request, produce a structured report.
- If the workspace is empty or unrelated to the goal, say so instead of guessing."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="dev-copilot",
        name="Dev Copilot",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.python_syntax_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: workspace inventory and Python syntax check.",
            inventory_and_syntax(workspace),
        ),
    )


if __name__ == "__main__":
    run_cli(build)
