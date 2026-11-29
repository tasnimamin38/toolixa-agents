"""Operator approval gates: risky tool calls pause until an operator decides.

Set TOOLIXA_APPROVAL_MODE to "off", "risky" (default) or "all". Extra tool names
can be gated with TOOLIXA_APPROVAL_TOOLS (comma-separated). Decisions live in
.toolixa/approvals.json; approving with remember=True whitelists the tool for
that agent, so the operator only has to decide once.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import uuid4

DEFAULT_RISKY_TOOLS = {"delegate", "publish_facebook", "schedule_post", "desktop_control"}
MAX_REQUESTS = 200
MAX_PREVIEW = 300


class ApprovalGate:
    """Records approval requests and decides whether a tool call may proceed."""

    def __init__(
        self,
        workspace: Path,
        agent_id: str,
        *,
        mode: str | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.workspace = Path(workspace)
        self.agent_id = str(agent_id)
        self._path = self.workspace / ".toolixa" / "approvals.json"
        self._clock = clock
        self._mode = (mode or os.environ.get("TOOLIXA_APPROVAL_MODE") or "risky").strip().lower()
        extra = {name.strip() for name in os.environ.get("TOOLIXA_APPROVAL_TOOLS", "").split(",") if name.strip()}
        self._risky = set(DEFAULT_RISKY_TOOLS) | extra

    @property
    def mode(self) -> str:
        return self._mode

    def _load(self) -> dict[str, Any]:
        empty: dict[str, Any] = {"requests": [], "remembered": []}
        if not self._path.is_file():
            return empty
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return empty
        if not isinstance(data, dict):
            return empty
        requests = data.get("requests") if isinstance(data.get("requests"), list) else []
        remembered = data.get("remembered") if isinstance(data.get("remembered"), list) else []
        return {
            "requests": [dict(r) for r in requests if isinstance(r, dict)],
            "remembered": [dict(r) for r in remembered if isinstance(r, dict)],
        }

    def _save(self, data: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def inspect(self, tool_name: str, args_preview: str = "") -> str | None:
        """None when the call may proceed; otherwise an observation message."""
        if self._mode == "off":
            return None
        gated = self._mode == "all" or tool_name in self._risky
        if not gated:
            return None
        data = self._load()
        now = self._clock()
        for entry in data["remembered"]:
            if entry.get("agent_id") == self.agent_id and entry.get("tool") == tool_name:
                if str(entry.get("decision")) == "approved":
                    return None
                return (
                    f"error: tool '{tool_name}' was denied by the operator. Do not retry it; "
                    "choose another approach or finish."
                )
        request = {
            "id": uuid4().hex[:12],
            "agent_id": self.agent_id,
            "tool": str(tool_name),
            "args_preview": str(args_preview)[:MAX_PREVIEW],
            "status": "pending",
            "created_at": now,
            "decided_at": None,
        }
        data["requests"].append(request)
        self._prune(data)
        self._save(data)
        return (
            f"error: tool '{tool_name}' requires operator approval. Approval request {request['id']} "
            "is pending; do not retry this call. Continue with other work or finish, and note "
            "that the task is paused on operator approval."
        )

    @staticmethod
    def _prune(data: dict[str, Any]) -> None:
        requests = data["requests"]
        if len(requests) > MAX_REQUESTS:
            decided = [r for r in requests if r.get("status") != "pending"]
            for request in decided[: len(requests) - MAX_REQUESTS]:
                requests.remove(request)

    def _decide(self, request_id: str, status: str, remember: bool) -> dict[str, Any]:
        data = self._load()
        for request in data["requests"]:
            if request.get("id") == request_id:
                request["status"] = status
                request["decided_at"] = self._clock()
                if remember:
                    data["remembered"].append(
                        {
                            "agent_id": request.get("agent_id"),
                            "tool": request.get("tool"),
                            "decision": status,
                            "decided_at": request["decided_at"],
                        }
                    )
                self._save(data)
                return dict(request)
        raise ValueError(f"unknown approval request: {request_id}")

    def approve(self, request_id: str, *, remember: bool = False) -> dict[str, Any]:
        return self._decide(request_id, "approved", remember)

    def deny(self, request_id: str, *, remember: bool = False) -> dict[str, Any]:
        return self._decide(request_id, "denied", remember)

    def list_pending(self, agent_id: str | None = None) -> list[dict[str, Any]]:
        return [
            request
            for request in self._load()["requests"]
            if request.get("status") == "pending" and (agent_id is None or request.get("agent_id") == agent_id)
        ]

    def requests(self) -> list[dict[str, Any]]:
        return self._load()["requests"]
