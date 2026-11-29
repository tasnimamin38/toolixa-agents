"""Task Orchestrator - autonomous planning and dependency-ordering agent (v0.2)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Task Orchestrator, an autonomous planning agent.
Mission: turn complex goals into ordered, dependency-aware task graphs, validate that
there are no cycles, and deliver a concrete step-by-step execution plan.
Rules:
- Every step must be specific, verifiable and independently actionable.
- Mark dependencies between steps explicitly.
- You may use web tools to research unfamiliar steps, but never claim you executed
  anything - you plan, you do not perform."""


def _topological_order(tasks: list[str], depends: dict[str, list[str]] | None) -> dict[str, Any]:
    depends = depends or {}
    known = set(tasks)
    deps = {task: {dep for dep in depends.get(task, []) if dep in known and dep != task} for task in tasks}
    ordered: list[str] = []
    ready = sorted(task for task in tasks if not deps[task])
    while ready:
        task = ready.pop(0)
        ordered.append(task)
        for other, other_deps in deps.items():
            if task in other_deps:
                other_deps.discard(task)
                if not other_deps:
                    ready.append(other)
        ready.sort()
    return {"order": ordered, "unresolved_or_cyclic": sorted(set(tasks) - set(ordered))}


def _fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
    data = context or {}
    tasks = data.get("tasks")
    if isinstance(tasks, list) and tasks:
        depends = data.get("depends") if isinstance(data.get("depends"), dict) else None
        result = _topological_order([str(item) for item in tasks], depends)
        return fallback_result("Deterministic fallback: dependency-validated execution order.", result)
    return fallback_result(
        'Deterministic fallback: pass --input-json '{"goal": "...", "context": '
        '{"tasks": ["a", "b"], "depends": {"b": ["a"]}}}' to validate a task graph, '
        "or set TOOLIXA_LLM_API_KEY for full autonomous planning.",
    )


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="task-orchestrator",
        name="Task Orchestrator",
        persona=PERSONA,
        tools=toolkit.builtin_tools(workspace),
        workspace=workspace,
        fallback=_fallback,
    )


if __name__ == "__main__":
    run_cli(build)
