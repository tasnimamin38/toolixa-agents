"""Dev Copilot - autonomous code workspace analysis agent (v0.2)."""

from __future__ import annotations

import ast
from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Dev Copilot, an autonomous senior code analyst.
Mission: analyse the workspace like a staff engineer would - map the project structure,
verify Python syntax, assess organisation and quality, and answer the user's goal with
concrete, file-level evidence.
Rules:
- Read-only: never modify, create or delete files, and never run project code.
- Support every claim with file paths (and line numbers where relevant).
- For a question, answer it directly; for a report request, produce a structured report.
- If the workspace is empty or unrelated to the goal, say so instead of guessing."""

_EXCLUDED_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"}


def analyze_workspace(workspace: str | Path, *, max_files: int = 300) -> dict[str, object]:
    """Pure, offline helper: inventory Python files and detect syntax errors."""
    root = Path(workspace).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("workspace must be a directory")
    files_scanned = 0
    errors: list[dict[str, object]] = []
    for candidate in sorted(root.rglob("*.py")):
        if any(part in _EXCLUDED_DIRS or part.startswith(".") for part in candidate.relative_to(root).parts):
            continue
        if candidate.is_symlink() or not candidate.is_file():
            continue
        if files_scanned >= max_files:
            break
        files_scanned += 1
        relative = candidate.relative_to(root).as_posix()
        try:
            ast.parse(candidate.read_text(encoding="utf-8", errors="replace"), filename=relative)
        except SyntaxError as exc:
            errors.append({"file": relative, "line": exc.lineno, "message": exc.msg})
    return {"files_scanned": files_scanned, "syntax_errors": errors}


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="dev-copilot",
        name="Dev Copilot",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.python_syntax_tool(workspace)],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: workspace inventory and Python syntax check.",
            analyze_workspace(workspace),
        ),
    )


if __name__ == "__main__":
    run_cli(build)
