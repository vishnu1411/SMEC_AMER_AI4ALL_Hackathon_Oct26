# 📊 Data

Reference material for the datasets used in this hackathon.

> 💡 **There is nothing to download.** D02 reads the source directly from a public
> endpoint. This folder documents what that data is.

---

## 🚕 Primary Dataset: NYC TLC Yellow Taxi

Provided via [Azure Open Datasets](https://learn.microsoft.com/azure/open-datasets/dataset-taxi-yellow) — **public, no credentials required**.

### Endpoint

```
wasbs://nyctlc@azureopendatastorage.blob.core.windows.net/yellow
```

Partitioned as `puYear=YYYY/puMonth=M/*.parquet`, which is what makes partition pruning
possible in D02.

### Scale

| | |
|---|---|
| **Total** | ~1.5B rows / 50 GB (2009–2025) |
| **What we take** | June 2018 — ~9M rows |
| **Why** | An F2 is 2 capacity units, not a cluster |

### Source Schema (as it arrives in Bronze)

| Column | Type | Notes |
|--------|------|-------|
| `vendorID` | string / int | TPEP provider. Type varies by era |
| `tpepPickupDateTime` | timestamp | Meter engaged |
| `tpepDropoffDateTime` | timestamp | Meter disengaged |
| `passengerCount` | int | **Driver-entered** — unreliable |
| `tripDistance` | double | Miles, from the taximeter |
| `puLocationId` | string | TLC taxi zone, 1–265 |
| `doLocationId` | string | TLC taxi zone, 1–265 |
| `rateCodeId` | int | 1=Standard, 2=JFK, 3=Newark, 4=Nassau/Westchester, 5=Negotiated, 6=Group |
| `paymentType` | string | Numeric **and** alphabetic codes appear (`"2"` and `"CSH"`) |
| `fareAmount` | double | Metered fare only |
| `tipAmount` | double | ⚠️ **Credit card tips only — cash tips are NOT recorded** |
| `tollsAmount` | double | |
| `totalAmount` | double | **This is "revenue"** |
| `puYear`, `puMonth` | int | Partition columns |

### ⚠️ Known Data Quality Issues

These are real, and they're the reason D03 exists. Approximate counts for one month:

| Issue | Rows | Why it happens |
|-------|------|----------------|
| Zero or negative distance | ~105,000 | Cancelled pickups, meter faults |
| Non-positive fare | ~62,000 | Refunds, voided trips, errors |
| Zero passengers | ~42,000 | Driver didn't enter a count |
| Dropoff before pickup | ~1,200 | Clock drift between meter and vendor system |
| Implausible totals (>$500) | ~90 | Data entry / meter errors |
| **Timestamps in 2084** | a handful | Genuinely corrupt records |

> 💡 **Not all bad data is a bug.** A zero-distance trip with a fare is often a genuine
> cancelled pickup. That's why D03 **counts** rejections rather than deleting silently —
> so you can say what you excluded and why.

### ⚠️ The Caveat That Changes Interpretation

**Cash tips are not recorded.** So a naive "average tip by payment type" shows cash
customers tipping ~0% — technically true and completely misleading.

This belongs in the data agent's instructions (A01). It's a **domain** fact no model
could infer, and getting it wrong makes the agent confidently misleading rather than
merely wrong.

---

## 🗺️ Reference Data: NYC TLC Taxi Zone Lookup

Maps `LocationID` → `Borough`, `Zone`, `service_zone`. Loaded in **D03**.

```
https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv
```

265 zones across Manhattan, Brooklyn, Queens, Bronx, Staten Island and EWR.

### Why It Matters

Without it, `puLocationId = 237` is an opaque integer and the agent can only answer
"what was revenue from zone 237?" — which nobody asks.

With it, you get `Manhattan / Upper East Side S` — **and** the `borough` column that
makes A03's row-level security demo believable.

> ⚠️ Third-party CDN, no SLA. The D03 notebook has a fallback map and **says so loudly**
> if it uses it. Silent degradation — shipping a dimension full of nulls and never
> knowing — is the failure mode to design against.

---

## 📈 What the Data Becomes

| Layer | Table | Rows | Shape |
|-------|-------|------|-------|
| 🥉 Bronze | `bronze_yellow_taxi` | ~9.2M | Source schema + 3 lineage columns |
| 🥈 Silver | `silver_trips` | ~8.9M | Typed, deduped, enriched, borough-joined |
| 🥈 Silver | `silver_taxi_zones` | 265 | Zone reference |
| 🥇 Gold | `fact_trip` | ~8.9M | Full grain, business names |
| 🥇 Gold | `dim_date` | ~30 | One row per day present |
| 🥇 Gold | `dim_location` | 265 | + `is_airport` |
| 🥇 Gold | `dim_payment_type` | ~6 | + `is_electronic` |
| 🥇 Gold | `dim_rate_code` | ~6 | |

Retention Bronze → Silver should be **95–98%**. Much lower means a quality rule is too
aggressive — and because D03 counts each rule separately, you'll know which.

---

## 🔄 Extending It

| Want | Do |
|------|-----|
| **More data** | Add months to `MONTHS` in D02. Everything downstream re-runs unchanged |
| **Green taxi / FHV** | Same container, `green` and `fhv` folders. Union in Silver |
| **Weather** | [Azure Open Datasets catalogue](https://learn.microsoft.com/azure/open-datasets/dataset-catalog) has NOAA weather data — a `dim_weather` joined on date makes *"do people tip more when it rains?"* answerable. Great demo question |
| **Your own data** | Replace **D02 only**. Silver and Gold are the contract |

---

## 📄 Attribution

NYC TLC trip record data is provided via Azure Open Datasets under the original terms
from the [NYC Taxi & Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

> The data was collected and provided to the NYC TLC by technology providers authorised
> under the Taxicab & Livery Passenger Enhancement Programs. The trip data was not
> created by the TLC, and the TLC makes no representations as to its accuracy.

Microsoft provides Azure Open Datasets on an "as is" basis, without warranties.
