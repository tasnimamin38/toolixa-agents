# Polyglot Coder (v0.2 - Autonomous)

Autonomous coder writing lint-verified code in any language, straight to the workspace.

Every agent also carries the shared skills: coding, psychology, marketing, and the
hash-chained agent bus (`broadcast` / `read_bus`) so all agents share one knowledge
ledger while keeping strictly to their own specialty.

## What the Autonomous Edition adds

- LLM reasoning loop (think -> act -> observe -> answer) with self-critique revision pass
- Deep-thinking planner for complex goals
- Tools: workspace_list, workspace_read, lint_code_text, lint_code_file, workspace_write, web_search, web_fetch, broadcast, read_bus
- Persistent session memory + shared agent-bus knowledge
- Full JSON trace, token usage, budget enforcement (steps, tool calls, wall clock)
- Deterministic fallback when no API key is configured

## Run

```bash
python -m pip install -e ../../core
python main.py --workspace ../../ --goal "Write a Python CLI in tools/ that renames files by date pattern."
```

Optional: `--input-json '{"goal": "...", "context": {...}}'`, `--no-deep-think`.

No third-party runtime dependencies. Python 3.11+.

## Environment

See `.env.example`. Autonomous mode needs `TOOLIXA_LLM_API_KEY` (any OpenAI-compatible
provider via `TOOLIXA_LLM_BASE_URL`); otherwise the agent runs its deterministic fallback.
Direct posting to platforms needs credentials in the environment; without them content is
queued locally via `schedule_post`.
