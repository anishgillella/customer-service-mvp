# Sentiment Analysis & Escalation

## Overview

This document describes how the system detects customer sentiment, tracks emotional state throughout conversations, and makes escalation decisions. Effective sentiment detection enables proactive agent switching before customers become too frustrated, improving both resolution rates and customer satisfaction.

---

## Sentiment Analysis

### What We Measure

| Dimension | Description | Range | Examples |
|-----------|-------------|-------|----------|
| **Frustration** | Level of customer annoyance/anger | 0.0 - 1.0 | Low: "Can you check?" / High: "This is ridiculous!" |
| **Urgency** | Time sensitivity of the request | 0.0 - 1.0 | Low: "When I have time" / High: "My flight is in 2 hours!" |
| **Satisfaction** | Current happiness with service | 0.0 - 1.0 | Low: "That doesn't help" / High: "Perfect, thank you!" |
| **Confusion** | Customer uncertainty/lack of clarity | 0.0 - 1.0 | Low: Clear requests / High: "I don't understand" |
| **Politeness** | Courtesy level | 0.0 - 1.0 | Low: Terse/rude / High: "Please", "Thank you" |

### Sentiment Model

We use the LLM to analyze sentiment as part of message processing:

```python
SENTIMENT_ANALYSIS_PROMPT = """
Analyze the sentiment of the following customer message in a travel support context.

Message: "{message}"

Previous messages for context:
{conversation_history}

Return a JSON object with these scores (0.0 to 1.0):
- frustration: How annoyed/angry is the customer?
- urgency: How time-sensitive is their need?
- satisfaction: How happy are they with the current interaction?
- confusion: How unclear are they about what to do?
- politeness: How courteous is their communication?

Also identify:
- emotion_keywords: Key words indicating emotion
- escalation_signals: Any explicit requests for escalation

Return ONLY the JSON object.
"""

@dataclass
class SentimentAnalysis:
    frustration: float
    urgency: float
    satisfaction: float
    confusion: float
    politeness: float
    emotion_keywords: List[str]
    escalation_signals: List[str]
    overall_sentiment: str  # 'positive', 'neutral', 'negative'
    confidence: float
```

### Analysis Implementation

```python
async def analyze_sentiment(
    message: str,
    conversation_history: List[Message],
    tenant_config: TenantConfig
) -> SentimentAnalysis:
    """
    Analyze sentiment of a customer message.
    Uses GPT-4o-mini for fast, cost-effective analysis.
    """

    # Prepare context (last 5 messages)
    history_text = format_conversation_history(conversation_history[-5:])

    # Call LLM
    response = await llm.complete(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a sentiment analysis assistant."},
            {"role": "user", "content": SENTIMENT_ANALYSIS_PROMPT.format(
                message=message,
                conversation_history=history_text
            )}
        ],
        temperature=0.1,  # Low temperature for consistent analysis
        response_format={"type": "json_object"}
    )

    # Parse response
    sentiment_data = json.loads(response.content)

    # Calculate overall sentiment
    overall = calculate_overall_sentiment(sentiment_data)

    return SentimentAnalysis(
        frustration=sentiment_data['frustration'],
        urgency=sentiment_data['urgency'],
        satisfaction=sentiment_data['satisfaction'],
        confusion=sentiment_data['confusion'],
        politeness=sentiment_data['politeness'],
        emotion_keywords=sentiment_data['emotion_keywords'],
        escalation_signals=sentiment_data['escalation_signals'],
        overall_sentiment=overall,
        confidence=0.85  # Can be calculated from LLM logprobs if available
    )


def calculate_overall_sentiment(scores: dict) -> str:
    """
    Calculate overall sentiment category from individual scores.
    """
    # High frustration or low satisfaction = negative
    if scores['frustration'] > 0.6 or scores['satisfaction'] < 0.3:
        return 'negative'

    # High satisfaction and low frustration = positive
    if scores['satisfaction'] > 0.7 and scores['frustration'] < 0.3:
        return 'positive'

    return 'neutral'
```

---

## Sentiment Tracking

### Conversation-Level Tracking

We track sentiment throughout the entire conversation, not just individual messages:

```python
@dataclass
class ConversationSentiment:
    """
    Tracks sentiment evolution across a conversation.
    """

    # Current state
    current_frustration: float
    current_urgency: float
    current_satisfaction: float

    # Historical tracking
    frustration_history: List[float]  # All frustration scores
    satisfaction_history: List[float]

    # Trends
    frustration_trend: str  # 'increasing', 'decreasing', 'stable'
    satisfaction_trend: str

    # Peaks
    max_frustration_reached: float
    min_satisfaction_reached: float

    # Time-based
    time_at_high_frustration: int  # Seconds spent above threshold
    messages_at_high_frustration: int


def update_conversation_sentiment(
    conversation: Conversation,
    new_sentiment: SentimentAnalysis
) -> ConversationSentiment:
    """
    Update conversation-level sentiment tracking.
    """

    # Add to history
    conversation.sentiment_history.append({
        'timestamp': datetime.utcnow(),
        'frustration': new_sentiment.frustration,
        'urgency': new_sentiment.urgency,
        'satisfaction': new_sentiment.satisfaction
    })

    # Calculate trend (last 3 messages)
    recent_frustration = [s['frustration'] for s in conversation.sentiment_history[-3:]]
    frustration_trend = calculate_trend(recent_frustration)

    recent_satisfaction = [s['satisfaction'] for s in conversation.sentiment_history[-3:]]
    satisfaction_trend = calculate_trend(recent_satisfaction)

    # Track peaks
    all_frustration = [s['frustration'] for s in conversation.sentiment_history]
    max_frustration = max(all_frustration)

    all_satisfaction = [s['satisfaction'] for s in conversation.sentiment_history]
    min_satisfaction = min(all_satisfaction)

    return ConversationSentiment(
        current_frustration=new_sentiment.frustration,
        current_urgency=new_sentiment.urgency,
        current_satisfaction=new_sentiment.satisfaction,
        frustration_history=all_frustration,
        satisfaction_history=all_satisfaction,
        frustration_trend=frustration_trend,
        satisfaction_trend=satisfaction_trend,
        max_frustration_reached=max_frustration,
        min_satisfaction_reached=min_satisfaction,
        time_at_high_frustration=calculate_time_at_high_frustration(conversation),
        messages_at_high_frustration=len([f for f in all_frustration if f > 0.7])
    )


def calculate_trend(values: List[float]) -> str:
    """
    Calculate trend from recent values.
    """
    if len(values) < 2:
        return 'stable'

    # Compare average of first half to second half
    mid = len(values) // 2
    first_half = sum(values[:mid]) / max(mid, 1)
    second_half = sum(values[mid:]) / max(len(values) - mid, 1)

    diff = second_half - first_half

    if diff > 0.15:
        return 'increasing'
    elif diff < -0.15:
        return 'decreasing'
    else:
        return 'stable'
```

---

## Frustration Indicators

### Lexical Indicators

Words and phrases that indicate frustration:

```python
FRUSTRATION_INDICATORS = {
    'high': [
        'ridiculous', 'unacceptable', 'terrible', 'worst', 'awful',
        'hate', 'furious', 'angry', 'outraged', 'disgusted',
        'sue', 'lawyer', 'legal', 'court', 'complaint',
        'never again', 'done with', 'last time', 'fed up'
    ],
    'medium': [
        'frustrated', 'disappointed', 'annoyed', 'upset', 'unhappy',
        'not good enough', 'unimpressed', 'dissatisfied',
        'this is wrong', 'not acceptable', 'poor service'
    ],
    'low': [
        'concerned', 'confused', 'worried', 'not sure',
        'could be better', 'bit disappointed'
    ]
}

SATISFACTION_INDICATORS = {
    'high': [
        'perfect', 'excellent', 'amazing', 'fantastic', 'wonderful',
        'thank you so much', 'really appreciate', 'great help',
        'exactly what I needed', 'you saved me'
    ],
    'medium': [
        'thank you', 'thanks', 'helpful', 'good', 'okay',
        'that works', 'sounds good', 'fine'
    ]
}

URGENCY_INDICATORS = {
    'high': [
        'emergency', 'urgent', 'immediately', 'right now',
        'ASAP', 'as soon as possible', 'flight is in',
        'leaving soon', 'can\'t wait', 'critical'
    ],
    'medium': [
        'soon', 'quickly', 'today', 'this week',
        'need to know', 'waiting for'
    ]
}
```

### Behavioral Indicators

Beyond words, we detect frustration from behavior:

| Indicator | Detection | Frustration Signal |
|-----------|-----------|-------------------|
| Message length increasing | Compare to average | Venting/explaining repeatedly |
| Punctuation patterns | Multiple !, CAPS | Emphasis/shouting |
| Response time decreasing | Time between messages | Impatient/agitated |
| Repetition | Same request multiple times | Not being heard |
| Direct questions | "Are you even listening?" | Feeling ignored |
| Comparison | "Other airlines would..." | Dissatisfaction |
| Threat language | "I'll tell everyone" | Escalation warning |

```python
def detect_behavioral_frustration(
    current_message: str,
    conversation_history: List[Message]
) -> float:
    """
    Detect frustration from behavioral patterns, not just words.
    """
    signals = []

    # Check for CAPS (shouting)
    caps_ratio = sum(1 for c in current_message if c.isupper()) / max(len(current_message), 1)
    if caps_ratio > 0.3:
        signals.append(0.2)

    # Check for excessive punctuation
    exclamation_count = current_message.count('!')
    if exclamation_count > 2:
        signals.append(min(0.3, exclamation_count * 0.1))

    # Check for message length increase (venting)
    if conversation_history:
        avg_length = sum(len(m.content) for m in conversation_history) / len(conversation_history)
        if len(current_message) > avg_length * 2:
            signals.append(0.15)

    # Check for repetition
    customer_messages = [m.content.lower() for m in conversation_history if m.role == 'customer']
    current_lower = current_message.lower()
    for prev in customer_messages[-3:]:
        similarity = calculate_similarity(current_lower, prev)
        if similarity > 0.7:
            signals.append(0.2)  # Repeating themselves
            break

    # Return combined signal
    return min(1.0, sum(signals))
```

---

## Escalation Triggers

### Automatic Escalation Rules

```python
@dataclass
class EscalationRule:
    name: str
    condition: Callable[[ConversationContext], bool]
    target: str  # 'complaints', 'vip', 'human'
    priority: int
    description: str


ESCALATION_RULES = [
    # Rule 1: High sustained frustration
    EscalationRule(
        name="sustained_frustration",
        condition=lambda ctx: (
            ctx.sentiment.current_frustration > 0.8 and
            ctx.sentiment.frustration_trend in ['increasing', 'stable'] and
            ctx.sentiment.messages_at_high_frustration >= 2
        ),
        target="complaints",
        priority=1,
        description="Customer frustration is high and not decreasing"
    ),

    # Rule 2: Explicit complaint keywords
    EscalationRule(
        name="complaint_keywords",
        condition=lambda ctx: any(
            word in ctx.latest_message.content.lower()
            for word in ['compensation', 'refund', 'sue', 'lawyer', 'complaint']
        ),
        target="complaints",
        priority=2,
        description="Customer mentioned compensation or legal action"
    ),

    # Rule 3: VIP customer detected
    EscalationRule(
        name="vip_customer",
        condition=lambda ctx: (
            ctx.customer and
            ctx.customer.loyalty_tier in ['gold', 'platinum'] and
            ctx.current_agent != 'vip_concierge'
        ),
        target="vip",
        priority=3,
        description="Customer is a VIP loyalty member"
    ),

    # Rule 4: Explicit human request
    EscalationRule(
        name="human_request",
        condition=lambda ctx: any(
            phrase in ctx.latest_message.content.lower()
            for phrase in [
                'speak to human', 'real person', 'talk to someone',
                'manager', 'supervisor', 'not a bot'
            ]
        ),
        target="human",
        priority=0,  # Highest priority
        description="Customer explicitly requested human agent"
    ),

    # Rule 5: Failed resolution attempts
    EscalationRule(
        name="failed_resolution",
        condition=lambda ctx: (
            ctx.failed_resolution_attempts >= 3 and
            ctx.current_agent != 'human'
        ),
        target="human",
        priority=1,
        description="AI has failed to resolve after multiple attempts"
    ),

    # Rule 6: Legal language
    EscalationRule(
        name="legal_language",
        condition=lambda ctx: any(
            phrase in ctx.latest_message.content.lower()
            for phrase in ['sue', 'court', 'lawyer', 'attorney', 'legal action']
        ),
        target="human",
        priority=0,
        description="Customer used legal/threat language"
    ),

    # Rule 7: High-value booking with issue
    EscalationRule(
        name="high_value_issue",
        condition=lambda ctx: (
            ctx.current_booking and
            ctx.current_booking.total_price > 5000 and
            ctx.sentiment.current_frustration > 0.5
        ),
        target="vip",
        priority=2,
        description="High-value customer with an issue"
    ),

    # Rule 8: Increasing frustration trend
    EscalationRule(
        name="frustration_increasing",
        condition=lambda ctx: (
            ctx.sentiment.frustration_trend == 'increasing' and
            ctx.sentiment.current_frustration > 0.6 and
            len(ctx.sentiment.frustration_history) >= 3
        ),
        target="complaints",
        priority=2,
        description="Customer frustration is escalating"
    )
]


def check_escalation_triggers(context: ConversationContext) -> Optional[EscalationRule]:
    """
    Check if any escalation rules are triggered.
    Returns the highest-priority triggered rule.
    """
    triggered = []

    for rule in ESCALATION_RULES:
        try:
            if rule.condition(context):
                triggered.append(rule)
        except Exception as e:
            logger.warning(f"Error checking rule {rule.name}: {e}")

    if not triggered:
        return None

    # Return highest priority (lowest number)
    return min(triggered, key=lambda r: r.priority)
```

### Escalation Decision Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                      NEW MESSAGE RECEIVED                            │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      ANALYZE SENTIMENT                               │
│                                                                      │
│   • Extract frustration, urgency, satisfaction scores               │
│   • Identify emotion keywords                                       │
│   • Check for explicit escalation signals                           │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   UPDATE CONVERSATION TRACKING                       │
│                                                                      │
│   • Add to sentiment history                                        │
│   • Calculate trends                                                │
│   • Update peak values                                              │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   CHECK ESCALATION RULES                             │
│                                                                      │
│   For each rule:                                                     │
│   • Evaluate condition against current context                      │
│   • If triggered, add to candidates                                 │
│                                                                      │
│   Select highest-priority triggered rule                            │
└─────────────────────────────────────────────────────────────────────┘
                                  │
                    ┌─────────────┴─────────────┐
                    │                           │
                    ▼                           ▼
          ┌─────────────────┐        ┌─────────────────┐
          │  NO ESCALATION  │        │   ESCALATION    │
          │    TRIGGERED    │        │   TRIGGERED     │
          └─────────────────┘        └─────────────────┘
                    │                           │
                    ▼                           ▼
          ┌─────────────────┐        ┌─────────────────┐
          │  Continue with  │        │ Execute handoff │
          │  current agent  │        │ to target agent │
          └─────────────────┘        └─────────────────┘
```

---

## Agent Handoffs

### Handoff Types

| Type | From | To | Trigger | Customer Experience |
|------|------|-----|---------|---------------------|
| **Complaints Handoff** | Main Support | Complaints | High frustration | Seamless (voice: different voice) |
| **VIP Handoff** | Main Support | VIP Concierge | VIP detected | Seamless (voice: premium voice) |
| **Human Escalation** | Any Agent | Human Queue | Cannot resolve | Informed, given ticket number |
| **Resolution Return** | Complaints | Main Support | Issue resolved | Offered continued assistance |

### Handoff Implementation

```python
async def execute_handoff(
    conversation_id: str,
    target_agent: str,
    context: ConversationContext,
    reason: str
) -> HandoffResult:
    """
    Execute a handoff to a different agent.
    """

    # Log the handoff
    await log_agent_switch(
        conversation_id=conversation_id,
        from_agent=context.current_agent,
        to_agent=target_agent,
        reason=reason,
        sentiment_at_switch=context.sentiment.current_frustration
    )

    # Update conversation state
    await update_conversation(
        conversation_id=conversation_id,
        current_agent=target_agent,
        agent_switches=[*context.agent_switches, {
            'timestamp': datetime.utcnow(),
            'from': context.current_agent,
            'to': target_agent,
            'reason': reason
        }]
    )

    # For voice channel, trigger VAPI squad transfer
    if context.channel == 'voice':
        await trigger_vapi_transfer(
            call_id=context.metadata.get('vapi_call_id'),
            target_assistant=VAPI_ASSISTANT_IDS[target_agent]
        )

    # Prepare context summary for new agent
    context_summary = generate_handoff_summary(context)

    return HandoffResult(
        success=True,
        target_agent=target_agent,
        context_summary=context_summary
    )


def generate_handoff_summary(context: ConversationContext) -> str:
    """
    Generate a summary for the receiving agent.
    """
    summary_parts = []

    # Customer info
    if context.customer:
        summary_parts.append(
            f"Customer: {context.customer.name}"
            f"{' ('+context.customer.loyalty_tier+' member)' if context.customer.loyalty_tier else ''}"
        )

    # Booking info
    if context.current_booking:
        summary_parts.append(
            f"Booking: {context.current_booking.pnr} - "
            f"{context.current_booking.route} on {context.current_booking.date}"
        )

    # Issue summary
    summary_parts.append(f"Issue: {summarize_conversation(context.messages)}")

    # Sentiment note
    if context.sentiment.current_frustration > 0.7:
        summary_parts.append("Note: Customer is currently very frustrated")

    # Previous attempts
    if context.failed_resolution_attempts > 0:
        summary_parts.append(
            f"Previous resolution attempts: {context.failed_resolution_attempts}"
        )

    return "\n".join(summary_parts)
```

### Voice Channel Handoffs (VAPI)

For voice, handoffs use VAPI's Squad feature for seamless transitions:

```python
async def trigger_vapi_transfer(
    call_id: str,
    target_assistant: str,
    transfer_message: Optional[str] = None
) -> None:
    """
    Trigger a VAPI squad transfer to a different assistant.
    """

    # VAPI handles the voice transition automatically
    # The new assistant receives the full conversation context

    await vapi_client.transfer_call(
        call_id=call_id,
        destination={
            "type": "assistant",
            "assistant_id": target_assistant,
            "message": transfer_message  # Optional spoken message during transfer
        }
    )
```

### Human Escalation

When escalating to a human agent:

```python
async def escalate_to_human(
    context: ConversationContext,
    reason: str,
    priority: str = "high"
) -> EscalationResult:
    """
    Create a ticket and escalate to human agent queue.
    """

    # Generate AI assessment
    assessment = await generate_ai_assessment(context)

    # Create ticket
    ticket = await create_support_ticket(
        tenant_id=context.tenant.id,
        conversation_id=context.conversation_id,
        customer_id=context.customer.id if context.customer else None,
        priority=priority,
        reason=reason,
        ai_summary=generate_handoff_summary(context),
        ai_assessment=assessment,
        suggested_resolution=assessment.get('suggested_resolution')
    )

    # Notify human agent queue
    await notify_agent_queue(ticket)

    # Generate customer message
    customer_message = (
        f"I've escalated your case to our support team. "
        f"Your reference number is {ticket.id}. "
        f"A specialist will review your case and contact you "
        f"within {get_response_time_estimate(priority)}."
    )

    return EscalationResult(
        ticket_id=ticket.id,
        customer_message=customer_message,
        estimated_response=get_response_time_estimate(priority)
    )


async def generate_ai_assessment(context: ConversationContext) -> dict:
    """
    Generate AI's assessment of the situation for human agent.
    """

    prompt = f"""
    Summarize this customer support conversation for a human agent:

    Customer: {context.customer.name if context.customer else 'Unknown'}
    Booking: {context.current_booking.pnr if context.current_booking else 'None'}

    Conversation:
    {format_conversation(context.messages)}

    Provide:
    1. Brief summary of the issue (2-3 sentences)
    2. What the AI agent attempted
    3. Why escalation was needed
    4. Suggested resolution approach
    5. Any relevant policy considerations
    """

    response = await llm.complete(
        model="claude-3-5-sonnet",
        messages=[{"role": "user", "content": prompt}]
    )

    return {
        "summary": response.content,
        "conversation_length": len(context.messages),
        "max_frustration": context.sentiment.max_frustration_reached,
        "tools_used": get_tools_used(context.messages),
        "suggested_resolution": extract_suggestion(response.content)
    }
```

---

## Tenant Configuration

### Configurable Thresholds

Each tenant can customize escalation behavior:

```python
@dataclass
class EscalationConfig:
    """
    Tenant-specific escalation settings.
    """

    # Frustration thresholds
    frustration_warning_threshold: float = 0.6  # Log warning
    frustration_handoff_threshold: float = 0.8  # Transfer to complaints

    # Trend settings
    require_trend_confirmation: bool = True  # Require increasing trend
    min_messages_for_trend: int = 3  # Minimum messages to calculate trend

    # Agent switching
    enable_automatic_handoffs: bool = True
    enable_vip_routing: bool = True
    vip_tiers: List[str] = field(default_factory=lambda: ['gold', 'platinum'])

    # Human escalation
    max_resolution_attempts: int = 3
    auto_escalate_legal_language: bool = True
    auto_escalate_keywords: List[str] = field(default_factory=lambda: [
        'lawyer', 'sue', 'court', 'legal action'
    ])

    # Response times (for setting expectations)
    human_escalation_response_minutes: Dict[str, int] = field(default_factory=lambda: {
        'urgent': 30,
        'high': 120,
        'medium': 480,
        'low': 1440
    })


# Example tenant configurations
TENANT_CONFIGS = {
    'premium_airline': EscalationConfig(
        frustration_handoff_threshold=0.7,  # Lower threshold - more proactive
        vip_tiers=['silver', 'gold', 'platinum'],  # More tiers
        max_resolution_attempts=2,  # Faster escalation
    ),

    'budget_airline': EscalationConfig(
        frustration_handoff_threshold=0.85,  # Higher threshold
        enable_vip_routing=False,  # No VIP tier
        max_resolution_attempts=4,  # More AI attempts
    ),

    'corporate_tmc': EscalationConfig(
        frustration_handoff_threshold=0.75,
        enable_automatic_handoffs=True,
        auto_escalate_keywords=['policy violation', 'expense report'],
    )
}
```

---

## Monitoring & Metrics

### Key Metrics

| Metric | Description | Target |
|--------|-------------|--------|
| **Handoff Rate** | % of conversations with agent switch | < 20% |
| **Escalation Rate** | % escalated to human | < 30% |
| **False Positive Handoffs** | Unnecessary agent switches | < 5% |
| **Time to Handoff** | Messages before escalation | 2-4 messages |
| **Post-Handoff Resolution** | % resolved after handoff | > 80% |
| **Frustration at Handoff** | Avg frustration when switching | Track trend |

### Monitoring Dashboard

```python
@dataclass
class EscalationMetrics:
    """
    Real-time escalation metrics for monitoring.
    """

    # Counts
    total_conversations: int
    conversations_with_handoff: int
    conversations_escalated_to_human: int

    # Rates
    handoff_rate: float
    human_escalation_rate: float

    # Breakdown
    handoffs_by_reason: Dict[str, int]
    escalations_by_priority: Dict[str, int]

    # Sentiment
    avg_frustration_at_handoff: float
    avg_frustration_at_escalation: float

    # Resolution
    post_handoff_resolution_rate: float
    avg_messages_before_handoff: float


async def calculate_escalation_metrics(
    tenant_id: str,
    time_range: TimeRange
) -> EscalationMetrics:
    """
    Calculate escalation metrics for a tenant over a time range.
    """

    conversations = await get_conversations(tenant_id, time_range)

    total = len(conversations)
    with_handoff = sum(1 for c in conversations if c.agent_switches)
    escalated = sum(1 for c in conversations if c.escalated_to_human)

    # Calculate handoff reasons
    handoffs_by_reason = defaultdict(int)
    for conv in conversations:
        for switch in conv.agent_switches:
            handoffs_by_reason[switch['reason']] += 1

    # Calculate average frustration at handoff
    frustration_at_handoff = []
    for conv in conversations:
        for switch in conv.agent_switches:
            if 'sentiment_at_switch' in switch:
                frustration_at_handoff.append(switch['sentiment_at_switch'])

    return EscalationMetrics(
        total_conversations=total,
        conversations_with_handoff=with_handoff,
        conversations_escalated_to_human=escalated,
        handoff_rate=with_handoff / max(total, 1),
        human_escalation_rate=escalated / max(total, 1),
        handoffs_by_reason=dict(handoffs_by_reason),
        escalations_by_priority=calculate_priority_breakdown(conversations),
        avg_frustration_at_handoff=mean(frustration_at_handoff) if frustration_at_handoff else 0,
        avg_frustration_at_escalation=calculate_avg_escalation_frustration(conversations),
        post_handoff_resolution_rate=calculate_post_handoff_resolution(conversations),
        avg_messages_before_handoff=calculate_avg_messages_before_handoff(conversations)
    )
```

### Alerts

```python
ESCALATION_ALERTS = [
    {
        "name": "high_escalation_rate",
        "condition": lambda metrics: metrics.human_escalation_rate > 0.4,
        "severity": "warning",
        "message": "Escalation rate exceeds 40%"
    },
    {
        "name": "frustration_spike",
        "condition": lambda metrics: metrics.avg_frustration_at_handoff > 0.9,
        "severity": "critical",
        "message": "Customers reaching very high frustration before handoff"
    },
    {
        "name": "failed_handoffs",
        "condition": lambda metrics: metrics.post_handoff_resolution_rate < 0.6,
        "severity": "warning",
        "message": "Low resolution rate after handoffs"
    }
]
```

---

## Best Practices

### Do's

1. **Escalate proactively** - Better to hand off too early than too late
2. **Preserve context** - Ensure receiving agent has full history
3. **Track trends** - Single high-frustration message may not warrant escalation
4. **Respect explicit requests** - Always honor "speak to human" immediately
5. **Learn from patterns** - Analyze which scenarios lead to escalation

### Don'ts

1. **Don't wait for explicit anger** - Catch rising frustration early
2. **Don't ping-pong** - Avoid multiple agent switches in one conversation
3. **Don't over-automate** - Some situations genuinely need humans
4. **Don't ignore context** - VIP with minor issue ≠ new customer with same issue
5. **Don't reset sentiment** - Track across entire conversation, not just last message

### Edge Cases

| Scenario | Handling |
|----------|----------|
| Frustration drops after venting | Continue monitoring, don't immediately de-escalate |
| VIP becomes frustrated | Route to VIP agent who handles complaints |
| Customer calms then re-escalates | Track pattern, may need human |
| Language barrier confusion | Don't mistake confusion for frustration |
| Sarcasm/humor | Use full context, don't over-react to tone |
