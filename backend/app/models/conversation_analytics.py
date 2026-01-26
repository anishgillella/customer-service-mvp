"""
ConversationAnalytics model - LLM-extracted analytics from conversations.

This table stores structured analytics extracted from conversation transcripts,
voice call transcripts, and email threads using Gemini 2.5 Flash.
"""

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.conversation import Conversation


class IntentCategory(str, Enum):
    """Broad intent categories."""
    INQUIRY = "inquiry"
    MODIFICATION = "modification"
    COMPLAINT = "complaint"
    BOOKING = "booking"
    SUPPORT = "support"
    CANCELLATION = "cancellation"
    OTHER = "other"


class Sentiment(str, Enum):
    """Overall sentiment values."""
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


class SentimentTrend(str, Enum):
    """Sentiment trajectory during conversation."""
    IMPROVING = "improving"
    STABLE = "stable"
    DECLINING = "declining"


class ResolutionStatus(str, Enum):
    """Whether issue was resolved."""
    YES = "yes"
    PARTIAL = "partial"
    NO = "no"
    UNKNOWN = "unknown"


class EffortLevel(str, Enum):
    """Customer effort required."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Complexity(str, Enum):
    """Conversation complexity."""
    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"


class UrgencyLevel(str, Enum):
    """Detected urgency."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ChurnRisk(str, Enum):
    """Customer churn risk level."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RevenueImpact(str, Enum):
    """Impact on revenue."""
    SAVED_BOOKING = "saved_booking"
    LOST_BOOKING = "lost_booking"
    UPSELL = "upsell"
    REFUND = "refund"
    NEUTRAL = "neutral"


class EscalationRisk(str, Enum):
    """Risk of escalation."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ConversationAnalytics(Base, UUIDMixin, TimestampMixin):
    """
    ConversationAnalytics model for LLM-extracted insights.

    Stores structured analytics extracted from conversations using Gemini 2.5 Flash.
    One-to-one relationship with Conversation.
    """

    __tablename__ = "conversation_analytics"

    # One-to-one relationship with conversation
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    # === INTENT & TOPICS ===
    primary_intent: Mapped[str | None] = mapped_column(String(100), nullable=True)
    intent_category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    topics: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )

    # === SENTIMENT ===
    overall_sentiment: Mapped[str | None] = mapped_column(String(20), nullable=True)
    frustration_peak: Mapped[float | None] = mapped_column(Float, nullable=True)
    sentiment_trend: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # === RESOLUTION ===
    issue_resolved: Mapped[str | None] = mapped_column(String(20), nullable=True)
    resolution_quality: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-5
    first_contact_resolution: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    customer_effort: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # === ROOT CAUSE (Travel-Specific) ===
    issue_root_cause: Mapped[str | None] = mapped_column(String(100), nullable=True)
    was_preventable: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    disruption_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    disruption_cause: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # === COMPLEXITY & URGENCY ===
    complexity: Mapped[str | None] = mapped_column(String(20), nullable=True)
    urgency_level: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # === AGENT/AI PERFORMANCE ===
    agent_helpfulness: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-5
    empathy_displayed: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-5
    response_appropriateness: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-5
    factual_accuracy: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1-5
    tools_used_effectively: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    personalization_used: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # === AI CONTAINMENT ===
    ai_appropriate: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    should_have_escalated_sooner: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    self_service_candidate: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # === CUSTOMER LOYALTY ===
    churn_risk: Mapped[str | None] = mapped_column(String(20), nullable=True)
    churn_signals: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    loyalty_impact: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # === REVENUE IMPACT ===
    booking_action: Mapped[str | None] = mapped_column(String(50), nullable=True)
    revenue_impact: Mapped[str | None] = mapped_column(String(50), nullable=True)
    compensation_discussed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    compensation_amount: Mapped[float | None] = mapped_column(Float, nullable=True)

    # === RISK & COMPLIANCE ===
    legal_risk_detected: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    regulatory_mention: Mapped[str | None] = mapped_column(String(100), nullable=True)
    escalation_risk: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # === KNOWLEDGE GAPS ===
    knowledge_gaps_detected: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    new_faq_candidates: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )

    # === TRAVEL OPERATIONS ===
    rebooking_offered: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    alternative_offered: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    proactive_opportunity_missed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # === FOLLOW-UP ===
    follow_up_needed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    follow_up_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # === SUMMARY ===
    brief_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_issues: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    suggested_improvements: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )

    # === VOICE-SPECIFIC (nullable for non-voice) ===
    caller_patience: Mapped[str | None] = mapped_column(String(20), nullable=True)
    call_flow_quality: Mapped[str | None] = mapped_column(String(20), nullable=True)
    interruptions_detected: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    silence_periods: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # === EMAIL-SPECIFIC (nullable for non-email) ===
    email_tone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    response_completeness: Mapped[str | None] = mapped_column(String(20), nullable=True)
    thread_length_appropriate: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    attachments_handled: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # === EXTRACTION METADATA ===
    extracted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("NOW()"),
    )
    extraction_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    extraction_tokens_used: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Relationship
    conversation: Mapped["Conversation"] = relationship(
        "Conversation", back_populates="analytics"
    )

    # Indexes for common queries
    __table_args__ = (
        Index("ix_conv_analytics_intent", "primary_intent"),
        Index("ix_conv_analytics_intent_category", "intent_category"),
        Index("ix_conv_analytics_sentiment", "overall_sentiment"),
        Index("ix_conv_analytics_resolved", "issue_resolved"),
        Index("ix_conv_analytics_churn_risk", "churn_risk"),
        Index("ix_conv_analytics_fcr", "first_contact_resolution"),
        Index("ix_conv_analytics_extracted", "extracted_at"),
    )

    def __repr__(self) -> str:
        return f"<ConversationAnalytics {self.conversation_id} ({self.primary_intent})>"
