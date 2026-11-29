"""Tests for the self-evolution layer: skills, lessons, telemetry, communication."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from toolixa_core.autonomous.agent import AutonomousAgent, fallback_result
from toolixa_core.autonomous.evolution import (
    RunTelemetry,
    SelfLearner,
    SkillCreator,
    WebCache,
    WebLearner,
    format_tokens,
    token_run_limit,
    validate_skill_code,
)
from toolixa_core.autonomous.evolution import fetch_with_retry
from toolixa_core.autonomous.llm import backoff_seconds
from toolixa_core.autonomous.memory import SessionMemory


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
    assert creator.list()[0]["version"] == 1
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


def test_skill_duplicate_rejected_and_update_bumps_version(tmp_path: Path) -> None:
    creator = SkillCreator("tester", tmp_path)
    creator.create("doubler", "Doubles integers", "def double(x):\n    return x * 2\n")
    with pytest.raises(ValueError):
        creator.create("doubler", "Doubles integers", "def double(x):\n    return x * 3\n")
    result = creator.update("doubler", "def double(x):\n    return x * 4\n", "stronger doubling")
    assert result["version"] == 2
    assert result["archived_versions"] == 1
    assert creator.history("doubler")[0]["changelog"] == "stronger doubling"
    archive = tmp_path / ".toolixa" / "skills" / "history" / "doubler.v1.py"
    assert archive.is_file()
    module = creator.load("doubler")
    assert module.double(2) == 8


def test_skill_validator_allows_safe_and_rejects_dangerous() -> None:
    validate_skill_code("import json\nimport math\n\nvalue = math.sqrt(4)\n")
    with pytest.raises(ValueError):
        validate_skill_code("import os\n")
    with pytest.raises(ValueError):
        validate_skill_code("import subprocess\n")
    with pytest.raises(ValueError):
        validate_skill_code("value = eval('1')\n")
    with pytest.raises(ValueError):
        validate_skill_code("value = (1).__class__\n")
    with pytest.raises(ValueError):
        validate_skill_code("value = __import__('os')\n")


def test_backoff_seconds() -> None:
    assert backoff_seconds(0, None) == 0.5
    assert backoff_seconds(1, None) == 1.0
    assert backoff_seconds(2, None) == 2.0
    assert backoff_seconds(10, None) == 8.0
    assert backoff_seconds(1, "3") == 3.0
    assert backoff_seconds(1, "junk") == 1.0


def test_lessons_hash_chain_and_recall(tmp_path: Path) -> None:
    learner = SelfLearner("tester", tmp_path)
    first = learner.learn("first lesson about pricing strategy", tags=["pricing"])
    second = learner.learn("second lesson about cache invalidation")
    assert second["prev_hash"] == first["hash"]
    hits = learner.recall("cache invalidation")
    assert hits and "cache invalidation" in hits[0]["lesson"]
    assert learner.recall("pricing")[0]["tags"] == ["pricing"]
    assert learner.verify_chain() == {"valid": True, "entries": 2}


def test_learner_verify_chain_detects_tampering(tmp_path: Path) -> None:
    learner = SelfLearner("tester", tmp_path)
    learner.learn("lesson one")
    learner.learn("lesson two")
    path = tmp_path / ".toolixa" / "learned" / "lessons.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    tampered = json.loads(lines[0])
    tampered["lesson"] = "rewritten by an attacker"
    lines[0] = json.dumps(tampered, ensure_ascii=False)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert learner.verify_chain()["valid"] is False


def test_lesson_dedup(tmp_path: Path) -> None:
    learner = SelfLearner("tester", tmp_path)
    learner.learn("cache results improve latency")
    repeat = learner.learn("cache results improve latency")
    assert repeat["duplicate"] is True
    assert len(learner._entries()) == 1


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


def test_web_cache_roundtrip_and_expiry(tmp_path: Path) -> None:
    cache = WebCache(tmp_path, ttl_seconds=60)
    cache.put("https://example.com/page", "cached body")
    assert cache.get("https://example.com/page") == "cached body"
    expired = WebCache(tmp_path, ttl_seconds=0)
    assert expired.get("https://example.com/page") is None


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


def test_agent_run_learns_reports_and_traces(tmp_path: Path) -> None:
    agent = make_agent("evolver-a", tmp_path)
    result = agent.run("Summarise the quarterly report data")
    assert result["status"] == "succeeded"
    assert result["evolution"]["learned"] is True
    assert result["evolution"]["total_lessons"] >= 1
    assert result["telemetry"]["runtime_seconds"] >= 0
    assert agent.learner.recall("quarterly report")
    traces = list((tmp_path / ".toolixa" / "traces" / "evolver-a").glob("*.json"))
    assert len(traces) == 1
    trace = json.loads(traces[0].read_text(encoding="utf-8"))
    assert trace["request_id"] == result["request_id"]
    assert trace["goal"] == "Summarise the quarterly report data"
    second = agent.run("Summarise the quarterly report data again")
    assert second["evolution"]["total_lessons"] >= 2
    assert len(list((tmp_path / ".toolixa" / "traces" / "evolver-a").glob("*.json"))) == 2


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
        "skill_update",
        "skill_history",
        "skill_export",
        "skill_import",
        "skill_list",
        "skill_run",
        "lesson_save",
        "lesson_recall",
        "evolution_status",
        "web_learn",
        "learn_from_web",
        "bus_send",
        "bus_inbox",
        "peer_list",
        "telemetry_report",
    }
    names = {tool.name for tool in [agent.registry.get(name) for name in expected] if tool is not None}
    assert expected <= names


def test_memory_recall_ranks_by_keyword_overlap(tmp_path: Path) -> None:
    memory = SessionMemory("mem-tester", tmp_path)
    memory.append("user", "prepare the quarterly pricing summary with margins")
    memory.append("assistant", "a poem about the sea and the wind")
    hits = memory.recall("quarterly pricing summary", limit=2)
    assert hits and "quarterly pricing summary" in hits[0]
    assert all("sea" not in hit for hit in hits)


def test_token_run_limit_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOOLIXA_MAX_RUN_TOKENS", "1")
    agent = make_agent("evolver-budget", tmp_path)
    result = agent.run("Check the token budget guard")
    assert result["status"] == "succeeded"
    assert "token_budget_warning" not in result  # fallback runs use no tokens
    monkeypatch.setenv("TOOLIXA_MAX_RUN_TOKENS", "not-a-number")
    assert token_run_limit() == 0


def test_skill_export_import_roundtrip(tmp_path: Path) -> None:
    creator_a = SkillCreator("exporter", tmp_path / "ws-a")
    creator_a.create("doubler", "Doubles integers", "def double(x):\n    return x * 2\n")
    bundle = creator_a.export("doubler")
    creator_b = SkillCreator("importer", tmp_path / "ws-b")
    result = creator_b.import_bundle(bundle)
    assert result["installed"] == "doubler"
    module = creator_b.load("doubler")
    assert module.double(3) == 6
    with pytest.raises(ValueError):
        creator_b.import_bundle({"code": "x = 1\n"})


def test_fetch_with_retry_rejects_bad_scheme() -> None:
    with pytest.raises(ValueError):
        fetch_with_retry("ftp://example.com/file", attempts=1)
