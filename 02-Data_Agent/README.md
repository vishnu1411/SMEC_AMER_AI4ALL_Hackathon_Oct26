# 🗓️ Track 2: Data Agent

**The serving layer.** Put a conversational, natural-language interface on the Gold star
schema you built in Track 1 — and publish it as an MCP endpoint that anything can consume.

## 📚 Challenges

| # | Challenge | Time | You Build | When |
|---|-----------|------|-----------|------|
| **F01** | [Express Setup](F01%20-%20Express%20Setup/01-challenge.md) | 15 min | The Gold layer, via one notebook | ⚠️ **Only if you skipped D01–D04** |
| **F02** | [Fabric Data Agent](F02%20-%20Fabric%20Data%20Agent/02-challenge.md) | 60 min | Published NL-to-SQL agent over Gold, exposed as an MCP server | Everyone |

**Prerequisite:** either [Track 1](../01-Data_Platform/README.md) complete, **or** F01.

### 🧭 Which path are you on?

```
  Did Track 1 (D01-D04)?  ─── yes ──▶  skip F01  ─────────▶  F02
                          ─── no  ──▶  F01 (15 min)  ─────▶  F02
```

F01 produces the **identical Gold schema** Track 1 does — same tables, same column names
— so F02 works unchanged either way. The one difference: F01 loads a 7-day slice rather
than the full month, which you must reflect in the F02 instructions.

> 💡 **Skipping Track 1?** Read
> [D04's challenge](../01-Data_Platform/D04%20-%20Gold%20Star%20Schema/04-challenge.md)
> before F02. Ten minutes, and it explains why the schema is shaped the way it is —
> the biggest single factor in whether your agent writes correct SQL.

---

## 🎯 Why This Is Its Own Track

The Fabric data agent sits exactly on the seam between the data platform and the agent
platform, and it belongs to **neither** cleanly.

```
  TRACK 1                    TRACK 2                    TRACK 3
  Data Platform              Data Agent                 Agent Platform
  ───────────────            ───────────────            ───────────────
  Fabric notebooks           Fabric portal              Foundry + Python
  Spark, Delta               NL-to-SQL config           MCP, identity, RLS

  produces:                  produces:                  produces:
  a star schema              a published MCP endpoint   a governed agent
                             + a capability description

  "here are the tables"      "here is a URL and         "here is something
                              what it can answer"        safe to give a user"
```

**It's a Fabric item**, built in the Fabric portal on Fabric capacity — so it isn't
Azure/Foundry work.

**But it isn't data engineering either.** No Spark, no Delta, no pipelines. It's
configuration: which tables, what the columns *mean*, and what good SQL looks like.

### The handoff this creates

This is the real reason to separate it. At the end of Track 2 you hand over:

```
https://api.fabric.microsoft.com/v1/mcp/workspaces/{ws}/dataagents/{da}/agent
+ "Answers questions about NYC yellow taxi trips in June 2018: revenue, trips, fares…"
```

**A URL and a capability statement.** Whoever builds the Foundry agent in Track 3 never
needs to see your schema, learn that revenue is `total_amount`, or know that cash tips
aren't recorded. That's a clean interface — and clean interfaces are the point of
having layers at all.

Compare the alternative: ending Track 1 at Gold and handing someone a star schema they
must learn before they can configure anything.

---

## 🧠 Who Should Do This Track

Whoever built Gold. The three things that determine quality here are all **data**
knowledge:

| Decision | Needs to know |
|----------|---------------|
| Which five tables to select | Which are the fact and conformed dimensions |
| What the instructions say | That revenue is `total_amount`, that cash tips aren't recorded |
| What the example queries look like | How to join `dim_date`, when to use `is_airport` |

An AI engineer who didn't build the warehouse cannot write those well. That's the
argument for this track existing.

---

## 💡 The Counter-Intuitive Lesson

Almost none of the agent's accuracy comes from the AI:

| Input | Impact | Who controls it |
|-------|--------|-----------------|
| **Selected tables** | 🔴 High — schema is context, context is a budget | You |
| **AI instructions** | 🔴 High — prevents the known failure modes | You |
| **Example queries** | 🔴 Highest — few-shot beats prompt tuning | You |
| **Gold schema quality** | 🔴 High | You (Track 1) |
| The underlying model | 🟡 Modest | Microsoft |

> 💡 If the agent writes bad SQL, the fix is almost never "a better model". It's your
> instructions, your example queries, or your schema.

---

## 🔑 The Output That Matters Most

At publish time you write a **description**. It becomes the **MCP tool description** —
the only thing Foundry's model reads in Track 3 when deciding whether to call your agent
at all.

- ❌ *"Handles taxi data"* — routes nothing
- ✅ *"Answers questions about NYC yellow taxi trips in June 2018: revenue, trip counts, fares, tips… Use for any question about taxi trips, fares, tipping behaviour, or NYC transport patterns."*

> Most "my agent ignores my data" complaints in Track 3 are description bugs written
> here. Get it right now and Track 3 works first time.

---

## 🔐 Governance in This Track

| Control | How |
|---------|-----|
| **Least privilege** | Select only Gold. Silver and Bronze are out of scope, so a prompt injection can't reach raw data |
| **Refusal behaviour** | Instructions must make the agent say "I don't have that" rather than invent a number |
| **Inherited permissions** | The agent has no data access of its own — Fabric authorizes the bearer token's principal. A02 proves RLS with two direct user-token calls; A01's copied Foundry credential remains one shared workshop identity. |

---

## 🎯 Next

👉 **[Start F02 - Fabric Data Agent](F02%20-%20Fabric%20Data%20Agent/02-challenge.md)**

Then continue to **[Track 3: Agent Platform](../03-Agent_Platform/README.md)**.
