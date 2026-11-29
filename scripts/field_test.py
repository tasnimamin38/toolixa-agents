"""Live field test: run selected agents autonomously against a real LLM endpoint.

The API key is read from the environment and is never written to disk, logs or
the repository. Designed for rate-limited trial keys (default global budget:
16 LLM calls, well inside a 50-request limit).

Usage:
  export TOOLIXA_LLM_API_KEY=...                            # e.g. an OpenRouter key
  export TOOLIXA_LLM_BASE_URL=https://openrouter.ai/api/v1  # default already fits OpenRouter
  export TOOLIXA_LLM_MODEL=openai/gpt-4o-mini               # OpenRouter needs provider/model
  python scripts/field_test.py                              # or --workspace PATH
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core" / "src"))

from toolixa_core.autonomous.llm import LLMClient, LLMError  # noqa: E402
from toolixa_core.contracts.request import ExecutionBudget  # noqa: E402

FIELD_CASES: dict[str, str] = {
    "01-dev-copilot": "Find the syntax error in sample_bad.py in the workspace and state the corrected first line.",
    "08-data-analyst": "Summarise sales.csv in the workspace: total revenue and the best region.",
    "14-email-drafter": "Draft a short professional email announcing that the delivery date moves to March 10.",
    "22-vuln-triage": "Scan sample_app.py in the workspace for security issues and rate the severity.",
}

# sample_app.py deliberately contains a dummy credential with a neutral prefix so that
# secret-scanning push protection does not mistake the test fixture for a real key.
SAMPLE_FILES: dict[str, str] = {
    "sample_bad.py": "def broken(:\n",
    "sample_app.py": 'API_KEY = "DEMO-DUMMY-CREDENTIAL-1234567890"\n\n\ndef connect():\n    return API_KEY\n',
    "sales.csv": "region,revenue\nDhaka,1200\nChattogram,900\nKhulna,650\n",
}


def load_build(directory: Path) -> Any:
    spec = importlib.util.spec_from_file_location(f"field_agent_{directory.name}", directory / "main.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load agent: {directory.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build


def main() -> int:
    parser = argparse.ArgumentParser(description="Toolixa live field test.")
    parser.add_argument("--workspace", default=None, help="workspace directory (default: isolated temp dir)")
    parser.add_argument("--max-llm-calls", type=int, default=16, help="global LLM-call budget (default 16)")
    parser.add_argument(
        "--agents",
        default=",".join(FIELD_CASES),
        help="comma-separated agent directory names to exercise (default: 4 representative agents)",
    )
    args = parser.parse_args()

    workspace = Path(args.workspace).resolve() if args.workspace else Path(tempfile.mkdtemp(prefix="toolixa-field-"))
    workspace.mkdir(parents=True, exist_ok=True)
    for name, content in SAMPLE_FILES.items():
        (workspace / name).write_text(content, encoding="utf-8")

    base_url = os.environ.get("TOOLIXA_LLM_BASE_URL", "https://api.openai.com/v1")
    model = os.environ.get("TOOLIXA_LLM_MODEL", "gpt-4o-mini")
    if "openrouter" in base_url.lower() and "/" not in model:
        print(f"warning: OpenRouter models need a provider prefix, e.g. openai/{model}")

    # 1. connectivity probe: one cheap LLM call
    try:
        client = LLMClient.from_env()
    except LLMError as exc:
        print(f"FIELD TEST ABORT: {exc}")
        return 1
    llm_calls = 1
    try:
        response = client.chat(
            [{"role": "user", "content": "Reply with the single word: ok"}], max_tokens=5, temperature=0.0
        )
        print(f"connectivity: OK ({client.model}) -> {response.content.strip()[:60]!r}")
    except LLMError as exc:
        print(f"connectivity: FAILED: {exc}")
        return 1

    results: list[dict[str, Any]] = []
    wanted = [name.strip() for name in args.agents.split(",") if name.strip()]
    for directory_name in wanted:
        if llm_calls >= args.max_llm_calls:
            results.append({"agent": directory_name, "ok": False, "skipped": "LLM-call budget reached"})
            continue
        directory = ROOT / "agents" / directory_name
        if not (directory / "main.py").is_file():
            results.append({"agent": directory_name, "ok": False, "error": "agent not found"})
            continue
        try:
            build = load_build(directory)
            agent = build(workspace)
            agent.budget = ExecutionBudget(max_steps=2, max_tool_calls=3, max_wall_seconds=90)
            started = time.monotonic()
            result = agent.run(FIELD_CASES.get(directory_name, "Report your capabilities."), deep_think=False)
            llm_calls += int(result.get("telemetry", {}).get("llm_calls", 0))
            ok = result.get("status") == "succeeded" and bool(str(result.get("answer", "")).strip())
            results.append(
                {
                    "agent": directory_name,
                    "ok": ok,
                    "mode": result.get("mode"),
                    "runtime_seconds": round(time.monotonic() - started, 2),
                    "llm_calls": result.get("telemetry", {}).get("llm_calls"),
                    "tokens": result.get("telemetry", {}).get("total_tokens"),
                    "answer_head": str(result.get("answer", ""))[:140],
                }
            )
            print(f"{directory_name}: {'PASS' if ok else 'FAIL'} ({round(time.monotonic() - started, 2)}s)")
        except Exception as exc:  # noqa: BLE001 - field test reports, never crashes silently
            results.append({"agent": directory_name, "ok": False, "error": str(exc)[:300]})
            print(f"{directory_name}: ERROR {str(exc)[:200]}")

    failed = [item for item in results if not item.get("ok")]
    summary = {"endpoint": base_url, "model": model, "llm_calls_used": llm_calls, "results": results}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"FIELD TEST: {'FAIL' if failed else 'PASS'} ({len(results) - len(failed)}/{len(results)} agents, {llm_calls} LLM calls used)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
