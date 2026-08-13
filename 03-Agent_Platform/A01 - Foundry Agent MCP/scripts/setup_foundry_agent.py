"""Create a Foundry prompt agent using the named Fabric MCP project connection.

    python scripts/setup_foundry_agent.py --print      # show the exact config, create nothing
    python scripts/setup_foundry_agent.py --create     # create the agent
    python scripts/setup_foundry_agent.py --create --ask "what were sales last month?"

The connection must already exist in the project. Create it through the portal path;
the script resolves it by name and never handles its stored bearer credential.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from config import ConfigError, settings  # noqa: E402
from foundry_agent import (  # noqa: E402
    INSTRUCTIONS,
    mcp_tool_definition,
    print_manual_setup,
)
from governance import init_tracing, span, tracing_mode  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--print", dest="show", action="store_true", help="print config, create nothing")
    ap.add_argument("--create", action="store_true", help="create the agent in Foundry")
    ap.add_argument("--ask", help="after creating, ask one question")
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
        print("\n--- MCP tool definition (credential stays in the project connection) ---")
        print(json.dumps(mcp_tool_definition(settings), indent=2))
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

    try:
        from foundry_agent import create_agent, run_once

        with span("foundry.create_agent"):
            handle = create_agent(settings)
        print(f"\ncreated: {handle.render()}")
        print(f"save this: AGENT_NAME={handle.name} AGENT_VERSION={handle.version}")
    except Exception as e:
        print(f"\nfailed to create the agent: {type(e).__name__}: {e}")
        print("  - check FOUNDRY_PROJECT_ENDPOINT and your Foundry project role")
        print(f"  - confirm project connection {settings.mcp_connection_name!r} exists and its token is current")
        print("  - install azure-ai-projects>=2.4.0")
        return 1

    if args.ask:
        print(f"\nasking: {args.ask}")
        with span("foundry.run", **{"question.length": len(args.ask)}):
            print(run_once(settings, handle.name, args.ask))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
