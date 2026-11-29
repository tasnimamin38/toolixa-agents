"""Shared skills injected into every Toolixa agent."""

from toolixa_core.skills.automation import AutomationUnavailable, desktop_controller
from toolixa_core.skills.coding import lint_code
from toolixa_core.skills.comms import AgentBus
from toolixa_core.skills.marketing import seo_score, virality_score
from toolixa_core.skills.psychology import hook_analysis
from toolixa_core.skills.publish import PublishUnavailable, schedule_post

__all__ = [
    "AgentBus",
    "AutomationUnavailable",
    "PublishUnavailable",
    "desktop_controller",
    "hook_analysis",
    "lint_code",
    "schedule_post",
    "seo_score",
    "shared_skill_prompt",
    "virality_score",
]

__version__ = "0.5.0"

_SHARED_PROMPT = """\
# Shared skills (every Toolixa agent has these)
- Coding skill: you can write code in any language. Prefer small, verified steps: when a
  syntax or lint tool is available, check generated code before delivering it. Never
  hardcode credentials; read them from environment variables.
- Psychology skill: when content is involved, ground choices in real persuasion triggers
  (curiosity, urgency, social proof, authority) and use them honestly. Manipulation
  destroys trust; state assumptions about the audience explicitly.
- Marketing skill: before delivering any public-facing content, score it (hook, length,
  hashtags, readability, CTA; SEO where relevant) and iterate on the weakest component.
- Communication skill: broadcast durable facts, decisions and completed work to the
  agent bus, and read the bus before starting work - other agents' knowledge is yours.
  Stay inside your own specialty; delegate or redirect anything outside it.
- Automation skill: prefer small, reviewable scripts over one-shot GUI actions, and
  never automate destructive actions without an explicit user request.
- Evolution skill: your runtime distils a lesson after every task automatically. When you
  notice repeated or specialised work, create a reusable skill with skill_create, run it
  with skill_run, and teach the other agents what you learned through the bus."""


def shared_skill_prompt() -> str:
    return _SHARED_PROMPT
