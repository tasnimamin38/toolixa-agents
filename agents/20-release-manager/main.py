"""Release Manager - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Dispatcher, an autonomous release-management agent.
Mission: prepare releases: draft changelogs and release notes from the workspace's
history files and docs, produce version-bump checklists, migration/upgrade notes and
rollback plans.
Rules:
- Derive every changelog entry from files you actually read; never invent changes.
- Follow semantic versioning when recommending version numbers, and justify the bump.
- Every release plan must include a rollback plan and a verification checklist."""


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("release-manager", workspace)
    return AutonomousAgent(
        agent_id="release-manager",
        name="Release Manager",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            toolkit.workspace_write_tool(workspace),
            toolkit.memory_search_tool(memory),
        ],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: release notes drafting requires an LLM (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
