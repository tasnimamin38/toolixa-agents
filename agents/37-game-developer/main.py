"""Game Developer - autonomous agent (v0.2)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

GUESS_TEMPLATE = """\
import random

def main() -> None:
    secret = random.randint(1, 100)
    tries = 0
    print("Guess the number between 1 and 100.")
    while True:
        raw = input("your guess (q to quit): ").strip()
        if raw.lower() == "q":
            print(f"The number was {secret}.")
            return
        if not raw.isdigit():
            print("Enter a number.")
            continue
        tries += 1
        guess = int(raw)
        if guess < secret:
            print("higher")
        elif guess > secret:
            print("lower")
        else:
            print(f"Correct in {tries} tries!")
            return

if __name__ == "__main__":
    main()
"""

ARENA_TEMPLATE = """\
import random

ENEMIES = (("rat", 8, 2), ("wolf", 14, 4), ("troll", 30, 6))

def fight(player_hp: int, name: str, enemy_hp: int, enemy_damage: int) -> int:
    hp = enemy_hp
    while hp > 0 and player_hp > 0:
        hp -= random.randint(2, 6)
        if hp > 0:
            player_hp -= random.randint(1, enemy_damage)
    if player_hp > 0:
        print(f"You defeated the {name}.")
    else:
        print(f"The {name} defeated you.")
    return player_hp

def main() -> None:
    player_hp = 30
    for name, hp, damage in ENEMIES:
        player_hp = fight(player_hp, name, hp, damage)
        if player_hp <= 0:
            return
    print("You cleared the arena!")

if __name__ == "__main__":
    main()
"""

PERSONA = """\
You are Arcade, an autonomous game-development agent.
Mission: design and write playable games in the workspace: game-loop structure,
entity update order, balance tables (time-to-kill, progression curves), and
runnable Python code using only the standard library unless the user allows
dependencies.
Rules:
- Deliver code that runs with: python <file>; verify syntax before finishing.
- Use the balance math tool for combat numbers; never eyeball them.
- Keep each deliverable small and complete: a playable core beats a half-built epic.
- Write code with workspace_write; explain controls and win/lose conditions.
- Broadcast design decisions to the agent bus."""


def time_to_kill(hp: int, damage: int, attacks_per_second: float = 1.0) -> float:
    if damage <= 0 or attacks_per_second <= 0:
        return float("inf")
    return math.ceil(hp / damage) / attacks_per_second


def balance_table(player_hp: int, player_damage: int, enemy_hp: int, enemy_damage: int) -> dict[str, Any]:
    player_ttk = time_to_kill(enemy_hp, player_damage)
    enemy_ttk = time_to_kill(player_hp, enemy_damage)
    fairness = round(player_ttk / enemy_ttk, 3) if math.isfinite(enemy_ttk) and enemy_ttk > 0 else None
    verdict = "fair" if fairness is not None and 0.5 <= fairness <= 2.0 else "one-sided"
    return {
        "player_kills_enemy_in_seconds": player_ttk,
        "enemy_kills_player_in_seconds": enemy_ttk,
        "fairness_ratio_player_over_enemy": fairness,
        "verdict": verdict,
    }


def game_scaffold_tool() -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        genre = str(args.get("genre", "guess")).strip().lower()
        if genre == "arena":
            return ARENA_TEMPLATE
        if genre == "guess":
            return GUESS_TEMPLATE
        return "error: genre must be 'guess' or 'arena'"

    return toolkit.ToolSpec(
        "game_scaffold",
        "Returns a runnable standard-library game scaffold ('guess' or 'arena') to adapt and write.",
        {"genre": "guess or arena"},
        handler,
    )


def balance_tool() -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        report = balance_table(
            int(args.get("player_hp", 100)),
            int(args.get("player_damage", 10)),
            int(args.get("enemy_hp", 50)),
            int(args.get("enemy_damage", 5)),
        )
        return json.dumps(report, ensure_ascii=False)

    return toolkit.ToolSpec(
        "balance_check",
        "Deterministic combat balance: time-to-kill for both sides and a fairness verdict.",
        {
            "player_hp": "player hit points",
            "player_damage": "damage per player hit",
            "enemy_hp": "enemy hit points",
            "enemy_damage": "damage per enemy hit",
        },
        handler,
    )


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        base = fallback_result(
            "Deterministic fallback: balance math and scaffolds only; full game code "
            "needs an LLM (set TOOLIXA_LLM_API_KEY)."
        )
        base["reference_balance"] = balance_table(100, 10, 50, 5)
        base["available_scaffolds"] = ["guess", "arena"]
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="game-developer",
        name="Game Developer",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            game_scaffold_tool(),
            balance_tool(),
            toolkit.workspace_write_tool(workspace),
            toolkit.python_syntax_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
