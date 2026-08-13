# 🏆 D03 - Silver Transformation Challenge: Cleaning You Can Defend

## 📖 Challenge Overview

Turn raw Bronze into a clean, conformed, deduplicated Silver layer — where **every row you drop is counted and justified**.

The difference between a professional pipeline and a student one isn't the transformations. It's whether you can answer "what did you throw away, and why?"

> ❌ *"We cleaned the data."*
> ✅ *"We removed 3.1% of rows. The largest group was 104,882 zero-distance trips (1.15%), then 62,341 non-positive fares (0.68%)."*

You also join the **taxi zone lookup** here — which is what turns `puLocationId = 237` into `Manhattan / Upper East Side S`, and what makes the row-level security demo in A02 possible at all.

### ⏱️ Estimated Time

**60 minutes**

---

## 🏆 Learning Objectives

- ✅ Cast and rename a raw schema into consistent, readable form
- ✅ Express data quality rules so that **each one's impact is counted**
- ✅ Deduplicate **deterministically**, so reruns are reproducible
- ✅ Enrich with reference data (codes → labels, IDs → boroughs)
- ✅ Derive measures once, in the right layer, rather than in every query

---

## 🛠️ Prerequisites

### Completed Challenges

- ✅ **D01** — `lh_silver` exists
- ✅ **D02** — `bronze_yellow_taxi` populated

### Knowledge Prerequisites

- PySpark DataFrame operations
- Window functions (for dedupe) — the solution explains it

---

## 📐 Architecture Overview

### 🏗️ What You're Building

```
🥉 lh_bronze                     🥈 lh_silver
┌────────────────────┐          ┌──────────────────────────────────┐
│ bronze_yellow_taxi │          │  silver_trips                    │
│                    │  ┌──────▶│                                  │
│ tpepPickupDateTime │  │       │  pickup_datetime      (typed)    │
│ puLocationId       │  │       │  pickup_borough       (joined)   │
│ paymentType = "2"  │  │       │  payment_type = "Cash" (decoded) │
│ fareAmount = -5.0  │  │       │  trip_duration_minutes (derived) │
│ (9.2M raw rows)    │  │       │  tip_percentage        (derived) │
└────────────────────┘  │       │                                  │
                        │       │  ~8.9M clean rows                │
   NYC TLC zone lookup  │       └──────────────────────────────────┘
┌────────────────────┐  │
│ LocationID→Borough │──┘       ┌──────────────────────────────────┐
│ 265 zones          │─────────▶│  silver_taxi_zones               │
└────────────────────┘          └──────────────────────────────────┘
```

### 🔄 The Silver Contract

| ✅ Permitted | ❌ Forbidden |
|-------------|-------------|
| Type casting, renaming | Changing the grain (still one row per trip) |
| Quality filtering (**counted**) | Business aggregation |
| Deduplication | Dropping columns someone might need |
| Joining reference data | Renaming to business-speak (that's Gold) |
| Deriving row-level measures | Pre-computing summaries |

---

## 🚀 Challenge Steps

### 1. Attach Both Lakehouses

1. Create a Fabric notebook named `02_silver_clean`.
2. Attach `lh_silver` and make it the default lakehouse.
3. Attach `lh_bronze` as the second lakehouse for reading.
4. Add the remaining Silver transformation code to the notebook.
5. Select **Run all** after the code is present. Do not run the empty notebook merely
  because the lakehouses are attached.

The notebook reads `lh_bronze.dbo.bronze_yellow_taxi` from Bronze and writes
`silver_taxi_zones` and `silver_trips` to the default `lh_silver` lakehouse.

### 2. Load the Taxi Zone Lookup

The trips reference `puLocationId` / `doLocationId` — integers from 1 to 265. On their own they're useless: nobody asks "what was revenue from zone 237?"

Load the NYC TLC zone lookup, which maps `LocationID → Borough, Zone, service_zone`:

```
https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv
```

Persist it as `silver_taxi_zones`.

> 💡 **Build a fallback.** It's a third-party CDN. If it's unreachable your pipeline should degrade loudly — not crash, and not silently produce nulls.

> 🔐 **The borough column is the hook for A02's row-level security.** "You only see trips in your borough" is only possible because you did this join here.

### 3. Cast and Rename

Convert the raw schema to consistent `snake_case` with correct types:

| Raw | Silver |
|-----|--------|
| `tpepPickupDateTime` | `pickup_datetime` (timestamp) |
| `puLocationId` | `pickup_location_id` (int) |
| `fareAmount` | `fare_amount` (double) |
| `paymentType` | `payment_type_raw` (string, decoded later) |

**Don't jump to business names yet.** `pickup_location_id` is right for Silver; `pickup_borough` is a Gold concern.

### 4. Counted Quality Rules

Implement **at least these nine**, and **count each one's impact separately**:

| Rule | Removes |
|------|---------|
| `null_key_timestamps` | Missing pickup or dropoff time |
| `dropoff_before_pickup` | Clock drift / corrupt records |
| `trip_over_24h` | Meter left running |
| `non_positive_fare` | Fare ≤ 0 |
| `non_positive_total` | Total ≤ 0 |
| `implausible_total` | Total > $1000 |
| `zero_or_negative_distance` | Distance ≤ 0 |
| `implausible_distance` | Distance > 200 miles |
| `bad_passenger_count` | < 1 or > 9 passengers |

**The output you want:**

```
--- data quality rejections ---
  null_key_timestamps                    0  (0.00%)
  dropoff_before_pickup              1,204  (0.01%)
  non_positive_fare                 62,341  (0.68%)
  zero_or_negative_distance        104,882  (1.15%)
  ...
```

📸 **Screenshot it.** This is your defensibility artifact.

### 5. Deterministic Deduplication

Duplicates exist (vendor retries, double submissions). Deduplicate on the natural key:

```
vendor_id + pickup_datetime + dropoff_datetime
         + pickup_location_id + dropoff_location_id + total_amount
```

> ⚠️ **Order your window deterministically** (e.g. by `_ingested_at`). If two reruns keep *different* rows, your pipeline is non-reproducible — and a non-reproducible pipeline makes every audit finding unreproducible too.

### 6. Enrichment

- **Decode** `payment_type` (`"2"` / `"CSH"` → `Cash`) and `rate_code` (`2` → `JFK`)
- **Derive** `trip_duration_minutes`, `tip_percentage`, `average_speed_mph`, `pickup_date`, `pickup_hour`
- **Join** the zone lookup for `pickup_borough`, `pickup_zone`, `dropoff_borough`, `dropoff_zone`

> 💡 **Derive once, here.** If `tip_percentage` is computed in Silver, every downstream consumer — including the AI agent — gets the same definition. If each query recomputes it, you get three different answers to the same question.

## ✅ Verification

Write `silver_trips` as Delta, then confirm:

- Retention is **95–98%** (much lower means a rule is too aggressive)
- Boroughs are populated, not all `Unknown`
- Derived columns look sane (no negative durations, no 500 mph taxis)

---

## 🔐 Security & Governance Considerations

**Counted rejections are a governance artifact.** They let you answer "did you drop data that would have changed this number?" — the question that follows any surprising figure.

**Deterministic dedupe is an audit property.** A pipeline that keeps a different row on each run cannot be re-verified.

**Reference data is a dependency.** The zone lookup comes from a third party. Persisting it as `silver_taxi_zones` means your pipeline isn't at the mercy of a CDN — and you can version it.

**The borough column is a future access-control boundary.** You're building it here; A02 filters on it.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|------------|---------|
| **PySpark** | Transformation |
| **Window functions** | Deterministic deduplication |
| **Broadcast joins** | Efficient small-dimension joins |
| **Delta Lake** | ACID output |

---

## 🏁 Final Deliverable

`silver_trips` — ~8.9M cleaned, deduplicated, enriched rows — plus `silver_taxi_zones`, and a **counted rejection report** you can defend.

---

## 🏁 Final Challenge Checkpoints

- [ ] Notebook attached to **`lh_silver`**, with `lh_bronze` also added
- [ ] `silver_taxi_zones` created (with a fallback if the CDN failed)
- [ ] All columns typed and `snake_case`
- [ ] **At least nine** quality rules, each **counted individually**
- [ ] Rejection report screenshotted
- [ ] Deduplication is **deterministic** (ordered window)
- [ ] Payment and rate codes decoded to labels
- [ ] `trip_duration_minutes`, `tip_percentage`, `average_speed_mph` derived
- [ ] `pickup_borough` populated (not all `Unknown`)
- [ ] Retention is **95–98%**
- [ ] I can state exactly what % was dropped and the top three reasons

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ `TABLE_OR_VIEW_NOT_FOUND: lh_bronze.bronze_yellow_taxi`**
The workshop lakehouses have schemas enabled, so the table is under the default
`dbo` schema. Keep `lh_silver` as the default, attach `lh_bronze` as the second
lakehouse, and read `lh_bronze.dbo.bronze_yellow_taxi`. In Explorer, verify the table
exists under **lh_bronze → Tables → dbo**. If it is absent there, rerun D02 first.

**❌ The zone lookup URL fails**
Expected occasionally — it's a third-party CDN. Use the fallback map in the reference notebook. Some boroughs will read `Unknown`; say so rather than hiding it.

**❌ Retention is only 60%**
A rule is too aggressive. Check `implausible_total` and `implausible_distance` thresholds. Print each rule's count separately to find the culprit — which is exactly why we count them individually.

**❌ Every borough is `Unknown`**
The join failed. Check the join column types — `location_id` must be `int` on both sides. A string/int mismatch silently produces no matches.

**❌ Dedupe removes far too many rows**
Your key is too loose. It needs vendor + both timestamps + both locations + amount. Two genuinely different trips can share a timestamp.

**❌ `average_speed_mph` shows 500+**
Real artifact of near-zero durations. Either tighten `trip_over_24h`'s inverse (a minimum duration rule) or accept it and note it — but don't silently hide it.

**❌ Notebook is very slow**
`count()` on 9M rows repeatedly is expensive — each rule's count is a full pass. Acceptable for the exercise; in production you'd compute them in a single aggregation.

### 📞 Support Resources

- 🙋 Flag a coach after **15 minutes**
- 📖 [PySpark DataFrame API](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/dataframe.html)
- 📖 [Fabric Spark](https://learn.microsoft.com/fabric/data-engineering/spark-compute)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Materialized lake views](https://learn.microsoft.com/fabric/data-engineering/materialized-lake-views/tutorial) — declare these transformations in SQL with built-in data quality constraints instead of hand-built pipelines
- [Delta MERGE](https://learn.microsoft.com/azure/databricks/delta/merge) — for incremental loads rather than overwrite
- [Data governance and compliance in Fabric](https://learn.microsoft.com/fabric/governance/governance-compliance-overview)

### 🔧 Development Tools

- Reference notebook: [`notebooks/02_silver_clean.py`](notebooks/02_silver_clean.py)

### 🎯 Next Steps

Silver is clean but still technical. **D04** restructures it into a dimensional model with business-friendly names — the thing that determines whether your AI agent writes correct SQL.

---

## 🎯 Ready for D04 - Gold Star Schema?

👉 **[Continue to D04 - Gold Star Schema](../D04%20-%20Gold%20Star%20Schema/04-challenge.md)**
