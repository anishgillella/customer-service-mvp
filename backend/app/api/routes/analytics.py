"""
Analytics routes - Comprehensive analytics dashboard and extraction endpoints.
"""

from datetime import datetime, timedelta, UTC
from uuid import UUID
from collections import Counter

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from sqlalchemy import func, select, case, and_, extract
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUserDep, DBSession, TenantDep
from app.models import Conversation, ConversationAnalytics, Message, Customer
from app.models.conversation import Channel, ConversationStatus
from app.services.analytics_extraction import get_analytics_extraction_service
from app.schemas.base import BaseSchema
from app.schemas.analytics import (
    ConversationAnalyticsResponse,
    AnalyticsDashboardResponse,
    IntentDistribution,
    SentimentDistribution,
    ChurnRiskDistribution,
    ResolutionMetrics,
    PerformanceMetrics,
    ContainmentMetrics,
    TopicCount,
    KnowledgeGapItem,
    TimeSeriesDataPoint,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


# ============================================================
# RESPONSE SCHEMAS
# ============================================================

class BackfillRequest(BaseSchema):
    """Request to backfill analytics."""
    limit: int = 50


class BackfillResponse(BaseSchema):
    """Response from backfill operation."""
    message: str
    total: int
    success: int
    failed: int
    skipped: int


class BackfillStatusResponse(BaseSchema):
    """Status of analytics coverage."""
    total_conversations: int
    with_analytics: int
    without_analytics: int
    coverage_percentage: float


class SingleAnalyticsResponse(BaseSchema):
    """Response for single conversation analytics."""
    analytics: ConversationAnalyticsResponse | None
    conversation_id: UUID


# ============================================================
# BACKFILL ENDPOINTS
# ============================================================

@router.get("/backfill/status", response_model=BackfillStatusResponse)
async def get_backfill_status(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
) -> BackfillStatusResponse:
    """
    Get analytics coverage status for the tenant.
    """
    # Total conversations
    total = await db.scalar(
        select(func.count(Conversation.id))
        .where(Conversation.tenant_id == tenant.id)
    ) or 0

    # Conversations with analytics
    with_analytics = await db.scalar(
        select(func.count(ConversationAnalytics.id))
        .join(Conversation)
        .where(Conversation.tenant_id == tenant.id)
    ) or 0

    coverage = (with_analytics / total * 100) if total > 0 else 0.0

    return BackfillStatusResponse(
        total_conversations=total,
        with_analytics=with_analytics,
        without_analytics=total - with_analytics,
        coverage_percentage=round(coverage, 1),
    )


@router.post("/backfill", response_model=BackfillResponse)
async def trigger_backfill(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
    request: BackfillRequest,
    background_tasks: BackgroundTasks,
) -> BackfillResponse:
    """
    Trigger analytics extraction for conversations without analytics.

    This runs synchronously for now - for large backfills, consider
    running as a background task.
    """
    service = get_analytics_extraction_service()

    # Run backfill
    stats = await service.backfill_analytics(
        db=db,
        tenant_id=tenant.id,
        limit=request.limit,
        skip_existing=True,
    )

    return BackfillResponse(
        message=f"Processed {stats['total']} conversations",
        total=stats["total"],
        success=stats["success"],
        failed=stats["failed"],
        skipped=stats["skipped"],
    )


@router.post("/extract/{conversation_id}", response_model=SingleAnalyticsResponse)
async def extract_single(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
    conversation_id: UUID,
) -> SingleAnalyticsResponse:
    """
    Extract analytics for a single conversation.
    """
    # Verify conversation belongs to tenant
    conv = await db.scalar(
        select(Conversation)
        .where(
            Conversation.id == conversation_id,
            Conversation.tenant_id == tenant.id,
        )
    )

    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    service = get_analytics_extraction_service()
    analytics = await service.extract_analytics(conversation_id, db)

    if analytics:
        return SingleAnalyticsResponse(
            analytics=ConversationAnalyticsResponse.model_validate(analytics),
            conversation_id=conversation_id,
        )

    return SingleAnalyticsResponse(
        analytics=None,
        conversation_id=conversation_id,
    )


# ============================================================
# CONVERSATION ANALYTICS ENDPOINTS
# ============================================================

@router.get("/conversation/{conversation_id}", response_model=SingleAnalyticsResponse)
async def get_conversation_analytics(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
    conversation_id: UUID,
) -> SingleAnalyticsResponse:
    """
    Get analytics for a specific conversation.
    """
    # Verify conversation belongs to tenant
    conv = await db.execute(
        select(Conversation)
        .options(selectinload(Conversation.analytics))
        .where(
            Conversation.id == conversation_id,
            Conversation.tenant_id == tenant.id,
        )
    )
    conversation = conv.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if conversation.analytics:
        return SingleAnalyticsResponse(
            analytics=ConversationAnalyticsResponse.model_validate(conversation.analytics),
            conversation_id=conversation_id,
        )

    return SingleAnalyticsResponse(
        analytics=None,
        conversation_id=conversation_id,
    )


# ============================================================
# DASHBOARD ANALYTICS ENDPOINTS
# ============================================================

@router.get("/dashboard", response_model=AnalyticsDashboardResponse)
async def get_analytics_dashboard(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    channel: str | None = Query(None, description="Filter by channel"),
) -> AnalyticsDashboardResponse:
    """
    Get comprehensive analytics dashboard data.
    """
    end_date = datetime.now(UTC)
    start_date = end_date - timedelta(days=days)

    # Base query for analytics in date range
    base_filter = and_(
        Conversation.tenant_id == tenant.id,
        Conversation.started_at >= start_date,
        Conversation.started_at <= end_date,
    )

    if channel:
        base_filter = and_(base_filter, Conversation.channel == channel)

    # Get all analytics for the period
    analytics_query = (
        select(ConversationAnalytics)
        .join(Conversation)
        .where(base_filter)
    )
    result = await db.execute(analytics_query)
    analytics_list = result.scalars().all()

    total_analyzed = len(analytics_list)

    # If no analytics, return empty dashboard
    if total_analyzed == 0:
        return _empty_dashboard_response(start_date, end_date)

    # === INTENT DISTRIBUTION ===
    intent_counts = Counter(a.primary_intent for a in analytics_list if a.primary_intent)
    intent_distribution = [
        IntentDistribution(
            intent=intent,
            count=count,
            percentage=round(count / total_analyzed * 100, 1),
        )
        for intent, count in intent_counts.most_common(10)
    ]

    # Intent category distribution
    category_counts = Counter(a.intent_category for a in analytics_list if a.intent_category)
    intent_category_distribution = [
        IntentDistribution(
            intent=cat,
            count=count,
            percentage=round(count / total_analyzed * 100, 1),
        )
        for cat, count in category_counts.most_common()
    ]

    # === SENTIMENT DISTRIBUTION ===
    sentiment_counts = Counter(a.overall_sentiment for a in analytics_list if a.overall_sentiment)
    sentiment_distribution = [
        SentimentDistribution(
            sentiment=sentiment,
            count=count,
            percentage=round(count / total_analyzed * 100, 1),
        )
        for sentiment, count in sentiment_counts.most_common()
    ]

    frustration_values = [a.frustration_peak for a in analytics_list if a.frustration_peak is not None]
    avg_frustration = sum(frustration_values) / len(frustration_values) if frustration_values else None

    # === RESOLUTION METRICS ===
    resolved_count = sum(1 for a in analytics_list if a.issue_resolved == "yes")
    fcr_count = sum(1 for a in analytics_list if a.first_contact_resolution is True)
    quality_values = [a.resolution_quality for a in analytics_list if a.resolution_quality is not None]

    resolution_metrics = ResolutionMetrics(
        total_conversations=total_analyzed,
        resolved_count=resolved_count,
        resolution_rate=round(resolved_count / total_analyzed * 100, 1) if total_analyzed > 0 else 0,
        first_contact_resolution_rate=round(fcr_count / total_analyzed * 100, 1) if total_analyzed > 0 else 0,
        avg_resolution_quality=round(sum(quality_values) / len(quality_values), 2) if quality_values else None,
    )

    # Customer effort distribution
    effort_counts = Counter(a.customer_effort for a in analytics_list if a.customer_effort)
    customer_effort_distribution = [
        {"effort": effort, "count": count, "percentage": round(count / total_analyzed * 100, 1)}
        for effort, count in effort_counts.most_common()
    ]

    # === PERFORMANCE METRICS ===
    def safe_avg(values: list) -> float | None:
        valid = [v for v in values if v is not None]
        return round(sum(valid) / len(valid), 2) if valid else None

    performance_metrics = PerformanceMetrics(
        avg_helpfulness=safe_avg([a.agent_helpfulness for a in analytics_list]),
        avg_empathy=safe_avg([a.empathy_displayed for a in analytics_list]),
        avg_appropriateness=safe_avg([a.response_appropriateness for a in analytics_list]),
        avg_accuracy=safe_avg([a.factual_accuracy for a in analytics_list]),
        tools_effective_rate=round(
            sum(1 for a in analytics_list if a.tools_used_effectively is True) / total_analyzed * 100, 1
        ) if total_analyzed > 0 else None,
        personalization_rate=round(
            sum(1 for a in analytics_list if a.personalization_used is True) / total_analyzed * 100, 1
        ) if total_analyzed > 0 else None,
    )

    # === CONTAINMENT METRICS ===
    containment_metrics = ContainmentMetrics(
        ai_appropriate_rate=round(
            sum(1 for a in analytics_list if a.ai_appropriate is True) / total_analyzed * 100, 1
        ) if total_analyzed > 0 else None,
        should_have_escalated_rate=round(
            sum(1 for a in analytics_list if a.should_have_escalated_sooner is True) / total_analyzed * 100, 1
        ) if total_analyzed > 0 else None,
        self_service_candidate_rate=round(
            sum(1 for a in analytics_list if a.self_service_candidate is True) / total_analyzed * 100, 1
        ) if total_analyzed > 0 else None,
    )

    # === CHURN RISK DISTRIBUTION ===
    churn_counts = Counter(a.churn_risk for a in analytics_list if a.churn_risk)
    churn_risk_distribution = [
        ChurnRiskDistribution(
            risk_level=risk,
            count=count,
            percentage=round(count / total_analyzed * 100, 1),
        )
        for risk, count in [("low", churn_counts.get("low", 0)),
                           ("medium", churn_counts.get("medium", 0)),
                           ("high", churn_counts.get("high", 0))]
        if count > 0
    ]

    # Avg loyalty impact
    loyalty_counts = Counter(a.loyalty_impact for a in analytics_list if a.loyalty_impact)
    avg_loyalty_impact = loyalty_counts.most_common(1)[0][0] if loyalty_counts else None

    # === TOPICS ===
    all_topics = []
    for a in analytics_list:
        if a.topics:
            all_topics.extend(a.topics)
    topic_counts = Counter(all_topics)
    top_topics = [
        TopicCount(topic=topic, count=count)
        for topic, count in topic_counts.most_common(15)
    ]

    # Key issues
    all_issues = []
    for a in analytics_list:
        if a.key_issues:
            all_issues.extend(a.key_issues)
    issue_counts = Counter(all_issues)
    top_issues = [
        TopicCount(topic=issue, count=count)
        for issue, count in issue_counts.most_common(10)
    ]

    # === KNOWLEDGE GAPS ===
    all_gaps = []
    for a in analytics_list:
        if a.knowledge_gaps_detected:
            all_gaps.extend(a.knowledge_gaps_detected)
    gap_counts = Counter(all_gaps)
    knowledge_gaps = [
        KnowledgeGapItem(gap=gap, frequency=count)
        for gap, count in gap_counts.most_common(10)
    ]

    all_faq_candidates = []
    for a in analytics_list:
        if a.new_faq_candidates:
            all_faq_candidates.extend(a.new_faq_candidates)
    faq_counts = Counter(all_faq_candidates)
    faq_candidates = [
        KnowledgeGapItem(gap=faq, frequency=count)
        for faq, count in faq_counts.most_common(10)
    ]

    # === TIME SERIES ===
    # Conversations over time (by day)
    conv_by_day = await db.execute(
        select(
            func.date(Conversation.started_at).label("date"),
            func.count(Conversation.id).label("count"),
        )
        .where(base_filter)
        .group_by(func.date(Conversation.started_at))
        .order_by(func.date(Conversation.started_at))
    )
    conversations_over_time = [
        TimeSeriesDataPoint(date=str(row.date), value=row.count)
        for row in conv_by_day.fetchall()
    ]

    # Resolution rate over time - compute from analytics
    analytics_by_day: dict[str, list] = {}
    for a in analytics_list:
        # Get conversation date
        conv_result = await db.execute(
            select(Conversation.started_at)
            .where(Conversation.id == a.conversation_id)
        )
        conv_row = conv_result.one_or_none()
        if conv_row:
            day = str(conv_row.started_at.date())
            if day not in analytics_by_day:
                analytics_by_day[day] = []
            analytics_by_day[day].append(a)

    resolution_rate_over_time = []
    for day in sorted(analytics_by_day.keys()):
        day_analytics = analytics_by_day[day]
        resolved = sum(1 for a in day_analytics if a.issue_resolved == "yes")
        rate = round(resolved / len(day_analytics) * 100, 1) if day_analytics else 0
        resolution_rate_over_time.append(TimeSeriesDataPoint(date=day, value=rate))

    # Sentiment over time (avg frustration by day)
    sentiment_over_time = []
    for day in sorted(analytics_by_day.keys()):
        day_analytics = analytics_by_day[day]
        frustrations = [a.frustration_peak for a in day_analytics if a.frustration_peak is not None]
        avg_frust = round(sum(frustrations) / len(frustrations), 2) if frustrations else 0
        sentiment_over_time.append(TimeSeriesDataPoint(date=day, value=avg_frust))

    # === FOLLOW-UPS ===
    follow_up_count = sum(1 for a in analytics_list if a.follow_up_needed is True)

    return AnalyticsDashboardResponse(
        start_date=start_date,
        end_date=end_date,
        total_conversations_analyzed=total_analyzed,

        intent_distribution=intent_distribution,
        intent_category_distribution=intent_category_distribution,

        sentiment_distribution=sentiment_distribution,
        avg_frustration_peak=round(avg_frustration, 2) if avg_frustration else None,

        resolution_metrics=resolution_metrics,
        customer_effort_distribution=customer_effort_distribution,

        performance_metrics=performance_metrics,
        containment_metrics=containment_metrics,

        churn_risk_distribution=churn_risk_distribution,
        avg_loyalty_impact=avg_loyalty_impact,

        top_topics=top_topics,
        top_issues=top_issues,

        knowledge_gaps=knowledge_gaps,
        faq_candidates=faq_candidates,

        conversations_over_time=conversations_over_time,
        resolution_rate_over_time=resolution_rate_over_time,
        sentiment_over_time=sentiment_over_time,

        follow_up_needed_count=follow_up_count,
        follow_up_rate=round(follow_up_count / total_analyzed * 100, 1) if total_analyzed > 0 else 0,
    )


def _empty_dashboard_response(start_date: datetime, end_date: datetime) -> AnalyticsDashboardResponse:
    """Return empty dashboard when no data available."""
    return AnalyticsDashboardResponse(
        start_date=start_date,
        end_date=end_date,
        total_conversations_analyzed=0,

        intent_distribution=[],
        intent_category_distribution=[],

        sentiment_distribution=[],
        avg_frustration_peak=None,

        resolution_metrics=ResolutionMetrics(
            total_conversations=0,
            resolved_count=0,
            resolution_rate=0,
            first_contact_resolution_rate=0,
            avg_resolution_quality=None,
        ),
        customer_effort_distribution=[],

        performance_metrics=PerformanceMetrics(
            avg_helpfulness=None,
            avg_empathy=None,
            avg_appropriateness=None,
            avg_accuracy=None,
            tools_effective_rate=None,
            personalization_rate=None,
        ),
        containment_metrics=ContainmentMetrics(
            ai_appropriate_rate=None,
            should_have_escalated_rate=None,
            self_service_candidate_rate=None,
        ),

        churn_risk_distribution=[],
        avg_loyalty_impact=None,

        top_topics=[],
        top_issues=[],

        knowledge_gaps=[],
        faq_candidates=[],

        conversations_over_time=[],
        resolution_rate_over_time=[],
        sentiment_over_time=[],

        follow_up_needed_count=0,
        follow_up_rate=0,
    )


# ============================================================
# FOLLOW-UP QUEUE ENDPOINTS
# ============================================================

class FollowUpItem(BaseSchema):
    """Item in the follow-up queue."""
    conversation_id: UUID
    customer_name: str | None
    customer_email: str | None
    channel: str
    follow_up_reason: str | None
    brief_summary: str | None
    churn_risk: str | None
    started_at: datetime


class FollowUpQueueResponse(BaseSchema):
    """Response for follow-up queue."""
    items: list[FollowUpItem]
    total: int


@router.get("/follow-ups", response_model=FollowUpQueueResponse)
async def get_follow_up_queue(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
    limit: int = Query(50, ge=1, le=200),
) -> FollowUpQueueResponse:
    """
    Get conversations that need follow-up.
    """
    query = (
        select(ConversationAnalytics, Conversation, Customer)
        .join(Conversation, ConversationAnalytics.conversation_id == Conversation.id)
        .outerjoin(Customer, Conversation.customer_id == Customer.id)
        .where(
            Conversation.tenant_id == tenant.id,
            ConversationAnalytics.follow_up_needed == True,
        )
        .order_by(
            # Priority: high churn risk first
            case(
                (ConversationAnalytics.churn_risk == "high", 1),
                (ConversationAnalytics.churn_risk == "medium", 2),
                else_=3,
            ),
            Conversation.started_at.desc(),
        )
        .limit(limit)
    )

    result = await db.execute(query)
    rows = result.fetchall()

    items = []
    for analytics, conversation, customer in rows:
        items.append(FollowUpItem(
            conversation_id=conversation.id,
            customer_name=customer.full_name if customer else None,
            customer_email=customer.email if customer else None,
            channel=conversation.channel,
            follow_up_reason=analytics.follow_up_reason,
            brief_summary=analytics.brief_summary,
            churn_risk=analytics.churn_risk,
            started_at=conversation.started_at,
        ))

    total = await db.scalar(
        select(func.count(ConversationAnalytics.id))
        .join(Conversation)
        .where(
            Conversation.tenant_id == tenant.id,
            ConversationAnalytics.follow_up_needed == True,
        )
    ) or 0

    return FollowUpQueueResponse(items=items, total=total)


# ============================================================
# KNOWLEDGE GAPS ENDPOINT
# ============================================================

class KnowledgeGapsResponse(BaseSchema):
    """Response for knowledge gaps analysis."""
    gaps: list[KnowledgeGapItem]
    faq_candidates: list[KnowledgeGapItem]
    total_analyzed: int


@router.get("/knowledge-gaps", response_model=KnowledgeGapsResponse)
async def get_knowledge_gaps(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
    days: int = Query(30, ge=1, le=365),
) -> KnowledgeGapsResponse:
    """
    Get aggregated knowledge gaps and FAQ candidates.
    """
    start_date = datetime.now(UTC) - timedelta(days=days)

    query = (
        select(ConversationAnalytics)
        .join(Conversation)
        .where(
            Conversation.tenant_id == tenant.id,
            Conversation.started_at >= start_date,
        )
    )
    result = await db.execute(query)
    analytics_list = result.scalars().all()

    all_gaps = []
    all_faq = []
    for a in analytics_list:
        if a.knowledge_gaps_detected:
            all_gaps.extend(a.knowledge_gaps_detected)
        if a.new_faq_candidates:
            all_faq.extend(a.new_faq_candidates)

    gap_counts = Counter(all_gaps)
    faq_counts = Counter(all_faq)

    return KnowledgeGapsResponse(
        gaps=[
            KnowledgeGapItem(gap=gap, frequency=count)
            for gap, count in gap_counts.most_common(20)
        ],
        faq_candidates=[
            KnowledgeGapItem(gap=faq, frequency=count)
            for faq, count in faq_counts.most_common(20)
        ],
        total_analyzed=len(analytics_list),
    )
