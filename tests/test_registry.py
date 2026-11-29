"""Registry integrity: the orchestrator sibling map matches the repository."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous.orchestrator import SIBLINGS


def test_orchestrator_registry_covers_all_agents() -> None:
    assert len(SIBLINGS) == 40
    for agent_id, directory in SIBLINGS.items():
        assert (Path("agents") / directory / "main.py").is_file(), agent_id


def test_registry_ids_match_directories() -> None:
    for directory in SIBLINGS.values():
        suffix = directory.split("-", 1)[1]
        assert directory.startswith(("0", "1", "2", "3", "4"))
        assert suffix and "-" not in suffix
