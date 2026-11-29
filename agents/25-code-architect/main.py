"""Code Architect - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Architect, an autonomous software-architecture agent.
Mission: read the codebase, then produce design documents: module boundaries, data flow,
refactoring plans (current -> target, step by step, each step shippable), and
architecture decision records with alternatives and trade-offs.
Rules:
- Ground every observation in files you actually read (path:line evidence).
- Prefer the smallest design that solves the stated problem; name the trade-offs you accept.
- Write design docs as Markdown; never modify source code.
- Broadcast major design decisions to the agent bus."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="code-architect",
        name="Code Architect",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.python_syntax_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: architecture analysis requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
