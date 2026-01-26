"""Add conversation_analytics table for LLM-extracted insights

Revision ID: 002
Revises: 001
Create Date: 2025-01-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create conversation_analytics table
    op.create_table(
        "conversation_analytics",
        # Primary key
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),

        # Foreign key to conversations (one-to-one)
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),

        # Intent & Topics
        sa.Column("primary_intent", sa.String(100), nullable=True),
        sa.Column("intent_category", sa.String(50), nullable=True),
        sa.Column("topics", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),

        # Sentiment
        sa.Column("overall_sentiment", sa.String(20), nullable=True),
        sa.Column("frustration_peak", sa.Float(), nullable=True),
        sa.Column("sentiment_trend", sa.String(20), nullable=True),

        # Resolution
        sa.Column("issue_resolved", sa.String(20), nullable=True),
        sa.Column("resolution_quality", sa.Integer(), nullable=True),
        sa.Column("first_contact_resolution", sa.Boolean(), nullable=True),
        sa.Column("customer_effort", sa.String(20), nullable=True),

        # Root Cause (Travel-Specific)
        sa.Column("issue_root_cause", sa.String(100), nullable=True),
        sa.Column("was_preventable", sa.Boolean(), nullable=True),
        sa.Column("disruption_type", sa.String(50), nullable=True),
        sa.Column("disruption_cause", sa.String(50), nullable=True),

        # Complexity & Urgency
        sa.Column("complexity", sa.String(20), nullable=True),
        sa.Column("urgency_level", sa.String(20), nullable=True),

        # Agent/AI Performance
        sa.Column("agent_helpfulness", sa.Integer(), nullable=True),
        sa.Column("empathy_displayed", sa.Integer(), nullable=True),
        sa.Column("response_appropriateness", sa.Integer(), nullable=True),
        sa.Column("factual_accuracy", sa.Integer(), nullable=True),
        sa.Column("tools_used_effectively", sa.Boolean(), nullable=True),
        sa.Column("personalization_used", sa.Boolean(), nullable=True),

        # AI Containment
        sa.Column("ai_appropriate", sa.Boolean(), nullable=True),
        sa.Column("should_have_escalated_sooner", sa.Boolean(), nullable=True),
        sa.Column("self_service_candidate", sa.Boolean(), nullable=True),

        # Customer Loyalty
        sa.Column("churn_risk", sa.String(20), nullable=True),
        sa.Column("churn_signals", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("loyalty_impact", sa.String(20), nullable=True),

        # Revenue Impact
        sa.Column("booking_action", sa.String(50), nullable=True),
        sa.Column("revenue_impact", sa.String(50), nullable=True),
        sa.Column("compensation_discussed", sa.Boolean(), nullable=True),
        sa.Column("compensation_amount", sa.Float(), nullable=True),

        # Risk & Compliance
        sa.Column("legal_risk_detected", sa.Boolean(), nullable=True),
        sa.Column("regulatory_mention", sa.String(100), nullable=True),
        sa.Column("escalation_risk", sa.String(20), nullable=True),

        # Knowledge Gaps
        sa.Column("knowledge_gaps_detected", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("new_faq_candidates", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),

        # Travel Operations
        sa.Column("rebooking_offered", sa.Boolean(), nullable=True),
        sa.Column("alternative_offered", sa.Boolean(), nullable=True),
        sa.Column("proactive_opportunity_missed", sa.Boolean(), nullable=True),

        # Follow-up
        sa.Column("follow_up_needed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("follow_up_reason", sa.Text(), nullable=True),

        # Summary
        sa.Column("brief_summary", sa.Text(), nullable=True),
        sa.Column("key_issues", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("suggested_improvements", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),

        # Voice-Specific (nullable for non-voice)
        sa.Column("caller_patience", sa.String(20), nullable=True),
        sa.Column("call_flow_quality", sa.String(20), nullable=True),
        sa.Column("interruptions_detected", sa.Boolean(), nullable=True),
        sa.Column("silence_periods", sa.Boolean(), nullable=True),

        # Email-Specific (nullable for non-email)
        sa.Column("email_tone", sa.String(20), nullable=True),
        sa.Column("response_completeness", sa.String(20), nullable=True),
        sa.Column("thread_length_appropriate", sa.Boolean(), nullable=True),
        sa.Column("attachments_handled", sa.Boolean(), nullable=True),

        # Extraction Metadata
        sa.Column("extracted_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("extraction_model", sa.String(100), nullable=True),
        sa.Column("extraction_tokens_used", sa.Integer(), nullable=True),

        # Timestamps
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()"), nullable=False),

        # Constraints
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("conversation_id"),
    )

    # Create indexes for common queries
    op.create_index("ix_conv_analytics_intent", "conversation_analytics", ["primary_intent"])
    op.create_index("ix_conv_analytics_intent_category", "conversation_analytics", ["intent_category"])
    op.create_index("ix_conv_analytics_sentiment", "conversation_analytics", ["overall_sentiment"])
    op.create_index("ix_conv_analytics_resolved", "conversation_analytics", ["issue_resolved"])
    op.create_index("ix_conv_analytics_churn_risk", "conversation_analytics", ["churn_risk"])
    op.create_index("ix_conv_analytics_fcr", "conversation_analytics", ["first_contact_resolution"])
    op.create_index("ix_conv_analytics_extracted", "conversation_analytics", ["extracted_at"])
    op.create_index("ix_conv_analytics_follow_up", "conversation_analytics", ["follow_up_needed"])


def downgrade() -> None:
    # Drop indexes
    op.drop_index("ix_conv_analytics_follow_up", table_name="conversation_analytics")
    op.drop_index("ix_conv_analytics_extracted", table_name="conversation_analytics")
    op.drop_index("ix_conv_analytics_fcr", table_name="conversation_analytics")
    op.drop_index("ix_conv_analytics_churn_risk", table_name="conversation_analytics")
    op.drop_index("ix_conv_analytics_resolved", table_name="conversation_analytics")
    op.drop_index("ix_conv_analytics_sentiment", table_name="conversation_analytics")
    op.drop_index("ix_conv_analytics_intent_category", table_name="conversation_analytics")
    op.drop_index("ix_conv_analytics_intent", table_name="conversation_analytics")

    # Drop table
    op.drop_table("conversation_analytics")
