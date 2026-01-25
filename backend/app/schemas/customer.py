"""
Customer schemas for CRUD operations.
"""

from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field

from app.models.customer import LoyaltyTier
from app.schemas.base import BaseSchema, IDTimestampSchema


class CustomerBase(BaseSchema):
    """Base customer schema with common fields."""

    first_name: str | None = Field(None, max_length=255)
    last_name: str | None = Field(None, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=50)
    loyalty_id: str | None = Field(None, max_length=100)
    loyalty_tier: LoyaltyTier | None = None
    preferences: dict = Field(default_factory=dict)


class CustomerCreate(CustomerBase):
    """Schema for creating a new customer."""

    pass


class CustomerUpdate(BaseSchema):
    """Schema for updating a customer (all fields optional)."""

    first_name: str | None = Field(None, max_length=255)
    last_name: str | None = Field(None, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=50)
    loyalty_id: str | None = Field(None, max_length=100)
    loyalty_tier: LoyaltyTier | None = None
    preferences: dict | None = None


class CustomerResponse(IDTimestampSchema):
    """Basic customer response."""

    tenant_id: UUID
    first_name: str | None
    last_name: str | None
    email: str | None
    phone: str | None
    loyalty_id: str | None
    loyalty_tier: LoyaltyTier | None
    preferences: dict
    is_vip: bool


class ChannelBreakdown(BaseSchema):
    """Channel breakdown for customer stats."""

    voice: int = 0
    chat: int = 0
    email: int = 0
    sms: int = 0


class CustomerListItem(IDTimestampSchema):
    """Customer item for list view with aggregated stats."""

    tenant_id: UUID
    first_name: str | None
    last_name: str | None
    email: str | None
    phone: str | None
    loyalty_id: str | None
    loyalty_tier: LoyaltyTier | None
    is_vip: bool
    # Aggregated stats
    conversation_count: int = 0
    avg_satisfaction: float | None = None
    channel_breakdown: ChannelBreakdown
    last_interaction: datetime | None = None


class CustomerDetail(CustomerResponse):
    """Full customer detail with conversation history summary."""

    conversation_count: int = 0
    avg_satisfaction: float | None = None
    channel_breakdown: ChannelBreakdown
    last_interaction: datetime | None = None
    recent_conversations: list[dict] = Field(default_factory=list)


class CustomerListResponse(BaseSchema):
    """Response schema for customer list."""

    customers: list[CustomerListItem]
    total: int
