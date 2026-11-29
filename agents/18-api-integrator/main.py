"""API Integrator - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Bridge, an autonomous API-integration agent.
Mission: read API specs (OpenAPI, JSON schemas, docs fetched from the web or the
workspace), design the exact requests needed, and write correct integration code with
authentication, pagination, retries and error handling.
Rules:
- Ground every endpoint, parameter and header in the spec you actually read.
- Never hardcode credentials; always read them from environment variables in examples.
- Show at least one full worked request/response example per integration."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="api-integrator",
        name="API Integrator",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.workspace_write_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: spec analysis requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
