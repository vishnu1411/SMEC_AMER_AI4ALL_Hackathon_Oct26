# 🏆 A02 - Foundry Agent MCP: Solution Walkthrough

## 📖 Objective

Connect the published Fabric data agent to a Foundry agent over MCP — proving each half independently along the way.

### ⏱️ Estimated Time

**45 minutes**

---

## 🧩 Challenge Steps & Outcomes

## 1\. Set Up the Local Environment

```bash
cd "02-Agent_Platform/A02 - Foundry Agent MCP"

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

**Check that description.** It's your A01 text, and it's what Foundry's model uses to route. If it's thin, the probe warns you — go back to A01 and republish.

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

## 4\. Attach the MCP Tool in Foundry

```bash
python scripts/setup_foundry_agent.py --print
```

This emits the tool JSON, the portal click-path, and a Toolbox `curl` — without creating anything.

### Portal Path

1. Foundry portal → **Agents** → **New agent**
2. Model: `gpt-4o-mini`
3. Instructions: paste from below
4. **Tools** → **Add** → **MCP server**
   - `server_label`: `fabric_data_agent`
   - `server_url`: your MCP URL
   - `require_approval`: `never`
   - Header: `Authorization: Bearer <token>`

Mint the token with:

```bash
az account get-access-token --resource https://api.fabric.microsoft.com --query accessToken -o tsv
```

### Programmatic Path

```bash
python scripts/setup_foundry_agent.py --create --ask "which borough generates the most revenue?"
```

### ⚠️ About That Token

It **expires in about an hour** and it represents **you**. Fine for a playground demo. Before anyone else uses it, read `Architecture/identity-flow.md` — because in the playground, a static header means every user queries Fabric as whoever minted the token.

That's why `run_once()` in `src/foundry_agent.py` injects the header **per run** rather than baking it into the agent definition.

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

Telling it the boundary is **intentional** turns a refusal from a failure into correct behaviour. This matters directly in A03, where restricted users hit exactly this path.

---

## 6\. Test in the Playground

Ask the A01 questions again:

- "Which borough makes the most money?"
- "Do card payers tip more than cash?"
- "How many drivers do we employ?" → must still refuse

**Compare against A01.** Same numbers? Good — the wiring preserved meaning. Different? Something in the chain is altering the answer, and you want to know what before A03.

---

## ✅ Verification

| Check | Command | Expected |
|-------|---------|----------|
| Identity | `probe_fabric.py --whoami` | `user:` prefix |
| Connectivity | `probe_fabric.py` | 1 tool, good description |
| Query | `probe_fabric.py -q "..."` | Real grounded number |
| Foundry config | `setup_foundry_agent.py --print` | Valid JSON |
| End to end | Playground | Same answers as A01 |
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
Authenticated, not authorised. **In A03 this is the expected, correct result** for a restricted user.

**❌ `ExceptionGroup: unhandled errors in a TaskGroup (1 sub-exception)`**
anyio wraps transport errors, hiding the real HTTP status. `probe_fabric.py` unwraps it — read its diagnosis rather than the raw traceback.

**❌ `ImportError: cannot import name 'streamablehttp_client'`**
MCP SDK 2.x. Our shim handles it. If you copied the Learn sample verbatim, that's 1.x-only.

**❌ Script hangs opening a browser**
By design it uses `AzureCliCredential` and fails fast. Run `az login`. Set `ALLOW_INTERACTIVE_LOGIN=1` only if you genuinely want the prompt.

**❌ The agent never calls the tool**
The A01 **description**. Fix it there and republish — not in the Foundry prompt.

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

It works end to end. **A03** proves it's safe enough to hand to a real user.

---

## 🎯 Ready for A03 - Governance & Security?

👉 **[Continue to A03 - Governance and Security](../A03%20-%20Governance%20and%20Security/03-challenge.md)**
