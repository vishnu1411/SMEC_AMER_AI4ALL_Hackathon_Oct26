# 🏆 D02 - Bronze Ingestion: Solution Walkthrough

## 📖 Objective

Land ~9M rows of raw NYC taxi data in `lh_bronze` with full lineage — and deliberately leave every data quality problem intact.

### ⏱️ Estimated Time

**45 minutes**

---

## 🏆 Learning Objectives

- ✅ Read partitioned public Parquet with partition pruning
- ✅ Add lineage columns that survive the question "where did this come from?"
- ✅ Profile raw quality to justify D03's rules
- ✅ Explain the Bronze contract

---

## 🧩 Challenge Steps & Outcomes

## 1\. Create and Attach the Notebook

### Steps

1. Workspace → **+ New item** → **Notebook**
2. Rename it `01_bronze_ingest`
3. In the **Explorer** pane, select **Add data items → From OneLake catalog**.
4. In the OneLake catalog, select the **lakehouse** entry named `lh_bronze`, then
    select **Connect**. If duplicate names appear, use the item-type icon and
    **Location** column to choose the lakehouse in your workshop workspace.
5. Confirm `lh_bronze` appears under **Data items** as the default lakehouse (it will
    be pinned/bold).

![Open Add data items and select From OneLake catalog](reference-pictures/bronze-notebook-add-data-items.png)

![Select the Bronze lakehouse in the OneLake catalog](reference-pictures/onelake-catalog-select-bronze.png)

### ⚠️ Why Attachment Matters

`saveAsTable("bronze_yellow_taxi")` writes to the **default attached lakehouse**. Attach the wrong one — or attach two and not check which is default — and your table lands in the wrong layer. You won't notice until D03 fails to find it.

---

## 2\. Read With Partition Pruning

### Where the Data Comes From and Where It Is Stored

No participant-owned Azure Storage account is required for this challenge.

| Role | Storage location | Who manages it |
|------|------------------|----------------|
| Source | Azure Blob account `azureopendatastorage`, container `nyctlc`, path `yellow` | Microsoft; public read access, no credentials |
| Destination | Managed Delta table `bronze_yellow_taxi` in the attached `lh_bronze` lakehouse | Fabric OneLake in your workspace |

The notebook reads the Parquet files directly from the public Blob URI with
`spark.read.parquet(WASBS)`. Later, `saveAsTable("bronze_yellow_taxi")` writes the
selected rows to the default attached lakehouse. There is no local download, upload,
or intermediate storage account:

```text
Microsoft public Azure Blob Storage → Fabric Spark → lh_bronze in OneLake
```

The full notebook is in [`notebooks/01_bronze_ingest.py`](notebooks/01_bronze_ingest.py). The critical section:

```python
from pyspark.sql import functions as F

YEARS  = [2018]
MONTHS = [6]          # one month ≈ 9M rows

WASBS = "wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow"

df = spark.read.parquet(WASBS).filter(
    F.col("puYear").isin(YEARS) & F.col("puMonth").isin(MONTHS)
)
```

### 💡 Why This One Line Decides Everything

The dataset is physically laid out as:

```
/yellow/puYear=2009/puMonth=1/*.parquet
/yellow/puYear=2009/puMonth=2/*.parquet
...
/yellow/puYear=2025/puMonth=12/*.parquet
```

Because `puYear` and `puMonth` are **partition columns**, filtering on them lets Spark skip entire folders without opening them. You read ~200 MB instead of 50 GB.

**Get this wrong and the symptom is not an error — it's a notebook that runs for 40 minutes and then dies.** That's why it's the first thing to check when things are slow.

### Expected Outcome

```
source: wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow
slice : years=[2018] months=[6]
```

---

## 3\. Add Lineage Columns

```python
bronze = (
    df.withColumn("_ingested_at", F.current_timestamp())
      .withColumn("_source", F.lit(WASBS))
      .withColumn("_source_slice", F.lit(f"puYear in {YEARS}, puMonth in {MONTHS}"))
)
```

### 💡 Why These Three, and Only These Three

Bronze forbids transformation — but it must answer basic provenance questions. These three do it:

| Column | Answers |
|--------|---------|
| `_ingested_at` | *When was this pulled?* → is it stale? |
| `_source` | *Where did it come from?* → can I re-pull it? |
| `_source_slice` | *Why is this only 9M rows?* → what did we deliberately exclude? |

That third one is the one people skip, and it's the one that matters most. Six weeks from now, "why does this table have 9 million rows when the source has 1.5 billion?" is a genuinely alarming question — unless the table answers it itself.

---

## 4\. Write as Delta

```python
(
    bronze.write
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .format("delta")
    .saveAsTable("bronze_yellow_taxi")
)
```

### 💡 Why Delta Rather Than Parquet

| Capability | Parquet | Delta |
|------------|---------|-------|
| Columnar, compressed | ✅ | ✅ |
| ACID transactions | ❌ | ✅ |
| Time travel | ❌ | ✅ |
| Schema enforcement | ❌ | ✅ |
| Audit history | ❌ | ✅ |

The last two are governance features. Delta is Fabric's default for a reason — and `overwrite` mode makes the run **deterministic and re-runnable**, which is itself an audit property.

### Expected Outcome

```
rows written : 9,224,063
columns      : 22
```

(Your exact count will vary slightly — the source is periodically revised.)

---

## 5\. Profile the Raw Quality

```python
result = spark.table("bronze_yellow_taxi")

display(
    result.select(
        F.count("*").alias("total_rows"),
        F.sum(F.when(F.col("fareAmount") <= 0, 1).otherwise(0)).alias("non_positive_fare"),
        F.sum(F.when(F.col("tripDistance") <= 0, 1).otherwise(0)).alias("zero_distance"),
        F.sum(F.when(F.col("passengerCount") == 0, 1).otherwise(0)).alias("zero_passengers"),
        F.sum(F.when(F.col("tpepDropoffDateTime") < F.col("tpepPickupDateTime"), 1).otherwise(0)).alias("dropoff_before_pickup"),
        F.sum(F.when(F.col("totalAmount") > 500, 1).otherwise(0)).alias("implausible_total"),
    )
)
```

### Expected Outcome (approximate)

| total_rows | non_positive_fare | zero_distance | zero_passengers | dropoff_before_pickup | implausible_total |
|---|---|---|---|---|---|
| 9,224,063 | 62,341 | 104,882 | 41,507 | 1,204 | 89 |

### 📸 Screenshot This

![Bronze ingestion notebook output and table preview](reference-pictures/nb_post_run_screenshot01.png)

![Bronze ingestion raw data quality profile](reference-pictures/nb_post_run_screenshot02.png)

These numbers are:

1. **The justification for D03.** Every rule you write there maps to a number here.
2. **A good slide.** "The raw data contains 104,882 trips of zero distance that still charged a fare" is concrete and memorable.
3. **Evidence you profiled before you cleaned** — which is the professional habit, and the thing juniors skip.

### 💡 What These Numbers Actually Mean

Not all bad data is a bug:

- **Zero distance with a fare** — often a genuine cancelled pickup, or a meter fault
- **Dropoff before pickup** — clock drift between the meter and the vendor system
- **Zero passengers** — driver didn't enter a count; the trip may be perfectly real

> This is why you **count** rather than delete silently. In D03 you'll decide which are excludable and be able to say what you excluded and why. "We removed bad data" is not a defensible statement. "We removed 1.15% of rows, of which the largest group was zero-distance trips" is.

---

## ✅ Verification

```python
# structure
spark.table("bronze_yellow_taxi").printSchema()

# lineage populated
display(spark.sql("""
    SELECT DISTINCT _source, _source_slice, _ingested_at
    FROM bronze_yellow_taxi
"""))

# sanity: date range matches the slice you took
display(spark.sql("""
    SELECT MIN(tpepPickupDateTime) AS earliest,
           MAX(tpepPickupDateTime) AS latest,
           COUNT(*) AS rows
    FROM bronze_yellow_taxi
"""))
```

Expect `earliest`/`latest` to fall in June 2018 — with a handful of absurd outliers (the source genuinely contains dates like 2084). **Leave them.** D03 handles it.

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ `InvalidHttpRequest [TooManyRequestsForCapacity]` / HTTP 430**
This is a Fabric Spark capacity error, not a Python error. The capacity has no Spark
compute available for a new job, usually because other notebooks, jobs, or stalled
Spark sessions are still active.

1. Stop this notebook's Spark session if it is still running.
2. Open the **Monitoring hub**, find active or stalled Spark jobs on the capacity, and
    stop jobs you own that are no longer needed. Do not cancel another participant's
    job without coordinating with them.
3. Open **Workspace settings → Data Engineering/Science → Spark settings → Jobs** to
    review running and queued jobs, CU usage, and concurrency pressure.
4. Close unused notebooks and wait for their Spark sessions to end, then rerun D02.
5. If HTTP 430 keeps returning, stagger team runs or ask the capacity admin to review
    the Fabric Capacity Metrics app, enable Autoscale Billing for Spark, or temporarily
    scale to a larger SKU.

Changing `YEARS` or `MONTHS` does not fix a 430 that occurs before the Spark job starts;
first release capacity. Reduce the slice only if the job starts and later runs out of
memory. See [Troubleshoot Fabric permission and capacity errors](https://learn.microsoft.com/fabric/data-engineering/troubleshoot-permissions-capacity).

**❌ Notebook runs 20+ minutes or the session dies**
Partition pruning failed. Verify the filter is on `puYear`/`puMonth` inside the read chain, and that you haven't triggered a full scan first (e.g. `spark.read.parquet(WASBS).count()`).

**❌ `AnalysisException: Path does not exist`**
Check the URI character by character:
```
wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow
```
A wrong account or container name surfaces as a path/auth error, not a helpful one.

**❌ Table landed in the wrong lakehouse**
`saveAsTable` uses the default attached lakehouse. Check the Explorer pane, drop the stray table, re-run.

**❌ `Py4JJavaError ... OutOfMemoryError`**
The slice is too large for F2. Use one month. Once the full D02→D04 chain works, add months.

**❌ Row count is very different from ~9M**
Expected — the source is periodically revised, and different months vary. Anything from 8–10M for a single 2018 month is normal.

**❌ "There are dates in 2084 in this data"**
Correct, and genuine. The source contains corrupt timestamps. That's exactly the kind of thing Bronze preserves and Silver filters.

### 📞 Support Resources

- 🙋 Flag a coach after **15 minutes**
- 📖 [NYC Taxi dataset](https://learn.microsoft.com/azure/open-datasets/dataset-taxi-yellow)
- 📖 [Spark in Fabric](https://learn.microsoft.com/fabric/data-engineering/spark-compute)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Delta Lake time travel](https://learn.microsoft.com/azure/databricks/delta/history) — query Bronze as it was last week
- [OneLake shortcuts](https://learn.microsoft.com/fabric/onelake/onelake-shortcuts) — for data already in ADLS/S3, shortcut instead of copying
- [Table maintenance and V-Order](https://learn.microsoft.com/fabric/fundamentals/table-maintenance-optimization)

### 🔧 Development Tools

- Reference notebook: [`notebooks/01_bronze_ingest.py`](notebooks/01_bronze_ingest.py)

### 🎯 Next Steps

**D03** turns your quality profile into nine documented, **counted** business rules — and joins the taxi zone lookup that makes the row-level security demo possible in A02.

---

## 🎯 Ready for D03 - Silver Transformation?

👉 **[Continue to D03 - Silver Transformation](../D03%20-%20Silver%20Transformation/03-challenge.md)**
