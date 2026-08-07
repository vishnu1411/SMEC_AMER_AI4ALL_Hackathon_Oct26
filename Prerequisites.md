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

| Setting | Where | Why |
|---------|-------|-----|
| **Copilot and Azure OpenAI services** | Admin portal → Tenant settings | Data agents won't work without it |
| **Cross-geo processing for AI** | Admin portal → Tenant settings | Required to consume the agent outside Fabric |
| **Cross-geo storing for AI** | Admin portal → Tenant settings | Same |
| **Service principals can use Fabric APIs** | Admin portal → Tenant settings | Only if you plan to test service-principal auth in A02 |

> ⚠️ **Compliance note:** when a Fabric data agent is consumed from Foundry or any external MCP client, responses **may be processed or stored outside Fabric's compliance boundary or geographic region**. The cross-geo settings above are the control. Understand the implication before enabling them in a production tenant — and in A02 you'll treat this as a governance control worth demonstrating, not a checkbox.

---

## ✅ Local Environment Setup

You'll only need this from **A01** onwards, but doing it early saves time.

```bash
git clone https://github.com/<your-org>/SMEC_AMER_AI4ALL_Hackathon_Oct26.git
cd "SMEC_AMER_AI4ALL_Hackathon_Oct26/03-Agent_Platform/A01 - Foundry Agent MCP"

python -m venv .venv
# Windows
.venv\Scripts\activate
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

```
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
- [ ] Tenant settings enabled (Copilot/AI, cross-geo processing & storing)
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

```
https://<resource>.services.ai.azure.com/api/projects/<project>
```

---

## 📞 Questions Before the Event?

Raise an issue on this repository, or contact the event organisers. Resolving a blocker **the week before** is a conversation; resolving it on **event day** is a lost morning.

**See you there!** 🚀
