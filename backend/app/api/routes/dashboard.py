"""
Dashboard routes - Analytics and stats for the dashboard.
"""

from datetime import datetime, timedelta, UTC
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, select, case, extract, and_
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUserDep, DBSession, TenantDep
from app.models import Customer, Conversation, Message, Ticket
from app.models.conversation import Channel, ConversationStatus, ResolvedBy
from app.models.ticket import TicketStatus
from app.schemas.base import BaseSchema

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


class ChannelStats(BaseSchema):
    """Channel breakdown stats."""
    voice: int = 0
    chat: int = 0
    email: int = 0
    sms: int = 0


class DashboardStats(BaseSchema):
    """Dashboard statistics response."""
    # Conversation stats
    active_conversations: int
    total_conversations_today: int
    total_conversations_week: int

    # Resolution stats
    ai_resolution_rate: float  # Percentage
    total_resolved: int
    resolved_by_ai: int
    resolved_by_human: int

    # Ticket stats
    open_tickets: int
    urgent_tickets: int

    # Customer stats
    total_customers: int
    new_customers_today: int

    # Satisfaction
    avg_satisfaction: float | None
    satisfaction_count: int

    # Channel breakdown
    channel_breakdown: ChannelStats

    # Average metrics
    avg_messages_per_conversation: float
    avg_conversation_duration_minutes: float | None


class RecentConversationItem(BaseSchema):
    """Recent conversation item for dashboard."""
    id: UUID
    customer_name: str | None
    customer_email: str | None
    channel: str
    status: str
    current_agent: str | None
    started_at: datetime
    message_count: int
    last_message_preview: str | None


class RecentConversationsResponse(BaseSchema):
    """Response for recent conversations."""
    conversations: list[RecentConversationItem]


@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
) -> DashboardStats:
    """
    Get dashboard statistics for the current tenant.
    """
    now = datetime.now(UTC)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=7)

    # Active conversations (active or waiting)
    active_count = await db.scalar(
        select(func.count(Conversation.id))
        .where(
            Conversation.tenant_id == tenant.id,
            Conversation.status.in_([ConversationStatus.ACTIVE.value, ConversationStatus.WAITING.value])
        )
    ) or 0

    # Conversations today
    today_count = await db.scalar(
        select(func.count(Conversation.id))
        .where(
            Conversation.tenant_id == tenant.id,
            Conversation.started_at >= today_start
        )
    ) or 0

    # Conversations this week
    week_count = await db.scalar(
        select(func.count(Conversation.id))
        .where(
            Conversation.tenant_id == tenant.id,
            Conversation.started_at >= week_start
        )
    ) or 0

    # Resolution stats
    resolution_query = select(
        func.count(Conversation.id).label("total"),
        func.sum(case((Conversation.resolved_by == ResolvedBy.AI.value, 1), else_=0)).label("ai"),
        func.sum(case((Conversation.resolved_by == ResolvedBy.HUMAN.value, 1), else_=0)).label("human"),
    ).where(
        Conversation.tenant_id == tenant.id,
        Conversation.status == ConversationStatus.RESOLVED.value
    )
    resolution_result = await db.execute(resolution_query)
    resolution_row = resolution_result.one()

    total_resolved = int(resolution_row.total or 0)
    resolved_by_ai = int(resolution_row.ai or 0)
    resolved_by_human = int(resolution_row.human or 0)
    ai_resolution_rate = (resolved_by_ai / total_resolved * 100) if total_resolved > 0 else 0.0

    # Open tickets
    open_tickets = await db.scalar(
        select(func.count(Ticket.id))
        .where(
            Ticket.tenant_id == tenant.id,
            Ticket.status.in_([
                TicketStatus.OPEN.value,
                TicketStatus.IN_PROGRESS.value,
                TicketStatus.WAITING_CUSTOMER.value
            ])
        )
    ) or 0

    # Urgent tickets
    urgent_tickets = await db.scalar(
        select(func.count(Ticket.id))
        .where(
            Ticket.tenant_id == tenant.id,
            Ticket.status.in_([TicketStatus.OPEN.value, TicketStatus.IN_PROGRESS.value]),
            Ticket.priority == "urgent"
        )
    ) or 0

    # Customer stats
    total_customers = await db.scalar(
        select(func.count(Customer.id))
        .where(Customer.tenant_id == tenant.id)
    ) or 0

    new_customers_today = await db.scalar(
        select(func.count(Customer.id))
        .where(
            Customer.tenant_id == tenant.id,
            Customer.created_at >= today_start
        )
    ) or 0

    # Satisfaction stats
    satisfaction_query = select(
        func.avg(Conversation.satisfaction_score).label("avg"),
        func.count(Conversation.satisfaction_score).label("count")
    ).where(
        Conversation.tenant_id == tenant.id,
        Conversation.satisfaction_score.isnot(None)
    )
    sat_result = await db.execute(satisfaction_query)
    sat_row = sat_result.one()
    avg_satisfaction = float(sat_row.avg) if sat_row.avg else None
    satisfaction_count = int(sat_row.count or 0)

    # Channel breakdown
    channel_query = select(
        func.sum(case((Conversation.channel == Channel.VOICE.value, 1), else_=0)).label("voice"),
        func.sum(case((Conversation.channel == Channel.CHAT.value, 1), else_=0)).label("chat"),
        func.sum(case((Conversation.channel == Channel.EMAIL.value, 1), else_=0)).label("email"),
        func.sum(case((Conversation.channel == Channel.SMS.value, 1), else_=0)).label("sms"),
    ).where(Conversation.tenant_id == tenant.id)
    channel_result = await db.execute(channel_query)
    channel_row = channel_result.one()

    channel_breakdown = ChannelStats(
        voice=int(channel_row.voice or 0),
        chat=int(channel_row.chat or 0),
        email=int(channel_row.email or 0),
        sms=int(channel_row.sms or 0),
    )

    # Average messages per conversation
    msg_stats_query = select(
        func.count(Message.id).label("total_messages"),
    ).join(Conversation).where(Conversation.tenant_id == tenant.id)
    msg_result = await db.execute(msg_stats_query)
    msg_row = msg_result.one()
    total_messages = int(msg_row.total_messages or 0)

    total_conversations = await db.scalar(
        select(func.count(Conversation.id))
        .where(Conversation.tenant_id == tenant.id)
    ) or 0

    avg_messages = (total_messages / total_conversations) if total_conversations > 0 else 0.0

    # Average conversation duration (for completed conversations)
    duration_query = select(
        func.avg(
            extract('epoch', Conversation.ended_at) - extract('epoch', Conversation.started_at)
        ).label("avg_duration")
    ).where(
        Conversation.tenant_id == tenant.id,
        Conversation.ended_at.isnot(None)
    )
    duration_result = await db.execute(duration_query)
    duration_row = duration_result.one()
    avg_duration_seconds = duration_row.avg_duration
    avg_duration_minutes = (float(avg_duration_seconds) / 60) if avg_duration_seconds else None

    return DashboardStats(
        active_conversations=active_count,
        total_conversations_today=today_count,
        total_conversations_week=week_count,
        ai_resolution_rate=round(ai_resolution_rate, 1),
        total_resolved=total_resolved,
        resolved_by_ai=resolved_by_ai,
        resolved_by_human=resolved_by_human,
        open_tickets=open_tickets,
        urgent_tickets=urgent_tickets,
        total_customers=total_customers,
        new_customers_today=new_customers_today,
        avg_satisfaction=round(avg_satisfaction, 2) if avg_satisfaction else None,
        satisfaction_count=satisfaction_count,
        channel_breakdown=channel_breakdown,
        avg_messages_per_conversation=round(avg_messages, 1),
        avg_conversation_duration_minutes=round(avg_duration_minutes, 1) if avg_duration_minutes else None,
    )


@router.get("/recent-conversations", response_model=RecentConversationsResponse)
async def get_recent_conversations(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
    limit: int = Query(5, ge=1, le=20),
) -> RecentConversationsResponse:
    """
    Get recent conversations for the dashboard.
    """
    # Get recent conversations with customer info
    query = (
        select(Conversation)
        .options(selectinload(Conversation.customer))
        .where(Conversation.tenant_id == tenant.id)
        .order_by(Conversation.started_at.desc())
        .limit(limit)
    )

    result = await db.execute(query)
    conversations = result.scalars().all()

    items = []
    for conv in conversations:
        # Get message count
        msg_count = await db.scalar(
            select(func.count(Message.id))
            .where(Message.conversation_id == conv.id)
        ) or 0

        # Get last message preview
        last_msg_query = (
            select(Message.content)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at.desc())
            .limit(1)
        )
        last_msg_result = await db.execute(last_msg_query)
        last_msg = last_msg_result.scalar_one_or_none()

        preview = None
        if last_msg:
            preview = last_msg[:100] + "..." if len(last_msg) > 100 else last_msg

        customer_name = None
        customer_email = None
        if conv.customer:
            customer_name = conv.customer.full_name or None
            customer_email = conv.customer.email

        items.append(RecentConversationItem(
            id=conv.id,
            customer_name=customer_name,
            customer_email=customer_email,
            channel=conv.channel,
            status=conv.status,
            current_agent=conv.current_agent,
            started_at=conv.started_at,
            message_count=msg_count,
            last_message_preview=preview,
        ))

    return RecentConversationsResponse(conversations=items)
