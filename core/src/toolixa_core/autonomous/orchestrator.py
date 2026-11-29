"""Local multi-agent delegation: run sibling Toolixa agents as JSON CLIs."""

from __future__ import annotations

import json
import os
import subprocess  # noqa: S404 - only used for fixed local sibling scripts, never a shell
import sys
from pathlib import Path
from typing import Any

from toolixa_core.autonomous.tools import ToolSpec

SIBLINGS: dict[str, str] = {
    "dev-copilot": "01-dev-copilot",
    "aegis-security": "02-aegis-security",
    "task-orchestrator": "03-task-orchestrator",
    "rag-chatbot": "04-rag-chatbot",
    "content-maestro": "05-content-maestro",
    "web-scraper": "06-web-scraper",
    "code-reviewer": "07-code-reviewer",
    "data-analyst": "08-data-analyst",
    "research-scout": "09-research-scout",
    "doc-scribe": "10-doc-scribe",
    "test-smith": "11-test-smith",
    "polyglot-translator": "12-polyglot-translator",
    "meeting-minutes": "13-meeting-minutes",
    "email-drafter": "14-email-drafter",
    "sql-sage": "15-sql-sage",
    "learning-coach": "16-learning-coach",
    "project-manager": "17-project-manager",
    "api-integrator": "18-api-integrator",
    "diagram-architect": "19-diagram-architect",
    "release-manager": "20-release-manager",
    "threat-intel": "21-threat-intel",
    "vuln-triage": "22-vuln-triage",
    "incident-responder": "23-incident-responder",
    "compliance-auditor": "24-compliance-auditor",
    "code-architect": "25-code-architect",
    "polyglot-coder": "26-polyglot-coder",
    "social-media-manager": "27-social-media-manager",
    "seo-optimizer": "28-seo-optimizer",
    "script-studio": "29-script-studio",
    "desktop-automation": "30-desktop-automation",
    "legal-contract-counsel": "31-legal-contract-counsel",
    "quant-research": "32-quant-research",
    "bio-sequence-analyst": "33-bio-sequence-analyst",
    "ml-pipeline-engine": "34-ml-pipeline-engine",
    "smart-contract-auditor": "35-smart-contract-auditor",
    "systems-simulator": "36-systems-simulator",
    "game-developer": "37-game-developer",
    "knowledge-graph-builder": "38-knowledge-graph-builder",
    "digital-forensics": "39-digital-forensics",
    "supply-chain-auditor": "40-supply-chain-auditor",
}


def delegate_tool(agents_root: Path, workspace: Path, *, timeout_seconds: float = 300.0) -> ToolSpec:
    """A tool that dispatches a sub-goal to a sibling agent and returns its answer."""

    def handler(args: dict[str, Any]) -> str:
        agent_id = str(args.get("agent_id", "")).strip()
        goal = str(args.get("goal", "")).strip()
        folder = SIBLINGS.get(agent_id)
        if folder is None:
            return "error: unknown agent id. Known agents: " + ", ".join(sorted(SIBLINGS))
        if not goal:
            return "error: empty goal"
        script = agents_root / folder / "main.py"
        if not script.is_file():
            return f"error: missing agent script: {script.name}"
        environment = dict(os.environ)
        core_src = agents_root.parent / "core" / "src"
        environment["PYTHONPATH"] = str(core_src) + os.pathsep + environment.get("PYTHONPATH", "")
        try:
            completed = subprocess.run(  # noqa: S603 - fixed script path, no shell, args are a list
                [
                    sys.executable,
                    str(script),
                    "--workspace",
                    str(workspace),
                    "--goal",
                    goal,
                    "--no-deep-think",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_seconds,
                env=environment,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return f"error: delegate '{agent_id}' timed out after {timeout_seconds:g}s"
        if completed.returncode != 0:
            detail = completed.stderr.strip()[:500]
            return f"error: delegate '{agent_id}' failed ({completed.returncode}): {detail}"
        output = completed.stdout.strip()
        try:
            data = json.loads(output)
        except json.JSONDecodeError:
            return output[:2000]
        answer = data.get("answer") if isinstance(data, dict) else None
        return str(answer or output)[:2000]

    return ToolSpec(
        "delegate",
        "Delegate a self-contained sub-goal to another Toolixa agent and return its answer.",
        {"agent_id": "one of the catalog agent ids", "goal": "the sub-goal to delegate"},
        handler,
    )
