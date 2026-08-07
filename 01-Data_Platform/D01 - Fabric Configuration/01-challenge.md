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
- 🔴 **Microsoft Foundry project in the same tenant** (you won't use it until A02, but verify it now)
- **Member** or **Admin** role on the Fabric workspace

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

Confirm (or request) these in **Admin portal → Tenant settings**:

- **Copilot and Azure OpenAI services** — enabled
- **Cross-geo processing for AI** — enabled
- **Cross-geo storing for AI** — enabled

### 5. Confirm the Foundry Project

You won't use Foundry until A02, but verify it **now** so a tenant mismatch doesn't ambush you at 3 PM.

- Foundry project exists **in the same tenant** as Fabric
- A model is deployed (`gpt-4o-mini` is fine)
- Copy the **project endpoint** from the Overview page and save it somewhere

---

## 🔐 Security & Governance Considerations

This challenge already contains one real governance decision, and it's easy to click past.

**Cross-geo processing and storing for AI.** When a Fabric data agent is consumed from Foundry or any external MCP client, responses **may be processed or stored outside Fabric's compliance boundary or geographic region**. These tenant settings are the control.

For today, enable them. But be able to answer:

- What data would actually leave the boundary?
- In a regulated tenant, who signs off on that?
- What would you do instead if the answer were "nobody will sign this off"?

> 💡 In **A03** you'll treat this as a demonstrable governance control, not a checkbox.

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
- [ ] Tenant settings for Copilot/AI and cross-geo are enabled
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

**❌ "Everything works, but there's no Data agent item"**
The classic. Your capacity is Free Trial or below F2. This will not surface until A01, so verify it now — that's why it's Step 1.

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

- [Medallion architecture in Fabric with OneLake](https://learn.microsoft.com/fabric/onelake/onelake-medallion-lakehouse-architecture)
- [What is a lakehouse in Fabric?](https://learn.microsoft.com/fabric/data-engineering/lakehouse-overview)
- [Delta Lake table optimisation and V-Order](https://learn.microsoft.com/fabric/data-engineering/delta-optimization-and-v-order)
- [Fabric domains and data mesh](https://learn.microsoft.com/fabric/governance/domains)

### 🔧 Development Tools

- [Fabric portal](https://app.fabric.microsoft.com)
- [Fabric REST API reference](https://learn.microsoft.com/rest/api/fabric/)

### 🎯 Next Steps

With the foundation in place, **D02 - Bronze Ingestion** pulls real data from Azure Open Datasets into `lh_bronze` — without cleaning a single row.

---

## 🎯 Ready for D02 - Bronze Ingestion?

You have three empty lakehouses and a layer contract. Time to fill the first one.

👉 **[Continue to D02 - Bronze Ingestion](../D02%20-%20Bronze%20Ingestion/02-challenge.md)**
