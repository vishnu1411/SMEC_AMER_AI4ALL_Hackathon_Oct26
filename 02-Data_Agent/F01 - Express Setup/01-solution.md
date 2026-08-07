# 🏆 F01 - Express Setup: Solution Walkthrough

> ⚠️ **Skip this if you completed D01–D04.** You already have `lh_gold`.
> 👉 **[Go to F02 — Fabric Data Agent](../F02%20-%20Fabric%20Data%20Agent/02-challenge.md)**

## 📖 Objective

Produce a Gold star schema that satisfies D04's contract, in about ten minutes, and
verify that it does.

### ⏱️ Estimated Time

**15 minutes**

---

## 🧩 Challenge Steps & Outcomes

## 1\. Create the Workspace and Lakehouse

### Steps

1. [app.fabric.microsoft.com](https://app.fabric.microsoft.com) → **Workspaces** → **+ New workspace**
2. Name it, then **Advanced** → **License mode** → **Fabric capacity** → pick your **F2+** capacity
3. In the workspace → **+ New item** → **Lakehouse** → name it **`lh_gold`** → **Create**

[![Creating a new lakehouse](https://learn.microsoft.com/fabric/data-engineering/media/create-lakehouse/new-lakehouse-menu.png)](https://learn.microsoft.com/fabric/data-engineering/create-lakehouse)

### ⚠️ The Name Matters

`saveAsTable("fact_trip")` writes to the **default attached lakehouse**. F02 then looks
for those tables. If you name it `gold` or `taxi_gold`, everything runs and F02 finds
nothing — with no error to explain why.

### 💡 Why Only One Lakehouse

Track 1 uses three because the layer boundary is the lesson: Bronze is a replay buffer,
Silver is where quality rules live, Gold is the consumption model. Here we only need the
*output*, so the intermediate layers stay in memory.

Set `PERSIST_LAYERS = True` in the notebook if you want Bronze and Silver written out to
inspect — it's slower, but you can then look at what got filtered.

---

## 2\. Run the Express Notebook

### Steps

1. **+ New item** → **Notebook**
2. Explorer pane → **Add lakehouse** → **Existing** → `lh_gold`
3. Confirm `lh_gold` is the **default** (pinned/bold)
4. Paste [`notebooks/00_express_gold.py`](notebooks/00_express_gold.py)
5. **Run all**

### Expected Outcome

```
======================================================================
EXPRESS SETUP - building the Gold layer
  source : wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow
  slice  : 2018-06, first 7 day(s)
  target : lh_gold  (fact_trip + 4 dimensions)
======================================================================

[1/4] reading source ...
      2,134,882 raw rows

[2/4] cleaning ...
      zone lookup: 265 zones
      2,071,553 clean rows  (97.0% retained)

[3/4] building the star schema ...

[4/4] verifying ...

  fact_trip             2,071,553 rows
  dim_date                      7 rows
  dim_location                265 rows
  dim_payment_type              6 rows
  dim_rate_code                 6 rows
```

### 💡 What the Numbers Tell You

| Reading | Means |
|---------|-------|
| **97% retained** | The nine quality rules from D03 fired. ~3% of real taxi data is genuinely broken — negative fares, zero-distance trips, corrupt timestamps |
| **265 zones** | The taxi-zone lookup downloaded. If it says *"fallback map"*, boroughs will be partly `Unknown` |
| **`dim_date` = 7 rows** | One per day in your slice. Confirms the day filter worked |
| **`dim_location` = 265** | All NYC taxi zones, not just the ones with trips |

> 💡 If retention is much below 95%, something is off — most likely you changed a
> threshold. D03 explains what each rule removes and why.

---

## 3\. Verify the Contract

The notebook says it worked. Check anyway — in the `lh_gold` **SQL analytics endpoint**:

```sql
-- 1. the fact table has rows
SELECT COUNT(*) AS trips FROM fact_trip;

-- 2. boroughs are real names, not Unknown
SELECT pickup_borough, COUNT(*) AS trips
FROM fact_trip GROUP BY pickup_borough ORDER BY trips DESC;

-- 3. the date dimension joins
SELECT d.day_of_week, COUNT(*) AS trips
FROM fact_trip f JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.day_of_week, d.day_of_week_number
ORDER BY d.day_of_week_number;
```

### Expected Outcome

| pickup_borough | trips |
|---|---|
| Manhattan | 1,812,004 |
| Queens | 188,336 |
| Brooklyn | 55,908 |
| Unknown | 9,720 |
| Bronx | 5,412 |
| Staten Island | 173 |

**Sanity-check the shape, not just that it ran.** Manhattan should dominate ✅. Queens is
second because of JFK and LaGuardia ✅. A handful of `Unknown` is normal. If Staten Island
led, your join is wrong.

### 💡 Why Verify at All

Because the failure mode is silent. A wrong lakehouse, a failed zone join, an empty
filter — none of these throw. They just produce a Gold layer that looks fine and then
makes F02 behave strangely for reasons you'll blame on the AI.

**Two minutes of SQL now saves an hour of confusion later.** Same principle as
`probe_fabric.py` in A01: isolate the failure surface.

---

## 4\. Note Your Date Range

The last thing the notebook prints:

```
======================================================================
  DONE. lh_gold now holds the same star schema D01-D04 produces.

  Your data covers:  2018-06-01 00:00:02  ->  2018-06-07 23:59:57
  Use THAT range in the F02 data agent instructions, not 'June 2018',
  or the agent will misreport the period it can answer for.
```

### 💡 Why This Matters More Than It Looks

F02's instructions template says:

```
- The data covers June 2018 only. If someone asks about "this year" or "last month",
  say plainly which period the data actually covers and answer for that.
```

If you leave that unchanged with a 7-day slice, your agent will state it covers June 2018
while holding one week. Someone asks *"what was revenue in June?"*, gets a week's number
labelled as a month, and it looks completely plausible.

**That's the worst class of AI error** — confidently wrong, with no signal that anything
is off. Change the line to your real range:

```
- The data covers 1-7 June 2018 only. If someone asks about a wider period, say plainly
  which dates the data actually covers and answer for those.
```

> 💡 Want the full month? Set `DAYS = 31` and re-run (~15 min). Then the default wording
> is accurate.

---

## 5\. Understand What You Skipped

Worth five minutes before F02, because these decisions shape the agent's accuracy:

| Challenge | Decision the notebook applies silently |
|-----------|---------------------------------------|
| **D02** | Bronze stores raw data untouched — it's the replay buffer *and* the evidence for every rule Silver applies |
| **D03** | Nine quality rules, each **counted separately**, so losses are defensible rather than hand-waved |
| **D03** | Deduplication ordered by ingestion time so reruns are **reproducible** — non-deterministic pipelines make audit findings unreproducible |
| **D04** | Gold is a **star schema at full grain**, not pre-aggregated summaries, because pre-aggregating pre-decides the questions |
| **D04** | `pickup_borough` **denormalised onto the fact** — every join the agent doesn't write is a join it can't get wrong |

That last one is why F02's example queries look the way they do, and it's why A02's
row-level security works at all.

> 💡 **Read [D04's challenge](../../01-Data_Platform/D04%20-%20Gold%20Star%20Schema/04-challenge.md)**
> before F02 if you read nothing else. Ten minutes.

---

## ✅ Verification

| Check | How | Expected |
|-------|-----|----------|
| Capacity | Admin portal → Capacity settings | F2+, Active |
| Lakehouse | Workspace contents | `lh_gold` exists |
| Fact table | `SELECT COUNT(*) FROM fact_trip` | ~2M rows |
| Dimensions | Lakehouse tables | 4 dims present |
| Boroughs | `SELECT DISTINCT pickup_borough` | Real names, not all `Unknown` |
| Date join | The join query above | Returns rows |
| Date range | Notebook output | Written down for F02 |

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ Notebook runs 20+ minutes**
Partition pruning isn't applying. Confirm the `puYear`/`puMonth` filter is in the read
chain. Lower `DAYS` to 3.

**❌ F02 can't find the tables**
Wrong default lakehouse. Check the Explorer pane shows `lh_gold` pinned, drop any stray
tables, re-run.

**❌ Out of memory**
`DAYS = 3`. Two million rows is already more than F02 needs.

**❌ All boroughs `Unknown`**
The zone-lookup CDN failed and the fallback map ran — the notebook warns when this
happens. ⚠️ This weakens A02's RLS demo, which needs real boroughs. Re-run later if you can.

**❌ `fact_trip` empty**
The source is periodically revised. Try `MONTH = 5`.

**❌ Retention is 60% instead of 97%**
A threshold changed. D03's per-rule counts show which one — that's exactly why the full
track counts them individually.

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Fabric Spark](https://learn.microsoft.com/fabric/data-engineering/spark-compute)
- 📖 [Create a lakehouse](https://learn.microsoft.com/fabric/data-engineering/create-lakehouse)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Medallion architecture in Fabric](https://learn.microsoft.com/fabric/onelake/onelake-medallion-lakehouse-architecture)
- [Materialized lake views](https://learn.microsoft.com/fabric/data-engineering/materialized-lake-views/tutorial)
- [OneLake shortcuts](https://learn.microsoft.com/fabric/onelake/onelake-shortcuts)

### 🔧 Development Tools

- [`notebooks/00_express_gold.py`](notebooks/00_express_gold.py)

### 🎯 Next Steps

Gold exists. Time to put an agent on it.

---

## 🎯 Ready for F02 - Fabric Data Agent?

👉 **[Continue to F02 - Fabric Data Agent](../F02%20-%20Fabric%20Data%20Agent/02-challenge.md)**
