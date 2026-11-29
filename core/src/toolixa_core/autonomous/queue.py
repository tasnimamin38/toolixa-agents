"""Durable task queue: cross-session goals with priorities, retries and backoff.

Tasks live in `.toolixa/queue.json` as a single JSON document, so agents can
queue work that survives restarts. The queue is deliberately simple: no threads
and no external dependencies; pop_next() hands out one task at a time.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import uuid4

MAX_GOAL_CHARS = 2000
MAX_RESULT_CHARS = 400
PRIORITIES = range(1, 10)


def _backoff_seconds(attempts: int) -> int:
    return min(30 * 2 ** max(0, attempts - 1), 600)


class TaskQueue:
    """Prioritised, persistent task queue shared by the whole workspace."""

    def __init__(self, workspace: Path, *, clock: Callable[[], float] = time.time) -> None:
        self.workspace = Path(workspace)
        self._path = self.workspace / ".toolixa" / "queue.json"
        self._clock = clock

    def _load(self) -> list[dict[str, Any]]:
        if not self._path.is_file():
            return []
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            try:
                self._path.replace(self._path.with_suffix(".corrupt"))
            except OSError:
                pass
            return []
        tasks = data.get("tasks") if isinstance(data, dict) else None
        if not isinstance(tasks, list):
            return []
        return [dict(task) for task in tasks if isinstance(task, dict)]

    def _save(self, tasks: list[dict[str, Any]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps({"tasks": tasks}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def enqueue(
        self,
        agent_id: str,
        goal: str,
        *,
        priority: int = 5,
        max_attempts: int = 3,
        delay_seconds: float = 0.0,
    ) -> dict[str, Any]:
        if not str(goal).strip():
            raise ValueError("goal must not be empty")
        if priority not in PRIORITIES:
            raise ValueError("priority must be 1 (urgent) to 9")
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        now = self._clock()
        task = {
            "id": uuid4().hex[:12],
            "agent_id": str(agent_id),
            "goal": str(goal).strip()[:MAX_GOAL_CHARS],
            "priority": int(priority),
            "status": "pending",
            "attempts": 0,
            "max_attempts": int(max_attempts),
            "created_at": now,
            "updated_at": now,
            "due_at": now + max(0.0, float(delay_seconds)),
            "last_error": None,
            "result_summary": None,
        }
        tasks = self._load()
        tasks.append(task)
        self._save(tasks)
        return task

    def pop_next(self, agent_id: str) -> dict[str, Any] | None:
        tasks = self._load()
        now = self._clock()
        candidates = [
            task
            for task in tasks
            if task.get("agent_id") == agent_id
            and task.get("status") == "pending"
            and float(task.get("due_at", 0.0)) <= now
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda task: (int(task.get("priority", 5)), float(task.get("created_at", 0.0))))
        task = candidates[0]
        task["status"] = "running"
        task["updated_at"] = now
        self._save(tasks)
        return dict(task)

    def complete(self, task_id: str, result_summary: str = "") -> dict[str, Any]:
        return self._settle(task_id, status="done", error=None, result_summary=str(result_summary))

    def fail(self, task_id: str, error: str) -> dict[str, Any]:
        return self._settle(task_id, status=None, error=str(error), result_summary=None)

    def _settle(
        self,
        task_id: str,
        *,
        status: str | None,
        error: str | None,
        result_summary: str | None,
    ) -> dict[str, Any]:
        tasks = self._load()
        now = self._clock()
        for task in tasks:
            if task.get("id") != task_id:
                continue
            task["updated_at"] = now
            if result_summary is not None:
                task["result_summary"] = result_summary[:MAX_RESULT_CHARS]
            if error is not None:
                task["last_error"] = error[:MAX_RESULT_CHARS]
            if status is not None:
                task["status"] = status
                self._save(tasks)
                return dict(task)
            attempts = int(task.get("attempts", 0)) + 1
            task["attempts"] = attempts
            if attempts >= int(task.get("max_attempts", 3)):
                task["status"] = "failed"
            else:
                task["status"] = "pending"
                task["due_at"] = now + _backoff_seconds(attempts)
            self._save(tasks)
            return dict(task)
        raise ValueError(f"unknown task: {task_id}")

    def stats(self, agent_id: str | None = None) -> dict[str, Any]:
        tasks = [task for task in self._load() if agent_id is None or task.get("agent_id") == agent_id]
        counts = {"pending": 0, "running": 0, "done": 0, "failed": 0}
        for task in tasks:
            counts[str(task.get("status", "pending"))] = counts.get(str(task.get("status", "pending")), 0) + 1
        pending = sorted(
            (task for task in tasks if task.get("status") == "pending"),
            key=lambda task: (int(task.get("priority", 5)), float(task.get("created_at", 0.0))),
        )
        return {**counts, "total": len(tasks), "pending_goals": [str(t["goal"]) for t in pending[:10]]}
