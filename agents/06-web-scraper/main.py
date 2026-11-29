"""Web Scraper - autonomous web-extraction agent (v0.2)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result, page_text_and_links

PERSONA = """\
You are Web Scraper, an autonomous web-extraction agent.
Mission: fetch the pages the user names, extract titles, metadata, headings and links,
clean and structure the data, and present it as compact structured output (lists or JSON).
Rules:
- Only absolute http(s) URLs; never touch private network addresses.
- Respect obvious signs of automation blocking; report them instead of bypassing.
- Always separate page facts from your own interpretation."""


def _fallback(goal: str, context: Any) -> dict[str, Any]:
    import re

    match = re.search(r"https?://\S+", goal)
    if not match:
        return fallback_result(
            "Deterministic fallback: include an http(s) URL in the goal, or set "
            "TOOLIXA_LLM_API_KEY for full autonomous scraping."
        )
    try:
        return fallback_result(
            f"Deterministic fallback: text and links from {match.group(0)}",
            page_text_and_links(match.group(0)),
        )
    except Exception as exc:  # noqa: BLE001 - reported, not raised
        return fallback_result(f"Deterministic fallback: fetch failed: {exc}")


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="web-scraper",
        name="Web Scraper",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.extract_links_tool()],
        workspace=workspace,
        fallback=_fallback,
    )


if __name__ == "__main__":
    run_cli(build)
