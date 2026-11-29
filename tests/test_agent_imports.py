"""Every agent main.py must import cleanly and build an agent."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

AGENTS_ROOT = Path(__file__).resolve().parents[1] / "agents"


def agent_mains() -> list[Path]:
    return sorted(AGENTS_ROOT.glob("*/main.py"))


@pytest.mark.parametrize("path", agent_mains(), ids=lambda path: path.parent.name)
def test_agent_imports_and_builds(path: Path, tmp_path: Path) -> None:
    spec = importlib.util.spec_from_file_location(f"toolixa_agent_{path.parent.name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    workspace = tmp_path / "ws"
    workspace.mkdir()
    agent = module.build(workspace)
    assert agent.agent_id
    assert agent.name
