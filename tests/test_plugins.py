"""Tests for the connector plugin system."""

from __future__ import annotations

from pathlib import Path

import pytest

from toolixa_core.autonomous.plugins import PluginManager

PLUGIN_CODE = """
def lookup(query):
    return {"query": query, "result": "found-" + str(query)}


def register():
    return [
        {
            "name": "mock_lookup",
            "description": "Looks things up in a mock directory.",
            "parameters": {"query": "what to look up"},
            "handler": lookup,
        }
    ]
"""


def test_plugin_install_and_load_tools(tmp_path: Path) -> None:
    manager = PluginManager(tmp_path)
    result = manager.install("mock_directory", "A mock connector.", PLUGIN_CODE)
    assert result["installed"] == "mock_directory"
    assert manager.list()[0]["name"] == "mock_directory"
    tools = manager.load_tools()
    assert len(tools) == 1 and tools[0].name == "mock_lookup"
    assert tools[0].handler({"query": "x"}) == '{\n  "query": "x",\n  "result": "found-x"\n}'
    assert manager.errors == []


def test_plugin_duplicate_and_remove(tmp_path: Path) -> None:
    manager = PluginManager(tmp_path)
    manager.install("mock_directory", "A mock connector.", PLUGIN_CODE)
    with pytest.raises(ValueError):
        manager.install("mock_directory", "A mock connector.", PLUGIN_CODE)
    assert manager.remove("mock_directory") == {"removed": "mock_directory"}
    assert manager.list() == []
    with pytest.raises(ValueError):
        manager.remove("mock_directory")


def test_plugin_validation(tmp_path: Path) -> None:
    manager = PluginManager(tmp_path)
    with pytest.raises(ValueError):
        manager.install("bad name", "desc", PLUGIN_CODE)
    with pytest.raises(ValueError):
        manager.install("no_register", "desc", "value = 1\n")
    with pytest.raises(ValueError):
        manager.install("dangerous", "desc", "import os\n\ndef register():\n    return []\n")


def test_broken_plugin_is_skipped_with_error(tmp_path: Path) -> None:
    manager = PluginManager(tmp_path)
    manager.install("broken_plugin", "Broken on purpose.", "def register():\n    return 'not a list'\n")
    tools = manager.load_tools()
    assert tools == []
    assert manager.errors and "broken_plugin" in manager.errors[0]
