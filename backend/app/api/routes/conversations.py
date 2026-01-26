"""
Conversation API endpoints.

Provides endpoints for:
- Starting conversations
- Sending messages
- Getting conversation state
- Listing conversations
- Getting conversation history
- Ending conversations
"""

import logging
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, status, Depends, BackgroundTasks
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.conversation import Conversation, ConversationStatus, Channel, AgentType as DBAgentType
from app.models.message import Message, MessageRole
from app.models.customer import Customer
from app.schemas.conversation import (
    ConversationCreate,
    ConversationResponse,
    ConversationStateResponse,
    ConversationEndRequest,
    ConversationListItem,
    ConversationListResponse,
    ConversationHistoryResponse,
    MessageHistoryItem,
    MessageCreate,
    MessageResponse,
    ToolCallInfo,
    CustomerThreadItem,
    CustomerThreadListResponse,
    CustomerThreadHistoryResponse,
    CustomerConversationItem,
    CustomerDetails,
)
from app.agents.orchestrator import get_orchestrator
from app.agents.base import CustomerInfo, TenantInfo
from app.services.analytics_extraction import get_analytics_extraction_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def start_conversation(
    request: ConversationCreate,
    session: AsyncSession = Depends(get_db),
) -> ConversationResponse:
    """
    Start a new conversation.

    Creates a new conversation session and selects the initial agent
    based on customer profile and initial message (if provided).
    """
    conversation_id = str(uuid.uuid4())

    # Build tenant info (in production, would fetch from database)
    tenant = TenantInfo(
        id=request.tenant_id,
        name="SkyWay Airlines",  # Would come from tenant lookup
        company_type="airline",
        support_email="support@skyway.com",
        support_phone="1-800-SKY-WAYS",
    )

    # Build customer info
    customer = None
    customer_id = None
    customer_name = None
    if request.customer:
        customer = CustomerInfo(
            id=request.customer.id,
            name=request.customer.name,
            email=request.customer.email,
            phone=request.customer.phone,
            loyalty_tier=request.customer.loyalty_tier,
            loyalty_number=request.customer.loyalty_number,
            preferences=request.customer.preferences,
            is_vip=request.customer.is_vip,
        )
        customer_name = request.customer.name

        # Try to find or create customer in database
        if request.customer.email:
            result = await session.execute(
                select(Customer).where(
                    Customer.tenant_id == uuid.UUID(request.tenant_id),
                    Customer.email == request.customer.email
                )
            )
            db_customer = result.scalar_one_or_none()
            if db_customer:
                customer_id = db_customer.id
            else:
                # Create new customer
                name_parts = (request.customer.name or "").split(" ", 1)
                first_name = name_parts[0] if name_parts else None
                last_name = name_parts[1] if len(name_parts) > 1 else None

                db_customer = Customer(
                    tenant_id=uuid.UUID(request.tenant_id),
                    email=request.customer.email,
                    first_name=first_name,
                    last_name=last_name,
                    phone=request.customer.phone,
                    loyalty_tier=request.customer.loyalty_tier,
                    loyalty_id=request.customer.loyalty_number,
                )
                session.add(db_customer)
                await session.flush()
                customer_id = db_customer.id

    # Start conversation with orchestrator
    orchestrator = get_orchestrator()
    state = await orchestrator.start_conversation(
        conversation_id=conversation_id,
        tenant=tenant,
        customer=customer,
        initial_message=request.initial_message,
        channel=request.channel,
    )

    # Update booking if provided
    if request.booking_pnr:
        orchestrator.update_booking(conversation_id, request.booking_pnr)

    # Create conversation in database
    db_conversation = Conversation(
        id=uuid.UUID(conversation_id),
        tenant_id=uuid.UUID(request.tenant_id),
        customer_id=customer_id,
        channel=Channel(request.channel),
        status=ConversationStatus.ACTIVE,
        current_agent=DBAgentType(state.current_agent.value),
        started_at=datetime.utcnow(),
        conversation_metadata={
            "customer_name": customer_name,
            "booking_pnr": request.booking_pnr,
            "agent_switches": [],
            "frustration_history": [],
        },
    )
    session.add(db_conversation)
    await session.commit()

    logger.info(
        f"Started conversation {conversation_id} with agent {state.current_agent.value}"
    )

    return ConversationResponse(
        conversation_id=conversation_id,
        current_agent=state.current_agent.value,
        created_at=datetime.utcnow(),
    )


@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    tenant_id: str,
    status_filter: str | None = None,
    skip: int = 0,
    limit: int = 50,
    session: AsyncSession = Depends(get_db),
) -> ConversationListResponse:
    """
    List all conversations for a tenant.

    Returns conversations ordered by most recent first.
    """
    # Build query
    query = select(Conversation).where(
        Conversation.tenant_id == uuid.UUID(tenant_id)
    )

    if status_filter:
        query = query.where(Conversation.status == ConversationStatus(status_filter))

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Get conversations with message count
    query = query.options(selectinload(Conversation.messages))
    query = query.order_by(desc(Conversation.started_at))
    query = query.offset(skip).limit(limit)

    result = await session.execute(query)
    conversations = result.scalars().all()

    def _get_enum_value(val):
        """Extract value from enum or return string as-is."""
        if val is None:
            return None
        return val.value if hasattr(val, 'value') else str(val)

    items = []
    for conv in conversations:
        # Get last message preview
        last_message = None
        if conv.messages:
            sorted_messages = sorted(conv.messages, key=lambda m: m.created_at, reverse=True)
            if sorted_messages:
                last_message = sorted_messages[0].content[:100]

        items.append(ConversationListItem(
            id=str(conv.id),
            status=_get_enum_value(conv.status) or "active",
            channel=_get_enum_value(conv.channel) or "chat",
            current_agent=_get_enum_value(conv.current_agent),
            started_at=conv.started_at,
            ended_at=conv.ended_at,
            message_count=len(conv.messages),
            last_message_preview=last_message,
            customer_name=conv.conversation_metadata.get("customer_name") if conv.conversation_metadata else None,
        ))

    return ConversationListResponse(conversations=items, total=total)


# =============================================================================
# Customer Thread Endpoints (Grouped by Customer)
# NOTE: These routes MUST be defined BEFORE /{conversation_id} routes
# to prevent "threads" from being matched as a conversation_id
# =============================================================================


@router.get("/threads", response_model=CustomerThreadListResponse)
async def list_customer_threads(
    tenant_id: str,
    skip: int = 0,
    limit: int = 50,
    session: AsyncSession = Depends(get_db),
) -> CustomerThreadListResponse:
    """
    List all customer threads (conversations grouped by customer).

    Returns customers with their conversation history, ordered by most recent interaction.
    """
    def _get_enum_value(val):
        if val is None:
            return None
        return val.value if hasattr(val, 'value') else str(val)

    # Get all customers with conversations for this tenant
    customer_query = (
        select(Customer)
        .where(Customer.tenant_id == uuid.UUID(tenant_id))
        .order_by(desc(Customer.updated_at))
        .offset(skip)
        .limit(limit)
    )

    result = await session.execute(customer_query)
    customers = result.scalars().all()

    # Get total count
    count_query = select(func.count()).select_from(
        select(Customer.id).where(Customer.tenant_id == uuid.UUID(tenant_id)).subquery()
    )
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    threads = []
    for customer in customers:
        # Get conversations for this customer
        conv_query = (
            select(Conversation)
            .where(
                Conversation.tenant_id == uuid.UUID(tenant_id),
                Conversation.customer_id == customer.id,
            )
            .options(selectinload(Conversation.messages))
            .order_by(desc(Conversation.started_at))
        )
        conv_result = await session.execute(conv_query)
        conversations = conv_result.scalars().all()

        if not conversations:
            continue  # Skip customers with no conversations

        # Build conversation items
        conv_items = []
        total_messages = 0
        last_interaction = None

        for conv in conversations:
            msg_count = len(conv.messages)
            total_messages += msg_count

            # Track last interaction
            if conv.started_at:
                if last_interaction is None or conv.started_at > last_interaction:
                    last_interaction = conv.started_at

            conv_items.append(CustomerConversationItem(
                id=str(conv.id),
                channel=_get_enum_value(conv.channel) or "chat",
                status=_get_enum_value(conv.status) or "active",
                started_at=conv.started_at,
                ended_at=conv.ended_at,
                message_count=msg_count,
                summary=conv.resolution_summary,
                current_agent=_get_enum_value(conv.current_agent),
            ))

        customer_name = f"{customer.first_name or ''} {customer.last_name or ''}".strip()

        threads.append(CustomerThreadItem(
            customer_id=str(customer.id),
            customer_name=customer_name or None,
            customer_email=customer.email,
            customer_phone=customer.phone,
            loyalty_tier=customer.loyalty_tier,
            is_vip=customer.loyalty_tier in ["platinum", "diamond"] if customer.loyalty_tier else False,
            conversation_count=len(conv_items),
            total_message_count=total_messages,
            last_interaction=last_interaction,
            conversations=conv_items,
        ))

    # Sort by last interaction (most recent first)
    threads.sort(key=lambda t: t.last_interaction or datetime.min, reverse=True)

    return CustomerThreadListResponse(threads=threads, total=total)


@router.get("/threads/{customer_id}", response_model=CustomerThreadHistoryResponse)
async def get_customer_thread_history(
    customer_id: str,
    session: AsyncSession = Depends(get_db),
) -> CustomerThreadHistoryResponse:
    """
    Get full conversation history for a customer.

    Returns all messages from all conversations for this customer,
    sorted chronologically.
    """
    def _get_enum_value(val):
        if val is None:
            return None
        return val.value if hasattr(val, 'value') else str(val)

    # Get customer
    customer_result = await session.execute(
        select(Customer).where(Customer.id == uuid.UUID(customer_id))
    )
    customer = customer_result.scalar_one_or_none()

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer {customer_id} not found",
        )

    # Get all conversations for this customer
    conv_query = (
        select(Conversation)
        .where(Conversation.customer_id == uuid.UUID(customer_id))
        .options(selectinload(Conversation.messages))
        .order_by(desc(Conversation.started_at))
    )
    conv_result = await session.execute(conv_query)
    conversations = conv_result.scalars().all()

    # Build customer details
    customer_name = f"{customer.first_name or ''} {customer.last_name or ''}".strip()
    customer_details = CustomerDetails(
        id=str(customer.id),
        name=customer_name or None,
        email=customer.email,
        phone=customer.phone,
        loyalty_tier=customer.loyalty_tier,
        loyalty_number=customer.loyalty_id,
        is_vip=customer.loyalty_tier in ["platinum", "diamond"] if customer.loyalty_tier else False,
    )

    # Build conversation list and collect all messages
    conv_list = []
    all_messages = []

    for conv in conversations:
        conv_list.append(ConversationListItem(
            id=str(conv.id),
            status=_get_enum_value(conv.status) or "active",
            channel=_get_enum_value(conv.channel) or "chat",
            current_agent=_get_enum_value(conv.current_agent),
            started_at=conv.started_at,
            ended_at=conv.ended_at,
            message_count=len(conv.messages),
            last_message_preview=None,
            customer_name=customer_name,
        ))

        # Add messages with conversation context
        for msg in conv.messages:
            all_messages.append((msg.created_at, MessageHistoryItem(
                id=str(msg.id),
                role=_get_enum_value(msg.role) or "agent",
                content=msg.content,
                agent_type=_get_enum_value(msg.agent_type),
                created_at=msg.created_at,
                tools_called=msg.tools_called,
                frustration_score=msg.frustration_score,
            )))

    # Sort all messages chronologically
    all_messages.sort(key=lambda x: x[0])
    messages = [msg for _, msg in all_messages]

    return CustomerThreadHistoryResponse(
        customer_id=customer_id,
        customer=customer_details,
        conversations=conv_list,
        messages=messages,
        total_conversations=len(conv_list),
        total_messages=len(messages),
    )


# =============================================================================
# Conversation Detail Endpoints (with {conversation_id} parameter)
# NOTE: These routes MUST come AFTER /threads routes
# =============================================================================


@router.get("/{conversation_id}/history", response_model=ConversationHistoryResponse)
async def get_conversation_history(
    conversation_id: str,
    session: AsyncSession = Depends(get_db),
) -> ConversationHistoryResponse:
    """
    Get full conversation history with all messages.
    """
    from app.schemas.conversation import CustomerDetails

    result = await session.execute(
        select(Conversation)
        .where(Conversation.id == uuid.UUID(conversation_id))
        .options(selectinload(Conversation.messages))
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found",
        )

    def _get_enum_value(val):
        """Extract value from enum or return string as-is."""
        if val is None:
            return None
        return val.value if hasattr(val, 'value') else str(val)

    # Fetch customer details if available
    customer_details = None
    if conversation.customer_id:
        customer_result = await session.execute(
            select(Customer).where(Customer.id == conversation.customer_id)
        )
        customer = customer_result.scalar_one_or_none()
        if customer:
            customer_name = f"{customer.first_name or ''} {customer.last_name or ''}".strip()
            customer_details = CustomerDetails(
                id=str(customer.id),
                name=customer_name or None,
                email=customer.email,
                phone=customer.phone,
                loyalty_tier=customer.loyalty_tier,
                loyalty_number=customer.loyalty_id,
                is_vip=customer.loyalty_tier in ["platinum", "diamond"] if customer.loyalty_tier else False,
            )

    # Sort messages by created_at
    sorted_messages = sorted(conversation.messages, key=lambda m: m.created_at)

    messages = [
        MessageHistoryItem(
            id=str(msg.id),
            role=_get_enum_value(msg.role) or "agent",
            content=msg.content,
            agent_type=_get_enum_value(msg.agent_type),
            created_at=msg.created_at,
            tools_called=msg.tools_called,
            frustration_score=msg.frustration_score,
        )
        for msg in sorted_messages
    ]

    metadata = conversation.conversation_metadata or {}

    return ConversationHistoryResponse(
        conversation_id=str(conversation.id),
        status=_get_enum_value(conversation.status) or "active",
        channel=_get_enum_value(conversation.channel) or "chat",
        current_agent=_get_enum_value(conversation.current_agent),
        started_at=conversation.started_at,
        ended_at=conversation.ended_at,
        customer_name=metadata.get("customer_name"),
        customer=customer_details,
        booking_pnr=metadata.get("booking_pnr"),
        messages=messages,
        metadata=metadata,
    )


@router.post("/{conversation_id}/messages", response_model=MessageResponse)
async def send_message(
    conversation_id: str,
    request: MessageCreate,
    session: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """
    Send a message in a conversation.

    Processes the message through the current agent and returns the response.
    May trigger agent handoffs based on content and sentiment.
    """
    orchestrator = get_orchestrator()

    # Verify conversation exists in orchestrator
    state = orchestrator.get_conversation_state(conversation_id)
    if state is None:
        # Try to load from database
        result = await session.execute(
            select(Conversation).where(Conversation.id == uuid.UUID(conversation_id))
        )
        db_conv = result.scalar_one_or_none()
        if db_conv is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation {conversation_id} not found",
            )
        # Re-initialize conversation in orchestrator
        tenant = TenantInfo(
            id=str(db_conv.tenant_id),
            name="SkyWay Airlines",
            company_type="airline",
            support_email="support@skyway.com",
            support_phone="1-800-SKY-WAYS",
        )
        customer_name = db_conv.conversation_metadata.get("customer_name") if db_conv.conversation_metadata else None
        customer = CustomerInfo(name=customer_name) if customer_name else None

        # Extract channel value (handle both enum and string)
        channel_val = db_conv.channel
        if channel_val and hasattr(channel_val, 'value'):
            channel_val = channel_val.value
        state = await orchestrator.start_conversation(
            conversation_id=conversation_id,
            tenant=tenant,
            customer=customer,
            channel=channel_val or "chat",
        )

    # Get database conversation
    result = await session.execute(
        select(Conversation).where(Conversation.id == uuid.UUID(conversation_id))
    )
    db_conv = result.scalar_one_or_none()

    try:
        # Save customer message to database
        customer_message = Message(
            conversation_id=uuid.UUID(conversation_id),
            role=MessageRole.CUSTOMER,
            content=request.content,
            channel=db_conv.channel if db_conv else Channel.CHAT,
        )
        session.add(customer_message)

        # Process message through orchestrator
        response = await orchestrator.process_message(
            conversation_id=conversation_id,
            message=request.content,
        )

        # Save agent response to database
        agent_message = Message(
            conversation_id=uuid.UUID(conversation_id),
            role=MessageRole.AGENT,
            content=response.content,
            channel=db_conv.channel if db_conv else Channel.CHAT,
            agent_type=DBAgentType(response.agent_type.value),
            tools_called=[
                {"tool": tc["tool"], "arguments": tc["arguments"], "result": tc["result"]}
                for tc in response.tool_calls
            ] if response.tool_calls else None,
            frustration_score=response.detected_frustration,
            input_tokens=response.total_input_tokens,
            output_tokens=response.total_output_tokens,
        )
        session.add(agent_message)

        # Update conversation metadata
        if db_conv:
            db_conv.current_agent = DBAgentType(response.agent_type.value)
            if response.handoff_to:
                metadata = dict(db_conv.conversation_metadata) if db_conv.conversation_metadata else {}
                switches = metadata.get("agent_switches", [])
                switches.append({
                    "from": state.current_agent.value,
                    "to": response.handoff_to.value,
                    "reason": "handoff",
                })
                metadata["agent_switches"] = switches
                db_conv.conversation_metadata = metadata

            metadata = dict(db_conv.conversation_metadata) if db_conv.conversation_metadata else {}
            frustration_history = metadata.get("frustration_history", [])
            frustration_history.append(response.detected_frustration)
            metadata["frustration_history"] = frustration_history
            db_conv.conversation_metadata = metadata

        await session.commit()

        logger.info(
            f"Processed message in {conversation_id}: "
            f"agent={response.agent_type.value}, "
            f"handoff={response.handoff_to}, "
            f"escalated={response.escalate_to_human}"
        )

        return MessageResponse(
            content=response.content,
            agent_type=response.agent_type.value,
            tool_calls=[
                ToolCallInfo(
                    tool=tc["tool"],
                    arguments=tc["arguments"],
                    result=tc["result"],
                )
                for tc in response.tool_calls
            ],
            handoff_to=response.handoff_to.value if response.handoff_to else None,
            escalated_to_human=response.escalate_to_human,
            escalation_ticket_id=response.escalation_ticket_id,
            frustration_detected=response.detected_frustration,
            processing_time_ms=response.processing_time_ms,
            tokens_used={
                "input": response.total_input_tokens,
                "output": response.total_output_tokens,
            },
        )

    except Exception as e:
        logger.exception(f"Error processing message in {conversation_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process message: {str(e)}",
        )


@router.get("/{conversation_id}", response_model=ConversationStateResponse)
async def get_conversation(
    conversation_id: str,
    session: AsyncSession = Depends(get_db),
) -> ConversationStateResponse:
    """
    Get the current state of a conversation.

    Returns the conversation state including current agent, message count,
    frustration level, and agent switch history.
    """
    orchestrator = get_orchestrator()

    state = orchestrator.get_conversation_state(conversation_id)
    if state is None:
        # Try database
        result = await session.execute(
            select(Conversation)
            .where(Conversation.id == uuid.UUID(conversation_id))
            .options(selectinload(Conversation.messages))
        )
        db_conv = result.scalar_one_or_none()
        if db_conv is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Conversation {conversation_id} not found",
            )

        def _get_enum_value(val):
            """Extract value from enum or return string as-is."""
            if val is None:
                return None
            return val.value if hasattr(val, 'value') else str(val)

        metadata = db_conv.conversation_metadata or {}
        frustration_history = metadata.get("frustration_history", [])
        current_frustration = frustration_history[-1] if frustration_history else 0.0

        return ConversationStateResponse(
            conversation_id=conversation_id,
            current_agent=_get_enum_value(db_conv.current_agent) or "main_support",
            message_count=len(db_conv.messages),
            frustration_level=current_frustration,
            frustration_trend="stable",
            agent_switches=metadata.get("agent_switches", []),
            booking_pnr=metadata.get("booking_pnr"),
        )

    return ConversationStateResponse(
        conversation_id=conversation_id,
        current_agent=state.current_agent.value,
        message_count=len(state.messages),
        frustration_level=state.current_frustration,
        frustration_trend=state.frustration_trend,
        agent_switches=state.agent_switches,
        booking_pnr=state.booking_pnr,
    )


@router.post("/{conversation_id}/end", status_code=status.HTTP_200_OK)
async def end_conversation(
    conversation_id: str,
    request: ConversationEndRequest | None = None,
    session: AsyncSession = Depends(get_db),
    background_tasks: BackgroundTasks = None,
) -> dict:
    """
    End a conversation.

    Cleans up conversation state. Optionally accepts resolution summary
    and customer feedback.
    """
    orchestrator = get_orchestrator()

    # Get from database
    result = await session.execute(
        select(Conversation)
        .where(Conversation.id == uuid.UUID(conversation_id))
        .options(selectinload(Conversation.messages))
    )
    db_conv = result.scalar_one_or_none()

    if db_conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found",
        )

    message_count = len(db_conv.messages)
    metadata = db_conv.conversation_metadata or {}
    agent_switches = len(metadata.get("agent_switches", []))

    # Update database
    db_conv.status = ConversationStatus.RESOLVED
    db_conv.ended_at = datetime.utcnow()
    if request:
        db_conv.resolution_summary = request.resolution_summary
        db_conv.satisfaction_score = request.satisfaction_score
        db_conv.feedback_text = request.feedback_text

    await session.commit()

    # Clean up orchestrator state
    orchestrator.end_conversation(conversation_id)

    logger.info(
        f"Ended conversation {conversation_id}: "
        f"{message_count} messages, {agent_switches} agent switches"
    )

    # Trigger analytics extraction in background
    # Note: We need a new session for background tasks
    async def extract_analytics_background(conv_id: uuid.UUID):
        """Extract analytics for the conversation in the background."""
        try:
            from app.core.database import async_session_maker
            async with async_session_maker() as bg_session:
                service = get_analytics_extraction_service()
                await service.extract_analytics(conv_id, bg_session)
                logger.info(f"Analytics extracted for conversation {conv_id}")
        except Exception as e:
            logger.error(f"Failed to extract analytics for conversation {conv_id}: {e}")

    if background_tasks and message_count >= 2:  # Only extract if there are meaningful messages
        import asyncio
        # Schedule the extraction
        asyncio.create_task(extract_analytics_background(uuid.UUID(conversation_id)))

    return {
        "status": "ended",
        "conversation_id": conversation_id,
        "messages_exchanged": message_count,
        "agent_switches": agent_switches,
    }


@router.patch("/{conversation_id}/customer")
async def update_customer(
    conversation_id: str,
    customer: dict,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """
    Update customer information for a conversation.

    Called when customer is identified mid-conversation
    (e.g., after providing booking reference).
    """
    orchestrator = get_orchestrator()

    state = orchestrator.get_conversation_state(conversation_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found",
        )

    customer_info = CustomerInfo(
        id=customer.get("id"),
        name=customer.get("name"),
        email=customer.get("email"),
        phone=customer.get("phone"),
        loyalty_tier=customer.get("loyalty_tier"),
        loyalty_number=customer.get("loyalty_number"),
        preferences=customer.get("preferences", {}),
        is_vip=customer.get("is_vip", False),
    )

    orchestrator.update_customer(conversation_id, customer_info)

    return {
        "status": "updated",
        "conversation_id": conversation_id,
        "customer_id": customer_info.id,
    }


@router.patch("/{conversation_id}/booking")
async def update_booking(
    conversation_id: str,
    booking: dict,
) -> dict:
    """
    Update the current booking context for a conversation.

    Called when a booking is identified during the conversation.
    """
    orchestrator = get_orchestrator()

    state = orchestrator.get_conversation_state(conversation_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found",
        )

    booking_pnr = booking.get("pnr")
    if booking_pnr:
        orchestrator.update_booking(conversation_id, booking_pnr)

    return {
        "status": "updated",
        "conversation_id": conversation_id,
        "booking_pnr": booking_pnr,
    }


@router.delete("/{conversation_id}", status_code=status.HTTP_200_OK)
async def delete_conversation(
    conversation_id: str,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """
    Delete a conversation and all its messages.

    This performs a hard delete. Analytics/tracking data is preserved
    in a summary before deletion for reporting purposes.
    """
    from app.models.message import Message

    # Get conversation with messages for tracking
    result = await session.execute(
        select(Conversation)
        .where(Conversation.id == uuid.UUID(conversation_id))
        .options(selectinload(Conversation.messages))
    )
    db_conv = result.scalar_one_or_none()

    if db_conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found",
        )

    # Capture analytics before deletion
    message_count = len(db_conv.messages)
    metadata = db_conv.conversation_metadata or {}
    agent_switches = len(metadata.get("agent_switches", []))
    customer_name = metadata.get("customer_name")
    channel = db_conv.channel.value if hasattr(db_conv.channel, 'value') else str(db_conv.channel) if db_conv.channel else "chat"

    logger.info(
        f"Deleting conversation {conversation_id}: "
        f"customer={customer_name}, messages={message_count}, "
        f"channel={channel}, switches={agent_switches}"
    )

    # Delete messages first (foreign key constraint)
    await session.execute(
        Message.__table__.delete().where(Message.conversation_id == uuid.UUID(conversation_id))
    )

    # Delete conversation
    await session.delete(db_conv)
    await session.commit()

    # Clean up orchestrator state if exists
    orchestrator = get_orchestrator()
    orchestrator.end_conversation(conversation_id)

    return {
        "status": "deleted",
        "conversation_id": conversation_id,
        "deleted_messages": message_count,
        "analytics": {
            "customer_name": customer_name,
            "channel": channel,
            "message_count": message_count,
            "agent_switches": agent_switches,
        },
    }


@router.put("/{conversation_id}/customer")
async def update_conversation_customer(
    conversation_id: str,
    customer_update: dict,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """
    Update customer details for an existing conversation.

    Allows updating name, email, phone, loyalty tier after conversation started.
    Updates both the customer record and conversation metadata.
    """
    # Get conversation
    result = await session.execute(
        select(Conversation).where(Conversation.id == uuid.UUID(conversation_id))
    )
    db_conv = result.scalar_one_or_none()

    if db_conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found",
        )

    # Update customer record if exists
    if db_conv.customer_id:
        customer_result = await session.execute(
            select(Customer).where(Customer.id == db_conv.customer_id)
        )
        customer = customer_result.scalar_one_or_none()

        if customer:
            if "name" in customer_update:
                name_parts = customer_update["name"].split(" ", 1)
                customer.first_name = name_parts[0] if name_parts else None
                customer.last_name = name_parts[1] if len(name_parts) > 1 else None
            if "email" in customer_update:
                customer.email = customer_update["email"]
            if "phone" in customer_update:
                customer.phone = customer_update["phone"]
            if "loyalty_tier" in customer_update:
                customer.loyalty_tier = customer_update["loyalty_tier"]

    # Update conversation metadata
    metadata = dict(db_conv.conversation_metadata) if db_conv.conversation_metadata else {}

    if "name" in customer_update:
        metadata["customer_name"] = customer_update["name"]
    if "booking_pnr" in customer_update:
        metadata["booking_pnr"] = customer_update["booking_pnr"]

    db_conv.conversation_metadata = metadata

    await session.commit()

    # Update orchestrator state
    orchestrator = get_orchestrator()
    state = orchestrator.get_conversation_state(conversation_id)
    if state:
        customer_info = CustomerInfo(
            name=customer_update.get("name"),
            email=customer_update.get("email"),
            phone=customer_update.get("phone"),
            loyalty_tier=customer_update.get("loyalty_tier"),
            is_vip=customer_update.get("loyalty_tier") in ["platinum", "diamond"],
        )
        orchestrator.update_customer(conversation_id, customer_info)

        if "booking_pnr" in customer_update:
            orchestrator.update_booking(conversation_id, customer_update["booking_pnr"])

    logger.info(
        f"Updated customer for conversation {conversation_id}: {customer_update}"
    )

    return {
        "status": "updated",
        "conversation_id": conversation_id,
        "customer": customer_update,
    }
