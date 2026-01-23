# Human Handoff

## Overview

The human handoff process manages the transition from AI agent to human agent, ensuring smooth context transfer and maintaining conversation continuity across channels.

---

## Handoff Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           HANDOFF PROCESS                                    │
│                                                                              │
│   ┌───────────────┐                                                         │
│   │  ESCALATION   │                                                         │
│   │  TRIGGERED    │                                                         │
│   └───────┬───────┘                                                         │
│           │                                                                  │
│           ▼                                                                  │
│   ┌───────────────┐                                                         │
│   │ NOTIFY        │  "Let me connect you with a specialist..."              │
│   │ CUSTOMER      │                                                         │
│   └───────┬───────┘                                                         │
│           │                                                                  │
│           ▼                                                                  │
│   ┌───────────────┐                                                         │
│   │ CREATE TICKET │  Build context, assign priority                         │
│   │ + CONTEXT     │                                                         │
│   └───────┬───────┘                                                         │
│           │                                                                  │
│           ├─────────────────┐                                               │
│           ▼                 ▼                                               │
│   ┌───────────────┐  ┌───────────────┐                                      │
│   │ VOICE:        │  │ CHAT/EMAIL:   │                                      │
│   │ Live transfer │  │ Queue for     │                                      │
│   │ or callback   │  │ async pickup  │                                      │
│   └───────┬───────┘  └───────┬───────┘                                      │
│           │                  │                                               │
│           └─────────┬────────┘                                               │
│                     ▼                                                        │
│           ┌───────────────┐                                                 │
│           │ HUMAN AGENT   │                                                 │
│           │ TAKES OVER    │                                                 │
│           └───────┬───────┘                                                 │
│                   │                                                          │
│                   ▼                                                          │
│           ┌───────────────┐                                                 │
│           │ CONVERSATION  │                                                 │
│           │ CONTINUES     │                                                 │
│           └───────────────┘                                                 │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Channel-Specific Handoffs

### Voice Handoff (VAPI)

For voice calls, VAPI handles the live transfer to human agents.

```python
class VoiceHandoff:
    """
    Manages voice call handoffs via VAPI.
    """

    async def initiate_handoff(
        self,
        call_id: str,
        conversation: Conversation,
        handoff_type: str  # 'live_transfer' or 'callback'
    ) -> HandoffResult:
        """Initiate voice handoff."""

        if handoff_type == "live_transfer":
            return await self._live_transfer(call_id, conversation)
        else:
            return await self._schedule_callback(conversation)

    async def _live_transfer(
        self,
        call_id: str,
        conversation: Conversation
    ) -> HandoffResult:
        """
        Transfer call to human agent in real-time.
        Uses VAPI's transfer functionality.
        """

        # Create ticket first
        ticket = await create_escalation_ticket(conversation)

        # Get available human agent phone
        agent_phone = await self._get_available_agent_phone(conversation.tenant_id)

        if not agent_phone:
            # No agents available - offer callback
            return await self._schedule_callback(conversation)

        # VAPI transfer (via their API or squad transfer)
        transfer_response = await self.vapi.transfer_call(
            call_id=call_id,
            destination_number=agent_phone,
            transfer_message="I'm connecting you with one of our specialists now."
        )

        # Record handoff
        await self._record_handoff(
            conversation=conversation,
            ticket=ticket,
            handoff_type="live_transfer",
            agent_phone=agent_phone
        )

        return HandoffResult(
            success=True,
            type="live_transfer",
            ticket_id=ticket.id,
            message="Transferring to human agent"
        )

    async def _schedule_callback(
        self,
        conversation: Conversation
    ) -> HandoffResult:
        """Schedule a callback from human agent."""

        ticket = await create_escalation_ticket(
            conversation,
            additional_data={"requires_callback": True}
        )

        # Get customer phone from conversation
        customer_phone = await self._get_customer_phone(conversation)

        # Create callback task
        callback = await create_callback(
            ticket_id=ticket.id,
            phone_number=customer_phone,
            priority=ticket.priority
        )

        return HandoffResult(
            success=True,
            type="callback",
            ticket_id=ticket.id,
            callback_id=callback.id,
            message="We'll call you back within 30 minutes"
        )
```

### Chat Handoff

```python
class ChatHandoff:
    """
    Manages chat conversation handoffs.
    """

    async def initiate_handoff(
        self,
        conversation: Conversation,
        session: WebSocketSession
    ) -> HandoffResult:
        """Initiate chat handoff to human."""

        # Create ticket
        ticket = await create_escalation_ticket(conversation)

        # Update conversation status
        conversation.status = "escalated"
        conversation.current_agent = "human_queue"
        await save_conversation(conversation)

        # Check if human agents are online
        humans_available = await self._check_human_availability(
            conversation.tenant_id
        )

        if humans_available:
            # Find and assign to available agent
            agent = await self._find_available_agent(conversation.tenant_id)
            if agent:
                await self._assign_to_agent(ticket, agent)
                wait_time = "You're next in line"
            else:
                position = await self._get_queue_position(ticket)
                wait_time = f"You're #{position} in queue"
        else:
            # Outside working hours
            wait_time = "We'll respond within 24 hours"

        # Send status update to customer
        await session.send_message({
            "type": "handoff_initiated",
            "message": "I've connected you with our support team.",
            "wait_time": wait_time,
            "ticket_number": ticket.ticket_number
        })

        return HandoffResult(
            success=True,
            type="queue",
            ticket_id=ticket.id,
            position=await self._get_queue_position(ticket)
        )
```

### Email Handoff

```python
class EmailHandoff:
    """
    Manages email conversation handoffs.
    """

    async def initiate_handoff(
        self,
        conversation: Conversation,
        original_email: Email
    ) -> HandoffResult:
        """Handle email escalation."""

        # Create ticket
        ticket = await create_escalation_ticket(conversation)

        # Send acknowledgment email
        await self.email_service.send(
            to=original_email.from_address,
            subject=f"Re: {original_email.subject}",
            body=self._build_acknowledgment(ticket)
        )

        return HandoffResult(
            success=True,
            type="email_queue",
            ticket_id=ticket.id
        )

    def _build_acknowledgment(self, ticket: EscalationTicket) -> str:
        return f"""Thank you for contacting us.

Your request has been escalated to our support team and will be handled personally.

Reference Number: {ticket.ticket_number}
Expected Response Time: Within 24 hours

We appreciate your patience.

Best regards,
SkyWay Airlines Support Team"""
```

---

## Human Agent Interface

### Taking Over a Conversation

```python
class HumanAgentSession:
    """
    Manages human agent's active session.
    """

    async def take_over(
        self,
        ticket_id: UUID,
        agent: User
    ) -> ConversationSession:
        """Human agent takes over conversation."""

        ticket = await get_ticket(ticket_id)
        conversation = await get_conversation(ticket.conversation_id)

        # Update ticket
        ticket.status = TicketStatus.IN_PROGRESS
        ticket.assigned_to = agent.id
        ticket.assigned_at = datetime.utcnow()
        await save_ticket(ticket)

        # Update conversation
        conversation.current_agent = "human"
        conversation.human_agent_id = agent.id
        await save_conversation(conversation)

        # Load full context
        context = await build_ticket_context(ticket)

        # Create agent session
        session = await self._create_agent_session(
            agent=agent,
            conversation=conversation,
            context=context
        )

        # Notify customer that human is now handling
        if conversation.channel == "chat":
            await self._send_to_customer(
                conversation,
                f"Hi, I'm {agent.name}. I'll be helping you from here."
            )

        return session

    async def send_message(
        self,
        session: AgentSession,
        content: str
    ):
        """Human agent sends message."""

        # Create message record
        message = Message(
            id=uuid4(),
            conversation_id=session.conversation_id,
            role="agent",
            agent_type="human",
            content=content,
            created_at=datetime.utcnow()
        )
        await save_message(message)

        # Send via appropriate channel
        channel = session.conversation.channel
        if channel == "chat":
            await self._send_via_websocket(session.conversation_id, content)
        elif channel == "voice":
            # Voice messages handled differently (speak)
            pass
        elif channel == "email":
            await self._send_via_email(session.conversation, content)
        elif channel == "sms":
            await self._send_via_sms(session.conversation, content)
```

### Agent Dashboard Features

```typescript
interface AgentDashboardProps {
  currentTicket: TicketContext | null;
  queue: TicketQueueItem[];
}

const AgentDashboard: React.FC<AgentDashboardProps> = ({
  currentTicket,
  queue
}) => {
  return (
    <div className="grid grid-cols-12 h-screen">
      {/* Queue Panel */}
      <div className="col-span-3 border-r overflow-y-auto">
        <TicketQueue items={queue} onSelect={handleSelectTicket} />
      </div>

      {/* Main Conversation Area */}
      <div className="col-span-6 flex flex-col">
        {currentTicket ? (
          <>
            <ConversationHeader ticket={currentTicket.ticket} />
            <TranscriptView messages={currentTicket.transcript} />
            <ResponseComposer
              suggestedResponse={currentTicket.suggested_response}
              onSend={handleSendMessage}
            />
          </>
        ) : (
          <EmptyState message="Select a ticket to start" />
        )}
      </div>

      {/* Context Panel */}
      <div className="col-span-3 border-l overflow-y-auto">
        {currentTicket && (
          <ContextPanel
            customer={currentTicket.customer}
            booking={currentTicket.booking}
            assessment={currentTicket.ai_assessment}
          />
        )}
      </div>
    </div>
  );
};
```

---

## Suggested Responses

### AI-Assisted Human Responses

```python
class ResponseSuggester:
    """
    Generates suggested responses for human agents.
    """

    async def suggest(
        self,
        ticket: EscalationTicket,
        context: TicketContext
    ) -> List[SuggestedResponse]:
        """Generate response suggestions for human agent."""

        suggestions = []

        # Template-based suggestions
        if ticket.category == TicketCategory.COMPENSATION:
            suggestions.append(SuggestedResponse(
                type="template",
                content=self._get_compensation_template(context),
                confidence=0.8
            ))

        # LLM-generated suggestion
        llm_suggestion = await self._generate_llm_suggestion(context)
        suggestions.append(SuggestedResponse(
            type="ai_generated",
            content=llm_suggestion,
            confidence=0.7
        ))

        # Quick actions
        if context.booking:
            suggestions.extend(self._get_booking_actions(context.booking))

        return suggestions

    async def _generate_llm_suggestion(
        self,
        context: TicketContext
    ) -> str:
        """Use LLM to generate contextual response."""

        prompt = f"""You are a human customer support agent. Based on this context,
write a helpful response to the customer.

AI Summary: {context.summary}

Customer's Last Message: {context.transcript[-1].content if context.transcript else 'N/A'}

Customer Tier: {context.customer.loyalty_tier if context.customer else 'Standard'}

Issue Category: {context.ticket.category.value}

Write a professional, empathetic response:"""

        response = await self.llm.chat.completions.create(
            model="claude-3-5-sonnet",
            messages=[{"role": "user", "content": prompt}]
        )

        return response.choices[0].message.content

    def _get_compensation_template(
        self,
        context: TicketContext
    ) -> str:
        """Get compensation response template."""

        if context.booking and context.booking.has_delay:
            return f"""Dear {context.customer.name if context.customer else 'Customer'},

I sincerely apologize for the inconvenience caused by the delay on your flight.

After reviewing your case, I'm pleased to confirm that you are eligible for compensation under [EU261/our policy].

We would like to offer you:
- [Compensation Amount/Voucher/Miles]

Please let me know how you would like to proceed with this offer.

Best regards,
[Agent Name]
SkyWay Airlines Customer Care"""

        return ""
```

---

## Handoff Analytics

### Tracking Handoff Metrics

```python
@dataclass
class HandoffMetrics:
    """Metrics for handoff performance."""

    # Volume
    total_handoffs: int
    handoffs_by_channel: Dict[str, int]
    handoffs_by_category: Dict[str, int]

    # Timing
    avg_time_to_handoff: timedelta      # From conversation start
    avg_wait_time: timedelta            # Queue wait
    avg_resolution_time: timedelta      # Human handling time

    # Quality
    resolution_rate: float              # % resolved by human
    csat_after_handoff: float           # Satisfaction score
    first_contact_resolution: float     # Resolved without further escalation

    # Efficiency
    handoff_rate: float                 # % of conversations escalated
    unnecessary_handoffs: int           # Could have been AI-resolved


class HandoffAnalytics:
    """Analyzes handoff patterns."""

    async def calculate_metrics(
        self,
        tenant_id: UUID,
        start: datetime,
        end: datetime
    ) -> HandoffMetrics:
        """Calculate handoff metrics for period."""
        pass

    async def identify_improvement_opportunities(
        self,
        tenant_id: UUID
    ) -> List[ImprovementSuggestion]:
        """Analyze handoffs to find improvement opportunities."""

        # Find common reasons for escalation
        common_reasons = await self._analyze_escalation_reasons(tenant_id)

        suggestions = []

        for reason, count in common_reasons:
            if reason == "knowledge_gap":
                suggestions.append(ImprovementSuggestion(
                    type="knowledge_base",
                    suggestion="Add FAQ articles for common questions",
                    impact="Could reduce handoffs by ~15%"
                ))
            elif reason == "tool_failure":
                suggestions.append(ImprovementSuggestion(
                    type="tooling",
                    suggestion="Improve tool reliability",
                    impact="Could reduce handoffs by ~10%"
                ))

        return suggestions
```
