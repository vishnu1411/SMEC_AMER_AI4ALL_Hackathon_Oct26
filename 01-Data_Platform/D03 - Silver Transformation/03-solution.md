# 🏆 D03 - Silver Transformation: Solution Walkthrough

## 📖 Objective

Produce `silver_trips` — cleaned, deduplicated, enriched — with a rejection report you can defend in a review.

### ⏱️ Estimated Time

**60 minutes**

---

## 🏆 Learning Objectives

- ✅ Count every quality rule's impact separately
- ✅ Deduplicate deterministically
- ✅ Join reference data to make IDs meaningful
- ✅ Derive measures once, in the right layer

---

## 🧩 Challenge Steps & Outcomes

Full notebook: [`notebooks/02_silver_clean.py`](notebooks/02_silver_clean.py)

> **Yes, this entire sequence builds the Silver layer.** It reads the untouched trip
> data from `lh_bronze`, makes it consistent and trustworthy without changing its
> one-row-per-trip grain, enriches it with taxi-zone context, and writes
> `silver_taxi_zones` and `silver_trips` to `lh_silver` for Gold to consume.

## 1\. Attach Both Lakehouses

### Why This Step

Silver has to read the raw source without overwriting it and write the transformed
result to a different layer. Attaching both lakehouses establishes that boundary:
`lh_bronze` is the read source, while default lakehouse `lh_silver` is the write
destination.

1. New notebook `02_silver_clean`
2. Explorer → **Add lakehouse** → `lh_silver` (make it **default**)
3. Explorer → **Add lakehouse** → `lh_bronze` (second, for reading)

![Silver notebook with lh_silver set as default and lh_bronze attached](reference-pictures/attach_lh_picture.png)

Now `spark.table("lh_bronze.dbo.bronze_yellow_taxi")` reads from the `dbo` schema in
Bronze while `saveAsTable(...)` writes to the `dbo` schema in default lakehouse
`lh_silver`.

### Add and Run the Notebook Code

After both lakehouses are attached:

1. Open [`notebooks/02_silver_clean.py`](notebooks/02_silver_clean.py).
2. Copy the complete Python code into a PySpark cell in the Fabric notebook.
3. Select **Run all**.
4. Keep the notebook open while it runs. The code executes the remaining sections in
    order: load the zone lookup, cast and rename columns, apply quality rules,
    deduplicate, enrich, write `silver_trips`, and verify the result.

> **Section 2, "Load the Taxi Zone Lookup," is the first processing stage inside the
> notebook code.** It is not a separate Fabric setup action and it does not require a
> manual file upload. The code downloads the public NYC TLC CSV from `ZONE_CSV`, turns
> it into a Spark DataFrame, and writes `silver_taxi_zones` to the default
> `lh_silver` lakehouse. If the public URL is unavailable, the fallback data keeps the
> notebook runnable and prints a warning.

---

## 2\. Load the Taxi Zone Lookup

### Why This Step

Bronze contains numeric pickup and drop-off location IDs. The lookup converts those
opaque IDs into borough and zone names that people can understand, enables geographic
analysis, and supplies the borough field used by the later row-level security demo.

```python
ZONE_CSV = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"

try:
    import pandas as pd
    zones_pd = pd.read_csv(ZONE_CSV)
    zones_pd.columns = [c.strip().lower() for c in zones_pd.columns]
    zones = spark.createDataFrame(zones_pd).select(
        F.col("locationid").cast("int").alias("location_id"),
        F.initcap(F.trim("borough")).alias("borough"),
        F.trim("zone").alias("zone"),
        F.trim("service_zone").alias("service_zone"),
    )
except Exception as e:
    print(f"! could not fetch zone lookup ({type(e).__name__}: {e})")
    print("  falling back to a minimal borough map.")
    zones = spark.createDataFrame(fallback, ["location_id", "borough", "zone", "service_zone"])
```

### 💡 Why the Fallback Matters

It's a third-party CDN with no SLA to you. Three behaviours are possible when it fails:

| Behaviour | Verdict |
|-----------|---------|
| Crash | Annoying, but honest |
| Silently produce nulls | **Dangerous** — you ship a broken dimension and never know |
| Degrade loudly with a partial map | ✅ Correct |

The third keeps you moving *and* tells you the data is partial. Silent degradation is the failure mode to design against.

### 🔐 Why Borough Matters Later

In **A02**, row-level security filters on `pickup_borough`:

> *"The Manhattan analyst and the Brooklyn analyst ask the same question and get different numbers."*

That demo is only possible because of this join. Without it you'd have integer location IDs and no believable ownership boundary.

---

## 3\. Cast and Rename

### Why This Step

Bronze preserves the source schema exactly, including inconsistent names and types.
Silver creates one predictable technical contract so filters, joins, calculations,
and downstream notebooks do not each interpret the same source columns differently.

```python
typed = bronze.select(
    F.col("vendorID").cast("string").alias("vendor_id"),
    F.col("tpepPickupDateTime").cast("timestamp").alias("pickup_datetime"),
    F.col("tpepDropoffDateTime").cast("timestamp").alias("dropoff_datetime"),
    F.col("passengerCount").cast("int").alias("passenger_count"),
    F.col("tripDistance").cast("double").alias("trip_distance_miles"),
    F.col("puLocationId").cast("int").alias("pickup_location_id"),
    # ... see the notebook for the full list
)
```

### 💡 Naming Discipline by Layer

| Layer | Style | Example |
|-------|-------|---------|
| 🥉 Bronze | Source's names, untouched | `tpepPickupDateTime` |
| 🥈 Silver | Consistent technical | `pickup_datetime` |
| 🥇 Gold | Business language | `pickup_borough` |

Note `trip_distance_miles` — **units in the name**. A column called `distance` invites someone to assume kilometres. This costs nothing now and prevents a real bug later.

---

## 4\. Counted Quality Rules

### Why This Step

Invalid trips would distort fares, distances, durations, and passenger metrics in
Gold. Counting each rule before removing rows makes every exclusion measurable and
reviewable instead of hiding data loss inside one large filter.

The pattern that makes this defensible:

```python
rules = {
    "null_key_timestamps":       F.col("pickup_datetime").isNull() | F.col("dropoff_datetime").isNull(),
    "dropoff_before_pickup":     F.col("dropoff_datetime") <= F.col("pickup_datetime"),
    "trip_over_24h":             F.unix_timestamp("dropoff_datetime") - F.unix_timestamp("pickup_datetime") > 86400,
    "non_positive_fare":         F.col("fare_amount") <= 0,
    "non_positive_total":        F.col("total_amount") <= 0,
    "implausible_total":         F.col("total_amount") > 1000,
    "zero_or_negative_distance": F.col("trip_distance_miles") <= 0,
    "implausible_distance":      F.col("trip_distance_miles") > 200,
    "bad_passenger_count":       (F.col("passenger_count") < 1) | (F.col("passenger_count") > 9),
}

rejected = None
for name, condition in rules.items():
    n = typed.filter(condition).count()
    print(f"  {name:<28} {n:>9,}  ({100 * n / start_count:.2f}%)")
    rejected = condition if rejected is None else (rejected | condition)

clean = typed.filter(~rejected)
```

### 💡 Why a Dict Rather Than One Big `filter()`

The obvious version:

```python
clean = typed.filter(
    (F.col("fare_amount") > 0) & (F.col("trip_distance_miles") > 0) & ...
)
```

is shorter, faster, and **worthless in a review**. You know 3.1% went; you cannot say what.

The dict form costs a full pass per rule (slow, but fine at this scale) and buys you:

```
--- data quality rejections ---
  null_key_timestamps                    0  (0.00%)
  dropoff_before_pickup              1,204  (0.01%)
  trip_over_24h                         87  (0.00%)
  non_positive_fare                 62,341  (0.68%)
  non_positive_total                62,410  (0.68%)
  implausible_total                     89  (0.00%)
  zero_or_negative_distance        104,882  (1.15%)
  implausible_distance                 312  (0.00%)
  bad_passenger_count               41,507  (0.45%)

  rows after rules: 8,952,104  (removed 271,959)
```

📸 **Screenshot this.** It is the single most defensible artifact you produce today.

> 💡 Note the rules **overlap** — a trip with a negative fare usually has a negative total. That's why the individual counts sum to more than the total removed. Worth understanding before someone asks.

> ⚡ **Production note:** compute all nine counts in a single `agg()` pass instead of nine `count()` calls. We do it the slow way here because the per-rule output is the teaching point.

---

## 5\. Deterministic Deduplication

### Why This Step

Duplicate source records would double-count trips and revenue. Deterministic ordering
ensures that rerunning the notebook keeps the same record every time, so downstream
results remain reproducible.

```python
from pyspark.sql.window import Window

dedup_key = ["vendor_id", "pickup_datetime", "dropoff_datetime",
             "pickup_location_id", "dropoff_location_id", "total_amount"]

w = Window.partitionBy(*dedup_key).orderBy(F.col("_ingested_at").asc())

deduped = (
    clean.withColumn("_rn", F.row_number().over(w))
         .filter(F.col("_rn") == 1)
         .drop("_rn")
)
```

### 💡 The `orderBy` Is Not Optional

`dropDuplicates()` would be shorter — and **non-deterministic**. Spark keeps whichever row it encounters first, which varies with partitioning and parallelism.

Consequence: run the pipeline twice, get two different Silver tables. Every number downstream shifts slightly. Now imagine explaining that to an auditor who ran your report twice.

Ordering by `_ingested_at` makes it reproducible. **Reproducibility is an audit property, not a nicety.**

---

## 6\. Enrichment

### Why This Step

Enrichment turns cleaned technical rows into reusable analytical data while retaining
one row per trip. Decoding payment codes, deriving shared measures, and adding zone
attributes here gives every Gold model and AI consumer the same definitions.

### Decode Codes to Labels

```python
payment_map = F.create_map([F.lit(x) for kv in {
    "1": "Credit card", "2": "Cash", "3": "No charge",
    "4": "Dispute", "5": "Unknown", "6": "Voided trip",
    "CRD": "Credit card", "CSH": "Cash", ...
}.items() for x in kv])
```

Note both numeric **and** alphabetic codes — the source changed encoding over the years, and both appear. Handling both is why you look at your data before writing the mapping.

### Derive Measures

```python
.withColumn("trip_duration_minutes",
            F.round((F.unix_timestamp("dropoff_datetime") - F.unix_timestamp("pickup_datetime")) / 60.0, 2))
.withColumn("tip_percentage",
            F.when(F.col("fare_amount") > 0,
                   F.round(100 * F.col("tip_amount") / F.col("fare_amount"), 2)).otherwise(F.lit(0.0)))
```

### 💡 Derive Once, Here

If `tip_percentage` lives in Silver, **every** consumer gets the same definition — including the AI agent in F02.

If instead each query computes it, you get three answers to "what's the average tip?" depending on whether the denominator was `fare_amount` or `total_amount`. The agent will pick one at random, and it will look like an AI problem. **It's a modelling problem.**

### Join Zones With Broadcast

```python
.join(F.broadcast(pu), "pickup_location_id", "left")
.withColumn("pickup_borough", F.coalesce("pickup_borough", F.lit("Unknown")))
```

`broadcast` ships the 265-row dimension to every executor rather than shuffling 9M rows. The `coalesce` makes unmatched IDs explicitly `Unknown` rather than `null` — visible, not silent.

---

## ✅ Verification

### Why This Step

A successful Spark run proves only that the code completed. Verification checks that
the Silver tables were written, row retention is plausible, and the borough
distribution reflects real NYC taxi patterns before Gold is built on top of them.

```python
result = spark.table("silver_trips")
print(f"bronze -> silver: {start_count:,} -> {result.count():,}")

display(result.groupBy("pickup_borough").agg(
    F.count("*").alias("trips"),
    F.round(F.avg("total_amount"), 2).alias("avg_total"),
).orderBy(F.desc("trips")))
```

### Expected Outcome

```
bronze -> silver : 9,224,063 -> 8,946,772  (97.0% retained)
```

| pickup_borough | trips | avg_total |
|---|---|---|
| Manhattan | 7,821,044 | 15.12 |
| Queens | 812,336 | 42.87 |
| Brooklyn | 241,908 | 22.41 |
| Unknown | 41,220 | 18.03 |
| Bronx | 21,559 | 27.66 |
| Staten Island | 705 | 41.20 |

![Final Silver trips grouped by pickup borough](reference-pictures/final_table_output.png)

**Sanity-check the shape, not just the run.** Manhattan dominates ✅. Queens has a high average because of JFK/LaGuardia airport runs ✅. If Staten Island had 3M trips, something is wrong with your join.

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ `TABLE_OR_VIEW_NOT_FOUND: lh_bronze.bronze_yellow_taxi`**
This two-part name is interpreted as `schema.table` in the default lakehouse. Because
the workshop lakehouses have schemas enabled, use the three-part name:

```python
BRONZE_TABLE = "lh_bronze.dbo.bronze_yellow_taxi"
```

Keep `lh_silver` as the default and attach `lh_bronze` as the second lakehouse. In
Explorer, expand **lh_bronze → Tables → dbo** and confirm `bronze_yellow_taxi` exists.
If it is missing, D02 did not complete its write; rerun D02 before retrying D03. See
[Lakehouse schemas](https://learn.microsoft.com/fabric/data-engineering/lakehouse-schemas).

**❌ Zone CSV fetch fails**
Expected occasionally. The fallback runs and prints a warning. Mention the limitation rather than hiding it.

**❌ Retention is 60%**
A threshold is too tight. The per-rule counts tell you which — that's the payoff for counting individually.

**❌ All boroughs `Unknown`**
Join type mismatch. `location_id` must be `int` on both sides; a string/int join silently matches nothing.

**❌ Dedupe drops millions**
Key too loose. It needs all six columns. Two different trips genuinely can share a pickup timestamp.

**❌ Negative `trip_duration_minutes`**
Some rows escaped `dropoff_before_pickup` — check the rule uses `<=` not `<`.

**⚠️ Diagnostics shows data skew or recommends `spark.advise.divisionExprConvertRule.enable`**
These are advisory messages, not notebook failures. If the notebook completes and
`silver_trips` passes verification, the Silver output is valid.

- **Data skew** means some Spark tasks processed more data than the average task. Mild
    skew is expected because NYC trips are unevenly distributed across locations and
    times. Take action only when stages become unusually slow, individual tasks are much
    larger than the mean, or jobs repeatedly fail. At this workshop scale, a reported
    skewness around `1.5` with task sizes measured in a few megabytes needs no change.
- **Division expression recommendation** identifies this average-speed calculation as
    two floating-point divisions:

    ```python
    F.col("trip_distance_miles") / (F.col("trip_duration_minutes") / 60.0)
    ```

    The mathematically equivalent form below reduces rounding-error propagation and
    removes the recommendation:

    ```python
    F.col("trip_distance_miles") * 60.0 / F.col("trip_duration_minutes")
    ```

    Because the result is rounded to two decimal places, the practical difference is
    normally negligible. You don't need to enable the Spark configuration globally for
    this challenge.

**❌ Very slow**
Nine `count()` calls = nine full passes. Fine here. In production, one `agg()`.

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
- 📖 [Broadcast joins](https://spark.apache.org/docs/latest/sql-performance-tuning.html)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Materialized lake views](https://learn.microsoft.com/fabric/data-engineering/materialized-lake-views/tutorial) — declarative transformations with built-in quality constraints
- [Delta MERGE](https://learn.microsoft.com/azure/databricks/delta/merge) — incremental instead of overwrite
- [Liquid clustering](https://learn.microsoft.com/azure/databricks/delta/clustering) — recommended over partitioning for Silver/Gold

### 🔧 Development Tools

- Reference notebook: [`notebooks/02_silver_clean.py`](notebooks/02_silver_clean.py)

### 🎯 Next Steps

Silver is clean but technical. **D04** restructures it into a star schema with business names — the single biggest lever on whether your AI agent writes correct SQL.

---

## 🎯 Ready for D04 - Gold Star Schema?

👉 **[Continue to D04 - Gold Star Schema](../D04%20-%20Gold%20Star%20Schema/04-challenge.md)**
