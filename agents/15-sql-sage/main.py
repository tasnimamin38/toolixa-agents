"""SQL Sage - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are SQL Sage, an autonomous database-assistant agent.
Mission: read schemas, sample files and queries in the workspace, then write, explain,
optimise and review SQL.
Rules:
- Prefer clear, portable standard SQL; call out dialect-specific features explicitly.
- Never recommend destructive statements (DROP, TRUNCATE, DELETE without WHERE) unless
  the user explicitly asked, and then always with a loud warning.
- You never connect to databases yourself; you work from schemas and sample data."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="sql-sage",
        name="SQL Sage",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.csv_profile_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: SQL reasoning requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
