"""Targeted tests for uncovered lines in high-coverage mcp-common modules."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest


# ── descriptions.py (line 56: break on section header in first paragraph) ──

class TestTrimDescriptionSectionBreak:
    """Cover the 'break on section header' branch in trim_description."""

    def test_section_header_in_first_paragraph_stops_collection(self):
        """A section header like 'Args:' in the first paragraph triggers break."""
        from mcp_common.tools.descriptions import trim_description

        docstring = (
            "Do a thing.\n"
            "Args:\n"
            "    x: The input value.\n"
            "Returns:\n"
            "    The result."
        )
        result = trim_description(docstring)
        assert "Args:" not in result
        assert "Do a thing." in result

    def test_examples_header_stops(self):
        from mcp_common.tools.descriptions import trim_description

        result = trim_description("Parse data.\nExamples:\n  >>> parse('x')")
        assert "Examples:" not in result
        assert "Parse data." in result

    def test_notes_header_stops(self):
        from mcp_common.tools.descriptions import trim_description

        result = trim_description("Check health.\nNotes:\n  Must be called after init.")
        assert "Notes:" not in result


# ── websocket/auth.py (lines 106-107: JWT not available path) ──

class TestWebSocketAuthJWTUnavailable:
    """Cover verify_token when PyJWT is not installed."""

    def test_verify_token_no_jwt(self):
        from mcp_common.websocket.auth import WebSocketAuthenticator

        # req: REQ-GREENBASE-005 — the secret is at least 32 bytes so the
        # HMAC key-length rule PyJWT enforces is never tripped.
        auth = WebSocketAuthenticator(secret="test-secret-key-for-websocket-auth-tests")

        with patch("mcp_common.websocket.auth.JWT_AVAILABLE", False):
            result = auth.verify_token("some-token")
        assert result is None


# ── websocket/protocol.py (lines 80, 92, 99, 115) ──

class TestWebSocketProtocolFactoryMethods:
    """Cover WebSocketProtocol static factory methods."""

    def test_create_request_generates_correlation_id(self):
        from mcp_common.websocket.protocol import WebSocketProtocol

        msg = WebSocketProtocol.create_request("test_event", {"key": "val"})
        assert msg.correlation_id is not None
        assert len(msg.correlation_id) > 0
        assert msg.event == "test_event"

    def test_create_request_preserves_explicit_correlation_id(self):
        from mcp_common.websocket.protocol import WebSocketProtocol

        msg = WebSocketProtocol.create_request("ev", {}, correlation_id="my-id")
        assert msg.correlation_id == "my-id"

    def test_create_response_success(self):
        from mcp_common.websocket.protocol import MessageType, WebSocketProtocol

        request = WebSocketProtocol.create_request("ev", {})
        response = WebSocketProtocol.create_response(request, {"result": 1})
        assert response.type == MessageType.RESPONSE
        assert response.correlation_id == request.correlation_id
        assert response.error_message is None

    def test_create_response_error(self):
        from mcp_common.websocket.protocol import MessageType, WebSocketProtocol

        request = WebSocketProtocol.create_request("ev", {})
        response = WebSocketProtocol.create_response(request, {}, error="something failed")
        assert response.type == MessageType.ERROR
        assert response.error_message == "something failed"

    def test_create_event(self):
        from mcp_common.websocket.protocol import MessageType, WebSocketProtocol

        msg = WebSocketProtocol.create_event("room_event", {"data": 1}, room="room1")
        assert msg.type == MessageType.EVENT
        assert msg.room == "room1"

    def test_create_event_no_room(self):
        from mcp_common.websocket.protocol import MessageType, WebSocketProtocol

        msg = WebSocketProtocol.create_event("evt", {"data": 1})
        assert msg.type == MessageType.EVENT
        assert msg.room is None

    def test_create_error(self):
        from mcp_common.websocket.protocol import MessageType, WebSocketProtocol

        msg = WebSocketProtocol.create_error("ERR_001", "bad thing", correlation_id="c123")
        assert msg.type == MessageType.ERROR
        assert msg.error_code == "ERR_001"
        assert msg.error_message == "bad thing"
        assert msg.correlation_id == "c123"

    def test_create_error_no_correlation(self):
        from mcp_common.websocket.protocol import MessageType, WebSocketProtocol

        msg = WebSocketProtocol.create_error("E", "msg")
        assert msg.type == MessageType.ERROR
        assert msg.correlation_id is None


# ── parsing/tree_sitter/queries.py (lines 122-148) ──

class TestTreeSitterQueries:
    """Cover get_query and list_queries functions."""

    def test_get_query_python(self):
        from mcp_common.parsing.tree_sitter.queries import get_query

        result = get_query("python", "functions")
        assert result is not None
        assert "function" in result.lower()

    def test_get_query_unknown_language(self):
        from mcp_common.parsing.tree_sitter.queries import get_query

        assert get_query("rust", "function") is None

    def test_get_query_unknown_query_name(self):
        from mcp_common.parsing.tree_sitter.queries import get_query

        assert get_query("python", "nonexistent_query_xyz") is None

    def test_list_queries_python(self):
        from mcp_common.parsing.tree_sitter.queries import list_queries

        result = list_queries("python")
        assert isinstance(result, list)
        assert len(result) > 0

    def test_list_queries_unknown_language(self):
        from mcp_common.parsing.tree_sitter.queries import list_queries

        assert list_queries("rust") == []


# ── ui/panels.py (line 421: profile.value, line 467: default status style) ──

class TestServerPanelsEdgeCases:
    """Cover profile.value extraction and default status styling."""

    def test_backups_table_profile_with_value_attribute(self):
        """Profile as an enum-like object with .value should use .value."""
        from mcp_common.ui.panels import ServerPanels

        class FakeProfile:
            value = "standard"

        ServerPanels.backups_table([
            {"id": "a" * 8, "name": "test", "profile": FakeProfile(),
             "created_at": datetime(2026, 1, 1, 12, 0), "description": "desc"}
        ])

    def test_server_status_table_unknown_status(self):
        """Status value that matches no keyword gets default (unstyled) Text."""
        from mcp_common.ui.panels import ServerPanels

        ServerPanels.server_status_table([
            ["svc", "initializing", "1234", "warming up"]
        ])
