"""Tests for operator approval gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from toolixa_core.autonomous.approvals import ApprovalGate


def test_off_mode_allows_everything(tmp_path: Path) -> None:
    gate = ApprovalGate(tmp_path, "agent-a", mode="off")
    assert gate.inspect("delegate", "{}") is None


def test_risky_mode_gates_only_risky_tools(tmp_path: Path) -> None:
    gate = ApprovalGate(tmp_path, "agent-a", mode="risky")
    assert gate.inspect("file_read", "{}") is None
    message = gate.inspect("delegate", '{"agent_id": "dev-copilot"}')
    assert message is not None and "approval" in message
    pending = gate.list_pending()
    assert len(pending) == 1 and pending[0]["tool"] == "delegate"


def test_approve_with_remember_allows_later_calls(tmp_path: Path) -> None:
    gate = ApprovalGate(tmp_path, "agent-a", mode="risky")
    assert gate.inspect("publish_facebook", "{}") is not None
    request_id = gate.list_pending()[0]["id"]
    gate.approve(request_id, remember=True)
    assert gate.inspect("publish_facebook", "{}") is None


def test_deny_blocks_retries(tmp_path: Path) -> None:
    gate = ApprovalGate(tmp_path, "agent-a", mode="risky")
    gate.inspect("delegate", "{}")
    request_id = gate.list_pending()[0]["id"]
    gate.deny(request_id, remember=True)
    message = gate.inspect("delegate", "{}")
    assert message is not None and "denied" in message


def test_all_mode_and_env_tool_list(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TOOLIXA_APPROVAL_TOOLS", "web_fetch, sql_query")
    gate = ApprovalGate(tmp_path, "agent-a", mode="all")
    assert gate.inspect("file_read", "{}") is not None
    other = ApprovalGate(tmp_path, "agent-a", mode="risky")
    assert other.inspect("web_fetch", "{}") is not None
    assert other.inspect("file_read", "{}") is None


def test_unknown_request_raises(tmp_path: Path) -> None:
    gate = ApprovalGate(tmp_path, "agent-a", mode="risky")
    with pytest.raises(ValueError):
        gate.approve("missing")
