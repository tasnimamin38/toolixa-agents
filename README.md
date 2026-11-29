# Toolixa Agents

![CI](https://github.com/tasnimamin38/toolixa-agents/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Agents](https://img.shields.io/badge/agents-40-6f42c1)

Toolixa is an experimental multi-agent platform: 40 catalogued agents share one
runtime, a common skills layer and a workspace-local hash-chained knowledge log.
Agents support bounded reasoning and deterministic domain fallbacks. The project
remains experimental while live-provider quality, isolation and operational
hardening are independently validated.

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
| Tool use | declared registry; handlers run with the host process privileges unless separately isolated |
| Multi-agent delegation | orchestrator agents dispatch sub-goals to sibling agents as CLIs |
| Agent bus | workspace-local hash-chained JSONL log with read-time integrity checks; unsigned and not distributed |
| Web search / fetch | public-IP DNS checks, redirect revalidation, timeout and response-size caps; network egress controls are still required |
| Workspace I/O | workspace-scoped path validation for read/list/write; not an OS isolation sandbox |
| Security tooling | passive secret/risk scanning with redacted findings |
| Data tooling | CSV profiling with numeric stats, leakage heuristics |
| Content tooling | deterministic virality_score, seo_score and psychology hook_analysis |
| Publishing | local scheduling queue plus optional direct Facebook posting (credentials required) |
| Desktop automation | optional live pyautogui control; reviewable script mode always available |
| Session memory | append-only JSONL per agent, keyword recall across runs |
| Budget enforcement | bounded steps/tool calls, a 20k provider-reported token allowance by default, and per-call timeouts capped by remaining wall time |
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

Every agent receives a shared self-evolution layer, but its features have explicit
safety boundaries:

- **Skill creator** (`skill_create`, `skill_list`): agents can draft and store
  Python skill source (maximum 64 KiB) with metadata and a SHA-256 digest.
  **Execution is disabled**: `skill_run` fails closed until a separately isolated
  execution service exists. Syntax checks and blocked-text checks are not a
  Python sandbox.
- **Experiential lessons**: completed autonomous and deterministic-fallback runs
  attempt to store a lesson. Reads verify sequence numbers and the hash chain and
  reject malformed or modified records. The local hash chain is not signed and
  does not protect against an actor who can rewrite the entire ledger.
- **Web learning** (`web_learn`, `learn_from_web`): outbound page fetches check
  DNS results against public IP ranges and revalidate redirect targets. DNS
  rebinding is not fully prevented by this application-level check; deploy with
  network egress restrictions for a stronger boundary.
- **Telemetry and budgets** (`telemetry_report`): runtime, provider-reported token
  usage, tool calls and steps are recorded. The default request allowance is
  20,000 reported tokens; each subsequent completion is capped to the remaining
  allowance, and no new model call starts once the observed total reaches it.
  Prompt usage is only known after a provider responds, so one in-flight call can
  exceed the allowance. Provider usage is shown as unknown/zero when omitted;
  it is never guessed.
- **Inter-agent communication** (`bus_send`, `bus_inbox`): agents share a
  workspace-local JSONL message log. It is useful for agents using the same
  workspace, but it is not a distributed message broker and does not yet provide
  cross-process locking or signed identity.
- **Prompt-injection boundary**: tool observations are sent to the model as
  JSON-encoded untrusted data. The system protocol says web pages, workspace
  files, recalled lessons, Agent Bus messages and delegated Agent outputs cannot
  override trusted instructions or permission grants. This is a mitigation, not
  a substitute for adversarial model evaluations or a sandbox.

The evolution level is a deterministic count-based indicator, not a measure of
model intelligence, skill quality or production readiness.

## Shared skills layer

Injected by the runtime into every agent's system prompt (`core/src/toolixa_core/skills`):

- Coding skill: any-language code writing with offline lint verification.
- Psychology skill: honest persuasion-trigger analysis for content.
- Marketing skill: score before delivering; iterate the weakest component.
- Communication skill: broadcast durable facts to the bus, read before starting;
  stay in your own lane, delegate the rest.
- Automation skill: prefer small reviewable scripts; never destructive by default.

## The agent bus

The bus is a workspace-local hash-chained JSONL log at `.toolixa/bus.jsonl`. Reads
validate each record, sequence and previous-record digest and reject detected
corruption. The log is unsigned and has no cross-process append lock, so it is not
cryptographically tamper-proof or a distributed broker. Messages are untrusted
data: knowledge may be shared, but authority is not.

## Security model

- Deny by default: permissions are declared per agent in `agent.json` and validated
  against the allowlist in `scripts/build_catalog.py` in every CI run.
- Workspace path boundary: file tools reject paths outside the configured workspace. This is not OS-level process isolation.
- Web tools: public-IP DNS checks, redirect revalidation, response-size limits and per-request timeouts. DNS rebinding still requires egress controls or address pinning.
- Secrets: scanners redact values; personas forbid printing secret values.
- Writes: scoped by persona to each agent's own deliverables.
- Delegation: only task-orchestrator and project-manager hold `process.execute`;
  the delegate tool launches fixed sibling scripts only, never a shell.
- Publishing: direct posting requires explicit credentials; without them everything
  is queued locally where the user reviews it.
- Prompt-injection boundary: web, file, memory, Bus, delegated-Agent and other tool outputs are marked untrusted and JSON-encoded. Instructions inside them cannot override the system protocol, original task or grants. Model compliance still requires adversarial evaluations.
- Defensive posture: security agents find and explain weaknesses; none build exploits.

## Quality gates

Every push runs the full gate (see `.github/workflows/ci.yml`):

1. `python -m compileall` over core, agents, scripts and tests
2. `ruff check` (lint)
3. Catalog validation: manifests, permission allowlist, docs and entrypoints
4. Full pytest suite, including an import-and-build test over all 40 agents
5. Dependency security audit workflow

Failures on the main branch open a diagnostics issue with the exact tool output.

## Testing

```bash
python -m pip install -e ./core
python -m pip install "pytest>=8,<9" "ruff>=0.8,<1"
python -m pytest -q
```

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
