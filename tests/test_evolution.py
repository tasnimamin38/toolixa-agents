"""Tests for the self-evolution layer: skills, lessons, telemetry, communication."""

from __future__ import annotations

import json
import socket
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
from toolixa_core.autonomous.llm import LLMConfig, LLMError
from toolixa_core.autonomous.tools import http_get
from toolixa_core.skills.comms import AgentBus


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


def test_skill_creation_stores_inert_artifact_but_execution_is_disabled(tmp_path: Path) -> None:
    creator = SkillCreator("tester", tmp_path)
    result = creator.create("doubler", "Doubles integers", "def double(x):\n    return x * 2\n")
    assert result["installed"] == "doubler"
    assert creator.list()[0]["name"] == "doubler"
    assert (tmp_path / ".toolixa" / "skills" / "doubler.py").is_file()

    with pytest.raises(RuntimeError, match="isolated sandbox"):
        creator.load("doubler")
    with pytest.raises(RuntimeError, match="isolated sandbox"):
        creator.call("doubler", "double", {"x": 4})


def test_skill_creation_rejects_oversized_source(tmp_path: Path) -> None:
    creator = SkillCreator("tester", tmp_path)
    with pytest.raises(ValueError, match="64 KiB"):
        creator.create("oversized_skill", "too large", "x = 1\n" * 40_000)


def test_skill_create_rejects_invalid_input(tmp_path: Path) -> None:
    creator = SkillCreator("tester", tmp_path)
    with pytest.raises(ValueError):
        creator.create("bad name", "desc", "x = 1\n")
    with pytest.raises(ValueError):
        creator.create("broken", "desc", "def broken(:\n")


def test_lessons_hash_chain_and_recall(tmp_path: Path) -> None:
    learner = SelfLearner("tester", tmp_path)
    first = learner.learn("first lesson about pricing strategy", tags=["pricing"])
    second = learner.learn("second lesson about cache invalidation")
    assert second["prev_hash"] == first["hash"]
    hits = learner.recall("cache invalidation")
    assert hits and "cache invalidation" in hits[0]["lesson"]
    assert learner.recall("pricing")[0]["tags"] == ["pricing"]


def test_lesson_ledger_rejects_corrupt_json(tmp_path: Path) -> None:
    learner = SelfLearner("tester", tmp_path)
    learner.learn("pricing lesson")
    with learner._file.open("a", encoding="utf-8") as handle:
        handle.write("{corrupt-json\n")

    with pytest.raises(ValueError, match="corrupt|integrity|invalid"):
        learner.recall("pricing")


def test_lesson_ledger_rejects_tampered_hash_chain(tmp_path: Path) -> None:
    learner = SelfLearner("tester", tmp_path)
    learner.learn("pricing lesson")
    entry = json.loads(learner._file.read_text(encoding="utf-8").splitlines()[0])
    entry["lesson"] = "tampered lesson"
    learner._file.write_text(json.dumps(entry) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="corrupt|integrity|invalid"):
        learner.recall("pricing")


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


def test_agent_bus_rejects_corrupt_json(tmp_path: Path) -> None:
    bus = AgentBus(tmp_path)
    bus.broadcast("agent-a", "note", "valid message")
    with bus._file.open("a", encoding="utf-8") as handle:
        handle.write("{corrupt-json\n")

    with pytest.raises(ValueError, match="corrupt|integrity|invalid"):
        bus.read()


def test_agent_bus_rejects_tampered_hash_chain(tmp_path: Path) -> None:
    bus = AgentBus(tmp_path)
    bus.broadcast("agent-a", "note", "valid message")
    entry = json.loads(bus._file.read_text(encoding="utf-8").splitlines()[0])
    entry["content"] = "tampered message"
    bus._file.write_text(json.dumps(entry) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="corrupt|integrity|invalid"):
        bus.read()


def test_web_fetch_rejects_private_dns_results(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[object] = []

    class DummyHeaders:
        def get_content_charset(self) -> str:
            return "utf-8"

        def get(self, key: str, default: str = "") -> str:
            return "text/plain" if key.lower() == "content-type" else default

    class DummyResponse:
        headers = DummyHeaders()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, limit: int) -> bytes:
            return b"public-looking response"

    def fake_urlopen(*args, **kwargs):
        calls.append((args, kwargs))
        return DummyResponse()

    def private_resolution(host: str, port: int, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("10.0.0.25", port))]

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    monkeypatch.setattr(socket, "getaddrinfo", private_resolution)

    with pytest.raises(ValueError, match="public"):
        http_get("https://example.com/")

    assert calls == []


def test_llm_configuration_requires_https_for_remote_endpoint() -> None:
    with pytest.raises(LLMError, match="HTTPS"):
        LLMConfig.from_env(
            {
                "TOOLIXA_LLM_API_KEY": "test-key",
                "TOOLIXA_LLM_BASE_URL": "http://llm.example/v1",
            }
        )


def test_llm_configuration_allows_loopback_http_endpoint() -> None:
    config = LLMConfig.from_env(
        {
            "TOOLIXA_LLM_API_KEY": "test-key",
            "TOOLIXA_LLM_BASE_URL": "http://127.0.0.1:11434/v1",
        }
    )
    assert config.base_url == "http://127.0.0.1:11434/v1"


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
