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
az login
```

Create a new `.env` file from the supplied example:

```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

```bash
# macOS / Linux
cp .env.example .env
```

Open `.env` and fill in the details for your environment. At minimum, provide the
full `FABRIC_MCP_URL` **or** both `FABRIC_WORKSPACE_ID` and
`FABRIC_DATA_AGENT_ID`, along with the Foundry project endpoint and model deployment.
Keep `AUTH_MODE=user` for this workshop. The `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`,
and `AZURE_CLIENT_SECRET` values are required only when using `AUTH_MODE=spn`.

For example:

```bash
FABRIC_MCP_URL=https://api.fabric.microsoft.com/v1/mcp/workspaces/<ws>/dataagents/<da>/agent
AUTH_MODE=user
FOUNDRY_PROJECT_ENDPOINT=https://<resource>.services.ai.azure.com/api/projects/<project>
MODEL_DEPLOYMENT_NAME=gpt-4o-mini
AGENT_NAME=nyc-taxi-orchestrator
FOUNDRY_MCP_CONNECTION_NAME=fabric-agent-mcp-client
```

The repository ignores `.env`, but it is still a plaintext local file. Do not commit
it, attach it to workshop submissions, or put real secrets in screenshots.

### Use the Current Terminal Session Instead

If you do not want to save configuration in `.env`, provide the same values as
environment variables in the terminal session **before** running the Python scripts.
Process environment variables take precedence over values in `.env`.

```powershell
# Windows PowerShell
$env:FABRIC_MCP_URL = "https://api.fabric.microsoft.com/v1/mcp/workspaces/<ws>/dataagents/<da>/agent"
$env:AUTH_MODE = "user"
$env:FOUNDRY_PROJECT_ENDPOINT = "https://<resource>.services.ai.azure.com/api/projects/<project>"
$env:MODEL_DEPLOYMENT_NAME = "gpt-4o-mini"
$env:AGENT_NAME = "nyc-taxi-orchestrator"
```

```bash
# macOS / Linux
export FABRIC_MCP_URL="https://api.fabric.microsoft.com/v1/mcp/workspaces/<ws>/dataagents/<da>/agent"
export AUTH_MODE="user"
export FOUNDRY_PROJECT_ENDPOINT="https://<resource>.services.ai.azure.com/api/projects/<project>"
export MODEL_DEPLOYMENT_NAME="gpt-4o-mini"
export AGENT_NAME="nyc-taxi-orchestrator"
```

These values last only for that terminal session and are inherited by commands
started from it. Closing the terminal clears them. Avoid pasting client secrets into
shared terminals, shell-history commands, chat, or workshop notes.

### Production Configuration Choices

Do not deploy a `.env` file or a manually minted Fabric bearer token to production.
Choose the configuration and identity mechanism that matches the hosting model:

| Choice | Best use | Production guidance |
|--------|----------|---------------------|
| Platform environment/app settings | Endpoints, model names, agent names, and other non-secret configuration | Configure them in the hosting platform and deploy separate values per environment. |
| Managed identity | A hosted service where all requests intentionally use one application identity | Grant least-privilege access and acquire tokens at runtime. This is a shared service identity, so it does not preserve per-user Fabric RLS. The current demo auth layer must be adapted from `AzureCliCredential`/client secret auth to managed identity. |
| OAuth On-Behalf-Of (OBO) | A multi-user application that must preserve each caller's Fabric permissions and RLS/OLS | Exchange the signed-in user's token and pass a fresh delegated Fabric token per request. This is the production counterpart to `AUTH_MODE=user`. |
| Azure Key Vault or platform secret references | Secrets that cannot be eliminated, such as a legacy client secret | Let the workload identity read only the required secret. Prefer managed identity, workload identity federation, or certificates over stored client secrets. |
| CI/CD secret store | Deployment-time secret values | Keep secrets in the pipeline's protected store, mask logs, scope access narrowly, and rotate them. Do not write them into source files or build artifacts. |

Whichever option you choose, acquire short-lived access tokens at runtime and let the
credential library refresh them. A copied token expires and can accidentally make
every user query Fabric as the person who minted it.

The detailed request flow, refresh behavior, failure handling, and deployment checks
are covered under **Token Handling: Workshop vs Production** later in section 4.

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
    schema = _tool_input_schema(tool)            # inputSchema (1.x) / input_schema (2.x)
    arg = next(iter(schema.get("properties", {})), "question")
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
| Tool schema field | `inputSchema` | `input_schema` (`inputSchema` is only its JSON alias) |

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

That emits a secret-free MCP tool preview and the current portal connection fields.

---

### 🖱️ Path A — Foundry portal (do this first)

#### 4.1 Open the Agents page

Go to the [Foundry portal](https://ai.azure.com/) and open your project. In the left
navigation, under **Build and customize**, select **Agents**.

[![Foundry portal Agents page](https://learn.microsoft.com/fabric/data-science/media/how-to-consume-data-agent/foundry-agents.png)](https://learn.microsoft.com/fabric/data-science/data-agent-foundry)

For this workshop, keep the **New Foundry** toggle enabled. The current Agents page
looks like this:

![Microsoft Foundry Agents page with New Foundry enabled and the New agent menu open](reference-pictures/foundry-agents-new-ui.png)

You'll see any existing agents. Select **New agent → Build an agent**.

> 💡 A new agent gets a generated ID and a default name. You can rename it, but note
> that in code you reference an agent as `<agent_name>:<version>` — so pick something
> you can live with, like `nyc-taxi-orchestrator`.

#### 4.2 Set the model

Choose your deployed model. `gpt-4o-mini` is enough for this workshop and remains the
low-cost default in the configuration examples. Some workshop screenshots may show a
GPT-5 deployment instead; you can use GPT-5 if it is available in your project.

GPT-5 can improve tool selection, instruction following, and final-answer synthesis
for more complex or ambiguous requests, but it is more capability than this one-tool
orchestrator normally needs and may add cost or latency. In either case, the Foundry
model **only orchestrates**: it decides whether to call the tool and writes the final
wording. It does **not** generate the SQL — the Fabric data agent has its own model for
that.

#### 4.3 Choose the MCP integration path

In the agent's setup panel, find **Tools**, select **Add**, and then select
**Add tools** at the bottom of the menu.

![Microsoft Foundry agent playground showing Tools, the Add menu, and Add tools](reference-pictures/foundry-add-tools-menu.png)

Foundry offers two ways to attach the same published Fabric data agent. They can
produce similar answers, but the connection contract, identity flow, and portability
are different:

| | Built-in Fabric Data Agent | Custom MCP server |
|---|---|---|
| **Portal location** | **Configured → Fabric Data Agent** | **Custom → Model Context Protocol (MCP)** |
| **Foundry representation** | A Foundry-managed `FabricTool` knowledge resource | A generic remote MCP tool with `type: "mcp"` |
| **Configuration** | A Foundry connection containing the Fabric `workspace-id` and `artifact-id` | MCP server label, published MCP URL, approval policy, and authentication header |
| **Identity** | Foundry uses end-user identity passthrough with OAuth On-Behalf-Of (OBO); Fabric applies that user's permissions | The MCP client supplies a Fabric bearer token on every request; the token can represent a user or a service principal |
| **Tenant boundary** | Designed for Fabric and Foundry in the same tenant, signed in with the same account | Any compatible client can call the endpoint if it can obtain a valid Fabric token and reach the server |
| **Portability** | Foundry-specific integration | Open protocol usable from Foundry, VS Code, Python, Copilot Studio, or another MCP-capable client |
| **Who manages more of the connection** | Foundry manages the Fabric-specific connector and OBO flow | Your client or application manages token acquisition, headers, expiry, approval, and MCP lifecycle |

### Why This Challenge Chooses MCP

**Use the Custom MCP server path for every remaining A01 step.** This is deliberate:

- The challenge is about the protocol boundary, not only about connecting two
  Microsoft products. The published endpoint can be reused outside Foundry.
- `probe_fabric.py` can test `initialize → tools/list → tools/call` before Foundry is
  involved, which isolates Fabric, endpoint, token, and schema failures.
- The portal path and `src/foundry_agent.py` describe the same tool contract, so the
  setup is visible once and repeatable in code.
- Supplying the bearer token makes the identity decision explicit. A delegated user
  token preserves that user's Fabric permissions; a service-principal token creates
  a shared application identity. That difference is central to A02 governance.

The built-in connector is a good choice when you want the shortest Foundry-only path
and Foundry-managed end-user OBO in one tenant. MCP is not automatically more secure;
it is more portable and gives you more control, which also means you own token
handling and must choose the identity deliberately.

Now select the **Custom** tab, then select **Model Context Protocol (MCP)**:

![Microsoft Foundry Select a tool dialog showing Model Context Protocol on the Custom tab](reference-pictures/foundry-select-mcp-custom.png)

Do not select **Configured → Fabric Data Agent** for this challenge. That creates the
built-in `FabricTool` path instead of the MCP architecture tested in sections 2 and 3.

#### 4.4 Configure the MCP server

In **Add Model Context Protocol tool**, enter:

| Dialog field | Value to enter | Where it comes from |
|---|---|---|
| **Name** | `fabric-agent-mcp-client` | A unique Foundry connection name. Connection names must be 1–64 characters and can contain only letters, numbers, dashes (`-`), and dots (`.`); underscores are not allowed. |
| **Remote MCP Server endpoint** | The full Fabric MCP URL | Use the same value you set for `FABRIC_MCP_URL` in `.env`, copied from F02. |
| **Authentication** | **Key-based** | Select this option so Foundry can send the Fabric bearer token as an HTTP header. |
| **Credential** key | `Authorization` | Enter this in the left credential box. |
| **Credential** value | `Bearer <fabric-token>` | Enter `Bearer`, one space, and the fresh token from the command below in the right credential box. |

Select **Connect** after all required fields are complete. Do not enter
`FABRIC_MCP_URL` literally in the endpoint field; paste its configured URL value.
Likewise, do not paste `<fabric-token>` literally. This portal connection name does
not have to match the programmatic `server_label` (`fabric_data_agent`); each only
needs to be unique and used consistently within its own configuration path.

##### Get the Fabric token

The token comes from the Azure CLI sign-in used earlier. It represents that signed-in
user, so the account must have access to the Fabric workspace, published data agent,
and underlying data source.

1. Sign in to the Microsoft Entra tenant that contains the Fabric workspace. If you
  are already signed in to the correct tenant, this command simply refreshes the
  session:

  **PowerShell or Bash/Git Bash:**

  ```powershell
  az login --tenant <tenant-id>
  ```

2. Confirm which user and tenant will mint the token:

  **PowerShell or Bash/Git Bash:**

  ```powershell
  az account show --query "{user:user.name, tenant:tenantId, subscription:name}" --output table
  ```

  Verify that the user is the one you used in Fabric and that the tenant ID is
  correct before continuing.

3. Request a short-lived access token specifically for the Microsoft Fabric API:

  **PowerShell:**

  ```powershell
  $fabricToken = az account get-access-token `
    --resource https://api.fabric.microsoft.com `
    --query accessToken `
    --output tsv
  ```

  **Bash/Git Bash:**

  ```bash
  fabric_token=$(az account get-access-token \
    --resource https://api.fabric.microsoft.com \
    --query accessToken \
    --output tsv)
  ```

4. Build the complete credential value and copy it to the clipboard:

  **PowerShell:**

  ```powershell
  $fabricCredential = "Bearer $fabricToken"
  $fabricCredential | Set-Clipboard
  ```

  **Git Bash on Windows:**

  ```bash
  fabric_credential="Bearer $fabric_token"
  printf '%s' "$fabric_credential" | clip.exe
  ```

  **Bash on macOS:**

  ```bash
  fabric_credential="Bearer $fabric_token"
  printf '%s' "$fabric_credential" | pbcopy
  ```

  On Linux, use the clipboard utility approved for your desktop environment, or
  paste the value directly without saving it to a file.

5. In the Foundry dialog, enter `Authorization` in the left **Credential** box and
  paste the clipboard value into the right box. Do not add quotation marks. The
  pasted value must begin with `Bearer ` followed by the token.

Before selecting **Connect**, the completed dialog should have these characteristics:

- **Name** is `fabric-agent-mcp-client` (use dashes, not underscores).
- **Remote MCP Server endpoint** contains the complete Fabric URL and ends in
  `/agent`. The field might visually clip the end of a long URL.
- **Authentication** is **Key-based**.
- The left credential box contains exactly `Authorization`.
- The right credential box begins with `Bearer ` followed by the token.
- **Connect** is enabled.

Do not capture or share a screenshot while the token is visible. If a token appears
in a screenshot, chat, recording, or document, treat it as exposed and mint a new
token before continuing.

To check the exact expiry without displaying the access token, run this command in
PowerShell, Bash, or Git Bash:

```bash
az account get-access-token --resource https://api.fabric.microsoft.com --query "{expiresOn:expiresOn, expires_on:expires_on}" --output json
```

The endpoint is reused from `.env`, but the token is intentionally not stored there.
Microsoft Entra access tokens normally have a variable lifetime of 60–90 minutes
(about 75 minutes on average), although tenant policies can affect it. This static
Foundry credential is not refreshed automatically. Before `expiresOn`, mint a new
token and update the connection credential; otherwise, do so when the playground
reports an authentication error. Treat the token and clipboard contents as secrets;
do not paste them into source files, screenshots, chat, or workshop submissions.

---

### 💻 Path B — Programmatic (repeatable)

Once the portal path works, create the same agent in code. The script reuses the
`fabric-agent-mcp-client` project connection created in Path A, so the endpoint and
key-based `Authorization` credential stay in Foundry rather than in source code:

```bash
python scripts/setup_foundry_agent.py --create --ask "which borough generates the most revenue?"
```

What it does, in `src/foundry_agent.py`:

```python
project_client = AIProjectClient(endpoint=..., credential=DefaultAzureCredential())
connection = project_client.connections.get("fabric-agent-mcp-client")

tool = MCPTool(
  server_label="fabric_data_agent",
  server_url=settings.mcp_url,
  require_approval="never",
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
```

The connection name follows the portal rule: 1–64 characters containing only letters,
numbers, dashes, and dots. The internal `server_label` identifies the MCP tool inside
the agent and does not have to match the project connection name.

Save the printed `AGENT_NAME` and `AGENT_VERSION` — you'll reference them in A02.

---

### ⚠️ Token Handling: Workshop vs Production

The token entered in Path A normally expires in 60–90 minutes and represents the
person who minted it. The key-based project connection stores that exact credential;
it does **not** exchange, refresh, or replace it. Foundry retrieves the stored value
and sends the same `Authorization` header on every MCP request.

That behavior is acceptable for this short, single-user workshop. It is not a
production identity design:

- Every agent user queries Fabric as the token owner, not as themselves.
- User-based Fabric RLS/OLS therefore evaluates for the token owner.
- The agent starts returning `401 Unauthorized` when the token expires.
- Anyone allowed to manage the project connection must be treated as having access
  to a shared credential.

Path B deliberately reuses this workshop connection so the portal and SDK exercises
have the same behavior. It does not mint, print, or inject a token at run time. When
the workshop token expires, update the credential on `fabric-agent-mcp-client`.
Creating another agent version does not refresh the connection.

#### Choose the Production Identity First

The production architecture depends on whether all callers should share one Fabric
identity or retain their own Fabric permissions:

| Requirement | Production pattern | Fabric sees | RLS/OLS consequence |
|---|---|---|---|
| Background job, controlled internal service, or intentionally shared dataset | **Workload identity**: agent identity, project managed identity, or a service principal using a certificate/workload federation | One application principal | Every caller receives the application principal's data view. User-specific RLS does not apply. |
| Multi-user assistant where each person must see only their own permitted data | **Delegated identity**: user sign-in followed by OAuth On-Behalf-Of (OBO), or native Foundry user identity passthrough when the specific Fabric MCP endpoint officially supports it | The signed-in user | Fabric evaluates permissions and RLS/OLS separately for each user. |

Do not select an identity method only because it is easiest to configure. Write down
the expected Fabric principal for each request and test with at least two users whose
data permissions differ.

#### Pattern 1: Shared Workload Identity

Use this when shared access is intentional and approved:

1. Assign a managed or agent identity to the production workload. Prefer a managed
  identity, workload identity federation, or certificate over a client secret.
2. Grant that principal only the Fabric workspace, data-agent, and data-source access
  it requires. Do not grant broad workspace administration rights.
3. Configure Microsoft Entra authentication on the Foundry MCP connection if the
  published Fabric data-agent endpoint supports that authentication mode and
  audience in your environment. Foundry can then acquire and rotate tokens for the
  selected identity.
4. If that direct connection mode is not supported, put a controlled application or
  MCP gateway in front of the Fabric endpoint. The gateway uses
  `ManagedIdentityCredential` or another `TokenCredential` to request
  `https://api.fabric.microsoft.com/.default` immediately before calling Fabric.
5. Audit the application object ID, tenant ID, MCP tool, and result status for every
  request. Never log the token or complete `Authorization` header.

The Azure Identity credential object caches tokens and obtains replacements as
needed. Store identity configuration, not an access token. A shared bearer token
manually copied into a key-based connection is only a temporary migration fallback,
not the steady-state production design.

#### Pattern 2: Per-User Delegated Identity

Use this for a multi-user chat experience that must preserve Fabric authorization:

1. Authenticate the user in the application and validate the incoming token's
  issuer, tenant, audience, signature, and expiry.
2. Use OBO to exchange that user assertion for a short-lived delegated token scoped
  to `https://api.fabric.microsoft.com/.default`.
3. Add `Authorization: Bearer <delegated-token>` only to that user's outgoing MCP
  request. Never put a user token in a shared Foundry project connection.
4. Cache tokens only in a protected server-side token cache, keyed by user and
  tenant. Do not send refresh tokens to the browser or persist access tokens in
  source, `.env`, logs, traces, chat history, or agent state.
5. Let the identity library silently renew or reacquire tokens. If consent or
  interaction is required, return a sign-in/consent response to that user rather
  than falling back to an application identity.

Foundry also supports OAuth/user identity passthrough for compatible MCP servers.
Use it only when Microsoft documents that support for the **specific published
Fabric data-agent MCP endpoint and audience** you are deploying. Do not assume that
support shown for another Fabric MCP endpoint applies here. If native passthrough is
not supported, the application-controlled OBO/gateway pattern keeps token exchange
and per-request header injection outside the static prompt-agent definition.

The logical per-user request flow is:

```text
user sign-in -> application validates user token -> OBO for Fabric scope
         -> MCP call with delegated Fabric token -> Fabric enforces that user's access
```

#### Runtime and Operations Checklist

- Use separate Foundry projects and connection names for development, test, and
  production. Do not promote a workshop token between environments.
- Apply least-privilege Foundry roles. Only connection administrators should be able
  to create, read, or rotate shared credentials.
- Restrict network access where supported and validate the exact HTTPS MCP endpoint;
  never allow a caller to supply an arbitrary `server_url` for an authenticated call.
- Record principal type, tenant ID, object/application ID, agent name and version,
  MCP tool name, latency, correlation ID, and status. Redact credentials and query
  content classified as sensitive.
- On `401`, reacquire a token once and retry once. Repeated `401` responses indicate
  an audience, tenant, credential, or clock problem and should open an alert.
- Do **not** retry `403` as another identity. It means the authenticated principal is
  not authorized; preserve that boundary and return a clear access-denied response.
- Alert before certificate or client-secret expiry. Access-token refresh should be
  automatic and should not require an operations runbook every hour.
- Test token expiry, revoked access, disabled users, tenant mismatch, unavailable
  Fabric capacity, and connection rotation before production rollout.

Read [`ARCHITECTURE.md` → Identity Flow](../../ARCHITECTURE.md#-identity-flow) before
anyone else uses your agent. The central production question remains: **which
principal does Fabric authorize for this request?**

### ⚠️ About `require_approval`

The programmatic path sets `never` because this is a **read-only** data tool. For the
portal test below, enable approval so you can see the control in action. With approval
enabled, Foundry pauses the run and asks a human before the tool fires — essential the
moment an agent can *act* rather than just answer. Approval controls whether the tool
may run; it does not replace MCP authentication or Fabric authorization.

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

### Review and Approve the MCP Call

Start with **Which borough makes the most money?** When approval is enabled, Foundry
pauses before calling the MCP tool and shows the proposed tool name and arguments.
Review the question in **Context**, then select **Approve → Approve once** for this
workshop test.

![Microsoft Foundry playground showing an MCP tool call waiting for approval](reference-pictures/foundry-mcp-approval-request.png)

The other menu choices persist approval more broadly. Use **Always approve this
tool** or **Always approve all tools** only after reviewing the tool's capabilities
and understanding the environment. Selecting **Deny** prevents this tool call from
running. This approval step is a human-execution control; the bearer token still
determines who Fabric authenticates, and Fabric permissions still determine what
that identity can access.

### Confirm the Grounded Result

After approval, the playground displays **Request has been approved**, runs the MCP
call, and returns the grounded answer:

![Microsoft Foundry playground showing the approved MCP request, elapsed time, and grounded Fabric answer](reference-pictures/foundry-mcp-approved-result.png)

In this example, the complete agent turn took **38 seconds**. Your duration will vary
with model selection, Fabric capacity, data-agent execution, and network latency. The
footer also identifies the model and `fabric-agent-mcp-client` connection; select
**Traces** when you need to inspect the orchestration and tool-call timing.

The answer should agree with the result from the Fabric data agent because Foundry is
not independently calculating the revenue. It forwards the question through MCP,
the Fabric data agent queries its governed data and returns the grounded result, and
the Foundry model presents that result to the user. The wording can differ slightly,
but the borough, metric, period, and value should remain consistent.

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
Path B needs the 2.4 prompt-agent version API:
```bash
pip install "azure-ai-projects>=2.4.0"
```

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Data agent as MCP server](https://learn.microsoft.com/fabric/data-science/data-agent-mcp-server)
- 📖 [Connect agents to MCP servers](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol)

---

## 🚀 Optional Challenge: From Playground to a Production App

Ready to explore how this agent could reach real users? Continue to the optional
architecture challenge before starting A02:

👉 **[From Playground to a Production App](02-optional-challenge.md)**

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [MCP specification](https://modelcontextprotocol.io/)
- [Foundry Toolboxes](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol)
- [Agent tracing with OpenTelemetry](https://learn.microsoft.com/azure/ai-foundry/how-to/develop/trace-agents-sdk)

### 🔧 Development Tools

- [`src/fabric_mcp.py`](src/fabric_mcp.py) — MCP client, SDK shim, diagnostics
- [`src/auth.py`](src/auth.py) — the user-vs-SPN decision, explained
- [`src/foundry_agent.py`](src/foundry_agent.py) — prompt-agent definition and named MCP connection reference
- [`src/governance.py`](src/governance.py) — tracing, audit, policy

### 🎯 Next Steps

It works end to end. **A02** proves it's safe enough to hand to a real user.

---

## 🎯 Ready for A02 - Governance & Security?

👉 **[Continue to A02 - Governance and Security](../A02%20-%20Governance%20and%20Security/02-challenge.md)**
