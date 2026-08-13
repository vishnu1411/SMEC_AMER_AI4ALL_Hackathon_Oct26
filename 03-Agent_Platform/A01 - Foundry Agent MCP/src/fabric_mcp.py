"""
fabric_mcp.py — a direct MCP client for the Fabric data agent.

This is the ground-truth layer. Before you involve Foundry, prove that:
  1. the endpoint resolves (i.e. the data agent really is PUBLISHED)
  2. your token is accepted
  3. the tool is discoverable
  4. a question returns grounded data

Debugging "my agent returns nothing" is miserable if you cannot separate a Fabric
problem from a Foundry problem. This file lets you test one half in isolation.

PROTOCOL NOTES (from Microsoft Learn, verified 2026-08-06)
----------------------------------------------------------
- Transport is MCP over **streamable HTTP**. It is NOT a plain REST API: a generic
  HTTP POST that skips the handshake will fail. The flow is
  initialize -> tools/list -> tools/call.
- A published data agent exposes exactly **one** tool, representing the agent itself.
- The tool's DESCRIPTION comes from the data agent's description in Fabric. Orchestrators
  read it to decide when to call. A vague description is the single most common cause of
  "the agent never uses my data" - fix it in Fabric, not in your prompt.
- There is **no dynamic client registration**. You acquire a Fabric token yourself and
  attach it to every request.
"""

from __future__ import annotations

import asyncio
import re
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from mcp import ClientSession

from auth import auth_headers, build_credential, get_token, inspect_token
from config import Settings

# ---------------------------------------------------------------------------
# MCP SDK compatibility shim
# ---------------------------------------------------------------------------
# The streamable-HTTP client changed between MCP SDK 1.x and 2.x:
#   1.x  streamablehttp_client(url, headers={...})   -> yields (read, write, get_session_id)
#   2.x  streamable_http_client(url, http_client=httpx2.AsyncClient(headers={...}))
#                                                    -> yields (read, write)
# Microsoft Learn currently documents the 1.x form. We support both so this keeps
# working whichever you have installed.

_MCP_MAJOR = 1
try:  # 2.x
    from mcp.client.streamable_http import streamable_http_client as _http_client_2

    _MCP_MAJOR = 2
except ImportError:  # 1.x
    _http_client_2 = None
    from mcp.client.streamable_http import streamablehttp_client as _http_client_1


@asynccontextmanager
async def _connect(url: str, headers: dict[str, str]):
    """Open an MCP streamable-HTTP session, whichever SDK generation is installed."""
    if _MCP_MAJOR == 2:
        try:
            import httpx2 as _httpx
        except ImportError:  # some builds vendor plain httpx
            import httpx as _httpx  # type: ignore[no-redef]

        async with _httpx.AsyncClient(headers=headers, timeout=120.0) as http_client:
            async with _http_client_2(url, http_client=http_client) as streams:
                read, write = streams[0], streams[1]
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    yield session
    else:
        async with _http_client_1(url, headers=headers) as streams:  # type: ignore[misc]
            read, write = streams[0], streams[1]
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


def mcp_sdk_generation() -> str:
    return f"mcp-sdk {_MCP_MAJOR}.x"


def _tool_input_schema(tool: Any) -> dict[str, Any]:
    """Return a tool schema across MCP SDK 1.x and 2.x field naming."""
    schema = getattr(tool, "input_schema", None)
    if schema is None:
        schema = getattr(tool, "inputSchema", None)
    return schema or {}


@dataclass
class ToolInfo:
    name: str
    description: str
    question_arg: str
    schema: dict[str, Any] = field(default_factory=dict)


@dataclass
class QueryResult:
    question: str
    answer: str
    tool_name: str
    principal: str
    latency_ms: int
    error: str = ""

    @property
    def ok(self) -> bool:
        return not self.error


def unwrap(exc: BaseException, depth: int = 0) -> str:
    """Flatten an ExceptionGroup into something a human can act on.

    anyio/httpx wrap transport failures in a TaskGroup ExceptionGroup, so the default
    message is the useless 'unhandled errors in a TaskGroup (1 sub-exception)' and the
    actual HTTP 401/404 is buried. Unwrapping it is the difference between a two-minute
    fix and an afternoon.
    """
    parts: list[str] = []
    subs = getattr(exc, "exceptions", None)
    if subs and depth < 4:
        for sub in subs:
            parts.append(unwrap(sub, depth + 1))
    else:
        parts.append(f"{type(exc).__name__}: {exc}")
    cause = getattr(exc, "__cause__", None) or getattr(exc, "__context__", None)
    if cause is not None and depth < 4 and not subs:
        inner = unwrap(cause, depth + 1)
        if inner not in parts[0]:
            parts.append(f"caused by {inner}")
    return " | ".join(p for p in parts if p)


def http_status(text: str) -> str:
    """Pull an HTTP status out of a messy error string."""
    m = re.search(r"\b(4\d{2}|5\d{2})\b", text)
    return m.group(1) if m else ""


class FabricDataAgentMCP:
    def __init__(self, settings: Settings) -> None:
        settings.require_fabric()
        self.settings = settings
        self.url = settings.mcp_url
        self._credential = build_credential(settings)

    def _headers(self) -> dict[str, str]:
        return auth_headers(self._credential)

    def principal_label(self) -> str:
        return inspect_token(get_token(self._credential)).label()

    # -- discovery ---------------------------------------------------------

    async def list_tools(self) -> list[ToolInfo]:
        async with _connect(self.url, self._headers()) as session:
            listed = await session.list_tools()
            out = []
            for t in listed.tools:
                schema = _tool_input_schema(t)
                props = schema.get("properties", {}) or {}
                out.append(
                    ToolInfo(
                        name=t.name,
                        description=t.description or "",
                        # Discover the argument name rather than hard-coding it, so
                        # this keeps working if Fabric renames it.
                        question_arg=next(iter(props), "question"),
                        schema=schema,
                    )
                )
            return out

    # -- query -------------------------------------------------------------

    async def ask(self, question: str) -> QueryResult:
        started = time.time()
        principal = self.principal_label()
        try:
            async with _connect(self.url, self._headers()) as session:
                listed = await session.list_tools()
                if not listed.tools:
                    raise RuntimeError("The MCP server advertised no tools. Is the data agent published?")
                tool = listed.tools[0]
                arg = next(iter(_tool_input_schema(tool).get("properties", {})), "question")
                result = await session.call_tool(tool.name, {arg: question})
                text = "\n".join(
                    b.text for b in result.content if getattr(b, "type", None) == "text" and getattr(b, "text", None)
                )
                return QueryResult(
                    question=question,
                    answer=text or "(the data agent returned no text content)",
                    tool_name=tool.name,
                    principal=principal,
                    latency_ms=int((time.time() - started) * 1000),
                )
        except Exception as e:
            return QueryResult(
                question=question,
                answer="",
                tool_name="",
                principal=principal,
                latency_ms=int((time.time() - started) * 1000),
                error=unwrap(e),
            )

    # -- sync conveniences -------------------------------------------------

    def ask_sync(self, question: str) -> QueryResult:
        return asyncio.run(self.ask(question))

    def list_tools_sync(self) -> list[ToolInfo]:
        return asyncio.run(self.list_tools())


def diagnose(error: str) -> str:
    """Turn a raw failure into the actual next action. Most of these cost an hour
    each the first time you hit them."""
    e = error.lower()
    if "entity could not be found" in e or "entitynotfound" in e:
        return (
            "'The entity could not be found' -> Fabric answered, so your token and the transport are FINE.\n"
            "  It cannot resolve the workspace or data agent. In order of likelihood:\n"
            "  1. The data agent is not PUBLISHED. The MCP endpoint only exists after publishing.\n"
            "  2. Wrong GUIDs. Copy the URL from: data agent -> Settings -> Model Context Protocol.\n"
            "  3. The identity cannot see the workspace, so Fabric reports it as non-existent\n"
            "     rather than leaking its existence. Confirm you can open the agent in the portal."
        )
    if "401" in e or "unauthorized" in e or "invalid_token" in e:
        return (
            "401/unauthorized -> the token was rejected.\n"
            "  - AUTH_MODE=user: run `az login` with an account that can open the data agent in Fabric.\n"
            "  - AUTH_MODE=spn : grant the SPN access to the WORKSPACE *and* the underlying data sources,\n"
            "                    and enable the 'service principals can use Fabric APIs' tenant setting.\n"
            "  - Confirm the token scope is https://api.fabric.microsoft.com/.default"
        )
    if "403" in e or "forbidden" in e:
        return (
            "403 -> authenticated but not authorized. The identity reaches Fabric but not this\n"
            "  workspace/data agent, or not the underlying lakehouse/semantic model.\n"
            "  NOTE: this is RLS working CORRECTLY if you are testing a deliberately restricted user."
        )
    if "404" in e or "not found" in e:
        return (
            "404 -> almost always an UNPUBLISHED data agent. The MCP endpoint only exists after you\n"
            "  publish it. Also re-check the workspace/data-agent GUIDs."
        )
    if "no tools" in e:
        return "The server responded but advertised no tools. Publish the data agent, then retry."
    if "capacity" in e or "429" in e or "throttl" in e:
        return (
            "Capacity/throttling -> the Fabric capacity may be paused, exhausted or too small.\n"
            "  A paid F2+ (or P1) capacity is required; Free Trial is not supported for data agents."
        )
    if "timeout" in e or "timed out" in e:
        return (
            "Timeout -> check the Fabric capacity is running and not paused, and that no corporate\n"
            "  proxy is blocking api.fabric.microsoft.com."
        )
    if "certificate" in e or "ssl" in e:
        return "TLS failure -> corporate proxy/inspection. Set REQUESTS_CA_BUNDLE / SSL_CERT_FILE."
    return (
        "Unrecognised error. Run with --verbose for the full traceback, and --trace-console\n"
        "  to see the MCP span tree (initialize -> tools/list -> tools/call)."
    )
