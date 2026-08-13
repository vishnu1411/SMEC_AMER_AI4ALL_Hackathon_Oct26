# 🏆 A02 - Governance & Security: Solution Walkthrough

## 📖 Objective

Prove the Fabric data boundary: row-level security enforced at the data source, direct
MCP calls demonstrated with two users, the A01 Foundry identity limitation documented,
and tracing and audit separated and working.

### ⏱️ Estimated Time

**45 minutes**

---

## 🧩 Challenge Steps & Outcomes

## 1\. Implement Row-Level Security

Open the **SQL analytics endpoint** on `lh_gold` and run [`sql/01-row-level-security.sql`](sql/01-row-level-security.sql).

The four pieces:

```sql
-- 1. Who can see what
CREATE TABLE sec.borough_access (user_principal VARCHAR(200), borough VARCHAR(50));
INSERT INTO sec.borough_access VALUES
  ('manhattan.analyst@contoso.com', 'Manhattan'),
  ('brooklyn.analyst@contoso.com',  'Brooklyn');

-- 2. The predicate
CREATE FUNCTION sec.fn_borough_filter(@borough AS VARCHAR(50))
RETURNS TABLE WITH SCHEMABINDING
AS RETURN
  SELECT 1 AS ok
  WHERE EXISTS (
      SELECT 1 FROM sec.borough_access a
      WHERE a.user_principal = USER_NAME() AND a.borough = @borough
  )
  OR IS_ROLEMEMBER('CityWideLeadership') = 1;   -- 3. escape hatch

-- 4. Apply it
CREATE SECURITY POLICY sec.BoroughFilter
ADD FILTER PREDICATE sec.fn_borough_filter(pickup_borough) ON dbo.fact_trip
WITH (STATE = ON);
```

### 💡 Why `WITH SCHEMABINDING`

It stops anyone dropping or altering `sec.borough_access` while the policy depends on it. Without it, a well-meaning cleanup silently disables your security boundary.

### 💡 Why the Escape Hatch

Without `IS_ROLEMEMBER('CityWideLeadership')`, nobody can see the whole picture — not the CFO, not you. Every real RLS design needs a deliberate, auditable way to see everything. Deliberate is the key word: it's a named role, not a special-cased account.

### 💡 Why This Works With the Agent at All

The data agent doesn't implement any of this. It generates SQL and Fabric executes it
as the principal represented by the MCP bearer token. The RLS predicate applies at
execution time, in the engine.

That's the property that makes the whole architecture defensible: **the agent cannot bypass a control it doesn't participate in.**

---

## 2\. Verify in SQL First

```sql
EXECUTE AS USER = 'manhattan.analyst@contoso.com';
SELECT COUNT(*) AS trips, ROUND(SUM(total_amount),2) AS revenue FROM dbo.fact_trip;
REVERT;

EXECUTE AS USER = 'brooklyn.analyst@contoso.com';
SELECT COUNT(*) AS trips, ROUND(SUM(total_amount),2) AS revenue FROM dbo.fact_trip;
REVERT;
```

### Expected Outcome

| User | trips | revenue |
|------|-------|---------|
| manhattan.analyst | 7,821,044 | 118,240,552.31 |
| brooklyn.analyst | 241,908 | 5,421,776.02 |

### 💡 Test the Boundary Before Testing Through Abstraction

If RLS doesn't work here, it cannot work through the agent — and you'd spend an hour blaming MCP, tokens or the model. Two minutes of SQL eliminates three layers of doubt.

This is the same principle as `probe_fabric.py` in A01: **isolate the failure surface**.

---

## 3\. Demonstrate Through the Direct MCP Client

From the A01 folder, sign in as the first mapped user and run:

```bash
python "../A02 - Governance and Security/scripts/verify_rls.py" --reset
```

Sign in as the second mapped user, then run the same command without `--reset`:

```bash
python "../A02 - Governance and Security/scripts/verify_rls.py"
```

The script asks the identical question through the published Fabric data agent MCP
endpoint and records the token principal with the answer.

**Manhattan analyst:**
> There were 7,821,044 trips with total revenue of $118,240,552.31 in June 2018.

**Brooklyn analyst:**
> There were 241,908 trips with total revenue of $5,421,776.02 in June 2018.

### 📸 This Is Your Money Slide

Same question. Same agent. Same prompt. **Different data.**

No `if` statement. No filtering logic in the application. No prompt engineering. Fabric filtered at the data source based on who was asking.

> 💡 **Why this is worth 30 seconds of a security review:** most agent demos use a shared service principal and return every row to everyone. The answers look right, so nobody notices. Showing the opposite — provably — is the single most convincing thing you can do.

### Verify Each Direct Identity

```bash
python scripts/probe_fabric.py --whoami
```

```
Fabric will see: user:brooklyn.analyst@contoso.com
+ delegated identity. Fabric RLS/OLS applies as this user.
```

If it says `spn:`, the direct client is using one application identity rather than the
signed-in user. Set `AUTH_MODE=user`, sign in as the intended mapped user, and retry.

> ⚠️ This proves the Fabric MCP endpoint and RLS behavior directly. It does not prove
> per-user passthrough through the A01 Foundry key-based connection.

---

## 4\. Verify the Foundry Identity Boundary

The A01 prompt agent references `fabric-agent-mcp-client`, a key-based project
connection containing the token copied during setup. Agent Service retrieves that
stored value and sends it on every MCP request. `run_once()` does not replace it.

Record the principal from `probe_fabric.py --whoami` when minting that token. That is
the principal Fabric sees for every playground user until the connection credential is
changed or expires.

This is acceptable for a single-participant workshop. It is not per-user identity
passthrough. For a shared production application, choose either a managed workload
identity with an intentionally shared data view or delegated OBO/supported passthrough
that preserves each user's Fabric authorization. Design that flow in
[From Playground to a Production App](../A01%20-%20Foundry%20Agent%20MCP/02-optional-challenge.md).

### Test the Refusal Path

If the copied token belongs to the Brooklyn analyst, ask:

```
"What was the revenue in Manhattan?"
```

**Correct behaviour:**
> I don't have data for Manhattan. The trips available to me cover Brooklyn only.

**Incorrect:** inventing a Manhattan figure, or quietly answering with Brooklyn's number labelled as Manhattan.

This is why the A01 Foundry instructions include:

> *"If the tool returns an authorization error, tell the user plainly... Do NOT attempt to work around it... The access boundary is intentional."*

Without that line a helpful model may try to be resourceful — rephrase, re-query, or
answer from general knowledge. All three undermine the boundary; the last does it
silently. This tests refusal for the **stored token owner**, not for whichever user has
opened the playground.

---

## 5\. Enable Tracing

```bash
# .env
APPLICATIONINSIGHTS_CONNECTION_STRING=InstrumentationKey=...
```

```bash
python scripts/probe_fabric.py -q "which borough generates the most revenue?"
```

In the Foundry portal's **Tracing** tab (or App Insights → Transaction search), one question produces one trace:

```
fabric.mcp.ask                          4,182 ms
├─ initialize                             312 ms
├─ tools/list                             188 ms
└─ tools/call                           3,650 ms
   └─ fabric.principal = user:brooklyn.analyst@contoso.com
```

### 💡 What Makes a Trace Useful

The **acting principal on every span**. Without it you know a query was slow; with it you know *whose* query was slow, which is what turns a trace into an investigation.

Use `--trace-console` to see the span tree locally without App Insights.

---

## 6\. Review the Audit Log

```bash
python scripts/audit_summary.py
```

```
14 audited events at audit/audit.jsonl
  outcomes  : ok=12, error=1, policy_blocked=1
  identities: user:brooklyn.analyst@contoso.com=6, user:manhattan.analyst@contoso.com=8
```

A single record:

```json
{
  "event_id": "bd946e3d-af57-4f0e-a0c0-7c26a595fffc",
  "ts": "2026-08-07T14:22:31-0500",
  "surface": "cli",
  "caller": "user:brooklyn.analyst@contoso.com",
  "fabric_principal": "user:brooklyn.analyst@contoso.com",
  "question_hash": "a1b2c3d4e5f6a7b8",
  "tool_called": "nyc_taxi_agent",
  "outcome": "ok",
  "latency_ms": 4182,
  "answer_chars": 218,
  "policy_flags": []
}
```

### 💡 Why Audit Is Separate From Tracing

| | Tracing | Audit |
|---|---|---|
| **Audience** | Engineers | Compliance / security |
| **Question** | What happened, how slow? | Who asked what, was it allowed? |
| **Sampled?** | Yes | **Never** |
| **Retention** | Days–weeks | Months–years |

> ⚠️ **If your audit trail is "we have tracing", you have sampled away your evidence.** Traces are for debugging; audit is for reconstructing an incident six months later. Conflating them is a common and expensive mistake.

### 💡 Why `question_hash` and Not Just the Question

The store keeps both by default, but supports redaction. The hash lets you correlate repeat questions without retaining potentially sensitive prompt text — useful when the questions themselves are confidential.

### 💡 The Shared-Identity Warning

`AuditLog.summary()` explicitly flags any query that ran under an `spn:` principal:

```
! queries ran under a SHARED service principal - per-user RLS did NOT apply for those.
```

That warning exists because the failure is otherwise **invisible**. The answers look fine. Only the audit log knows RLS was bypassed.

---

## 7\. Trace the Lineage End to End

Pick one number and walk it back:

| Step | Evidence | From |
|------|----------|------|
| Answer | "$5,421,776.02 across 241,908 trips" | Agent |
| Who asked | `caller`, `fabric_principal` | Audit log (A02) |
| What ran | Generated SQL | Data agent SQL pane (F02) |
| Which rows | RLS predicate on `pickup_borough` | Security policy (A02) |
| The model | `fact_trip` + dimensions | Gold (D04) |
| What was excluded | 271,959 rows, 9 counted rules | Silver (D03) |
| Where it came from | `_source`, `_source_slice` | Bronze (D02) |
| Original | `wasbs://nyctlc@azureopendatastorage...` | Azure Open Datasets |

**Being able to walk that chain in front of a reviewer is the deliverable.** Every layer you built contributes one link.

---

## ✅ Verification

- [ ] RLS policy exists and is `STATE = ON`
- [ ] `EXECUTE AS` shows different counts per user
- [ ] Two direct MCP users → different answers (screenshotted)
- [ ] Foundry's stored MCP principal documented
- [ ] Key-based connection limitation explained accurately
- [ ] Restricted token owner's question reported, not fabricated
- [ ] One correlated trace per question, with principal on spans
- [ ] Audit records the acting Fabric identity
- [ ] `audit_summary.py` runs clean
- [ ] I can walk the lineage chain unaided

---

## 🆘 Troubleshooting

### Common Issues & Solutions

**❌ RLS works in SQL, not through the agent**
First isolate the paths. Run `verify_rls.py` as each mapped user to prove the direct MCP
boundary. The A01 key-based Foundry connection reuses one stored token by design, so
changing playground users does not change the Fabric principal. Per-user behavior in a
shared application requires delegated OBO or supported identity passthrough.

**❌ `USER_NAME()` isn't the UPN**
Inspect what you actually get, then map against it:
```sql
SELECT USER_NAME() AS db_user, SUSER_NAME() AS login, ORIGINAL_LOGIN() AS original;
```

**❌ Both users see everything**
- Policy not `STATE = ON`?
- Mapping table principal names exact?
- One user in `CityWideLeadership`?

**❌ Everyone sees nothing**
Predicate matches nobody. Check borough spelling and case — `'Manhattan'` ≠ `'manhattan'`.

**❌ `Cannot alter table because it is being referenced by object`**
`SCHEMABINDING` doing its job. Drop the policy, alter, recreate.

**❌ No traces appear**
Traces batch. Wait 2–3 minutes. Confirm the connection string and that `azure-monitor-opentelemetry-exporter` is installed.

**❌ Only one user account available**
Use two Entra groups, or `EXECUTE AS USER` in SQL. Say which — it still demonstrates the mechanism.

**❌ Audit file empty**
Check `AUDIT_LOG_PATH` and directory permissions.

### 📞 Support Resources

- 🙋 Coach after **15 minutes**
- 📖 [Row-level security in Fabric](https://learn.microsoft.com/fabric/data-warehouse/row-level-security)
- 📖 [Agent tracing](https://learn.microsoft.com/azure/ai-foundry/how-to/develop/trace-agents-sdk)

---

## 📚 Additional Resources

### 🎓 Advanced Learning

- [Column-level security](https://learn.microsoft.com/fabric/data-warehouse/column-level-security)
- [Dynamic data masking](https://learn.microsoft.com/fabric/data-warehouse/dynamic-data-masking)
- [Purview DSPM for AI](https://learn.microsoft.com/purview/ai-microsoft-purview)
- [Data & Agent Governance Accelerator](https://github.com/microsoft/Data-and-Agent-Governance-and-Security-Accelerator)
- [OpenTelemetry semantic conventions for GenAI](https://opentelemetry.io/docs/specs/semconv/gen-ai/)

### 🔧 Development Tools

- [`sql/01-row-level-security.sql`](sql/01-row-level-security.sql)
- [`scripts/audit_summary.py`](scripts/audit_summary.py)
- [`scripts/verify_rls.py`](scripts/verify_rls.py)

---

## 🎉 You've Finished

From a raw public blob to a governed conversational agent — with lineage, row-level security, tracing and audit you can **demonstrate**, not just claim.

### What You Built

```
Azure Open Data → Bronze → Silver → Gold → Data Agent → MCP → Foundry Agent
                    ↑        ↑        ↑         ↑         ↑         ↑
                 lineage  counted  business  refuses   portable  governed
                           rules    names    to guess  standard   + audited
```

**Go show someone the direct two-user RLS proof — and explain the Foundry connection
boundary without hand-waving.** 🚀
