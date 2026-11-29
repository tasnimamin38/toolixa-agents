"""Deterministic, offline skill functions reused as tools and as fallbacks."""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from toolixa_core.autonomous.tools import (
    PRIVATE_KEY,
    RISKY_EVAL,
    SECRET_ASSIGNMENT,
    SHELL_TRUE,
    TEXT_SUFFIXES,
    http_get,
    strip_html,
)

EXCLUDED_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", ".toolixa"}

_HREF = re.compile(r"""href=["']([^"'#]+)["']""")


def iter_text_files(workspace: Path, max_files: int = 300) -> Iterator[Path]:
    count = 0
    for path in sorted(workspace.rglob("*")):
        parts = path.relative_to(workspace).parts
        if any(part in EXCLUDED_DIRS or part.startswith(".") for part in parts):
            continue
        if path.is_file() and path.suffix in TEXT_SUFFIXES:
            yield path
            count += 1
            if count >= max_files:
                return


def inventory_and_syntax(workspace: Path) -> dict[str, Any]:
    files: list[str] = []
    errors: list[dict[str, Any]] = []
    for path in iter_text_files(workspace):
        relative = path.relative_to(workspace).as_posix()
        files.append(relative)
        if path.suffix == ".py":
            try:
                ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=relative)
            except SyntaxError as exc:
                errors.append({"file": relative, "line": exc.lineno, "message": exc.msg})
    return {"file_count": len(files), "files": files[:200], "syntax_errors": errors}


def scan_secrets(workspace: Path) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    for path in iter_text_files(workspace):
        relative = path.relative_to(workspace).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            kinds: list[str] = []
            if SECRET_ASSIGNMENT.search(line):
                kinds.append("secret-assignment")
            if PRIVATE_KEY.search(line):
                kinds.append("private-key")
            if RISKY_EVAL.search(line):
                kinds.append("eval-exec")
            if SHELL_TRUE.search(line):
                kinds.append("shell-true")
            if kinds:
                findings.append({"file": relative, "line": number, "kinds": kinds})
    return {"finding_count": len(findings), "findings": findings[:200]}


def keyword_retrieve(workspace: Path, query: str, limit: int = 5) -> list[dict[str, Any]]:
    keywords = [word.lower() for word in query.split() if len(word) > 3][:8]
    hits: list[dict[str, Any]] = []
    for path in iter_text_files(workspace):
        relative = path.relative_to(workspace).as_posix()
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for start in range(0, len(lines), 4):
            window = "\n".join(lines[start : start + 4])
            lowered = window.lower()
            if keywords and any(word in lowered for word in keywords):
                hits.append(
                    {
                        "source": relative,
                        "lines": f"{start + 1}-{min(start + 4, len(lines))}",
                        "text": window.strip()[:600],
                    }
                )
                if len(hits) >= limit:
                    return hits
    return hits


def profile_csv(path: Path) -> dict[str, Any]:
    import csv as csv_module

    with path.open(newline="", encoding="utf-8", errors="replace") as handle:
        reader = csv_module.reader(handle)
        rows = [row for _, row in zip(range(200), reader, strict=False)]
    if not rows:
        return {"columns": [], "rows": 0}
    header = rows[0]
    numeric: dict[int, list[float]] = {}
    for row in rows[1:]:
        for index, cell in enumerate(row):
            try:
                numeric.setdefault(index, []).append(float(cell))
            except ValueError:
                continue
    stats = {}
    for index, values in numeric.items():
        if values:
            name = header[index] if index < len(header) else f"col{index}"
            stats[name] = {
                "n": len(values),
                "min": min(values),
                "max": max(values),
                "mean": sum(values) / len(values),
            }
    return {"columns": header, "rows_sampled": len(rows) - 1, "numeric_stats": stats}


def fetch_page_text(url: str, *, raw: bool = False) -> str:
    return http_get(url, raw=raw)


def extract_links(html_text: str) -> list[str]:
    return list(dict.fromkeys(_HREF.findall(html_text)))


def page_text_and_links(url: str) -> dict[str, Any]:
    raw_html = http_get(url, raw=True)
    return {"text": strip_html(raw_html)[:4000], "links": extract_links(raw_html)[:40]}


def fallback_result(note: str, data: Any = None) -> dict[str, Any]:
    """Standard result shape for the deterministic (no-LLM) fallback path."""

    answer = note
    if data is not None:
        answer = note + "\n\n" + json.dumps(data, ensure_ascii=False, indent=2)
    return {
        "status": "succeeded",
        "mode": "deterministic-fallback",
        "note": note,
        "answer": answer,
        "data": data,
        "plan": None,
        "steps": [],
        "usage": {},
    }
