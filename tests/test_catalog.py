import json
from pathlib import Path

from scripts.build_catalog import build_catalog, catalog_text

ROOT = Path(__file__).resolve().parents[1]


def test_catalog_contains_expert_agents_with_unique_ids_and_valid_paths():
    catalog = build_catalog(ROOT)
    agents = catalog["agents"]
    assert agents
    identifiers = {agent["id"] for agent in agents}
    assert len(identifiers) == len(agents)
    assert {
        "software-engineer",
        "code-reviewer",
        "test-engineer",
        "data-analyst",
        "api-architect",
        "research-analyst",
        "engineering-workflow",
    }.issubset(identifiers)
    for agent in agents:
        base = ROOT / agent["path"]
        assert agent["capabilities"]
        assert (base / agent["entrypoint"]).is_file()
        assert (base / agent["documentation"]).is_file()


def test_catalog_discovers_additional_agent_manifests_without_a_fixed_limit(tmp_path: Path):
    agent_dir = tmp_path / "agents" / "future-expert"
    agent_dir.mkdir(parents=True)
    (agent_dir / "main.py").write_text(
        "def build_agent():\n    return object()\n", encoding="utf-8"
    )
    (agent_dir / "README.md").write_text("# Future Expert\n", encoding="utf-8")
    manifest = {
        "schema_version": 1,
        "id": "future-expert",
        "name": "Future Expert",
        "version": "0.1.0",
        "category": "research",
        "description": "A separately registered specialist used to verify dynamic catalog discovery.",
        "entrypoint": "main.py",
        "python": ">=3.11",
        "dependencies": [],
        "capabilities": ["domain_research", "evidence_synthesis"],
        "permissions": ["workspace.read"],
        "status": "experimental",
        "documentation": "README.md",
    }
    (agent_dir / "agent.json").write_text(json.dumps(manifest), encoding="utf-8")

    catalog = build_catalog(tmp_path)

    assert [agent["id"] for agent in catalog["agents"]] == ["future-expert"]
    assert catalog["agents"][0]["capabilities"] == [
        "domain_research",
        "evidence_synthesis",
    ]


def test_committed_catalog_matches_manifest_generation():
    actual = json.loads((ROOT / "catalog/agents.json").read_text(encoding="utf-8"))
    assert actual == build_catalog(ROOT)
    assert catalog_text(ROOT).endswith("\n")
