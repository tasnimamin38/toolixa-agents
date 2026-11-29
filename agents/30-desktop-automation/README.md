# Desktop Automation (v0.2 - Autonomous)

Autonomous desktop agent: safe live control plus reviewed automation scripts.

Every agent also carries the shared skills: coding, psychology, marketing, and the
hash-chained agent bus (`broadcast` / `read_bus`) so all agents share one knowledge
ledger while keeping strictly to their own specialty.

## What the Autonomous Edition adds

- LLM reasoning loop (think -> act -> observe -> answer) with self-critique revision pass
- Deep-thinking planner for complex goals
- Tools: workspace_list, workspace_read, web_search, web_fetch, desktop_status, desktop_screenshot, desktop_click, desktop_type, workspace_write, lint_code_text, broadcast, read_bus
- Persistent session memory + shared agent-bus knowledge
- Full JSON trace, token usage, budget enforcement (steps, tool calls, wall clock)
- Deterministic fallback when no API key is configured

## Run

```bash
python -m pip install -e ../../core
python main.py --workspace ../../ --goal "Write a pyautogui script that fills yesterday’s sales form from sales.csv."
```

Optional: `--input-json '{"goal": "...", "context": {...}}'`, `--no-deep-think`.

No third-party runtime dependencies. Python 3.11+.

## Environment

See `.env.example`. Autonomous mode needs `TOOLIXA_LLM_API_KEY` (any OpenAI-compatible
provider via `TOOLIXA_LLM_BASE_URL`); otherwise the agent runs its deterministic fallback.
Direct posting to platforms needs credentials in the environment; without them content is
queued locally via `schedule_post`.
