# Ticket System

## Overview

The ticket system manages human escalations, tracking cases from creation to resolution. It provides context handoff, priority queuing, and integration with the agent dashboard.

---

## Ticket Data Model

```python
@dataclass
class EscalationTicket:
    """
    A ticket for human agent review.
    """
    # Identifiers
    id: UUID
    ticket_number: str              # Human-readable (TKT-001234)
    tenant_id: UUID

    # Source
    conversation_id: UUID
    customer_id: Optional[UUID]
    booking_id: Optional[UUID]

    # Classification
    category: TicketCategory
    priority: TicketPriority
    urgency: str                    # 'immediate', 'high', 'medium', 'low'

    # Content
    reason: str                     # Why escalated
    ai_summary: str                 # AI-generated summary
    suggested_resolution: Optional[str]

    # Status
    status: TicketStatus
    created_at: datetime
    updated_at: datetime

    # Assignment
    assigned_to: Optional[UUID]     # Human agent user ID
    assigned_at: Optional[datetime]

    # Resolution
    resolved_at: Optional[datetime]
    resolution_notes: Optional[str]
    resolution_type: Optional[str]  # 'resolved', 'refund_issued', 'no_action'

    # Metrics
    first_response_at: Optional[datetime]
    sla_deadline: datetime


class TicketCategory(Enum):
    COMPLAINT = "complaint"
    COMPENSATION = "compensation"
    REFUND = "refund"
    BOOKING_ISSUE = "booking_issue"
    BAGGAGE = "baggage"
    VIP_REQUEST = "vip_request"
    SAFETY = "safety"
    LEGAL = "legal"
    OTHER = "other"


class TicketPriority(Enum):
    LOW = "low"                     # Can wait 24+ hours
    MEDIUM = "medium"               # Should handle within 4 hours
    HIGH = "high"                   # Handle within 1 hour
    URGENT = "urgent"               # Immediate attention


class TicketStatus(Enum):
    OPEN = "open"                   # New, unassigned
    ASSIGNED = "assigned"           # Assigned to agent
    IN_PROGRESS = "in_progress"     # Agent working on it
    PENDING_CUSTOMER = "pending_customer"  # Waiting for customer
    RESOLVED = "resolved"           # Completed
    CLOSED = "closed"               # Closed without resolution
```

---

## Ticket Creation

### From Escalation Detection

```python
class TicketService:
    """
    Manages escalation tickets.
    """

    def __init__(self, db: Database, notification: NotificationService):
        self.db = db
        self.notification = notification

    async def create_from_escalation(
        self,
        conversation: Conversation,
        decision: EscalationDecision,
        customer: Optional[Customer] = None,
        booking: Optional[Booking] = None
    ) -> EscalationTicket:
        """Create ticket from escalation decision."""

        # Generate AI summary
        summary = await self._generate_summary(conversation)

        # Suggest resolution
        suggestion = await self._suggest_resolution(
            conversation, decision, customer, booking
        )

        # Determine category
        category = self._categorize(decision, conversation)

        # Calculate SLA
        sla = self._calculate_sla(decision.urgency, category)

        ticket = EscalationTicket(
            id=uuid4(),
            ticket_number=await self._generate_ticket_number(conversation.tenant_id),
            tenant_id=conversation.tenant_id,
            conversation_id=conversation.id,
            customer_id=customer.id if customer else None,
            booking_id=booking.id if booking else None,
            category=category,
            priority=self._map_priority(decision.urgency),
            urgency=decision.urgency,
            reason=decision.reason,
            ai_summary=summary,
            suggested_resolution=suggestion,
            status=TicketStatus.OPEN,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            sla_deadline=sla
        )

        await self.db.insert(ticket)

        # Notify appropriate channels
        await self._notify_creation(ticket)

        return ticket

    async def _generate_summary(
        self,
        conversation: Conversation
    ) -> str:
        """Generate AI summary of conversation for human agent."""

        messages = await self.db.query(Message).filter(
            Message.conversation_id == conversation.id
        ).order_by(Message.created_at).all()

        transcript = "\n".join([
            f"{m.role}: {m.content}" for m in messages
        ])

        prompt = f"""Summarize this customer support conversation for a human agent.
Focus on:
1. What the customer's issue is
2. What the AI agent tried to do
3. Why it's being escalated
4. Any relevant booking/flight details mentioned

Keep it concise (2-3 paragraphs).

Conversation:
{transcript}

Summary:"""

        response = await self.llm.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}]
        )

        return response.choices[0].message.content

    async def _suggest_resolution(
        self,
        conversation: Conversation,
        decision: EscalationDecision,
        customer: Optional[Customer],
        booking: Optional[Booking]
    ) -> Optional[str]:
        """Suggest resolution for human agent."""

        # Use LLM to suggest resolution based on context
        context = {
            "reason": decision.reason,
            "customer_tier": customer.loyalty_tier if customer else None,
            "booking_value": float(booking.total_price) if booking else None
        }

        prompt = f"""Based on this escalation context, suggest a resolution:
Context: {json.dumps(context)}

Suggest a brief, actionable resolution for the human agent."""

        response = await self.llm.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}]
        )

        return response.choices[0].message.content

    def _calculate_sla(
        self,
        urgency: str,
        category: TicketCategory
    ) -> datetime:
        """Calculate SLA deadline based on urgency and category."""

        now = datetime.utcnow()

        # Base SLA hours
        sla_hours = {
            "immediate": 0.5,   # 30 minutes
            "high": 1,          # 1 hour
            "medium": 4,        # 4 hours
            "low": 24           # 24 hours
        }

        # Category modifiers (safety/legal get faster SLA)
        if category in [TicketCategory.SAFETY, TicketCategory.LEGAL]:
            hours = min(sla_hours.get(urgency, 24), 1)
        else:
            hours = sla_hours.get(urgency, 24)

        return now + timedelta(hours=hours)
```

---

## Context Handoff

### What Gets Transferred to Human

```python
@dataclass
class TicketContext:
    """
    Full context package for human agent.
    """
    # The ticket itself
    ticket: EscalationTicket

    # AI-generated summary
    summary: str

    # Full conversation transcript
    transcript: List[TranscriptMessage]

    # Customer profile
    customer: Optional[CustomerContext]

    # Booking details
    booking: Optional[BookingContext]

    # AI agent's assessment
    ai_assessment: AIAssessment

    # Suggested response
    suggested_response: Optional[str]


@dataclass
class TranscriptMessage:
    role: str                       # customer, agent, system
    content: str
    timestamp: datetime
    agent_type: Optional[str]       # main_support, complaints, etc.
    tools_called: Optional[List[str]]
    sentiment_score: Optional[float]


@dataclass
class CustomerContext:
    name: str
    email: Optional[str]
    phone: Optional[str]
    loyalty_tier: Optional[str]
    lifetime_value: float
    previous_escalations: int
    preferences: Dict[str, Any]
    past_issues: List[str]


@dataclass
class AIAssessment:
    detected_intent: str
    confidence: float
    sentiment_summary: str
    escalation_score: int
    key_entities: Dict[str, str]    # flight numbers, dates, etc.
    tools_used: List[str]
    tool_outcomes: Dict[str, str]   # tool -> success/failure reason


async def build_ticket_context(ticket: EscalationTicket) -> TicketContext:
    """Build complete context package for human agent."""

    conversation = await get_conversation(ticket.conversation_id)
    messages = await get_messages(ticket.conversation_id)
    customer = await get_customer(ticket.customer_id) if ticket.customer_id else None
    booking = await get_booking(ticket.booking_id) if ticket.booking_id else None

    # Build transcript
    transcript = [
        TranscriptMessage(
            role=m.role,
            content=m.content,
            timestamp=m.created_at,
            agent_type=m.agent_type,
            tools_called=m.tools_called,
            sentiment_score=m.sentiment_score
        )
        for m in messages
    ]

    # Build AI assessment
    assessment = AIAssessment(
        detected_intent=conversation.detected_intent or "unknown",
        confidence=conversation.intent_confidence or 0,
        sentiment_summary=_summarize_sentiment(messages),
        escalation_score=conversation.escalation_score or 0,
        key_entities=_extract_entities(messages),
        tools_used=[t for m in messages for t in (m.tools_called or [])],
        tool_outcomes=_summarize_tool_outcomes(messages)
    )

    # Generate suggested response
    suggested = await _generate_suggested_response(
        ticket, conversation, customer, booking
    )

    return TicketContext(
        ticket=ticket,
        summary=ticket.ai_summary,
        transcript=transcript,
        customer=CustomerContext(**customer.dict()) if customer else None,
        booking=BookingContext(**booking.dict()) if booking else None,
        ai_assessment=assessment,
        suggested_response=suggested
    )
```

---

## Ticket Queue Management

### Queue Operations

```python
class TicketQueue:
    """
    Manages the escalation ticket queue.
    """

    async def get_queue(
        self,
        tenant_id: UUID,
        filters: Optional[TicketFilters] = None
    ) -> List[TicketQueueItem]:
        """Get tickets in queue with priority ordering."""

        query = select(EscalationTicket).where(
            EscalationTicket.tenant_id == tenant_id,
            EscalationTicket.status.in_([
                TicketStatus.OPEN,
                TicketStatus.ASSIGNED,
                TicketStatus.IN_PROGRESS
            ])
        )

        # Apply filters
        if filters:
            if filters.category:
                query = query.where(EscalationTicket.category == filters.category)
            if filters.priority:
                query = query.where(EscalationTicket.priority == filters.priority)
            if filters.assigned_to:
                query = query.where(EscalationTicket.assigned_to == filters.assigned_to)

        # Priority ordering
        query = query.order_by(
            case(
                (EscalationTicket.priority == TicketPriority.URGENT, 1),
                (EscalationTicket.priority == TicketPriority.HIGH, 2),
                (EscalationTicket.priority == TicketPriority.MEDIUM, 3),
                (EscalationTicket.priority == TicketPriority.LOW, 4)
            ),
            EscalationTicket.created_at.asc()
        )

        tickets = await self.db.execute(query)

        return [
            TicketQueueItem(
                ticket=t,
                wait_time=self._calculate_wait_time(t),
                sla_remaining=self._calculate_sla_remaining(t),
                is_overdue=datetime.utcnow() > t.sla_deadline
            )
            for t in tickets.scalars()
        ]

    async def assign_ticket(
        self,
        ticket_id: UUID,
        agent_user_id: UUID
    ) -> EscalationTicket:
        """Assign ticket to human agent."""

        ticket = await self.db.get(EscalationTicket, ticket_id)
        if not ticket:
            raise TicketNotFoundError(ticket_id)

        ticket.assigned_to = agent_user_id
        ticket.assigned_at = datetime.utcnow()
        ticket.status = TicketStatus.ASSIGNED
        ticket.updated_at = datetime.utcnow()

        await self.db.commit()

        # Track first response if this is first assignment
        if not ticket.first_response_at:
            ticket.first_response_at = datetime.utcnow()

        return ticket

    async def update_status(
        self,
        ticket_id: UUID,
        new_status: TicketStatus,
        notes: Optional[str] = None
    ) -> EscalationTicket:
        """Update ticket status."""

        ticket = await self.db.get(EscalationTicket, ticket_id)

        ticket.status = new_status
        ticket.updated_at = datetime.utcnow()

        if new_status == TicketStatus.RESOLVED:
            ticket.resolved_at = datetime.utcnow()
            ticket.resolution_notes = notes

        await self.db.commit()
        return ticket
```

---

## Agent Interface API

### Endpoints

```python
@router.get("/tickets")
async def list_tickets(
    status: Optional[List[str]] = Query(None),
    priority: Optional[List[str]] = Query(None),
    category: Optional[str] = None,
    assigned_to_me: bool = False,
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(get_current_user),
    tenant_id: UUID = Depends(get_current_tenant)
) -> PaginatedResponse[TicketSummary]:
    """List tickets with filters."""
    pass


@router.get("/tickets/{ticket_id}")
async def get_ticket(
    ticket_id: UUID,
    current_user: User = Depends(get_current_user)
) -> TicketContext:
    """Get full ticket context for agent."""
    return await build_ticket_context(ticket_id)


@router.post("/tickets/{ticket_id}/assign")
async def assign_ticket(
    ticket_id: UUID,
    current_user: User = Depends(get_current_user)
) -> EscalationTicket:
    """Assign ticket to current user."""
    return await ticket_queue.assign_ticket(ticket_id, current_user.id)


@router.post("/tickets/{ticket_id}/respond")
async def respond_to_ticket(
    ticket_id: UUID,
    response: TicketResponse,
    current_user: User = Depends(get_current_user)
) -> EscalationTicket:
    """Send response to customer and update ticket."""

    ticket = await get_ticket(ticket_id)

    # Send response via original channel
    await send_response(
        conversation_id=ticket.conversation_id,
        content=response.message,
        from_agent=current_user.name
    )

    # Update ticket
    if response.resolve:
        ticket.status = TicketStatus.RESOLVED
        ticket.resolved_at = datetime.utcnow()
        ticket.resolution_notes = response.notes
        ticket.resolution_type = response.resolution_type

    await db.commit()
    return ticket


@router.post("/tickets/{ticket_id}/notes")
async def add_internal_note(
    ticket_id: UUID,
    note: InternalNote,
    current_user: User = Depends(get_current_user)
) -> TicketNote:
    """Add internal note to ticket (not visible to customer)."""
    pass
```

---

## SLA Monitoring

### SLA Alerts

```python
class SLAMonitor:
    """Monitors SLA compliance and sends alerts."""

    async def check_sla_violations(self):
        """Check for SLA violations and send alerts."""

        # Find tickets approaching SLA
        warning_threshold = datetime.utcnow() + timedelta(minutes=30)

        approaching_sla = await self.db.query(EscalationTicket).filter(
            EscalationTicket.status.in_([
                TicketStatus.OPEN,
                TicketStatus.ASSIGNED,
                TicketStatus.IN_PROGRESS
            ]),
            EscalationTicket.sla_deadline <= warning_threshold,
            EscalationTicket.sla_deadline > datetime.utcnow()
        ).all()

        for ticket in approaching_sla:
            await self._send_sla_warning(ticket)

        # Find overdue tickets
        overdue = await self.db.query(EscalationTicket).filter(
            EscalationTicket.status.in_([
                TicketStatus.OPEN,
                TicketStatus.ASSIGNED,
                TicketStatus.IN_PROGRESS
            ]),
            EscalationTicket.sla_deadline < datetime.utcnow()
        ).all()

        for ticket in overdue:
            await self._escalate_sla_breach(ticket)

    async def _send_sla_warning(self, ticket: EscalationTicket):
        """Send warning for approaching SLA."""

        await self.notification.send(
            channel="slack",  # or email
            message=f"SLA Warning: Ticket {ticket.ticket_number} "
                   f"due in {self._time_until_sla(ticket)}"
        )

    async def _escalate_sla_breach(self, ticket: EscalationTicket):
        """Handle SLA breach."""

        # Increase priority
        if ticket.priority != TicketPriority.URGENT:
            ticket.priority = TicketPriority.URGENT
            await self.db.commit()

        # Notify supervisors
        await self.notification.send(
            channel="email",
            recipients=await self._get_supervisors(ticket.tenant_id),
            subject=f"SLA Breach: {ticket.ticket_number}",
            body=f"Ticket {ticket.ticket_number} has breached SLA."
        )
```
