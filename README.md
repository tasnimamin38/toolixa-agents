# Toolixa Agents

![CI](https://github.com/tasnimamin38/toolixa-agents/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Agents](https://img.shields.io/badge/agents-40-6f42c1)

Toolixa is an autonomous multi-agent platform: 40 operational agents on one shared
runtime, one shared skills layer and one tamper-evident knowledge bus. Every agent
runs the same production discipline: deep planning, tool-grounded work,
self-critique, budget enforcement and a deterministic offline fallback.

## Why Toolixa

- One runtime, many specialists. Every agent inherits the same reasoning loop,
  tool protocol, memory and safety model; each agent contributes only its own domain.
- Operational, not illustrative. Deterministic tooling does the verifiable work
  (scanning, scoring, backtesting, parsing); the LLM reasons over those results.
- Shared knowledge, strict lanes. The hash-chained agent bus lets every agent read
  what every other agent learned, while personas keep each agent inside its own lane.
- No hidden dependencies. The core runs on the Python standard library; agents declare
  every permission and the catalog validates them in CI.

## Architecture

```mermaid
flowchart LR
    U[User goal] --> CLI[run_cli entrypoint]
    CLI --> A[AutonomousAgent]
    A --> P[Deep-thinking planner]
    P --> L[Think - Act - Observe loop]
    L --> T[Tool registry]
    T --> W[Workspace I/O]
    T --> S[Web search / fetch]
    T --> B[(Agent bus: hash-chained ledger)]
    T --> D[Domain tools: scanners, backtests, simulators]
    L --> C[Self-critique revision]
    C --> O[JSON answer + full trace]
    SK[Shared skills: coding, psychology, marketing, comms, automation] -.injected into every prompt.-> A
```

## Runtime capabilities

| Capability | What it does |
|---|---|
| LLM reasoning loop | think -> act -> observe -> answer, up to 25 steps per run |
| Deep-thinking planner | decomposes a complex goal into 1-7 ordered steps before acting |
| Self-critique pass | a strict critic reviews the draft; gaps trigger one revision round |
| Tool use | sandboxed registry; agents may only call declared tools |
| Multi-agent delegation | orchestrator agents dispatch sub-goals to sibling agents as CLIs |
| Agent bus | hash-chained, tamper-evident shared ledger with chain verification |
| Web search / fetch | best-effort search, http(s) GET with timeout, size caps, HTML cleaning |
| Workspace I/O | sandboxed read/list; writes only for agents holding the permission |
| Security tooling | passive secret/risk scanning with redacted findings |
| Data tooling | CSV profiling with numeric stats, leakage heuristics |
| Content tooling | deterministic virality_score, seo_score and psychology hook_analysis |
| Publishing | local scheduling queue plus optional direct Facebook posting (credentials required) |
| Desktop automation | optional live pyautogui control; reviewable script mode always available |
| Session memory | append-only JSONL per agent, keyword recall across runs |
| Budget enforcement | max steps, max tool calls and wall-clock bounds |
| Tracing | every step returns thought, action, observation, token usage, timing |
| Deterministic fallback | no API key? agents still run their offline core skill |

## Quickstart

```bash
git clone https://github.com/tasnimamin38/toolixa-agents
cd toolixa-agents
python -m pip install -e ./core

export TOOLIXA_LLM_API_KEY=your-key          # any OpenAI-compatible provider
export TOOLIXA_LLM_BASE_URL=https://api.openai.com/v1
export TOOLIXA_LLM_MODEL=gpt-4o-mini

python agents/03-task-orchestrator/main.py --workspace . --goal "Inventory this repo and propose a two-week improvement plan."
```

Without an API key every agent still runs its deterministic fallback: real tool
output (scans, scores, backtests, timelines) with an explicit notice that deep
reasoning is unavailable.

## The 40 agents

### Engineering

| # | Agent | Focus |
|---|---|---|
| 01 | Dev Copilot | code workspace analysis (read-only) |
| 07 | Code Reviewer | severity-ranked review reports |
| 11 | Test Smith | pytest-style test design |
| 15 | SQL Sage | SQL writing and safety review |
| 17 | Project Manager | milestones, risk registers, status reports |
| 18 | API Integrator | spec-based request design and integration code |
| 19 | Diagram Architect | Mermaid diagrams from code and docs |
| 20 | Release Manager | changelogs, release notes, rollback plans |
| 25 | Code Architect | design docs, refactoring plans, ADRs |
| 26 | Polyglot Coder | any-language code writing with lint checks |
| 37 | Game Developer | game scaffolds, balance math, runnable code |

### Security and forensics

| # | Agent | Focus |
|---|---|---|
| 02 | Aegis Security | defensive secret/risk scanning (redacted) |
| 21 | Threat Intel | defensive threat research, MITRE-style mapping |
| 22 | Vuln Triage | workspace weakness triage, severity-ranked |
| 23 | Incident Responder | log triage, timelines, IR playbooks |
| 24 | Compliance Auditor | OWASP/CIS gap reports |
| 35 | Smart Contract Auditor | Solidity anti-pattern scan, severity-ranked audits |
| 39 | Digital Forensics | log timelines, IOCs, evidence-backed reports |
| 40 | Supply Chain Auditor | dependency audits, typo-squat checks, SBOM |

### Data, research and science

| # | Agent | Focus |
|---|---|---|
| 04 | RAG Chatbot | local document Q&A with line citations |
| 06 | Web Scraper | structured page extraction |
| 08 | Data Analyst | evidence-based CSV analysis |
| 09 | Research Scout | multi-source web research briefs |
| 32 | Quant Research | backtests, risk metrics, research notes |
| 33 | Bio Sequence Analyst | GC content, ORFs, restriction sites |
| 34 | ML Pipeline Engine | dataset profiling, leakage checks, training scripts |
| 36 | Systems Simulator | seeded Monte Carlo and SIR simulations |
| 38 | Knowledge Graph Builder | entity/co-occurrence graphs, Mermaid maps |

### Content, communication and operations

| # | Agent | Focus |
|---|---|---|
| 03 | Task Orchestrator | goal decomposition, dependency ordering, delegation |
| 05 | Content Maestro | researched content briefs and drafts |
| 10 | Doc Scribe | code-grounded documentation |
| 12 | Polyglot Translator | meaning-preserving translation |
| 13 | Minutes Master | meeting minutes and action items |
| 14 | Mail Weaver | professional correspondence |
| 16 | Learning Coach | study plans and first-principles teaching |
| 27 | Social Media Manager | posts, calendars, posting/scheduling |
| 28 | SEO Optimizer | keyword research and deterministic SEO scoring |
| 29 | Script Studio | retention-engineered video scripts |
| 30 | Desktop Automation | safe desktop control and automation scripts |
| 31 | Legal Contract Counsel | clause extraction, risk flags, review memos |

## Self-evolution

Every agent ships with a self-evolution layer (`core/src/toolixa_core/autonomous/evolution.py`) wired into the shared runtime, so all 40 agents get it without per-agent code:

- Skill creator (`skill_create`, `skill_list`, `skill_run`): an agent can write a new Python skill, have it compiled and safety-checked (blocked constructs: subprocess, ctypes, socket, dynamic import escapes), install it under `.toolixa/skills/`, and run it later. Skills persist in the workspace and are listed with author and SHA-256.
- Self-learned lessons (`lesson_save`, `lesson_recall`, automatic post-task learning): after every run, autonomous or deterministic fallback, the runtime distils the goal, plan, tools used and duration into a hash-chained lesson ledger at `.toolixa/learned/lessons.jsonl`. Agents recall relevant lessons before starting similar work, so experience survives across sessions.
- Web learning (`web_learn`, `learn_from_web`): an agent can fetch any http(s) page or search the open web and distil what it reads into durable, source-attributed lessons, evolving inside its own category.
- Evolution status (`evolution_status`): lessons, created skills and a deterministic evolution level computed from both.
- Telemetry (`telemetry_report`): runtime seconds, LLM calls, tool calls, steps, prompt/completion tokens, human-readable token totals (k/m format), tokens per second, plus lifetime totals persisted per agent under `.toolixa/telemetry/`.
- Inter-agent communication (`bus_send`, `bus_inbox`): every agent can publish messages and lessons to the hash-chained agent bus and read what the others learned, so evolution is collective, not isolated.

The runtime also auto-learns: `AutonomousAgent.run()` records telemetry, distils a lesson and broadcasts it to the bus on every successful run, including the deterministic fallback path.

Integrity and resilience (v0.4):

- Skill lifecycle: skills are versioned; `skill_update` archives the previous version under `.toolixa/skills/history/` with a changelog, `skill_history` shows every version, and `skill_export` / `skill_import` move skills between agents and workspaces as portable bundles.
- Skill sandbox: created skills pass an AST-level validator (allowlisted standard-library imports only; eval, exec, os, subprocess, socket, dunder access and similar constructs are rejected).
- Experience quality: identical lessons are deduplicated, and both the lesson ledger and the agent bus are tamper-evident and verifiable (`SelfLearner.verify_chain`, `AgentBus.verify_chain`).
- Web learning cache: fetched pages are cached with a TTL under `.toolixa/cache/web`, so repeated learning is fast and rate-limit friendly.
- LLM resilience: the chat client retries transient failures (429/5xx) with exponential backoff and honours `Retry-After`.
- Cost and budget control: telemetry includes a configurable cost estimate (`TOOLIXA_PRICE_INPUT_PER_M` / `TOOLIXA_PRICE_OUTPUT_PER_M`), and `TOOLIXA_MAX_RUN_TOKENS` flags any run that exceeds a token ceiling.
- Run traces: every run persists its plan, steps and observations under `.toolixa/traces/<agent_id>/` for post-hoc analysis.
- Operations: any agent CLI accepts `--status` to print the agent's evolution level, lifetime telemetry and installed skills; `python scripts/system_health.py` verifies the catalog, manifests, bus and lessons chains, telemetry records and skill safety, and runs as part of CI.

## Shared skills layer

Injected by the runtime into every agent's system prompt (`core/src/toolixa_core/skills`):

- Coding skill: any-language code writing with offline lint verification.
- Psychology skill: honest persuasion-trigger analysis for content.
- Marketing skill: score before delivering; iterate the weakest component.
- Communication skill: broadcast durable facts to the bus, read before starting;
  stay in your own lane, delegate the rest.
- Automation skill: prefer small reviewable scripts; never destructive by default.

## The agent bus

The bus is a hash-chained JSONL ledger at `.toolixa/bus.jsonl`. Each record carries
the sha256 of the previous record, so any tampering breaks the chain and
`verify_chain()` detects it. Agents broadcast decisions, findings and completed
work; any agent can read the full history. Knowledge is shared, authority is not.

## Live field test

`scripts/field_test.py` runs a representative set of four agents in full autonomous mode against a real OpenAI-compatible endpoint and prints per-agent telemetry (runtime, LLM calls, tokens). It is built for rate-limited trial keys: a connectivity probe plus four capped agent runs uses about 17 LLM calls by default, and `--max-llm-calls` enforces a hard global budget. The key is read from the environment only; it is never committed, logged or written to disk.

Local run with OpenRouter:

```bash
export TOOLIXA_LLM_API_KEY="..."
export TOOLIXA_LLM_BASE_URL=https://openrouter.ai/api/v1
export TOOLIXA_LLM_MODEL=openai/gpt-4o-mini   # OpenRouter needs the provider/model form
python scripts/field_test.py
```

CI run: the `Field test (live LLM)` workflow runs on demand (`workflow_dispatch`). It reads the key from the `TOOLIXA_LLM_API_KEY` repository secret, and the endpoint and model from the `TOOLIXA_LLM_BASE_URL` / `TOOLIXA_LLM_MODEL` repository variables (defaults: OpenRouter and `openai/gpt-4o-mini`). Never paste a real key into workflow files, agent code or chat: use secrets, and revoke trial keys after testing.

## Security model

- Deny by default: permissions are declared per agent in `agent.json` and validated
  against the allowlist in `scripts/build_catalog.py` in every CI run.
- Workspace sandbox: file tools refuse paths that escape the workspace root.
- Web tools: absolute http(s) URLs only, hard timeouts and size caps.
- Secrets: scanners redact values; personas forbid printing secret values.
- Writes: scoped by persona to each agent's own deliverables.
- Delegation: only task-orchestrator and project-manager hold `process.execute`;
  the delegate tool launches fixed sibling scripts only, never a shell.
- Publishing: direct posting requires explicit credentials; without them everything
  is queued locally where the user reviews it.
- Defensive posture: security agents find and explain weaknesses; none build exploits.

## Quality gates

Every push runs the full gate (see `.github/workflows/ci.yml`):

1. `python -m compileall` over core, agents, scripts and tests
2. `ruff check` (lint)
3. Catalog validation: manifests, permission allowlist, docs and entrypoints
4. System health check: catalog/manifest integrity, agent-bus and lessons chain verification, telemetry parsing, skill safety
5. Full pytest suite, including an import-and-build test over all 40 agents
6. Dependency security audit workflow

Failures on the main branch open a diagnostics issue with the exact tool output.

## Testing

```bash
python -m pip install -e ./core
python -m pip install "pytest>=8,<9" "ruff>=0.8,<1"
python -m pytest -q
```

## Task queue and approval gates

Two operations-grade controls are built into the runtime:

- Durable task queue (\`toolixa_core.autonomous.queue\`): every agent gets \`task_submit\`,
  \`task_next\` and \`task_queue_status\`. Queued goals persist in \`.toolixa/queue.json\`
  across restarts with priorities 1-9, per-task retry budgets and exponential backoff
  (30s doubling, capped at 10 minutes). A corrupt queue file is quarantined as
  \`.corrupt\` and the queue restarts empty.
- Operator approval gates (\`toolixa_core.autonomous.approvals\`): risky tools
  (\`delegate\`, \`publish_facebook\`, \`schedule_post\`, \`desktop_control\`) pause instead of
  executing. The agent sees a pending approval request and must continue or finish
  without retrying; an operator approves or denies through the gate API, optionally
  remembering the decision per agent and tool. \`TOOLIXA_APPROVAL_MODE\` selects \`off\`,
  \`risky\` (default) or \`all\`; \`TOOLIXA_APPROVAL_TOOLS\` gates additional tool names.

## Providers and plugins

### Any provider, any model

The runtime speaks three wire formats and reaches every major provider through one configuration surface:

- `openai` (default): OpenAI, OpenRouter, Groq, Together, Mistral, DeepSeek, Fireworks, vLLM, Ollama, LM Studio, llama.cpp and every other OpenAI-compatible endpoint. On OpenRouter, dedicated headers are sent automatically.
- `anthropic`: the native Anthropic Messages API (system extraction, input/output token mapping).
- `google`: the native Gemini `generateContent` API (systemInstruction, responseMimeType JSON mode, usageMetadata mapping).

Selection is automatic from the base URL (`anthropic` or `googleapis` substrings) or explicit via `TOOLIXA_LLM_PROVIDER`. Default base URLs per provider are built in, so pointing the fleet at Anthropic or Gemini is two environment variables:

```bash
# OpenRouter (any of 300+ models)
export TOOLIXA_LLM_API_KEY="..." && export TOOLIXA_LLM_BASE_URL=https://openrouter.ai/api/v1
export TOOLIXA_LLM_MODEL=openai/gpt-4o-mini

# Anthropic
export TOOLIXA_LLM_PROVIDER=anthropic && export TOOLIXA_LLM_API_KEY="..."   # or ANTHROPIC_API_KEY
export TOOLIXA_LLM_MODEL=claude-sonnet-4-5

# Google Gemini
export TOOLIXA_LLM_PROVIDER=google && export TOOLIXA_LLM_API_KEY="..."      # or GEMINI_API_KEY
export TOOLIXA_LLM_MODEL=gemini-2.0-flash
```

### Connector plugins

`.toolixa/plugins/` holds sandboxed connector plugins installable by any agent (`plugin_install`, `plugin_list`, `plugin_remove`). A plugin is a Python module defining `register()` that returns tool descriptors; the manager wraps them into real tools and loads them into every agent in the workspace at build time. Plugin code passes the same AST safety validator as agent-created skills (standard-library allowlist, no eval/exec/process/network primitives), a broken plugin is skipped with a recorded load error instead of breaking the fleet, and manifests carry author, version and SHA-256.

## Configuration reference

| Variable | Purpose |
|---|---|
| `TOOLIXA_LLM_API_KEY` | enables autonomous mode (required for LLM reasoning) |
| `TOOLIXA_LLM_BASE_URL` | any OpenAI-compatible endpoint |
| `TOOLIXA_LLM_MODEL` | model id, e.g. `gpt-4o-mini` |
| `TOOLIXA_LLM_TIMEOUT_SECONDS` | per-request timeout |
| `TOOLIXA_WORKSPACE` | default workspace directory |
| `TOOLIXA_FB_PAGE_ID`, `TOOLIXA_FB_ACCESS_TOKEN` | optional direct Facebook posting |

## Extending

1. Create `agents/NN-your-agent/` with `main.py` (persona + build()), `agent.json`,
   `README.md` and `.env.example`.
2. Give it a deterministic domain tool; declare only the permissions it needs.
3. Add the sibling entry to `core/src/toolixa_core/autonomous/orchestrator.py`.
4. Run `python scripts/build_catalog.py` to regenerate the catalog; CI enforces it.

## Project status

- Version: v0.2.0 (Autonomous Edition). All agents are marked experimental pending
  field hardening; the runtime, catalog and CI gates are treated as stable.
- Platform: Python 3.11+, standard library only for the core.

## Documentation

- [Autonomous Edition guide](docs/autonomous-edition.md)
- [Machine-readable catalog](catalog/agents.json)
