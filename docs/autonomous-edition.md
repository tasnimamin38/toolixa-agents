# Toolixa Autonomous Edition (v0.3)

Forty autonomous agents on one shared runtime (`core/src/toolixa_core/autonomous/`)
and one shared skills layer (`core/src/toolixa_core/skills/`).

## Runtime capabilities

| Capability | What it does |
|---|---|
| LLM reasoning loop | think -> act -> observe -> answer, up to 25 steps per run |
| Deep-thinking planner | decomposes a complex goal into 1-7 ordered steps before acting |
| Self-critique pass | a strict critic reviews the draft; gaps trigger one revision round |
| Tool use | sandboxed registry; agents may only call declared tools |
| Multi-agent delegation | orchestrator agents dispatch sub-goals to sibling agents as CLIs |
| Agent bus | hash-chained, tamper-evident shared ledger: one agent's knowledge is every agent's knowledge; each agent still works only its own lane |
| Web search / fetch | best-effort search, http(s) GET with timeout, size caps, HTML cleaning |
| Workspace I/O | sandboxed read/list; write only for agents holding the permission |
| Security tools | passive secret/risk scanning with redacted findings |
| Data tools | CSV profiling with numeric stats |
| Content tools | deterministic virality_score, seo_score and psychology hook_analysis |
| Publishing | local scheduling queue plus optional direct Facebook posting (credentials required) |
| Desktop automation | optional live pyautogui control; script mode always available |
| Session memory | append-only JSONL per agent, keyword recall across runs |
| Budget enforcement | max steps, max tool calls and wall-clock bounds |
| Tracing | every step returns thought, action, observation, token usage, timing |
| Deterministic fallback | no API key? agents still run their offline core skill |

## Shared skills (every agent, injected by the runtime)

- **Coding skill**: any-language code writing with offline lint verification.
- **Psychology skill**: honest persuasion-trigger analysis for content.
- **Marketing skill**: score before delivering; iterate the weakest component.
- **Communication skill**: broadcast durable facts to the bus, read before starting; stay
  in your own lane, delegate the rest.
- **Automation skill**: prefer small reviewable scripts; never destructive by default.

## Configuration

```bash
TOOLIXA_LLM_API_KEY=...            # required for autonomous mode
TOOLIXA_LLM_BASE_URL=https://api.openai.com/v1   # or any OpenAI-compatible endpoint
TOOLIXA_LLM_MODEL=gpt-4o-mini
TOOLIXA_WORKSPACE=.
TOOLIXA_LOG_LEVEL=INFO
TOOLIXA_FB_PAGE_ID=...             # optional: direct Facebook posting
TOOLIXA_FB_ACCESS_TOKEN=...        # optional: direct Facebook posting
```

## Running an agent

```bash
python -m pip install -e ./core
python agents/27-social-media-manager/main.py \
  --workspace ./my-site \
  --goal "Plan and queue two weeks of Instagram posts for my e-book launch."
```

Options: `--input-json '{"goal": "...", "context": {...}}'`, `--no-deep-think`,
`--workspace <dir>`. Output: status, mode, answer, plan, self-critique, full step trace,
token usage, timing.

## The 40 agents

| # | Agent | Focus |
|---|---|---|
| 01 | Dev Copilot | code workspace analysis (read-only) |
| 02 | Aegis Security | defensive secret/risk scanning (redacted) |
| 03 | Task Orchestrator | goal decomposition, dependency ordering, delegation |
| 04 | RAG Chatbot | local document Q&A with line citations |
| 05 | Content Maestro | researched content briefs and drafts |
| 06 | Web Scraper | structured page extraction |
| 07 | Code Reviewer | severity-ranked review reports |
| 08 | Data Analyst | evidence-based CSV analysis |
| 09 | Research Scout | multi-source web research briefs |
| 10 | Doc Scribe | code-grounded documentation |
| 11 | Test Smith | pytest-style test design |
| 12 | Polyglot Translator | meaning-preserving translation |
| 13 | Minutes Master | meeting minutes and action items |
| 14 | Mail Weaver | professional correspondence |
| 15 | SQL Sage | SQL writing and safety review |
| 16 | Learning Coach | study plans and first-principles teaching |
| 17 | Project Manager | milestones, risk registers, status reports |
| 18 | API Integrator | spec-based request design and integration code |
| 19 | Diagram Architect | Mermaid diagrams from code and docs |
| 20 | Release Manager | changelogs, release notes, rollback plans |
| 21 | Threat Intel | defensive threat research, MITRE-style mapping |
| 22 | Vuln Triage | workspace weakness triage, severity-ranked |
| 23 | Incident Responder | log triage, timelines, IR playbooks |
| 24 | Compliance Auditor | OWASP/CIS gap reports |
| 25 | Code Architect | design docs, refactoring plans, ADRs |
| 26 | Polyglot Coder | any-language code writing with lint checks |
| 27 | Social Media Manager | posts, calendars, posting/scheduling |
| 28 | SEO Optimizer | keyword research and deterministic SEO scoring |
| 29 | Script Studio | retention-engineered video scripts |
| 30 | Desktop Automation | safe desktop control and automation scripts |
| 31 | Legal Contract Counsel | clause extraction, risk flags, review memos |
| 32 | Quant Research | backtests, risk metrics, research notes |
| 33 | Bio Sequence Analyst | GC content, ORFs, restriction sites |
| 34 | ML Pipeline Engine | dataset profiling, leakage checks, training scripts |
| 35 | Smart Contract Auditor | Solidity anti-pattern scan, severity-ranked audits |
| 36 | Systems Simulator | seeded Monte Carlo and SIR simulations |
| 37 | Game Developer | game scaffolds, balance math, runnable code |
| 38 | Knowledge Graph Builder | entity/co-occurrence graphs, Mermaid maps |
| 39 | Digital Forensics | log timelines, IOCs, evidence-backed reports |
| 40 | Supply Chain Auditor | dependency audits, typo-squat checks, SBOM |

## Self-evolution (v0.3)

The self-evolution layer lives in `core/src/toolixa_core/autonomous/evolution.py` and is injected into every agent by the shared runtime.

### Skill creator
- `skill_create(name, description, code)` validates the name (snake_case), compiles the source, rejects dangerous constructs (subprocess, ctypes, socket, os.system, dynamic import, eval/exec) and installs the skill under `.toolixa/skills/<name>.py` with a JSON metadata sidecar (author, SHA-256, timestamps).
- `skill_list()` lists installed skills; `skill_run(name, function, args)` loads and executes a skill function with JSON arguments.

### Experiential learning
- After every run the runtime distils a lesson (goal, approach, tools, duration, status) into `.toolixa/learned/lessons.jsonl`, a hash-chained, tamper-evident ledger identical in spirit to the agent bus.
- `lesson_recall(query)` scores stored lessons by keyword overlap so an agent reuses its own experience.
- Lessons are also broadcast to the agent bus, so all 40 agents share one evolving knowledge pool.

### Web learning
- `web_learn(url)` fetches a page and distils source-attributed lessons from its text.
- `learn_from_web(query)` searches the open web and learns from the top results, letting each agent evolve deeper inside its own category.

### Telemetry
- `RunTelemetry` tracks runtime seconds, LLM calls, tool calls, steps and token usage per run, persisted under `.toolixa/telemetry/<agent_id>.jsonl`.
- `telemetry_report()` returns the current run plus lifetime totals in human-readable token units (k/m).

### Evolution level
- `evolution_status()` reports lessons, created skills and `evolution_level = 1 + isqrt(lessons + 5 * skills_created)`, a deterministic growth metric per agent.

## Resilience and integrity (v0.4)

- `LLMClient._post` retries transient failures (HTTP 429/5xx, network errors) up to three times with exponential backoff (`backoff_seconds`), honouring a server `Retry-After` header when present.
- Created skills pass `validate_skill_code`: an AST walk that allows only a standard-library import allowlist and rejects eval/exec/compile, file/process/network entry points, and dunder access.
- Skills are versioned: `SkillCreator.update` archives the previous source under `.toolixa/skills/history/<name>.v<n>.py` with a changelog; `skill_history` lists versions; `skill_export` / `skill_import` move bundles between workspaces.
- Lessons are deduplicated by normalised-content SHA-256 and both ledgers (bus and lessons) expose `verify_chain()` tamper detection.
- `WebCache` caches fetched pages under `.toolixa/cache/web` with a configurable TTL (default one hour).
- Telemetry reports include `estimated_cost_usd` from `TOOLIXA_PRICE_INPUT_PER_M` / `TOOLIXA_PRICE_OUTPUT_PER_M`; `TOOLIXA_MAX_RUN_TOKENS` adds a `token_budget_warning` to any run over the ceiling.
- Every run writes a JSON trace (goal, plan, steps) under `.toolixa/traces/<agent_id>/<request_id>.json`.
- The shared CLI accepts `--status` for an operations snapshot; `scripts/system_health.py` (also a CI gate) verifies repository and workspace integrity end to end.

## Providers and plugins (v0.5)

- `toolixa_core.autonomous.llm` is now provider-agnostic: OpenAI-compatible, native Anthropic Messages and native Gemini generateContent adapters share one `chat()` interface, with automatic provider detection from the base URL or explicit `TOOLIXA_LLM_PROVIDER`, per-provider API-key fallbacks (`ANTHROPIC_API_KEY`, `GOOGLE_API_KEY` / `GEMINI_API_KEY`) and OpenRouter headers.
- `toolixa_core.autonomous.plugins` adds a connector plugin system: `.toolixa/plugins/<name>.py` + manifest, sandboxed by `validate_skill_code`, loaded into every agent at build time (`plugin_install` / `plugin_list` / `plugin_remove` tools); broken plugins are skipped and reported through load errors instead of breaking the fleet.

## Task queue and approval gates (v0.6)

- \`toolixa_core.autonomous.queue\` is a durable, prioritised task queue in
  \`.toolixa/queue.json\`: \`task_submit\` / \`task_next\` / \`task_queue_status\` in every
  agent, priorities 1-9, per-task retry budgets, exponential backoff (30s doubling,
  capped at 10 minutes), delayed execution via \`delay_seconds\`, and quarantine of a
  corrupt queue file instead of a crash.
- \`toolixa_core.autonomous.approvals\` gates risky tool calls behind operator approval:
  the call turns into a pending request (\`.toolixa/approvals.json\`) with the tool name
  and an argument preview, and the tool protocol tells the agent not to retry the call.
  Operators approve or deny through the gate API, optionally remembering the decision
  per agent and tool. \`TOOLIXA_APPROVAL_MODE\` selects \`off\`, \`risky\` (default) or
  \`all\`; \`TOOLIXA_APPROVAL_TOOLS\` extends the gated set.

## Safety model

- Deny by default: capabilities never auto-grant permissions; permissions are declared
  per agent in `agent.json` and validated by `scripts/build_catalog.py`.
- Workspace sandbox: file tools refuse paths that escape the workspace root.
- Web tools: absolute http(s) URLs only, hard timeouts and size caps.
- Secrets: scanners redact values; agent personas forbid printing secret values.
- Writes: agents holding `workspace.write` are scoped to their own deliverables by
  persona; the permission is validated against the allowlist in every CI run.
- Delegation: only `task-orchestrator` and `project-manager` hold `process.execute`;
  the delegate tool launches fixed sibling scripts only - never a shell.
- Publishing: direct posting requires explicit credentials; without them everything is
  queued locally where the user reviews it.
