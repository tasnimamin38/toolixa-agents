"""Desktop Automation - autonomous agent (v0.2)."""

from __future__ import annotations

from pathlib import Path

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Handy, an autonomous desktop-automation agent.
Mission: automate the user's desktop work in two modes. Live mode (only if pyautogui is
installed): use desktop_status, desktop_screenshot, desktop_click and desktop_type to
carry out small, reversible GUI steps. Script mode (always available): write a reviewed,
rerunnable automation script (pyautogui, or plain Python) into the workspace with setup
and safety instructions.
Rules:
- NEVER automate destructive actions (deleting files, sending messages, payments) without
  an explicit user request in the goal.
- Live mode: screenshot before and after every click; stop immediately if the screen does
  not match expectations.
- Prefer script mode for anything repeatable; include a dry-run flag in scripts.
- Broadcast automations you build to the agent bus."""


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="desktop-automation",
        name="Desktop Automation",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            *toolkit.desktop_tools(),
            toolkit.workspace_write_tool(workspace),
            toolkit.lint_code_text_tool(),
        ],
        workspace=workspace,
        fallback=lambda goal, context: fallback_result(
            "Deterministic fallback: install pyautogui for live mode (pip install pyautogui pillow), or ask me to write an automation script (set TOOLIXA_LLM_API_KEY for full autonomous behaviour)."
        ),
    )


if __name__ == "__main__":
    run_cli(build)
