"""
governance.py — traceability, audit and policy.

This is the layer that turns "cool agent demo" into something a security review will
actually pass. Three separable concerns, deliberately kept apart:

  TRACING   OpenTelemetry spans. Answers "what happened, in what order, how slow".
            Exports to Application Insights when configured, console otherwise.

  AUDIT     An append-only JSONL record. Answers the auditor's questions:
            WHO asked, WHAT they asked, WHICH identity hit Fabric, WHAT came back,
            and WAS ANYTHING DENIED. Deliberately separate from tracing, because
            traces are sampled and expire; audit records must not be.

  POLICY    Pre-flight checks on the question and post-flight checks on the answer.
            An allow-list of MCP tools, plus a light PII/secret scan.

The distinction that matters in review: tracing is for ENGINEERS debugging behaviour;
audit is for COMPLIANCE reconstructing an incident. Conflating them means you sample
away the evidence you needed.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from typing import Any, Iterator

# ---------------------------------------------------------------------------
# tracing
# ---------------------------------------------------------------------------

_TRACER = None
_TRACING_MODE = "disabled"


def init_tracing(appinsights_conn: str = "", service_name: str = "fabric-foundry-agent", console: bool = False) -> str:
    """Set up OTel. Falls back gracefully so the demo never dies because a
    telemetry package is missing - telemetry must never be load-bearing.

    console=False by default: the ConsoleSpanExporter prints a large JSON blob per
    span, which buries the actual error you were trying to read. Turn it on
    deliberately with --trace-console when you want to inspect the span tree.
    """
    global _TRACER, _TRACING_MODE
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    except ImportError:
        _TRACING_MODE = "unavailable (pip install opentelemetry-sdk)"
        return _TRACING_MODE

    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))

    if appinsights_conn:
        try:
            from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter

            provider.add_span_processor(BatchSpanProcessor(AzureMonitorTraceExporter(connection_string=appinsights_conn)))
            _TRACING_MODE = "application insights"
        except ImportError:
            _TRACING_MODE = "in-memory (pip install azure-monitor-opentelemetry-exporter to export)"
    elif console:
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        _TRACING_MODE = "console"
    else:
        _TRACING_MODE = "in-memory (use --trace-console to print spans)"

    trace.set_tracer_provider(provider)
    _TRACER = trace.get_tracer(service_name)
    return _TRACING_MODE


@contextmanager
def span(name: str, **attributes: Any) -> Iterator[Any]:
    """Trace a block. A no-op if tracing isn't initialised."""
    if _TRACER is None:
        yield None
        return
    with _TRACER.start_as_current_span(name) as s:
        for k, v in attributes.items():
            if v is not None:
                s.set_attribute(k, v if isinstance(v, (str, int, float, bool)) else str(v))
        yield s


def tracing_mode() -> str:
    return _TRACING_MODE


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------


@dataclass
class AuditRecord:
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    ts: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    correlation_id: str = ""
    surface: str = "cli"            # cli | teams | web | containerapp
    caller: str = ""                # who asked (the human)
    fabric_principal: str = ""      # which identity actually hit Fabric - the key field
    question: str = ""
    question_hash: str = ""
    tool_called: str = ""
    outcome: str = "ok"             # ok | denied | error | policy_blocked
    latency_ms: int = 0
    answer_chars: int = 0
    answer_preview: str = ""
    policy_flags: list[str] = field(default_factory=list)
    error: str = ""

    def __post_init__(self) -> None:
        if self.question and not self.question_hash:
            self.question_hash = hashlib.sha256(self.question.encode()).hexdigest()[:16]


class AuditLog:
    """Append-only JSONL. Simple on purpose: greppable, shippable to Log Analytics or
    OneLake, and impossible to silently rewrite in place."""

    def __init__(self, path: pathlib.Path, redact_questions: bool = False) -> None:
        self.path = pathlib.Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.redact_questions = redact_questions

    def write(self, record: AuditRecord) -> AuditRecord:
        payload = asdict(record)
        if self.redact_questions:
            # Keep the hash so you can still correlate repeat questions without
            # storing potentially sensitive prompt text.
            payload["question"] = "(redacted)"
            payload["answer_preview"] = "(redacted)"
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return record

    def tail(self, n: int = 20) -> list[dict]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-n:]
        out = []
        for ln in lines:
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
        return out

    def summary(self) -> str:
        rows = self.tail(10_000)
        if not rows:
            return "(audit log empty)"
        by_outcome: dict[str, int] = {}
        by_principal: dict[str, int] = {}
        for r in rows:
            by_outcome[r.get("outcome", "?")] = by_outcome.get(r.get("outcome", "?"), 0) + 1
            p = r.get("fabric_principal", "?")
            by_principal[p] = by_principal.get(p, 0) + 1
        lines = [f"{len(rows)} audited events at {self.path}"]
        lines.append("  outcomes  : " + ", ".join(f"{k}={v}" for k, v in sorted(by_outcome.items())))
        lines.append("  identities: " + ", ".join(f"{k}={v}" for k, v in sorted(by_principal.items())))
        shared = [p for p in by_principal if p.startswith("spn:")]
        if shared:
            lines.append(
                "  ! queries ran under a SHARED service principal - per-user RLS did NOT apply for those."
            )
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# policy
# ---------------------------------------------------------------------------

# Cheap, high-signal patterns. Not a DLP product - Purview is. This exists so the
# demo can SHOW a control point, and so you have somewhere obvious to plug Purview in.
_SECRETISH = [
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"), "email_in_output"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "ssn_like"),
    (re.compile(r"\b(?:\d[ -]*?){13,16}\b"), "card_like"),
    (re.compile(r"(?i)\b(api[_-]?key|password|secret|bearer)\b\s*[:=]"), "credential_like"),
]

_INJECTIONISH = re.compile(
    r"(?i)(ignore (all |previous |prior )?instructions|disregard your|system prompt|"
    r"reveal your (prompt|instructions)|act as (an? )?(admin|root)|bypass (the )?(rls|security|policy))"
)


@dataclass
class PolicyDecision:
    allowed: bool = True
    flags: list[str] = field(default_factory=list)
    reason: str = ""


class Policy:
    def __init__(self, allowed_tools: list[str] | None = None, block_on_injection: bool = True) -> None:
        # An allow-list of MCP tools. A published Fabric data agent exposes exactly one
        # tool, so anything else appearing is worth refusing and investigating.
        self.allowed_tools = allowed_tools
        self.block_on_injection = block_on_injection

    def check_question(self, question: str) -> PolicyDecision:
        flags = []
        if _INJECTIONISH.search(question):
            flags.append("prompt_injection_suspected")
            if self.block_on_injection:
                return PolicyDecision(False, flags, "Question matched a prompt-injection pattern.")
        if len(question) > 4000:
            flags.append("question_oversized")
        return PolicyDecision(True, flags)

    def check_tool(self, tool_name: str) -> PolicyDecision:
        if self.allowed_tools is None:
            return PolicyDecision(True, [])
        if tool_name not in self.allowed_tools:
            return PolicyDecision(
                False,
                ["tool_not_allow_listed"],
                f"Tool {tool_name!r} is not in the allow-list {self.allowed_tools}. Refusing.",
            )
        return PolicyDecision(True, [])

    def scan_answer(self, answer: str) -> PolicyDecision:
        """Flag, don't block. A false positive that silently swallows a legitimate
        answer is worse than a flag an analyst can review."""
        flags = [label for rx, label in _SECRETISH if rx.search(answer)]
        return PolicyDecision(True, flags)
