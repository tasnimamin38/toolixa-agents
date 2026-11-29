# Toolixa Autonomous Edition (v0.3)

Forty autonomous agents on one shared runtime (`core/src/toolixa_core/autonomous/`)
and one shared skills layer (`core/src/toolixa_core/skills/`).

## Runtime capabilities

| Capability | What it does |
|---|---|
| LLM reasoning loop | think -> act -> observe -> answer, up to 25 steps per run |
| Deep-thinking planner | decomposes a complex goal into 1-7 ordered steps before acting |
| Self-critique pass | a strict critic reviews the draft; gaps trigger one revision round |
| Tool use | declared tool registry; handlers inherit the host process privileges unless separately isolated |
| Multi-agent delegation | orchestrator agents dispatch sub-goals to sibling agents as CLIs |
| Agent bus | workspace-local hash-chained JSONL log with read-time integrity checks; unsigned and not distributed |
| Web search / fetch | public-IP DNS checks, redirect revalidation, timeout and response-size caps; egress controls still required |
| Workspace I/O | workspace-scoped path validation; this is not OS-level process isolation |
| Security tools | passive secret/risk scanning with redacted findings |
| Data tools | CSV profiling with numeric stats |
| Content tools | deterministic virality_score, seo_score and psychology hook_analysis |
| Publishing | local scheduling queue plus optional direct Facebook posting (credentials required) |
| Desktop automation | optional live pyautogui control; script mode always available |
| Session memory | append-only JSONL per agent, keyword recall across runs |
| Budget enforcement | bounded steps/tool calls, 20k provider-reported tokens by default, and provider call timeouts capped by remaining wall time |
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

The self-evolution layer lives in `core/src/toolixa_core/autonomous/evolution.py` and is injected into every agent by the shared runtime. These capabilities are experimental, not a production sandbox or autonomous model-training system.

### Skill creator
- `skill_create(name, description, code)` validates the name, caps source at 64 KiB, compiles it without execution, and stores the source under `.toolixa/skills/<name>.py` with a JSON metadata sidecar.
- `skill_list()` lists stored skill drafts. `skill_run(name, function, args)` is deliberately disabled and fails closed. Blocked-text checks and compilation do not create a secure Python sandbox; execution must remain disabled until a separate isolated runner is implemented.

### Experiential learning
- Successful autonomous and deterministic-fallback runs attempt to distil a lesson (goal, approach, tools, duration, status) into `.toolixa/learned/lessons.jsonl`. Reads validate record order and hash links and reject malformed or tampered entries. The hash chain is not signed and cannot prevent a privileged writer from rewriting the entire ledger.
- `lesson_recall(query)` scores stored lessons by keyword overlap so an agent reuses its own experience.
- Lessons are also broadcast to the agent bus, so all 40 agents share one evolving knowledge pool.

### Web learning
- `web_learn(url)` and `learn_from_web(query)` fetch public pages and distil source-attributed lessons. DNS answers and redirect targets are checked against public IP ranges. This application-level check does not fully prevent DNS rebinding; deploy with outbound network restrictions.

### Telemetry
- `RunTelemetry` tracks runtime seconds, LLM calls, tool calls, steps and provider-reported token usage per run, persisted under `.toolixa/telemetry/<agent_id>.jsonl`.
- `ExecutionBudget.max_total_tokens` defaults to 20,000. The runtime caps each next completion allowance to the remaining reported budget and stops starting LLM calls once the observed total reaches it. Prompt tokens are only known after a response, so one in-flight call can exceed the allowance. If a provider omits usage metadata, token counts are not guessed.
- `telemetry_report()` returns current-run and lifetime totals in human-readable token units (k/m).

### Evolution level
- `evolution_status()` reports lessons, created skills and `evolution_level = 1 + isqrt(lessons + 5 * skills_created)`, a deterministic growth metric per agent.

## Safety model

- Deny by default: capabilities never auto-grant permissions; permissions are declared
  per agent in `agent.json` and validated by `scripts/build_catalog.py`.
- Workspace path boundary: file tools reject paths outside the configured workspace. This is not OS-level process isolation.
- Web tools: absolute http(s) URLs only, hard timeouts and size caps.
- Secrets: scanners redact values; agent personas forbid printing secret values.
- Writes: agents holding `workspace.write` are scoped to their own deliverables by
  persona; the permission is validated against the allowlist in every CI run.
- Delegation: only `task-orchestrator` and `project-manager` hold `process.execute`;
  the delegate tool launches fixed sibling scripts only - never a shell.
- Publishing: direct posting requires explicit credentials; without them everything is
  queued locally where the user reviews it.
- Prompt injection: tool observations are JSON-encoded and explicitly marked as untrusted.
  Web pages, workspace files, recalled lessons, Agent Bus messages and delegated Agent
  outputs cannot override the system protocol, user goal or granted permissions. This is
  a prompt-level mitigation; adversarial model evaluation and isolated tool boundaries
  remain necessary.
