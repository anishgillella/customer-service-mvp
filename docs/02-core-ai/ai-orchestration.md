# AI Orchestration

## Overview

The AI orchestration layer coordinates how customer messages flow through the system, which AI agent handles each conversation, and when handoffs occur between agents. This document describes the orchestration architecture and decision-making process.

---

## Design Philosophy

### 3 Agents, Not 10

Traditional contact center AI often uses many specialized agents (flight status agent, booking agent, cancellation agent, etc.). Our approach is different:

| Traditional Approach | Our Approach |
|---------------------|--------------|
| 10+ specialized agents | 3 persona-based agents |
| Agent per capability | Agent per emotional need |
| Frequent handoffs | Minimal handoffs |
| Complex routing logic | Simple routing logic |
| Each agent limited scope | Each agent has many tools |

**Key Insight**: Switch agents when the **PERSONA** needs to change, not just the **CAPABILITY**. All agents can handle any travel-related task using the same set of tools.

### Why This Works Better

1. **Fewer handoffs** - Customers don't like being transferred repeatedly
2. **Simpler maintenance** - 3 system prompts vs 10+
3. **Consistent experience** - Same tools, different personality
4. **Natural escalation** - Frustration triggers persona change, not capability limitation

---

## Agent Overview

### The Three Agents

| Agent | Persona | Handles | Voice Character |
|-------|---------|---------|-----------------|
| **Main Support** | Professional, efficient, helpful | 90% of conversations | Clear, friendly |
| **Complaints** | Empathetic, calm, patient | Frustrated customers, compensation | Soothing, mature |
| **VIP Concierge** | Sophisticated, personal, premium | High-value customers | Refined, warm |

### Agent Capabilities

All agents have access to the **same tools**. The difference is in:
- System prompt (personality, approach)
- Voice characteristics (for voice channel)
- Default behavior patterns
- Escalation thresholds

```
┌─────────────────────────────────────────────────────────────────┐
│                        SHARED TOOL LAYER                         │
│                                                                  │
│   Flight Tools │ Booking Tools │ Knowledge │ Memory │ Tickets   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
        ▲                    ▲                    ▲
        │                    │                    │
┌───────┴───────┐   ┌───────┴───────┐   ┌───────┴───────┐
│  MAIN SUPPORT │   │  COMPLAINTS   │   │ VIP CONCIERGE │
│     AGENT     │   │     AGENT     │   │     AGENT     │
│               │   │               │   │               │
│ Professional  │   │  Empathetic   │   │ Sophisticated │
│  Efficient    │   │    Calm       │   │   Personal    │
│   Helpful     │   │   Patient     │   │   Premium     │
└───────────────┘   └───────────────┘   └───────────────┘
```

---

## Orchestration Flow

### Message Processing Pipeline

```
┌─────────────────────────────────────────────────────────────────────┐
│                         INCOMING MESSAGE                             │
│                                                                      │
│   From: Voice (VAPI) / Chat (WebSocket) / Email / SMS               │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      1. MESSAGE NORMALIZATION                        │
│                                                                      │
│   • Convert channel-specific format to unified format               │
│   • Extract metadata (timestamp, channel, attachments)              │
│   • Identify tenant from context                                    │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    2. CUSTOMER IDENTIFICATION                        │
│                                                                      │
│   • Match to existing customer (phone, email, loyalty ID)           │
│   • Load customer profile and history                               │
│   • Retrieve Mem0 memories                                          │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      3. CONTEXT ASSEMBLY                             │
│                                                                      │
│   • Load conversation history (if continuing)                       │
│   • Fetch relevant booking data                                     │
│   • Include customer preferences from memory                        │
│   • Add tenant-specific configuration                               │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       4. AGENT SELECTION                             │
│                                                                      │
│   Decision Tree:                                                     │
│   ├── Is customer VIP (Gold+, Business/First)? → VIP Concierge     │
│   ├── High frustration detected? → Complaints Agent                 │
│   └── Default → Main Support Agent                                  │
│                                                                      │
│   Mid-conversation switches also possible                           │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      5. AGENT EXECUTION                              │
│                                                                      │
│   • Agent receives: message + context + tools                       │
│   • Agent reasons about what to do                                  │
│   • Agent calls tools as needed                                     │
│   • Agent generates response                                        │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     6. RESPONSE PROCESSING                           │
│                                                                      │
│   • Format for channel (text, SSML for voice, etc.)                │
│   • Log message and tool calls                                      │
│   • Update sentiment tracking                                       │
│   • Check for handoff triggers                                      │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      7. DELIVERY & FOLLOW-UP                         │
│                                                                      │
│   • Send response via appropriate channel                           │
│   • Update conversation state                                       │
│   • Store in Mem0 if significant                                    │
│   • Trigger any async actions (notifications, etc.)                 │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Agent Selection Logic

### Initial Agent Selection

When a new conversation starts, the system determines which agent should handle it:

```python
async def select_initial_agent(customer: Customer, message: Message, tenant: Tenant) -> Agent:
    """
    Select the initial agent for a new conversation.
    Uses LLM-based analysis for sentiment and complaint detection.
    """

    # Check for VIP status
    if is_vip_customer(customer):
        return VIPConciergeAgent(tenant)

    # Use LLM to analyze initial message for frustration/complaints
    # This catches nuance that keyword matching misses (sarcasm, implicit frustration)
    analysis = await escalation_analyzer.analyze_initial_message(message, customer)

    if analysis.frustration > tenant.config.escalation.frustrationThreshold:
        return ComplaintsAgent(tenant)

    if analysis.customer_intent in ['complaint', 'demand', 'threat']:
        return ComplaintsAgent(tenant)

    # Default to main support
    return MainSupportAgent(tenant)


def is_vip_customer(customer: Customer) -> bool:
    """
    Determine if customer qualifies for VIP treatment.
    """
    if not customer:
        return False

    # Loyalty tier check
    if customer.loyalty_tier in ['gold', 'platinum']:
        return True

    # Could also check:
    # - Recent high-value bookings
    # - Business/First class travelers
    # - Corporate accounts

    return False


async def analyze_for_complaints(text: str, context: ConversationContext) -> bool:
    """
    Use LLM to detect if message indicates complaint/frustration.
    See escalation-detection.md for full implementation.
    """
    # LLM analyzes sentiment and context to detect complaints
    # More accurate than keyword matching - catches sarcasm, implicit frustration
    analysis = await escalation_analyzer.analyze(context)
    return analysis.customer_intent in ['complaint', 'demand', 'threat']
```

### VIP Detection Criteria

| Criteria | Threshold | Priority |
|----------|-----------|----------|
| Loyalty Tier | Gold or Platinum | High |
| Cabin Class | Business or First | High |
| Booking Value | > $5,000 | Medium |
| Lifetime Value | > $50,000 | Medium |
| Corporate Account | Any | Medium |

### Mid-Conversation Handoffs

Agents can hand off to each other during a conversation:

```python
class AgentHandoff:
    """
    Manages handoffs between agents during a conversation.
    """

    @staticmethod
    def check_handoff_needed(
        current_agent: str,
        conversation: Conversation,
        latest_message: Message
    ) -> Optional[str]:
        """
        Check if a handoff to a different agent is needed.
        Returns target agent name or None.
        """

        sentiment = analyze_sentiment(latest_message.content)

        # Main Support → Complaints
        if current_agent == 'main_support':
            if sentiment.frustration > 0.8:
                return 'complaints'
            if sentiment.frustration > 0.6 and conversation.frustration_trend == 'increasing':
                return 'complaints'

        # Any → VIP (if VIP status discovered mid-conversation)
        if current_agent != 'vip_concierge':
            if conversation.customer and is_vip_customer(conversation.customer):
                return 'vip_concierge'

        # Complaints → Human (if cannot resolve)
        if current_agent == 'complaints':
            if conversation.failed_resolution_attempts >= 3:
                return 'human_escalation'

        return None
```

---

## Context Management

### Conversation Context Structure

Each agent receives rich context about the conversation:

```python
@dataclass
class ConversationContext:
    """
    Context provided to agents for each message.
    """

    # Conversation info
    conversation_id: str
    channel: str  # 'voice', 'chat', 'email', 'sms'
    started_at: datetime
    message_count: int

    # Customer info (if identified)
    customer: Optional[CustomerProfile]

    # Booking info (if relevant)
    current_booking: Optional[BookingDetails]
    recent_bookings: List[BookingSummary]

    # Conversation history
    messages: List[Message]  # Recent messages in conversation

    # Memory (from Mem0)
    customer_preferences: Dict[str, Any]
    past_issues: List[PastIssue]

    # Tenant configuration
    tenant: TenantConfig

    # Sentiment tracking
    sentiment_history: List[float]  # Last N sentiment scores
    current_sentiment: SentimentAnalysis

    # Current agent
    current_agent: str
    agent_switches: List[AgentSwitch]  # History of handoffs


@dataclass
class CustomerProfile:
    id: str
    name: str
    email: Optional[str]
    phone: Optional[str]
    loyalty_tier: Optional[str]
    loyalty_id: Optional[str]
    preferences: Dict[str, Any]
    lifetime_value: float
    total_conversations: int


@dataclass
class SentimentAnalysis:
    overall: float  # -1 to 1
    frustration: float  # 0 to 1
    urgency: float  # 0 to 1
    satisfaction: float  # 0 to 1
```

### Context Assembly

```python
async def assemble_context(
    conversation_id: str,
    tenant_id: str,
    new_message: Message
) -> ConversationContext:
    """
    Assemble full context for agent processing.
    """

    # Load conversation
    conversation = await get_conversation(conversation_id)

    # Load customer if identified
    customer = None
    if conversation.customer_id:
        customer = await get_customer_profile(conversation.customer_id)

    # Load booking if associated
    booking = None
    if conversation.booking_id:
        booking = await get_booking_details(conversation.booking_id)

    # Load recent messages (last 20)
    messages = await get_recent_messages(conversation_id, limit=20)

    # Load memory from Mem0
    memories = {}
    if customer:
        memories = await mem0.get_memories(
            user_id=customer.id,
            tenant_id=tenant_id
        )

    # Analyze current sentiment
    sentiment = await analyze_sentiment(new_message.content)

    # Load tenant config
    tenant = await get_tenant_config(tenant_id)

    return ConversationContext(
        conversation_id=conversation_id,
        channel=conversation.channel,
        started_at=conversation.started_at,
        message_count=len(messages),
        customer=customer,
        current_booking=booking,
        recent_bookings=await get_recent_bookings(customer.id) if customer else [],
        messages=messages,
        customer_preferences=memories.get('preferences', {}),
        past_issues=memories.get('issues', []),
        tenant=tenant,
        sentiment_history=conversation.sentiment_history,
        current_sentiment=sentiment,
        current_agent=conversation.current_agent,
        agent_switches=conversation.agent_switches
    )
```

---

## Voice Channel Orchestration (VAPI)

### VAPI Squads

For voice conversations, VAPI's Squads feature enables seamless agent handoffs:

```
┌─────────────────────────────────────────────────────────────────┐
│                         VAPI SQUAD                               │
│                                                                  │
│   ┌─────────────────┐                                           │
│   │ MAIN SUPPORT    │◄──────── Default entry point              │
│   │ Assistant       │                                           │
│   │                 │───┐                                       │
│   │ Voice: Friendly │   │ transfer_to_complaints()              │
│   └─────────────────┘   │                                       │
│                         ▼                                       │
│   ┌─────────────────┐                                           │
│   │ COMPLAINTS      │◄──────── Handles frustrated customers     │
│   │ Assistant       │                                           │
│   │                 │───┐                                       │
│   │ Voice: Soothing │   │ escalate_to_human()                   │
│   └─────────────────┘   │                                       │
│                         ▼                                       │
│   ┌─────────────────┐                                           │
│   │ VIP CONCIERGE   │◄──────── Handles premium customers        │
│   │ Assistant       │                                           │
│   │                 │                                           │
│   │ Voice: Refined  │                                           │
│   └─────────────────┘                                           │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Voice Handoff Experience

When transferring between agents on voice:

| Aspect | Behavior |
|--------|----------|
| Transition | Seamless, no "please hold" |
| Voice Change | Different voice characteristics |
| Context | Fully preserved |
| Announcement | None (invisible to customer) |

### VAPI Configuration

```json
{
  "squad": {
    "name": "Travel Support Squad",
    "members": [
      {
        "assistantId": "main_support_assistant_id",
        "assistantDestinations": [
          {
            "type": "assistant",
            "assistantName": "Complaints Handler",
            "message": "I'm connecting you with our customer care specialist.",
            "description": "Transfer when customer is frustrated or requests compensation"
          },
          {
            "type": "assistant",
            "assistantName": "VIP Concierge",
            "message": "I'm connecting you with your personal concierge.",
            "description": "Transfer when VIP customer is identified"
          }
        ]
      },
      {
        "assistantId": "complaints_assistant_id",
        "assistantDestinations": [
          {
            "type": "assistant",
            "assistantName": "Main Support",
            "description": "Transfer back when issue is resolved and customer is satisfied"
          }
        ]
      },
      {
        "assistantId": "vip_concierge_assistant_id",
        "assistantDestinations": []
      }
    ],
    "membersOverrides": {
      "transcriber": {
        "provider": "deepgram",
        "model": "nova-2"
      },
      "voice": {
        "provider": "11labs"
      }
    }
  }
}
```

---

## Chat/Email/SMS Orchestration

### Non-Voice Handoffs

For non-voice channels, handoffs are managed internally:

```python
async def process_message(
    conversation_id: str,
    message: Message
) -> AgentResponse:
    """
    Process a message through the orchestration layer.
    """

    # Assemble context
    context = await assemble_context(conversation_id, message)

    # Check if handoff needed
    handoff_target = AgentHandoff.check_handoff_needed(
        context.current_agent,
        context,
        message
    )

    if handoff_target:
        # Perform handoff
        await execute_handoff(conversation_id, handoff_target, context)
        context.current_agent = handoff_target

    # Get appropriate agent
    agent = get_agent(context.current_agent, context.tenant)

    # Process message
    response = await agent.process(message, context)

    # Post-process
    await log_interaction(conversation_id, message, response)
    await update_sentiment_history(conversation_id, response.sentiment)

    # Check for memory-worthy information
    if response.should_remember:
        await store_in_memory(context.customer, response.memory_items)

    return response
```

---

## Error Handling

### Graceful Degradation

```python
async def process_with_fallback(
    conversation_id: str,
    message: Message
) -> AgentResponse:
    """
    Process message with fallback handling.
    """

    try:
        return await process_message(conversation_id, message)

    except LLMError as e:
        # LLM unavailable - queue for retry or use fallback
        logger.error(f"LLM error: {e}")
        return create_fallback_response(
            "I'm experiencing a brief technical issue. "
            "Please give me just a moment."
        )

    except ToolError as e:
        # Tool failed - agent should handle gracefully
        logger.error(f"Tool error: {e}")
        # Re-run agent with tool error context
        return await retry_with_tool_error(conversation_id, message, e)

    except TimeoutError:
        # Response took too long
        return create_fallback_response(
            "I'm still looking into this. "
            "Can you give me just a moment?"
        )

    except Exception as e:
        # Unknown error - escalate
        logger.exception(f"Unexpected error: {e}")
        await create_escalation_ticket(conversation_id, str(e))
        return create_fallback_response(
            "I apologize, but I'm having trouble helping you right now. "
            "Let me connect you with one of our specialists."
        )
```

### Retry Logic

| Error Type | Retry Strategy |
|------------|----------------|
| LLM timeout | Retry 2x with exponential backoff |
| Tool failure | Inform agent of failure, let it adapt |
| Rate limit | Queue and retry after delay |
| Authentication | Refresh credentials and retry |

---

## Performance Optimization

### Caching Strategy

| Data | Cache Duration | Cache Key |
|------|----------------|-----------|
| Customer profile | 5 minutes | `customer:{id}` |
| Booking details | 1 minute | `booking:{pnr}` |
| Flight status | 30 seconds | `flight:{number}:{date}` |
| Tenant config | 10 minutes | `tenant:{id}` |
| Knowledge search | 5 minutes | `kb:{tenant}:{query_hash}` |

### Parallel Processing

```python
async def assemble_context_parallel(
    conversation_id: str,
    tenant_id: str,
    customer_id: Optional[str]
) -> ConversationContext:
    """
    Assemble context with parallel data fetching.
    """

    # Fetch independent data in parallel
    results = await asyncio.gather(
        get_conversation(conversation_id),
        get_tenant_config(tenant_id),
        get_recent_messages(conversation_id),
        get_customer_profile(customer_id) if customer_id else None,
        get_memories(customer_id, tenant_id) if customer_id else None,
        return_exceptions=True
    )

    conversation, tenant, messages, customer, memories = results

    # Handle any failures gracefully
    # ... build context from successful results
```

---

## Monitoring & Observability

### Key Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| Agent selection time | Time to select initial agent | < 50ms |
| Context assembly time | Time to build full context | < 200ms |
| Agent response time | Time for agent to generate response | < 2s |
| Handoff rate | % of conversations with handoffs | < 20% |
| Escalation rate | % escalated to human | < 30% |

### Logging

```python
# Log structure for each interaction
{
    "timestamp": "2024-01-20T10:30:00Z",
    "conversation_id": "conv_abc123",
    "tenant_id": "tenant_xyz",
    "message_id": "msg_456",
    "agent": "main_support",
    "action": "process_message",
    "duration_ms": 1500,
    "tools_called": ["get_flight_status", "lookup_booking"],
    "sentiment": {
        "frustration": 0.3,
        "urgency": 0.5
    },
    "handoff": null,
    "error": null
}
```

---

## Configuration

### Tenant-Level Settings

```python
@dataclass
class OrchestrationConfig:
    """
    Per-tenant orchestration settings.
    """

    # Agent selection
    vip_routing_enabled: bool = True
    vip_tiers: List[str] = field(default_factory=lambda: ['gold', 'platinum'])

    # Sentiment thresholds (used by LLM escalation analysis)
    frustration_threshold: float = 0.7
    frustration_handoff_threshold: float = 0.8

    # Handoff settings
    max_resolution_attempts: int = 3
    allow_agent_handoff: bool = True

    # Escalation (LLM-based, see escalation-detection.md)
    escalation_model: str = "google/gemini-2.5-flash"
    escalation_confidence_threshold: float = 0.8

    # Timeouts
    response_timeout_seconds: int = 30
    tool_timeout_seconds: int = 10
```
