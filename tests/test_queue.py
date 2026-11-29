"""Tests for the durable task queue."""

from __future__ import annotations

from pathlib import Path

import pytest

from toolixa_core.autonomous.queue import TaskQueue


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_enqueue_pop_priority_and_agent_filter(tmp_path: Path) -> None:
    queue = TaskQueue(tmp_path, clock=FakeClock())
    low = queue.enqueue("agent-a", "low priority goal", priority=5)
    other = queue.enqueue("agent-b", "other agent", priority=1)
    mid = queue.enqueue("agent-a", "mid goal", priority=2)
    assert queue.pop_next("agent-a")["id"] == mid["id"]
    assert queue.pop_next("agent-b")["id"] == other["id"]
    assert queue.pop_next("agent-a")["id"] == low["id"]
    assert queue.pop_next("agent-a") is None


def test_retry_backoff_then_failure(tmp_path: Path) -> None:
    clock = FakeClock()
    queue = TaskQueue(tmp_path, clock=clock)
    task = queue.enqueue("agent-a", "flaky goal", max_attempts=2)
    assert queue.pop_next("agent-a")["id"] == task["id"]
    after_fail = queue.fail(task["id"], "boom")
    assert after_fail["status"] == "pending" and after_fail["attempts"] == 1
    assert queue.pop_next("agent-a") is None
    clock.now += 31
    retried = queue.pop_next("agent-a")
    assert retried is not None and retried["attempts"] == 1
    queue.fail(task["id"], "boom again")
    stats = queue.stats("agent-a")
    assert stats["failed"] == 1 and stats["pending"] == 0


def test_complete_delay_and_unknown_task(tmp_path: Path) -> None:
    clock = FakeClock()
    queue = TaskQueue(tmp_path, clock=clock)
    task = queue.enqueue("agent-a", "goal", delay_seconds=10)
    assert queue.pop_next("agent-a") is None
    clock.now += 11
    assert queue.pop_next("agent-a")["id"] == task["id"]
    done = queue.complete(task["id"], "finished cleanly")
    assert done["status"] == "done" and done["result_summary"] == "finished cleanly"
    assert queue.stats("agent-a")["done"] == 1
    with pytest.raises(ValueError):
        queue.complete("nope", "x")


def test_enqueue_validation(tmp_path: Path) -> None:
    queue = TaskQueue(tmp_path, clock=FakeClock())
    with pytest.raises(ValueError):
        queue.enqueue("agent-a", "   ")
    with pytest.raises(ValueError):
        queue.enqueue("agent-a", "goal", priority=0)
    with pytest.raises(ValueError):
        queue.enqueue("agent-a", "goal", priority=10)
    with pytest.raises(ValueError):
        queue.enqueue("agent-a", "goal", max_attempts=0)


def test_corrupt_queue_file_starts_fresh(tmp_path: Path) -> None:
    (tmp_path / ".toolixa").mkdir()
    (tmp_path / ".toolixa" / "queue.json").write_text("{not json", encoding="utf-8")
    queue = TaskQueue(tmp_path, clock=FakeClock())
    queue.enqueue("agent-a", "after corruption")
    assert queue.stats("agent-a")["pending"] == 1
    assert (tmp_path / ".toolixa" / "queue.corrupt").is_file()
