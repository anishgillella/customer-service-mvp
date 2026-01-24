"""
Chat Widget Channel Handler.

Handles the embeddable chat widget communication via WebSocket.
Supports rich content (buttons, cards, quick replies) and file attachments.
"""

import logging
import re
import uuid
from typing import Any

from app.channels.base import (
    Attachment,
    Channel,
    ChannelHandler,
    ChannelResponse,
    Direction,
    UnifiedMessage,
)
from app.channels.websocket_manager import (
    ChatWebSocketManager,
    WidgetMessage,
    WidgetSession,
    get_websocket_manager,
)

logger = logging.getLogger(__name__)


class ChatWidgetChannelHandler(ChannelHandler):
    """
    Channel handler for the embeddable chat widget.

    Features:
    - Real-time WebSocket communication
    - Rich content support (buttons, cards, quick replies)
    - File/image attachments
    - Typing indicators
    - Session persistence
    """

    def __init__(self, ws_manager: ChatWebSocketManager | None = None):
        self._ws_manager = ws_manager or get_websocket_manager()

    @property
    def channel_type(self) -> Channel:
        return Channel.CHAT

    async def receive_message(self, raw_data: Any) -> UnifiedMessage:
        """
        Convert widget message to UnifiedMessage.

        Args:
            raw_data: Dict containing widget message data:
                - session_id: Widget session ID
                - tenant_id: Tenant ID
                - content: Message text
                - attachments: Optional file attachments
                - metadata: Additional data

        Returns:
            UnifiedMessage in common format
        """
        session_id = raw_data.get("session_id", "")
        tenant_id = raw_data.get("tenant_id", "")
        content = raw_data.get("content", "")
        visitor_id = raw_data.get("visitor_id")

        # Get session for additional context
        session = self._ws_manager.get_session(session_id)
        if session:
            tenant_id = session.tenant_id
            visitor_id = visitor_id or session.visitor_id

        # Parse attachments
        attachments = []
        for att in raw_data.get("attachments", []):
            attachments.append(
                Attachment(
                    id=att.get("id", str(uuid.uuid4())),
                    filename=att.get("filename", "file"),
                    content_type=att.get("content_type", "application/octet-stream"),
                    size=att.get("size", 0),
                    url=att.get("url", ""),
                )
            )

        # Build customer identifier
        # For chat, use session_id as primary, visitor_id if available
        customer_identifier = visitor_id or session_id

        return UnifiedMessage(
            tenant_id=tenant_id,
            channel=Channel.CHAT,
            direction=Direction.INBOUND,
            customer_identifier=customer_identifier,
            content=content,
            content_type="text",
            attachments=attachments,
            metadata={
                "session_id": session_id,
                "visitor_id": visitor_id,
                "user_agent": raw_data.get("user_agent"),
                "page_url": raw_data.get("page_url"),
                "referrer": raw_data.get("referrer"),
            },
        )

    async def send_response(
        self,
        message: UnifiedMessage,
        response: ChannelResponse,
    ) -> bool:
        """
        Send a response through the WebSocket.

        Args:
            message: The original inbound message
            response: The response to send

        Returns:
            True if sent successfully
        """
        session_id = message.metadata.get("session_id")
        if not session_id:
            logger.error("No session_id in message metadata")
            return False

        # Build widget message
        widget_message = WidgetMessage(
            type="message",
            content=response.content,
            metadata={
                "content_type": response.content_type,
                "rich_content": response.rich_content,
                "attachments": [a.to_dict() for a in response.attachments],
                "conversation_id": message.conversation_id,
            },
        )

        # Send via WebSocket manager
        success = await self._ws_manager.send_to_session(session_id, widget_message)

        if success:
            logger.info(f"Sent response to chat session {session_id}")
        else:
            logger.warning(f"Failed to send to session {session_id} - message queued")

        return success

    async def format_response(
        self,
        content: str,
        rich_content: dict[str, Any] | None = None,
    ) -> ChannelResponse:
        """
        Format a response for the chat widget.

        Chat widget supports full rich content - no need to strip formatting.

        Args:
            content: Raw response content
            rich_content: Optional rich content (buttons, cards, quick replies)

        Returns:
            Formatted ChannelResponse
        """
        # Chat widget can display markdown, so we keep formatting
        formatted_content = content

        # Build rich content structure if provided
        formatted_rich_content = None
        if rich_content:
            formatted_rich_content = self._format_rich_content(rich_content)

        return ChannelResponse(
            content=formatted_content,
            content_type="text",
            rich_content=formatted_rich_content,
            metadata={
                "supports_markdown": True,
                "supports_rich_content": True,
            },
        )

    def _format_rich_content(
        self, rich_content: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Format rich content for the widget.

        Supports:
        - buttons: Clickable action buttons
        - cards: Information cards with title, subtitle, image, actions
        - quick_replies: Quick response suggestions
        - carousel: Horizontal scrolling cards
        """
        formatted = {}

        # Handle buttons
        if "buttons" in rich_content:
            formatted["buttons"] = [
                {
                    "id": btn.get("id", str(uuid.uuid4())),
                    "label": btn.get("label", btn.get("text", "Button")),
                    "action": btn.get("action", "postback"),
                    "value": btn.get("value", btn.get("label", "")),
                    "style": btn.get("style", "default"),
                }
                for btn in rich_content["buttons"]
            ]

        # Handle cards
        if "cards" in rich_content:
            formatted["cards"] = [
                {
                    "id": card.get("id", str(uuid.uuid4())),
                    "title": card.get("title", ""),
                    "subtitle": card.get("subtitle"),
                    "image_url": card.get("image_url"),
                    "actions": card.get("actions", []),
                    "fields": card.get("fields", []),
                }
                for card in rich_content["cards"]
            ]

        # Handle quick replies
        if "quick_replies" in rich_content:
            formatted["quick_replies"] = [
                {
                    "id": qr.get("id", str(uuid.uuid4())),
                    "label": qr.get("label", qr.get("text", "")),
                    "value": qr.get("value", qr.get("label", "")),
                }
                for qr in rich_content["quick_replies"]
            ]

        # Pass through any tools used info
        if "tools_used" in rich_content:
            formatted["tools_used"] = rich_content["tools_used"]

        return formatted

    async def send_typing_indicator(
        self,
        session_id: str,
        is_typing: bool = True,
    ) -> None:
        """
        Send typing indicator to a session.

        Args:
            session_id: The session to notify
            is_typing: Whether the agent is typing
        """
        await self._ws_manager.send_typing_indicator(session_id, is_typing)

    async def handle_widget_message(
        self,
        session: WidgetSession,
        widget_message: WidgetMessage,
    ) -> ChannelResponse | None:
        """
        Handle an incoming widget message.

        This is called from the WebSocket endpoint when a message is received.

        Args:
            session: The widget session
            widget_message: The incoming message

        Returns:
            ChannelResponse if message should be responded to
        """
        message_type = widget_message.type

        if message_type == "typing":
            # Customer is typing - could broadcast to agents
            logger.debug(f"Customer typing in session {session.id}")
            return None

        elif message_type == "read":
            # Customer read messages - update read status
            logger.debug(f"Messages read in session {session.id}")
            return None

        elif message_type == "message":
            # Regular message - needs processing
            # This is handled by the route, not here
            return None

        else:
            logger.warning(f"Unknown widget message type: {message_type}")
            return None


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_handler: ChatWidgetChannelHandler | None = None


def get_chat_handler() -> ChatWidgetChannelHandler:
    """Get the singleton chat handler instance."""
    global _handler
    if _handler is None:
        _handler = ChatWidgetChannelHandler()
    return _handler
