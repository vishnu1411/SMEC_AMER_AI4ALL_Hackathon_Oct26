"""
audit_summary.py — read the append-only audit log and report what happened.

    python scripts/audit_summary.py
    python scripts/audit_summary.py --tail 20
    python scripts/audit_summary.py --path "../A01 - Foundry Agent MCP/audit/audit.jsonl"

WHY THIS IS SEPARATE FROM TRACING
---------------------------------
Traces answer "what happened, in what order, how slow" — for engineers. They are
sampled and they expire.

Audit answers "who asked what, which identity ran it, and was anything denied" —
for compliance. It must never be sampled and must outlive the incident.

If your audit trail is "we have tracing", you have sampled away the evidence.
"""

from __future__ import annotations

import argparse
import json
import pathlib
from collections import Counter

DEFAULT_PATHS = [
    pathlib.Path("audit/audit.jsonl"),
    pathlib.Path("../A01 - Foundry Agent MCP/audit/audit.jsonl"),
]


def load(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", help="path to audit.jsonl")
    ap.add_argument("--tail", type=int, default=10, help="show the last N events")
    args = ap.parse_args()

    candidates = [pathlib.Path(args.path)] if args.path else DEFAULT_PATHS
    path = next((p for p in candidates if p.exists()), None)
    if path is None:
        print("No audit log found. Looked in:")
        for p in candidates:
            print(f"  {p.resolve()}")
        print("\nRun a query from A01 first: python scripts/probe_fabric.py -q \"...\"")
        return 1

    rows = load(path)
    if not rows:
        print(f"{path} exists but is empty.")
        return 1

    print("=" * 74)
    print("AUDIT SUMMARY")
    print("=" * 74)
    print(f"  source : {path.resolve()}")
    print(f"  events : {len(rows)}")
    if rows:
        print(f"  window : {rows[0].get('ts', '?')}  ->  {rows[-1].get('ts', '?')}")

    outcomes = Counter(r.get("outcome", "?") for r in rows)
    principals = Counter(r.get("fabric_principal", "?") for r in rows)
    tools = Counter(r.get("tool_called") for r in rows if r.get("tool_called"))
    flags = Counter(f for r in rows for f in (r.get("policy_flags") or []))

    print("\n--- outcomes ---")
    for k, v in sorted(outcomes.items(), key=lambda kv: -kv[1]):
        print(f"  {k:<18} {v:>5}")

    print("\n--- identities that reached Fabric ---")
    for k, v in sorted(principals.items(), key=lambda kv: -kv[1]):
        print(f"  {k:<48} {v:>5}")

    # THE WARNING THAT MATTERS.
    # A shared service principal means per-user RLS did nothing — and the failure
    # is otherwise invisible, because the answers still look correct.
    shared = [p for p in principals if p.startswith("spn:")]
    if shared:
        print("\n  !! WARNING: queries ran under a SHARED service principal.")
        print("     Per-user row-level security did NOT apply to those calls.")
        print(f"     Affected principals: {shared}")
    else:
        print("\n  + all recorded MCP calls used user-token principals.")
        print("    Compare distinct mapped users' answers to prove per-user RLS.")

    if tools:
        print("\n--- tools called ---")
        for k, v in tools.most_common():
            print(f"  {k:<32} {v:>5}")

    if flags:
        print("\n--- policy flags raised ---")
        for k, v in flags.most_common():
            print(f"  {k:<32} {v:>5}")

    latencies = [r.get("latency_ms", 0) for r in rows if r.get("latency_ms")]
    if latencies:
        latencies.sort()
        p50 = latencies[len(latencies) // 2]
        p95 = latencies[int(len(latencies) * 0.95) - 1] if len(latencies) > 1 else latencies[0]
        print("\n--- latency ---")
        print(f"  p50 {p50:>7,} ms")
        print(f"  p95 {p95:>7,} ms")
        print(f"  max {max(latencies):>7,} ms")

    print(f"\n--- last {min(args.tail, len(rows))} events ---")
    for r in rows[-args.tail :]:
        mark = "ok " if r.get("outcome") == "ok" else "!! "
        q = (r.get("question") or "")[:46]
        print(f"  {mark}{r.get('ts', '')[:19]}  {r.get('fabric_principal', '?'):<40} {q}")

    denied = [r for r in rows if r.get("outcome") in ("denied", "policy_blocked", "error")]
    if denied:
        print(f"\n--- {len(denied)} denied / blocked / errored ---")
        for r in denied[-5:]:
            print(f"  {r.get('ts', '')[:19]}  {r.get('outcome'):<16} {(r.get('error') or '')[:70]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
