# 🏆 F02 - Fabric Data Agent Challenge: Natural Language Over Governed Data

> ## 📋 Before you start
>
> You need a Gold star schema in a lakehouse called `lh_gold`.
>
> - ✅ **Completed D01–D04?** You're ready. Continue below.
> - ⚠️ **Skipped Track 1?** Do **[F01 — Express Setup](../F01%20-%20Express%20Setup/01-challenge.md)**
>   first. One notebook, ~15 minutes, same Gold layer.
>
> Both paths produce the **identical schema**, so everything below works either way.
>
> ⚠️ **If you came via F01**, it loads a 7-day slice rather than the full month. Use
> *your* actual date range in the instructions below instead of the "June 2018" default,
> or the agent will confidently claim a period it doesn't have.

## 📖 Challenge Overview

Put a conversational AI agent on the Gold star schema you built in D04 — one that turns "which borough makes the most money?" into correct SQL, and refuses to make things up when it can't answer.

The counter-intuitive part: **almost none of the quality comes from the AI.** It comes from three things you control — the tables you select, the instructions you write, and the example queries you provide. Teams that skip those and hope the model figures it out spend the rest of the afternoon confused.

### ⏱️ Estimated Time

**60 minutes**

---

## 🏆 Learning Objectives

- ✅ Create and configure a Fabric data agent over a Gold star schema
- ✅ Write AI instructions that prevent the specific ways NL2SQL goes wrong
- ✅ Use **example queries** (few-shot learning) — the highest-leverage tuning knob available
- ✅ Test systematically, including the questions the agent **should refuse**
- ✅ Publish with a description that doubles as the agent's routing signal in A01

---

## 🛠️ Prerequisites

### Completed Challenges

- ✅ **D04** — `fact_trip` and four dimensions populated in `lh_gold`
- ⚡ **or** [Express Setup](../F01%20-%20Express%20Setup/01-challenge.md) — same Gold layer, one notebook, ~5–10 min

### Azure Requirements

- 🔴 **Paid F2+ capacity** — the data agent item does not exist otherwise
- **Member** or **Admin** on the workspace (Contributor is not enough)

---

## 📐 Architecture Overview

```
                    ┌─────────────────────────────────────┐
   "Which borough   │      🤖 Fabric Data Agent           │
    makes the       │                                     │
    most money?"    │  1. Reads AI instructions           │
        │           │  2. Matches against example queries │
        ▼           │  3. Generates SQL                   │
   ┌─────────┐      │  4. Executes against Gold           │
   │  User   │─────▶│  5. Summarises rows into prose      │
   └─────────┘      └──────────────┬──────────────────────┘
        ▲                          │
        │                          ▼
        │           ┌─────────────────────────────────────┐
        │           │      🥇 lh_gold                     │
        └───────────│  fact_trip, dim_date, dim_location, │
   "Manhattan, at   │  dim_payment_type, dim_rate_code    │
    $118.2M across  │                                     │
    7.8M trips"     │  RLS/OLS enforced HERE (A02)        │
                    └─────────────────────────────────────┘
```

### 🔄 What Actually Determines Quality

| Input | Impact | Who controls it |
|-------|--------|-----------------|
| **Selected tables** | 🔴 High — schema is context, context is a budget | You |
| **AI instructions** | 🔴 High — prevents the known failure modes | You |
| **Example queries** | 🔴 Highest — few-shot beats prompt tuning | You |
| **Gold schema quality** | 🔴 High | You (D04) |
| The underlying model | 🟡 Modest | Microsoft |

---

## 🚀 Challenge Steps

### 1. Create the Data Agent

Create a **Data agent** item in your workspace and point it at **`lh_gold`**.

> ⚠️ If you can't find the item, your capacity isn't F2+. See D01.

### 2. Select Exactly Five Tables

Select **exactly these five**:

```
fact_trip, dim_date, dim_location, dim_payment_type, dim_rate_code
```

**Do not select:**
- ❌ `agg_daily_borough` — invites answers from a summary that can't express the question
- ❌ Anything in Silver or Bronze

> 💡 **Fewer, well-chosen tables produce better SQL than the whole schema.** Every table you add is more schema in the prompt and more chances to pick the wrong one.

### 3. AI Instructions

Instructions exist to prevent the **specific** ways this goes wrong. Yours must cover:

| Must address | Because |
|--------------|---------|
| Which column is "revenue" | `fare_amount` vs `total_amount` — the agent will guess otherwise |
| That borough is already on the fact | Prevents an unnecessary join |
| When `dim_date` is needed | Day-of-week questions |
| **The data covers June 2018 only** | "Last month" is meaningless otherwise |
| `tip_percentage` is pre-calculated | Prevents double-calculation |
| **Cash tips are not recorded** | Materially changes any tipping answer |
| What to do when it can't answer | Prevents fabrication |

> 💡 That cash-tips line is the kind of domain caveat that separates a trustworthy agent from a confident liar. The dataset genuinely doesn't record cash tips — so "cash customers tip 0%" is *technically true and completely misleading*.

### 4. Example Queries — the Highest-Leverage Step

Add **5–10** question/SQL pairs. This is **few-shot learning** and it's the strongest lever you have.

Cover a range of shapes:
- Simple aggregation on the fact
- A join to `dim_date`
- A `GROUP BY` on a decoded label
- A filter using a derived boolean (`is_airport`)

> ⚠️ **Validate every one.** Fabric **silently ignores** example queries that fail validation or don't match the selected schema. A typo means the example does nothing and you are never told.

> 💡 Example queries are supported for lakehouse, warehouse and KQL sources — **not** for Power BI semantic models or ontologies.

### 5. Test Systematically

Ask at least five questions and **inspect the generated SQL each time**:

1. A simple aggregation
2. Something needing `dim_date`
3. Something needing a decoded label
4. Something needing a derived flag
5. **Something the data cannot answer** — e.g. *"how many drivers do we employ?"*

That last one matters most. A good agent says "I don't have that data." A bad one invents a number.

### 6. Publish

Publish, and write the **description** carefully.

> 🔑 **This description becomes the MCP tool description in A01** — the text Foundry's model reads to decide whether to call your agent at all.

State **what it knows** and **when to call it**, in the user's words:

- ❌ *"Handles taxi data"* — routes nothing
- ✅ *"Answers questions about NYC yellow taxi trips in June 2018: revenue, trip counts, fares, tips… Use for any question about taxi trips, fares, tipping behaviour, or NYC transport patterns."*

Then copy the **MCP server URL** from **Settings → Model Context Protocol**.

---

## 🔐 Security & Governance Considerations

**The agent uses the MCP token principal's permissions.** It does not have a separate
data identity. Fabric authorizes the user or service principal represented by the
bearer token on that request. A02 demonstrates this directly with two user tokens;
A01's key-based Foundry connection always reuses its one stored workshop token.

**Least privilege by table selection.** Selecting only Gold means a prompt injection can't reach raw Bronze data. Table selection *is* an access control.

**Refusal is a security property.** An agent that fabricates when it can't answer is worse than no agent — the failure is silent. Test the refusal path deliberately.

**The description is a governance surface.** In A01 an orchestrator uses it to decide routing. A vague description causes an agent to be called for questions it can't answer, producing confident nonsense.

---

## 🛠️ Technology Stack

| Technology | Purpose |
|------------|---------|
| **Fabric data agent** | NL-to-SQL over governed data |
| **Azure OpenAI (managed)** | The model underneath — you don't configure it |
| **SQL analytics endpoint** | How the agent queries Gold |
| **Few-shot learning** | Example queries steering SQL generation |

---

## 🏁 Final Deliverable

A **published** Fabric data agent over the Gold star schema, with instructions, validated example queries, a routing-quality description, and a copied MCP server URL.

---

## 🏁 Final Challenge Checkpoints

- [ ] Data agent created against **`lh_gold`**
- [ ] **Exactly five** tables selected (no aggregates, nothing from Silver/Bronze)
- [ ] AI instructions cover: revenue column, denormalised borough, `dim_date`, **the June 2018 window**, `tip_percentage`, **cash tips not recorded**, refusal behaviour
- [ ] **5–10 example queries**, all showing as **valid**
- [ ] Tested ≥5 questions, SQL inspected each time
- [ ] Out-of-scope question **refused**, not fabricated
- [ ] 4/5 in-scope questions correct
- [ ] **Published**
- [ ] Description states what it knows **and when to call it**
- [ ] MCP server URL copied and saved

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ "There's no Data agent item"**
Capacity below F2, or Free Trial. See D01.

**❌ "I can create lakehouses but not a data agent"**
You're **Contributor**. You need **Member** or **Admin**.

**❌ The agent returns wrong numbers**
Almost always: it used `fare_amount` where you meant `total_amount`. Say so explicitly in the instructions, and add an example query that demonstrates it.

**❌ Example queries "don't seem to do anything"**
They failed validation and were silently dropped. Re-open the pane and check each is marked valid. Run the SQL in the SQL endpoint first if unsure.

**❌ "Last month" gives nonsense**
The data is June 2018 only. The instructions must state this and tell the agent to say which period it used.

**❌ The agent invents answers for missing data**
Your instructions lack an explicit refusal rule. Add: *"If a question cannot be answered from these tables, say what is missing. Never substitute a similar metric without saying you did."*

**❌ It joins `dim_location` when borough is on the fact**
Tell it directly: *"pickup_borough is already on fact_trip; you do NOT need to join dim_location for simple borough questions."*

**❌ Tipping answers look wrong for cash**
Correct — cash tips aren't recorded. That's a data caveat, not a bug. It belongs in the instructions.

**❌ Settings has no "Model Context Protocol" tab**
You haven't **published** yet. The MCP endpoint only exists after publishing.

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Create a Fabric data agent](https://learn.microsoft.com/fabric/data-science/how-to-create-data-agent)
- 📖 [Data agent tenant settings](https://learn.microsoft.com/fabric/data-science/data-agent-tenant-settings)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Data agent concepts](https://learn.microsoft.com/fabric/data-science/concept-data-agent)
- [Fabric data agent Python SDK](https://learn.microsoft.com/fabric/data-science/fabric-data-agent-sdk) — programmatic creation and evaluation
- [Data agent as an MCP server](https://learn.microsoft.com/fabric/data-science/data-agent-mcp-server) — read this before A01
- [ALM for data agents](https://learn.microsoft.com/fabric/data-science/how-to-create-data-agent) — Git integration and deployment pipelines

### 🔧 Development Tools

- Reference config: [`config/`](config/) — instructions and example queries

### 🎯 Next Steps

Your agent works inside Fabric. **A01** connects it to Microsoft Foundry over MCP so any agent — or any MCP client — can use it.

---

## 🎯 Ready for A01 - Foundry Agent MCP?

👉 **[Continue to A01 - Foundry Agent MCP](../../03-Agent_Platform/A01%20-%20Foundry%20Agent%20MCP/01-challenge.md)**
