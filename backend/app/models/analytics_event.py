"""
AnalyticsEvent model - Event tracking for analytics.
"""

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant


class AnalyticsEvent(Base, UUIDMixin, TimestampMixin):
    """
    AnalyticsEvent model for tracking events.

    Flexible event storage for various analytics needs.
    """

    __tablename__ = "analytics_events"

    # Tenant relationship
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Event info
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)

    # Related entities (optional)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # Event properties (JSONB for flexibility)
    properties: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="analytics_events")

    # Indexes
    __table_args__ = (
        Index("ix_analytics_tenant_type", "tenant_id", "event_type"),
        Index("ix_analytics_tenant_created", "tenant_id", "created_at"),
        Index("ix_analytics_conversation", "conversation_id"),
        Index("ix_analytics_customer", "customer_id"),
    )

    def __repr__(self) -> str:
        return f"<AnalyticsEvent {self.event_type}>"
