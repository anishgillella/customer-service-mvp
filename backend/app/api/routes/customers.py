"""
Customer management routes.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select, case, desc
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUserDep, CurrentUserDep, DBSession, TenantDep
from app.models import Customer, Conversation
from app.models.customer import LoyaltyTier
from app.models.conversation import Channel
from app.schemas import (
    ChannelBreakdown,
    CustomerCreate,
    CustomerDetail,
    CustomerListItem,
    CustomerListResponse,
    CustomerResponse,
    CustomerUpdate,
    MessageResponse,
)

router = APIRouter(prefix="/customers", tags=["Customers"])


async def get_customer_stats(db: DBSession, customer_id: UUID) -> dict:
    """Get aggregated stats for a customer."""
    # Get conversation count and channel breakdown
    stats_query = select(
        func.count(Conversation.id).label("conversation_count"),
        func.avg(Conversation.satisfaction_score).label("avg_satisfaction"),
        func.max(Conversation.started_at).label("last_interaction"),
        func.sum(case((Conversation.channel == Channel.VOICE.value, 1), else_=0)).label("voice_count"),
        func.sum(case((Conversation.channel == Channel.CHAT.value, 1), else_=0)).label("chat_count"),
        func.sum(case((Conversation.channel == Channel.EMAIL.value, 1), else_=0)).label("email_count"),
        func.sum(case((Conversation.channel == Channel.SMS.value, 1), else_=0)).label("sms_count"),
    ).where(Conversation.customer_id == customer_id)

    result = await db.execute(stats_query)
    row = result.one()

    return {
        "conversation_count": row.conversation_count or 0,
        "avg_satisfaction": float(row.avg_satisfaction) if row.avg_satisfaction else None,
        "last_interaction": row.last_interaction,
        "channel_breakdown": ChannelBreakdown(
            voice=int(row.voice_count or 0),
            chat=int(row.chat_count or 0),
            email=int(row.email_count or 0),
            sms=int(row.sms_count or 0),
        ),
    }


@router.get("", response_model=CustomerListResponse)
async def list_customers(
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    search: str | None = Query(None, description="Search by name, email, or phone"),
    loyalty_tier: LoyaltyTier | None = Query(None, description="Filter by loyalty tier"),
    is_vip: bool | None = Query(None, description="Filter VIP customers only"),
    sort_by: str = Query("last_interaction", description="Sort field: name, last_interaction, conversation_count"),
) -> CustomerListResponse:
    """
    List all customers in the current tenant with stats.
    """
    # Subquery for customer stats
    stats_subquery = (
        select(
            Conversation.customer_id,
            func.count(Conversation.id).label("conversation_count"),
            func.avg(Conversation.satisfaction_score).label("avg_satisfaction"),
            func.max(Conversation.started_at).label("last_interaction"),
            func.sum(case((Conversation.channel == Channel.VOICE.value, 1), else_=0)).label("voice_count"),
            func.sum(case((Conversation.channel == Channel.CHAT.value, 1), else_=0)).label("chat_count"),
            func.sum(case((Conversation.channel == Channel.EMAIL.value, 1), else_=0)).label("email_count"),
            func.sum(case((Conversation.channel == Channel.SMS.value, 1), else_=0)).label("sms_count"),
        )
        .where(Conversation.tenant_id == tenant.id)
        .group_by(Conversation.customer_id)
        .subquery()
    )

    # Main query with left join to stats
    query = (
        select(Customer, stats_subquery)
        .outerjoin(stats_subquery, Customer.id == stats_subquery.c.customer_id)
        .where(Customer.tenant_id == tenant.id)
    )

    # Apply filters
    if search:
        search_term = f"%{search}%"
        query = query.where(
            (Customer.first_name.ilike(search_term))
            | (Customer.last_name.ilike(search_term))
            | (Customer.email.ilike(search_term))
            | (Customer.phone.ilike(search_term))
        )

    if loyalty_tier:
        query = query.where(Customer.loyalty_tier == loyalty_tier.value)

    if is_vip is True:
        query = query.where(
            Customer.loyalty_tier.in_([LoyaltyTier.GOLD.value, LoyaltyTier.PLATINUM.value])
        )

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    # Apply sorting
    if sort_by == "name":
        query = query.order_by(Customer.last_name.asc(), Customer.first_name.asc())
    elif sort_by == "conversation_count":
        query = query.order_by(desc(func.coalesce(stats_subquery.c.conversation_count, 0)))
    else:  # last_interaction (default)
        query = query.order_by(desc(func.coalesce(stats_subquery.c.last_interaction, Customer.created_at)))

    # Paginate
    query = query.offset(skip).limit(limit)

    result = await db.execute(query)
    rows = result.all()

    customers = []
    for row in rows:
        customer = row[0]  # Customer model
        customers.append(
            CustomerListItem(
                id=customer.id,
                tenant_id=customer.tenant_id,
                first_name=customer.first_name,
                last_name=customer.last_name,
                email=customer.email,
                phone=customer.phone,
                loyalty_id=customer.loyalty_id,
                loyalty_tier=customer.loyalty_tier,
                is_vip=customer.is_vip,
                conversation_count=int(row.conversation_count or 0),
                avg_satisfaction=float(row.avg_satisfaction) if row.avg_satisfaction else None,
                last_interaction=row.last_interaction,
                channel_breakdown=ChannelBreakdown(
                    voice=int(row.voice_count or 0),
                    chat=int(row.chat_count or 0),
                    email=int(row.email_count or 0),
                    sms=int(row.sms_count or 0),
                ),
                created_at=customer.created_at,
                updated_at=customer.updated_at,
            )
        )

    return CustomerListResponse(customers=customers, total=total)


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(
    request: CustomerCreate,
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
) -> CustomerResponse:
    """
    Create a new customer in the current tenant.
    """
    # Check for duplicate email in tenant
    if request.email:
        existing = await db.execute(
            select(Customer).where(
                Customer.tenant_id == tenant.id,
                Customer.email == request.email,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Customer with email '{request.email}' already exists",
            )

    # Check for duplicate phone in tenant
    if request.phone:
        existing = await db.execute(
            select(Customer).where(
                Customer.tenant_id == tenant.id,
                Customer.phone == request.phone,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Customer with phone '{request.phone}' already exists",
            )

    customer = Customer(
        tenant_id=tenant.id,
        first_name=request.first_name,
        last_name=request.last_name,
        email=request.email,
        phone=request.phone,
        loyalty_id=request.loyalty_id,
        loyalty_tier=request.loyalty_tier,
        preferences=request.preferences,
    )

    db.add(customer)
    await db.commit()
    await db.refresh(customer)

    return CustomerResponse(
        id=customer.id,
        tenant_id=customer.tenant_id,
        first_name=customer.first_name,
        last_name=customer.last_name,
        email=customer.email,
        phone=customer.phone,
        loyalty_id=customer.loyalty_id,
        loyalty_tier=customer.loyalty_tier,
        preferences=customer.preferences,
        is_vip=customer.is_vip,
        created_at=customer.created_at,
        updated_at=customer.updated_at,
    )


@router.get("/{customer_id}", response_model=CustomerDetail)
async def get_customer(
    customer_id: UUID,
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
) -> CustomerDetail:
    """
    Get customer by ID with full details and stats.
    """
    result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == tenant.id,
        )
    )
    customer = result.scalar_one_or_none()

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )

    # Get stats
    stats = await get_customer_stats(db, customer_id)

    # Get recent conversations
    recent_convs_query = (
        select(Conversation)
        .where(Conversation.customer_id == customer_id)
        .order_by(desc(Conversation.started_at))
        .limit(5)
    )
    recent_result = await db.execute(recent_convs_query)
    recent_convs = recent_result.scalars().all()

    return CustomerDetail(
        id=customer.id,
        tenant_id=customer.tenant_id,
        first_name=customer.first_name,
        last_name=customer.last_name,
        email=customer.email,
        phone=customer.phone,
        loyalty_id=customer.loyalty_id,
        loyalty_tier=customer.loyalty_tier,
        preferences=customer.preferences,
        is_vip=customer.is_vip,
        created_at=customer.created_at,
        updated_at=customer.updated_at,
        conversation_count=stats["conversation_count"],
        avg_satisfaction=stats["avg_satisfaction"],
        channel_breakdown=stats["channel_breakdown"],
        last_interaction=stats["last_interaction"],
        recent_conversations=[
            {
                "id": str(c.id),
                "channel": c.channel,
                "status": c.status,
                "started_at": c.started_at.isoformat() if c.started_at else None,
                "ended_at": c.ended_at.isoformat() if c.ended_at else None,
            }
            for c in recent_convs
        ],
    )


@router.patch("/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: UUID,
    request: CustomerUpdate,
    db: DBSession,
    current_user: CurrentUserDep,
    tenant: TenantDep,
) -> CustomerResponse:
    """
    Update customer details.
    """
    result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == tenant.id,
        )
    )
    customer = result.scalar_one_or_none()

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )

    # Check email uniqueness if changing
    if request.email is not None and request.email != customer.email:
        existing = await db.execute(
            select(Customer).where(
                Customer.tenant_id == tenant.id,
                Customer.email == request.email,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Email '{request.email}' is already in use",
            )

    # Check phone uniqueness if changing
    if request.phone is not None and request.phone != customer.phone:
        existing = await db.execute(
            select(Customer).where(
                Customer.tenant_id == tenant.id,
                Customer.phone == request.phone,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Phone '{request.phone}' is already in use",
            )

    # Update fields
    if request.first_name is not None:
        customer.first_name = request.first_name
    if request.last_name is not None:
        customer.last_name = request.last_name
    if request.email is not None:
        customer.email = request.email
    if request.phone is not None:
        customer.phone = request.phone
    if request.loyalty_id is not None:
        customer.loyalty_id = request.loyalty_id
    if request.loyalty_tier is not None:
        customer.loyalty_tier = request.loyalty_tier
    if request.preferences is not None:
        customer.preferences = request.preferences

    await db.commit()
    await db.refresh(customer)

    return CustomerResponse(
        id=customer.id,
        tenant_id=customer.tenant_id,
        first_name=customer.first_name,
        last_name=customer.last_name,
        email=customer.email,
        phone=customer.phone,
        loyalty_id=customer.loyalty_id,
        loyalty_tier=customer.loyalty_tier,
        preferences=customer.preferences,
        is_vip=customer.is_vip,
        created_at=customer.created_at,
        updated_at=customer.updated_at,
    )


@router.delete("/{customer_id}", response_model=MessageResponse)
async def delete_customer(
    customer_id: UUID,
    db: DBSession,
    current_user: AdminUserDep,
    tenant: TenantDep,
) -> MessageResponse:
    """
    Delete a customer.

    Only admins can delete customers. This will cascade to related conversations.
    """
    result = await db.execute(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == tenant.id,
        )
    )
    customer = result.scalar_one_or_none()

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )

    # Check for related conversations
    conv_count = await db.scalar(
        select(func.count(Conversation.id)).where(Conversation.customer_id == customer_id)
    )

    await db.delete(customer)
    await db.commit()

    return MessageResponse(
        message=f"Customer deleted successfully. {conv_count} related conversations were unlinked."
    )
