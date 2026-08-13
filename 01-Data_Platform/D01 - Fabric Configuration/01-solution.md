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

![Create the Bronze lakehouse with schemas enabled](reference-pictures/lakehouse-creation-example.png)


| # | Name | Purpose |
|---|------|---------|
| 1 | `lh_bronze` | Raw ingested data, exactly as it arrived |
| 2 | `lh_silver` | Cleaned, conformed, deduplicated |
| 3 | `lh_gold` | Dimensional model — what the agent reads |

> ⚠️ **Exact names matter.** With lakehouse schemas enabled, the D02-D04 notebooks
> use the default `dbo` schema and reference cross-lakehouse tables as
> `lh_bronze.dbo.bronze_yellow_taxi` and `lh_silver.dbo.silver_trips`. Rename a
> lakehouse, schema, or table and you must update the downstream notebooks.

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

Open **Admin portal → Tenant settings** and search for **Copilot and Azure**. The six
controls shown in the current portal do not all need to be enabled:

| # | Current portal setting | Set to | Why |
| ---: | --- | ---: | --- |
| 1 | **Users can use Copilot and other features powered by Azure OpenAI** | **Enabled** | Required for Fabric data agents |
| 2 | **Users can access a standalone, cross-item Power BI Copilot experience (preview)** | Disabled | Not used in this workshop |
| 3 | **Data sent to Azure OpenAI can be processed outside your capacity's geographic region, compliance boundary, or national cloud instance** | Conditional | Required only when the capacity is outside the EU Data Boundary and US, or policy requires it |
| 4 | **Capacities can be designated as Fabric Copilot capacities** | **Enabled** | Allows a capacity admin to configure Copilot and data-agent usage |
| 5 | **Data sent to Azure OpenAI can be stored outside your capacity's geographic region, compliance boundary, or national cloud instance** | Conditional | Required only for applicable capacity regions and experiences that store data |
| 6 | **Only show approved items in the standalone Copilot in Power BI experience (preview)** | Disabled | Applies only to setting 2, which this workshop does not use |

> ✅ **For the F4 capacity in Sweden Central:** enable **1 and 4**. Leave **2, 3, 5,
> and 6 disabled**. Sweden Central is inside the EU Data Boundary, so settings 3 and 5
> are not required for this workshop.

Official Microsoft Learn UI references:

- [Enable Copilot and Azure OpenAI features screenshot](https://learn.microsoft.com/fabric/data-science/media/data-agent-tenant-settings/enable-copilot.png)
- [Outside-region processing screenshot](https://learn.microsoft.com/fabric/data-science/media/data-agent-tenant-settings/fabric-copilot-data-processed.png)
- [Outside-region storage screenshot](https://learn.microsoft.com/fabric/data-science/media/data-agent-tenant-settings/fabric-copilot-storage-tenant-setting.png)

![Fabric Copilot and Azure OpenAI tenant settings](reference-pictures/fabric-tenant-settings.png)

### Verify the F4 Capacity-Level Settings

Enabling setting 4 authorises capacity admins to designate a capacity; it does not by
itself complete the capacity-level assignment.

1. Open **Admin portal → Capacity settings → Fabric Capacity**.
2. Select the F4 capacity.
3. Open the **Delegated tenant settings** tab.
4. Expand **Users can use Copilot and other features powered by Azure OpenAI**.
5. Confirm it says **Enabled for all users in capacity**, or that the required security
   group is included. If it already inherits the enabled tenant setting, leave
   **Override tenant admin selection** unchecked.
6. Return to the **Details** tab and expand **Copilot capacity**.
7. Designate the capacity for Copilot usage.
8. Add the participant, or a security group containing the participant, as a Fabric
   Copilot capacity user, then apply the change.

> The **Delegated tenant settings** screen confirms that setting 1 applies to this
> capacity. The separate **Details → Copilot capacity** section confirms the capacity
> designation authorised by setting 4. Check both; they are not the same control.

Microsoft Learn notes that tenant-setting changes can take up to **one hour** to take
effect.

### ⚠️ Read This Before You Toggle

Microsoft's own wording:

> *When you configure Fabric data agents to be consumed in Microsoft Foundry Service, responses returned by Fabric data agents may be sent outside of Fabric's compliance boundary or geographic region.*

That is a **compliance decision**, not a config step. Do not enable outside-region
processing or storage merely to make every switch green. For a capacity outside the EU
Data Boundary and US, or where the intended integration requires those controls, obtain
the appropriate approval before enabling them. In a regulated production tenant,
someone signs off — and you should know who.

> 🔐 In **A02** you'll present this as a governance control you can point at, alongside RLS and audit.

### Not an Admin?

Workspace **Admin**, workspace **Member**, and capacity **Admin** do not provide access
to tenant-wide settings. If the Admin portal shows **Capacity settings** but not
**Tenant settings**, you are probably a capacity Admin rather than a tenant
administrator.

You need one of these Microsoft Entra roles:

- **Fabric Administrator** (formerly Power BI Service Administrator)
- **Global Administrator**

Send the table above to someone with one of those roles, or ask your tenant
administrator to assign **Fabric Administrator** to you. If your organisation uses
Privileged Identity Management (PIM), activate the role before opening Fabric. After
assignment or activation, sign out of Fabric, close existing Fabric tabs, wait a few
minutes for propagation, and sign in again with the same tenant account.

> 💡 Your paid F2+ capacity can be active and correctly configured while **Tenant
> settings** remains hidden. The missing menu is a role issue, not a capacity SKU issue.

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
| Tenant settings | Admin portal → Tenant settings | Required Copilot/AI settings enabled; cross-geo settings match the capacity region and policy |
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
