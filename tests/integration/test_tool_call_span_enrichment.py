"""The tool-call span, end to end against a real FastMCP server.

The unit tests drive the middleware with stubs, and the shape of a real
tool result is the thing most easily got wrong. FastMCP hands the
middleware a ``ToolResult`` **object**, not a dict -- so a rule that
reads ``result["error"]`` never fires -- and a tool that **raises**
never reaches the result at all: the exception travels through the
middleware's handler instead. A stub that assumed otherwise would pass
while the real fleet reported every outcome wrong.
"""

from __future__ import annotations

import asyncio
from types import TracebackType

import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError

from mcp_common.server.telemetry import FastMCPOpenTelemetryMiddleware


class _Span:
    def __init__(self, name: str = "") -> None:
        self.name = name
        self.attributes: dict[str, object] = {}

    def set_attribute(self, key: str, value: object) -> None:
        self.attributes[key] = value

    def record_exception(self, exc: BaseException) -> None:
        pass

    def set_status(self, status: object) -> None:
        pass


class _SpanContextManager:
    def __init__(self, span: object) -> None:
        self._span = span

    def __enter__(self) -> object:
        return self._span

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> bool:
        return False


class _Tracer:
    """A tracer that keeps every span it opens, so the test can read them."""

    def __init__(self) -> None:
        self.spans: list[_Span] = []

    def start_as_current_span(
        self, name: str, attributes: dict[str, object] | None = None
    ) -> _SpanContextManager:
        span = _Span(name)
        span.attributes.update(attributes or {})
        self.spans.append(span)
        return _SpanContextManager(span)


@pytest.fixture
def tracer(monkeypatch: pytest.MonkeyPatch) -> _Tracer:
    """Route the middleware's tracer to a recorder."""
    recorder = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: recorder,
    )
    return recorder


def _tool_call_spans(tracer: _Tracer) -> list[_Span]:
    """The spans that were opened for a tool call, and nothing else."""
    return [span for span in tracer.spans if span.attributes.get("mcp.tool.name")]


async def test_a_real_tool_call_span_carries_the_triple(tracer: _Tracer) -> None:
    """A tool that succeeds: the span names the work, the tool, and the outcome."""
    mcp = FastMCP("probe")
    mcp.add_middleware(FastMCPOpenTelemetryMiddleware(service_name="probe"))

    @mcp.tool
    def good_tool() -> str:
        """A tool that succeeds."""
        return "fine"

    async with Client(mcp) as client:
        await client.call_tool("good_tool", {})

    spans = _tool_call_spans(tracer)
    assert len(spans) == 1
    attributes = spans[0].attributes
    assert attributes["task_class"] == "mcp_tool_call"
    assert attributes["selector"] == "good_tool"
    assert attributes["outcome"] == "success"


async def test_a_real_failed_tool_call_span_carries_the_error_outcome(
    tracer: _Tracer,
) -> None:
    """A tool that RAISES: the outcome is still on the span.

    The exception never reaches the result, so this is the case a
    result-driven rule gets wrong -- it would report the failure as a
    success, or as nothing at all, and the receiver computes its
    failure rate from that column.
    """
    mcp = FastMCP("probe")
    mcp.add_middleware(FastMCPOpenTelemetryMiddleware(service_name="probe"))

    @mcp.tool
    def bad_tool() -> str:
        """A tool that raises."""
        raise RuntimeError("boom")

    async with Client(mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("bad_tool", {})

    spans = _tool_call_spans(tracer)
    assert len(spans) == 1
    attributes = spans[0].attributes
    assert attributes["outcome"] == "error"
    assert attributes["task_class"] == "mcp_tool_call"
    assert attributes["selector"] == "bad_tool"


#: Names a client could send that name no tool this server serves. Each
#: carries something that must never reach a span verbatim: a newline to
#: forge a log line with, a path separator, a quote, or a length.
HOSTILE_TOOL_NAMES = [
    "a\nb",
    "../../etc/passwd",
    'a"; DROP TABLE spans_substrate; --',
    "x" * 10_000,
]


async def test_a_hostile_tool_name_never_reaches_the_span(tracer: _Tracer) -> None:
    """A client-supplied tool name does not reach a span.

    The name in a ``tools/call`` request is never validated: a call for
    a tool the server does not serve still opens a span, carrying the
    client's string. Emitting that string would put client-chosen text
    into ``selector`` -- a column the receiver groups by and indexes --
    so the name is resolved against the server's own tools, and anything
    unregistered collapses to one word.
    """
    mcp = FastMCP("probe")
    mcp.add_middleware(FastMCPOpenTelemetryMiddleware(service_name="probe"))

    @mcp.tool
    def good_tool() -> str:
        """A tool that succeeds."""
        return "fine"

    async with Client(mcp) as client:
        for hostile in HOSTILE_TOOL_NAMES:
            with pytest.raises(ToolError):
                await client.call_tool(hostile, {})

    spans = _tool_call_spans(tracer)
    assert len(spans) == len(HOSTILE_TOOL_NAMES)
    for span, hostile in zip(spans, HOSTILE_TOOL_NAMES, strict=True):
        assert span.attributes["selector"] == "unknown"
        rendered = span.name + " " + " ".join(
            str(value) for value in span.attributes.values()
        )
        assert hostile not in rendered
        assert "\n" not in rendered


async def test_a_registered_tool_name_is_the_canonical_one(tracer: _Tracer) -> None:
    """The name on the span is the tool's REGISTERED name.

    Resolving against the server is what keeps the set of values in the
    ``selector`` column bounded: it is the server's own tool list, not
    whatever a client asked for.
    """
    mcp = FastMCP("probe")
    mcp.add_middleware(FastMCPOpenTelemetryMiddleware(service_name="probe"))

    @mcp.tool(name="registered_tool")
    def a_tool() -> str:
        """A tool that succeeds."""
        return "fine"

    async with Client(mcp) as client:
        await client.call_tool("registered_tool", {})

    spans = _tool_call_spans(tracer)
    assert len(spans) == 1
    assert spans[0].attributes["selector"] == "registered_tool"
    assert spans[0].attributes["mcp.tool.name"] == "registered_tool"


async def test_a_tool_the_server_does_not_serve_collapses(
    tracer: _Tracer,
) -> None:
    """A name that IS a plausible tool's, but that the server does not serve.

    The grammar lets this one through -- it could have been a tool's
    name -- so only the registry lookup can reject it. That lookup is
    what bounds the column: without it, a client could mint any number
    of distinct values for ``selector`` and grow the receiver's index
    with every one of them.
    """
    mcp = FastMCP("probe")
    mcp.add_middleware(FastMCPOpenTelemetryMiddleware(service_name="probe"))

    @mcp.tool
    def good_tool() -> str:
        """A tool that succeeds."""
        return "fine"

    async with Client(mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("no_such_tool", {})

    spans = _tool_call_spans(tracer)
    assert len(spans) == 1
    assert spans[0].attributes["selector"] == "unknown"
    assert spans[0].attributes["outcome"] == "error"


async def test_a_cancelled_tool_call_carries_the_error_outcome(tracer: _Tracer) -> None:
    """A cancelled call still carries an outcome.

    A cancellation is a ``BaseException``, so it does not reach the
    middleware's ``except Exception`` -- and it never reaches the result
    either, so the span would carry no outcome at all. The receiver's
    summary counts only ``success`` and ``error``, which drops an
    outcome-less row from the failure rate's denominator: the rate
    would quietly exclude every cancelled call.
    """
    mcp = FastMCP("probe")
    mcp.add_middleware(FastMCPOpenTelemetryMiddleware(service_name="probe"))

    started = asyncio.Event()

    @mcp.tool
    async def slow_tool() -> str:
        """A tool that is cancelled mid-flight."""
        started.set()
        await asyncio.sleep(30)
        return "never"

    async with Client(mcp) as client:
        task = asyncio.create_task(client.call_tool("slow_tool", {}))
        await started.wait()
        task.cancel()
        with pytest.raises((asyncio.CancelledError, ToolError)):
            await task

    await asyncio.sleep(0.1)

    spans = _tool_call_spans(tracer)
    assert len(spans) == 1
    assert spans[0].attributes["outcome"] == "error"
    assert spans[0].attributes["selector"] == "slow_tool"
