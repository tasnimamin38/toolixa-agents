"""Persistent session memory: append-only JSONL with keyword recall."""

from __future__ import annotations

import json
import time
from pathlib import Path


class SessionMemory:
    """Append-only, file-backed memory scoped to one agent and one workspace."""

    def __init__(self, agent_id: str, workspace: Path) -> None:
        safe_id = "".join(char if char.isalnum() or char == "-" else "_" for char in agent_id)
        self._directory = Path(workspace) / ".toolixa" / "memory" / safe_id
        self._directory.mkdir(parents=True, exist_ok=True)
        self._file = self._directory / "sessions.jsonl"

    def append(self, role: str, content: str) -> None:
        entry = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "role": role,
            "content": content[:8000],
        }
        with self._file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def history(self, limit: int = 20) -> list[dict[str, str]]:
        if not self._file.is_file():
            return []
        entries: list[dict[str, str]] = []
        for line in self._file.read_text(encoding="utf-8").splitlines()[-limit:]:
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                entries.append(
                    {"role": str(data.get("role", "user")), "content": str(data.get("content", ""))}
                )
        return entries

    def recall(self, query: str, limit: int = 5) -> list[str]:
        keywords = [word.lower() for word in query.split() if len(word) > 3][:8]
        if not keywords:
            return []
        scored: list[tuple[int, int, str]] = []
        for index, entry in enumerate(self.history(limit=400)):
            text = entry.get("content", "")
            lowered = text.lower()
            score = sum(1 for word in keywords if word in lowered)
            if score:
                scored.append((score, index, text[:600]))
        scored.sort(key=lambda item: (-item[0], -item[1]))
        return [text for _, _, text in scored[: max(1, limit)]]
