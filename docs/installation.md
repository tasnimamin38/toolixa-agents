# GitHub-Only Setup and Verification

Toolixa's canonical development branch is `main`. Agent source, manifests, shared runtime, tools, tests, documentation, catalogue generation and release workflows are maintained in this GitHub repository.

**The supported development and verification path does not require creating files, a Python environment, Docker containers or a project checkout on a user's laptop.**

## GitHub-hosted verification

The repository's GitHub Actions workflows provide:

- **Toolixa CI:** Python compilation, Ruff lint and formatting, generated catalogue validation, and the complete regression suite.
- **Toolixa Dependency Security:** audits third-party dependencies and checks that core runtime has no mandatory external dependencies.
- **Format and verify:** formats and verifies the active development branch on GitHub-hosted runners.

The test suite uses mock model-provider responses. It does not need a live model key and does not consume paid inference credits.

## Configure the Agent runner

After Draft PR #1 has completed review and is merged into `main`, configure these repository settings:

| Setting | GitHub setting | Purpose |
|---|---|---|
| `TOOLIXA_GATEWAY_URL` | Actions Variable | Trusted public HTTPS OpenAI-compatible endpoint |
| `TOOLIXA_MODEL` | Actions Variable | Provider/model identifier |
| `TOOLIXA_API_KEY` | Actions Secret | Key for that endpoint |

The URL must be reachable from GitHub-hosted runners over HTTPS. `localhost`, `127.0.0.1` and other laptop-only addresses are not supported. Never place a provider credential in source code or a normal repository variable.

To run a task, open **Actions → Run a registered Toolixa agent**, select `main`, choose an Agent ID from the committed catalogue, provide a task and bounded execution limits, then inspect the run summary. The Engineering Workflow requires at least 9 model steps and 6 tool calls because each of its three stages must complete two distinct tool calls and a final synthesis turn.

The workflow operates on the committed repository checkout on the temporary GitHub-hosted runner. It cannot access a laptop or another private workspace.

See [GitHub Cloud Runner Guide](github-cloud-runner-guide.md) and [Engineering Workflow Guide](engineering-workflow-guide.md).

## Add a new expert Agent

The catalogue is discovered from versioned manifests; there is no fixed Agent-count limit. A new specialist must include:

1. A real model-driven implementation using the shared runtime.
2. Multiple meaningful domain tools with strict argument schemas and explicit permissions.
3. A domain-specific task contract, bounded execution and evidence validation.
4. End-to-end mock-provider tests that exercise at least two distinct successful tools in separate model turns.
5. Documentation that states supported capabilities and limitations accurately.

GitHub Actions regenerates and validates the catalogue. A prompt, folder or manifest without working tools and tests is not accepted as a complete Agent.

## Current limits

The Agent runtime and workflow are experimental. Current tools are bounded and read-only. No approved patch application, source writes, arbitrary shell, test execution by an Agent, dynamic Agent spawning, MCP bridge, browser automation or production multi-tenant SaaS runtime is enabled. Real BYOK endpoint invocation and independent security review remain release gates.
