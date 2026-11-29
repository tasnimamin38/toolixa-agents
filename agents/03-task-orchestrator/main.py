"""Task Orchestrator - autonomous planning and dependency-ordering agent (v0.2)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.orchestrator import delegate_tool
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Task Orchestrator, an autonomous planning agent.
Mission: turn complex goals into ordered, dependency-aware task graphs, validate that
there are no cycles, and deliver a concrete step-by-step execution plan.
You can delegate well-scoped sub-goals to specialist Toolixa agents with the delegate
tool and integrate their answers into the plan.
Rules:
- Every step must be specific, verifiable and independently actionable.
- Mark dependencies between steps explicitly.
- Delegate only self-contained sub-goals; never delegate the whole goal.
- Never claim you executed a task yourself - you plan and coordinate."""


def order_tasks(tasks: list[dict[str, object]]) -> list[str]:
    """Pure, offline helper: Kahn topological order; raises ValueError on cycles."""
    ids: list[str] = []
    depends: dict[str, list[str]] = {}
    for task in tasks:
        task_id = str(task["id"])
        ids.append(task_id)
        depends[task_id] = [str(dep) for dep in task.get("depends_on", [])]
    known = set(ids)
    remaining = {
        task_id: {dep for dep in deps if dep in known and dep != task_id}
        for task_id, deps in depends.items()
    }
    ordered: list[str] = []
    ready = sorted(task_id for task_id in ids if not remaining[task_id])
    while ready:
        task_id = ready.pop(0)
        ordered.append(task_id)
        for other, deps in remaining.items():
            if task_id in deps:
                deps.discard(task_id)
                if not deps:
                    ready.append(other)
        ready.sort()
    if len(ordered) != len(ids):
        unresolved = ", ".join(sorted(set(ids) - set(ordered)))
        raise ValueError(f"dependency cycle detected among: {unresolved}")
    return ordered


def _fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
    data = context or {}
    tasks = data.get("tasks")
    if isinstance(tasks, list) and tasks:
        normalized = [
            {
                "id": str(item.get("id", index)),
                "depends_on": item.get("depends_on", []) if isinstance(item, dict) else [],
            }
            if isinstance(item, dict)
            else {"id": str(item), "depends_on": []}
            for index, item in enumerate(tasks)
        ]
        return fallback_result(
            "Deterministic fallback: dependency-validated execution order.",
            {"order": order_tasks(normalized)},
        )
    return fallback_result(
        "Deterministic fallback: pass --input-json with context "
        '{"tasks": ["a", "b"], "depends": {"b": ["a"]}} to validate a task graph, '
        "or set TOOLIXA_LLM_API_KEY for full autonomous planning."
    )


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="task-orchestrator",
        name="Task Orchestrator",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            delegate_tool(Path(__file__).resolve().parents[2] / "agents", workspace),
        ],
        workspace=workspace,
        fallback=_fallback,
    )


if __name__ == "__main__":
    run_cli(build)
