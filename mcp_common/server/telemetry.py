"""OpenTelemetry helpers for FastMCP-based MCP servers.

FastMCP exposes middleware hooks but does not ship a native OTEL exporter.
This module provides a reusable middleware implementation that emits spans for
MCP requests so servers can share one tracing pattern across repositories.
"""

from __future__ import annotations

import logging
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


def _tool_outcome(result: Any) -> str:
    """Whether a tool call succeeded or failed.

    FastMCP hands the middleware a ``ToolResult``, which carries
    ``is_error``. The older ``error`` KEY is what a raw result dict
    carries, and it is checked too, because a server that hands the
    middleware a dict is a shape this has to answer for as well.

    The case that matters most -- a tool that RAISES -- never reaches
    here: the exception travels through the middleware's handler, which
    records the failure on the span itself. See
    :meth:`FastMCPOpenTelemetryMiddleware._set_outcome`.
    """
    if isinstance(result, dict):
        return "error" if result.get("error") is not None else "success"
    if getattr(result, "is_error", False):
        return "error"
    return "success"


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

        span_name = self._span_name(context)
        attributes = self._span_attributes(context)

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

    def _span_name(self, context: MiddlewareContext[Any]) -> str:
        method = context.method or "message"
        component_name = self._component_name(context)
        normalized_method = method.replace("/", ".")

        if component_name:
            return f"mcp.{normalized_method}.{component_name}"
        return f"mcp.{normalized_method}"

    def _span_attributes(self, context: MiddlewareContext[Any]) -> dict[str, Any]:
        attributes: dict[str, Any] = {
            "rpc.system": "mcp",
            "rpc.method": context.method or "unknown",
            "service.name": self.service_name,
            "service.namespace": self.service_namespace,
            "service.environment": self.environment,
            "mcp.message.type": context.type,
        }

        component_name = self._component_name(context)
        if component_name:
            attributes["mcp.component.name"] = component_name

        if context.method == "tools/call":
            attributes["mcp.tool.name"] = component_name or "unknown"
            # The tool-call triple the receiver reads: what kind of work
            # this was, which tool did it, and how it went. Akosha's
            # ``spans_substrate`` promotes exactly these three names into
            # typed columns and indexes them together, so the names are a
            # contract with the receiver, not a choice.
            attributes["task_class"] = "mcp_tool_call"
            attributes["selector"] = component_name or "unknown"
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

            error = result.get("error")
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
