"""Knowledge Graph Builder - autonomous agent (v0.2)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Nexus, an autonomous knowledge-graph agent.
Mission: extract entities and relations from workspace documents, build a
weighted nodes-and-edges graph (JSON), and explain the most connected concepts
with a Mermaid rendering.
Rules:
- Start from the deterministic extractor, then refine with your own reading.
- Never invent entities that are not in the source text; cite file:line.
- Save the graph as JSON and the explanation as Markdown.
- Broadcast the top concepts to the agent bus."""

NAME_PATTERN = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})\b")
STOPWORDS = {
    "The", "This", "That", "These", "Those", "There", "Here", "When", "Where",
    "What", "Who", "Why", "How", "If", "In", "On", "At", "For", "And", "But",
    "However", "Then", "Also", "Our", "Their", "Its", "His", "Her", "My", "Your",
    "All", "Any", "Some", "Each", "Every", "No", "Not", "One", "Two", "First",
}


def extract_graph(text: str, max_nodes: int = 40) -> dict[str, Any]:
    """Deterministic co-occurrence graph over capitalized phrases in the text."""
    sentences = re.split(r"[.!?]\s+", text)
    counts: dict[str, int] = {}
    edges: dict[tuple[str, str], int] = {}
    for sentence in sentences:
        names: list[str] = []
        for match in NAME_PATTERN.findall(sentence):
            phrase = match.strip()
            if len(phrase) > 2 and phrase.split()[0] not in STOPWORDS:
                counts[phrase] = counts.get(phrase, 0) + 1
                names.append(phrase)
        for first in range(len(names)):
            for second in range(first + 1, len(names)):
                a, b = sorted((names[first], names[second]))
                if a != b:
                    edges[(a, b)] = edges.get((a, b), 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:max_nodes]
    nodes = [{"id": name, "weight": count} for name, count in ranked]
    top_ids = {node["id"] for node in nodes}
    edge_list = [
        {"source": a, "target": b, "weight": weight}
        for (a, b), weight in edges.items()
        if a in top_ids and b in top_ids
    ]
    edge_list.sort(key=lambda edge: -edge["weight"])
    return {"nodes": nodes, "edges": edge_list[:80]}


def graph_extract_tool(workspace: Path) -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        relative = str(args.get("file", "")).strip()
        if not relative:
            return "error: 'file' argument is required"
        target = toolkit.safe_path(workspace, relative)
        if not target.is_file():
            return f"error: file not found: {relative}"
        graph = extract_graph(target.read_text(encoding="utf-8", errors="replace"))
        return json.dumps(graph, ensure_ascii=False)

    return toolkit.ToolSpec(
        "graph_extract",
        "Deterministic entity/co-occurrence graph extraction for one text file (JSON nodes and edges).",
        {"file": "workspace-relative text file"},
        handler,
    )


def iter_workspace_text(workspace: Path):
    for path in sorted(workspace.rglob("*.txt")):
        if path.is_file():
            yield path
    for path in sorted(workspace.rglob("*.md")):
        if path.is_file():
            yield path


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        graphs = []
        for path in iter_workspace_text(workspace):
            text = path.read_text(encoding="utf-8", errors="replace")
            graphs.append({"file": path.name, **extract_graph(text)})
            if len(graphs) >= 3:
                break
        base = fallback_result(
            "Deterministic fallback: co-occurrence graph only; semantic refinement needs "
            "an LLM (set TOOLIXA_LLM_API_KEY)."
        )
        base["deterministic_graphs"] = graphs
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="knowledge-graph-builder",
        name="Knowledge Graph Builder",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            graph_extract_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
