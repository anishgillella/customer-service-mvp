"""
Message model - Individual messages in conversations.
"""

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin
from app.models.conversation import AgentType, Channel

if TYPE_CHECKING:
    from app.models.conversation import Conversation


class MessageRole(str, Enum):
    """Message sender role."""

    CUSTOMER = "customer"  # End customer message
    AGENT = "agent"  # AI agent response
    SYSTEM = "system"  # System messages (notifications, etc.)
    HUMAN = "human"  # Human agent message (after escalation)


class Message(Base, UUIDMixin, TimestampMixin):
    """
    Message model for individual messages in conversations.

    Stores content, role, sentiment, and any tools called.
    """

    __tablename__ = "messages"

    # Conversation relationship
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Message info
    role: Mapped[MessageRole] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # Channel used for this message (might differ within conversation)
    channel: Mapped[Channel] = mapped_column(String(20), nullable=False)

    # For agent messages: which agent responded
    agent_type: Mapped[AgentType | None] = mapped_column(String(50), nullable=True)

    # Sentiment analysis
    sentiment_score: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )  # -1 to 1
    frustration_score: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )  # 0 to 1
    urgency_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0 to 1

    # Tools called (for agent messages)
    tools_called: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # Token usage (for cost tracking)
    input_tokens: Mapped[int | None] = mapped_column(nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(nullable=True)

    # Attachments (JSONB for flexibility)
    # Contains: [{type: "image", url: "...", filename: "..."}]
    attachments: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    # Relationships
    conversation: Mapped["Conversation"] = relationship(
        "Conversation", back_populates="messages"
    )

    # Indexes
    __table_args__ = (
        Index("ix_messages_conversation", "conversation_id"),
        Index("ix_messages_conversation_created", "conversation_id", "created_at"),
        Index("ix_messages_role", "role"),
    )

    def __repr__(self) -> str:
        preview = self.content[:50] + "..." if len(self.content) > 50 else self.content
        return f"<Message {self.role}: {preview}>"
