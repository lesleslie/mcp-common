from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest

from mcp_common.server.telemetry import FastMCPOpenTelemetryMiddleware


class _Span:
    def __init__(self) -> None:
        self.attributes: dict[str, object] = {}
        self.exceptions: list[BaseException] = []
        self.status: object | None = None

    def set_attribute(self, key: str, value: object) -> None:
        self.attributes[key] = value

    def record_exception(self, exc: BaseException) -> None:
        self.exceptions.append(exc)

    def set_status(self, status: object) -> None:
        self.status = status


class _BareSpan:
    """Span stub without optional tracing methods."""

    pass


class _SpanContextManager:
    def __init__(self, span: object) -> None:
        self._span = span

    def __enter__(self) -> object:
        return self._span

    def __exit__(self, exc_type, exc, tb) -> bool:  # noqa: ANN001,ANN201,ANN202
        return False


class _Tracer:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []
        # Tests swap ``span`` between ``_Span`` (full OpenTelemetry surface)
        # and ``_BareSpan`` (no optional methods); type as a union so both
        # assignments type-check while access to ``.attributes`` /
        # ``.status`` still narrows correctly.
        self.span: _Span | _BareSpan = _Span()

    def start_as_current_span(
        self, name: str, attributes: dict[str, object] | None = None
    ) -> _SpanContextManager:
        self.calls.append((name, attributes or {}))
        if hasattr(self.span, "attributes"):
            self.span.attributes.update(attributes or {})
        return _SpanContextManager(self.span)


class _StatusCode:
    ERROR = "error"


class _Status:
    def __init__(self, code: object, description: str) -> None:
        self.code = code
        self.description = description


class _FakeTool:
    """A registered tool, as the server's registry hands it back."""

    def __init__(self, name: str) -> None:
        self.name = name


class _FakeServer:
    """The server a tool name is resolved against.

    ``get_tool`` answers the way FastMCP's does: the tool when the
    server serves that name, ``None`` when it does not.
    """

    def __init__(self, *names: str) -> None:
        self._names = set(names)

    async def get_tool(self, name: str) -> _FakeTool | None:
        if name in self._names:
            return _FakeTool(name)
        return None


class _FakeRequestContext:
    """The request context that carries the server."""

    def __init__(self, server: _FakeServer) -> None:
        self.fastmcp = server


def _serving(*names: str) -> _FakeRequestContext:
    """A request context whose server serves these tools."""
    return _FakeRequestContext(_FakeServer(*names))


class _FailingServer:
    """A server whose lookup cannot answer."""

    async def get_tool(self, name: str) -> _FakeTool | None:
        raise RuntimeError("the registry is unreachable")


class _FailingRequestContext:
    def __init__(self) -> None:
        self.fastmcp = _FailingServer()


@pytest.mark.asyncio
async def test_fastmcp_middleware_emits_span(monkeypatch: pytest.MonkeyPatch) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(
        service_name="session-buddy",
        environment="production",
    )
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="track_session_start"),
        fastmcp_context=_serving("track_session_start"),
    )

    result = await middleware.on_message(context, lambda _ctx: _success_result())  # ty: ignore[invalid-argument-type]

    assert result == {"status": "ok", "count": 1}
    assert tracer.calls[0][0] == "mcp.tools.call.track_session_start"
    assert tracer.calls[0][1]["service.name"] == "session-buddy"
    assert tracer.span.attributes["mcp.tool.name"] == "track_session_start"
    assert tracer.span.attributes["mcp.result.status"] == "ok"


@pytest.mark.asyncio
async def test_fastmcp_middleware_records_error(monkeypatch: pytest.MonkeyPatch) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="broken"),
        fastmcp_context=_serving("broken"),
    )

    with pytest.raises(RuntimeError, match="boom"):
        await middleware.on_message(context, _raise_runtime_error)  # ty: ignore[invalid-argument-type]

    assert tracer.calls[0][0] == "mcp.tools.call.broken"
    assert tracer.span.exceptions


@pytest.mark.asyncio
async def test_fastmcp_middleware_bypasses_when_tracing_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("mcp_common.server.telemetry._OTEL_AVAILABLE", False)

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(method=None, type="event", message=SimpleNamespace())

    called = False

    async def call_next(_ctx: object) -> dict[str, object]:
        nonlocal called
        called = True
        return {"status": "ok"}

    result = await middleware.on_message(context, call_next)  # ty: ignore[invalid-argument-type]

    assert called is True
    assert result == {"status": "ok"}


@pytest.mark.asyncio
async def test_fastmcp_middleware_resource_and_prompt_spans(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(
        service_name="session-buddy",
        environment="staging",
    )

    resource_context = SimpleNamespace(
        method="resources/read",
        type="request",
        message=SimpleNamespace(uri="resource://docs/guide"),
    )

    prompt_context = SimpleNamespace(
        method="prompts/get",
        type="request",
        message=SimpleNamespace(name="welcome"),
    )

    resource_result = await middleware.on_message(
        resource_context, lambda _ctx: _resource_result()  # ty: ignore[invalid-argument-type]
    )
    prompt_result = await middleware.on_message(
        prompt_context, lambda _ctx: _prompt_result()  # ty: ignore[invalid-argument-type]
    )

    assert resource_result == {"status": "ok", "resource": True}
    assert prompt_result == {"status": "ok", "prompt": True}
    assert tracer.calls[0][0] == "mcp.resources.read.resource://docs/guide"
    assert tracer.span.attributes["mcp.resource.uri"] == "resource://docs/guide"
    assert tracer.span.attributes["mcp.prompt.name"] == "welcome"


@pytest.mark.asyncio
async def test_fastmcp_middleware_resource_span_without_uri(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="resources/read",
        type="request",
        message=SimpleNamespace(),
    )

    result = await middleware.on_message(
        context,  # ty: ignore[invalid-argument-type]
        lambda _ctx: _resource_result(),
    )

    assert result == {"status": "ok", "resource": True}
    assert "mcp.resource.uri" not in tracer.span.attributes


@pytest.mark.asyncio
async def test_fastmcp_middleware_prompt_span_without_component_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="prompts/get",
        type="request",
        message=SimpleNamespace(),
    )

    result = await middleware.on_message(
        context,  # ty: ignore[invalid-argument-type]
        lambda _ctx: _prompt_result(),
    )

    assert result == {"status": "ok", "prompt": True}
    assert tracer.span.attributes["mcp.prompt.name"] == "unknown"


@pytest.mark.asyncio
async def test_fastmcp_middleware_sets_error_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )
    monkeypatch.setattr("mcp_common.server.telemetry.Status", _Status)
    monkeypatch.setattr("mcp_common.server.telemetry.StatusCode", _StatusCode)

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="broken"),
    )

    with pytest.raises(ValueError, match="boom"):
        await middleware.on_message(context, _raise_value_error)  # ty: ignore[invalid-argument-type]

    assert tracer.span.status is not None
    assert tracer.span.status.code == _StatusCode.ERROR  # ty: ignore[missing-attribute]
    assert tracer.span.status.description == "boom"  # ty: ignore[missing-attribute]
    assert tracer.span.exceptions


@pytest.mark.asyncio
async def test_fastmcp_middleware_handles_span_without_optional_methods(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    tracer.span = _BareSpan()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(
        service_name="session-buddy",
        environment="dev",
    )
    context = SimpleNamespace(
        method="resources/read",
        type="request",
        message=SimpleNamespace(),
    )

    async def call_next(_ctx: object) -> dict[str, object]:
        return {"error": "bad", "status": 123, "payload": True}

    result = await middleware.on_message(
        context,  # ty: ignore[invalid-argument-type]
        call_next,
    )

    assert result["payload"] is True
    assert tracer.calls[0][0] == "mcp.resources.read"
    assert tracer.calls[0][1]["service.environment"] == "dev"
    assert tracer.calls[0][1]["rpc.method"] == "resources/read"


@pytest.mark.asyncio
async def test_fastmcp_middleware_records_non_dict_tools_result_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="status"),
    )

    async def call_next(_ctx: object) -> str:
        return "ok"

    result = await middleware.on_message(context, call_next)

    assert result == "ok"
    assert tracer.span.attributes["mcp.result.type"] == "str"


@pytest.mark.asyncio
async def test_fastmcp_middleware_error_without_optional_span_methods(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    tracer.span = _BareSpan()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )
    monkeypatch.setattr("mcp_common.server.telemetry.Status", _Status)
    monkeypatch.setattr("mcp_common.server.telemetry.StatusCode", _StatusCode)

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="broken"),
        fastmcp_context=_serving("broken"),
    )

    with pytest.raises(RuntimeError, match="boom"):
        await middleware.on_message(context, _raise_runtime_error)  # ty: ignore[invalid-argument-type]

    assert tracer.calls[0][0] == "mcp.tools.call.broken"
    assert tracer.span.__class__ is _BareSpan


@pytest.mark.asyncio
async def test_fastmcp_middleware_uses_uri_when_name_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="prompts/get",
        type="request",
        message=SimpleNamespace(name="", uri="prompt://welcome"),
    )

    async def call_next(_ctx: object) -> dict[str, str]:
        return {"status": "ok"}

    result = await middleware.on_message(
        context,  # ty: ignore[invalid-argument-type]
        call_next,
    )

    assert result == {"status": "ok"}
    assert tracer.calls[0][0] == "mcp.prompts.get.prompt://welcome"
    assert tracer.span.attributes["mcp.component.name"] == "prompt://welcome"
    assert tracer.span.attributes["mcp.prompt.name"] == "prompt://welcome"


@pytest.mark.asyncio
async def test_fastmcp_middleware_prompt_name_falls_back_to_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="prompts/get",
        type="request",
        message=SimpleNamespace(),
    )

    async def call_next(_ctx: object) -> dict[str, str]:
        return {"status": "ok"}

    result = await middleware.on_message(context, call_next)  # ty: ignore[invalid-argument-type]

    assert result == {"status": "ok"}
    assert tracer.span.attributes["mcp.prompt.name"] == "unknown"


@pytest.mark.asyncio
async def test_fastmcp_middleware_tool_result_type_for_non_dict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="count_items"),
    )

    async def call_next(_ctx: object) -> list[str]:
        return ["a", "b"]

    result = await middleware.on_message(context, call_next)  # ty: ignore[invalid-argument-type]

    assert result == ["a", "b"]
    assert tracer.span.attributes["mcp.result.type"] == "list"


def test_fastmcp_middleware_span_name_without_component() -> None:
    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(method=None, type="event", message=SimpleNamespace())

    assert middleware._span_name(context) == "mcp.message"  # ty: ignore[invalid-argument-type]
    assert middleware._component_name(context) is None  # ty: ignore[invalid-argument-type]


def test_fastmcp_middleware_tool_span_and_result_without_component_name() -> None:
    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(),
    )

    attributes = middleware._span_attributes(context)  # ty: ignore[invalid-argument-type]
    bare_span = _BareSpan()

    assert attributes["mcp.tool.name"] == "unknown"

    middleware._annotate_result(bare_span, context, "ok")  # ty: ignore[invalid-argument-type]
    assert not hasattr(bare_span, "attributes")


def test_fastmcp_middleware_tool_span_without_name_or_uri() -> None:
    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(),
    )

    attributes = middleware._span_attributes(context)  # ty: ignore[invalid-argument-type]

    assert attributes["mcp.tool.name"] == "unknown"


def test_fastmcp_middleware_span_attributes_without_resource_uri() -> None:
    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="resources/read",
        type="request",
        message=SimpleNamespace(),
    )

    attributes = middleware._span_attributes(context)  # ty: ignore[invalid-argument-type]

    assert "mcp.resource.uri" not in attributes
    assert "mcp.component.name" not in attributes


def test_fastmcp_middleware_annotate_result_variants() -> None:
    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="tool_name"),
    )

    bare_span = _BareSpan()
    middleware._annotate_result(bare_span, context, {"status": "ok"})  # ty: ignore[invalid-argument-type]

    span = _Span()
    middleware._annotate_result(
        span,
        context,  # ty: ignore[invalid-argument-type]
        {"status": 123, "error": "failed", "payload": True},
    )
    middleware._annotate_result(span, context, ["a", "b"])  # ty: ignore[invalid-argument-type]

    assert span.attributes["mcp.result.error"] == "failed"
    assert span.attributes["mcp.result.type"] == "list"


async def _success_result() -> dict[str, object]:
    return {"status": "ok", "count": 1}


async def _raise_runtime_error(_context: Any) -> None:
    raise RuntimeError("boom")


async def _resource_result() -> dict[str, object]:
    return {"status": "ok", "resource": True}


async def _prompt_result() -> dict[str, object]:
    return {"status": "ok", "prompt": True}


async def _raise_value_error(_context: Any) -> None:
    raise ValueError("boom")


# --------------------------------------------------------------------------
# The tool-call triple: task_class, selector, outcome
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_a_tool_call_span_carries_the_task_class_and_selector(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The span names the work, the tool, and how it went.

    Akosha's receiver promotes exactly these three attribute names into
    typed columns and indexes them together, so the names are a contract
    with the receiver: a span that arrives without them populates
    nothing.
    """
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="track_session_start"),
        fastmcp_context=_serving("track_session_start"),
    )

    await middleware.on_message(context, lambda _ctx: _success_result())  # ty: ignore[invalid-argument-type]

    span = tracer.span
    assert isinstance(span, _Span)
    attributes = span.attributes
    assert attributes["task_class"] == "mcp_tool_call"
    assert attributes["selector"] == "track_session_start"
    assert attributes["outcome"] == "success"


@pytest.mark.asyncio
async def test_a_raised_tool_call_carries_the_error_outcome(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A tool that RAISES never reaches the result, so the outcome is set there.

    Otherwise the failure is the one case with NO outcome at all, and the
    receiver computes its failure rate from that column.
    """
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="broken"),
        fastmcp_context=_serving("broken"),
    )

    with pytest.raises(RuntimeError, match="boom"):
        await middleware.on_message(context, _raise_runtime_error)  # ty: ignore[invalid-argument-type]

    span = tracer.span
    assert isinstance(span, _Span)
    assert span.attributes["outcome"] == "error"
    assert span.attributes["task_class"] == "mcp_tool_call"
    assert span.attributes["selector"] == "broken"


def test_an_error_result_carries_the_error_outcome() -> None:
    """FastMCP spells the failure ``is_error``; a raw dict spells it ``error``."""
    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="tool_name"),
    )

    class _ErrorResult:
        is_error = True

    span = _Span()
    middleware._annotate_result(span, context, _ErrorResult())  # ty: ignore[invalid-argument-type]
    assert span.attributes["outcome"] == "error"

    span = _Span()
    middleware._annotate_result(span, context, {"error": "failed"})  # ty: ignore[invalid-argument-type]
    assert span.attributes["outcome"] == "error"

    span = _Span()
    middleware._annotate_result(span, context, {"status": "ok"})  # ty: ignore[invalid-argument-type]
    assert span.attributes["outcome"] == "success"


@pytest.mark.asyncio
async def test_a_non_tool_call_span_carries_no_task_class(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only a tool call is a tool call."""
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="resources/read",
        type="request",
        message=SimpleNamespace(),
    )

    await middleware.on_message(context, lambda _ctx: _resource_result())  # ty: ignore[invalid-argument-type]

    span = tracer.span
    assert isinstance(span, _Span)
    assert "task_class" not in span.attributes
    assert "selector" not in span.attributes
    assert "outcome" not in span.attributes


async def _raise_cancelled_error(_context: Any) -> None:
    raise asyncio.CancelledError()


async def _dict_result(payload: dict[str, object]) -> dict[str, object]:
    return payload


@pytest.mark.asyncio
async def test_a_cancelled_tool_call_carries_the_error_outcome(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancellation still has to carry an outcome.

    A cancellation is a ``BaseException``, so it does not reach
    ``except Exception`` -- and it never reaches the result either, so
    the span would carry no outcome at all. The receiver's summary
    counts only ``success`` and ``error``, so an outcome-less row
    leaves the failure rate's denominator without saying so.
    """
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="slow"),
    )

    with pytest.raises(asyncio.CancelledError):
        await middleware.on_message(context, _raise_cancelled_error)  # ty: ignore[invalid-argument-type]

    span = tracer.span
    assert isinstance(span, _Span)
    assert span.attributes["outcome"] == "error"


@pytest.mark.asyncio
async def test_a_dict_result_carrying_is_error_is_a_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``isError`` is the MCP wire spelling of the error flag.

    It was the one failure signal the outcome reader did not honour, so
    a result carrying it was recorded as a success -- and the receiver
    computes its failure rate from that column.
    """
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="track_session_start"),
    )

    await middleware.on_message(context, lambda _ctx: _dict_result({"isError": True}))  # ty: ignore[invalid-argument-type]

    span = tracer.span
    assert isinstance(span, _Span)
    assert span.attributes["outcome"] == "error"


@pytest.mark.asyncio
async def test_a_status_string_is_not_a_failure_signal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``status`` is the server's payload vocabulary, not a verdict.

    This fleet returns ``"healthy"``, ``"completed"``, ``"running"`` and
    ``"PASS"`` as ordinary successful values, so reading a status
    string as a failure signal would record every health check as a
    failure. The failure signal is the MCP error flag.
    """
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="track_session_start"),
    )

    await middleware.on_message(context, lambda _ctx: _dict_result({"status": "healthy"}))  # ty: ignore[invalid-argument-type]

    span = tracer.span
    assert isinstance(span, _Span)
    assert span.attributes["outcome"] == "success"


@pytest.mark.asyncio
async def test_a_name_the_server_cannot_confirm_is_not_emitted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without a server to ask, the name is not emitted.

    A client-supplied name is emitted only after it has resolved to a
    tool the server actually serves. Every other path collapses to one
    word -- so the set of values the ``selector`` column can hold stays
    bounded by the server's own tool list, and a client cannot invent
    per-tool buckets in the receiver's breakdown that no tool produced.
    """
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="track_session_start"),
    )

    await middleware.on_message(context, lambda _ctx: _success_result())  # ty: ignore[invalid-argument-type]

    span = tracer.span
    assert isinstance(span, _Span)
    assert span.attributes["selector"] == "unknown"
    assert span.attributes["mcp.tool.name"] == "unknown"


@pytest.mark.asyncio
async def test_a_server_that_cannot_answer_does_not_license_the_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A lookup that fails is not a licence to emit an unresolved name.

    The lookup is best-effort -- a server that cannot answer must not
    take the call down with it -- but the answer it produces when it
    fails is "unknown", not the client's string.
    """
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")
    context = SimpleNamespace(
        method="tools/call",
        type="request",
        message=SimpleNamespace(name="track_session_start"),
        fastmcp_context=_FailingRequestContext(),
    )

    await middleware.on_message(context, lambda _ctx: _success_result())  # ty: ignore[invalid-argument-type]

    span = tracer.span
    assert isinstance(span, _Span)
    assert span.attributes["selector"] == "unknown"


@pytest.mark.asyncio
async def test_a_tool_name_that_could_never_be_a_name_collapses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A name carrying a newline, a quote or a path separator collapses.

    The grammar is the belt to the registry lookup's braces: it rejects
    anything that could never have been a tool's name, so none of it
    reaches a span even when the server cannot be consulted.
    """
    tracer = _Tracer()
    monkeypatch.setattr(
        "mcp_common.server.telemetry.trace.get_tracer",
        lambda _name: tracer,
    )

    middleware = FastMCPOpenTelemetryMiddleware(service_name="session-buddy")

    for hostile in ("a\nb", "../../etc/passwd", 'a"; DROP TABLE t; --', "x" * 10_000):
        context = SimpleNamespace(
            method="tools/call",
            type="request",
            message=SimpleNamespace(name=hostile),
        )

        await middleware.on_message(context, lambda _ctx: _success_result())  # ty: ignore[invalid-argument-type]

        span = tracer.span
        assert isinstance(span, _Span)
        assert span.attributes["selector"] == "unknown"
        rendered = tracer.calls[0][0] + " " + " ".join(
            str(value) for value in span.attributes.values()
        )
        assert hostile not in rendered
