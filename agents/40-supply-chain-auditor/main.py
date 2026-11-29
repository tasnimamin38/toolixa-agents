"""Supply Chain Auditor - autonomous agent (v0.2)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Gatekeeper, an autonomous supply-chain security agent.
Mission: audit dependency manifests (requirements.txt, pyproject.toml,
package.json) for unpinned versions, wildcard ranges and possible typosquats,
and generate a CycloneDX-style SBOM plus remediation guidance.
Rules:
- Report findings with file:line evidence and exact package names.
- Treat possible typosquats as suspicions to verify, never as verdicts.
- Never install or execute dependencies; analysis is read-only.
- Write the SBOM and report as files; never modify the manifests.
- Broadcast the risk summary to the agent bus."""

POPULAR_PACKAGES = {
    "requests", "urllib3", "flask", "django", "numpy", "pandas", "click",
    "setuptools", "sqlalchemy", "pyyaml", "boto3", "cryptography", "aiohttp",
}
PINNED_LINE = re.compile(
    r"^\s*([A-Za-z0-9_.\-]+)(?:\[[a-z,]+\])?\s*([<>=!~]=?)\s*([^;#\s]+)", re.MULTILINE
)


def levenshtein(first: str, second: str) -> int:
    if len(first) < len(second):
        first, second = second, first
    previous = list(range(len(second) + 1))
    for i, left in enumerate(first):
        current = [i + 1]
        for j, right in enumerate(second):
            current.append(min(previous[j + 1] + 1, current[j] + 1, previous[j] + (left != right)))
        previous = current
    return previous[-1]


def audit_requirements(text: str, filename: str = "requirements.txt") -> dict[str, Any]:
    dependencies: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = PINNED_LINE.match(stripped)
        if match:
            name = match.group(1)
            operator, version = match.group(2), match.group(3)
            pinned = operator == "==" and "*" not in version
            spec = name + operator + version
        else:
            name = stripped.split("=")[0].split("<")[0].split(">")[0].strip()
            pinned = False
            spec = stripped
        dependencies.append({"line": number, "name": name, "spec": spec, "pinned": pinned})
        if not pinned:
            findings.append({"line": number, "kind": "unpinned-version", "name": name})
        lowered = name.lower()
        for popular in POPULAR_PACKAGES:
            if lowered != popular and levenshtein(lowered, popular) == 1:
                findings.append(
                    {"line": number, "kind": "possible-typosquat", "name": name, "similar_to": popular}
                )
    return {
        "file": filename,
        "dependency_count": len(dependencies),
        "dependencies": dependencies,
        "findings": findings[:100],
    }


def audit_package_json(text: str, filename: str = "package.json") -> dict[str, Any]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"file": filename, "error": "invalid JSON: " + str(exc.msg)}
    dependencies = list(data.get("dependencies", {}).items()) + list(data.get("devDependencies", {}).items())
    findings: list[dict[str, Any]] = []
    deps: list[dict[str, Any]] = []
    for name, version in dependencies:
        spec = str(version)
        pinned = spec.startswith("=") or (spec[:1].isdigit() and "*" not in spec and "x" not in spec)
        deps.append({"name": name, "spec": spec, "pinned": pinned})
        if not pinned:
            findings.append({"kind": "unpinned-version", "name": name})
        lowered = name.lower()
        for popular in POPULAR_PACKAGES:
            if lowered != popular and levenshtein(lowered, popular) == 1:
                findings.append({"kind": "possible-typosquat", "name": name, "similar_to": popular})
    return {
        "file": filename,
        "dependency_count": len(deps),
        "dependencies": deps,
        "findings": findings[:100],
    }


def dependency_audit_tool(workspace: Path) -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        relative = str(args.get("file", "")).strip()
        if not relative:
            return "error: 'file' argument is required"
        target = toolkit.safe_path(workspace, relative)
        if not target.is_file():
            return f"error: file not found: {relative}"
        text = target.read_text(encoding="utf-8", errors="replace")
        if target.name == "package.json":
            report = audit_package_json(text, relative)
        else:
            report = audit_requirements(text, relative)
        return json.dumps(report, ensure_ascii=False)

    return toolkit.ToolSpec(
        "dependency_audit",
        "Deterministic dependency-manifest audit: unpinned versions and possible typosquats.",
        {"file": "workspace-relative requirements.txt, pyproject.toml or package.json"},
        handler,
    )


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        audits = []
        for path in sorted(workspace.rglob("requirements*.txt"))[:3]:
            audits.append(audit_requirements(path.read_text(encoding="utf-8", errors="replace"), path.name))
        for path in sorted(workspace.rglob("package.json"))[:3]:
            audits.append(audit_package_json(path.read_text(encoding="utf-8", errors="replace"), path.name))
        base = fallback_result(
            "Deterministic fallback: manifest audit only; SBOM narrative needs an LLM "
            "(set TOOLIXA_LLM_API_KEY)."
        )
        base["deterministic_audits"] = audits
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="supply-chain-auditor",
        name="Supply Chain Auditor",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            dependency_audit_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
