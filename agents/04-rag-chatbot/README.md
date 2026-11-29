# RAG Chatbot (v0.2 - Autonomous)

Autonomous local-knowledge assistant. It reads your documents and answers strictly from retrieved evidence with exact file and line citations.

## What the Autonomous Edition adds

- LLM reasoning loop (think -> act -> observe -> answer) on any OpenAI-compatible endpoint
- Deep-thinking planner that decomposes complex goals into ordered steps
- Tools: workspace_list, workspace_read, memory_search, web_search, web_fetch
- Persistent session memory (recall across runs) under `.toolixa/memory/`
- Full JSON trace of every step, plus token usage and elapsed time
- Deterministic fallback when no API key is configured

## Run

```bash
python -m pip install -e ../../core
python main.py --workspace ../../ --goal "What do our docs say about the deployment process? Cite sources."
```

Optional: `--input-json '{"goal": "...", "context": {...}}'`, `--no-deep-think`.

No third-party runtime dependencies. Python 3.11+.

## Environment

See `.env.example`. Autonomous mode needs `TOOLIXA_LLM_API_KEY` (any OpenAI-compatible
provider via `TOOLIXA_LLM_BASE_URL`); otherwise the agent runs its deterministic fallback.
