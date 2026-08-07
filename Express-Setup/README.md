# ⚡ Express Setup — skip to the agent

**Want to start at F01 and skip the data engineering?** Run one notebook, wait ~5–10
minutes, and you'll have the exact same Gold layer that Track 1 produces.

---

## 🚀 The fast path

| | Full track | Express |
|---|---|---|
| Challenges | D01 → D02 → D03 → D04 | this notebook |
| Time | ~3.5 hours | **~5–10 minutes** |
| Lakehouses | 3 (`lh_bronze`, `lh_silver`, `lh_gold`) | **1** (`lh_gold`) |
| Rows | ~8.9M | ~2M (7 days) |
| **Output schema** | `fact_trip` + 4 dimensions | **identical** |

### Steps

1. Create a workspace on a **paid F2+ capacity** (see [Prerequisites](../Prerequisites.md) — this part you cannot skip)
2. Create **one** lakehouse named **`lh_gold`**
3. Create a notebook, attach it to `lh_gold`
4. Paste [`notebooks/00_express_gold.py`](notebooks/00_express_gold.py) and **Run all**
5. Go to [**F01 — Fabric Data Agent**](../02-Data_Agent/F01%20-%20Fabric%20Data%20Agent/01-challenge.md)

That's it. `fact_trip`, `dim_date`, `dim_location`, `dim_payment_type` and
`dim_rate_code` will all exist, with the same column names F01 expects.

> 💡 The express notebook deliberately does **not** build `agg_daily_borough`. That's a
> dashboards-only aggregate, and F01 tells you not to give it to the data agent anyway —
> it invites the agent to answer from a summary that can't express the question.

### ⚠️ One thing to change in F01

The express notebook loads **7 days**, not the full month. It prints the real date range
when it finishes:

```
Your data covers:  2018-06-01 00:00:02  ->  2018-06-07 23:59:57
```

Use **that** range in the F01 data agent instructions instead of "June 2018", or the
agent will confidently misreport the period it can answer for.

Want the full month? Set `DAYS = 31` in the notebook. It takes ~15 minutes instead of 5.

---

## 🤔 Why not just ship the data?

This is the obvious question, and the answer is worth knowing — the alternatives all
look easier than they are.

### ❌ Commit the Delta tables to Git

The Gold layer is roughly **8.9M rows / 400 MB**. Even a 5% sample is ~20 MB of binary
Parquet. Git handles that badly, GitHub warns above 50 MB, and you'd need Git LFS. You'd
also be shipping a stale snapshot that silently drifts from the notebooks that built it.

### ❌ Fabric Git integration

Fabric workspaces **can** sync to Git — but only **item definitions**: notebooks,
pipelines, semantic models, lakehouse *metadata*. The lakehouse **data** never comes
through. You'd get an empty `lh_gold` and still have to run something.

Useful for shipping the *notebooks* to every participant workspace. Not for the data.

### ❌ Fabric deployment pipelines

Same limitation, plus they only move items **between workspaces in the same tenant**.
Fine for dev→test→prod. Useless for handing a repo to 50 people in other tenants.

### ⚠️ OneLake shortcut to a hosted copy

This one genuinely works, and is worth knowing about:

1. An organiser builds `lh_gold` once and exposes it via ADLS Gen2 with a SAS token
2. Each participant creates a **OneLake shortcut** to it
3. Zero copy, instant, no Spark run at all

**Why it isn't the default here:**
- Requires an organiser-hosted storage account and a per-event SAS token that expires
- Cross-tenant access needs deliberate configuration
- Participants get a **read-only** shortcut — so the A02 row-level security exercise,
  which needs `CREATE SECURITY POLICY` on `fact_trip`, won't work
- One broken SAS token blocks the whole room

If you're running this as an organiser with a captive tenant, it's a good option. As a
repo anyone can clone, it isn't.

### ❌ Fabric "Sample warehouse" (Wide World Importers)

One click, loads in seconds — but it's a **completely different schema**. Every
instruction, example query and troubleshooting note in F01 would need rewriting, and the
borough column that A02's RLS demo depends on doesn't exist.

### ✅ Run one notebook against public data

Which is what this is. No binaries in Git, no SAS tokens, no host tenant, no drift —
the notebook and the schema can't disagree because the notebook *is* the schema. Works
in any tenant, and you keep write access for A02.

---

## 🎓 What you give up

Be honest with yourself about this. The express path gets you a working Gold layer; it
doesn't get you the reasoning. Skipping Track 1 means skipping:

| Challenge | The idea you skip |
|-----------|-------------------|
| **D02** | Why Bronze forbids cleaning — it's your replay buffer and your evidence |
| **D03** | Why every rejection is **counted** — "we dropped 3.1%, here's the breakdown" is defensible, "we cleaned it" isn't |
| **D03** | Why deduplication must be **deterministic** — non-reproducible pipelines make audit findings unreproducible |
| **D04** | Why Gold is a **star schema at full grain** rather than pre-aggregated summaries — the single biggest lever on whether the agent writes correct SQL |

The express notebook applies all four decisions. It just doesn't explain them.

> 💡 **Suggested compromise:** run the express notebook to unblock yourself, then read
> **[D04's challenge](../01-Data_Platform/D04%20-%20Gold%20Star%20Schema/04-challenge.md)**
> before starting F01. It's ten minutes and it's the one that determines your agent's
> accuracy.

---

## 🆘 Troubleshooting

**❌ The notebook runs 20+ minutes**
Partition pruning may not be applying. Confirm the `puYear`/`puMonth` filter is inside
the read chain, and lower `DAYS`.

**❌ `Table or view not found` in F01**
Check the notebook was attached to a lakehouse literally named `lh_gold`, and that it
was the **default** (pinned) lakehouse when it ran.

**❌ Out of memory**
Lower `DAYS` to 3. Two million rows is already more than the agent needs.

**❌ All boroughs show `Unknown`**
The taxi-zone CDN was unreachable and the fallback map kicked in — the notebook prints a
warning when this happens. You'll have partial boroughs. Re-run later, or continue and
mention the limitation.

**❌ Zero rows in `fact_trip`**
The source is periodically revised. Try `MONTH = 5` or another 2018 month.

---

## 🎯 Next

👉 **[F01 — Fabric Data Agent](../02-Data_Agent/F01%20-%20Fabric%20Data%20Agent/01-challenge.md)**
