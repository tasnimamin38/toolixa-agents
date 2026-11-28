"""Model-driven API architect backed by local OpenAPI JSON inspection."""

from toolixa_core.agent_runtime_cli import run_agent_cli
from toolixa_core.agent_tools import (
    CompareOpenAPIContractsTool,
    InspectOpenAPITool,
    ListWorkspaceFilesTool,
    ReadWorkspaceFileTool,
)
from toolixa_core.runtime.agent import AgentDefinition


def build_agent() -> AgentDefinition:
    return AgentDefinition(
        id="api-architect",
        name="API Architect",
        system_prompt=(
            "You are a principal API architect. Inspect local OpenAPI 3.x JSON contracts and related source files. Compare old and new API contracts to identify breaking changes. "
            "Produce endpoint inventories, auth requirements that are actually documented, request/response models, "
            "integration gaps, compatibility risks and a concrete implementation map. Explicitly flag absent details. "
            "Do not call endpoints, fetch remote URLs, modify files or claim an integration has been deployed."
        ),
        min_tool_calls=2,
        min_distinct_tools=2,
        tools=(
            ListWorkspaceFilesTool(),
            ReadWorkspaceFileTool(),
            InspectOpenAPITool(),
            CompareOpenAPIContractsTool(),
        ),
    )


if __name__ == "__main__":
    raise SystemExit(run_agent_cli(build_agent(), description=__doc__ or "API Architect"))
