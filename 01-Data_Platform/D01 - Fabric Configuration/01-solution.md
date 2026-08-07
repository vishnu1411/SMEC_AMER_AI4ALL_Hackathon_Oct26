# 🏆 D01 - Fabric Configuration: Solution Walkthrough

## 📖 Objective

Build the workspace and three lakehouses that every later challenge depends on — and understand the layer contract well enough to defend it.

### ⏱️ Estimated Time

**45 minutes**

---

## 🏆 Learning Objectives

- ✅ Verify capacity supports data agents **before** it costs you a morning
- ✅ Create the three medallion lakehouses
- ✅ Explain what each layer may and may not do
- ✅ Recognise the cross-geo AI setting as a compliance decision

---

## 🧩 Challenge Steps & Outcomes

## 1\. Verify Your Capacity

**Why first:** the Fabric **data agent** item only exists on paid **F2+** capacity. On a Free Trial it silently never appears — and you won't find out until F02, five hours from now.

### Steps

1. Go to [app.fabric.microsoft.com](https://app.fabric.microsoft.com)
2. **Settings** ⚙️ (top right) → **Admin portal**
3. Left nav → **Capacity settings**
4. Confirm a capacity of **F2 or larger**, with status **Active**

### Expected Outcome

```
Capacity name        SKU     Region        Status
─────────────────────────────────────────────────
fabric-hack-cap      F2      East US       Active
```

✅ **F2, F4, F8, F64…** or **P1+** → good
❌ **Trial** or **FT1** → the data agent will not appear. Stop and resolve this now.

> 💡 **If you only have a trial:** you can still complete D01–D04 (the medallion pipeline works fine). F02–A02 need paid capacity. Pair up with someone who has one.

---

## 2\. Create the Workspace

### Steps

1. Left nav → **Workspaces** → **+ New workspace**
2. **Name:** `ws-taxi-hack` (or your team's name)
3. **Description:** *NYC Taxi medallion platform + governed data agent*
4. Expand **Advanced** → **License mode** → **Fabric capacity** → select your F2+ capacity
5. **Apply**

### Verify Your Role

**Manage access** → confirm you are **Admin** or **Member**.

> ⚠️ **Contributor is not enough** to create a data agent in F02. This is a genuinely confusing one — Contributor can create lakehouses and notebooks, so everything seems fine until it isn't.

### Expected Outcome

An empty workspace, on Fabric capacity, where you are Admin/Member.

---

## 3\. Create the Three Lakehouses

### Steps

Repeat three times:

1. In the workspace → **+ New item**
2. Search **Lakehouse** → select it
3. Name it, then **Create**

[![Creating a new lakehouse](https://learn.microsoft.com/fabric/data-engineering/media/create-lakehouse/new-lakehouse-menu.png)](https://learn.microsoft.com/fabric/data-engineering/create-lakehouse)

| # | Name | Purpose |
|---|------|---------|
| 1 | `lh_bronze` | Raw ingested data, exactly as it arrived |
| 2 | `lh_silver` | Cleaned, conformed, deduplicated |
| 3 | `lh_gold` | Dimensional model — what the agent reads |

> ⚠️ **Exact names matter.** The D02–D04 notebooks reference `lh_bronze.bronze_yellow_taxi` and `lh_silver.silver_trips`. Rename and you're editing three notebooks.

### Expected Outcome

```
ws-taxi-hack
├── lh_bronze     (Lakehouse)  — empty
├── lh_silver     (Lakehouse)  — empty
└── lh_gold       (Lakehouse)  — empty
```

Open any one. You'll see two areas:

- **Tables** — managed Delta tables (what we'll write)
- **Files** — unmanaged file storage (raw drops, shortcuts)

### 💡 Why Three Lakehouses Rather Than One With Schemas?

Both work. Three lakehouses make the boundary **physical**:

- You can grant a data scientist access to Silver without exposing Bronze
- Layer-level lineage is visible in the Fabric UI
- "Which layer is this table in?" is answered by *where it lives*, not by a naming convention someone will eventually break

Microsoft recommends going further — a separate **workspace** per layer — for real governance isolation. We're not, because one workspace is the right trade for a one-day build.

**Be ready to say that out loud.** "We chose one workspace for speed; production would use three, for per-layer access control and independent deployment pipelines" is a good answer. Pretending you've built production shape is not.

---

## 4\. Verify the Tenant Settings

**Admin portal → Tenant settings**, then search for each:

| Setting | State | Why |
|---------|-------|-----|
| **Copilot and Azure OpenAI services** | ✅ Enabled | Data agents don't function without it |
| **Cross-geo processing for AI** | ✅ Enabled | Needed to consume the agent outside Fabric |
| **Cross-geo storing for AI** | ✅ Enabled | Same |

### ⚠️ Read This Before You Toggle

Microsoft's own wording:

> *When you configure Fabric data agents to be consumed in Microsoft Foundry Service, responses returned by Fabric data agents may be sent outside of Fabric's compliance boundary or geographic region.*

That is a **compliance decision**, not a config step. For a hack tenant with public taxi data, it's fine. In a regulated production tenant, someone signs off — and you should know who.

> 🔐 In **A02** you'll present this as a governance control you can point at, alongside RLS and audit.

### Not an Admin?

Send the table above to your Fabric admin **now**. Turnaround is often days.

---

## 5\. Confirm the Foundry Project

You don't need Foundry until **A01**, but a tenant mismatch discovered at 3 PM costs you the afternoon.

### Steps

1. [ai.azure.com](https://ai.azure.com) → open (or create) your project
2. **Overview** → copy the **project endpoint**:
   ```
   https://<resource>.services.ai.azure.com/api/projects/<project>
   ```
3. **Models + endpoints** → confirm a deployment exists (`gpt-4o-mini` is plenty)
4. **Access control (IAM)** → confirm you hold **Azure AI User** or higher

### Verify Same Tenant

```bash
az account show --query "{tenant:tenantId, user:user.name}" -o table
```

The tenant ID must match the one your Fabric workspace is in. Different tenants → the MCP handshake in A01 fails with an error that reads like a network problem but isn't.

### Save This

```
FOUNDRY_PROJECT_ENDPOINT = https://<resource>.services.ai.azure.com/api/projects/<project>
MODEL_DEPLOYMENT_NAME    = gpt-4o-mini
```

You'll paste both into `.env` in A01.

---

## ✅ Verification

Run through this before moving on:

| Check | How | Expected |
|-------|-----|----------|
| Capacity | Admin portal → Capacity settings | F2+, Active |
| Workspace | Workspaces list | Exists, on Fabric capacity |
| My role | Workspace → Manage access | Admin or Member |
| Lakehouses | Workspace contents | `lh_bronze`, `lh_silver`, `lh_gold` |
| Tenant settings | Admin portal → Tenant settings | Copilot/AI + cross-geo enabled |
| Foundry | ai.azure.com → Overview | Same tenant, model deployed |
| Fabric token | `az account get-access-token --resource https://api.fabric.microsoft.com` | Returns a token |

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ "License mode → Fabric capacity is greyed out"**
You're not a capacity admin, or no capacity is assigned to you. Ask a capacity admin to add you under **Capacity settings → Contributors**.

**❌ "I created the workspace but there's no + New item"**
You're likely in *My workspace*, which has limited item types. Create a real workspace.

**❌ "az account get-access-token fails"**
Sign in to the right tenant explicitly:
```bash
az login --tenant <your-tenant-id>
```
If your org uses Conditional Access, device-code login may be blocked — use interactive browser login.

**❌ "Tenant settings are greyed out"**
You're not a Fabric administrator. Send the list to whoever is. Don't wait until event day.

**❌ "Do I need three workspaces?"**
Not today. One workspace, three lakehouses. Know why, and know what you'd change.

### 📞 Support Resources

- 🙋 Flag a coach after **15 minutes** stuck
- 📖 [Fabric licences and capacity](https://learn.microsoft.com/fabric/enterprise/licenses)
- 📖 [Workspace roles](https://learn.microsoft.com/fabric/fundamentals/roles-workspaces)
- 📖 [Data agent tenant settings](https://learn.microsoft.com/fabric/data-science/data-agent-tenant-settings)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Medallion architecture with OneLake](https://learn.microsoft.com/fabric/onelake/onelake-medallion-lakehouse-architecture)
- [Deployment pipelines](https://learn.microsoft.com/fabric/cicd/deployment-pipelines/intro-to-deployment-pipelines) — how you'd promote Bronze/Silver/Gold across environments
- [Fabric Git integration](https://learn.microsoft.com/fabric/cicd/git-integration/intro-to-git-integration) — version-control your notebooks and agent config

### 🔧 Development Tools

- [Fabric portal](https://app.fabric.microsoft.com)
- [Foundry portal](https://ai.azure.com)
- [Azure CLI](https://learn.microsoft.com/cli/azure/)

### 🎯 Next Steps

You have the foundation. **D02** pulls ~9M rows of real NYC taxi data into `lh_bronze` — and deliberately doesn't clean any of it.

---

## 🎯 Ready for D02 - Bronze Ingestion?

👉 **[Continue to D02 - Bronze Ingestion](../D02%20-%20Bronze%20Ingestion/02-challenge.md)**
