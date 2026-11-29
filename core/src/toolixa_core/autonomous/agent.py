"""Autonomous agent runtime: reasoning loop, deep planning, memory, budgets and tracing."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from toolixa_core.autonomous.llm import LLMClient, LLMError
from toolixa_core.autonomous.memory import SessionMemory
from toolixa_core.autonomous.tools import ToolRegistry, ToolSpec
from toolixa_core.contracts.request import ExecutionBudget
from toolixa_core.skills import shared_skill_prompt

TOOL_PROTOCOL = """\
You run in a think-act-observe loop. Each turn reply with exactly ONE JSON object:
{"thought": "brief reasoning", "action": {"tool": "<tool name>", "args": {<arguments>}}}
or, when the goal is fully handled:
{"thought": "brief reasoning", "final": "the complete final answer for the user"}
Rules:
- Use only the tools listed; never invent tool names or arguments.
- Break complex goals into steps and verify results before finishing.
- Put the complete, user-facing result in "final"; never stop with a bare plan."""

CRITIC_PROMPT = """\
You are a strict quality critic. Review the draft answer against the goal.
Reply with one JSON object:
{"needs_revision": true/false, "critique": "one short paragraph of concrete gaps or errors"}
Judge only: factual contradictions, unanswered parts of the goal, unsupported claims,
and missing verification the tools could have provided. Style feedback does not count."""


@dataclass
class StepTrace:
    step: int
    thought: str
    action: dict[str, Any] | None = None
    observation: str | None = None


def _strip_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        cleaned = parts[1] if len(parts) > 1 else parts[0]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    return cleaned.strip()


def _parse_action(text: str) -> dict[str, Any]:
    try:
        data = json.loads(_strip_fences(text))
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    return {"final": text.strip()}


class AutonomousAgent:
    """LLM-driven agent with tools, memory, budget enforcement and deterministic fallback."""

    def __init__(
        self,
        *,
        agent_id: str,
        name: str,
        persona: str,
        tools: list[ToolSpec],
        workspace: Path,
        fallback: Callable[[str, dict[str, Any] | None], dict[str, Any]] | None = None,
        budget: ExecutionBudget | None = None,
        llm: LLMClient | None = None,
        memory: SessionMemory | None = None,
        use_memory: bool = True,
        max_observation_chars: int = 4000,
    ) -> None:
        if not persona.strip():
            raise ValueError("persona must not be empty")
        self.agent_id = agent_id
        self.name = name
        self.persona = persona.strip()
        self.workspace = Path(workspace).expanduser().resolve()
        self.budget = budget or ExecutionBudget()
        self._fallback = fallback
        self._llm = llm
        self.max_observation_chars = max_observation_chars
        self.registry = ToolRegistry()
        for tool in tools:
            self.registry.add(tool)
        if memory is not None:
            self.memory: SessionMemory | None = memory
        elif use_memory:
            self.memory = SessionMemory(agent_id, self.workspace)
        else:
            self.memory = None
        os.environ["TOOLIXA_AGENT_ID"] = agent_id

    @property
    def llm(self) -> LLMClient:
        if self._llm is None:
            self._llm = LLMClient.from_env()
        return self._llm

    def llm_available(self) -> bool:
        try:
            return self.llm is not None
        except LLMError:
            return False

    def _system_prompt(self) -> str:
        tools = "\n".join("- " + signature for signature in self.registry.signatures())
        return (
            f"You are {self.name} (agent id: {self.agent_id}).\n\n"
            + self.persona
            + "\n\n# Available tools\n"
            + (tools or "(none)")
            + "\n\n# Tool protocol\n"
            + TOOL_PROTOCOL
            + "\n\n"
            + shared_skill_prompt()
        )

    def plan(self, goal: str, context: dict[str, Any] | None) -> list[str] | None:
        """Deep-thinking pass: decompose the goal into ordered steps. None on failure."""
        try:
            response = self.llm.chat(
                [
                    {
                        "role": "system",
                        "content": 'You are a planning module. Reply with one JSON object: {"steps": ["ordered step", ...]} with 1-7 concrete steps.',
                    },
                    {
                        "role": "user",
                        "content": f"Goal: {goal}\nContext: {json.dumps(context or {}, ensure_ascii=False)[:1000]}",
                    },
                ],
                response_json=True,
                temperature=0.1,
                max_tokens=600,
            )
        except LLMError:
            return None
        try:
            data = json.loads(_strip_fences(response.content))
        except json.JSONDecodeError:
            return None
        steps = data.get("steps") if isinstance(data, dict) else None
        if isinstance(steps, list) and steps:
            return [str(step)[:200] for step in steps][:7]
        return None

    def _budget_stop(self, started: float, tool_calls: int) -> str | None:
        if tool_calls >= self.budget.max_tool_calls:
            return "Tool-call budget reached."
        if time.monotonic() - started >= self.budget.max_wall_seconds:
            return "Wall-clock budget reached."
        return None

    def _critique(self, goal: str, draft: str) -> dict[str, Any]:
        response = self.llm.chat(
            [
                {"role": "system", "content": CRITIC_PROMPT},
                {"role": "user", "content": f"GOAL: {goal}\n\nDRAFT ANSWER:\n{draft[:6000]}"},
            ],
            response_json=True,
            temperature=0.0,
            max_tokens=500,
        )
        data = _parse_action(response.content)
        return {"needs_revision": bool(data.get("needs_revision")), "critique": str(data.get("critique", ""))}

    def run(
        self,
        goal: str,
        context: dict[str, Any] | None = None,
        *,
        deep_think: bool = True,
    ) -> dict[str, Any]:
        started = time.monotonic()
        request_id = str(uuid4())
        if not goal.strip():
            raise ValueError("goal must not be empty")
        if self.memory is not None:
            self.memory.append("user", goal)

        if not self.llm_available():
            if self._fallback is not None:
                result = self._fallback(goal, context)
                result.update({"agent_id": self.agent_id, "request_id": request_id})
                if self.memory is not None:
                    self.memory.append("assistant", str(result.get("answer", ""))[:8000])
                result["elapsed_seconds"] = round(time.monotonic() - started, 3)
                return result
            return {
                "status": "failed",
                "agent_id": self.agent_id,
                "request_id": request_id,
                "error": "No LLM configured: set TOOLIXA_LLM_API_KEY to enable autonomous mode.",
                "elapsed_seconds": round(time.monotonic() - started, 3),
            }

        usage_total = {"prompt_tokens": 0, "completion_tokens": 0}
        plan: list[str] | None = self.plan(goal, context) if deep_think else None
        goal_message = f"GOAL: {goal}"
        if context:
            goal_message += f"\nCONTEXT: {json.dumps(context, ensure_ascii=False)[:2000]}"
        if plan:
            goal_message += "\n\nPLAN (follow and adapt as needed):\n" + "\n".join(
                f"{index}. {step}" for index, step in enumerate(plan, start=1)
            )

        history: list[dict[str, str]] = []
        if self.memory is not None:
            entries = self.memory.history(limit=10)[:-1]
            history = [
                {"role": str(entry.get("role", "user")), "content": str(entry.get("content", ""))[:2000]}
                for entry in entries
                if entry.get("role") in {"user", "assistant"}
            ]
        messages: list[dict[str, str]] = (
            [{"role": "system", "content": self._system_prompt()}]
            + history
            + [{"role": "user", "content": goal_message}]
        )

        answer: str | None = None
        steps: list[StepTrace] = []
        tool_calls = 0
        for step_number in range(1, self.budget.max_steps + 1):
            response = self.llm.chat(messages, response_json=True, temperature=0.2)
            for key in ("prompt_tokens", "completion_tokens"):
                usage_total[key] += int(response.usage.get(key, 0))
            messages.append({"role": "assistant", "content": response.content})
            data = _parse_action(response.content)
            if data.get("final"):
                steps.append(StepTrace(step_number, str(data.get("thought", ""))))
                answer = str(data["final"])
                break
            action = data.get("action") or {}
            tool_name = str(action.get("tool", ""))
            tool = self.registry.get(tool_name)
            if tool is None:
                observation = f"error: unknown tool '{tool_name}'. Available tools:\n" + "\n".join(
                    self.registry.signatures()
                )
            else:
                tool_calls += 1
                try:
                    observation = tool.handler(dict(action.get("args") or {}))
                except Exception as exc:  # noqa: BLE001 - becomes an observation, not a crash
                    observation = f"error: {exc}"
            observation = observation[: self.max_observation_chars]
            steps.append(StepTrace(step_number, str(data.get("thought", "")), action, observation))
            messages.append({"role": "user", "content": f"OBSERVATION (step {step_number}):\n{observation}"})
            stop_reason = self._budget_stop(started, tool_calls)
            if stop_reason:
                messages.append(
                    {
                        "role": "user",
                        "content": f"{stop_reason} Reply now with the single JSON final object.",
                    }
                )

        if answer is None:
            messages.append(
                {"role": "user", "content": "Step budget reached. Reply now with the single JSON final object."}
            )
            response = self.llm.chat(messages, response_json=True, temperature=0.0)
            for key in ("prompt_tokens", "completion_tokens"):
                usage_total[key] += int(response.usage.get(key, 0))
            answer = str(_parse_action(response.content).get("final") or response.content)

        critique: dict[str, Any] | None = None
        if deep_think:
            try:
                critique = self._critique(goal, answer)
                if critique["needs_revision"]:
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                f"CRITIQUE:\n{critique['critique'][:2000]}\n\n"
                                "Revise accordingly and reply with the single JSON final object."
                            ),
                        }
                    )
                    response = self.llm.chat(messages, response_json=True, temperature=0.2)
                    for key in ("prompt_tokens", "completion_tokens"):
                        usage_total[key] += int(response.usage.get(key, 0))
                    answer = str(_parse_action(response.content).get("final") or answer)
            except LLMError:
                critique = None

        if self.memory is not None:
            self.memory.append("assistant", answer[:8000])
        return {
            "status": "succeeded",
            "mode": "autonomous",
            "agent_id": self.agent_id,
            "request_id": request_id,
            "model": self.llm.model,
            "goal": goal,
            "plan": plan,
            "answer": answer,
            "self_critique": critique,
            "steps": [asdict(step) for step in steps],
            "usage": usage_total,
            "elapsed_seconds": round(time.monotonic() - started, 3),
        }


def fallback_result(note: str, data: Any = None) -> dict[str, Any]:
    """Standard result shape for the deterministic (no-LLM) fallback path."""
    answer = note
    if data is not None:
        answer = note + "\n\n" + json.dumps(data, ensure_ascii=False, indent=2)
    return {
        "status": "succeeded",
        "mode": "deterministic-fallback",
        "note": note,
        "answer": answer,
        "data": data,
        "plan": None,
        "steps": [],
        "usage": {},
    }
