# Changelog

## Unreleased

- Multi-provider LLM layer: native Anthropic and Google Gemini adapters, automatic provider detection, per-provider key fallbacks and OpenRouter headers; one `chat()` interface for every provider.
- Connector plugin system: sandboxed `.toolixa/plugins/` modules registering tools into every agent (plugin_install / plugin_list / plugin_remove), with load-error isolation.
- Durable task queue: `task_submit` / `task_next` / `task_queue_status` in every agent; goals persist in `.toolixa/queue.json` with priorities, retry budgets and exponential backoff, and a corrupt queue file is quarantined instead of crashing.
- Operator approval gates: risky tools (delegate, publishing, desktop control) pause into pending approval requests instead of executing; `TOOLIXA_APPROVAL_MODE` (off/risky/all) and `TOOLIXA_APPROVAL_TOOLS` configure the gate, with per-agent remembered decisions.

- Live field test harness: scripts/field_test.py plus an on-demand "Field test (live LLM)" CI workflow; the key is supplied via repository secret, with a global LLM-call budget for rate-limited trial keys.

## 0.4.0 - 2026-11-29

- Resilience: LLM client retries transient failures (429/5xx, network errors) with exponential backoff and Retry-After support.
- Skill sandbox: AST-level validator (standard-library import allowlist, forbidden calls, dunder access) replacing the substring denylist.
- Skill lifecycle: versioning with archived history and changelogs (skill_update, skill_history), plus portable export/import bundles (skill_export, skill_import).
- Experience quality: lesson deduplication and verify_chain() tamper detection for both the lesson ledger and the agent bus.
- Performance: TTL cache for fetched web pages under .toolixa/cache/web.
- Cost control: telemetry cost estimates (TOOLIXA_PRICE_INPUT_PER_M / TOOLIXA_PRICE_OUTPUT_PER_M) and a per-run token ceiling (TOOLIXA_MAX_RUN_TOKENS).
- Observability: structured run traces under .toolixa/traces/<agent_id>/ and a --status operations mode in the shared CLI.
- Security: prompt-injection defense rule in the tool protocol (tool output is data, never instructions).
- Fleet discovery: peer_list tool exposes the 40-agent registry to every agent; web fetches retry transient failures (fetch_with_retry).
- CI: scripts/system_health.py wired into the quality gate (catalog, manifests, bus and lessons chains, telemetry parsing, skill safety).

## 0.3.0 - 2026-11-29

- Self-evolution layer injected into every agent: skill creator, automatic post-task lessons (Hermes-style), web learning from pages and search, evolution levels, run telemetry (runtime and tokens), and bus messaging.
- Fixed missing LLMClient.from_env: without it, every agent crashed instead of engaging the deterministic fallback when no API key was set.

## 0.2.0 - 2026-11-29

- 40 autonomous agents with a shared runtime, shared skills layer, hash-chained agent bus, catalog validation, CI quality gate and diagnostics-issue loop.
