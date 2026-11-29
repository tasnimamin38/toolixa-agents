"""Systems Simulator - autonomous agent (v0.2)."""

from __future__ import annotations

import json
import math
import random
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Simulate, an autonomous modelling and simulation agent.
Mission: design and run Monte Carlo, epidemic (SIR) and queueing simulations,
report distributions (median, 5th and 95th percentiles) with the exact seed and
parameters used, and interpret what the results do and do not imply.
Rules:
- Always report seed, parameter values and sample counts so runs are reproducible.
- Use the deterministic simulator tools for all numbers; never invent statistics.
- State model limitations explicitly (Euler integration, i.i.d. assumptions, etc.).
- Write reports as Markdown; save machine-readable results as JSON/CSV.
- Broadcast key findings to the agent bus."""


def simulate_sir(population: float, infected: float, beta: float, gamma: float, days: int) -> dict[str, Any]:
    """Deterministic Euler SIR simulation with daily peak tracking."""
    if population <= 0 or infected < 0 or beta < 0 or gamma < 0 or days < 1:
        return {"error": "invalid parameters"}
    susceptible = population - infected
    current = infected
    peak = current
    peak_day = 0
    history: list[dict[str, float]] = []
    for day in range(days):
        new_infections = beta * susceptible * current / population
        new_recoveries = gamma * current
        susceptible = max(0.0, susceptible - new_infections)
        current = max(0.0, current + new_infections - new_recoveries)
        if current > peak:
            peak, peak_day = current, day + 1
        if day % 10 == 0 or day == days - 1:
            history.append(
                {
                    "day": day + 1,
                    "susceptible": round(susceptible, 2),
                    "infected": round(current, 2),
                    "recovered": round(population - susceptible - current, 2),
                }
            )
    return {"peak_infected": round(peak, 2), "peak_day": peak_day, "history": history}


def monte_carlo_gbm(
    start_price: float, drift: float, volatility: float, days: int, paths: int, seed: int
) -> dict[str, Any]:
    """Deterministic (seeded) Monte Carlo geometric-Brownian-motion terminal prices."""
    if start_price <= 0 or paths < 1 or days < 1 or volatility < 0:
        return {"error": "invalid parameters"}
    rng = random.Random(seed)
    finals: list[float] = []
    for _ in range(paths):
        price = start_price
        for _ in range(days):
            shock = rng.gauss(0.0, 1.0)
            price *= math.exp((drift - 0.5 * volatility * volatility) + volatility * shock)
        finals.append(price)
    finals.sort()

    def percentile(fraction: float) -> float:
        index = min(len(finals) - 1, max(0, int(fraction * len(finals))))
        return finals[index]

    return {
        "seed": seed,
        "paths": paths,
        "days": days,
        "p05": round(percentile(0.05), 4),
        "median": round(percentile(0.5), 4),
        "p95": round(percentile(0.95), 4),
        "mean": round(sum(finals) / len(finals), 4),
    }


def sir_tool() -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        report = simulate_sir(
            float(args.get("population", 10000)),
            float(args.get("infected", 10)),
            float(args.get("beta", 0.3)),
            float(args.get("gamma", 0.1)),
            int(args.get("days", 120)),
        )
        return json.dumps(report, ensure_ascii=False)

    return toolkit.ToolSpec(
        "sir_simulation",
        "Deterministic SIR epidemic simulation; returns peak infection and sampled history.",
        {
            "population": "total population",
            "infected": "initially infected",
            "beta": "transmission rate per day",
            "gamma": "recovery rate per day",
            "days": "simulation days",
        },
        handler,
    )


def monte_carlo_tool() -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        report = monte_carlo_gbm(
            float(args.get("start_price", 100.0)),
            float(args.get("drift", 0.05)),
            float(args.get("volatility", 0.2)),
            int(args.get("days", 252)),
            int(args.get("paths", 1000)),
            int(args.get("seed", 42)),
        )
        return json.dumps(report, ensure_ascii=False)

    return toolkit.ToolSpec(
        "monte_carlo",
        "Seeded Monte Carlo GBM simulation; returns p05, median, p95 and mean terminal prices.",
        {
            "start_price": "initial price",
            "drift": "annual drift",
            "volatility": "annual volatility",
            "days": "horizon in days",
            "paths": "number of paths",
            "seed": "random seed",
        },
        handler,
    )


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        base = fallback_result(
            "Deterministic fallback: the sir_simulation and monte_carlo tools run without "
            "an LLM; interpretation needs TOOLIXA_LLM_API_KEY."
        )
        base["reference_runs"] = {
            "sir_default": simulate_sir(10000, 10, 0.3, 0.1, 120),
            "gbm_default": monte_carlo_gbm(100.0, 0.05, 0.2, 252, 500, 42),
        }
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="systems-simulator",
        name="Systems Simulator",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            sir_tool(),
            monte_carlo_tool(),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
