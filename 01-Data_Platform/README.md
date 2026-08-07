# 🗓️ Track 1: Data Platform

Build a medallion architecture in Microsoft Fabric — from a raw public blob to a
dimensional model an AI agent can query correctly.

## 📚 Challenges

| # | Challenge | Time | You Build |
|---|-----------|------|-----------|
| **D01** | [Fabric Configuration](D01%20-%20Fabric%20Configuration/01-challenge.md) | 45 min | Workspace + three lakehouses |
| **D02** | [Bronze Ingestion](D02%20-%20Bronze%20Ingestion/02-challenge.md) | 45 min | `bronze_yellow_taxi` + lineage |
| **D03** | [Silver Transformation](D03%20-%20Silver%20Transformation/03-challenge.md) | 60 min | `silver_trips` — cleaned, deduped, enriched |
| **D04** | [Gold Star Schema](D04%20-%20Gold%20Star%20Schema/04-challenge.md) | 60 min | `fact_trip` + four dimensions |

**Total: ~3.5 hours**

---

## 🔄 The Layer Contract

The rules are what make this architecture worth having. Without them you've just made
three copies of your data.

| Layer | Rule | ✅ Allowed | ❌ Forbidden |
|-------|------|-----------|-------------|
| 🥉 **Bronze** | Store it exactly as it arrives | Lineage columns only | Cleaning, renaming, filtering |
| 🥈 **Silver** | Fix, standardise, dedupe, enrich | Casts, quality rules, joins | Changing the grain, aggregating |
| 🥇 **Gold** | Model it for consumption | Restructuring, denormalising | Anything not driven by a consumer need |

### 💡 Why Bronze Forbids Cleaning

Bronze is your **replay buffer**. When you discover in three weeks that a Silver rule
was wrong, you re-run from Bronze. If Bronze was already cleaned, the evidence is gone
and you're re-ingesting 50 GB from the source.

---

## 📊 The Data

**NYC TLC Yellow Taxi** via [Azure Open Datasets](https://learn.microsoft.com/azure/open-datasets/dataset-taxi-yellow) — public, no credentials.

```
wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow
```

Chosen deliberately:

- **Genuinely big** — 1.5B rows / 50 GB, so partition pruning matters and the layers earn their keep
- **Genuinely dirty** — negative fares, zero-distance trips, dropoffs before pickups, timestamps in 2084. Silver has real work to do
- **Has a natural ownership dimension** — borough, which makes the row-level security demo in A02 believable

> ⚡ **Start with one month** (`YEARS=[2018]`, `MONTHS=[6]` ≈ 9M rows). An F2 is 2 capacity
> units, not a cluster. Add months once the whole chain runs clean.

---

## 🎯 The Decision That Matters Most

**D04** contains the single most consequential choice of the day:

> A Fabric data agent generates SQL from your table and column **names**. The schema you
> point it at is, quite literally, its prompt.

| Option | NL2SQL accuracy | Question flexibility | |
|--------|-----------------|---------------------|---|
| Silver | ⚠️ `rate_code_id` means nothing to a model | ✅ Full grain | ❌ |
| Gold, pre-aggregated | ✅ Good names | ❌ You pre-decided the questions | ❌ |
| **Gold, star schema, full grain** | ✅ Business names | ✅ Anything | **✅** |

Pre-aggregation is the tempting mistake — it's exactly right for a dashboard, because a
dashboard has fixed questions. An agent doesn't.

---

## 🔐 Governance Built Into the Pipeline

| Control | Where | Why |
|---------|-------|-----|
| **Lineage** | D02 — `_source`, `_source_slice` | "Why does this table have 9M rows?" stays answerable |
| **Counted rejections** | D03 — nine rules, each counted | "We dropped 3.1%, here's the breakdown" is defensible; "we cleaned it" is not |
| **Deterministic dedupe** | D03 — ordered window | A non-reproducible pipeline makes every audit finding unreproducible |
| **The RLS hook** | D04 — `pickup_borough` on the fact | A02's security policy filters on it |
| **Least privilege** | D04 — agent reads Gold only | Limits prompt-injection blast radius to curated data |

---

## 🎯 Next

👉 **[Start with D01 - Fabric Configuration](D01%20-%20Fabric%20Configuration/01-challenge.md)**

Once Gold is built, continue to **[Track 2: Data Agent](../02-Data_Agent/README.md)**.

> ⚡ **Short on time?** [F01 — Express Setup](../02-Data_Agent/F01%20-%20Express%20Setup/01-challenge.md)
> produces this track's output — the same Gold star schema — with one notebook in ~15
> minutes. You'll skip the reasoning, which is most of the value here, but you'll be
> unblocked for F02.
