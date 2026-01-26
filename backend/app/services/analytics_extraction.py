"""
Analytics Extraction Service - Extract structured analytics from conversations using Gemini 2.5 Flash.

This service analyzes conversation transcripts (chat, voice, email) and extracts
comprehensive analytics using LLM with structured output.
"""

import json
import logging
from datetime import datetime, UTC
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.integrations.openrouter import get_openrouter_client, LLMMessage, OpenRouterClient
from app.models import Conversation, Message, ConversationAnalytics
from app.models.conversation import Channel
from app.schemas.analytics import (
    FullAnalyticsExtraction,
    ConversationAnalyticsExtraction,
)

logger = logging.getLogger(__name__)


class AnalyticsExtractionService:
    """
    Service for extracting analytics from conversations using Gemini 2.5 Flash.

    Uses structured output to extract comprehensive metrics from:
    - Chat conversations
    - Voice call transcripts
    - Email threads
    """

    # Model to use for extraction
    EXTRACTION_MODEL = "google/gemini-2.5-flash"

    def __init__(self, client: OpenRouterClient | None = None):
        """Initialize the extraction service."""
        self.client = client or get_openrouter_client()

    def _build_extraction_prompt(self, channel: str) -> str:
        """Build the system prompt for analytics extraction based on channel."""

        base_prompt = """You are an expert conversation analyst for a travel customer support platform.
Your task is to analyze the conversation transcript and extract comprehensive analytics.

IMPORTANT: You must analyze the ENTIRE conversation carefully and extract accurate metrics.
Be objective and evidence-based in your assessments.

For each field, consider the following:

INTENT & TOPICS:
- primary_intent: The main reason the customer contacted support
- intent_category: Broad category (inquiry, modification, complaint, booking, support, cancellation, other)
- topics: All specific topics discussed (delay, refund, baggage, seat, cancellation, weather, compensation, upgrade, meal, check-in, boarding_pass, etc.)

SENTIMENT:
- overall_sentiment: Based on customer's tone throughout (positive, neutral, negative)
- frustration_peak: Maximum frustration level 0.0-1.0 (0=calm, 1=extremely frustrated)
- sentiment_trend: How sentiment changed (improving, stable, declining)

RESOLUTION:
- issue_resolved: Was the issue resolved? (yes, partial, no, unknown)
- resolution_quality: 1-5 score (1=poor, 5=excellent)
- first_contact_resolution: Was it fully resolved in this interaction without needing follow-up?
- customer_effort: How hard did the customer have to work? (low, medium, high)

ROOT CAUSE (Travel-Specific):
- issue_root_cause: What caused the issue? (airline_fault, weather, customer_error, system_issue, third_party, policy_limitation, operational)
- was_preventable: Could the company have prevented this?
- disruption_type: Type of travel disruption if any (delay, cancellation, misconnect, downgrade, overbooking, baggage_loss, baggage_delay)
- disruption_cause: What caused the disruption? (weather, mechanical, crew, atc, security, operational)

COMPLEXITY & URGENCY:
- complexity: How complex was this interaction? (simple, moderate, complex)
- urgency_level: How urgent was the customer's need? (low, medium, high, critical)

AGENT PERFORMANCE:
- agent_helpfulness: 1-5 score
- empathy_displayed: 1-5 score
- response_appropriateness: 1-5 score for tone and accuracy
- factual_accuracy: 1-5 score (were facts/information correct?)
- tools_used_effectively: Were tools used well to help?
- personalization_used: Was the interaction personalized?

AI CONTAINMENT:
- ai_appropriate: Was AI the right handler, or should a human have handled it?
- should_have_escalated_sooner: Should escalation have happened earlier?
- self_service_candidate: Could this have been handled via self-service?

CUSTOMER LOYALTY:
- churn_risk: Risk of customer leaving (low, medium, high)
- churn_signals: Any signals of churn (competitor_mention, cancellation_threat, negative_history, frustration, loyalty_complaint)
- loyalty_impact: Impact on loyalty (positive, neutral, negative)

REVENUE IMPACT:
- booking_action: Action on booking if any (viewed, modified, cancelled, created, none)
- revenue_impact: Impact on revenue (saved_booking, lost_booking, upsell, refund, neutral)
- compensation_discussed: Was compensation discussed?
- compensation_amount: Amount if discussed (in currency units, null if not applicable)

RISK & COMPLIANCE:
- legal_risk_detected: Any mention of lawyers/lawsuits?
- regulatory_mention: Any regulatory framework mentioned (EU261, DOT, consumer_rights, etc.)
- escalation_risk: Risk if this escalates further (low, medium, high, critical)

KNOWLEDGE GAPS:
- knowledge_gaps_detected: Questions the agent couldn't answer well
- new_faq_candidates: Topics that should be in the FAQ

TRAVEL OPERATIONS:
- rebooking_offered: Was rebooking offered?
- alternative_offered: Was alternative transport/accommodation offered?
- proactive_opportunity_missed: Was there a missed opportunity to be proactive?

FOLLOW-UP:
- follow_up_needed: Does this need follow-up?
- follow_up_reason: Why follow-up is needed

SUMMARY:
- brief_summary: 1-2 sentence summary
- key_issues: Main problems identified
- suggested_improvements: How could this have been better?
"""

        if channel == "voice":
            base_prompt += """

VOICE-SPECIFIC METRICS:
- caller_patience: Customer patience level (patient, neutral, impatient)
- call_flow_quality: How smooth was the call? (smooth, some_friction, difficult)
- interruptions_detected: Were there frequent interruptions?
- silence_periods: Were there awkward silences?
"""
        elif channel == "email":
            base_prompt += """

EMAIL-SPECIFIC METRICS:
- email_tone: Tone of emails (formal, casual, frustrated, professional)
- response_completeness: How complete were responses? (complete, partial, incomplete)
- thread_length_appropriate: Was thread length appropriate?
- attachments_handled: Were attachments handled properly?
"""

        base_prompt += """

Respond with a valid JSON object matching the required schema. Be thorough but objective."""

        return base_prompt

    def _format_transcript(self, messages: list[Message], channel: str) -> str:
        """Format messages into a readable transcript."""
        lines = []

        for msg in messages:
            role_label = {
                "customer": "CUSTOMER",
                "agent": "AGENT",
                "system": "SYSTEM",
                "human": "HUMAN_AGENT",
            }.get(msg.role, msg.role.upper())

            timestamp = msg.created_at.strftime("%H:%M:%S") if msg.created_at else ""

            content = msg.content or ""
            if len(content) > 2000:
                content = content[:2000] + "... [truncated]"

            lines.append(f"[{timestamp}] {role_label}: {content}")

            # Include tool calls if present
            if msg.tools_called:
                tools = msg.tools_called if isinstance(msg.tools_called, list) else [msg.tools_called]
                for tool in tools:
                    if isinstance(tool, dict):
                        tool_name = tool.get("name", "unknown_tool")
                        lines.append(f"  [TOOL CALLED: {tool_name}]")

        return "\n".join(lines)

    async def extract_analytics(
        self,
        conversation_id: UUID,
        db: AsyncSession,
    ) -> ConversationAnalytics | None:
        """
        Extract analytics from a conversation and store in database.

        Args:
            conversation_id: The conversation to analyze
            db: Database session

        Returns:
            The created ConversationAnalytics record, or None if extraction failed
        """
        # Load conversation with messages
        result = await db.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .options(selectinload(Conversation.customer))
            .where(Conversation.id == conversation_id)
        )
        conversation = result.scalar_one_or_none()

        if not conversation:
            logger.error(f"Conversation {conversation_id} not found")
            return None

        if not conversation.messages:
            logger.warning(f"Conversation {conversation_id} has no messages")
            return None

        # Check if analytics already exist
        existing = await db.execute(
            select(ConversationAnalytics)
            .where(ConversationAnalytics.conversation_id == conversation_id)
        )
        if existing.scalar_one_or_none():
            logger.info(f"Analytics already exist for conversation {conversation_id}")
            return None

        # Sort messages by timestamp
        messages = sorted(conversation.messages, key=lambda m: m.created_at)

        # Format transcript
        transcript = self._format_transcript(messages, conversation.channel)

        if len(transcript) < 50:
            logger.warning(f"Transcript too short for conversation {conversation_id}")
            return None

        # Build context
        context_parts = []
        if conversation.customer:
            if conversation.customer.full_name:
                context_parts.append(f"Customer Name: {conversation.customer.full_name}")
            if conversation.customer.loyalty_tier:
                context_parts.append(f"Loyalty Tier: {conversation.customer.loyalty_tier}")
            if conversation.customer.is_vip:
                context_parts.append("VIP Customer: Yes")

        context = "\n".join(context_parts) if context_parts else "No customer context available"

        # Build prompt
        system_prompt = self._build_extraction_prompt(conversation.channel)

        user_prompt = f"""Channel: {conversation.channel}
Conversation Duration: {conversation.duration_seconds or 'unknown'} seconds
Customer Context:
{context}

CONVERSATION TRANSCRIPT:
{transcript}

Extract comprehensive analytics from this conversation. Return valid JSON."""

        # Call LLM
        try:
            response = await self.client.chat(
                messages=[
                    LLMMessage(role="system", content=system_prompt),
                    LLMMessage(role="user", content=user_prompt),
                ],
                model=self.EXTRACTION_MODEL,
                temperature=0.1,  # Low temperature for consistent extraction
                max_tokens=4096,
            )

            content = response.content or ""

            # Parse JSON from response
            # Try to extract JSON from the response
            json_str = content
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                json_str = content.split("```")[1].split("```")[0]

            # Parse and validate with Pydantic
            try:
                data = json.loads(json_str)
                extraction = FullAnalyticsExtraction(**data)
            except (json.JSONDecodeError, Exception) as e:
                logger.error(f"Failed to parse extraction response: {e}")
                logger.debug(f"Raw response: {content}")
                return None

            # Create database record
            analytics = ConversationAnalytics(
                conversation_id=conversation_id,

                # Intent & Topics
                primary_intent=extraction.primary_intent,
                intent_category=extraction.intent_category.value if extraction.intent_category else None,
                topics=extraction.topics,

                # Sentiment
                overall_sentiment=extraction.overall_sentiment.value if extraction.overall_sentiment else None,
                frustration_peak=extraction.frustration_peak,
                sentiment_trend=extraction.sentiment_trend.value if extraction.sentiment_trend else None,

                # Resolution
                issue_resolved=extraction.issue_resolved.value if extraction.issue_resolved else None,
                resolution_quality=extraction.resolution_quality,
                first_contact_resolution=extraction.first_contact_resolution,
                customer_effort=extraction.customer_effort.value if extraction.customer_effort else None,

                # Root Cause
                issue_root_cause=extraction.issue_root_cause,
                was_preventable=extraction.was_preventable,
                disruption_type=extraction.disruption_type,
                disruption_cause=extraction.disruption_cause,

                # Complexity
                complexity=extraction.complexity.value if extraction.complexity else None,
                urgency_level=extraction.urgency_level.value if extraction.urgency_level else None,

                # Performance
                agent_helpfulness=extraction.agent_helpfulness,
                empathy_displayed=extraction.empathy_displayed,
                response_appropriateness=extraction.response_appropriateness,
                factual_accuracy=extraction.factual_accuracy,
                tools_used_effectively=extraction.tools_used_effectively,
                personalization_used=extraction.personalization_used,

                # Containment
                ai_appropriate=extraction.ai_appropriate,
                should_have_escalated_sooner=extraction.should_have_escalated_sooner,
                self_service_candidate=extraction.self_service_candidate,

                # Loyalty
                churn_risk=extraction.churn_risk.value if extraction.churn_risk else None,
                churn_signals=extraction.churn_signals,
                loyalty_impact=extraction.loyalty_impact,

                # Revenue
                booking_action=extraction.booking_action,
                revenue_impact=extraction.revenue_impact.value if extraction.revenue_impact else None,
                compensation_discussed=extraction.compensation_discussed,
                compensation_amount=extraction.compensation_amount,

                # Risk
                legal_risk_detected=extraction.legal_risk_detected,
                regulatory_mention=extraction.regulatory_mention,
                escalation_risk=extraction.escalation_risk.value if extraction.escalation_risk else None,

                # Knowledge Gaps
                knowledge_gaps_detected=extraction.knowledge_gaps_detected,
                new_faq_candidates=extraction.new_faq_candidates,

                # Operations
                rebooking_offered=extraction.rebooking_offered,
                alternative_offered=extraction.alternative_offered,
                proactive_opportunity_missed=extraction.proactive_opportunity_missed,

                # Follow-up
                follow_up_needed=extraction.follow_up_needed,
                follow_up_reason=extraction.follow_up_reason,

                # Summary
                brief_summary=extraction.brief_summary,
                key_issues=extraction.key_issues,
                suggested_improvements=extraction.suggested_improvements,

                # Voice-specific
                caller_patience=extraction.caller_patience,
                call_flow_quality=extraction.call_flow_quality,
                interruptions_detected=extraction.interruptions_detected,
                silence_periods=extraction.silence_periods,

                # Email-specific
                email_tone=extraction.email_tone,
                response_completeness=extraction.response_completeness,
                thread_length_appropriate=extraction.thread_length_appropriate,
                attachments_handled=extraction.attachments_handled,

                # Metadata
                extracted_at=datetime.now(UTC),
                extraction_model=self.EXTRACTION_MODEL,
                extraction_tokens_used=response.usage.get("total_tokens"),
            )

            db.add(analytics)
            await db.commit()
            await db.refresh(analytics)

            logger.info(f"Successfully extracted analytics for conversation {conversation_id}")
            return analytics

        except Exception as e:
            logger.error(f"Failed to extract analytics for conversation {conversation_id}: {e}")
            await db.rollback()
            return None

    async def backfill_analytics(
        self,
        db: AsyncSession,
        tenant_id: UUID | None = None,
        limit: int = 100,
        skip_existing: bool = True,
    ) -> dict[str, Any]:
        """
        Backfill analytics for existing conversations.

        Args:
            db: Database session
            tenant_id: Optional tenant to filter by
            limit: Maximum conversations to process
            skip_existing: Skip conversations that already have analytics

        Returns:
            Summary of backfill operation
        """
        # Build query for conversations needing analytics
        query = select(Conversation.id)

        if tenant_id:
            query = query.where(Conversation.tenant_id == tenant_id)

        if skip_existing:
            # Subquery for conversations with analytics
            existing_ids = select(ConversationAnalytics.conversation_id)
            query = query.where(Conversation.id.notin_(existing_ids))

        query = query.order_by(Conversation.started_at.desc()).limit(limit)

        result = await db.execute(query)
        conversation_ids = [row[0] for row in result.fetchall()]

        stats = {
            "total": len(conversation_ids),
            "success": 0,
            "failed": 0,
            "skipped": 0,
        }

        for conv_id in conversation_ids:
            try:
                analytics = await self.extract_analytics(conv_id, db)
                if analytics:
                    stats["success"] += 1
                else:
                    stats["skipped"] += 1
            except Exception as e:
                logger.error(f"Failed to process conversation {conv_id}: {e}")
                stats["failed"] += 1

        return stats


# Singleton instance
_service: AnalyticsExtractionService | None = None


def get_analytics_extraction_service() -> AnalyticsExtractionService:
    """Get the singleton analytics extraction service."""
    global _service
    if _service is None:
        _service = AnalyticsExtractionService()
    return _service
