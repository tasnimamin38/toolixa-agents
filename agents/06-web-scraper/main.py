"""Web Scraper - autonomous web-extraction agent (v0.2)."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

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


class _PageParser(HTMLParser):
    """Stdlib-only page parser: title, description and safe links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.description = ""
        self.links: list[dict[str, str]] = []
        self._in_title = False
        self._pending_href: str | None = None
        self._pending_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: value or "" for key, value in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "meta" and attributes.get("name", "").lower() == "description":
            self.description = attributes.get("content", "")
        elif tag == "a":
            href = attributes.get("href", "").strip()
            if href and not href.lower().startswith(("javascript:", "data:", "#")):
                self._pending_href = href
                self._pending_text = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "a" and self._pending_href is not None:
            text = " ".join("".join(self._pending_text).split())
            self.links.append({"text": text, "href": self._pending_href})
            self._pending_href = None

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._pending_href is not None:
            self._pending_text.append(data)


def extract_html(html: str, *, base_url: str = "", max_links: int = 50) -> dict[str, object]:
    """Pure, offline helper: parse one HTML string; never touches the network."""
    parser = _PageParser()
    parser.feed(html)
    parser.close()
    links: list[dict[str, str]] = []
    for link in parser.links:
        href = urljoin(base_url, link["href"]) if base_url else link["href"]
        links.append({"text": link["text"], "href": href})
        if len(links) >= max_links:
            break
    return {
        "title": parser.title.strip(),
        "description": parser.description,
        "links": links,
        "links_returned": len(links),
        "network_requests": 0,
    }


def _fallback(goal: str, context: Any) -> dict[str, Any]:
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
