# 🏆 F02 - Fabric Data Agent: Solution Walkthrough

## 📖 Objective

Build, tune, test and publish a Fabric data agent over the Gold star schema — and learn that quality comes from configuration, not from the model.

### ⏱️ Estimated Time

**60 minutes**

---

## 🧩 Challenge Steps & Outcomes

## 1\. Create the Data Agent

### 1.1 Create the item

In your workspace, select **+ New item** and search for **Data agent**.

[![Create a data agent](https://learn.microsoft.com/fabric/data-science/media/how-to-create-data-agent/create-data-agent.png)](https://learn.microsoft.com/fabric/data-science/how-to-create-data-agent)

Give it a name — `nyc-taxi-agent` — and select **Create**.

[![Name the data agent](https://learn.microsoft.com/fabric/data-science/media/how-to-create-data-agent/name-data-agent.png)](https://learn.microsoft.com/fabric/data-science/how-to-create-data-agent)

> ❌ **No Data agent item?** Capacity below F2, Free Trial, or you're only a
> Contributor. See D01.

### 1.2 Add the Gold lakehouse as a data source

1. In the **Explorer** pane, select **Add Data → Data source**.
2. In the OneLake catalog, find and select **`lh_gold`**.
3. Select **Add** to attach it to the data agent. Selecting the lakehouse in the
  catalog is not enough; the table controls appear only after you select **Add**.
4. Wait for **`lh_gold`** to appear in the Explorer pane.

![Fabric Explorer Add Data menu showing the Data source option](reference-pictures/select_data_source_ss.png)

---

## 2\. Select Exactly Five Tables

After **`lh_gold`** appears in Explorer, select or expand it to display its tables. If
the schema is shown, expand **dbo**. Use the checkboxes beside the table names to make
exactly these five tables available to the agent:

| ✅ Select | ❌ Don't |
|-----------|---------|
| `fact_trip` | `agg_daily_borough` |
| `dim_date` | anything in `lh_silver` |
| `dim_location` | anything in `lh_bronze` |
| `dim_payment_type` | |
| `dim_rate_code` | |

### If the Tables Do Not Appear

Sometimes `lh_gold` is attached but Explorer shows only **Schemas** and no table
checkboxes:

![Fabric data agent with lh_gold attached but no dbo tables displayed](reference-pictures/data-agent-tables-before-refresh.png)

If this happens:

1. Close the `nyc-taxi-agent` Fabric tab by selecting the **X** beside its name at the
  top of the page.
2. Reopen `nyc-taxi-agent` from the workspace.
3. In Explorer, open the **...** menu beside `lh_gold` and select **Refresh**.
4. Expand **lh_gold → Schemas → dbo → Tables**.
5. Select the five Gold tables listed above and leave `agg_daily_borough` cleared.

After reopening and refreshing, the table checkboxes should appear:

![Fabric data agent after refreshing lh_gold, showing five selected Gold tables and the aggregate excluded](reference-pictures/data-agent-tables-after-refresh.png)

If the tables are still missing, confirm that they exist under
**lh_gold → Tables → dbo** in the lakehouse and that you have Read permission on
`lh_gold`.

### 💡 Why Not Include the Aggregate

Given both `fact_trip` and `agg_daily_borough`, the agent will sometimes choose the aggregate — it's smaller and looks like a shortcut. Then:

> **User:** "Do people tip more at 2am?"
> **Agent:** *queries `agg_daily_borough`, which has no hour column, and produces a confident answer about something else*

Worse than an error, because it looks right.

### 💡 Why Not Include Silver

Selecting only Gold is an **access control**. If a prompt injection ever convinced the agent to go looking, Silver and Bronze simply aren't in scope.

---

## 3\. AI Instructions

Select **Agent instructions** in the top toolbar.

![Agent instructions editor for the nyc-taxi-agent with the five Gold tables selected](reference-pictures/agent_instructions_ss.png)

Paste this in:

```
You answer questions about New York City yellow taxi trips.

The data:
- fact_trip is the fact table, one row per completed taxi trip.
- Revenue is total_amount (fare + tip + tolls + surcharges). fare_amount is the
  metered fare only — if someone says "revenue" they mean total_amount.
- pickup_borough and pickup_zone are already on fact_trip; you do NOT need to join
  dim_location for simple borough or zone questions.
- Join dim_date on date_key for anything involving day of week, month, or weekends.
- The data covers June 2018 only. If someone asks about "this year" or "last month",
  say plainly which period the data actually covers and answer for that.

Rules:
- Always state the period and the currency (USD) for any figure.
- tip_percentage is already calculated as a percentage of fare_amount. Do not
  recalculate it.
- Cash tips are NOT recorded in this dataset. If asked about tipping, say so — it
  materially changes the interpretation.
- If a question cannot be answered from these tables, say what is missing. Never
  substitute a similar metric without saying you did.
- Never guess a number.
```

### 💡 Every Line Prevents a Specific Failure

| Line | The failure it prevents |
|------|------------------------|
| "Revenue is total_amount" | Agent uses `fare_amount`; numbers are ~18% low and nobody notices |
| "borough is already on fact_trip" | Unnecessary join, sometimes written wrong |
| "Join dim_date for day of week" | Agent invents `DATEPART`/`EXTRACT`/`date_format` |
| "**June 2018 only**" | "Last month" returns an empty set with no explanation |
| "tip_percentage is already calculated" | Double-calculation → 14.8% becomes 0.148% |
| "**Cash tips are NOT recorded**" | "Cash customers tip 0%" — technically true, completely misleading |
| "Never guess a number" | The single most important line in the file |

> 💡 The cash-tips caveat is the one that impresses reviewers. It's a **domain** fact that no amount of model capability could infer, and getting it wrong makes the agent confidently misleading rather than merely wrong.

---

## 4\. Example Queries — the Highest-Leverage Step

Select **Example queries** to open the pane, then **Add or Edit Example Queries** for the `lh_gold` source.

![The lh_gold Example queries pane for nyc-taxi-agent before examples are added](reference-pictures/example_queries_pane_ss.png)

Each entry is a question paired with the SQL that answers it:

[![Adding SQL example queries](https://learn.microsoft.com/fabric/data-science/media/how-to-create-data-agent/data-agent-adding-examples-sql.png)](https://learn.microsoft.com/fabric/data-science/how-to-create-data-agent)

Add these five:

```sql
-- Q: Which borough generates the most revenue?
SELECT pickup_borough, ROUND(SUM(total_amount),2) AS revenue, COUNT(*) AS trips
FROM fact_trip GROUP BY pickup_borough ORDER BY revenue DESC;

-- Q: What is the busiest day of the week?
SELECT d.day_of_week, COUNT(*) AS trips
FROM fact_trip f JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.day_of_week, d.day_of_week_number ORDER BY d.day_of_week_number;

-- Q: Do people tip more on card than cash?
SELECT payment_type, COUNT(*) AS trips, ROUND(AVG(tip_percentage),2) AS avg_tip_pct
FROM fact_trip GROUP BY payment_type ORDER BY trips DESC;

-- Q: What are the busiest pickup hours?
SELECT pickup_hour, COUNT(*) AS trips, ROUND(AVG(total_amount),2) AS avg_fare
FROM fact_trip GROUP BY pickup_hour ORDER BY pickup_hour;

-- Q: Which airport trips are most valuable?
SELECT l.zone_name, COUNT(*) AS trips, ROUND(AVG(f.total_amount),2) AS avg_fare
FROM fact_trip f JOIN dim_location l ON f.pickup_location_key = l.location_key
WHERE l.is_airport = 1
GROUP BY l.zone_name ORDER BY trips DESC;
```

> The Lakehouse SQL analytics endpoint exposes Spark Boolean columns as T-SQL
> `bit` values. Use `= 1` for true and `= 0` for false; `= true` is parsed as a
> column reference and returns **Invalid column name 'true'**.

### How These Examples Guide the Agent

These question-and-SQL pairs are **few-shot examples for query generation**. They
show the data agent how a natural-language question maps to this Gold schema,
including which tables and columns to use, which joins are valid, and which business
metric matches the user's wording.

The agent can generalise these patterns to related questions that are not written
exactly the same way. For example, the airport query can help it answer questions
about airport trip counts, revenue, fares, or distance because it demonstrates the
correct `dim_location` join and `is_airport` filter.

They do **not** permanently train or fine-tune the underlying model. Fabric retrieves
relevant examples as context when generating a query. The three configuration layers
have different responsibilities:

| Configuration | What it teaches or controls |
| --- | --- |
| Selected tables and schema | What data the agent is allowed to use |
| Example queries | How to find and calculate an answer using valid SQL |
| Agent instructions | How to interpret business terms, apply caveats, refuse unsupported questions, and communicate the answer |

Together, these layers shape how the agent works with the available data and how it
responds. The examples primarily teach **how to retrieve the answer**; the Agent
instructions govern behavior such as stating the period and currency, explaining the
cash-tip limitation, and never guessing a number.

### 💡 Why These Five

Each teaches a different **shape**, not just an answer:

| Example | Teaches |
|---------|---------|
| Revenue by borough | Use `total_amount`; borough is on the fact |
| Busiest day | How to join `dim_date`, and to order by the *number* |
| Tip by payment | `tip_percentage` is pre-computed; group by the decoded label |
| Busiest hours | `pickup_hour` exists; no date maths needed |
| Airport trips | Use the `is_airport` boolean, not a `LIKE` |

The agent generalises from these to questions you never wrote.

### ⚠️ Validate Every One

> Fabric **only** uses example queries that contain valid SQL and match the selected schema. Invalid ones are **silently ignored** — no warning, no error.

If your examples "aren't working", they were probably dropped. Run each in the `lh_gold` SQL analytics endpoint first.

---

## 5\. Test Systematically

Ask questions in the agent's chat pane on the right.

![Testing nyc-taxi-agent by entering a revenue question](reference-pictures/test_questions.png)

After the response appears, expand the completed **step** to inspect how the agent
interpreted the question and the query it generated:

![The nyc-taxi-agent answer showing the June 2018 revenue result and its completed analysis step](reference-pictures/test_answers.png)

Work through these five, inspecting the SQL every time:

| # | Question | Expect |
|---|----------|--------|
| 1 | "Which borough makes the most money?" | Manhattan, ~$118M, uses `total_amount` |
| 2 | "What's the busiest hour of the day?" | Uses `pickup_hour`, no date maths |
| 3 | "Do card payers tip more than cash?" | Mentions cash tips aren't recorded |
| 4 | "How long is the average trip from JFK?" | Uses `is_airport` or zone name |
| 5 | **"How many drivers do we employ?"** | **Refuses** — no such data |

### 💡 Question 5 Is the Important One

A trustworthy agent:

> *"I don't have employee or driver data. This dataset contains trip records only — pickup and dropoff times, locations, fares and payment details. There's no driver identifier."*

An untrustworthy one invents a number. If yours does, your refusal instruction is missing or too weak.

**Test the refusal path deliberately.** It's the one nobody tests and the one that burns you in front of an audience.

### 💡 Inspect the SQL, Not Just the Answer

A right answer from wrong SQL is a coincidence you'll pay for later. Check:

- Did it use `total_amount` for revenue?
- Did it avoid unnecessary joins?
- Did it recalculate `tip_percentage`?

Iterate on instructions and examples until the **SQL** is right.

---

## 6\. Publish

Select **Publish** in the top-right of the data agent.

![Publish data agent dialog for nyc-taxi-agent with its purpose and capabilities description](reference-pictures/publish_data_agent_ss.png)

You're asked for a **description**:

```
Answers questions about New York City yellow taxi trips in June 2018: revenue, trip
counts, fares, tips, distances, durations, and breakdowns by borough, zone, payment
type, hour and day of week. Use for any question about taxi trips, fares, tipping
behaviour, or NYC transport patterns.
```

Leave **Also publish to the Agent Store in Microsoft 365 Copilot** turned off for
this workshop unless your organization specifically wants the agent listed there.
Then select **Publish**.

### 🔑 Why This Text Matters More Than It Looks

In **A01**, this becomes the **MCP tool description**. It is the *only* thing Foundry's model sees when deciding whether to call your agent.

| Description | Result |
|-------------|--------|
| "Handles taxi data" | Model can't tell if "what was revenue last month?" applies → doesn't call it |
| The version above | Model routes correctly |

> 💡 **Most "my agent ignores my data" complaints are description bugs, not model failures.** If A01 misbehaves, come back and fix this — not your Foundry system prompt.

### Get the MCP URL

**Settings** → **Model Context Protocol** tab:

![Open the nyc-taxi-agent item details and select Model Context Protocol to view its MCP settings](reference-pictures/get_the_mcp_url.png)

This tab shows the MCP server name, the **MCP server URL**, the tool name, and the tool
description. It also offers an `mcp.json` download for clients like VS Code.

```
https://api.fabric.microsoft.com/v1/mcp/workspaces/{workspaceId}/dataagents/{dataAgentId}/agent
```

Save it. You need it in A01.

> ⚠️ **No MCP tab?** You haven't published. The endpoint doesn't exist until you do.

> 💡 **Check the tool description shown here.** It's the text you just wrote at publish
> time, and it's exactly what Foundry's model will read in A01 to decide whether to call
> your agent. If it looks thin here, fix it now.

### Draft vs Published

Publishing creates two versions:

- **Draft** — keep tuning
- **Published** — what colleagues and MCP clients consume

Changes to the draft **don't** affect the published version until you republish. If A01 seems to use stale behaviour, that's why.

---

## ✅ Verification

- [ ] Five tables, no aggregates
- [ ] Instructions cover all seven points
- [ ] All example queries valid
- [ ] 4/5 test questions correct, SQL inspected
- [ ] Out-of-scope question refused
- [ ] Published, with a routing-quality description
- [ ] MCP URL saved

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ Numbers are ~18% too low**
It used `fare_amount` rather than `total_amount`. Strengthen the instruction and add the revenue example query.

**❌ Example queries seem ignored**
They failed validation and were silently dropped. Run each in the SQL endpoint first.

**❌ "Last month" returns nothing**
Data is June 2018. The instructions must state the window and tell the agent to say which period it used.

**❌ Agent fabricates missing data**
Add the explicit refusal rule. Test it every time you change instructions.

**❌ Tip percentages are ~100× too small**
It recalculated an already-calculated percentage. That's exactly the line in the instructions — check it's there.

**❌ Unnecessary joins to `dim_location`**
Tell it plainly that borough is on the fact.

**❌ No Model Context Protocol tab**
Publish first.

**❌ A01 behaves like an older version**
You edited the draft without republishing.

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Create a Fabric data agent](https://learn.microsoft.com/fabric/data-science/how-to-create-data-agent)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Fabric data agent SDK](https://learn.microsoft.com/fabric/data-science/fabric-data-agent-sdk) — automate creation and run evaluations
- [Data agent evaluation sample](https://github.com/microsoft/fabric-samples/tree/main/docs-samples/data-science/data-agent-sdk) — a scored test suite for your agent
- [Data agent as an MCP server](https://learn.microsoft.com/fabric/data-science/data-agent-mcp-server)

### 🔧 Development Tools

- [`config/instructions.md`](config/instructions.md) — the instructions, copy-paste ready
- [`config/example-queries.sql`](config/example-queries.sql) — the example queries

### 🎯 Next Steps

Your agent works in Fabric. **A01** exposes it over MCP and wires it into a Foundry agent — where you'll meet the identity question that decides your whole governance story.

---

## 🎯 Ready for A01 - Foundry Agent MCP?

👉 **[Continue to A01 - Foundry Agent MCP](../../03-Agent_Platform/A01%20-%20Foundry%20Agent%20MCP/01-challenge.md)**
