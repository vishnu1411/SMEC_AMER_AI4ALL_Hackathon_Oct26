"""
setup_foundry_agent.py — create the Foundry agent with the Fabric MCP tool attached.

    python scripts/setup_foundry_agent.py --print      # show the exact config, create nothing
    python scripts/setup_foundry_agent.py --create     # create the agent
    python scripts/setup_foundry_agent.py --create --ask "what were sales last month?"

--print is the useful one at first: it emits the tool JSON, the portal click-path and
the Toolbox curl, so you can wire it by hand and confirm the endpoint before writing
any code against it.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from config import ConfigError, settings  # noqa: E402
from foundry_agent import (  # noqa: E402
    INSTRUCTIONS,
    mcp_tool_definition,
    print_manual_setup,
    toolbox_payload,
)
from governance import init_tracing, span, tracing_mode  # noqa: E402


def fabric_token() -> str:
    """Mint a Fabric token via the Azure CLI. In a hosted app this is where an OBO
    exchange of the incoming user assertion goes instead."""
    r = subprocess.run(
        ["az", "account", "get-access-token", "--resource", "https://api.fabric.microsoft.com",
         "--query", "accessToken", "-o", "tsv"],
        capture_output=True, text=True, shell=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"could not get a Fabric token via az: {r.stderr.strip()[:300]}")
    return r.stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--print", dest="show", action="store_true", help="print config, create nothing")
    ap.add_argument("--create", action="store_true", help="create the agent in Foundry")
    ap.add_argument("--ask", help="after creating, ask one question")
    ap.add_argument("--no-token", action="store_true", help="omit the Authorization header (will fail against Fabric)")
    args = ap.parse_args()

    if not (args.show or args.create):
        args.show = True

    print("=" * 74)
    print("FOUNDRY AGENT + FABRIC DATA AGENT (MCP TOOL)")
    print("=" * 74)
    try:
        print(settings.describe())
    except ConfigError as e:
        print(f"config error: {e}")
        return 2

    if args.show:
        print("\n--- MCP tool definition (attach this to the agent) ---")
        print(json.dumps(mcp_tool_definition(settings), indent=2))
        print("\n--- Toolbox payload (recommended: centrally governed) ---")
        print(json.dumps(toolbox_payload(settings), indent=2))
        print("\n--- agent instructions ---")
        print(INSTRUCTIONS)
        print(print_manual_setup(settings))
        if not args.create:
            return 0

    try:
        settings.require_foundry()
    except ConfigError as e:
        print(f"\nconfig error: {e}")
        return 2

    init_tracing(settings.appinsights_conn)
    print(f"\ntracing: {tracing_mode()}")

    token = None
    if not args.no_token:
        try:
            token = fabric_token()
            print("acquired a Fabric token for the MCP Authorization header")
        except RuntimeError as e:
            print(f"! {e}")
            print("  continuing without a token - Fabric will reject the call.")

    try:
        from foundry_agent import create_agent, run_once

        with span("foundry.create_agent"):
            handle = create_agent(settings, fabric_token=token)
        print(f"\ncreated: {handle.render()}")
        print(f"save this: AGENT_ID={handle.id}")
    except Exception as e:
        print(f"\nfailed to create the agent: {type(e).__name__}: {e}")
        print("  - check FOUNDRY_PROJECT_ENDPOINT and that you have the 'Azure AI User' role")
        print("  - ensure `pip install --pre azure-ai-projects` (the MCP tool needs the preview SDK)")
        return 1

    if args.ask:
        print(f"\nasking: {args.ask}")
        with span("foundry.run", **{"question.length": len(args.ask)}):
            print(run_once(settings, handle.id, args.ask, fabric_token=token))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
