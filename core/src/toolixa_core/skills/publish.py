"""Publishing skill: deterministic local scheduling queue + optional direct posting."""

from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


class PublishUnavailable(RuntimeError):
    """Raised when direct posting is requested without platform credentials."""


def _queue_file(workspace: Path) -> Path:
    directory = Path(workspace) / ".toolixa"
    directory.mkdir(parents=True, exist_ok=True)
    return directory / "publish_queue.jsonl"


def schedule_post(
    workspace: Path,
    platform: str,
    content: str,
    run_at: str,
    *,
    author: str = "unknown",
) -> dict[str, Any]:
    """Append a post to the local scheduling queue (ISO 8601 run_at)."""
    entries: list[dict[str, Any]] = []
    queue = _queue_file(workspace)
    if queue.is_file():
        for line in queue.read_text(encoding="utf-8").splitlines():
            try:
                data = json.loads(line)
                if isinstance(data, dict):
                    entries.append(data)
            except json.JSONDecodeError:
                continue
    entry = {
        "id": len(entries) + 1,
        "platform": platform,
        "content": content[:5000],
        "run_at": run_at,
        "status": "scheduled",
        "author": author,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    with queue.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def due_posts(workspace: Path, *, now_iso: str | None = None) -> list[dict[str, Any]]:
    now = now_iso or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    queue = _queue_file(workspace)
    if not queue.is_file():
        return []
    due: list[dict[str, Any]] = []
    for line in queue.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict) and entry.get("status") == "scheduled" and str(entry.get("run_at", "")) <= now:
            due.append(entry)
    return due


def publish_facebook(message: str, *, page_id: str | None = None, token: str | None = None) -> dict[str, Any]:
    """Post to a Facebook Page via the Graph API. Requires credentials."""
    page_id = page_id or os.environ.get("TOOLIXA_FB_PAGE_ID")
    token = token or os.environ.get("TOOLIXA_FB_ACCESS_TOKEN")
    if not page_id or not token:
        raise PublishUnavailable(
            "direct Facebook posting needs TOOLIXA_FB_PAGE_ID and TOOLIXA_FB_ACCESS_TOKEN; "
            "otherwise use schedule_post to queue the content"
        )
    url = f"https://graph.facebook.com/v21.0/{page_id}/feed"
    data = urllib.parse.urlencode({"message": message[:5000], "access_token": token}).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.loads(response.read().decode("utf-8"))
    return {"posted": True, "platform": "facebook", "post_id": body.get("id")}
