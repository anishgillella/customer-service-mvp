"""
Conversation model - Customer support conversation sessions.
"""

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant
    from app.models.customer import Customer
    from app.models.booking import Booking
    from app.models.message import Message
    from app.models.ticket import Ticket
    from app.models.conversation_analytics import ConversationAnalytics


class Channel(str, Enum):
    """Communication channels."""

    VOICE = "voice"
    CHAT = "chat"
    EMAIL = "email"
    SMS = "sms"


class ConversationStatus(str, Enum):
    """Conversation lifecycle states."""

    ACTIVE = "active"
    WAITING = "waiting"  # Waiting for customer response
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    ABANDONED = "abandoned"


class AgentType(str, Enum):
    """AI agent types."""

    MAIN_SUPPORT = "main_support"
    COMPLAINTS = "complaints"
    VIP_CONCIERGE = "vip_concierge"


class ResolvedBy(str, Enum):
    """How conversation was resolved."""

    AI = "ai"
    HUMAN = "human"
    CUSTOMER = "customer"  # Customer ended/abandoned


class Conversation(Base, UUIDMixin, TimestampMixin):
    """
    Conversation model for support sessions.

    Tracks the full conversation lifecycle including agent handoffs.
    """

    __tablename__ = "conversations"

    # Tenant relationship
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Customer relationship (optional, may not be identified immediately)
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Related booking (optional)
    booking_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("bookings.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Channel info
    channel: Mapped[Channel] = mapped_column(String(20), nullable=False)
    channel_session_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )  # External session ID (VAPI, etc.)

    # Status
    status: Mapped[ConversationStatus] = mapped_column(
        String(20), nullable=False, default=ConversationStatus.ACTIVE
    )

    # Current agent
    current_agent: Mapped[AgentType | None] = mapped_column(String(50), nullable=True)

    # Timing
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Resolution
    resolved_by: Mapped[ResolvedBy | None] = mapped_column(String(20), nullable=True)
    resolution_summary: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    # Customer feedback
    satisfaction_score: Mapped[int | None] = mapped_column(nullable=True)  # 1-5 rating
    feedback_text: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    # Metadata (JSONB for flexibility)
    # Contains: sentiment_history, agent_switches, tool_calls_summary
    conversation_metadata: Mapped[dict] = mapped_column(
        "metadata",  # Keep the database column name as "metadata"
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="conversations")
    customer: Mapped["Customer"] = relationship("Customer", back_populates="conversations")
    booking: Mapped["Booking"] = relationship("Booking", back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(
        "Message", back_populates="conversation", cascade="all, delete-orphan"
    )
    tickets: Mapped[list["Ticket"]] = relationship("Ticket", back_populates="conversation")
    analytics: Mapped["ConversationAnalytics | None"] = relationship(
        "ConversationAnalytics", back_populates="conversation", uselist=False
    )

    # Indexes
    __table_args__ = (
        Index("ix_conversations_tenant_status", "tenant_id", "status"),
        Index("ix_conversations_tenant_channel", "tenant_id", "channel"),
        Index("ix_conversations_customer", "customer_id"),
        Index("ix_conversations_booking", "booking_id"),
        Index("ix_conversations_started", "started_at"),
        Index("ix_conversations_tenant", "tenant_id"),
    )

    def __repr__(self) -> str:
        return f"<Conversation {self.id} ({self.channel}/{self.status})>"

    @property
    def is_active(self) -> bool:
        """Check if conversation is still active."""
        return self.status in (ConversationStatus.ACTIVE, ConversationStatus.WAITING)

    @property
    def duration_seconds(self) -> int | None:
        """Calculate conversation duration in seconds."""
        if self.ended_at:
            delta = self.ended_at - self.started_at
            return int(delta.total_seconds())
        return None
