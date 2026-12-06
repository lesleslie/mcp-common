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

from types import TracebackType

import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError

from mcp_common.server.telemetry import FastMCPOpenTelemetryMiddleware


class _Span:
    def __init__(self) -> None:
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
        span = _Span()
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
