# 🏆 F01 - Express Setup Challenge: Bootstrap the Gold Layer

> ## ⚠️ Only do this challenge if you skipped D01–D04
>
> **Completed Track 1?** You already have everything F02 needs.
> 👉 **[Skip straight to F02 — Fabric Data Agent](../F02%20-%20Fabric%20Data%20Agent/02-challenge.md)**
>
> This challenge exists for people who want the agent rather than the data engineering,
> or who ran out of time in the morning. It builds the **same Gold layer** Track 1
> produces, in about ten minutes, using one notebook.

## 📖 Challenge Overview

F02 needs a Gold star schema in a lakehouse called `lh_gold`. Track 1 builds it properly,
across four challenges and three medallion layers. This challenge gets you the same
output fast, so you aren't blocked.

**Your job is not "run the notebook".** Your job is to produce a Gold layer that
**satisfies the same contract** D04 produces — the same five tables, the same column
names, the same semantics — and to *verify* that it does. The notebook is just the
quickest way there.

### ⏱️ Estimated Time

**15 minutes** (≈10 of them waiting on Spark)

---

## 🏆 Learning Objectives

- ✅ Understand what contract F02 actually depends on, and why it must be met exactly
- ✅ Run a medallion pipeline end to end and read what it reports
- ✅ Verify a schema against a contract rather than assuming it matches
- ✅ Know what you gave up by skipping Track 1 — and where to go back for it

---

## 🛠️ Prerequisites

### Completed Challenges

- None — that's the point

### Azure Requirements

- 🔴 **Paid F2+ Fabric capacity** — this you cannot skip. The data agent item in F02 does
  not exist on Free Trial. See [Prerequisites.md](../../Prerequisites.md)
- A workspace on that capacity where you are **Member** or **Admin**

### Knowledge Prerequisites

- None. You'll paste a notebook and read its output.

---

## 📐 Architecture Overview

### 🏗️ What This Replaces

```
  THE FULL PATH (Track 1, ~3.5 hours)
  ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
  │   D01    │──▶│   D02    │──▶│   D03    │──▶│   D04    │──┐
  │  config  │   │  bronze  │   │  silver  │   │   gold   │  │
  └──────────┘   └──────────┘   └──────────┘   └──────────┘  │
  3 lakehouses    9.2M raw       8.9M clean     star schema   │
                                                              ▼
  THE EXPRESS PATH (this challenge, ~15 min)             ┌──────────┐
  ┌────────────────────────────────────────────┐         │   F02    │
  │  one notebook, one lakehouse (lh_gold)     │────────▶│  data    │
  │  bronze -> silver -> gold, in memory       │         │  agent   │
  │  ~2M trips (7 days) instead of 8.9M        │         └──────────┘
  └────────────────────────────────────────────┘
```

### 🔄 The Contract F02 Depends On

This is what actually matters. F02's instructions and example queries reference these
by name, so all of it must exist exactly:

| Table | Must contain |
|-------|-------------|
| `fact_trip` | One row per trip, at full grain. `total_amount`, `fare_amount`, `tip_percentage`, `pickup_borough`, `pickup_zone`, `pickup_hour`, `date_key`, `payment_type`, `rate_code` |
| `dim_date` | `date_key`, `day_of_week`, `day_of_week_number`, `is_weekend` |
| `dim_location` | `location_key`, `borough`, `zone_name`, `is_airport` |
| `dim_payment_type` | `payment_type_key`, `payment_type`, `is_electronic` |
| `dim_rate_code` | `rate_code_key`, `rate_code` |

> 🔐 `pickup_borough` on the fact table is not optional. **A02's row-level security
> exercise filters on it.** A Gold layer without it will get you through F02 and then
> fail in A02.

---

## 🚀 Challenge Steps

### 1. Create the Workspace and Lakehouse

You need a workspace on **paid F2+ capacity**, and **one** lakehouse.

> ⚠️ Name it exactly **`lh_gold`**. The notebook writes with `saveAsTable`, which targets
> the *default attached* lakehouse — and F02 will look for tables there.

### 2. Run the Express Notebook

Create a notebook, attach it to `lh_gold`, paste
[`notebooks/00_express_gold.py`](notebooks/00_express_gold.py), and run it.

**Read the output rather than just waiting for it.** It reports:

- how many raw rows it read
- how many survived cleaning, and the retention percentage
- row counts for all five Gold tables
- three smoke-test queries
- **the actual date range of your data** ← you need this in step 4

### 3. Verify the Contract

Don't take the notebook's word for it. Confirm in the SQL analytics endpoint:

```sql
SELECT COUNT(*) FROM fact_trip;
SELECT DISTINCT pickup_borough FROM fact_trip;

SELECT d.day_of_week, COUNT(*)
FROM fact_trip f JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.day_of_week, d.day_of_week_number ORDER BY d.day_of_week_number;
```

If the join returns rows and boroughs are real names rather than `Unknown`, the contract
is met.

### 4. Note Your Date Range

The notebook prints something like:

```
Your data covers:  2018-06-01 00:00:02  ->  2018-06-07 23:59:57
```

**Write it down.** In F02 you'll put this in the data agent's instructions. If you leave
the default "June 2018" wording, the agent will confidently claim it can answer for a
month it only has a week of.

### 5. Understand What You Skipped

Five minutes, and it makes F02 go better:

| Skipped | The idea |
|---------|----------|
| **D02** | Bronze forbids cleaning — it's your replay buffer and your evidence |
| **D03** | Every rejection is **counted** — "we dropped 3.1%, here's the breakdown" is defensible; "we cleaned it" isn't |
| **D03** | Deduplication must be **deterministic**, or audit findings can't be reproduced |
| **D04** | Gold is a **star schema at full grain**, not pre-aggregated summaries |

> 💡 **If you read one thing:**
> [D04's challenge](../../01-Data_Platform/D04%20-%20Gold%20Star%20Schema/04-challenge.md).
> It explains why the schema is shaped this way, and that shape is the single biggest
> factor in whether your agent writes correct SQL in F02.

---

## 🔐 Security & Governance Considerations

**You inherit the RLS hook whether you understand it or not.** `pickup_borough` exists on
`fact_trip` because A02 filters on it. Skipping D03/D04 means you didn't *decide* to put
it there — so be aware it's load-bearing before you change anything.

**Less data, same shape.** Seven days instead of a month changes the numbers, not the
structure. Every governance exercise downstream still works.

**Lineage still travels.** The notebook writes the same `_source` / `_source_slice`
provenance columns as D02, so *"where did this number come from?"* remains answerable
even on the fast path.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|------------|---------|
| **Azure Open Datasets** | Public NYC TLC taxi data, no credentials |
| **Apache Spark (Fabric)** | Single-pass Bronze → Silver → Gold |
| **Delta Lake** | ACID output, queryable via the SQL analytics endpoint |

---

## 🏁 Final Deliverable

An `lh_gold` lakehouse containing `fact_trip` plus four dimensions, matching D04's
contract — and a note of your actual data date range.

---

## 🏁 Final Challenge Checkpoints

- [ ] Workspace on **paid F2+ capacity** (not Free Trial)
- [ ] **One** lakehouse named exactly `lh_gold`
- [ ] Notebook attached to `lh_gold` as the **default** lakehouse
- [ ] Notebook ran to completion without errors
- [ ] `fact_trip` has rows (~2M with the default 7-day slice)
- [ ] `dim_date`, `dim_location`, `dim_payment_type`, `dim_rate_code` all exist
- [ ] `SELECT DISTINCT pickup_borough` returns real boroughs, not all `Unknown`
- [ ] The `dim_date` join returns rows
- [ ] **I have written down my actual date range** for use in F02
- [ ] I know which four ideas I skipped, and where to find them

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ The notebook runs 20+ minutes**
Partition pruning may not be applying. Confirm the `puYear`/`puMonth` filter is in the
read chain, and lower `DAYS` to 3.

**❌ `Table or view not found` when F02 looks for the tables**
The notebook wrote to a different lakehouse. `saveAsTable` targets the **default**
attached lakehouse — check the Explorer pane shows `lh_gold` pinned, then re-run.

**❌ Out of memory / executor lost**
Lower `DAYS` to 3. Two million rows is already more than F02 needs.

**❌ Every borough shows `Unknown`**
The taxi-zone CDN was unreachable and the fallback map kicked in — the notebook prints a
warning when this happens. You'll have partial boroughs. Re-run later, or continue and
say so. ⚠️ Note this will weaken A02's RLS demo, which needs real boroughs.

**❌ `fact_trip` is empty**
The source is periodically revised. Try `MONTH = 5` or another 2018 month.

**❌ "Can I just use the Fabric Sample warehouse instead?"**
No. It's a completely different schema (Wide World Importers), so every instruction and
example query in F02 would need rewriting, and `pickup_borough` — which A02 depends on —
doesn't exist.

**❌ "Can someone just send me the finished tables?"**
Harder than it looks, and worth knowing why:

| Approach | Why not |
|----------|---------|
| Delta tables in Git | ~400 MB of binary that silently drifts from the notebooks |
| Fabric **Git integration** | Ships *item definitions* only — notebooks, pipelines, lakehouse metadata. **Lakehouse data never comes through** |
| Fabric **deployment pipelines** | Same limitation, and only between workspaces in one tenant |
| **OneLake shortcut** to a hosted copy | Genuinely works — but needs an organiser-hosted storage account and a SAS token, and gives you **read-only** access, which breaks A02's `CREATE SECURITY POLICY` |

Running one notebook against public data avoids all of it: no binaries, no expiring
tokens, no host tenant, and you keep write access for A02.

### 📞 Support Resources

- 🙋 Flag a coach after **15 minutes** stuck
- 📖 [NYC Taxi dataset](https://learn.microsoft.com/azure/open-datasets/dataset-taxi-yellow)
- 📖 [Create a lakehouse](https://learn.microsoft.com/fabric/data-engineering/create-lakehouse)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Medallion architecture in Fabric](https://learn.microsoft.com/fabric/onelake/onelake-medallion-lakehouse-architecture) — what Track 1 teaches properly
- [Materialized lake views](https://learn.microsoft.com/fabric/data-engineering/materialized-lake-views/tutorial) — how you'd productionise this declaratively
- [OneLake shortcuts](https://learn.microsoft.com/fabric/onelake/onelake-shortcuts) — the option discussed above

### 🔧 Development Tools

- [`notebooks/00_express_gold.py`](notebooks/00_express_gold.py) — the express pipeline

### 🎯 Next Steps

You have a Gold layer. **F02** puts a conversational AI agent on it.

---

## 🎯 Ready for F02 - Fabric Data Agent?

👉 **[Continue to F02 - Fabric Data Agent](../F02%20-%20Fabric%20Data%20Agent/02-challenge.md)**
