"""
WebSocket Manager for Chat Widget.

Manages WebSocket connections, sessions, and real-time messaging
for the embeddable chat widget.
"""

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


@dataclass
class WidgetSession:
    """
    Chat widget session.

    Tracks a single chat widget session across potential reconnections.
    """

    id: str
    tenant_id: str
    websocket: WebSocket | None = None
    visitor_id: str | None = None  # Optional persistent visitor ID
    conversation_id: str | None = None
    connected_at: datetime = field(default_factory=datetime.utcnow)
    last_activity: datetime = field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = field(default_factory=dict)
    is_typing: bool = False

    @property
    def is_connected(self) -> bool:
        """Check if websocket is connected."""
        return self.websocket is not None


@dataclass
class WidgetMessage:
    """Message sent through the widget."""

    type: str  # 'message', 'typing', 'read', 'system'
    content: str | None = None
    session_id: str | None = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "content": self.content,
            "session_id": self.session_id,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WidgetMessage":
        return cls(
            type=data.get("type", "message"),
            content=data.get("content"),
            session_id=data.get("session_id"),
            timestamp=datetime.fromisoformat(data["timestamp"])
            if "timestamp" in data
            else datetime.utcnow(),
            metadata=data.get("metadata", {}),
        )


class ChatWebSocketManager:
    """
    Manages WebSocket connections for chat widgets.

    Features:
    - Connection pool management
    - Session tracking with reconnection support
    - Typing indicator broadcasting
    - Message queuing for offline sessions
    """

    def __init__(self):
        # Active WebSocket connections: session_id -> WebSocket
        self._connections: dict[str, WebSocket] = {}
        # Session data: session_id -> WidgetSession
        self._sessions: dict[str, WidgetSession] = {}
        # Tenant sessions: tenant_id -> set of session_ids
        self._tenant_sessions: dict[str, set[str]] = {}
        # Message handlers: callbacks for incoming messages
        self._message_handlers: list[Callable] = []
        # Pending messages for disconnected sessions
        self._pending_messages: dict[str, list[WidgetMessage]] = {}

    def create_session(
        self,
        tenant_id: str,
        visitor_id: str | None = None,
    ) -> WidgetSession:
        """
        Create a new chat session.

        Args:
            tenant_id: The tenant this session belongs to
            visitor_id: Optional persistent visitor ID for returning users

        Returns:
            New WidgetSession
        """
        session_id = str(uuid.uuid4())

        session = WidgetSession(
            id=session_id,
            tenant_id=tenant_id,
            visitor_id=visitor_id,
        )

        self._sessions[session_id] = session

        # Track by tenant
        if tenant_id not in self._tenant_sessions:
            self._tenant_sessions[tenant_id] = set()
        self._tenant_sessions[tenant_id].add(session_id)

        logger.info(f"Created chat session {session_id} for tenant {tenant_id}")
        return session

    def get_session(self, session_id: str) -> WidgetSession | None:
        """Get a session by ID."""
        return self._sessions.get(session_id)

    async def connect(
        self,
        websocket: WebSocket,
        session_id: str,
    ) -> WidgetSession | None:
        """
        Connect a WebSocket to a session.

        Args:
            websocket: The WebSocket connection
            session_id: The session to connect to

        Returns:
            The session if found, None otherwise
        """
        session = self._sessions.get(session_id)
        if not session:
            logger.warning(f"Session {session_id} not found for connection")
            return None

        await websocket.accept()

        # Update session
        session.websocket = websocket
        session.connected_at = datetime.utcnow()
        session.last_activity = datetime.utcnow()

        # Track connection
        self._connections[session_id] = websocket

        logger.info(f"WebSocket connected for session {session_id}")

        # Send any pending messages
        await self._deliver_pending_messages(session_id)

        # Send welcome message
        await self.send_to_session(
            session_id,
            WidgetMessage(
                type="system",
                content="connected",
                metadata={"session_id": session_id},
            ),
        )

        return session

    async def disconnect(self, session_id: str) -> None:
        """
        Disconnect a WebSocket from a session.

        Session is preserved for potential reconnection.
        """
        session = self._sessions.get(session_id)
        if session:
            session.websocket = None

        self._connections.pop(session_id, None)

        logger.info(f"WebSocket disconnected for session {session_id}")

    def end_session(self, session_id: str) -> None:
        """
        End a session completely.

        Removes session and cleans up all resources.
        """
        session = self._sessions.pop(session_id, None)
        if session:
            # Remove from tenant tracking
            tenant_sessions = self._tenant_sessions.get(session.tenant_id)
            if tenant_sessions:
                tenant_sessions.discard(session_id)

            # Clean up connection
            self._connections.pop(session_id, None)

            # Clean up pending messages
            self._pending_messages.pop(session_id, None)

            logger.info(f"Ended session {session_id}")

    async def send_to_session(
        self,
        session_id: str,
        message: WidgetMessage,
    ) -> bool:
        """
        Send a message to a specific session.

        If session is disconnected, queues message for later delivery.

        Returns:
            True if sent immediately, False if queued
        """
        websocket = self._connections.get(session_id)

        if websocket:
            try:
                await websocket.send_json(message.to_dict())
                return True
            except Exception as e:
                logger.error(f"Error sending to session {session_id}: {e}")
                # Queue for retry
                self._queue_message(session_id, message)
                return False
        else:
            # Queue for when session reconnects
            self._queue_message(session_id, message)
            return False

    async def broadcast_to_tenant(
        self,
        tenant_id: str,
        message: WidgetMessage,
        exclude_session: str | None = None,
    ) -> int:
        """
        Broadcast a message to all sessions for a tenant.

        Args:
            tenant_id: Tenant to broadcast to
            message: Message to send
            exclude_session: Optional session to exclude

        Returns:
            Number of sessions messaged
        """
        session_ids = self._tenant_sessions.get(tenant_id, set())
        sent_count = 0

        for session_id in session_ids:
            if session_id != exclude_session:
                if await self.send_to_session(session_id, message):
                    sent_count += 1

        return sent_count

    async def send_typing_indicator(
        self,
        session_id: str,
        is_typing: bool = True,
    ) -> None:
        """
        Send typing indicator to a session.

        Args:
            session_id: Session to notify
            is_typing: Whether agent is typing
        """
        await self.send_to_session(
            session_id,
            WidgetMessage(
                type="typing",
                metadata={"is_typing": is_typing},
            ),
        )

    async def receive_message(
        self,
        session_id: str,
        websocket: WebSocket,
    ) -> WidgetMessage | None:
        """
        Receive a message from a WebSocket.

        Args:
            session_id: The session ID
            websocket: The WebSocket to receive from

        Returns:
            WidgetMessage if received, None on disconnect
        """
        try:
            data = await websocket.receive_json()

            # Update session activity
            session = self._sessions.get(session_id)
            if session:
                session.last_activity = datetime.utcnow()

            message = WidgetMessage.from_dict(data)
            message.session_id = session_id

            return message

        except WebSocketDisconnect:
            await self.disconnect(session_id)
            return None
        except Exception as e:
            logger.error(f"Error receiving from session {session_id}: {e}")
            return None

    def on_message(self, handler: Callable) -> None:
        """Register a message handler callback."""
        self._message_handlers.append(handler)

    async def process_incoming(self, message: WidgetMessage) -> None:
        """Process an incoming message through handlers."""
        for handler in self._message_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(message)
                else:
                    handler(message)
            except Exception as e:
                logger.error(f"Error in message handler: {e}")

    def _queue_message(self, session_id: str, message: WidgetMessage) -> None:
        """Queue a message for later delivery."""
        if session_id not in self._pending_messages:
            self._pending_messages[session_id] = []

        # Limit queue size
        if len(self._pending_messages[session_id]) < 100:
            self._pending_messages[session_id].append(message)

    async def _deliver_pending_messages(self, session_id: str) -> None:
        """Deliver any pending messages to a reconnected session."""
        pending = self._pending_messages.pop(session_id, [])

        for message in pending:
            await self.send_to_session(session_id, message)

        if pending:
            logger.info(f"Delivered {len(pending)} pending messages to {session_id}")

    def get_active_sessions(self, tenant_id: str | None = None) -> list[WidgetSession]:
        """Get all active (connected) sessions, optionally filtered by tenant."""
        sessions = []

        for session_id, session in self._sessions.items():
            if tenant_id and session.tenant_id != tenant_id:
                continue
            if session.is_connected:
                sessions.append(session)

        return sessions

    def get_session_count(self, tenant_id: str | None = None) -> dict[str, int]:
        """Get session statistics."""
        if tenant_id:
            session_ids = self._tenant_sessions.get(tenant_id, set())
            total = len(session_ids)
            connected = sum(
                1 for sid in session_ids if self._connections.get(sid) is not None
            )
        else:
            total = len(self._sessions)
            connected = len(self._connections)

        return {
            "total": total,
            "connected": connected,
            "disconnected": total - connected,
        }


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_manager: ChatWebSocketManager | None = None


def get_websocket_manager() -> ChatWebSocketManager:
    """Get the singleton WebSocket manager instance."""
    global _manager
    if _manager is None:
        _manager = ChatWebSocketManager()
    return _manager
