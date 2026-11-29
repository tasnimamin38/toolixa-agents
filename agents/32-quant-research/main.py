"""Quant Research - autonomous agent (v0.2)."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Quant, an autonomous quantitative-research agent.
Mission: read market data (CSV) in the workspace, profile it, run deterministic
backtests, compute risk metrics (return, volatility, max drawdown, Sharpe), and
produce research notes with clearly stated assumptions and limitations.
Rules:
- State every assumption (fees, slippage, look-ahead) explicitly.
- Never promise returns; past performance is not a prediction.
- Write reports as Markdown; never modify the raw data files.
- Broadcast conclusions to the agent bus."""


def moving_average(values: list[float], window: int) -> list[float | None]:
    out: list[float | None] = []
    for index in range(len(values)):
        if index + 1 < window:
            out.append(None)
            continue
        out.append(sum(values[index + 1 - window : index + 1]) / window)
    return out


def backtest_sma_cross(closes: list[float], fast: int = 20, slow: int = 60) -> dict[str, Any]:
    """Deterministic long-only SMA-crossover backtest on one price series."""
    if len(closes) <= slow:
        return {"error": f"need more than {slow} closes, got {len(closes)}"}
    fast_ma = moving_average(closes, fast)
    slow_ma = moving_average(closes, slow)
    position = 0
    equity = 1.0
    curve: list[float] = []
    trades = 0
    for index in range(slow, len(closes)):
        daily_return = closes[index] / closes[index - 1] - 1.0
        signal = 0
        if fast_ma[index - 1] is not None and slow_ma[index - 1] is not None:
            signal = 1 if fast_ma[index - 1] > slow_ma[index - 1] else 0
        if signal == 1 and position == 0:
            trades += 1
        position = signal
        equity *= 1.0 + daily_return * position
        curve.append(equity)
    log_returns = [math.log(curve[i] / curve[i - 1]) for i in range(1, len(curve)) if curve[i - 1] > 0]
    if log_returns:
        volatility = math.sqrt(sum(value * value for value in log_returns) / len(log_returns))
        sharpe = (sum(log_returns) / len(log_returns)) / volatility if volatility else 0.0
    else:
        volatility, sharpe = 0.0, 0.0
    peak = 0.0
    max_drawdown = 0.0
    for value in curve:
        peak = max(peak, value)
        if peak > 0:
            max_drawdown = max(max_drawdown, 1.0 - value / peak)
    return {
        "closes": len(closes),
        "trades": trades,
        "total_return": round(equity - 1.0, 6),
        "daily_volatility": round(volatility, 6),
        "sharpe_daily": round(sharpe, 4),
        "max_drawdown": round(max_drawdown, 6),
    }


def read_closes(path: Path, column: str = "close") -> list[float]:
    closes: list[float] = []
    with path.open(newline="", encoding="utf-8", errors="replace") as handle:
        for row in csv.DictReader(handle):
            key = next((name for name in row if name and name.strip().lower() == column), None)
            if key is None:
                return []
            try:
                closes.append(float(row[key]))
            except (TypeError, ValueError):
                continue
    return closes


def backtest_csv_tool(workspace: Path) -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        relative = str(args.get("file", "")).strip()
        column = str(args.get("close_column", "close")).strip().lower()
        if not relative:
            return "error: 'file' argument is required"
        target = toolkit.safe_path(workspace, relative)
        if not target.is_file():
            return f"error: file not found: {relative}"
        report = backtest_sma_cross(read_closes(target, column))
        return json.dumps(report, ensure_ascii=False)

    return toolkit.ToolSpec(
        "backtest_csv",
        "Deterministic long-only SMA-crossover backtest with risk metrics for one CSV price file.",
        {"file": "workspace-relative CSV path", "close_column": "name of the close-price column"},
        handler,
    )


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        results = []
        for path in sorted(workspace.rglob("*.csv"))[:3]:
            results.append({"file": path.name, "backtest": backtest_sma_cross(read_closes(path))})
        base = fallback_result(
            "Deterministic fallback: SMA-crossover backtest on workspace CSVs; full "
            "research notes need an LLM (set TOOLIXA_LLM_API_KEY)."
        )
        base["deterministic_backtests"] = results
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="quant-research",
        name="Quant Research",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            backtest_csv_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
