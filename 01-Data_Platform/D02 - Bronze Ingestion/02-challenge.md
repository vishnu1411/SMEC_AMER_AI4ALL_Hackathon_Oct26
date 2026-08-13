# 🏆 D02 - Bronze Ingestion Challenge: Raw Data, Untouched

## 📖 Challenge Overview

Pull real NYC taxi data from a public Azure Open Dataset into `lh_bronze` — **without cleaning a single row**.

That constraint is the whole lesson. Bronze is your source of truth and your replay buffer. The moment you "helpfully" fix a value on the way in, you have destroyed the evidence you'll need when a downstream rule turns out to be wrong.

### ⏱️ Estimated Time

**45 minutes**

---

## 🏆 Learning Objectives

By the end of this challenge you will be able to:

- ✅ Read partitioned Parquet from a public blob container with no credentials
- ✅ Apply **partition pruning** so you read 9M rows instead of 1.5B
- ✅ Explain why Bronze forbids cleaning, and what it permits instead
- ✅ Add lineage columns that make "where did this come from?" answerable months later
- ✅ **Profile** raw data quality — and use those counts to justify every rule you write in D03

---

## 🛠️ Prerequisites

### Completed Challenges

- ✅ **D01 - Fabric Configuration** (`lh_bronze` must exist)

### Azure Requirements

- Fabric workspace on F2+ capacity
- `lh_bronze` lakehouse
- No separate Azure Storage account is required. The source is a public,
  Microsoft-managed storage account, and the destination is Fabric OneLake.

### Knowledge Prerequisites

- Can read a PySpark notebook
- Aware of what Parquet and Delta are

---

## 📐 Architecture Overview

### 🏗️ What You're Building

```
   Azure Open Datasets                              🥉 lh_bronze
┌────────────────────────────────┐            ┌──────────────────────────┐
│ wasbs://nyctlc@azureopen...    │            │  bronze_yellow_taxi      │
│   /yellow                      │  partition │                          │
│   ├── puYear=2018/             │  pruning   │  • all source columns    │
│   │   ├── puMonth=1/  ────┐    │───────────▶│  • _ingested_at          │
│   │   ├── puMonth=6/  ────┼────┼─ ONLY this │  • _source               │
│   │   └── ...              │   │            │  • _source_slice         │
│   └── puYear=2019/ ...     │   │            │                          │
│                            │   │            │  ~9M rows, Delta format  │
│   1.5B rows / 50 GB total  │   │            └──────────────────────────┘
└────────────────────────────────┘
```

### 🔄 The Bronze Contract

| ✅ Permitted | ❌ Forbidden |
|-------------|-------------|
| Lineage columns (`_ingested_at`, `_source`) | Renaming columns |
| Selecting a partition subset (with the reason recorded) | Casting types |
| Writing as Delta | Filtering out "bad" rows |
| Profiling and reporting quality | Fixing values |

> 💡 **The one exception we make:** we take a *slice* of partitions, because an F2 is 2 capacity units and the full dataset is 50 GB. That's a capacity decision, not a data decision — so we record it **in the table** via `_source_slice` rather than leaving it a mystery.

---

## 🚀 Challenge Steps

### 1. Create and Attach the Notebook

Create a Fabric notebook and attach it to **`lh_bronze`**.

> ⚠️ **Attachment matters.** `saveAsTable("x")` writes to the *default* lakehouse. Attach the wrong one and your table lands in the wrong layer — and you won't notice until D03 can't find it.

### 2. Read With Partition Pruning

The notebook reads directly from the public NYC TLC dataset in Microsoft's
`azureopendatastorage` Azure Blob Storage account. You do **not** download the files,
copy them into your own storage account, or create a connection with credentials.

**Source storage:**

```
wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow
```

The data is partitioned by `puYear` and `puMonth`.

**Destination storage:** the default attached `lh_bronze` lakehouse in Fabric
OneLake. In Step 4, `saveAsTable("bronze_yellow_taxi")` materialises the selected rows
as a managed Delta table in that lakehouse. The data therefore flows directly from
the public Blob container to OneLake; there is no intermediate participant-owned
storage account.

**The critical step:** filter on those partition columns **in the read**, so Spark only opens the folders you need. Without pruning you will pull 50 GB and stall the capacity.

Start with **one month**: `puYear = 2018`, `puMonth = 6` (~9M rows).

### 3. Add Lineage Columns

Add three, and only three:

| Column | Contents |
|--------|----------|
| `_ingested_at` | Timestamp of this run |
| `_source` | The full source URI |
| `_source_slice` | Exactly which partitions you took, and why |

**Ask yourself:** in three months, someone asks "why does this table have 9 million rows when the source has 1.5 billion?" Can your table answer that on its own?

### 4. Write as Delta

Write `bronze_yellow_taxi` in Delta format.

**Think about:** why Delta rather than Parquet? What do you get that you'd otherwise have to build?

### 5. Profile the Raw Quality

Before touching anything, **count the problems**:

- Rows with a fare ≤ 0
- Rows with zero or negative trip distance
- Rows with zero passengers
- Rows where dropoff is before pickup
- Rows with an implausible total (> $500)

**Screenshot this output.** These counts are the justification for every rule you write in D03, and they make one of the better slides in your final presentation.

---

## 🔐 Security & Governance Considerations

**Lineage is a governance control, not documentation.** The `_source` and `_source_slice` columns are what let an auditor — or you, in three months — reconstruct exactly what was ingested and from where. Without them, "where did this number come from?" is unanswerable at the first hop.

**Public data, real habits.** This dataset is public, so nothing here is sensitive. Build the habit anyway: the same pipeline shape with customer data would need sensitivity labels on the lakehouse and a documented retention policy.

**Reproducibility.** An ingestion you cannot re-run identically is an ingestion you cannot audit. Note that the notebook uses `mode("overwrite")` — deterministic, and safe to re-run.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|------------|---------|
| **Azure Open Datasets** | Public NYC TLC taxi data, no credentials |
| **Fabric OneLake** | Managed destination storage behind `lh_bronze` |
| **Apache Spark (Fabric)** | Distributed read and write |
| **Delta Lake** | ACID table format, time travel, schema enforcement |
| **Parquet** | Source columnar format |

---

## 🏁 Final Deliverable

A `bronze_yellow_taxi` Delta table in `lh_bronze` containing ~9M raw rows plus three lineage columns — and a data quality profile showing the problems you have **not** yet fixed.

---

## 🏁 Final Challenge Checkpoints

- [ ] Notebook created and attached to **`lh_bronze`**
- [ ] Read uses **partition pruning** (`puYear` / `puMonth` filtered in the read)
- [ ] `bronze_yellow_taxi` exists with roughly 9M rows
- [ ] `_ingested_at`, `_source`, `_source_slice` all present and populated
- [ ] Table is **Delta** format
- [ ] Data quality profile executed and **screenshotted**
- [ ] The profile shows real problems (non-positive fares, zero distances)
- [ ] **No** rows were filtered, no columns renamed, no types cast
- [ ] I can explain why Bronze forbids cleaning

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ `InvalidHttpRequest [TooManyRequestsForCapacity]` / HTTP 430**
This is capacity contention, not a Python error. Stop unused or stalled Spark sessions
you own in the **Monitoring hub**, then check **Workspace settings → Data
Engineering/Science → Spark settings → Jobs** for running and queued jobs. Coordinate
with other participants, wait for capacity to become available, and retry. If the
error persists, ask the capacity admin to review capacity utilization, Autoscale
Billing for Spark, or a larger SKU. Reducing the data slice does not help when the job
is rejected before it starts. See [Troubleshoot Fabric permission and capacity
errors](https://learn.microsoft.com/fabric/data-engineering/troubleshoot-permissions-capacity).

**❌ The notebook runs for 20+ minutes / the session dies**
Partition pruning isn't working. The filter must be applied so Spark can prune folders — check you're filtering on `puYear`/`puMonth`, and that you haven't accidentally forced a full scan first (e.g. by calling `.count()` on the unfiltered frame).

**❌ `Path does not exist` / authentication error on the blob**
The container is public and needs no token. Check the URI exactly:
```
wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow
```
A single typo in the account or container name produces a misleading auth error.

**❌ Table was created in the wrong lakehouse**
`saveAsTable` targets the *default* attached lakehouse. In the Explorer pane, confirm `lh_bronze` is the default (pinned). Drop the stray table and re-run.

**❌ `count()` takes forever**
It's a full scan of 9M rows. Expect 30–60 s on F2. If it's minutes, pruning failed.

**❌ Out of memory / executor lost**
Your slice is too big for F2. Reduce to a single month, confirm the chain works, then add months.

**❌ "Should I fix the negative fares here?"**
No. That's D03. Fixing in Bronze destroys your replay buffer. Count them, don't touch them.

### 📞 Support Resources

- 🙋 Flag a coach after **15 minutes** stuck
- 📖 [NYC Taxi dataset reference](https://learn.microsoft.com/azure/open-datasets/dataset-taxi-yellow)
- 📖 [Fabric notebooks](https://learn.microsoft.com/fabric/data-engineering/how-to-use-notebook)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Lakehouse and Delta tables](https://learn.microsoft.com/fabric/data-engineering/lakehouse-and-delta-tables)
- [OneLake shortcuts](https://learn.microsoft.com/fabric/onelake/onelake-shortcuts) — for data already in ADLS/S3, shortcut it into Bronze instead of copying
- [Delta Lake time travel](https://learn.microsoft.com/azure/databricks/delta/history)
- [Azure Open Datasets catalogue](https://learn.microsoft.com/azure/open-datasets/dataset-catalog)

### 🔧 Development Tools

- Reference notebook: [`notebooks/01_bronze_ingest.py`](notebooks/01_bronze_ingest.py)

### 🎯 Next Steps

You have raw, messy, honest data — and a count of exactly how messy. **D03** turns those counts into documented business rules.

---

## 🎯 Ready for D03 - Silver Transformation?

👉 **[Continue to D03 - Silver Transformation](../D03%20-%20Silver%20Transformation/03-challenge.md)**
