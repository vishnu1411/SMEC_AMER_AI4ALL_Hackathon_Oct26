# 🔐 Identity Flow

Whose token reaches Fabric — and why it decides whether your governance story is real.

---

## The Decision

```mermaid
flowchart TB
    subgraph A["Path A · FabricTool (built-in Foundry connection)"]
        direction TB
        A1["Playground user signs in"] --> A2["Foundry performs OBO<br/>identity passthrough"]
        A2 --> A3["Fabric sees THE USER"]
        A3 --> A4["✅ RLS/OLS applies per user<br/>service principal not supported at all"]
    end
    subgraph B["Path B · Generic MCP tool (this build)"]
        direction TB
        B1["Playground user signs in"] --> B2["Foundry sends whatever token<br/>is in the configured header"]
        B2 --> B3{"Which token did<br/>you configure?"}
        B3 -->|"static token baked<br/>into the tool definition"| B4["⚠️ Fabric sees THAT ONE principal<br/>for every user"]
        B3 -->|"per-run header<br/>injection"| B5["✅ Fabric sees the actual user"]
    end
    style A4 fill:#d4f7d4,stroke:#2d7a2d
    style B5 fill:#d4f7d4,stroke:#2d7a2d
    style B4 fill:#ffd6d6,stroke:#c62828
```

---

## Why the Two Paths Differ

Verified against Microsoft Learn:

| | `FabricTool` | **MCP endpoint** |
|---|---|---|
| **Auth** | *"Use user identity authentication. Service principal authentication isn't supported for the Fabric data agent."* | *"The token can represent either a user identity or a service principal."* |
| **Portability** | Foundry only | Any MCP client — VS Code, Copilot Studio, LangGraph, your own code |
| **Wiring** | Named Foundry connection | `server_url` + bearer header |
| **Dynamic client registration** | n/a | **Not supported** — you supply the token |

> 💡 MCP is the more flexible path — and *because* it accepts a service principal, it's
> the one where you can accidentally ship a shared-identity agent. Flexibility cuts both
> ways. Choose deliberately and say which you chose.

---

## ⚠️ The Playground Caveat

In the Foundry **playground**, the generic MCP tool has no user context to pass. It
sends the header you configured when you created the tool.

So if you paste your own `az account get-access-token` output into the header:

- ✅ Fine while you're testing alone
- ❌ **Every** playground user then queries Fabric **as you**
- ❌ RLS is silently voided — and the answers still look correct

That's why `run_once()` in `A02/src/foundry_agent.py` injects the header **per run**
rather than baking it into the agent definition.

---

## Three Designs, Three Governance Postures

| Design | Per-user RLS | Complexity | Use when |
|--------|-------------|------------|----------|
| **A. Token per run** | ✅ Yes | Medium | Multi-user chat surface — **the default** |
| **B. Shared service principal** | ❌ No | Low | Single-tenant internal job, or a batch process |
| **C. Orchestrator-side MCP** | ✅ Yes | Medium | Container Apps; most control, easiest to audit |

Design B is legitimate — for a scheduled report that runs as a service. It is
indefensible for a Teams bot serving a department. The mistake is not choosing B; it's
choosing B *by accident* and then claiming per-user security.

---

## How to Tell Which You Have

```bash
python scripts/probe_fabric.py --whoami
```

**Delegated (good for a chat surface):**
```
Fabric will see: user:brooklyn.analyst@contoso.com
+ delegated identity. Fabric RLS/OLS applies as this user.
```

**Shared (RLS does nothing):**
```
Fabric will see: spn:8f4c1a2b-...
! SHARED identity. Per-user RLS will NOT apply.
```

And after the fact:

```bash
python scripts/audit_summary.py
```

```
!! WARNING: queries ran under a SHARED service principal.
   Per-user row-level security did NOT apply to those calls.
```

> 🔑 **This failure is invisible without the check.** The agent answers correctly, the
> numbers look plausible, and nobody notices that a Brooklyn analyst just read
> Manhattan's revenue. That's why the audit log names the acting principal on every
> single call.

---

## The Demo That Proves It

```bash
# terminal 1
az login --username manhattan.analyst@contoso.com
python scripts/verify_rls.py

# terminal 2
az login --username brooklyn.analyst@contoso.com
python scripts/verify_rls.py
```

```
✅ DIFFERENT ANSWERS from DIFFERENT IDENTITIES.
   Row-level security is applying at the data source.
   Nothing in the application filtered anything — Fabric did.
```

Same question. Same agent. Same prompt. Different data.

📸 **Screenshot both.** Thirty seconds, and it's the most convincing thing you can put
in front of a security reviewer — because most agent demos quietly do the opposite.
