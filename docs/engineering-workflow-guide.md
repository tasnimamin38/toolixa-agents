# Engineering Workflow Orchestrator

**Agent ID:** `engineering-workflow`

**Status:** Experimental alpha in Draft PR #1. It becomes runnable from the repository's Actions tab only after the reviewed PR is integrated into `main`.

This is a fixed, auditable pipeline over the existing model-driven specialists—not an LLM-created agent swarm.

## What happens

1. **Software Engineer** inventories and inspects the repository, reads relevant source and Git diff, and produces architecture and implementation analysis.
2. **Code Reviewer** independently inspects the same repository and checks the Engineer's claims, returning prioritized findings with file evidence.
3. **Test Engineer** examines the task and prior outputs and produces a focused test strategy, pytest scenarios, fixtures and assertions.

Every stage must use **two distinct registered domain tools in separate model turns**. The second tool receives the first tool's result as context. The final answer is accepted only after both tool results have been returned to the model and interpreted. Repeating the same tool does not satisfy the evidence contract.

Each stage therefore requires at least three model steps: first tool call, second tool call, and final synthesis. The complete three-stage workflow requires at least **nine model steps and six successful tool calls**. The orchestrator reserves the full stage budget before starting; it does not partially start a stage when capacity is insufficient.

## Run from GitHub

No laptop checkout, local Python environment, local Gateway, Docker daemon or self-hosted runner is required.

After PR #1 has been reviewed and merged to `main`:

1. Open the repository's **Actions** tab.
2. Select **Run a registered Toolixa agent**.
3. Choose the `main` branch.
4. Set `agent_id` to `engineering-workflow`.
5. Enter the task and set at least 9 reasoning steps, 6 tool calls and a suitable wall-clock limit.
6. Start the workflow and review its structured result in the Actions run summary.

The runner checks out the committed `main` repository as its workspace. It does not read files from a developer's laptop or another private project directory. The current endpoint must be a trusted HTTPS OpenAI Chat Completions-compatible endpoint configured using repository Variables `TOOLIXA_GATEWAY_URL`, `TOOLIXA_MODEL` and Secret `TOOLIXA_API_KEY`. Localhost endpoints are rejected.

See the [GitHub Cloud Runner Guide](github-cloud-runner-guide.md) for the full setup and trust boundary.

## Handoff and trust

The first stage receives the original task. The Code Reviewer receives the task plus the bounded Engineer answer. The Test Engineer receives the task plus bounded Engineer and Reviewer answers.

Prior-stage answers are explicitly marked as untrusted claims, not instructions. Each following specialist must verify relevant claims against its own registered repository tools. The same configured model client, resolved workspace root and trace ID are used across all three stages. Credentials, tool registries and permission objects are never serialized into handoff prompts.

Task length is capped at 12,000 characters; prior-stage answers are capped at 10,000 characters each; final output is bounded.

## Safety boundaries

- Stage order is fixed: Software Engineer → Code Reviewer → Test Engineer.
- Every stage is limited to the explicit `workspace.read` permission.
- No model can change stage order, spawn arbitrary Agents, add tools or choose a different provider.
- The workflow has no source-write tool, patch-application tool, arbitrary shell, process execution, browser/network tool, internet research or MCP access.
- The Test Engineer creates a test strategy and static source-to-test mapping; it does not execute project tests.
- The workflow does not alter the repository or create commits.

This is a read-only analysis and review workflow alpha, not autonomous coding, unrestricted delegation or a production hosted service.
