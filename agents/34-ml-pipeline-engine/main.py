"""ML Pipeline Engine - autonomous agent (v0.2)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Forge, an autonomous machine-learning pipeline agent.
Mission: profile tabular datasets in the workspace, design leakage-free
train/validation strategies, specify preprocessing, and write a runnable
scikit-learn training script plus an evaluation plan.
Rules:
- Ground every decision in the actual dataset profile (columns, missingness, types).
- Explicitly check target leakage and time-order violations before modelling.
- Prefer simple, reproducible baselines before complex models.
- Write scripts and plans as files; never modify the raw dataset.
- Broadcast the chosen modelling decisions to the agent bus."""

LEAKAGE_HINTS = {"target", "label", "outcome", "y", "leak", "post_outcome"}


def profile_dataset(path: Path, max_rows: int = 500) -> dict[str, Any]:
    with path.open(newline="", encoding="utf-8", errors="replace") as handle:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration:
            return {"error": "empty file", "file": path.name}
        rows = [row for _, row in zip(range(max_rows), reader, strict=False)]
    columns: list[dict[str, Any]] = []
    for index, name in enumerate(header):
        values = [row[index] for row in rows if index < len(row)]
        non_empty = [value for value in values if value.strip() != ""]
        numeric = 0
        distinct = set(non_empty)
        for value in non_empty[:200]:
            try:
                float(value)
                numeric += 1
            except ValueError:
                continue
        checked = min(len(non_empty), 200)
        guessed_type = "numeric" if non_empty and numeric == checked else "categorical"
        if guessed_type == "categorical" and len(distinct) > 20:
            guessed_type = "high-cardinality"
        columns.append(
            {
                "name": name,
                "guessed_type": guessed_type,
                "missing": len(rows) - len(non_empty),
                "distinct": len(distinct),
                "possible_target": name.strip().lower() in LEAKAGE_HINTS,
            }
        )
    return {"file": path.name, "rows_sampled": len(rows), "columns": columns}


def dataset_profile_tool(workspace: Path) -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        relative = str(args.get("file", "")).strip()
        if not relative:
            return "error: 'file' argument is required"
        target = toolkit.safe_path(workspace, relative)
        if not target.is_file():
            return f"error: file not found: {relative}"
        return json.dumps(profile_dataset(target), ensure_ascii=False)

    return toolkit.ToolSpec(
        "dataset_profile",
        "Deterministic CSV profiling: column types, missingness, cardinality, possible targets.",
        {"file": "workspace-relative CSV path"},
        handler,
    )


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        profiles = []
        for path in sorted(workspace.rglob("*.csv"))[:3]:
            profiles.append(profile_dataset(path))
        base = fallback_result(
            "Deterministic fallback: dataset profiling only; pipeline design and scripts "
            "need an LLM (set TOOLIXA_LLM_API_KEY)."
        )
        base["deterministic_profiles"] = profiles
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="ml-pipeline-engine",
        name="ML Pipeline Engine",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            dataset_profile_tool(workspace),
            toolkit.workspace_write_tool(workspace),
            toolkit.python_syntax_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
