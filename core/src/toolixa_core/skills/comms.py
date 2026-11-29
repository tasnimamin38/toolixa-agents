"""Agent bus: a hash-chained, tamper-evident shared knowledge ledger."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

GENESIS_HASH = "0" * 64


class AgentBus:
    """Append-only ledger every agent can read; entries are hash-chained."""

    def __init__(self, workspace: Path) -> None:
        directory = Path(workspace) / ".toolixa"
        directory.mkdir(parents=True, exist_ok=True)
        self._file = directory / "bus.jsonl"

    def _entries(self) -> list[dict[str, object]]:
        if not self._file.is_file():
            return []
        entries: list[dict[str, object]] = []
        expected_prev = GENESIS_HASH
        for line_number, line in enumerate(self._file.read_text(encoding="utf-8").splitlines(), start=1):
            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"corrupt Agent Bus JSON at line {line_number}") from exc
            if not isinstance(data, dict):
                raise ValueError(f"invalid Agent Bus record at line {line_number}")
            try:
                expected_seq = len(entries) + 1
                valid = (
                    type(data.get("seq")) is int
                    and data["seq"] == expected_seq
                    and data.get("prev_hash") == expected_prev
                    and data.get("hash") == self._digest(data)
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"invalid Agent Bus integrity at line {line_number}") from exc
            if not valid:
                raise ValueError(f"Agent Bus integrity failure at line {line_number}")
            entries.append(data)
            expected_prev = str(data["hash"])
        return entries

    @staticmethod
    def _digest(entry: dict[str, object]) -> str:
        payload = (
            f"{entry['seq']}|{entry['ts']}|{entry['from']}|{entry['kind']}"
            f"|{entry['content']}|{entry['prev_hash']}"
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def broadcast(self, from_agent: str, kind: str, content: str) -> dict[str, object]:
        entries = self._entries()
        prev_hash = str(entries[-1]["hash"]) if entries else GENESIS_HASH
        seq = int(entries[-1]["seq"]) + 1 if entries else 1
        entry: dict[str, object] = {
            "seq": seq,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "from": from_agent,
            "kind": kind,
            "content": content[:2000],
            "prev_hash": prev_hash,
        }
        entry["hash"] = self._digest(entry)
        with self._file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def read(self, query: str = "", limit: int = 20) -> list[dict[str, object]]:
        entries = self._entries()
        if query.strip():
            words = [word.lower() for word in query.split() if len(word) > 2]
            entries = [
                entry
                for entry in entries
                if any(word in str(entry.get("content", "")).lower() for word in words)
            ]
        return entries[-limit:]

    def verify_chain(self) -> dict[str, object]:
        try:
            entries = self._entries()
        except ValueError as exc:
            return {"valid": False, "error": str(exc)}
        return {"valid": True, "entries": len(entries)}
