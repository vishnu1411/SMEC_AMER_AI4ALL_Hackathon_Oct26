# 🏆 D01 - Fabric Configuration Challenge: Building the Medallion Foundation

## 📖 Challenge Overview

Before any data moves, you need somewhere for it to land. In this challenge you build the workspace and the three lakehouses that form the **medallion architecture** — the backbone every subsequent challenge depends on.

This is the shortest challenge of the day. It is also the one that, done wrong, quietly breaks everything downstream.

### ⏱️ Estimated Time

**45 minutes**

---

## 🏆 Learning Objectives

By the end of this challenge you will be able to:

- ✅ Verify that a Fabric capacity actually supports data agents (and recognise when it doesn't)
- ✅ Explain what each medallion layer is **allowed** to do — and what it is forbidden from doing
- ✅ Create and organise lakehouses so that the layer boundary is real, not decorative
- ✅ Identify the tenant settings that gate AI features, and why one of them is a compliance decision

---

## 🛠️ Prerequisites

### Completed Challenges

- None — this is the first challenge

### Azure Requirements

- 🔴 **Paid F2+ Fabric capacity** (or Power BI Premium P1+), running and not paused
- 🔴 **Microsoft Foundry project in the same tenant** (you won't use it until A01, but verify it now)
- **Member** or **Admin** role on the Fabric workspace
- **Fabric Administrator** or **Global Administrator** is required to view or change tenant settings; a workspace or capacity Admin role is not sufficient

### Knowledge Prerequisites

- Basic familiarity with the Fabric portal
- Awareness of what a data lake is

> 📋 Complete **[Prerequisites.md](../../Prerequisites.md)** before starting.

---

## 📐 Architecture Overview

### 🏗️ The Medallion Pattern

```
   Azure Open Datasets              🥉 BRONZE              🥈 SILVER              🥇 GOLD
┌──────────────────────┐      ┌─────────────────┐    ┌─────────────────┐   ┌─────────────────┐
│  NYC TLC Yellow Taxi │─────▶│   lh_bronze     │───▶│   lh_silver     │──▶│    lh_gold      │
│  public parquet      │      │                 │    │                 │   │                 │
│  1.5B rows / 50 GB   │      │  raw, as-is     │    │  cleaned,       │   │  star schema,   │
└──────────────────────┘      │  + lineage      │    │  deduped,       │   │  business names │
                              │                 │    │  enriched       │   │                 │
                              │  NO cleaning    │    │  row grain      │   │  ⬅ the AGENT    │
                              └─────────────────┘    └─────────────────┘   │     reads this  │
                                                                           └─────────────────┘
```

### 🔄 The Layer Contract

Each layer has a **rule**. The rule is what makes the architecture worth having — otherwise you've just made three copies of your data.

| Layer | Rule | Allowed | Forbidden |
|-------|------|---------|-----------|
| 🥉 **Bronze** | Store it exactly as it arrives | Lineage columns only | Cleaning, renaming, filtering bad rows |
| 🥈 **Silver** | Fix, standardise, deduplicate, enrich | Type casts, quality rules, joins | Changing the grain, business aggregation |
| 🥇 **Gold** | Model it for consumption | Restructuring, denormalising, dimensions | Anything not driven by a consumer need |

> 💡 **Why Bronze forbids cleaning:** Bronze is your replay buffer. When you discover in three weeks that a Silver rule was wrong, you re-run from Bronze. If Bronze was already cleaned, the evidence is gone and you're re-ingesting 50 GB.

---

## 🚀 Challenge Steps

### 1. Verify Your Capacity

Confirm you have a **paid F2 or higher** capacity, and that it is **running**.

**Why this matters:** the Fabric **data agent** item only exists on paid F2+ capacity. On a Free Trial the item never appears, and you'll spend an hour looking for a menu that isn't there.

**Deliverable:** a screenshot of Capacity settings showing an F2+ capacity in a running state.

### 2. Create the Workspace

Create a workspace and assign it to that capacity. Name it something identifiable — you'll be adding roughly a dozen items to it today.

**Deliverable:** a workspace, on F2+ capacity, where you hold Member or Admin.

### 3. Create the Three Lakehouses

Create **three separate lakehouses**:

| Lakehouse | Holds |
|-----------|-------|
| `lh_bronze` | Raw ingested data |
| `lh_silver` | Cleaned, conformed data |
| `lh_gold` | The dimensional model the agent reads |

> ⚠️ **Use these exact names.** The notebooks in D02–D04 reference them. If you rename, you'll be editing three notebooks.

**Think about:** Microsoft recommends a separate *workspace* per layer for real governance isolation. We're using one workspace with three lakehouses. Be ready to say **why** that's an acceptable trade for a one-day build — and what you'd change for production.

### 4. Verify the Tenant Settings

In **Admin portal → Tenant settings**, search for **Copilot and Azure** and verify:

- **Enable:** Users can use Copilot and other features powered by Azure OpenAI
- **Enable:** Capacities can be designated as Fabric Copilot capacities
- **Conditional:** Outside-region processing and storage are required only when the
   capacity is outside the EU Data Boundary and US, or policy requires them
- **Not required:** Both standalone Power BI Copilot settings

For an F2-F32 capacity, also open **Capacity settings → Fabric Capacity → select the
capacity** and verify both capacity-level controls:

1. Under **Delegated tenant settings**, expand **Users can use Copilot and other
   features powered by Azure OpenAI**. Confirm it is enabled for all users in the
   capacity, or for the required security group. If the enabled tenant selection is
   already inherited, leave **Override tenant admin selection** unchecked.
2. Under **Details → Copilot capacity**, verify the capacity is designated and the
   participant (or their security group) is included as a Fabric Copilot capacity user.

The delegated setting confirms that tenant setting 1 applies to the capacity. The
Copilot capacity section is the separate capacity designation authorised by tenant
setting 4.

> 💡 A **Sweden Central** capacity is inside the EU Data Boundary, so the processing
> and storage switches can remain disabled for this workshop. Changes to tenant
> settings can take up to one hour to take effect.

> ⚠️ **Tenant settings missing from the Admin portal?** Seeing **Capacity settings**
> only means you may be a capacity Admin. It does not grant tenant-wide access. Ask a
> Microsoft Entra **Fabric Administrator** or **Global Administrator** to verify the
> settings, or have that role assigned to you. If your organisation uses PIM, activate
> the eligible role first. After assignment or activation, sign out of Fabric, allow a
> few minutes for propagation, and sign back in with the same tenant account.

### 5. Confirm the Foundry Project

You won't use Foundry until A01, but verify it **now** so a tenant mismatch doesn't ambush you at 3 PM.

- Foundry project exists **in the same tenant** as Fabric
- A model is deployed (`gpt-4o-mini` is fine)
- Copy the **project endpoint** from the Overview page and save it somewhere

---

## 🔐 Security & Governance Considerations

This challenge already contains one real governance decision, and it's easy to click past.

**Cross-geo processing and storing for AI.** When a Fabric data agent is consumed from Foundry or any external MCP client, responses **may be processed or stored outside Fabric's compliance boundary or geographic region**. These tenant settings are the control.

For **Sweden Central**, leave the outside-region processing and storage settings
disabled. Enable them only when the capacity region requires them and your
organisation approves the compliance impact. Be able to answer:

- What data would actually leave the boundary?
- In a regulated tenant, who signs off on that?
- What would you do instead if the answer were "nobody will sign this off"?

> 💡 In **A02** you'll treat this as a demonstrable governance control, not a checkbox.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|------------|---------|
| **Microsoft Fabric** | Unified data platform |
| **OneLake** | The single logical data lake underneath every lakehouse |
| **Delta Lake** | Default table format — ACID, time travel, schema enforcement |
| **Fabric capacity (F2+)** | Compute, and the gate on AI features |

---

## 🏁 Final Deliverable

A Fabric workspace on F2+ capacity containing three empty lakehouses — `lh_bronze`, `lh_silver`, `lh_gold` — plus a verified Foundry project in the same tenant.

---

## 🏁 Final Challenge Checkpoints

Do not move to D02 until **every** box is ticked.

- [ ] Capacity is **paid F2 or higher**, running, not paused
- [ ] Workspace created and assigned to that capacity
- [ ] I hold **Member** or **Admin** on the workspace
- [ ] `lh_bronze` exists
- [ ] `lh_silver` exists
- [ ] `lh_gold` exists
- [ ] Required Copilot/AI settings are enabled; cross-geo settings match the capacity region and policy
- [ ] Foundry project confirmed **in the same tenant**, with a deployed model
- [ ] Foundry **project endpoint** saved somewhere I can find it
- [ ] I can explain what each medallion layer is forbidden from doing

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ "I can't find the Lakehouse item"**
You're in a personal *My workspace* rather than a real workspace, or the workspace isn't on a Fabric-enabled capacity. Create a proper workspace and assign the capacity.

**❌ "The capacity dropdown is empty when creating a workspace"**
No capacity is assigned to you. You need to be a **capacity admin**, or ask one to grant you access.

**❌ "I can see Capacity settings, but Tenant settings is missing or read-only"**
Workspace **Admin**, workspace **Member**, and capacity **Admin** do not grant
tenant-wide administration. Ask a **Global Administrator** or **Privileged Role
Administrator** to assign you the Microsoft Entra **Fabric Administrator** role
(formerly Power BI Service Administrator), or ask a Fabric Administrator to verify the
settings on your behalf. If your organisation uses PIM, activate the eligible role
first. Then sign out of Fabric, close existing Fabric tabs, allow a few minutes for the
role to propagate, and sign back in with the same tenant account. For a hackathon,
prefer a time-bound assignment and deactivate or remove it after configuration.

**❌ "Everything works, but there's no Data agent item"**
The classic. Your capacity is Free Trial or below F2. This will not surface until F02, so verify it now — that's why it's Step 1.

**❌ "My colleague can't see the workspace"**
Add them explicitly under **Manage access**. Capacity access and workspace access are separate.

**❌ "Should the three lakehouses be in three workspaces?"**
For production, yes — that's the Microsoft recommendation and it gives you per-layer governance. For a one-day build, one workspace is the right trade. Know the difference and say it out loud.

### 📞 Support Resources

- 🙋 Flag a coach if blocked for more than **15 minutes**
- 📖 [Fabric capacity and licences](https://learn.microsoft.com/fabric/enterprise/licenses)
- 📖 [Create a lakehouse](https://learn.microsoft.com/fabric/data-engineering/create-lakehouse)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Fabric licences and capacity requirements](https://learn.microsoft.com/fabric/enterprise/licenses)
- [Buy a Microsoft Fabric capacity in Azure](https://learn.microsoft.com/fabric/enterprise/buy-capacity)
- [Manage Fabric capacity settings](https://learn.microsoft.com/fabric/admin/capacity-settings)
- [Fabric region availability](https://learn.microsoft.com/fabric/admin/region-availability)
- [Roles in Fabric workspaces](https://learn.microsoft.com/fabric/fundamentals/roles-workspaces)
- [Create a Fabric workspace](https://learn.microsoft.com/fabric/fundamentals/create-workspaces)
- [Create a lakehouse](https://learn.microsoft.com/fabric/data-engineering/create-lakehouse)
- [Medallion architecture in Fabric with OneLake](https://learn.microsoft.com/fabric/onelake/onelake-medallion-lakehouse-architecture)
- [What is a lakehouse in Fabric?](https://learn.microsoft.com/fabric/data-engineering/lakehouse-overview)
- [Delta Lake table optimisation and V-Order](https://learn.microsoft.com/fabric/data-engineering/delta-optimization-and-v-order)
- [Fabric domains and data mesh](https://learn.microsoft.com/fabric/governance/domains)
- [Understand the Fabric administrator role](https://learn.microsoft.com/fabric/admin/microsoft-fabric-admin)
- [Assign Microsoft Entra roles](https://learn.microsoft.com/entra/identity/role-based-access-control/manage-roles-portal)
- [Activate a Microsoft Entra role with PIM](https://learn.microsoft.com/entra/id-governance/privileged-identity-management/pim-how-to-activate-role)
- [About Fabric tenant settings](https://learn.microsoft.com/fabric/admin/service-admin-portal-about-tenant-settings)
- [Fabric data agent tenant settings](https://learn.microsoft.com/fabric/data-science/data-agent-tenant-settings)
- [Enable Copilot in Fabric](https://learn.microsoft.com/fabric/fundamentals/copilot-enable-fabric)
- [Copilot in Fabric regions and data processing](https://learn.microsoft.com/fabric/fundamentals/copilot-fabric-overview#available-regions)
- [Configure a Fabric Copilot capacity](https://learn.microsoft.com/fabric/enterprise/fabric-copilot-capacity)
- [Microsoft EU Data Boundary](https://learn.microsoft.com/privacy/eudb/eu-data-boundary-learn)
- [Foundry Agent Service regions, tools, quotas, and limits](https://learn.microsoft.com/azure/ai-foundry/agents/concepts/limits-quotas-regions)
- [Foundry model region availability](https://learn.microsoft.com/azure/ai-foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)
- [Manage Foundry model quota](https://learn.microsoft.com/azure/ai-foundry/openai/how-to/quota)

### 🔧 Development Tools

- [Fabric portal](https://app.fabric.microsoft.com)
- [Fabric REST API reference](https://learn.microsoft.com/rest/api/fabric/)

### 🎯 Next Steps

With the foundation in place, **D02 - Bronze Ingestion** pulls real data from Azure Open Datasets into `lh_bronze` — without cleaning a single row.

---

## 🎯 Ready for D02 - Bronze Ingestion?

You have three empty lakehouses and a layer contract. Time to fill the first one.

👉 **[Continue to D02 - Bronze Ingestion](../D02%20-%20Bronze%20Ingestion/02-challenge.md)**
