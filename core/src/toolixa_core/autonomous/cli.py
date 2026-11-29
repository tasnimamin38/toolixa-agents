"""Shared command-line entrypoint for Toolixa agents."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from toolixa_core.autonomous.agent import AutonomousAgent

AgentFactory = Callable[[Path], AutonomousAgent]


def run_cli(build_agent: AgentFactory) -> None:
    parser = argparse.ArgumentParser(description="Run a Toolixa autonomous agent.")
    parser.add_argument("--goal", help="goal for the agent")
    parser.add_argument("--input-json", help="literal JSON object with a 'goal' key and optional 'context'")
    parser.add_argument("--workspace", default=".", help="workspace directory (default: current directory)")
    parser.add_argument("--no-deep-think", action="store_true", help="skip the planning pass")
    args = parser.parse_args()

    goal = args.goal or ""
    context: dict[str, object] | None = None
    if args.input_json:
        data = json.loads(args.input_json)
        if not isinstance(data, dict):
            parser.error("--input-json must be a JSON object")
        goal = str(data.get("goal", goal))
        if isinstance(data.get("context"), dict):
            context = data["context"]
    if not goal and not sys.stdin.isatty():
        goal = sys.stdin.read().strip()
    if not goal:
        parser.error("a non-empty goal is required (--goal or --input-json)")

    agent = build_agent(Path(args.workspace).expanduser().resolve())
    result = agent.run(goal, context, deep_think=not args.no_deep_think)
    print(json.dumps(result, ensure_ascii=False, indent=2))
