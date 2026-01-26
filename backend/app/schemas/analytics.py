"""
Analytics schemas for LLM extraction and API responses.
"""

from datetime import datetime
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.base import BaseSchema


# ============================================================
# ENUMS FOR STRUCTURED EXTRACTION
# ============================================================

class IntentCategoryEnum(str, Enum):
    INQUIRY = "inquiry"
    MODIFICATION = "modification"
    COMPLAINT = "complaint"
    BOOKING = "booking"
    SUPPORT = "support"
    CANCELLATION = "cancellation"
    OTHER = "other"


class SentimentEnum(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


class SentimentTrendEnum(str, Enum):
    IMPROVING = "improving"
    STABLE = "stable"
    DECLINING = "declining"


class ResolutionStatusEnum(str, Enum):
    YES = "yes"
    PARTIAL = "partial"
    NO = "no"
    UNKNOWN = "unknown"


class EffortLevelEnum(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ComplexityEnum(str, Enum):
    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"


class UrgencyLevelEnum(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ChurnRiskEnum(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RevenueImpactEnum(str, Enum):
    SAVED_BOOKING = "saved_booking"
    LOST_BOOKING = "lost_booking"
    UPSELL = "upsell"
    REFUND = "refund"
    NEUTRAL = "neutral"


class EscalationRiskEnum(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# ============================================================
# LLM EXTRACTION SCHEMAS (Used with Gemini structured output)
# ============================================================

class ConversationAnalyticsExtraction(BaseModel):
    """
    Schema for LLM extraction of conversation analytics.

    This is the structured output format that Gemini 2.5 Flash will return.
    All fields have descriptions to guide the LLM.
    """

    # === INTENT & TOPICS ===
    primary_intent: str = Field(
        description="The main intent of the customer. Examples: 'check_flight_status', 'change_booking', 'request_refund', 'file_complaint', 'seat_selection', 'baggage_inquiry', 'check_in_help', 'loyalty_inquiry', 'general_question', 'cancel_booking'"
    )
    intent_category: IntentCategoryEnum = Field(
        description="Broad category of the intent"
    )
    topics: list[str] = Field(
        description="Specific topics discussed. Examples: 'delay', 'refund', 'baggage', 'seat', 'cancellation', 'weather', 'compensation', 'upgrade', 'meal', 'check-in', 'boarding_pass'"
    )

    # === SENTIMENT ===
    overall_sentiment: SentimentEnum = Field(
        description="Overall customer sentiment throughout the conversation"
    )
    frustration_peak: float = Field(
        ge=0.0, le=1.0,
        description="Peak frustration level detected (0.0 = calm, 1.0 = extremely frustrated)"
    )
    sentiment_trend: SentimentTrendEnum = Field(
        description="How sentiment changed during the conversation"
    )

    # === RESOLUTION ===
    issue_resolved: ResolutionStatusEnum = Field(
        description="Whether the customer's issue was resolved"
    )
    resolution_quality: int = Field(
        ge=1, le=5,
        description="Quality of resolution (1=poor, 5=excellent)"
    )
    first_contact_resolution: bool = Field(
        description="Was the issue resolved in this single interaction without need for follow-up?"
    )
    customer_effort: EffortLevelEnum = Field(
        description="How much effort the customer had to put in"
    )

    # === ROOT CAUSE (Travel-Specific) ===
    issue_root_cause: str | None = Field(
        default=None,
        description="Root cause of the issue. Examples: 'airline_fault', 'weather', 'customer_error', 'system_issue', 'third_party', 'policy_limitation', 'operational'"
    )
    was_preventable: bool = Field(
        description="Could this issue have been prevented by the airline/company?"
    )
    disruption_type: str | None = Field(
        default=None,
        description="Type of travel disruption if any. Examples: 'delay', 'cancellation', 'misconnect', 'downgrade', 'overbooking', 'baggage_loss', 'baggage_delay'"
    )
    disruption_cause: str | None = Field(
        default=None,
        description="Cause of disruption if any. Examples: 'weather', 'mechanical', 'crew', 'atc', 'security', 'operational'"
    )

    # === COMPLEXITY & URGENCY ===
    complexity: ComplexityEnum = Field(
        description="Complexity of the conversation/issue"
    )
    urgency_level: UrgencyLevelEnum = Field(
        description="Urgency level detected in the conversation"
    )

    # === AGENT/AI PERFORMANCE ===
    agent_helpfulness: int = Field(
        ge=1, le=5,
        description="How helpful the agent was (1=unhelpful, 5=very helpful)"
    )
    empathy_displayed: int = Field(
        ge=1, le=5,
        description="Level of empathy shown by the agent (1=none, 5=highly empathetic)"
    )
    response_appropriateness: int = Field(
        ge=1, le=5,
        description="How appropriate the responses were in tone and accuracy (1=poor, 5=excellent)"
    )
    factual_accuracy: int = Field(
        ge=1, le=5,
        description="Accuracy of information provided (1=incorrect, 5=fully accurate)"
    )
    tools_used_effectively: bool = Field(
        description="Were the available tools used effectively to help the customer?"
    )
    personalization_used: bool = Field(
        description="Was personalization used (customer name, history, preferences)?"
    )

    # === AI CONTAINMENT ===
    ai_appropriate: bool = Field(
        description="Was AI the right handler for this conversation, or should a human have handled it?"
    )
    should_have_escalated_sooner: bool = Field(
        description="Should the conversation have been escalated to a human earlier?"
    )
    self_service_candidate: bool = Field(
        description="Could this issue have been handled via self-service (FAQ, app feature)?"
    )

    # === CUSTOMER LOYALTY ===
    churn_risk: ChurnRiskEnum = Field(
        description="Risk that this customer will churn/leave"
    )
    churn_signals: list[str] = Field(
        description="Signals indicating potential churn. Examples: 'competitor_mention', 'cancellation_threat', 'negative_history', 'frustration', 'loyalty_complaint'"
    )
    loyalty_impact: str = Field(
        description="Impact on customer loyalty: 'positive', 'neutral', 'negative'"
    )

    # === REVENUE IMPACT ===
    booking_action: str | None = Field(
        default=None,
        description="Action taken on booking if any: 'viewed', 'modified', 'cancelled', 'created', 'none'"
    )
    revenue_impact: RevenueImpactEnum = Field(
        description="Impact on revenue"
    )
    compensation_discussed: bool = Field(
        description="Was compensation discussed in the conversation?"
    )
    compensation_amount: float | None = Field(
        default=None,
        description="Amount of compensation offered/discussed if any (in currency units)"
    )

    # === RISK & COMPLIANCE ===
    legal_risk_detected: bool = Field(
        description="Were there mentions of lawyers, lawsuits, legal action?"
    )
    regulatory_mention: str | None = Field(
        default=None,
        description="Regulatory framework mentioned if any: 'EU261', 'DOT', 'consumer_rights', etc."
    )
    escalation_risk: EscalationRiskEnum = Field(
        description="Risk level if this issue escalates further"
    )

    # === KNOWLEDGE GAPS ===
    knowledge_gaps_detected: list[str] = Field(
        description="Questions the AI couldn't answer or topics not well covered"
    )
    new_faq_candidates: list[str] = Field(
        description="Topics that should be added to the FAQ/knowledge base"
    )

    # === TRAVEL OPERATIONS ===
    rebooking_offered: bool = Field(
        description="Was rebooking offered to the customer?"
    )
    alternative_offered: bool = Field(
        description="Was alternative transport or accommodation offered?"
    )
    proactive_opportunity_missed: bool = Field(
        description="Was there an opportunity to proactively help that was missed?"
    )

    # === FOLLOW-UP ===
    follow_up_needed: bool = Field(
        description="Does this conversation require follow-up?"
    )
    follow_up_reason: str | None = Field(
        default=None,
        description="Reason for follow-up if needed"
    )

    # === SUMMARY ===
    brief_summary: str = Field(
        description="1-2 sentence summary of the conversation"
    )
    key_issues: list[str] = Field(
        description="Main issues or problems identified in the conversation"
    )
    suggested_improvements: list[str] = Field(
        description="Suggestions for how this interaction could have been better"
    )


class VoiceAnalyticsExtraction(BaseModel):
    """Additional analytics for voice calls."""

    caller_patience: str = Field(
        description="Customer patience level: 'patient', 'neutral', 'impatient'"
    )
    call_flow_quality: str = Field(
        description="Call flow quality: 'smooth', 'some_friction', 'difficult'"
    )
    interruptions_detected: bool = Field(
        description="Were there frequent interruptions during the call?"
    )
    silence_periods: bool = Field(
        description="Were there awkward silence periods?"
    )


class EmailAnalyticsExtraction(BaseModel):
    """Additional analytics for email threads."""

    email_tone: str = Field(
        description="Tone of emails: 'formal', 'casual', 'frustrated', 'professional'"
    )
    response_completeness: str = Field(
        description="How complete were the responses: 'complete', 'partial', 'incomplete'"
    )
    thread_length_appropriate: bool = Field(
        description="Was the email thread length appropriate for the issue?"
    )
    attachments_handled: bool = Field(
        description="Were attachments properly handled if present?"
    )


class FullAnalyticsExtraction(ConversationAnalyticsExtraction):
    """Full extraction including optional voice/email specific fields."""

    # Voice-specific (optional)
    caller_patience: str | None = Field(default=None)
    call_flow_quality: str | None = Field(default=None)
    interruptions_detected: bool | None = Field(default=None)
    silence_periods: bool | None = Field(default=None)

    # Email-specific (optional)
    email_tone: str | None = Field(default=None)
    response_completeness: str | None = Field(default=None)
    thread_length_appropriate: bool | None = Field(default=None)
    attachments_handled: bool | None = Field(default=None)


# ============================================================
# API RESPONSE SCHEMAS
# ============================================================

class ConversationAnalyticsResponse(BaseSchema):
    """API response for conversation analytics."""

    id: UUID
    conversation_id: UUID

    # Intent & Topics
    primary_intent: str | None
    intent_category: str | None
    topics: list[str]

    # Sentiment
    overall_sentiment: str | None
    frustration_peak: float | None
    sentiment_trend: str | None

    # Resolution
    issue_resolved: str | None
    resolution_quality: int | None
    first_contact_resolution: bool | None
    customer_effort: str | None

    # Root Cause
    issue_root_cause: str | None
    was_preventable: bool | None
    disruption_type: str | None
    disruption_cause: str | None

    # Complexity
    complexity: str | None
    urgency_level: str | None

    # Performance
    agent_helpfulness: int | None
    empathy_displayed: int | None
    response_appropriateness: int | None
    factual_accuracy: int | None
    tools_used_effectively: bool | None
    personalization_used: bool | None

    # AI Containment
    ai_appropriate: bool | None
    should_have_escalated_sooner: bool | None
    self_service_candidate: bool | None

    # Loyalty
    churn_risk: str | None
    churn_signals: list[str]
    loyalty_impact: str | None

    # Revenue
    booking_action: str | None
    revenue_impact: str | None
    compensation_discussed: bool | None
    compensation_amount: float | None

    # Risk
    legal_risk_detected: bool | None
    regulatory_mention: str | None
    escalation_risk: str | None

    # Knowledge Gaps
    knowledge_gaps_detected: list[str]
    new_faq_candidates: list[str]

    # Operations
    rebooking_offered: bool | None
    alternative_offered: bool | None
    proactive_opportunity_missed: bool | None

    # Follow-up
    follow_up_needed: bool
    follow_up_reason: str | None

    # Summary
    brief_summary: str | None
    key_issues: list[str]
    suggested_improvements: list[str]

    # Metadata
    extracted_at: datetime
    extraction_model: str | None


# ============================================================
# AGGREGATED ANALYTICS SCHEMAS (For Dashboard)
# ============================================================

class IntentDistribution(BaseSchema):
    """Distribution of intents."""
    intent: str
    count: int
    percentage: float


class SentimentDistribution(BaseSchema):
    """Distribution of sentiments."""
    sentiment: str
    count: int
    percentage: float


class ChurnRiskDistribution(BaseSchema):
    """Distribution of churn risk levels."""
    risk_level: str
    count: int
    percentage: float


class ResolutionMetrics(BaseSchema):
    """Resolution-related metrics."""
    total_conversations: int
    resolved_count: int
    resolution_rate: float
    first_contact_resolution_rate: float
    avg_resolution_quality: float | None


class PerformanceMetrics(BaseSchema):
    """Agent/AI performance metrics."""
    avg_helpfulness: float | None
    avg_empathy: float | None
    avg_appropriateness: float | None
    avg_accuracy: float | None
    tools_effective_rate: float | None
    personalization_rate: float | None


class ContainmentMetrics(BaseSchema):
    """AI containment metrics."""
    ai_appropriate_rate: float | None
    should_have_escalated_rate: float | None
    self_service_candidate_rate: float | None


class TopicCount(BaseSchema):
    """Topic frequency count."""
    topic: str
    count: int


class KnowledgeGapItem(BaseSchema):
    """Knowledge gap item."""
    gap: str
    frequency: int


class TimeSeriesDataPoint(BaseSchema):
    """Single data point for time series."""
    date: str
    value: int | float


class AnalyticsDashboardResponse(BaseSchema):
    """Complete analytics dashboard data."""

    # Date range
    start_date: datetime
    end_date: datetime
    total_conversations_analyzed: int

    # Intent Distribution
    intent_distribution: list[IntentDistribution]
    intent_category_distribution: list[IntentDistribution]

    # Sentiment
    sentiment_distribution: list[SentimentDistribution]
    avg_frustration_peak: float | None

    # Resolution
    resolution_metrics: ResolutionMetrics
    customer_effort_distribution: list[dict]

    # Performance
    performance_metrics: PerformanceMetrics

    # Containment
    containment_metrics: ContainmentMetrics

    # Loyalty & Churn
    churn_risk_distribution: list[ChurnRiskDistribution]
    avg_loyalty_impact: str | None

    # Topics
    top_topics: list[TopicCount]
    top_issues: list[TopicCount]

    # Knowledge Gaps
    knowledge_gaps: list[KnowledgeGapItem]
    faq_candidates: list[KnowledgeGapItem]

    # Time Series
    conversations_over_time: list[TimeSeriesDataPoint]
    resolution_rate_over_time: list[TimeSeriesDataPoint]
    sentiment_over_time: list[TimeSeriesDataPoint]

    # Follow-ups
    follow_up_needed_count: int
    follow_up_rate: float


class AnalyticsFilters(BaseSchema):
    """Filters for analytics queries."""

    start_date: datetime | None = None
    end_date: datetime | None = None
    channel: str | None = None
    intent_category: str | None = None
    sentiment: str | None = None
    churn_risk: str | None = None
