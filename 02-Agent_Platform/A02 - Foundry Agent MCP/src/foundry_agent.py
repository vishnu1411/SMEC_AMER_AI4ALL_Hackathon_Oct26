"""
foundry_agent.py — create a Foundry agent with the Fabric data agent attached as an MCP tool.

THE WIRING
----------
Foundry's MCP tool takes a remote MCP server:

    {"type": "mcp",
     "server_label": "fabric_data_agent",
     "server_url":   "https://api.fabric.microsoft.com/v1/mcp/workspaces/{ws}/dataagents/{da}/agent",
     "require_approval": "never"}

The one wrinkle: the Fabric MCP endpoint requires an `Authorization: Bearer <fabric-token>`
header on every request, and it does NOT support dynamic client registration. So the
token has to be supplied by the caller. That gives you two designs, and the choice is
a governance decision, not a plumbing detail:

  A. TOKEN-PER-RUN (this file, --mode headers)
     Mint a Fabric token for the CURRENT USER and pass it as a custom header when the
     run is created. Per-user RLS is preserved end to end. The cost is that the token
     is short-lived, so you refresh it per run, and the agent definition is not
     self-contained. This is the right default for a multi-user chat surface.

  B. SHARED PRINCIPAL (--mode spn)
     Configure a service principal token once. Simple, stateless, and every user sees
     the same slice of data. Legitimate for a single-tenant internal dashboard;
     indefensible for a Teams bot serving a whole department. Say which you chose.

  C. ORCHESTRATOR-SIDE MCP (see chat.py --direct)
     Skip Foundry's MCP tool and call Fabric's MCP endpoint from your own code, then
     hand the result to the model. Most control over identity and auditing, least
     "magic". This is what the local demo defaults to, and it is the easiest to
     deploy to Container Apps.

Note also `require_approval`: set to "always" and Foundry pauses the run and asks
before invoking the tool. That is a real human-in-the-loop control, and a good thing
to show a security reviewer.
"""

from __future__ import annotations

import json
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
    """The tool block you attach to a Foundry agent (or a Foundry Toolbox)."""
    return {
        "type": "mcp",
        "server_label": SERVER_LABEL,
        "server_url": settings.mcp_url,
        "require_approval": require_approval or settings.require_approval,
    }


def toolbox_payload(settings: Settings, description: str = "") -> dict[str, Any]:
    """Foundry recommends registering MCP servers as a Toolbox, then pointing agents at
    the toolbox. Benefit: you can change the tool set centrally without redeploying
    agents, and the toolbox is an org-governed resource rather than an ad-hoc URL."""
    return {
        "description": description or "Fabric data agent exposed as an MCP tool",
        "tools": [mcp_tool_definition(settings)],
    }


@dataclass
class AgentHandle:
    id: str
    name: str
    model: str

    def render(self) -> str:
        return f"agent id={self.id} name={self.name} model={self.model}"


def create_agent(settings: Settings, fabric_token: str | None = None) -> AgentHandle:
    """Create a Foundry agent with the Fabric MCP tool attached.

    fabric_token: if supplied, sent as the Authorization header for the MCP server.
                  Omit it and Foundry will call the endpoint unauthenticated, which
                  Fabric will reject - so for a real run you must pass one.
    """
    settings.require_foundry()
    settings.require_fabric()

    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential

    client = AIProjectClient(endpoint=settings.project_endpoint, credential=DefaultAzureCredential())

    tool = mcp_tool_definition(settings)
    headers = {"Authorization": f"Bearer {fabric_token}"} if fabric_token else {}
    if headers:
        tool["headers"] = headers

    agents = client.agents
    agent = agents.create_agent(
        model=settings.model_deployment,
        name=settings.agent_name,
        instructions=INSTRUCTIONS,
        tools=[tool],
    )
    return AgentHandle(id=agent.id, name=getattr(agent, "name", settings.agent_name), model=settings.model_deployment)


def run_once(settings: Settings, agent_id: str, question: str, fabric_token: str | None = None) -> str:
    """Single-turn run against an existing Foundry agent."""
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential

    client = AIProjectClient(endpoint=settings.project_endpoint, credential=DefaultAzureCredential())
    agents = client.agents

    thread = agents.threads.create()
    agents.messages.create(thread_id=thread.id, role="user", content=question)

    kwargs: dict[str, Any] = {"thread_id": thread.id, "agent_id": agent_id}
    if fabric_token:
        # Per-run header injection: this is what keeps the END USER's identity on the
        # Fabric call, and therefore what keeps RLS meaningful.
        kwargs["tool_resources"] = {
            "mcp": [{"server_label": SERVER_LABEL, "headers": {"Authorization": f"Bearer {fabric_token}"}}]
        }

    run = agents.runs.create_and_process(**kwargs)
    if run.status == "failed":
        return f"Run failed: {run.last_error}"

    msgs = list(agents.messages.list(thread_id=thread.id))
    for m in msgs:
        if getattr(m, "role", "") == "assistant" and getattr(m, "text_messages", None):
            return m.text_messages[-1].text.value
    return "(no assistant response)"


def print_manual_setup(settings: Settings) -> str:
    """For the portal path. Sometimes you just want to click it and be sure the
    endpoint works before writing any code."""
    return f"""
Manual setup in the Foundry portal
----------------------------------
1. Foundry portal -> your project -> Build and customize -> Agents -> New agent
2. Model: {settings.model_deployment}
3. Instructions: paste INSTRUCTIONS from src/foundry_agent.py
4. Tools -> Add -> MCP server (custom)
     server label : {SERVER_LABEL}
     server URL   : {settings.mcp_url}
     approval     : {settings.require_approval}
     headers      : Authorization: Bearer <a Fabric token, scope api.fabric.microsoft.com/.default>
5. Try in playground.

Equivalent Toolbox REST call (recommended - centrally governed):

curl -X POST "$FOUNDRY_PROJECT_ENDPOINT/toolboxes/fabric-toolbox/versions?api-version=v1" \\
  -H "Content-Type: application/json" \\
  -H "Authorization: Bearer $AGENT_TOKEN" \\
  -d '{json.dumps(toolbox_payload(settings), indent=2)}'

Get a Fabric token for the header with:
  az account get-access-token --resource https://api.fabric.microsoft.com --query accessToken -o tsv
"""
