# 🏆 D04 - Gold Star Schema Challenge: Modelling for an AI Consumer

## 📖 Challenge Overview

Restructure Silver into a **dimensional star schema** — and in doing so, make the single most consequential decision of the whole day.

Here's why this challenge matters more than it looks:

> **A Fabric data agent generates SQL from your table and column NAMES. The schema you point it at is, quite literally, its prompt.**

Everything you do in F02 — instructions, example queries, tuning — is downstream of this. Get the model right and the agent writes correct SQL almost immediately. Get it wrong and you'll spend the afternoon fighting symptoms.

### ⏱️ Estimated Time

60 minutes

---

## 🏆 Learning Objectives

- ✅ Build a star schema: one fact table, conformed dimensions
- ✅ Explain why **Gold, at full grain** beats both Silver and pre-aggregated summaries for an AI consumer
- ✅ Make a deliberate, documented trade between modelling purity and NL2SQL accuracy
- ✅ Build a proper date dimension and know what it buys you
- ✅ Validate the model by running the questions you'll later ask the agent

---

## 🛠️ Prerequisites

### Completed Challenges

- ✅ **D01** — `lh_gold` exists
- ✅ **D03** — `silver_trips` and `silver_taxi_zones` populated

### Knowledge Prerequisites

- Facts vs dimensions (the solution explains it)
- Basic SQL joins

---

## 📐 Architecture Overview

### 🏗️ The Star

```text
                       ┌──────────────────┐
                       │    dim_date      │
                       │  date_key (PK)   │
                       │  day_of_week     │
                       │  month_name      │
                       │  is_weekend      │
                       └────────┬─────────┘
                                │
┌──────────────────┐   ┌────────┴─────────┐   ┌────────────────────┐
│  dim_location    │   │    fact_trip     │   │  dim_payment_type  │
│  location_key(PK)│───│  date_key (FK)   │───│  payment_type_key  │
│  borough         │   │  pickup_loc (FK) │   │  payment_type      │
│  zone_name       │   │  payment (FK)    │   │  is_electronic     │
│  is_airport      │   │  rate_code (FK)  │   └────────────────────┘
└──────────────────┘   │                  │
                       │  MEASURES:       │   ┌────────────────────┐
                       │  fare_amount     │───│  dim_rate_code     │
                       │  tip_amount      │   │  rate_code_key(PK) │
                       │  total_amount    │   │  rate_code         │
                       │  trip_distance   │   └────────────────────┘
                       │  tip_percentage  │
                       │                  │
                       │  + denormalised: │
                       │  pickup_borough  │  ⬅ deliberate, see below
                       │  pickup_zone     │
                       └──────────────────┘
                          ~8.9M rows
                       one row per trip
```

---

## 🚀 Challenge Steps

### 1. Prepare the Gold Build

Create a Gold transformation notebook that:

- Reads the curated `silver_trips` and `silver_taxi_zones` tables from `lh_silver`.
- Writes all dimensional-model outputs to `lh_gold`.
- Preserves Silver as an upstream read-only layer during this challenge.

**Outcome:** the notebook can read both Silver source tables, and all tables it creates
land in Gold. Use the [solution walkthrough](04-solution.md) when you need the exact
Fabric setup, schema-qualified table names, code, and execution procedure.

### 2. Decide Which Layer the Agent Reads

Before writing code, reason it through. Three options:

| Option | NL2SQL accuracy | Question flexibility |
| --- | --- | --- |
| **Silver** | `rate_code_id`, `pickup_location_id` mean nothing to a model | Full grain ✅ |
| **Gold, pre-aggregated summaries** | Great names ✅ | You pre-decided the questions ❌ |
| **Gold, star schema at full grain** | Business names ✅ | Anything ✅ |

**Pick one and be able to justify it.** The pre-aggregation trap is the tempting one: ship `daily_revenue_by_borough` and nobody can ever ask about tipping behaviour by hour. You've pre-decided the questions — the exact opposite of what an agent is for.

### 3. Build `dim_date`

A real date dimension with: `date_key`, `year`, `quarter`, `month_number`, `month_name`, `day_of_month`, `day_of_week`, `day_of_week_number`, `week_of_year`, `is_weekend`.

**Ask yourself:** why not just let the agent call `DAYOFWEEK()` on the timestamp? What goes wrong when it has to invent date functions?

### 4. Build the Other Dimensions

- **`dim_location`** — from `silver_taxi_zones`, plus a derived `is_airport` flag
- **`dim_payment_type`** — with an `is_electronic` flag
- **`dim_rate_code`**

> 💡 Derived flags like `is_airport` and `is_weekend` are free at build time and save the agent from writing brittle `WHERE zone_name LIKE '%Airport%'` predicates.

### 5. Build `fact_trip`

One row per trip. **Do not aggregate.**

Include: foreign keys to every dimension, descriptive columns, and all measures (`fare_amount`, `tip_amount`, `total_amount`, `trip_distance_miles`, `trip_duration_minutes`, `tip_percentage`, `average_speed_mph`).

### 6. Make One Deliberate Deviation

Carry `pickup_borough`, `pickup_zone`, `dropoff_borough`, `dropoff_zone` **denormalised onto the fact** — alongside the surrogate keys.

A Kimball purist would object. Do it anyway, and be ready to explain:

> **Every join the agent doesn't have to write is a join it can't get wrong.**

Denormalising the one or two attributes people actually filter on trades a little storage for a lot of accuracy. **Document the trade; don't do it everywhere.**

### 7. Build Aggregates — For Dashboards Only

Build `agg_daily_borough` if you want fast Power BI visuals.

> ⚠️ **Do not add it to the data agent's tables in F02.** It invites the agent to answer from a summary when the user asked something the summary cannot express.

### 8. Validate With Real Questions

Run the questions you'll ask the agent in F02:

- Which borough generates the most revenue?
- What's the busiest day of the week? *(needs `dim_date`)*
- Do people tip more on card than cash?

**If the SQL is wrong here, it'll be wrong in F02 too** — except there you'll blame the AI.

---

## 🔐 Security & Governance Considerations

**`pickup_borough` on the fact is your RLS boundary.** In A02 the security policy filters on this column. It has to be on the fact table for a row-level predicate to work.

**Sensitivity labels.** Apply a Purview label to `lh_gold`. This is the layer humans and agents actually consume — the label propagates downstream to Power BI and elsewhere.

**Least privilege.** Gold is the *only* layer the agent needs. Bronze and Silver stay closed to it. That's not just tidiness: it limits the blast radius of a prompt injection to curated data.

**Metric definitions are governance.** `tip_percentage` is defined once, in Silver, and surfaced in Gold. If every consumer recomputed it, "what's the average tip?" would have several answers — and the agent would pick one at random.

---

## 🛠️ Technology Stack

| Technology | Purpose |
| --- | --- |
| **PySpark** | Building fact and dimensions |
| **Delta Lake** | ACID output, V-Order optimised reads |
| **Dimensional modelling** | Kimball star schema |
| **SQL analytics endpoint** | How the data agent queries Gold |

---

## 🏁 Final Deliverable

A Gold star schema in `lh_gold`: `fact_trip` (~8.9M rows, full grain) plus `dim_date`, `dim_location`, `dim_payment_type`, `dim_rate_code` — validated by three working analytical queries.

---

## 🏁 Final Challenge Checkpoints

- [ ] Notebook attached to **`lh_gold`**, with `lh_silver` added
- [ ] `lh_gold` remains the default lakehouse
- [ ] Silver sources use `lh_silver.dbo.<table>` names
- [ ] `dim_date` built with all attributes including `is_weekend`
- [ ] `dim_location` built, with `is_airport`
- [ ] `dim_payment_type` built, with `is_electronic`
- [ ] `dim_rate_code` built
- [ ] `fact_trip` at **full grain** (~8.9M rows — *not* aggregated)
- [ ] Foreign keys present and joinable
- [ ] Borough/zone **denormalised** onto the fact
- [ ] All measures carried through
- [ ] Three smoke-test queries return sensible numbers
- [ ] I can explain **why Gold star schema** beats Silver and beats pre-aggregates for an AI consumer

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ `fact_trip` has far fewer rows than `silver_trips`**
An inner join dropped rows. Dimension joins should be `left`, and every dimension must cover every value present in the fact.

**❌ `date_key` doesn't join to `dim_date`**
Type mismatch. Both must be `int` in `yyyyMMdd` form. `date_format(...)` returns a string — cast it.

**❌ `monotonically_increasing_id()` gives huge/odd keys**
It's not sequential; it encodes partition and offset. Fine as a surrogate key. Cast to `int` if you want small numbers, or use `row_number()` for true sequence.

**❌ "Should I aggregate the fact for performance?"**
No. Full grain is the point. Build separate aggregate tables for dashboards if you like — just keep them out of the agent's table list.

**❌ "Why denormalise borough if I have dim_location?"**
Because the agent writes the SQL. Fewer required joins = fewer chances to write a wrong one. It's a documented trade, not sloppiness.

**❌ Smoke test returns nulls for `day_of_week`**
`dim_date` is missing dates present in the fact. Build it from the *distinct dates in the fact*, not from a fixed range.

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Dimensional modelling in Fabric](https://learn.microsoft.com/fabric/data-warehouse/dimensional-modeling-overview)
- 📖 [Star schema guidance](https://learn.microsoft.com/power-bi/guidance/star-schema)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Star schema for Power BI and Fabric](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Slowly changing dimensions](https://learn.microsoft.com/fabric/data-warehouse/dimensional-modeling-dimension-tables) — what you'd add if zones changed over time
- [V-Order optimisation](https://learn.microsoft.com/fabric/data-engineering/delta-optimization-and-v-order)

### 🔧 Development Tools

- Reference notebook: [`notebooks/03_gold_star_schema.py`](notebooks/03_gold_star_schema.py)

### 🎯 Next Steps

Track 1 is complete: raw blob → governed dimensional model. **F02** puts a conversational AI agent on top of it.

---

## 🎯 Ready for Track 2 — the Agent Platform?

👉 **[Continue to F02 - Fabric Data Agent](../../02-Data_Agent/F02%20-%20Fabric%20Data%20Agent/02-challenge.md)**
