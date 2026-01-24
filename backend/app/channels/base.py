"""
Base classes and unified message format for all channels.

All channels convert to/from the UnifiedMessage format for consistent
processing through the AI orchestration layer.
"""

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class Channel(str, Enum):
    """Communication channel types."""

    VOICE = "voice"
    CHAT = "chat"
    EMAIL = "email"
    SMS = "sms"


class Direction(str, Enum):
    """Message direction."""

    INBOUND = "inbound"
    OUTBOUND = "outbound"


@dataclass
class Attachment:
    """File attachment in a message."""

    id: str
    filename: str
    content_type: str  # MIME type
    size: int  # Bytes
    url: str  # Download URL

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "filename": self.filename,
            "content_type": self.content_type,
            "size": self.size,
            "url": self.url,
        }


@dataclass
class UnifiedMessage:
    """
    Common message format across all channels.

    All channel handlers convert their native message format to this
    unified format for processing.
    """

    # Identity
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    conversation_id: str | None = None
    tenant_id: str = ""

    # Source
    channel: Channel = Channel.CHAT
    direction: Direction = Direction.INBOUND

    # Customer
    customer_id: str | None = None
    customer_identifier: str = ""  # Phone, email, or session ID

    # Content
    content: str = ""
    content_type: str = "text"  # 'text', 'audio_transcript', 'html'
    attachments: list[Attachment] = field(default_factory=list)

    # Metadata
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = field(default_factory=dict)

    # For replies
    reply_to: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "tenant_id": self.tenant_id,
            "channel": self.channel.value,
            "direction": self.direction.value,
            "customer_id": self.customer_id,
            "customer_identifier": self.customer_identifier,
            "content": self.content,
            "content_type": self.content_type,
            "attachments": [a.to_dict() for a in self.attachments],
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
            "reply_to": self.reply_to,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "UnifiedMessage":
        """Create UnifiedMessage from dictionary."""
        attachments = [
            Attachment(**a) for a in data.get("attachments", [])
        ]

        return cls(
            id=data.get("id", str(uuid.uuid4())),
            conversation_id=data.get("conversation_id"),
            tenant_id=data.get("tenant_id", ""),
            channel=Channel(data.get("channel", "chat")),
            direction=Direction(data.get("direction", "inbound")),
            customer_id=data.get("customer_id"),
            customer_identifier=data.get("customer_identifier", ""),
            content=data.get("content", ""),
            content_type=data.get("content_type", "text"),
            attachments=attachments,
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.utcnow(),
            metadata=data.get("metadata", {}),
            reply_to=data.get("reply_to"),
        )


@dataclass
class ChannelResponse:
    """Response to be sent through a channel."""

    content: str
    content_type: str = "text"  # 'text', 'html', 'audio'
    rich_content: dict[str, Any] | None = None  # Buttons, cards, etc.
    attachments: list[Attachment] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class ChannelHandler(ABC):
    """
    Abstract base class for channel handlers.

    Each channel implements this interface to handle its specific
    message format and transport.
    """

    @property
    @abstractmethod
    def channel_type(self) -> Channel:
        """Return the channel type this handler manages."""
        pass

    @abstractmethod
    async def receive_message(self, raw_data: Any) -> UnifiedMessage:
        """
        Convert channel-specific message to UnifiedMessage.

        Args:
            raw_data: Raw message data from the channel

        Returns:
            UnifiedMessage in common format
        """
        pass

    @abstractmethod
    async def send_response(
        self,
        message: UnifiedMessage,
        response: ChannelResponse,
    ) -> bool:
        """
        Send a response through this channel.

        Args:
            message: The original inbound message (for context)
            response: The response to send

        Returns:
            True if sent successfully
        """
        pass

    @abstractmethod
    async def format_response(
        self,
        content: str,
        rich_content: dict[str, Any] | None = None,
    ) -> ChannelResponse:
        """
        Format a response for this channel.

        Args:
            content: Raw response content
            rich_content: Optional rich content (buttons, cards)

        Returns:
            Formatted ChannelResponse
        """
        pass
