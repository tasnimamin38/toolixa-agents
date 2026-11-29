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
