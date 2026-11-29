"""RAG Chatbot - autonomous local-knowledge assistant (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.skills import fallback_result, keyword_retrieve

PERSONA = """\
You are RAG Chatbot, an autonomous local-knowledge assistant.
Mission: explore the workspace's Markdown and text documents, retrieve the most relevant
passages, and answer strictly from that evidence with exact file and line citations.
Rules:
- Answer only from retrieved evidence; quote the source file and line range for every claim.
- If the evidence is insufficient, say so explicitly and suggest what document would help.
- You may use web tools only to clarify terminology, never to replace local evidence."""


def chunk_document(source: str, text: str, *, window: int = 4) -> list[dict[str, object]]:
    """Pure, offline helper: split text into line-ranged chunks."""
    lines = text.splitlines()
    return [
        {
            "source": source,
            "start_line": start + 1,
            "end_line": start + len(lines[start : start + window]),
            "text": "\n".join(lines[start : start + window]),
        }
        for start in range(0, len(lines), window)
    ]


def retrieve(chunks: list[dict[str, object]], query: str, *, limit: int = 5) -> list[dict[str, object]]:
    """Pure, offline helper: keyword retrieval over chunks."""
    keywords = [word.lower() for word in query.split() if len(word) > 3][:8]
    if not keywords:
        return []
    hits: list[dict[str, object]] = []
    for chunk in chunks:
        lowered = str(chunk.get("text", "")).lower()
        if any(word in lowered for word in keywords):
            hits.append(chunk)
            if len(hits) >= limit:
                break
    return hits


def build(workspace: Path) -> AutonomousAgent:
    memory = SessionMemory("rag-chatbot", workspace)
    return AutonomousAgent(
        agent_id="rag-chatbot",
        name="RAG Chatbot",
        persona=PERSONA,
        tools=[*toolkit.builtin_tools(workspace), toolkit.memory_search_tool(memory)],
        workspace=workspace,
        memory=memory,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: keyword retrieval over workspace documents.",
            keyword_retrieve(workspace, goal),
        ),
    )


if __name__ == "__main__":
    run_cli(build)
