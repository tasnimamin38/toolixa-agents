"""Tests for the self-evolution layer: skills, lessons, telemetry, communication."""

from __future__ import annotations

from pathlib import Path

import pytest

from toolixa_core.autonomous.agent import AutonomousAgent, fallback_result
from toolixa_core.autonomous.evolution import (
    RunTelemetry,
    SelfLearner,
    SkillCreator,
    WebLearner,
    format_tokens,
)


def make_agent(agent_id: str, tmp_path: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id=agent_id,
        name="Test Evolver",
        persona="Testing evolution.",
        tools=[],
        workspace=tmp_path,
        fallback=lambda goal, context: fallback_result("ok: " + goal),
        use_memory=False,
    )


def test_skill_create_install_load_and_run(tmp_path: Path) -> None:
    creator = SkillCreator("tester", tmp_path)
    result = creator.create("doubler", "Doubles integers", "def double(x):\n    return x * 2\n")
    assert result["installed"] == "doubler"
    assert creator.list()[0]["name"] == "doubler"
    module = creator.load("doubler")
    assert module.double(4) == 8


def test_skill_create_rejects_invalid_input(tmp_path: Path) -> None:
    creator = SkillCreator("tester", tmp_path)
    with pytest.raises(ValueError):
        creator.create("bad name", "desc", "x = 1\n")
    with pytest.raises(ValueError):
        creator.create("broken", "desc", "def broken(:\n")
    with pytest.raises(ValueError):
        creator.create("danger", "desc", "import subprocess\n")


def test_lessons_hash_chain_and_recall(tmp_path: Path) -> None:
    learner = SelfLearner("tester", tmp_path)
    first = learner.learn("first lesson about pricing strategy", tags=["pricing"])
    second = learner.learn("second lesson about cache invalidation")
    assert second["prev_hash"] == first["hash"]
    hits = learner.recall("cache invalidation")
    assert hits and "cache invalidation" in hits[0]["lesson"]
    assert learner.recall("pricing")[0]["tags"] == ["pricing"]


def test_learn_from_task_distills_lesson(tmp_path: Path) -> None:
    learner = SelfLearner("tester", tmp_path)
    entry = learner.learn_from_task(
        goal="Write a pricing analysis for the spring campaign",
        answer="done",
        plan=["scan the data", "compute margins", "draft the report"],
        tool_names=["csv_read"],
        elapsed_seconds=1.5,
        status="succeeded",
    )
    assert entry["kind"] == "task"
    assert "pricing" in entry["lesson"]
    status = learner.evolution_status(2)
    assert status["skills_created"] == 2
    assert status["evolution_level"] >= 1


def test_learn_from_source_distills_web_text(tmp_path: Path) -> None:
    learner = SelfLearner("tester", tmp_path)
    web = WebLearner(learner)
    entry = web.learn_from_source(
        title="Cache guide",
        text=(
            "<p>Caching works because repeated requests are served from memory. "
            "You should cache expensive results. Invalidations are hard.</p>"
        ),
        url="https://example.com/cache",
    )
    assert entry["kind"] == "web"
    assert entry["source"] == "https://example.com/cache"
    assert learner.recall("cache")


def test_format_tokens() -> None:
    assert format_tokens(950) == "950 tokens"
    assert format_tokens(12_500) == "12.50k tokens"
    assert format_tokens(3_400_000) == "3.40m tokens"


def test_telemetry_tracks_and_persists(tmp_path: Path) -> None:
    telemetry = RunTelemetry("tester", tmp_path)
    telemetry.observe_llm({"prompt_tokens": 900, "completion_tokens": 100})
    telemetry.observe_llm({"prompt_tokens": 1000, "completion_tokens": 500})
    report = telemetry.report()
    assert report["total_tokens"] == 2500
    assert report["total_tokens_human"] == "2.50k tokens"
    assert report["llm_calls"] == 2
    telemetry.persist("req-1", "succeeded")
    lifetime = RunTelemetry("tester", tmp_path).lifetime_totals()
    assert lifetime["runs"] == 1
    assert lifetime["lifetime_tokens"] == 2500


def test_agent_run_learns_and_reports_telemetry(tmp_path: Path) -> None:
    agent = make_agent("evolver-a", tmp_path)
    result = agent.run("Summarise the quarterly report data")
    assert result["status"] == "succeeded"
    assert result["evolution"]["learned"] is True
    assert result["evolution"]["total_lessons"] >= 1
    assert result["telemetry"]["runtime_seconds"] >= 0
    assert agent.learner.recall("quarterly report")
    second = agent.run("Summarise the quarterly report data again")
    assert second["evolution"]["total_lessons"] >= 2


def test_agents_communicate_over_bus(tmp_path: Path) -> None:
    agent_a = make_agent("evolver-a", tmp_path)
    agent_b = make_agent("evolver-b", tmp_path)
    sent = agent_a.registry.get("bus_send")
    assert sent is not None
    sent.handler({"message": "pricing data ready for review", "kind": "handoff"})
    inbox = agent_b.registry.get("bus_inbox")
    assert inbox is not None
    out = inbox.handler({"query": "pricing"})
    assert "pricing data ready for review" in out


def test_evolution_tools_present_on_every_agent(tmp_path: Path) -> None:
    agent = make_agent("evolver-c", tmp_path)
    expected = {
        "skill_create",
        "skill_list",
        "skill_run",
        "lesson_save",
        "lesson_recall",
        "evolution_status",
        "web_learn",
        "learn_from_web",
        "bus_send",
        "bus_inbox",
        "telemetry_report",
    }
    names = {tool.name for tool in [agent.registry.get(name) for name in expected] if tool is not None}
    assert expected <= names
