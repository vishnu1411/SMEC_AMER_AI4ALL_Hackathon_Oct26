"""Create a Foundry prompt agent that uses the portal-created Fabric MCP connection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config import Settings

SERVER_LABEL = "fabric_data_agent"

INSTRUCTIONS = """You are an enterprise data analyst assistant.

You have one tool: a Microsoft Fabric data agent that answers questions grounded in
governed enterprise data in OneLake. Use it for ANY question about business data,
metrics, customers, sales, operations or history.

Rules:
- Never invent numbers. If the Fabric tool did not return a figure, say you do not have it.
- Always state what the figure represents and, when the tool provides it, the period
  and the source table or model.
- If the tool returns an authorization error, tell the user plainly that they do not
  have access to that data. Do NOT attempt to work around it, rephrase to evade it, or
  answer from general knowledge. The access boundary is intentional.
- If a question cannot be answered from the available data, say so and suggest what
  data would be needed.
- Be concise. Lead with the answer, then the supporting detail."""


def mcp_tool_definition(settings: Settings, require_approval: str | None = None) -> dict[str, Any]:
    """Return a secret-free preview of the MCP tool attached to the agent."""
    return {
        "type": "mcp",
        "server_label": SERVER_LABEL,
        "server_url": settings.mcp_url,
        "require_approval": require_approval or settings.require_approval,
        "project_connection_id": settings.mcp_connection_name,
    }


@dataclass
class AgentHandle:
    id: str
    name: str
    version: str
    model: str

    def render(self) -> str:
        return f"agent id={self.id} name={self.name} version={self.version} model={self.model}"


def create_agent(settings: Settings) -> AgentHandle:
    """Create a prompt-agent version that references the named MCP connection."""
    settings.require_foundry()
    settings.require_fabric()

    from azure.ai.projects import AIProjectClient
    from azure.ai.projects.models import MCPTool, PromptAgentDefinition
    from azure.identity import DefaultAzureCredential

    with AIProjectClient(
        endpoint=settings.project_endpoint,
        credential=DefaultAzureCredential(),
    ) as project_client:
        connection = project_client.connections.get(settings.mcp_connection_name)
        tool = MCPTool(
            server_label=SERVER_LABEL,
            server_url=settings.mcp_url,
            require_approval=settings.require_approval,
            project_connection_id=connection.id,
        )
        agent = project_client.agents.create_version(
            agent_name=settings.agent_name,
            definition=PromptAgentDefinition(
                model=settings.model_deployment,
                instructions=INSTRUCTIONS,
                tools=[tool],
            ),
        )
    return AgentHandle(
        id=agent.id,
        name=agent.name,
        version=str(agent.version),
        model=settings.model_deployment,
    )


def run_once(settings: Settings, agent_name: str, question: str) -> str:
    """Send one question to the current version of a Foundry prompt agent."""
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential

    with AIProjectClient(
        endpoint=settings.project_endpoint,
        credential=DefaultAzureCredential(),
    ) as project_client:
        openai_client = project_client.get_openai_client()
        response = openai_client.responses.create(
            input=question,
            extra_body={"agent_reference": {"name": agent_name, "type": "agent_reference"}},
        )
    return response.output_text or "(no assistant response)"


def print_manual_setup(settings: Settings) -> str:
    """Describe the current portal connection that the SDK path reuses."""
    return f"""
Manual setup in the Foundry portal
----------------------------------
1. Agents -> New agent -> Build an agent
2. Tools -> Add -> Add tools -> Custom -> Model Context Protocol (MCP)
3. Name: {settings.mcp_connection_name}
4. Remote MCP Server endpoint: {settings.mcp_url}
5. Authentication: Key-based
6. Credential key: Authorization
7. Credential value: Bearer <Fabric token>

The programmatic path resolves this project connection by name and attaches its ID
to MCPTool. It never reads, prints, or embeds the stored credential.
"""
