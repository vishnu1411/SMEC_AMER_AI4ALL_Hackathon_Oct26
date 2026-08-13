# 💰 Cost Estimate

What this hackathon actually costs to run, with every figure taken from the
[Azure Retail Prices API](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)
rather than a marketing page.

**Region:** East US 2 · **Currency:** USD · **Prices as of:** August 2026

---

## ⚡ The short answer

> ### One team, one event day: **≈ $3–5**
>
> Almost all of it is Fabric capacity, and **only while the capacity is running**.
> Pause it at the end of the day and billing stops.

The number people expect to see is the 24×7 one — **$262.80/month** for an F2 — and that
is the number you get if you forget to pause. The gap between $3 and $263 is a single
toggle, which is why it's the first thing this page says.

---

## 📊 Per-service breakdown

### One team, one 8-hour event day

| Service | Basis | Rate | 8 hours |
|---------|-------|------|---------|
| **Fabric capacity (F2)** | 2 CU × $0.18/CU/hour | $0.36/hr | **$2.88** |
| **OneLake storage** | ~2 GB hot, part-month | $0.023/GB/mo | **~$0.01** |
| **Foundry Agent Service** | No charge for the service itself | — | **$0.00** |
| **Model inference** (`gpt-4o-mini`) | ~$0.000165/1K in, $0.00066/1K out | per token | **< $0.05** |
| **Application Insights** | 5 GB/month free grant | $2.30/GB after | **$0.00** |
| **Log Analytics** | 5 GB/month free grant | $2.30/GB after | **$0.00** |
| | | **Total** | **≈ $3** |

### Scaling it

| Scenario | Fabric | Model + storage | **Total** |
|----------|--------|-----------------|-----------|
| 1 team · 8-hour day | $2.88 | ~$0.06 | **≈ $3** |
| 1 team · full month, capacity **paused** overnight (8h × 20 days) | $57.60 | ~$1 | **≈ $59** |
| 1 team · full month, capacity **left running** ⚠️ | $262.80 | ~$1 | **≈ $264** |
| 10 teams sharing **one** F2 · 8-hour day | $2.88 | ~$0.60 | **≈ $3.50** |
| 10 teams · own F2 each · 8-hour day | $28.80 | ~$0.60 | **≈ $29** |

> 💡 **Ten teams can share one F2 capacity.** Each needs its own *workspace*, but
> workspaces share capacity. Ten separate capacities cost 10× for no benefit at this
> data volume — the express path is only ~2M rows.

---

## 🔍 Where the numbers come from

### Fabric capacity — the only figure that matters

```
Azure Retail Prices API · serviceName eq 'Microsoft Fabric' · armRegionName eq 'eastus2'
→ Fabric Capacity, $0.18 per CU per hour
```

F-SKUs are priced per **capacity unit** (CU), so every size derives from one rate:

| SKU | CU | Per hour | 24×7 month | 8-hour day |
|-----|----|----------|-----------|------------|
| **F2** ← *what this hackathon needs* | 2 | **$0.36** | $262.80 | **$2.88** |
| F4 | 4 | $0.72 | $525.60 | $5.76 |
| F8 | 8 | $1.44 | $1,051.20 | $11.52 |
| F64 | 64 | $11.52 | $8,409.60 | $92.16 |

> ⚠️ **F2 is the minimum that works.** Fabric data agents require paid F2+ capacity —
> Free Trial does not expose the data agent item at all. This is the one cost you cannot
> engineer away. See [Prerequisites](Prerequisites.md).

### Model inference — smaller than people expect

`gpt-4o-mini` at **$0.000165 per 1K input tokens** and **$0.00066 per 1K output tokens**.

A single question through the full chain makes **three** model calls (Foundry decides →
Fabric generates SQL → Fabric summarises rows), totalling roughly 3–5K tokens. That's
about **$0.002 per question** — a team asking 200 questions across the day spends
**under 50 cents**.

The Foundry Agent Service itself has no separate charge; you pay for the tokens.

### Observability — free at this scale

Application Insights and Log Analytics both include **5 GB/month** at no charge, then
$2.30/GB. A hackathon generates megabytes. Effectively $0.

### Storage — rounding error

OneLake hot storage is **$0.023/GB/month**. The express path writes ~2 GB; the full
Track 1 path with a whole month of data writes ~8 GB. Either way, cents.

---

## 🎛️ Controlling the cost

**1. Pause the capacity.** The single highest-impact action, and the one people forget.

```bash
az fabric capacity suspend --resource-group <rg> --capacity-name <name>
az fabric capacity resume  --resource-group <rg> --capacity-name <name>
```

Paused capacity bills nothing. This is the difference between **$3 and $263**.

**2. Share one capacity across teams.** Separate workspaces, one F2.

**3. Use the express path.** [F01](02-Data_Agent/F01%20-%20Express%20Setup/01-challenge.md)
loads 7 days (~2M rows) instead of a full month, so Spark runs for minutes rather than
an hour.

**4. Stay on `gpt-4o-mini`.** A frontier model would multiply inference cost by 20–30×
for a workload that is mostly routing decisions. It buys nothing here.

**5. Delete the resource group afterwards.** Removes the capacity, the storage and the
Foundry project in one action.

---

## 🧾 What is *not* included

- **Microsoft Fabric licence** — F-SKU capacity is what's priced above; per-user Power BI
  licences, if your tenant requires them, are separate
- **Data egress** — nil for this build; everything stays in-region
- **The NYC Taxi dataset** — free, public, via Azure Open Datasets
- **Microsoft Purview** — optional in A02; DSPM for AI is separately licensed
- **Container Apps, App Service, or Teams deployment** — not part of the required
  workshop estimate; scope and estimate it in
  [From Playground to a Production App](03-Agent_Platform/A01%20-%20Foundry%20Agent%20MCP/02-optional-challenge.md)

---

## ✅ Verifying these numbers yourself

Every rate above comes from the public, unauthenticated Azure Retail Prices API:

```bash
curl "https://prices.azure.com/api/retail/prices?\$filter=serviceName eq 'Microsoft Fabric' and armRegionName eq 'eastus2' and priceType eq 'Consumption'"
```

Prices vary by region and change over time. Re-run before quoting these to anyone who
will hold you to them.

---

## 📚 References

- [Azure Retail Prices API](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices)
- [Microsoft Fabric licences and capacity](https://learn.microsoft.com/fabric/enterprise/licenses)
- [Pause and resume Fabric capacity](https://learn.microsoft.com/fabric/enterprise/pause-resume)
- [Azure Monitor pricing (App Insights / Log Analytics)](https://azure.microsoft.com/pricing/details/monitor/)
- [OneLake storage billing](https://learn.microsoft.com/fabric/onelake/onelake-consumption)
