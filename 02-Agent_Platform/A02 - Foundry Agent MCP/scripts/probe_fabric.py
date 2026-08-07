"""
probe_fabric.py — prove the Fabric data agent MCP endpoint works BEFORE involving Foundry.

Run this first. Always. It isolates half the system, so when something breaks later you
already know which half is healthy.

    python scripts/probe_fabric.py                      # connectivity + tool discovery
    python scripts/probe_fabric.py -q "top 5 products by revenue last quarter"
    python scripts/probe_fabric.py --whoami             # which identity will Fabric see?
    python scripts/probe_fabric.py --verbose            # full traceback on failure
"""

from __future__ import annotations

import argparse
import pathlib
import sys
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from auth import whoami  # noqa: E402
from config import ConfigError, settings  # noqa: E402
from fabric_mcp import FabricDataAgentMCP, diagnose, mcp_sdk_generation, unwrap  # noqa: E402
from governance import AuditLog, AuditRecord, Policy, init_tracing, span, tracing_mode  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-q", "--question", help="ask the data agent a question")
    ap.add_argument("--whoami", action="store_true", help="show which identity will reach Fabric")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--trace-console", action="store_true", help="print OTel spans to stdout")
    args = ap.parse_args()

    print("=" * 74)
    print("FABRIC DATA AGENT - MCP PROBE")
    print("=" * 74)
    try:
        print(settings.describe())
    except ConfigError as e:
        print(f"\nconfig error: {e}")
        return 2

    init_tracing(settings.appinsights_conn, console=args.trace_console)
    print(f"  mcp sdk        : {mcp_sdk_generation()}")
    audit = AuditLog(settings.audit_path)
    policy = Policy()

    # -- identity ---------------------------------------------------------
    print("\n[1/3] identity")
    try:
        p = whoami(settings)
    except Exception as e:
        print(f"  FAILED to acquire a token: {e}")
        print("  -> run `az login`, or set AUTH_MODE=spn with the three AZURE_* variables.")
        return 1
    print(f"  Fabric will see: {p.label()}")
    print(f"  tenant         : {p.tenant}")
    if not p.is_user:
        print("  ! SHARED identity. Per-user RLS will NOT apply. Fine for a job, not for a chat surface.")
    else:
        print("  + delegated identity. Fabric RLS/OLS applies as this user.")
    if args.whoami:
        return 0

    # -- connectivity + discovery -----------------------------------------
    print("\n[2/3] connect and discover tools")
    try:
        client = FabricDataAgentMCP(settings)
    except ConfigError as e:
        print(f"  config error: {e}")
        return 2

    try:
        with span("fabric.mcp.list_tools", **{"fabric.principal": p.label()}):
            tools = client.list_tools_sync()
    except Exception as e:
        err = unwrap(e)
        print(f"  FAILED: {err}\n")
        print(diagnose(err))
        if args.verbose:
            traceback.print_exc()
        audit.write(AuditRecord(caller=p.label(), fabric_principal=p.label(), outcome="error", error=err))
        return 1

    print(f"  connected. {len(tools)} tool(s) advertised:")
    for t in tools:
        print(f"    name        : {t.name}")
        print(f"    question arg: {t.question_arg}")
        desc = (t.description or "").strip()
        print(f"    description : {desc[:200] or '(EMPTY)'}")
        if len(desc) < 40:
            print("    ! The description is thin. Orchestrators use it to decide WHEN to call this")
            print("      agent - a vague description is the #1 cause of 'my agent ignores my data'.")
            print("      Fix it in Fabric: data agent -> description, then republish.")

    if not args.question:
        print("\n[3/3] skipped (pass -q \"...\" to ask a question)")
        print("\nOK - the endpoint is live and the tool is discoverable.")
        return 0

    # -- query -------------------------------------------------------------
    print(f"\n[3/3] ask: {args.question}")
    decision = policy.check_question(args.question)
    if not decision.allowed:
        print(f"  BLOCKED by policy: {decision.reason}")
        audit.write(
            AuditRecord(
                caller=p.label(), fabric_principal=p.label(), question=args.question,
                outcome="policy_blocked", policy_flags=decision.flags, error=decision.reason,
            )
        )
        return 1

    with span("fabric.mcp.ask", **{"fabric.principal": p.label(), "question.length": len(args.question)}) as s:
        result = client.ask_sync(args.question)
        if s is not None:
            s.set_attribute("outcome", "ok" if result.ok else "error")
            s.set_attribute("latency_ms", result.latency_ms)

    answer_flags = policy.scan_answer(result.answer).flags if result.ok else []
    audit.write(
        AuditRecord(
            caller=p.label(),
            fabric_principal=result.principal,
            question=args.question,
            tool_called=result.tool_name,
            outcome="ok" if result.ok else "error",
            latency_ms=result.latency_ms,
            answer_chars=len(result.answer),
            answer_preview=result.answer[:300],
            policy_flags=decision.flags + answer_flags,
            error=result.error,
        )
    )

    if not result.ok:
        print(f"  FAILED ({result.latency_ms}ms): {result.error}\n")
        print(diagnose(result.error))
        if args.verbose:
            traceback.print_exc()
        return 1

    print(f"  answered in {result.latency_ms}ms via tool {result.tool_name!r}\n")
    print(result.answer)
    if answer_flags:
        print(f"\n  ! policy flags on the answer: {answer_flags}")
    print(f"\n  audited -> {settings.audit_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
