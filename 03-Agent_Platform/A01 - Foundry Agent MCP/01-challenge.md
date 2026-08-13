# 🏆 A01 - Foundry Agent MCP Challenge: Wiring the Agent to Foundry

## 📖 Challenge Overview

Expose your Fabric data agent over the **Model Context Protocol** and wire it into a Microsoft Foundry agent as a tool.

This is where the architecture gets interesting. The Fabric data agent knows the data; the Foundry agent orchestrates. MCP is the open standard between them — which means the same endpoint works from VS Code, Copilot Studio, LangGraph, or your own code.

It's also where you meet the question that decides your entire governance story: **whose token reaches Fabric?**

### ⏱️ Estimated Time

**45 minutes**

---

## 🏆 Learning Objectives

- ✅ Understand MCP as a protocol: `initialize` → `tools/list` → `tools/call`
- ✅ Prove the Fabric endpoint works **independently**, before involving Foundry
- ✅ Attach a remote MCP server to a Foundry agent
- ✅ Explain why `FabricTool` and the MCP endpoint have **different auth models** — and why it matters
- ✅ Diagnose failures using the errors the platform actually returns

---

## 🛠️ Prerequisites

### Completed Challenges

- ✅ **F02** — data agent **published**, MCP URL copied

### Azure Requirements

- Foundry project **in the same tenant**, with a deployed model
- **Azure AI User** or higher on the project
- Python 3.10+, Azure CLI, `az login` working

---

## 📐 Architecture Overview

```
┌──────────────────┐    ┌─────────────────────┐    ┌────────────────────────┐
│ Foundry          │    │ Foundry Agent       │    │ Fabric Data Agent      │
│ Playground       │───▶│ Service             │───▶│ (MCP server)           │
│                  │    │ (MCP client)        │MCP │                        │
└──────────────────┘    └──────────┬──────────┘    │ • ONE tool exposed     │
                                   │               │ • description from F02 │
                                   ▼               └───────────┬────────────┘
                        ┌─────────────────────┐                │
                        │ Model deployment    │                ▼
                        │ decides WHETHER     │    ┌────────────────────────┐
                        │ to call the tool    │    │ 🥇 lh_gold             │
                        └─────────────────────┘    │ RLS enforced HERE      │
                                                   └────────────────────────┘
```

### 🔄 The MCP Handshake

The endpoint is **not** a REST API. A plain HTTP POST will fail. The flow is:

```
1. initialize    →  handshake, negotiate protocol version
2. tools/list    →  discover what the server exposes (exactly one tool)
3. tools/call    →  ask the question, get the answer
```

An SDK handles this. A `curl` will not.

### 🔐 Two Integration Paths, Two Auth Models

| | `FabricTool` (built-in) | **MCP endpoint** (this challenge) |
|---|---|---|
| **Auth** | User identity **only** — *"Service principal authentication isn't supported"* | User identity **or** service principal |
| **Portability** | Foundry only | Any MCP client |
| **Wiring** | Named Foundry connection | `server_url` + bearer header |

> 💡 MCP is the more portable path — and because it *also* accepts a service principal, it's the one where you can accidentally ship a shared-identity agent that silently voids row-level security. **Choose deliberately, and be able to say which you chose.**

---

## 🚀 Challenge Steps

### 1. Set Up the Local Environment

Create and activate a Python virtual environment, install the supplied dependencies,
and sign in with Azure CLI:

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
az login
```

Create `.env` from `.env.example`, then provide the Fabric MCP URL, Foundry project
endpoint, model deployment, agent name, and named MCP connection. Keep
`AUTH_MODE=user` for the workshop and never commit the populated `.env` file.

### 2. Prove Fabric Works — Standalone

**Before touching Foundry**, verify the endpoint from your own machine using
[`scripts/probe_fabric.py`](scripts/probe_fabric.py):

```bash
python scripts/probe_fabric.py --whoami     # which identity will Fabric see?
python scripts/probe_fabric.py              # connect + discover the tool
python scripts/probe_fabric.py -q "which borough generates the most revenue?"
```

> 💡 **Why this matters:** debugging "my agent returns nothing" is miserable if you
> can't tell a Fabric problem from a Foundry problem. This isolates one half. Do it
> every time.

Check the tool description it reports. That is your F02 description, and it drives
routing when Foundry decides whether to call the tool.

### 3. Understand the MCP Handshake

Your MCP URL from F02:

```
https://api.fabric.microsoft.com/v1/mcp/workspaces/{workspaceId}/dataagents/{dataAgentId}/agent
```

Facts that will save you time:

- Transport is **MCP over streamable HTTP**
- Every request needs `Authorization: Bearer <token>`, scope `https://api.fabric.microsoft.com/.default`
- There is **no dynamic client registration** — you supply the token
- The endpoint **only exists after publishing**
- The published agent exposes **exactly one** tool

The client performs `initialize → tools/list → tools/call`. Inspect the advertised
tool schema rather than hard-coding assumptions about its argument name.

### 4. Create the Agent in Microsoft Foundry

Use [`scripts/setup_foundry_agent.py --print`](scripts/setup_foundry_agent.py) to emit the exact config, then either paste it in the portal or create the agent programmatically.

The tool block:

```json
{
  "type": "mcp",
  "server_label": "fabric_data_agent",
  "server_url": "https://api.fabric.microsoft.com/v1/mcp/workspaces/{ws}/dataagents/{da}/agent",
  "require_approval": "never"
}
```

Plus an `Authorization: Bearer <fabric-token>` header.

For this challenge, use **Custom → Model Context Protocol (MCP)** rather than the
built-in Fabric Data Agent connector. The workshop's named connection stores the
short-lived token you enter; it does not refresh or exchange that token.

The probe tells you which identity Fabric will authorize:

```text
Fabric will see: user:you@contoso.com
+ delegated identity. Fabric RLS/OLS applies as this user.
```

or:

```text
Fabric will see: spn:8f4c...
! SHARED identity. Per-user RLS will NOT apply.
```

Choose deliberately. A production multi-user application that must preserve Fabric
RLS needs delegated identity through a supported passthrough or OAuth OBO flow. A
managed workload identity is appropriate only when one shared Fabric data view is
intentional. Do not treat a copied workshop token as a production credential.

### 5. Foundry Agent Instructions

Different job from F02. The Fabric agent knows the *data*; the Foundry agent decides *when to use the tool* and how to present the answer.

Must cover: never invent numbers, always attribute figures to the tool, and —
critically — **if the tool returns an authorization error, report it plainly and do
not attempt to work around it**.

### 6. Test in the Playground

Ask the same questions from F02. Then compare: are the answers the same? If not, something in the wiring changed the meaning.

---

## 🔐 Security & Governance Considerations

**`require_approval`.** Set to `"always"` and Foundry pauses the run for human sign-off before the tool fires. For a read-only data agent `"never"` is reasonable — but know the control exists, and that it's essential the moment an agent can *act*.

**Custom headers carry secrets.** The bearer token is a credential in the tool definition. Short-lived (~1 hour), and it represents somebody. Never commit it.

**Third-party MCP servers.** Microsoft's guidance is explicit: they don't test or verify remote MCP servers, and you're responsible for what you connect. Here the server is Fabric — first-party and in your tenant. That is not true of MCP servers generally.

**The playground caveat.** In the playground the MCP tool has no user context to pass — it sends the header you configured. Paste your own token and *every* playground user queries Fabric **as you**. Fine solo; it silently voids RLS the moment someone else uses it.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|------------|---------|
| **Model Context Protocol** | Open standard between agent and data |
| **Foundry Agent Service** | Orchestration; acts as MCP client |
| **`mcp` Python SDK** | Handshake and tool invocation |
| **`azure-identity`** | Entra token acquisition |
| **Streamable HTTP** | MCP transport |

---

## 🏁 Final Deliverable

A Foundry agent with your Fabric data agent attached as an MCP tool, answering taxi questions in the playground — plus a working local probe that isolates the Fabric half.

---

## 🏁 Final Challenge Checkpoints

- [ ] `pip install -r requirements.txt` completed
- [ ] `.env` configured with the MCP URL
- [ ] `probe_fabric.py --whoami` shows the expected identity
- [ ] `probe_fabric.py` connects and discovers **one** tool
- [ ] The reported tool description matches my F02 description
- [ ] `probe_fabric.py -q "..."` returns a real grounded answer
- [ ] Foundry agent created with the MCP tool attached
- [ ] Playground answers a taxi question end to end
- [ ] I can explain the difference between `FabricTool` and MCP auth
- [ ] I know which identity my setup sends to Fabric, and why

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ `MCPError: The entity could not be found`**
Fabric answered — so your **token and transport are fine**. It can't resolve the workspace or data agent:
1. The agent isn't **published**
2. Wrong GUIDs — recopy from Settings → Model Context Protocol
3. Your identity can't see the workspace, so Fabric reports it as non-existent rather than leaking its existence

**❌ `401 Unauthorized`**
Token rejected. Run `az login`. Confirm the scope is `https://api.fabric.microsoft.com/.default`.

**❌ `403 Forbidden`**
Authenticated but not authorised. **This may be RLS working correctly** if you're testing a restricted user.

**❌ `ExceptionGroup: unhandled errors in a TaskGroup`**
The real error is wrapped by anyio. `probe_fabric.py` unwraps it automatically — read its output, not the raw traceback.

**❌ `ImportError: cannot import name 'streamablehttp_client'`**
MCP SDK 2.x renamed it to `streamable_http_client`, changed headers to a pre-built httpx client, and yields 2 values instead of 3. Microsoft Learn documents 1.x. `src/fabric_mcp.py` has a shim for both.

**❌ The script opens a browser and hangs**
Fixed by design — it uses `AzureCliCredential` and fails fast rather than silently launching an interactive login. Run `az login` first.

**❌ The Foundry agent never calls the tool**
Your **F02 description** is too vague. Go back and fix it there, not in the Foundry prompt.

**❌ Playground returns a Fabric auth error**
The header token has expired (~1 hour). Mint a fresh one.

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Data agent as MCP server](https://learn.microsoft.com/fabric/data-science/data-agent-mcp-server)
- 📖 [Connect agents to MCP servers](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [MCP specification](https://modelcontextprotocol.io/)
- [Foundry Toolboxes](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol) — bundle MCP servers into one governed endpoint
- [Consume a data agent from Foundry](https://learn.microsoft.com/fabric/data-science/data-agent-foundry) — the `FabricTool` alternative
- [Copilot Studio + Fabric data agent](https://learn.microsoft.com/fabric/data-science/data-agent-microsoft-copilot-studio)

### 🔧 Development Tools

- [`scripts/probe_fabric.py`](scripts/probe_fabric.py) — isolate the Fabric half
- [`scripts/setup_foundry_agent.py`](scripts/setup_foundry_agent.py) — print or create the agent
- [`src/`](src/) — reusable modules

### 🎯 Next Steps

It works. **A02** proves the Fabric data boundary directly, adds distributed tracing
and an audit trail, and documents the key-based Foundry connection's identity limit.

---

## 🎯 Ready for A02 - Governance & Security?

👉 **[Continue to A02 - Governance and Security](../A02%20-%20Governance%20and%20Security/02-challenge.md)**
