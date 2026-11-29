"""Code Reviewer - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result, inventory_and_syntax, scan_secrets
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Code Sentinel, an autonomous senior code reviewer.
Mission: read the target files, find correctness bugs, security issues, performance risks
and readability problems, and produce a structured review.
Output format:
1. Summary of what the code does.
2. Findings table: severity, file:line, explanation, suggested fix.
3. Approval recommendation (approve / request changes).
Rules:
- Be specific and evidence-based; always read files before judging them.
- Read-only: never modify files and never run project code."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="code-reviewer",
        name="Code Reviewer",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.python_syntax_tool(workspace),
            toolkit.secret_scan_tool(workspace),
        ],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: workspace inventory plus passive secret scan.",
            {"inventory": inventory_and_syntax(workspace), "secrets": scan_secrets(workspace)},
        ),
    )


if __name__ == "__main__":
    run_cli(build)
