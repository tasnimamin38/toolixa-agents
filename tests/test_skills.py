import json

from toolixa_core.skills.coding import lint_code
from toolixa_core.skills.comms import AgentBus
from toolixa_core.skills.marketing import seo_score, virality_score
from toolixa_core.skills.psychology import hook_analysis


def test_bus_chain_is_tamper_evident(tmp_path):
    bus = AgentBus(tmp_path)
    bus.broadcast("agent-a", "fact", "deployment works")
    bus.broadcast("agent-b", "question", "which port?")
    assert bus.verify_chain() == {"valid": True, "entries": 2}
    bus_file = tmp_path / ".toolixa" / "bus.jsonl"
    tampered = bus_file.read_text(encoding="utf-8").replace("deployment", "hacked")
    bus_file.write_text(tampered, encoding="utf-8")
    report = bus.verify_chain()
    assert report["valid"] is False


def test_virality_score_is_bounded_and_deterministic():
    text = "How to double your reach in 30 days. Follow for the full playbook! #growth #marketing"
    first = virality_score(text, "instagram")
    second = virality_score(text, "instagram")
    assert first == second
    assert 0 <= first["total"] <= 100
    assert first["components"]["hook"] >= 25


def test_seo_scores_keywords_with_front_loading():
    report = seo_score("SEO basics: SEO starts with intent. SEO is a habit.", ["seo"])
    assert 0 <= report["total"] <= 100
    assert report["details"][0]["occurrences"] == 3


def test_hook_analysis_detects_triggers():
    report = hook_analysis("This secret method is trending and everyone is joining today")
    assert report["trigger_count"] >= 2


def test_lint_code_catches_python_and_json_errors():
    assert lint_code("def broken(:", "python")["ok"] is False
    assert lint_code('{"a": 1}', "json")["ok"] is True
    report = lint_code("def fine():\n    return 1\n", "python")
    assert report["ok"] is True
