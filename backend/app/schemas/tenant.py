"""
Tenant schemas for CRUD operations.
"""

from uuid import UUID

from pydantic import Field, field_validator

from app.models.tenant import TenantStatus, TenantType
from app.schemas.base import BaseSchema, IDTimestampSchema


class BrandingConfig(BaseSchema):
    """Branding configuration for a tenant."""

    logo: str | None = None
    primary_color: str | None = "#3B82F6"  # Default blue
    secondary_color: str | None = "#1E40AF"
    favicon: str | None = None
    company_name: str | None = None


class VoiceConfig(BaseSchema):
    """Voice channel configuration."""

    welcome_message: str | None = "Thank you for calling. How can I help you today?"
    voice_id: str | None = None  # ElevenLabs voice ID
    persona: str | None = "professional"
    language: str | None = "en"
    fallback_languages: list[str] = []


class ChannelConfig(BaseSchema):
    """Configuration for a single channel."""

    enabled: bool = False
    # Channel-specific settings stored as extra fields


class ChannelsConfig(BaseSchema):
    """All channel configurations."""

    voice: dict = {}
    chat: dict = {}
    email: dict = {}
    sms: dict = {}


class EscalationConfig(BaseSchema):
    """Escalation settings."""

    frustration_threshold: float = Field(0.7, ge=0, le=1)
    max_attempts: int = Field(3, ge=1, le=10)
    vip_auto_escalate: bool = False
    human_queue_enabled: bool = True
    escalation_email: str | None = None


class PoliciesConfig(BaseSchema):
    """Policy configuration."""

    refund_auto_approve: dict = {}
    compensation_enabled: bool = True
    compensation_limits: dict = {}
    modification_fee: float = 0
    cancellation_policy: dict = {}


class TenantConfig(BaseSchema):
    """Full tenant configuration."""

    branding: BrandingConfig = BrandingConfig()
    voice: VoiceConfig = VoiceConfig()
    channels: ChannelsConfig = ChannelsConfig()
    escalation: EscalationConfig = EscalationConfig()
    policies: PoliciesConfig = PoliciesConfig()


class TenantCreate(BaseSchema):
    """Schema for creating a new tenant."""

    name: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    type: TenantType
    support_email: str | None = None
    website: str | None = None
    config: TenantConfig = TenantConfig()

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str) -> str:
        """Ensure slug is lowercase."""
        return v.lower()


class TenantUpdate(BaseSchema):
    """Schema for updating a tenant."""

    name: str | None = Field(None, min_length=1, max_length=255)
    support_email: str | None = None
    website: str | None = None
    config: TenantConfig | None = None
    status: TenantStatus | None = None


class TenantResponse(IDTimestampSchema):
    """Response schema for a tenant."""

    name: str
    slug: str
    type: TenantType
    status: TenantStatus
    support_email: str | None
    website: str | None
    config: dict  # Raw JSONB


class TenantListResponse(BaseSchema):
    """Response schema for tenant list."""

    tenants: list[TenantResponse]
    total: int
