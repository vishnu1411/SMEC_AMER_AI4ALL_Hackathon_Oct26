# 🏆 D04 - Gold Star Schema: Solution Walkthrough

## 📖 Objective

Build a dimensional star schema optimised for an **AI consumer** — and understand why that goal changes some of the modelling rules.

### ⏱️ Estimated Time

**60 minutes**

---

## 🏆 Learning Objectives

- ✅ Build fact and conformed dimensions
- ✅ Justify Gold-at-full-grain over Silver and over pre-aggregates
- ✅ Make and document a deliberate denormalisation
- ✅ Validate the model with the questions the agent will be asked

---

## 🧩 Challenge Steps & Outcomes

Full notebook: [`notebooks/03_gold_star_schema.py`](notebooks/03_gold_star_schema.py)

## 1\. The Decision That Drives Everything

A Fabric data agent turns natural language into SQL using your **table and column names** as its primary signal. The schema *is* the prompt.

### Option A — Point It at Silver

```sql
SELECT pickup_location_id, AVG(total_amount) FROM silver_trips GROUP BY 1
```

The model sees `pickup_location_id`, `rate_code_id`, `vendor_id`. It has no idea that location 237 is the Upper East Side. Answers come back technically correct and practically useless.

**Verdict:** ❌ Correct grain, unusable vocabulary.

### Option B — Point It at Pre-Aggregated Summaries

Ship `agg_daily_borough (date_key, pickup_borough, trip_count, total_revenue)`.

Ask *"which borough makes the most money?"* → perfect answer.
Ask *"do people tip more at 2am?"* → **impossible**. The column isn't there.

**Verdict:** ❌ You pre-decided the questions. That is the opposite of what an agent is for.

> This is the trap experienced BI people fall into, because pre-aggregation is exactly right for a dashboard. A dashboard has fixed questions. An agent doesn't.

### Option C — Gold Star Schema at Full Grain ✅

```sql
SELECT pickup_borough, ROUND(SUM(total_amount),2) AS revenue
FROM fact_trip GROUP BY pickup_borough ORDER BY revenue DESC
```

Business vocabulary **and** every row still present. Any question is expressible.

**Verdict:** ✅ This is the one.

---

## 2\. Build `dim_date`

```python
dim_date = (
    silver.select(F.col("pickup_date").alias("date")).distinct()
    .withColumn("date_key", F.date_format("date", "yyyyMMdd").cast("int"))
    .withColumn("year", F.year("date"))
    .withColumn("month_name", F.date_format("date", "MMMM"))
    .withColumn("day_of_week", F.date_format("date", "EEEE"))
    .withColumn("day_of_week_number", F.dayofweek("date"))
    .withColumn("is_weekend", F.dayofweek("date").isin([1, 7]))
)
```

### 💡 Why Not Just Let the Agent Call `DAYOFWEEK()`?

Because it has to *invent* the expression, and there are many plausible wrong ones:

```sql
-- the model might write any of these
DATEPART(weekday, pickup_datetime)          -- T-SQL
EXTRACT(DOW FROM pickup_datetime)           -- Postgres
date_format(pickup_datetime, 'EEEE')        -- Spark
```

Only one is right for the engine. And when it wants *names* ordered correctly, it must also invent the sort — producing "Friday, Monday, Saturday…" alphabetically, which looks plausible and is wrong.

With `dim_date`, "which day is busiest?" is a `JOIN` and a `GROUP BY`. Both trivial.

> 💡 Note `day_of_week_number` alongside `day_of_week`. The name is for display, the number is for `ORDER BY`. Ship both or your charts sort alphabetically.

### Building From Distinct Fact Dates

We derive `dim_date` from dates *actually present* rather than a fixed calendar range. It guarantees every `date_key` in the fact resolves — no orphan keys, no nulls in results.

---

## 3\. The Other Dimensions

```python
dim_location = (
    spark.table(ZONES_TABLE)
    .select(
        F.col("location_id").alias("location_key"),
        F.col("borough"),
        F.col("zone").alias("zone_name"),
        F.col("service_zone"),
    )
    .withColumn("is_airport", F.col("service_zone").isin(["Airports", "EWR"]))
    .dropDuplicates(["location_key"])
)
```

### 💡 Derived Flags Are Free Accuracy

`is_airport` costs nothing at build time. Without it, "how much do airport trips earn?" forces the agent to guess:

```sql
WHERE zone_name LIKE '%Airport%'    -- misses EWR, matches oddities
```

With it:

```sql
WHERE is_airport = true             -- exact, every time
```

Same for `is_weekend` and `is_electronic`. **Anywhere you can replace a fuzzy predicate with a boolean, do it.**

---

## 4\. Build `fact_trip` at Full Grain

```python
fact_trip = (
    silver.alias("s")
    .join(dim_payment.alias("p"), F.col("s.payment_type") == F.col("p.payment_type"), "left")
    .join(dim_rate.alias("r"), F.col("s.rate_code") == F.col("r.rate_code"), "left")
    .select(
        F.date_format(F.col("s.pickup_date"), "yyyyMMdd").cast("int").alias("date_key"),
        F.col("s.pickup_location_id").alias("pickup_location_key"),
        F.col("p.payment_type_key"),
        # denormalised — deliberate
        F.col("s.pickup_borough"),
        F.col("s.pickup_zone"),
        # measures
        F.col("s.fare_amount"),
        F.col("s.tip_amount"),
        F.col("s.total_amount"),
        F.col("s.tip_percentage"),
        # ... see notebook for the full list
    )
)
```

> ⚠️ **All dimension joins are `left`.** An inner join silently drops fact rows whose dimension value is missing — and you'd discover it as "revenue is 4% lower than Silver" much later.

---

## 5\. The Deliberate Denormalisation

`fact_trip` carries `pickup_borough` and `pickup_zone` **as well as** `pickup_location_key`.

### Why a Purist Objects

Textbook Kimball: descriptive attributes belong in dimensions. Duplicating them wastes storage and risks divergence.

### Why We Do It Anyway

**A human analyst writing SQL will happily join. An LLM has to *decide* to join, then write it correctly.**

Without denormalisation:

```sql
SELECT l.borough, SUM(f.total_amount)
FROM fact_trip f
JOIN dim_location l ON f.pickup_location_key = l.location_key   -- must get this right
GROUP BY l.borough
```

With it:

```sql
SELECT pickup_borough, SUM(total_amount) FROM fact_trip GROUP BY pickup_borough
```

The second cannot be got wrong. And borough is the **most commonly filtered attribute** in this dataset.

> 💡 **The rule:** denormalise the one or two attributes people actually filter on. Not every attribute — that's just a wide table with extra steps. Document the trade so the next person knows it was a decision, not an accident.

We keep `dim_location` too, for questions that need `is_airport` or `service_zone`. Both paths work.

---

## 6\. Aggregates — Build Them, Don't Give Them to the Agent

```python
agg_daily = (
    spark.table("fact_trip").groupBy("date_key", "pickup_borough").agg(
        F.count("*").alias("trip_count"),
        F.round(F.sum("total_amount"), 2).alias("total_revenue"),
    )
)
```

Useful for Power BI. **Keep it out of the agent's table list in A01.** Given both, the agent may answer from the summary when the user asked something the summary can't express — and the answer will look confident and be wrong.

---

## 7\. Validate With Real Questions

```python
display(spark.sql("""
    SELECT pickup_borough, COUNT(*) AS trips,
           ROUND(SUM(total_amount), 2) AS revenue,
           ROUND(AVG(tip_percentage), 2) AS avg_tip_pct
    FROM fact_trip GROUP BY pickup_borough ORDER BY revenue DESC
"""))
```

| pickup_borough | trips | revenue | avg_tip_pct |
|---|---|---|---|
| Manhattan | 7,821,044 | 118,240,552.31 | 14.82 |
| Queens | 812,336 | 34,824,109.88 | 12.44 |
| Brooklyn | 241,908 | 5,421,776.02 | 11.90 |

```python
display(spark.sql("""
    SELECT d.day_of_week, COUNT(*) AS trips, ROUND(AVG(f.total_amount),2) AS avg_fare
    FROM fact_trip f JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY d.day_of_week, d.day_of_week_number ORDER BY d.day_of_week_number
"""))
```

### 💡 Why Run These Now

These are the **exact questions you'll ask the agent in A01**. If the SQL is wrong here, it will be wrong there — except there you'll blame the AI and start tuning prompts.

**Validate the model first. Then blame the model.**

---

## ✅ Verification

```python
for t in ["fact_trip", "dim_date", "dim_location", "dim_payment_type", "dim_rate_code"]:
    print(f"  {t:<20} {spark.table(t).count():>10,} rows")
```

```
  fact_trip             8,946,772 rows
  dim_date                     30 rows
  dim_location                265 rows
  dim_payment_type              6 rows
  dim_rate_code                 6 rows
```

**Check the shape:** the fact should match Silver almost exactly (left joins add nothing), `dim_date` should equal your day count, `dim_location` ≈ 265.

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ `fact_trip` row count < `silver_trips`**
An inner join. All dimension joins must be `left`.

**❌ `date_key` join returns nulls**
Type mismatch — `date_format()` returns a **string**. Cast to `int` on both sides.

**❌ Surrogate keys are huge (e.g. 8589934592)**
`monotonically_increasing_id()` encodes partition + offset; it's not sequential. Fine as a key. Use `row_number()` if you want tidy numbers.

**❌ Smoke test shows nulls for `day_of_week`**
`dim_date` doesn't cover all fact dates. Build it from distinct fact dates.

**❌ "Should I partition `fact_trip`?"**
At 9M rows, no. Fabric recommends **liquid clustering** over partitioning for Silver/Gold anyway.

**❌ Notebook slow on the fact write**
9M rows with joins is a real workload on F2 — 5–10 minutes is normal. If it's much longer, check you're broadcasting the small dimensions.

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Dimensional modelling in Fabric](https://learn.microsoft.com/fabric/data-warehouse/dimensional-modeling-overview)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Star schema guidance](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Slowly changing dimensions](https://learn.microsoft.com/fabric/data-warehouse/dimensional-modeling-dimension-tables)
- [Direct Lake semantic models](https://learn.microsoft.com/fabric/get-started/direct-lake-overview) — the natural next step for Power BI on this Gold layer

### 🔧 Development Tools

- Reference notebook: [`notebooks/03_gold_star_schema.py`](notebooks/03_gold_star_schema.py)

### 🎯 Next Steps

You've built a governed dimensional model from a raw public blob. **Track 2** puts a conversational AI agent on it — and then proves it's safe.

---

## 🎯 Ready for Track 2 — the Agent Platform?

👉 **[Continue to A01 - Fabric Data Agent](../../02-Agent_Platform/A01%20-%20Fabric%20Data%20Agent/01-challenge.md)**
