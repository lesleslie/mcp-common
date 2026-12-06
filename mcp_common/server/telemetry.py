"""OpenTelemetry helpers for FastMCP-based MCP servers.

FastMCP exposes middleware hooks but does not ship a native OTEL exporter.
This module provides a reusable middleware implementation that emits spans for
MCP requests so servers can share one tracing pattern across repositories.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from fastmcp.server.middleware import Middleware, MiddlewareContext

if TYPE_CHECKING:
    # Type checkers see the real opentelemetry types so callers get proper
    # signatures. Runtime values come from the try/except below.
    from opentelemetry import trace
    from opentelemetry.trace import Status, StatusCode

    _OTEL_AVAILABLE = True
else:
    # At runtime ``trace`` / ``Status`` / ``StatusCode`` may legitimately be
    # ``None`` when opentelemetry is not installed. The same names are
    # re-imported (with ``# noqa: F811``) so the audit recognises this as a
    # Pattern B runtime fallback rather than a TYPE_CHECKING-only import.
    try:
        from opentelemetry import trace
        from opentelemetry.trace import Status, StatusCode

        _OTEL_AVAILABLE = True
    except ImportError:  # pragma: no cover - optional dependency
        trace = None
        Status = None
        StatusCode = None
        _OTEL_AVAILABLE = False

logger = logging.getLogger(__name__)

type CallNext = Callable[[MiddlewareContext[Any]], Awaitable[Any]]

#: The MCP specification's tool-name grammar (SEP-986). A name that does
#: not match it was never the name of a tool a server serves, so it is
#: client-supplied text rather than an identifier.
_CANONICAL_TOOL_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")

#: The one word emitted for a call that names no tool the server serves.
#: Fixed, so the set of values the ``selector`` column can hold is the
#: server's own tool list plus this one -- not whatever a client asked
#: for.
_UNRESOLVED_TOOL_NAME = "unknown"

#: What a bare error flag reads as. The flag carries no detail, and
#: ``str(True)`` on the span would read as if the tool had returned the
#: word "True".
_ERROR_FLAG = "tool reported an error"


def _result_error(result: Any) -> object | None:
    """The result's error signal, in whichever spelling it carries.

    ONE reader, so the outcome and the recorded result attributes can
    never disagree about whether a call failed. The spellings are the
    MCP error flag in its three forms: ``is_error`` on FastMCP's
    ``ToolResult``, ``isError`` on the wire form, and ``error`` on the
    older dict form.

    ``None`` means "no error signal", which is not the same as
    ``False``: the flag is absent, not set to false.
    """
    if isinstance(result, dict):
        error = result.get("error")
        if error is not None:
            return error
        if result.get("isError"):
            return _ERROR_FLAG
        return None
    if getattr(result, "is_error", False):
        return _ERROR_FLAG
    return None


def _tool_outcome(result: Any) -> str:
    """Whether a tool call succeeded or failed.

    The failure signal is the MCP error flag, read by
    :func:`_result_error`.

    A ``status`` string is NOT a failure signal. It is the server's own
    payload vocabulary: this fleet returns ``"healthy"``, ``"completed"``,
    ``"running"`` and ``"PASS"`` as ordinary successful values, so
    reading it as a verdict would turn every health check into a
    recorded failure.

    The case that matters most -- a tool that RAISES -- never reaches
    here: the exception travels through the middleware's handler, which
    records the failure on the span itself. See
    :meth:`FastMCPOpenTelemetryMiddleware._set_outcome`.
    """
    return "error" if _result_error(result) is not None else "success"


class FastMCPOpenTelemetryMiddleware(Middleware):
    """Emit OpenTelemetry spans for MCP messages handled by FastMCP.

    ``service_namespace`` defaults to ``bodai``, not ``mcp-ecosystem``. The
    value is not cosmetic: akosha's OTLP receiver (``spans_substrate``) lists
    ``service_namespace`` in ``REQUIRED_FIELDS`` and quarantines any span that
    omits it, so every MCP server inheriting the old default had its spans
    routed to the dead-letter queue.

    Note the attribute is set on the **Span**, not the Resource, which is
    where OTel semantic conventions put service identity. The receiver reads
    the Resource first and falls back to the Span, so both placements are
    accepted; a future change should move it to the Resource rather than
    widen the receiver further.
    """

    def __init__(
        self,
        service_name: str,
        *,
        environment: str = "production",
        service_namespace: str = "bodai",
    ) -> None:
        self.service_name = service_name
        self.environment = environment
        self.service_namespace = service_namespace
        self._tracer = (
            trace.get_tracer(f"{__name__}.{service_name}") if _OTEL_AVAILABLE else None
        )

    async def on_message(
        self, context: MiddlewareContext[Any], call_next: CallNext
    ) -> Any:
        """Wrap every FastMCP request in a span."""
        if self._tracer is None:
            return await call_next(context)

        tool_name = (
            await self._canonical_tool_name(context)
            if context.method == "tools/call"
            else None
        )
        span_name = self._span_name(context, tool_name)
        attributes = self._span_attributes(context, tool_name)

        with self._tracer.start_as_current_span(
            span_name, attributes=attributes
        ) as span:
            try:
                result = await call_next(context)
                self._annotate_result(span, context, result)
                return result
            except Exception as exc:
                if hasattr(span, "record_exception"):
                    span.record_exception(exc)
                if (
                    Status is not None
                    and StatusCode is not None
                    and hasattr(span, "set_status")
                ):
                    span.set_status(Status(StatusCode.ERROR, str(exc)))
                # A tool that RAISES never reaches ``_annotate_result``:
                # the exception travels through here instead. So the
                # failing case is recorded here, or the span would carry
                # no outcome at all -- and the outcome is exactly what
                # the receiver's failure rate is computed from.
                self._set_outcome(span, context, "error")
                raise
            except BaseException:
                # A cancellation is a BaseException, not an Exception: it
                # never reaches ``_annotate_result`` either. An
                # outcome-less row is dropped from the receiver's scored
                # population -- its summary counts only ``success`` and
                # ``error`` -- so a cancelled call would leave the
                # failure rate quietly excluding it.
                self._set_outcome(span, context, "error")
                raise

    async def _canonical_tool_name(self, context: MiddlewareContext[Any]) -> str:
        """The registered tool this call names, or a fixed placeholder.

        The name in a ``tools/call`` request is supplied by the client
        and never validated: a call for a tool the server does not serve
        still opens a span, carrying the client's string. Emitting that
        string would put unbounded, client-chosen text into ``selector``
        -- a column the receiver groups by and indexes -- and into the
        span's name. It would also let a client invent per-tool buckets
        in the receiver's breakdown that no tool ever produced.

        **The invariant: a client-supplied name is emitted only after it
        has resolved to a tool the server actually serves.** Every other
        path -- no name, a name that could never have been a tool's, no
        server to ask, a server that cannot answer, a tool the server
        does not serve -- collapses to one fixed word. So the set of
        values the column can hold is the server's own tool list plus
        that word, and nothing a client sends reaches a span unfiltered.

        The grammar check is the belt to that braces: it rejects a name
        that could never have been a tool's, so nothing a client sends
        reaches the span even on the paths that do not consult the
        server -- no newline to forge a log line with, no quote, no path
        separator, and no length to fill a column with.
        """
        raw = self._component_name(context)
        if not raw or not _CANONICAL_TOOL_NAME_RE.fullmatch(raw):
            return _UNRESOLVED_TOOL_NAME

        server = self._server(context)
        if server is None:
            # There is no server to ask, so whether this name is one it
            # serves is unknown. Fail closed: a name that has not been
            # resolved has not been earned.
            return _UNRESOLVED_TOOL_NAME

        try:
            tool = await server.get_tool(raw)
        except Exception:
            # The lookup is best-effort: a server that cannot answer
            # must not take the call down with it. It is not a licence
            # to emit an unresolved name, so this fails closed too.
            logger.exception("mcp-telemetry-tool-lookup-failed name=%r", raw)
            return _UNRESOLVED_TOOL_NAME

        if tool is None:
            # The server was consulted and does not serve this name, so
            # it names no tool at all.
            return _UNRESOLVED_TOOL_NAME

        name = getattr(tool, "name", None)
        if not isinstance(name, str) or not _CANONICAL_TOOL_NAME_RE.fullmatch(name):
            return _UNRESOLVED_TOOL_NAME
        return name

    def _server(self, context: MiddlewareContext[Any]) -> Any | None:
        """The FastMCP server, when the request context carries one."""
        fastmcp_context = getattr(context, "fastmcp_context", None)
        if fastmcp_context is None:
            return None
        try:
            return fastmcp_context.fastmcp
        except Exception:  # noqa: BLE001 — a dead server must not take the call down
            # ``Context.fastmcp`` raises once the server is gone.
            return None

    def _span_name(
        self, context: MiddlewareContext[Any], tool_name: str | None = None
    ) -> str:
        method = context.method or "message"
        component_name = tool_name or self._component_name(context)
        normalized_method = method.replace("/", ".")

        if component_name:
            return f"mcp.{normalized_method}.{component_name}"
        return f"mcp.{normalized_method}"

    def _span_attributes(
        self, context: MiddlewareContext[Any], tool_name: str | None = None
    ) -> dict[str, Any]:
        attributes: dict[str, Any] = {
            "rpc.system": "mcp",
            "rpc.method": context.method or "unknown",
            "service.name": self.service_name,
            "service.namespace": self.service_namespace,
            "service.environment": self.environment,
            "mcp.message.type": context.type,
        }

        component_name = tool_name or self._component_name(context)
        if component_name:
            attributes["mcp.component.name"] = component_name

        if context.method == "tools/call":
            resolved = tool_name or _UNRESOLVED_TOOL_NAME
            attributes["mcp.tool.name"] = resolved
            # The tool-call triple the receiver reads: what kind of work
            # this was, which tool did it, and how it went. Akosha's
            # ``spans_substrate`` promotes exactly these three names into
            # typed columns and indexes them together, so the names are a
            # contract with the receiver, not a choice.
            attributes["task_class"] = "mcp_tool_call"
            attributes["selector"] = resolved
        elif context.method == "resources/read":
            resource_uri = getattr(context.message, "uri", None)
            if resource_uri is not None:
                attributes["mcp.resource.uri"] = str(resource_uri)
        elif context.method == "prompts/get":
            attributes["mcp.prompt.name"] = component_name or "unknown"

        return attributes

    def _annotate_result(
        self, span: Any, context: MiddlewareContext[Any], result: Any
    ) -> None:
        if not hasattr(span, "set_attribute"):
            return

        if isinstance(result, dict):
            status = result.get("status")
            if isinstance(status, str):
                span.set_attribute("mcp.result.status", status)

        error = _result_error(result)
        if error is not None:
            span.set_attribute("mcp.result.error", str(error))

        if context.method == "tools/call" and not isinstance(result, dict):
            span.set_attribute("mcp.result.type", type(result).__name__)

        if context.method == "tools/call":
            self._set_outcome(span, context, _tool_outcome(result))

    def _set_outcome(
        self, span: Any, context: MiddlewareContext[Any], outcome: str
    ) -> None:
        """Record how a tool call went, on the middleware's own span.

        The span is the middleware's own, not ``trace.get_current_span()``:
        the launcher installs the global tracer provider before any
        component builds, so a current-span lookup can land in the wrong
        provider.
        """
        if context.method != "tools/call":
            return
        if not hasattr(span, "set_attribute"):
            return
        span.set_attribute("outcome", outcome)

    def _component_name(self, context: MiddlewareContext[Any]) -> str | None:
        message = context.message
        name = getattr(message, "name", None)
        if isinstance(name, str) and name:
            return name

        uri = getattr(message, "uri", None)
        if isinstance(uri, str) and uri:
            return uri

        return None


__all__ = ["FastMCPOpenTelemetryMiddleware"]
