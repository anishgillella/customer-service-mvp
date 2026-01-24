"""
Tenant model - Travel companies (airlines, OTAs, TMCs).
"""

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import SoftDeleteMixin, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.customer import Customer
    from app.models.booking import Booking
    from app.models.conversation import Conversation
    from app.models.ticket import Ticket
    from app.models.knowledge_document import KnowledgeDocument
    from app.models.analytics_event import AnalyticsEvent


class TenantType(str, Enum):
    """Types of travel companies."""

    AIRLINE = "airline"
    OTA = "ota"
    TMC = "tmc"
    AIRPORT = "airport"


class TenantStatus(str, Enum):
    """Tenant lifecycle states."""

    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"
    DELETED = "deleted"


class Tenant(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    Tenant model representing a travel company.

    Each tenant has isolated data and configuration.
    Config is stored as JSONB for flexible schema.
    """

    __tablename__ = "tenants"

    # Basic info
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    type: Mapped[TenantType] = mapped_column(String(50), nullable=False)
    status: Mapped[TenantStatus] = mapped_column(
        String(50), nullable=False, default=TenantStatus.PENDING
    )

    # Configuration (JSONB for flexibility)
    # Contains: branding, voice, channels, escalation, policies
    config: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # Contact info
    support_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Relationships
    users: Mapped[list["User"]] = relationship("User", back_populates="tenant")
    customers: Mapped[list["Customer"]] = relationship("Customer", back_populates="tenant")
    bookings: Mapped[list["Booking"]] = relationship("Booking", back_populates="tenant")
    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation", back_populates="tenant"
    )
    tickets: Mapped[list["Ticket"]] = relationship("Ticket", back_populates="tenant")
    knowledge_documents: Mapped[list["KnowledgeDocument"]] = relationship(
        "KnowledgeDocument", back_populates="tenant"
    )
    analytics_events: Mapped[list["AnalyticsEvent"]] = relationship(
        "AnalyticsEvent", back_populates="tenant"
    )

    # Indexes
    __table_args__ = (
        Index("ix_tenants_slug", "slug"),
        Index("ix_tenants_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<Tenant {self.name} ({self.slug})>"

    @property
    def branding(self) -> dict:
        """Get branding configuration."""
        return self.config.get("branding", {})

    @property
    def voice_config(self) -> dict:
        """Get voice channel configuration."""
        return self.config.get("voice", {})

    @property
    def channels_config(self) -> dict:
        """Get channels configuration."""
        return self.config.get("channels", {})

    @property
    def escalation_config(self) -> dict:
        """Get escalation configuration."""
        return self.config.get("escalation", {})

    @property
    def policies_config(self) -> dict:
        """Get policies configuration."""
        return self.config.get("policies", {})
