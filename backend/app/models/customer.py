"""
Customer model - End customers who contact support.
"""

import uuid
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant
    from app.models.conversation import Conversation


class LoyaltyTier(str, Enum):
    """Customer loyalty tiers."""

    STANDARD = "standard"
    SILVER = "silver"
    GOLD = "gold"
    PLATINUM = "platinum"


class Customer(Base, UUIDMixin, TimestampMixin):
    """
    Customer model for end users who contact support.

    Customers are identified (not authenticated) during conversations.
    They can be matched via phone, email, or loyalty ID.
    """

    __tablename__ = "customers"

    # Tenant relationship
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Contact info
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Name
    first_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Loyalty program
    loyalty_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    loyalty_tier: Mapped[LoyaltyTier | None] = mapped_column(String(50), nullable=True)

    # Preferences and metadata (JSONB for flexibility)
    # Contains: seat_preference, meal_preference, communication_preference, language
    preferences: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="customers")
    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation", back_populates="customer"
    )

    # Indexes
    __table_args__ = (
        Index("ix_customers_tenant_email", "tenant_id", "email"),
        Index("ix_customers_tenant_phone", "tenant_id", "phone"),
        Index("ix_customers_tenant_loyalty", "tenant_id", "loyalty_id"),
        Index("ix_customers_tenant", "tenant_id"),
    )

    def __repr__(self) -> str:
        name = f"{self.first_name or ''} {self.last_name or ''}".strip()
        return f"<Customer {name or self.email or self.phone}>"

    @property
    def full_name(self) -> str:
        """Get full name."""
        parts = [self.first_name, self.last_name]
        return " ".join(p for p in parts if p)

    @property
    def is_vip(self) -> bool:
        """Check if customer is VIP (Gold or Platinum tier)."""
        return self.loyalty_tier in (LoyaltyTier.GOLD, LoyaltyTier.PLATINUM)
