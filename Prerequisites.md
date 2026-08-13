# 🚀 SMEC AMER AI4ALL Hackathon: Prerequisites & Preparation Guide

This hackathon is a **fun, collaborative, hands-on build** that takes you from a raw public dataset all the way to a governed AI agent — using **Microsoft Fabric**, **Microsoft Foundry**, and the **Model Context Protocol**.

Please complete these prerequisites **before** the event. Two of them can take days to resolve if you leave them to the morning.

---

## 🔴 Blockers — sort these first

These two will stop you cold. Everything else is a five-minute fix.

### 1️⃣ Paid F2+ Fabric Capacity

Fabric data agents require a **paid F2 or higher capacity** (or Power BI Premium P1+).

> ⚠️ **A Fabric Free Trial will not work.** The data agent item will not appear, and the MCP endpoint will not exist. This is the single most common blocker.

**How to verify:**

1. Go to [app.fabric.microsoft.com](https://app.fabric.microsoft.com)
2. **Settings** ⚙️ → **Admin portal** → **Capacity settings**
3. Confirm you see an **F2 or larger** capacity, and that it is **running** (not paused)

> 💰 **Cost:** an F2 is **$0.36/hour** — about **$2.88** for an 8-hour event day, and
> **$0** while paused. Ten teams can share one capacity. Full breakdown in
> [COSTS.md](COSTS.md). Don't let "we need paid capacity" become a budget objection: it
> is roughly the price of a coffee per team.

#### Recommended Region

Use **Sweden Central** for this demo and hackathon whenever your subscription allows
it. It is the best default for this workshop because it supports the required Fabric
workloads, Foundry Agent Service, the Fabric Data Agent and MCP tools, and
`gpt-4o-mini`. It also keeps Fabric Copilot processing inside the EU Data Boundary, so
the outside-region processing and storage tenant settings can remain disabled.

Use the following fallback order if an organisational policy, subscription restriction,
quota, or temporary service capacity prevents deployment in Sweden Central:

| Preference | Azure region | When to use it |
| ---: | --- | --- |
| 1 | **Sweden Central** (`swedencentral`) | Recommended default and the combination used by this workshop |
| 2 | **Switzerland North** (`switzerlandnorth`) | EU Data Boundary fallback through EFTA; supports Fabric, Foundry Agents, Fabric Data Agent, MCP, and `gpt-4o-mini` with Global Standard deployment |
| 3 | **West Europe** (`westeurope`) | Broad EU fallback; supports the same workshop services and `gpt-4o-mini` with Global Standard deployment |
| 4 | **East US 2** (`eastus2`) | First US fallback when policy requires a US region or EU capacity/quota is unavailable |

> **There is no permanently "most free" Azure region.** Available Fabric capacity and
> Foundry model quota vary by subscription, model, deployment type, and current demand.
> East US 2 is the recommended US fallback because it has broad Fabric and Foundry tool
> coverage, not because spare capacity is guaranteed. Check availability immediately
> before the event; if East US 2 is constrained, check **West US 3** next.

For the simplest setup, place the Fabric capacity and Foundry project in the same
recommended region where possible. They must be in the same **Entra tenant**, but they
aren't technically required to be in the same Azure region. If you split regions,
review your organisation's data residency and cross-region processing requirements.

Before creating resources:

1. Confirm the region offers **all Fabric workloads** in the current
  [Fabric region availability table](https://learn.microsoft.com/fabric/admin/region-availability).
2. In Foundry, open **Management → Quota** and confirm available quota for
  `gpt-4o-mini` in the selected region and deployment type.
3. Prefer **Global Standard** for this short-lived demo unless policy requires a
  regional or Data Zone deployment. Global Standard inference can be processed in any
  supported Azure region; model availability differs by deployment type.
4. Confirm the selected region supports **Agents**, **Fabric Data Agent**, and **MCP**
  in the current [Foundry Agent Service region table](https://learn.microsoft.com/azure/ai-foundry/agents/concepts/limits-quotas-regions).

Switzerland is included in the Microsoft EU Data Boundary as an EFTA country. See the
[EU Data Boundary country list](https://learn.microsoft.com/privacy/eudb/eu-data-boundary-learn)
when validating organisational residency requirements.

### 2️⃣ Fabric and Foundry in the Same Tenant

Your Fabric workspace and your Microsoft Foundry project **must be in the same Entra tenant**, and you must sign in to both with the **same account**.

Cross-tenant will fail at the MCP handshake with an error that looks like a networking problem but isn't.

---

## ✅ Personal Requirements

Each participant must have:

- 💻 **A laptop** with a modern web browser (**Edge, Chrome, Firefox, or Safari**)
- 🐍 **Python 3.10 or later** → [Download here](https://www.python.org/downloads/)
- 🖥 **Visual Studio Code** → [Download here](https://code.visualstudio.com/download)
- 🔧 **Git** → [Download here](https://git-scm.com/downloads)
- ☁️ **Azure CLI** → [Download here](https://learn.microsoft.com/cli/azure/install-azure-cli)

### 🔹 Verify your local setup

```bash
python --version      # 3.10 or later
git --version
az --version
```

### 🔹 Optional Tools (Recommended)

- 📊 **Power BI Desktop** → [Download here](https://powerbi.microsoft.com/downloads/)
  *(Useful if you extend D04 with a semantic model)*
- ☁ **Azure Storage Explorer** → [Download here](https://azure.microsoft.com/products/storage/storage-explorer)

---

## ✅ Azure & Fabric Access

### 🔹 Fabric Workspace

- A **workspace** you can create items in, assigned to the F2+ capacity
- Your role must be **Member** or **Admin** (Contributor is not enough to create a data agent)

**Verify:** open the workspace → **Manage access** → confirm your role.

### 🔹 Microsoft Foundry Project

- A **Foundry project** in the same tenant
- A **deployed model** — `gpt-4o-mini` is plenty for this exercise
- Your role: **Azure AI User** or higher on the project

**Verify:** Foundry portal → your project → **Overview** (note the project endpoint — you'll need it in A01) and **Models + endpoints**.

---

## ✅ Tenant Settings

These are set by a **Fabric administrator**. If you're not one, send this list to yours **before the event**.

> ⚠️ **Can't see Tenant settings?** Workspace **Admin**, workspace **Member**, and
> capacity **Admin** are not tenant-wide administrator roles. A capacity Admin can see
> **Capacity settings** but may not see **Tenant settings**. You need the Microsoft
> Entra **Fabric Administrator** role (formerly Power BI Service Administrator) or
> **Global Administrator**. Ask your tenant administrator to assign the role, or activate
> it first if your organisation uses Privileged Identity Management (PIM). After the
> role is assigned or activated, sign out of Fabric, close existing Fabric tabs, wait a
> few minutes for propagation, and sign in again with the same tenant account.

**Assign the Fabric Administrator role:**

1. Sign in to the [Microsoft Entra admin center](https://entra.microsoft.com) with a
  **Global Administrator** or **Privileged Role Administrator** account.
2. Go to **Identity → Roles & admins → Roles & admins**.
3. Search for and open **Fabric Administrator**.
4. Select **Add assignments**, select the participant's account, and select **Add**.

If the tenant uses **Privileged Identity Management (PIM)**, assign the role as
**Eligible** under **Identity governance → Privileged Identity Management → Microsoft
Entra roles → Assignments**. The participant must then open **My roles → Microsoft
Entra roles** and activate **Fabric Administrator** before opening Fabric.

> 🔐 If **Add assignments** is unavailable, the signed-in account cannot assign Entra
> roles. A Global Administrator or Privileged Role Administrator must perform the
> assignment. For a hackathon tenant, prefer a time-bound PIM assignment and remove or
> deactivate it after the required tenant settings are configured.

Under **Admin portal → Tenant settings → Copilot and Azure OpenAI Service**, configure
the six controls as follows:

| Current portal setting | Workshop state | Reason |
| --- | ---: | --- |
| **Users can use Copilot and other features powered by Azure OpenAI** | **Enable** | Required for Fabric data agents |
| **Users can access a standalone, cross-item Power BI Copilot experience (preview)** | Leave disabled | Power BI standalone Copilot is not used |
| **Data sent to Azure OpenAI can be processed outside your capacity's geographic region, compliance boundary, or national cloud instance** | Conditional | Enable only when the capacity is outside the EU Data Boundary and US, or organisational policy requires this route |
| **Capacities can be designated as Fabric Copilot capacities** | **Enable** | Required to let a capacity admin configure Copilot/data-agent usage, including capacities below F64 |
| **Data sent to Azure OpenAI can be stored outside your capacity's geographic region, compliance boundary, or national cloud instance** | Conditional | Enable only when the capacity is outside the EU Data Boundary and US and the experience requires storage |
| **Only show approved items in the standalone Copilot in Power BI experience (preview)** | Leave disabled | Applies only to the unused standalone Power BI Copilot experience |

For a capacity in **Sweden Central**, which is inside the EU Data Boundary, the two
conditional processing and storage controls can remain disabled for this workshop.
Tenant-setting changes can take up to **one hour** to take effect.

For an F2-F32 capacity, the capacity admin should also open **Admin portal → Capacity
settings → Fabric Capacity → select the capacity → Details → Copilot capacity**, verify
the capacity is designated for Copilot usage, and include the participant or a security
group containing the participant as a Fabric Copilot capacity user.

The separate **Service principals can use Fabric APIs** setting is needed only if you
choose to test service-principal authentication in A02; it is not one of these six
Copilot settings and is not required for the normal user-identity path.

> ⚠️ **Compliance note:** when a Fabric data agent is consumed from Foundry or any external MCP client, responses **may be processed or stored outside Fabric's compliance boundary or geographic region**. The cross-geo settings above are the control. Understand the implication before enabling them in a production tenant — and in A02 you'll treat this as a governance control worth demonstrating, not a checkbox.

---

## ✅ Local Environment Setup

You'll only need this from **A01** onwards, but doing it early saves time.

Open this repository on GitHub, select **Code**, and clone your fork or the public
repository using the HTTPS or SSH URL GitHub provides. Then run:

```bash
cd "SMEC_AMER_AI4ALL_Hackathon_Oct26/03-Agent_Platform/A01 - Foundry Agent MCP"

python -m venv .venv
# Windows
.venv\Scripts\activate

# Git Bash on Windows
source .venv/Scripts/activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Then sign in:

```bash
az login
```

**Verify the token you'll actually use:**

```bash
az account get-access-token --resource https://api.fabric.microsoft.com --query expiresOn -o tsv
```

If that returns a timestamp, your Fabric auth works. If it errors, fix it now — not at 3 PM.

---

## ✅ Knowledge Prerequisites

You don't need to be an expert in any of these, but you'll move faster if you're comfortable with:

| Area | Level | Used in |
|------|-------|---------|
| **SQL** | Comfortable with `JOIN`, `GROUP BY` | D03, D04, F02, A02 |
| **Python / PySpark** | Can read and modify a notebook | D02, D03, D04 |
| **Dimensional modelling** | Aware of facts vs dimensions | D04 |
| **Entra ID / OAuth** | Aware of tokens and scopes | A01, A02 |
| **REST / JSON** | Comfortable reading a payload | A01 |

New to any of them? The `solution.md` files explain the reasoning, not just the clicks.

---

## 📊 About the Data

We use the **NYC TLC Yellow Taxi** dataset from [Azure Open Datasets](https://learn.microsoft.com/azure/open-datasets/dataset-taxi-yellow).

- **Public** — no credentials, no setup, nothing to download in advance
- **Large** — ~1.5B rows / 50 GB total (we take one month, ~9M rows)
- **Genuinely messy** — negative fares, zero-distance trips, dropoffs before pickups. Cleaning it is real work, and that's the point
- **Has a natural ownership dimension** — borough, which is what makes the row-level security demo believable

Endpoint (for reference — the notebook handles this):

```text
wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow
```

Nothing to prepare. D02 reads it directly.

---

## ✅ Pre-Event Checklist

Print this. Tick every box before you arrive.

- [ ] Paid **F2+ Fabric capacity**, running, not paused
- [ ] **Fabric workspace** created, on that capacity, and I'm **Member/Admin**
- [ ] **Foundry project** in the **same tenant**, with a **deployed model**
- [ ] I have **Azure AI User** on the Foundry project
- [ ] Required Copilot/AI tenant settings enabled; cross-geo settings match region and policy
- [ ] **Python 3.10+**, **Git**, **Azure CLI**, **VS Code** installed
- [ ] `az login` works and returns a Fabric token
- [ ] Repository cloned, `pip install -r requirements.txt` completed
- [ ] I can open **both** the Fabric workspace and the Foundry project in a browser

---

## 🆘 Troubleshooting

### "I can't find the Data agent item"

Your capacity is Free Trial, or below F2, or paused. See [Blocker 1](#1️⃣-paid-f2-fabric-capacity).

### "az login works but the Fabric token fails"

Request the token for the **Fabric** resource specifically:

```bash
az account get-access-token --resource https://api.fabric.microsoft.com
```

If it fails, confirm you signed into the **correct tenant**:

```bash
az login --tenant <your-tenant-id>
```

### "I don't have admin rights for tenant settings"

Send the [Tenant Settings](#-tenant-settings) table to your Fabric administrator now. Turnaround is often days, not minutes.

### "Which Foundry endpoint do I need?"

Foundry portal → your project → **Overview**. It looks like:

```text
https://<resource>.services.ai.azure.com/api/projects/<project>
```

---

## ▶️ Prerequisites Complete — What Comes Next?

Start with **[D01 - Fabric Configuration](01-Data_Platform/D01%20-%20Fabric%20Configuration/01-challenge.md)**.
In D01 you will create or verify the Fabric workspace, attach it to the paid capacity,
and create the Bronze, Silver, and Gold lakehouses used by every later challenge.
Complete the validation gate at the end of each challenge before moving on.

### Full workshop path

| Step | Approx. time | Outcome |
| --- | ---: | --- |
| **D01 - Fabric Configuration** | 45 min | Workspace and three lakehouses |
| **D02 - Bronze Ingestion** | 45 min | Raw taxi data with lineage columns |
| **D03 - Silver Transformation** | 60 min | Cleaned, deduplicated, enriched trips |
| **D04 - Gold Star Schema** | 60 min | Fact table and four dimensions |
| **F02 - Fabric Data Agent** | 60 min | Published natural-language data agent and MCP endpoint |
| **A01 - Foundry Agent MCP** | 45 min | Fabric MCP probe and Foundry agent |
| **A02 - Governance and Security** | 45 min | Row-level security, tracing, and audit validation |
| **Optional - From Playground to a Production App** | 30-45 min | Production channel, host, identity, and operations proposal |

Allow approximately **6 hours** of hands-on work, plus **30-90 minutes** for breaks,
Fabric Spark startup, portal navigation, and troubleshooting. Preview interfaces can
change, so the first run may take longer.

### Express path

If you want to focus on the agents rather than the data-engineering exercises, use
**[F01 - Express Setup](02-Data_Agent/F01%20-%20Express%20Setup/01-challenge.md)** instead
of D01-D04. F01 creates the required Gold schema in about **15 minutes**. Then continue
with F02, A01, and A02. The express path takes approximately **2.5-3 hours**, including
normal setup and validation time.

```text
Full:    D01 -> D02 -> D03 -> D04 -> F02 -> A01 -> A02 -> Optional production design
Express: F01 ----------------------> F02 -> A01 -> A02 -> Optional production design
```

Remember to **pause the Fabric capacity when you finish** to stop compute charges.

---

## 📞 Questions Before the Event?

Raise an issue on this repository, or contact the event organisers. Resolving a blocker **the week before** is a conversation; resolving it on **event day** is a lost morning.

**See you there!** 🚀
