"""Toolixa system health check: repository integrity plus optional workspace integrity.

Repository checks: every agent directory has a valid manifest, a main.py that
compiles, and the catalog entry count matches the agent directories.
Workspace checks (default: an isolated temp workspace, or --workspace PATH):
agent bus chain, lessons chain, telemetry records, and created skills.
Exits 1 when anything is broken; designed to run in CI and by operators.
"""

from __future__ import annotations

import argparse
import json
import py_compile
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core" / "src"))

from toolixa_core.autonomous.evolution import SelfLearner, validate_skill_code  # noqa: E402
from toolixa_core.skills.comms import AgentBus  # noqa: E402


def check_repo(root: Path) -> list[str]:
    problems: list[str] = []
    agents_dir = root / "agents"
    if not agents_dir.is_dir():
        return ["missing agents directory"]
    agent_dirs = sorted(d for d in agents_dir.iterdir() if d.is_dir() and (d / "main.py").is_file())
    if not agent_dirs:
        problems.append("no agent directories found")
    for directory in agent_dirs:
        manifest = directory / "agent.json"
        if not manifest.is_file():
            problems.append(f"missing manifest: {directory.name}")
            continue
        try:
            json.loads(manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"invalid manifest JSON: {directory.name}: {exc}")
        try:
            py_compile.compile(str(directory / "main.py"), doraise=True)
        except py_compile.PyCompileError as exc:
            problems.append(f"main.py does not compile: {directory.name}: {exc}")
    catalog = root / "catalog" / "agents.json"
    if not catalog.is_file():
        problems.append("missing catalog: catalog/agents.json")
    else:
        try:
            data = json.loads(catalog.read_text(encoding="utf-8"))
            entries = data.get("agents") if isinstance(data, dict) else data
            if isinstance(entries, list) and len(entries) != len(agent_dirs):
                problems.append(
                    f"catalog has {len(entries)} entries but {len(agent_dirs)} agent directories exist"
                )
        except json.JSONDecodeError as exc:
            problems.append(f"invalid catalog JSON: {exc}")
    return problems


def check_workspace(workspace: Path) -> list[str]:
    problems: list[str] = []
    bus = AgentBus(workspace).verify_chain()
    if not bus.get("valid", False):
        problems.append(f"agent bus chain broken: {bus}")
    lessons = SelfLearner("health-check", workspace).verify_chain()
    if not lessons.get("valid", False):
        problems.append(f"lessons chain broken: {lessons}")
    telemetry_dir = workspace / ".toolixa" / "telemetry"
    if telemetry_dir.is_dir():
        for path in sorted(telemetry_dir.glob("*.jsonl")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                try:
                    json.loads(line)
                except json.JSONDecodeError as exc:
                    problems.append(f"bad telemetry record {path.name}:{number}: {exc}")
    skills_dir = workspace / ".toolixa" / "skills"
    if skills_dir.is_dir():
        for path in sorted(skills_dir.glob("*.py")):
            try:
                validate_skill_code(path.read_text(encoding="utf-8"))
            except ValueError as exc:
                problems.append(f"unsafe or broken skill {path.name}: {exc}")
    return problems


def print_summary(workspace: Path) -> None:
    from toolixa_core.autonomous.evolution import RunTelemetry  # noqa: E402 - local import keeps startup lean

    telemetry_dir = workspace / ".toolixa" / "telemetry"
    paths = sorted(telemetry_dir.glob("*.jsonl")) if telemetry_dir.is_dir() else []
    if not paths:
        print("no telemetry recorded yet")
        return
    for path in paths:
        totals = RunTelemetry(path.stem, workspace).lifetime_totals()
        print(f"{path.stem}: {totals['runs']} runs, {totals['lifetime_tokens_human']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Toolixa system health check.")
    parser.add_argument("--workspace", default=None, help="workspace to verify (default: isolated temp dir)")
    parser.add_argument("--repo", default=str(ROOT), help="repository root (default: script parent)")
    parser.add_argument("--summary", action="store_true", help="print a per-agent lifetime telemetry summary")
    args = parser.parse_args()
    workspace = Path(args.workspace).resolve() if args.workspace else Path(tempfile.mkdtemp(prefix="toolixa-health-"))
    if args.summary:
        print_summary(workspace)
    problems = check_repo(Path(args.repo).resolve()) + check_workspace(workspace)
    if problems:
        print("SYSTEM HEALTH: FAIL")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("SYSTEM HEALTH: OK (repo integrity + workspace ledgers)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
