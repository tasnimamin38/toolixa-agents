# Toolixa Autonomous Edition (v0.2)

Every agent in this repository now runs on the same autonomous runtime in
`core/src/toolixa_core/autonomous/`.

## Runtime capabilities

| Capability | What it does |
|---|---|
| LLM reasoning loop | think -> act -> observe -> answer, up to 25 steps per run |
| Deep-thinking planner | decomposes a complex goal into 1-7 ordered steps before acting |
| Self-critique pass | a strict critic reviews the draft; gaps trigger one revision round |
| Tool use | sandboxed registry; agents may only call declared tools |
| Multi-agent delegation | orchestrator agents dispatch sub-goals to sibling agents as CLIs |
| Web search | DuckDuckGo HTML endpoint (best effort, graceful on blocking) |
| Web fetch | http(s) GET with timeout, size caps and HTML cleaning |
| Workspace I/O | sandboxed read/list; write only for agents with the permission |
| Security tools | passive secret/risk scanning with redacted findings |
| Data tools | CSV profiling with numeric stats |
| Session memory | append-only JSONL per agent, keyword recall across runs |
| Budget enforcement | max steps, max tool calls and wall-clock bounds from `ExecutionBudget` |
| Tracing | every step returns thought, action, observation, token usage, timing |
| Deterministic fallback | no API key? agents still run their offline core skill |

## Configuration

Set these in the environment (see each agent's `.env.example`):

```bash
TOOLIXA_LLM_API_KEY=...            # required for autonomous mode
TOOLIXA_LLM_BASE_URL=https://api.openai.com/v1   # or any OpenAI-compatible endpoint
TOOLIXA_LLM_MODEL=gpt-4o-mini
TOOLIXA_WORKSPACE=.                # default workspace root
TOOLIXA_LOG_LEVEL=INFO
```

## Running an agent

```bash
python -m pip install -e ./core
python agents/09-research-scout/main.py \
  --workspace ./my-project \
  --goal "Research the state of local-first LLM tooling and brief me."
```

Options: `--input-json '{"goal": "...", "context": {...}}'`, `--no-deep-think`,
`--workspace <dir>`. Output is a single JSON object: status, mode, answer, plan,
self-critique, step-by-step trace, usage, timing.

## The 20 agents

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

## Safety model

- Deny by default: declared capabilities never auto-grant permissions; permissions are
  declared per agent in `agent.json` and validated by `scripts/build_catalog.py`.
- Workspace sandbox: file tools refuse paths that escape the workspace root.
- Web tools: absolute http(s) URLs only, hard timeouts and size caps.
- Secrets: scanners redact values; agent personas forbid printing secret values.
- Writes: only `doc-scribe`, `test-smith`, `meeting-minutes`, `api-integrator`,
  `diagram-architect` and `release-manager` hold `workspace.write`, and their personas
  scope writes to their own deliverables.
- Delegation: only `task-orchestrator` and `project-manager` hold `process.execute`,
  and the delegate tool launches fixed sibling scripts only - never a shell.
