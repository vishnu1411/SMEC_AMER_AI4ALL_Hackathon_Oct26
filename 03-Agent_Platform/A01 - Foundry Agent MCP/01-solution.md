# 🏆 A01 - Foundry Agent MCP: Solution Walkthrough

## 📖 Objective

Connect the published Fabric data agent to a Foundry agent over MCP — proving each half independently along the way.

### ⏱️ Estimated Time

**45 minutes**

---

## 🧩 Challenge Steps & Outcomes

## 1\. Set Up the Local Environment

```bash
cd "03-Agent_Platform/A01 - Foundry Agent MCP"

python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
cp .env.example .env
az login
```

Fill in `.env`:

```bash
FABRIC_MCP_URL=https://api.fabric.microsoft.com/v1/mcp/workspaces/<ws>/dataagents/<da>/agent
AUTH_MODE=user
FOUNDRY_PROJECT_ENDPOINT=https://<resource>.services.ai.azure.com/api/projects/<project>
MODEL_DEPLOYMENT_NAME=gpt-4o-mini
```

---

## 2\. Prove Fabric Works — Standalone

### Step 1: Who will Fabric think you are?

```bash
python scripts/probe_fabric.py --whoami
```

```
[1/3] identity
  Fabric will see: user:you@contoso.com
  tenant         : 72f988bf-86f1-41af-91ab-2d7cd011db47
  + delegated identity. Fabric RLS/OLS applies as this user.
```

> 🔐 **`user:` prefix = delegated identity.** Fabric applies *your* row-level security. If you see `spn:`, every caller shares one identity and per-user RLS silently does nothing. This one line is the entire governance story.

### Step 2: Connect and discover

```bash
python scripts/probe_fabric.py
```

```
[2/3] connect and discover tools
  connected. 1 tool(s) advertised:
    name        : nyc_taxi_agent
    question arg: question
    description : Answers questions about New York City yellow taxi trips in June 2018...
```

**Check that description.** It's your F02 text, and it's what Foundry's model uses to route. If it's thin, the probe warns you — go back to F02 and republish.

### Step 3: Ask a real question

```bash
python scripts/probe_fabric.py -q "which borough generates the most revenue?"
```

```
[3/3] ask: which borough generates the most revenue?
  answered in 4,182ms via tool 'nyc_taxi_agent'

Manhattan generates the most revenue, with $118,240,552.31 across 7,821,044 trips
in June 2018...

  audited -> audit/audit.jsonl
```

### 💡 Why Probe Before Wiring Foundry

Once both halves are connected, a failure could be:

- the Fabric agent, the MCP endpoint, the token, the Foundry tool config, the Foundry model, or the Foundry prompt

The probe eliminates the first three in ten seconds. **Isolating failure surfaces is the single most valuable debugging habit in distributed systems**, and this is the cheapest place to practise it.

---

## 3\. Understand the MCP Handshake

From `src/fabric_mcp.py`:

```python
async with _connect(self.url, self._headers()) as session:
    listed = await session.list_tools()          # tools/list
    tool = listed.tools[0]                       # exactly one
    arg = next(iter((tool.inputSchema or {}).get("properties", {})), "question")
    result = await session.call_tool(tool.name, {arg: question})   # tools/call
```

### 💡 Discovering the Argument Name

We read the argument name from the tool's input schema rather than hard-coding `"question"`. If Fabric renames it in a future preview build, this keeps working. Small habit, real robustness.

### ⚠️ MCP SDK 1.x vs 2.x

The SDK changed in a way Learn hasn't caught up with:

| | 1.x | 2.x |
|---|---|---|
| Function | `streamablehttp_client` | `streamable_http_client` |
| Headers | `headers={...}` kwarg | Pre-built `httpx.AsyncClient` |
| Yields | 3 values | 2 values |

`src/fabric_mcp.py` detects and supports both. If you write your own client from the Learn sample and get `ImportError`, this is why.

---

## 4\. Create the Agent in Microsoft Foundry

> 🔑 **This is where the Foundry agent gets created.** Everything before this point
> lives in Fabric or on your laptop. From here on you are building an *orchestrating*
> agent in Foundry that calls your Fabric data agent as a tool.

You can do this two ways. **Do the portal path first** — it makes the moving parts
visible. The programmatic path is for repeating it.

First, print the exact configuration without creating anything:

```bash
python scripts/setup_foundry_agent.py --print
```

That emits the MCP tool JSON, the portal click-path, and an equivalent Toolbox `curl`.

---

### 🖱️ Path A — Foundry portal (do this first)

#### 4.1 Open the Agents page

Go to the [Foundry portal](https://ai.azure.com/) and open your project. In the left
navigation, under **Build and customize**, select **Agents**.

[![Foundry portal Agents page](https://learn.microsoft.com/fabric/data-science/media/how-to-consume-data-agent/foundry-agents.png)](https://learn.microsoft.com/fabric/data-science/data-agent-foundry)

You'll see any existing agents. Select **New agent**.

> 💡 A new agent gets a generated ID and a default name. You can rename it, but note
> that in code you reference an agent as `<agent_name>:<version>` — so pick something
> you can live with, like `nyc-taxi-orchestrator`.

#### 4.2 Set the model

Choose your deployed model — `gpt-4o-mini` is plenty. This model **only orchestrates**:
it decides whether to call the tool and writes the final wording. It does **not**
generate the SQL — the Fabric data agent has its own model for that.

#### 4.3 Add the Fabric data agent as a tool

In the agent's setup panel, find **Knowledge** (or **Tools**) and select **Add**.

[![Add a knowledge source](https://learn.microsoft.com/fabric/data-science/media/how-to-consume-data-agent/add-knowledge.png)](https://learn.microsoft.com/fabric/data-science/data-agent-foundry)

You now choose how to connect. **Two options, and they are not equivalent:**

| Option | What it is | Auth |
|--------|-----------|------|
| **Microsoft Fabric** (built-in) | The `FabricTool` connection | User identity **only** — SPN unsupported |
| **MCP server** (custom) | The portable MCP endpoint | User identity **or** SPN |

**This hackathon uses the MCP server option** — it's the portable one, and it's what
`src/foundry_agent.py` generates. If you also want to see the built-in path, selecting
**Microsoft Fabric** looks like this:

[![Select Microsoft Fabric as the source](https://learn.microsoft.com/fabric/data-science/media/how-to-consume-data-agent/select-fabric.png)](https://learn.microsoft.com/fabric/data-science/data-agent-foundry)

#### 4.4 Configure the MCP server

Choose **MCP server**, then supply:

| Field | Value |
|-------|-------|
| **Server label** | `fabric_data_agent` |
| **Server URL** | your MCP URL from F02 |
| **Approval** | `never` (read-only tool; see the note below) |
| **Header** | `Authorization: Bearer <fabric-token>` |

Mint the token with:

```bash
az account get-access-token --resource https://api.fabric.microsoft.com --query accessToken -o tsv
```

> 💡 If you use the built-in **Microsoft Fabric** connector instead, you supply the
> `workspace-id` and `artifact-id` as custom keys (tick **Is Secret**) rather than a
> URL — the connection dialog looks like this:
>
> [![Create a Fabric connection](https://learn.microsoft.com/fabric/data-science/media/how-to-consume-data-agent/create-connection.png)](https://learn.microsoft.com/fabric/data-science/data-agent-foundry)

#### 4.5 Write the agent instructions

Paste the instructions from step 5 below into the **Instructions** box. Foundry treats
the Fabric data agent as a tool, so you can refer to it as such.

[![Add instructions to the Foundry agent](https://learn.microsoft.com/fabric/data-science/media/how-to-consume-data-agent/instructions-foundry.png)](https://learn.microsoft.com/fabric/data-science/data-agent-foundry)

#### 4.6 Save and open the playground

Select **Try in playground**. You now have a Foundry agent whose only tool is your
Fabric data agent.

[![Foundry agent playground](https://learn.microsoft.com/azure/foundry-classic/agents/media/quickstart/agent-playground.png)](https://learn.microsoft.com/azure/foundry-classic/agents/quickstart)

---

### 💻 Path B — Programmatic (repeatable)

Once the portal path works, create the same agent in code:

```bash
python scripts/setup_foundry_agent.py --create --ask "which borough generates the most revenue?"
```

What it does, in `src/foundry_agent.py`:

```python
project_client = AIProjectClient(endpoint=..., credential=DefaultAzureCredential())

tool = {
    "type": "mcp",
    "server_label": "fabric_data_agent",
    "server_url": settings.mcp_url,
    "require_approval": "never",
    "headers": {"Authorization": f"Bearer {fabric_token}"},
}

agent = project_client.agents.create_agent(
    model=settings.model_deployment,
    name=settings.agent_name,
    instructions=INSTRUCTIONS,
    tools=[tool],
)
```

Save the printed `AGENT_ID` — you'll reference it in A02.

---

### ⚠️ About That Token

It **expires in about an hour** and it represents **you**.

That's fine for a solo playground demo. But in the playground the MCP tool has no user
context to pass — it sends whatever header you configured. So a static token means
**every** playground user queries Fabric as whoever minted it, and row-level security
silently does nothing.

That's why `run_once()` in `src/foundry_agent.py` injects the header **per run** rather
than baking it into the agent definition:

```python
kwargs["tool_resources"] = {
    "mcp": [{"server_label": SERVER_LABEL,
             "headers": {"Authorization": f"Bearer {fabric_token}"}}]
}
```

Read [`ARCHITECTURE.md` → Identity Flow](../../ARCHITECTURE.md#-identity-flow) before anyone
else uses your agent.

### ⚠️ About `require_approval`

We set `never` because this is a **read-only** data tool. Set it to `always` and Foundry
pauses the run and asks a human before the tool fires — essential the moment an agent can
*act* rather than just answer. Know the control exists.

---

## 5\. Foundry Agent Instructions

```
You are an enterprise data analyst assistant.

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
- Be concise. Lead with the answer, then the supporting detail.
```

### 💡 The Authorization Rule Is a Security Control

Without it, a helpful model hitting a 403 may try to be resourceful: rephrase the question, query a different slice, or answer from general knowledge. All three undermine the access boundary — the last one silently.

Telling it the boundary is **intentional** turns a refusal from a failure into correct behaviour. This matters directly in A02, where restricted users hit exactly this path.

---

## 6\. Test in the Playground

Ask the F02 questions again:

- "Which borough makes the most money?"
- "Do card payers tip more than cash?"
- "How many drivers do we employ?" → must still refuse

**Compare against F02.** Same numbers? Good — the wiring preserved meaning. Different? Something in the chain is altering the answer, and you want to know what before A02.

---

## ✅ Verification

| Check | Command | Expected |
|-------|---------|----------|
| Identity | `probe_fabric.py --whoami` | `user:` prefix |
| Connectivity | `probe_fabric.py` | 1 tool, good description |
| Query | `probe_fabric.py -q "..."` | Real grounded number |
| Foundry config | `setup_foundry_agent.py --print` | Valid JSON |
| End to end | Playground | Same answers as F02 |
| Audit | `cat audit/audit.jsonl` | One record per query |

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ `MCPError: The entity could not be found`**

The most common failure, and the most misread. **Fabric answered you** — so token and transport are fine.

1. Not **published** (most likely)
2. Wrong GUIDs — recopy from Settings → Model Context Protocol
3. Your identity can't see the workspace, so Fabric reports non-existence rather than leaking that it exists

**❌ `401 Unauthorized`**
```bash
az login
az account get-access-token --resource https://api.fabric.microsoft.com
```
Confirm you're in the right tenant.

**❌ `403 Forbidden`**
Authenticated, not authorised. **In A02 this is the expected, correct result** for a restricted user.

**❌ `ExceptionGroup: unhandled errors in a TaskGroup (1 sub-exception)`**
anyio wraps transport errors, hiding the real HTTP status. `probe_fabric.py` unwraps it — read its diagnosis rather than the raw traceback.

**❌ `ImportError: cannot import name 'streamablehttp_client'`**
MCP SDK 2.x. Our shim handles it. If you copied the Learn sample verbatim, that's 1.x-only.

**❌ Script hangs opening a browser**
By design it uses `AzureCliCredential` and fails fast. Run `az login`. Set `ALLOW_INTERACTIVE_LOGIN=1` only if you genuinely want the prompt.

**❌ The agent never calls the tool**
The F02 **description**. Fix it there and republish — not in the Foundry prompt.

**❌ Playground auth error after a while**
Token expired (~1 hour). Mint a fresh one.

**❌ `pip install azure-ai-projects` fails**
The MCP tool needs the preview SDK:
```bash
pip install --pre azure-ai-projects
```

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Data agent as MCP server](https://learn.microsoft.com/fabric/data-science/data-agent-mcp-server)
- 📖 [Connect agents to MCP servers](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [MCP specification](https://modelcontextprotocol.io/)
- [Foundry Toolboxes](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol)
- [Agent tracing with OpenTelemetry](https://learn.microsoft.com/azure/ai-foundry/how-to/develop/trace-agents-sdk)

### 🔧 Development Tools

- [`src/fabric_mcp.py`](src/fabric_mcp.py) — MCP client, SDK shim, diagnostics
- [`src/auth.py`](src/auth.py) — the user-vs-SPN decision, explained
- [`src/foundry_agent.py`](src/foundry_agent.py) — tool definition and the three token designs
- [`src/governance.py`](src/governance.py) — tracing, audit, policy

### 🎯 Next Steps

It works end to end. **A02** proves it's safe enough to hand to a real user.

---

## 🎯 Ready for A02 - Governance & Security?

👉 **[Continue to A02 - Governance and Security](../A02%20-%20Governance%20and%20Security/02-challenge.md)**
