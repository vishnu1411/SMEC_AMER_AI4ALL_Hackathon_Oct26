"""
verify_rls.py — prove row-level security through the Fabric data agent MCP endpoint.

    python scripts/verify_rls.py --question "how many trips and what was total revenue?"

WHAT IT DOES
------------
Asks the SAME question through the published Fabric data agent MCP endpoint as whoever
you are currently signed in as, then records the identity and the answer. This bypasses
the Foundry key-based connection, which stores one copied workshop token. Sign in as a
second user, run it again, and compare.

Different answers to an identical question = RLS is working.
Identical answers = either both users have the same grants, or you are using a
shared service principal and RLS did nothing.

That second case is the dangerous one, because the answers still look correct.
This script names it explicitly.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

# Reuse the A01 modules rather than duplicating the MCP client.
A01_SRC = pathlib.Path(__file__).resolve().parents[2] / "A01 - Foundry Agent MCP" / "src"
sys.path.insert(0, str(A01_SRC))

try:
    from auth import whoami
    from config import ConfigError, settings
    from fabric_mcp import FabricDataAgentMCP, diagnose
except ImportError as e:
    print(f"Could not import the A01 modules: {e}")
    print(f"Expected them at: {A01_SRC}")
    print("Complete A01 first, then run this script from the A01 folder.")
    raise SystemExit(2) from e

RESULTS = pathlib.Path("rls-evidence.json")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "-q", "--question",
        default="How many trips were there, and what was the total revenue?",
        help="the question to ask as the current user",
    )
    ap.add_argument("--reset", action="store_true", help="start a fresh evidence file")
    args = ap.parse_args()

    if args.reset and RESULTS.exists():
        RESULTS.unlink()

    print("=" * 74)
    print("RLS VERIFICATION")
    print("=" * 74)

    try:
        settings.require_fabric()
    except ConfigError as e:
        print(f"config error: {e}")
        print("Copy F02's .env, or set FABRIC_MCP_URL.")
        return 2

    # 1. who are we?
    principal = whoami(settings)
    print(f"\nacting as   : {principal.label()}")
    print(f"tenant      : {principal.tenant}")

    if not principal.is_user:
        print("\n  !! SHARED SERVICE PRINCIPAL DETECTED")
        print("     Per-user row-level security will NOT apply. Every caller sees")
        print("     the same rows, and the answers will still look correct — which")
        print("     is exactly why this failure goes unnoticed.")
        print("     Set AUTH_MODE=user and run `az login` as a mapped test user.")

    # 2. ask
    print(f"\nquestion    : {args.question}")
    client = FabricDataAgentMCP(settings)
    result = client.ask_sync(args.question)

    if not result.ok:
        print(f"\nFAILED: {result.error}\n")
        print(diagnose(result.error))
        print("\n  NOTE: a 403 here may be RLS working CORRECTLY — if this user")
        print("        genuinely has no access to any rows.")
        return 1

    print(f"answered in : {result.latency_ms} ms\n")
    print(result.answer)

    # 3. accumulate evidence
    evidence = []
    if RESULTS.exists():
        try:
            evidence = json.loads(RESULTS.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            evidence = []

    evidence.append({
        "principal": principal.label(),
        "is_delegated": principal.is_user,
        "question": args.question,
        "answer": result.answer,
        "latency_ms": result.latency_ms,
    })
    RESULTS.write_text(json.dumps(evidence, indent=2), encoding="utf-8")

    # 4. compare
    print("\n" + "=" * 74)
    print(f"EVIDENCE  ({len(evidence)} run(s))  ->  {RESULTS}")
    print("=" * 74)
    for e in evidence:
        print(f"\n  {e['principal']}")
        print(f"    {e['answer'][:160]}")

    if len(evidence) < 2:
        print("\n  Run again as a DIFFERENT user to compare.")
        print("    az login --username <other.user@contoso.com>")
        print("    python scripts/verify_rls.py")
        return 0

    principals = {e["principal"] for e in evidence}
    answers = {e["answer"].strip() for e in evidence}

    print("\n" + "-" * 74)
    if len(principals) < 2:
        print("  Only one distinct identity so far. Sign in as another user and re-run.")
    elif len(answers) > 1:
        print("  ✅ DIFFERENT ANSWERS from DIFFERENT IDENTITIES.")
        print("     Row-level security is applying at the data source.")
        print("     Nothing in the application filtered anything — Fabric did.")
        print("\n     📸 This is your demo. Screenshot the two answers side by side.")
    else:
        print("  ⚠️  IDENTICAL ANSWERS from different identities.")
        print("     Either both users have the same grants, or RLS is not applying.")
        print("     Check:")
        print("       • Is the security policy STATE = ON?")
        print("       • Does sec.borough_access match what USER_NAME() returns?")
        print("       • Is one user in CityWideLeadership?")
        print("       • Are you using a shared service principal?")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
