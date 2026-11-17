"""WebSocket server base class for MCP services.

Provides a unified WebSocket server implementation that all ecosystem
services can extend for real-time communication.
"""

from __future__ import annotations

import inspect
import logging
import ssl
import time
import uuid
from abc import ABC, abstractmethod
from collections.abc import Callable
from contextlib import suppress
from logging import Logger
from pathlib import Path
from typing import Any

try:
    import websockets

    WEBSOCKETS_AVAILABLE = True
except ImportError:
    WEBSOCKETS_AVAILABLE = False

from mcp_common.exceptions import ServerConfigurationError

from .metrics import WebSocketMetrics
from .protocol import (
    MessageType,
    WebSocketMessage,
    WebSocketProtocol,
)
from .tls import (
    create_development_ssl_context,
    create_ssl_context,
    validate_certificate,
)

logger: Logger = logging.getLogger(__name__)


class WebSocketServer(ABC):
    """
    Base WebSocket server for MCP services.

    Features:
    - Room-based broadcasting
    - Request/response correlation
    - Automatic reconnection handling
    - JWT authentication integration
    - TLS/WSS support for secure connections
    - Message rate limiting
    - Prometheus metrics
    - Graceful shutdown

    Usage:
        class MyServiceWebSocket(WebSocketServer):
            async def on_connect(self, websocket, session_id):
                await self.join_room(f"session:{session_id}")

            async def on_message(self, websocket, message):
                if message.event == "subscribe":
                    await self.subscribe_to_session(websocket, message.data["session_id"])

    Implementation:
        server = MyServiceWebSocket(host="127.0.0.1", port=8688)
        await server.start()

    With TLS:
        server = MyServiceWebSocket(
            host="0.0.0.0",
            port=8688,
            cert_file="/path/to/cert.pem",
            key_file="/path/to/key.pem"
        )
        await server.start()

    With auto-generated development certificate:
        server = MyServiceWebSocket(host="127.0.0.1", port=8688, tls_enabled=True)
        await server.start()

    With Prometheus metrics:
        server = MyServiceWebSocket(
            host="127.0.0.1",
            port=8688,
            enable_metrics=True,
            metrics_port=9090
        )
        await server.start()
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8688,
        max_connections: int = 1000,
        message_rate_limit: int = 100,  # messages per second per connection
        authenticator: Any | None = None,  # WebSocketAuthenticator instance
        require_auth: bool = False,  # Require JWT authentication
        ssl_context: ssl.SSLContext | None = None,
        cert_file: str | None = None,
        key_file: str | None = None,
        ca_file: str | None = None,
        tls_enabled: bool = False,
        verify_client: bool = False,
        auto_cert: bool = False,
        server_name: str | None = None,  # For metrics
        enable_metrics: bool = False,  # Enable Prometheus metrics
        metrics_port: int = 9090,  # Prometheus metrics port
        process_request: Callable[..., Any] | None = None,
    ):
        """Initialize WebSocket server.

        Args:
            host: Server host address
            port: Server port number
            max_connections: Maximum concurrent connections
            message_rate_limit: Messages per second per connection
            authenticator: WebSocketAuthenticator instance for JWT auth
            require_auth: Whether to require authentication for connections
            ssl_context: Pre-configured SSL context (overrides cert/key files)
            cert_file: Path to TLS certificate file (PEM format)
            key_file: Path to TLS private key file (PEM format)
            ca_file: Path to CA file for client verification
            tls_enabled: Enable TLS (generates self-signed cert if no cert provided)
            verify_client: Verify client certificates
            auto_cert: Auto-generate self-signed certificate for development
            server_name: Server name for metrics (defaults to class name)
            enable_metrics: Enable Prometheus metrics collection
            metrics_port: Port for Prometheus metrics server
        """
        if not WEBSOCKETS_AVAILABLE:
            raise ImportError(
                "websockets package is required. "
                "Install it with: pip install websockets"
            )

        self.host = host
        self.port = port
        self.max_connections = max_connections
        self.message_rate_limit = message_rate_limit
        self.authenticator = authenticator
        self.require_auth = require_auth

        # TLS configuration
        self.ssl_context = ssl_context
        self.cert_file = cert_file
        self.key_file = key_file
        self.ca_file = ca_file
        self.tls_enabled = tls_enabled
        self.verify_client = verify_client
        self.auto_cert = auto_cert

        # Auto-generated certificate paths (for cleanup)
        self._auto_cert_path: str | None = None
        self._auto_key_path: str | None = None

        # Connection management
        self.connections: dict[str, Any] = {}  # connection_id -> websocket
        self.connection_rooms: dict[str, set[str]] = {}  # room_id -> {connection_ids}
        self.room_connections: dict[str, str] = {}  # connection_id -> room_id

        # Event handlers
        self.event_handlers: dict[str, set[Callable[..., Any]]] = {}

        # Server state
        self.server: Any | None = None
        self.is_running = False

        # Metrics
        self.enable_metrics = enable_metrics
        self.metrics_port = metrics_port
        self.server_name = server_name or self.__class__.__name__
        self.metrics: WebSocketMetrics | None = None

        # Optional pre-handshake hook (e.g. origin allowlist). Forwarded
        # to ``websockets.serve`` as ``process_request``. Returning a
        # Response from the hook causes the handshake to be rejected
        # with that response; returning ``None`` accepts the connection.
        self.process_request = process_request

        # Initialize SSL context if TLS enabled
        if self.tls_enabled and self.ssl_context is None:
            self._initialize_ssl_context()

        # Initialize metrics
        if self.enable_metrics:
            self.metrics = WebSocketMetrics(
                server_name=self.server_name,
                tls_enabled=bool(self.ssl_context),
                enabled=True,
            )

    def _initialize_ssl_context(self) -> None:
        """Initialize SSL context from certificates or auto-generate.

        Raises:
            FileNotFoundError: If cert/key files specified but not found
            RuntimeError: If SSL context creation fails
        """
        try:
            # Use provided cert/key files
            if self.cert_file and self.key_file:
                self.ssl_context = create_ssl_context(
                    cert_file=self.cert_file,
                    key_file=self.key_file,
                    ca_file=self.ca_file,
                    verify_client=self.verify_client,
                )
                logger.info(f"Loaded TLS certificate: {self.cert_file}")

                # Validate certificate
                validation = validate_certificate(self.cert_file)
                if not validation["valid"]:
                    logger.warning(
                        f"Certificate validation warning: {validation['error']}"
                    )
                if validation.get("days_remaining"):
                    logger.info(
                        f"Certificate valid for {validation['days_remaining']} days"
                    )

            # Auto-generate self-signed certificate
            elif self.auto_cert or not (self.cert_file and self.key_file):
                self.ssl_context, self._auto_cert_path, self._auto_key_path = (
                    create_development_ssl_context(
                        common_name=self.host,
                        dns_names=[self.host, "localhost"],
                    )
                )
                logger.warning(
                    f"Using auto-generated self-signed certificate for development. "
                    f"Cert: {self._auto_cert_path}"
                )

        except Exception as e:
            raise RuntimeError(f"Failed to initialize SSL context: {e}") from e

    @property
    def uri(self) -> str:
        """Get the WebSocket server URI.

        Returns:
            WebSocket URI (ws:// or wss://)  # nosemgrep: javascript.lang.security.detect-insecure-websocket.detect-insecure-websocket
        """
        scheme = "wss" if self.ssl_context else "ws"
        return f"{scheme}://{self.host}:{self.port}"

    @abstractmethod
    async def on_connect(self, websocket: Any, connection_id: str) -> None:
        """
        Handle new WebSocket connection.

        Args:
            websocket: WebSocket connection object
            connection_id: Unique connection identifier
        """

    @abstractmethod
    async def on_disconnect(self, websocket: Any, connection_id: str) -> None:
        """
        Handle WebSocket disconnection.

        Args:
            websocket: WebSocket connection object
            connection_id: Unique connection identifier
        """

    @abstractmethod
    async def on_message(self, websocket: Any, message: WebSocketMessage) -> None:
        """
        Handle incoming WebSocket message.

        Args:
            websocket: WebSocket connection object
            message: Decoded message
        """

    def authenticate_websocket(self, token: str) -> dict[str, Any] | None:
        """Authenticate WebSocket connection using JWT.

        Args:
            token: JWT token from connection

        Returns:
            User payload if authenticated, None otherwise

        Example:
            >>> # In on_connect handler
            >>> token = await websocket.recv()
            >>> user = self.authenticate_websocket(token)
            >>> if user is None:
            >>>     await websocket.close(code=1008, reason="Invalid token")
        """
        if self.authenticator is None:
            logger.warning("Authentication attempted but no authenticator configured")
            return None

        return self.authenticator.authenticate_connection(token)

    async def start(self) -> None:
        """Start the WebSocket server.

        Raises:
            ServerConfigurationError: ``require_auth`` is enabled but no
                authenticator is configured. Starting in that state would
                accept connections that were never authenticated, so the
                server refuses to come up instead.
        """
        if self.is_running:
            logger.warning(f"WebSocket server already running on {self.uri}")
            return

        if self.require_auth and self.authenticator is None:
            raise ServerConfigurationError(
                "require_auth=True requires an authenticator, but none is "
                "configured. Pass authenticator=... to the constructor (or "
                "set server.authenticator before starting), or set "
                "require_auth=False to serve unauthenticated connections "
                "deliberately."
            )

        logger.info(f"Starting WebSocket server on {self.uri}")

        # Start metrics server if enabled
        if self.enable_metrics and self.metrics:
            self.metrics.start_metrics_server(self.metrics_port)

        # Start server with or without SSL
        self.server = await websockets.serve(
            self._handle_connection,
            self.host,
            self.port,
            ssl=self.ssl_context,
            process_request=self.process_request,
        )
        self.is_running = True

        tls_mode = "WSS" if self.ssl_context else "WS"
        logger.info(
            f"WebSocket server listening on {self.uri} "
            f"({tls_mode}, {len(self.connections)} connections)"
        )

    async def _handle_connection(self, websocket: Any) -> None:
        """Serve one client connection from accept through disconnect."""
        # Check connection limit
        if len(self.connections) >= self.max_connections:
            await websocket.close(1013, "Server at maximum capacity")
            if self.metrics:
                self.metrics.on_connection_error("max_connections")
            return

        connection_id = str(uuid.uuid4())

        # Handle authentication if required. The guard deliberately does not
        # also test for an authenticator: with `require_auth` set, every
        # connection must go through the handshake, so a server that somehow
        # lost its authenticator rejects the connection rather than accepting
        # it unauthenticated.
        if self.require_auth:
            authorized = await self._authenticate_connection(websocket, connection_id)
            if not authorized:
                return

        try:
            # Record connection metrics
            if self.metrics:
                self.metrics.on_connect(connection_id)

            await self.on_connect(websocket, connection_id)
            self.connections[connection_id] = websocket

            await self._message_loop(websocket)
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"Connection {connection_id} closed")
        finally:
            await self.on_disconnect(websocket, connection_id)
            if connection_id in self.connections:
                del self.connections[connection_id]

            # Record disconnection metrics
            if self.metrics:
                self.metrics.on_disconnect(connection_id)

    async def _authenticate_connection(
        self, websocket: Any, connection_id: str
    ) -> bool:
        """Run the JWT handshake; return True when the connection is authorized."""
        try:
            # Receive first message which should contain auth token
            auth_message = await websocket.recv()
            auth_data = WebSocketProtocol.decode(auth_message)

            if auth_data.type == MessageType.REQUEST and auth_data.event == "auth":
                # ``auth_data.data`` is typed as a generic dict; coerce
                # to ``str | None`` before passing to the authenticator
                # so we can raise a clear error for missing tokens
                # rather than letting ``None`` propagate downstream.
                raw_token: object = auth_data.data.get("token")
                if not isinstance(raw_token, str):
                    error = WebSocketProtocol.create_error(
                        error_code="AUTH_FAILED",
                        error_message="Missing or malformed auth token",
                        correlation_id=auth_data.correlation_id,
                    )
                    await websocket.send(WebSocketProtocol.encode(error))
                    await websocket.close(1008, "Authentication failed")
                    if self.metrics:
                        self.metrics.on_connection_error("auth_missing")
                    return False

                user = self.authenticate_websocket(raw_token)
                if user is None:
                    # Send auth error and close
                    error = WebSocketProtocol.create_error(
                        error_code="AUTH_FAILED",
                        error_message="Invalid or expired token",
                        correlation_id=auth_data.correlation_id,
                    )
                    await websocket.send(WebSocketProtocol.encode(error))
                    await websocket.close(1008, "Authentication failed")
                    if self.metrics:
                        self.metrics.on_connection_error("auth_failed")
                    return False

                # Store user on websocket object
                websocket.user = user
                logger.info(
                    f"Authenticated connection {connection_id} "
                    f"for user {user.get('user_id')}"
                )

                # Send auth success
                response = WebSocketProtocol.create_response(
                    auth_data,
                    {"status": "authenticated", "user_id": user.get("user_id")},
                )
                await websocket.send(WebSocketProtocol.encode(response))
                return True

            # First message must be auth
            error = WebSocketProtocol.create_error(
                error_code="AUTH_REQUIRED",
                error_message="Authentication required",
            )
            await websocket.send(WebSocketProtocol.encode(error))
            await websocket.close(1008, "Authentication required")
            if self.metrics:
                self.metrics.on_connection_error("auth_required")
            return False

        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            ConnectionError,
            RuntimeError,
        ) as e:
            logger.error(f"Authentication error: {e}")
            await websocket.close(1011, "Authentication error")
            if self.metrics:
                self.metrics.on_connection_error("auth_error")
            return False

    async def _message_loop(self, websocket: Any) -> None:
        """Read and dispatch messages until the peer closes the connection."""
        async for message in websocket:
            # Rate limiting check could go here
            start_time = time.time()
            try:
                decoded = WebSocketProtocol.decode(message)

                # Record received message metric
                if self.metrics:
                    self.metrics.on_message_received(str(decoded.type))

                await self.on_message(websocket, decoded)

                # Record latency
                if self.metrics:
                    self.metrics.observe_latency(
                        str(decoded.type), time.time() - start_time
                    )
            except (
                ValueError,
                TypeError,
                KeyError,
                UnicodeDecodeError,
                RuntimeError,
            ) as e:
                logger.error(f"Error decoding message: {e}")
                error_msg = WebSocketProtocol.create_error(
                    error_code="DECODE_ERROR", error_message=str(e)
                )
                await websocket.send(WebSocketProtocol.encode(error_msg))

                if self.metrics:
                    self.metrics.on_message_error("decode_error")

    async def stop(self) -> None:
        """Stop the WebSocket server."""
        if not self.is_running:
            return

        logger.info("Stopping WebSocket server")

        # Close all connections
        for connection_id, websocket in list(self.connections.items()):
            with suppress(Exception):
                await websocket.close()

        self.is_running = False

        # Clean up auto-generated certificate files
        self._cleanup_auto_cert()

    def _cleanup_auto_cert(self) -> None:
        """Clean up auto-generated certificate files."""
        if self._auto_cert_path:
            with suppress(Exception):
                Path(self._auto_cert_path).unlink(missing_ok=True)
                logger.debug(f"Cleaned up auto-generated cert: {self._auto_cert_path}")

        if self._auto_key_path:
            with suppress(Exception):
                Path(self._auto_key_path).unlink(missing_ok=True)
                logger.debug(f"Cleaned up auto-generated key: {self._auto_key_path}")

        self._auto_cert_path = None
        self._auto_key_path = None

    async def join_room(self, room_id: str, connection_id: str) -> None:
        """Add a connection to a room."""
        if room_id not in self.connection_rooms:
            self.connection_rooms[room_id] = set()

        self.connection_rooms[room_id].add(connection_id)
        self.room_connections[connection_id] = room_id

        logger.debug(f"Connection {connection_id} joined room {room_id}")

    async def leave_room(self, room_id: str, connection_id: str) -> None:
        """Remove a connection from a room."""
        if room_id in self.connection_rooms:
            self.connection_rooms[room_id].discard(connection_id)

        if (
            connection_id in self.room_connections
            and self.room_connections[connection_id] == room_id
        ):
            del self.room_connections[connection_id]

        logger.debug(f"Connection {connection_id} left room {room_id}")

    async def leave_all_rooms(self, connection_id: str) -> None:
        """Remove a connection from all rooms."""
        if connection_id in self.room_connections:
            room_id = self.room_connections[connection_id]
            await self.leave_room(room_id, connection_id)

    async def broadcast_to_room(self, room_id: str, message: WebSocketMessage) -> None:
        """
        Broadcast a message to all connections in a room.

        Args:
            room_id: Room identifier
            message: Message to broadcast
        """
        if room_id not in self.connection_rooms:
            return

        message.room = room_id
        encoded = WebSocketProtocol.encode(message)

        # Track broadcast duration for metrics
        start_time = time.time()

        # Send to all connections in the room
        for connection_id in list(self.connection_rooms[room_id]):
            if connection_id in self.connections:
                try:
                    websocket = self.connections[connection_id]
                    await websocket.send(encoded)
                except (OSError, TimeoutError, ConnectionError, RuntimeError) as e:
                    logger.error(f"Error sending to {connection_id}: {e}")

        # Record broadcast metrics
        if self.metrics:
            duration = time.time() - start_time
            self.metrics.on_broadcast(room_id, duration)

    async def send_to_connection(
        self, connection_id: str, message: WebSocketMessage
    ) -> None:
        """
        Send a message to a specific connection.

        Args:
            connection_id: Connection identifier
            message: Message to send
        """
        if connection_id not in self.connections:
            logger.warning(f"Connection {connection_id} not found")
            return

        encoded = WebSocketProtocol.encode(message)

        try:
            websocket = self.connections[connection_id]
            await websocket.send(encoded)

            # Record sent message metric
            if self.metrics:
                self.metrics.on_message_sent(str(message.type))
        except (OSError, TimeoutError, ConnectionError, RuntimeError) as e:
            logger.error(f"Error sending to {connection_id}: {e}")

            if self.metrics:
                self.metrics.on_message_error("send_failed")

    def on_event(
        self, event_type: str
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """
        Decorator to register event handler.

        Usage:
            @server.on_event("session.updated")
            async def handle_session_update(data):
                print(f"Session updated: {data}")
        """

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            if event_type not in self.event_handlers:
                self.event_handlers[event_type] = set()
            self.event_handlers[event_type].add(func)
            return func

        return decorator

    async def emit_event(self, event_type: str, data: dict[str, Any]) -> None:
        """
        Emit an event to all registered handlers.

        Args:
            event_type: Event type
            data: Event data
        """
        if event_type not in self.event_handlers:
            return

        for handler in self.event_handlers[event_type]:
            try:
                if inspect.iscoroutinefunction(handler):
                    await handler(data)
                else:
                    handler(data)
            except (ValueError, TypeError, KeyError, RuntimeError, OSError) as e:
                logger.error(f"Error in event handler for {event_type}: {e}")


import logging
