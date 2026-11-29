# Supply Chain Auditor (v0.2 - Autonomous)

Read-only audits of dependency manifests: unpinned versions, wildcard ranges and
Levenshtein-based typo-squat suspicions, plus SBOM generation. Never installs anything.

Every agent also carries the shared skills: coding, psychology, marketing, and the
hash-chained agent bus (broadcast / read_bus) so all agents share one knowledge
ledger while keeping strictly to their own specialty.

## What the Autonomous Edition adds

- LLM reasoning loop (think -> act -> observe -> answer) with self-critique revision pass
- Deep-thinking planner for complex goals
- Deterministic domain tooling plus workspace, web and bus tools
- Persistent session memory + shared agent-bus knowledge
- Full JSON trace, token usage, budget enforcement (steps, tool calls, wall clock)
- Deterministic fallback when no API key is configured

## Run

```bash
python -m pip install -e ../../core
python main.py --workspace ../../ --goal "Analyze the workspace and produce your report."
```

Optional: --input-json '{"goal": "...", "context": {...}}', --no-deep-think.

No third-party runtime dependencies. Python 3.11+.

## Environment

See .env.example. Autonomous mode needs TOOLIXA_LLM_API_KEY (any OpenAI-compatible
provider via TOOLIXA_LLM_BASE_URL); otherwise the agent runs its deterministic fallback.
