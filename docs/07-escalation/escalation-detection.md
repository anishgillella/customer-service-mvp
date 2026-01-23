# Escalation Detection

## Overview

The escalation detection system monitors conversations for signals that indicate the AI should transfer to a human agent or a different AI persona. This ensures customers receive appropriate support when situations exceed AI capabilities.

---

## Detection Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        ESCALATION DETECTION                                  │
│                                                                              │
│   ┌───────────────────────────────────────────────────────────────────┐    │
│   │                    SIGNAL COLLECTORS                               │    │
│   │                                                                    │    │
│   │   ┌───────────┐   ┌───────────┐   ┌───────────┐   ┌───────────┐  │    │
│   │   │ SENTIMENT │   │  KEYWORD  │   │  PATTERN  │   │  CONTEXT  │  │    │
│   │   │ ANALYZER  │   │  MATCHER  │   │  DETECTOR │   │  ANALYZER │  │    │
│   │   │           │   │           │   │           │   │           │  │    │
│   │   │ Frustra-  │   │ "lawyer"  │   │ Repeated  │   │ Complex   │  │    │
│   │   │ tion,     │   │ "human"   │   │ failures  │   │ issues    │  │    │
│   │   │ Anger     │   │ "manager" │   │           │   │           │  │    │
│   │   └─────┬─────┘   └─────┬─────┘   └─────┬─────┘   └─────┬─────┘  │    │
│   │         │               │               │               │        │    │
│   │         └───────────────┴───────┬───────┴───────────────┘        │    │
│   │                                 ▼                                 │    │
│   │                        ┌───────────────┐                          │    │
│   │                        │   DECISION    │                          │    │
│   │                        │    ENGINE     │                          │    │
│   │                        └───────┬───────┘                          │    │
│   │                                │                                  │    │
│   │              ┌─────────────────┼─────────────────┐                │    │
│   │              ▼                 ▼                 ▼                │    │
│   │     ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │    │
│   │     │   CONTINUE   │  │   TRANSFER   │  │   ESCALATE   │         │    │
│   │     │   WITH AI    │  │   TO OTHER   │  │   TO HUMAN   │         │    │
│   │     │              │  │   AI AGENT   │  │              │         │    │
│   │     └──────────────┘  └──────────────┘  └──────────────┘         │    │
│   │                                                                    │    │
│   └───────────────────────────────────────────────────────────────────┘    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Signal Types

### 1. Sentiment Signals

```python
@dataclass
class SentimentSignal:
    """
    Sentiment-based escalation signal.
    """
    frustration: float      # 0-1 scale
    anger: float            # 0-1 scale
    urgency: float          # 0-1 scale
    sadness: float          # 0-1 scale

    # Trend analysis
    trend: str              # 'increasing', 'stable', 'decreasing'
    consecutive_negative: int


class SentimentAnalyzer:
    """
    Analyzes message sentiment for escalation signals.
    """

    async def analyze(self, message: str) -> SentimentSignal:
        """Analyze sentiment of a message."""

        prompt = """Analyze the customer sentiment in this message.
Return JSON with these scores (0-1 scale):
- frustration: How frustrated is the customer?
- anger: How angry is the customer?
- urgency: How urgent is their need?
- sadness: Are they expressing disappointment/sadness?

Message: {message}

JSON response:"""

        response = await self.llm.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt.format(message=message)}],
            response_format={"type": "json_object"}
        )

        scores = json.loads(response.choices[0].message.content)
        return SentimentSignal(**scores)

    def analyze_trend(
        self,
        history: List[SentimentSignal]
    ) -> str:
        """Analyze sentiment trend over conversation."""

        if len(history) < 2:
            return "stable"

        recent = history[-3:]  # Last 3 messages
        frustration_values = [s.frustration for s in recent]

        if frustration_values[-1] > frustration_values[0] + 0.2:
            return "increasing"
        elif frustration_values[-1] < frustration_values[0] - 0.2:
            return "decreasing"
        return "stable"
```

### 2. Keyword Signals

```python
class KeywordMatcher:
    """
    Detects escalation keywords in messages.
    """

    # Keywords that strongly indicate escalation need
    IMMEDIATE_ESCALATION_KEYWORDS = [
        "lawyer", "attorney", "sue", "legal action", "court",
        "police", "authorities", "discrimination"
    ]

    # Keywords that suggest customer wants human
    HUMAN_REQUEST_KEYWORDS = [
        "human", "person", "real person", "agent",
        "supervisor", "manager", "someone else",
        "speak to", "talk to"
    ]

    # Frustration indicators
    FRUSTRATION_KEYWORDS = [
        "ridiculous", "unacceptable", "terrible", "worst",
        "incompetent", "useless", "waste of time",
        "never again", "complaint", "refund"
    ]

    def match(self, message: str) -> KeywordMatch:
        """Check message for escalation keywords."""

        message_lower = message.lower()

        immediate = [
            kw for kw in self.IMMEDIATE_ESCALATION_KEYWORDS
            if kw in message_lower
        ]
        human = [
            kw for kw in self.HUMAN_REQUEST_KEYWORDS
            if kw in message_lower
        ]
        frustration = [
            kw for kw in self.FRUSTRATION_KEYWORDS
            if kw in message_lower
        ]

        return KeywordMatch(
            immediate_escalation=immediate,
            human_request=human,
            frustration_indicators=frustration,
            should_escalate=len(immediate) > 0 or len(human) > 0
        )
```

### 3. Pattern Signals

```python
class PatternDetector:
    """
    Detects conversation patterns indicating escalation need.
    """

    def detect(
        self,
        conversation: Conversation
    ) -> PatternSignals:
        """Detect escalation patterns in conversation."""

        signals = PatternSignals()

        # Repeated questions (AI not understanding)
        if self._detect_repeated_questions(conversation):
            signals.repeated_questions = True
            signals.question_repeat_count = self._count_repeats(conversation)

        # Failed tool calls
        failed_tools = self._count_failed_tools(conversation)
        if failed_tools >= 2:
            signals.tool_failures = failed_tools

        # Long conversation without resolution
        if len(conversation.messages) > 20:
            signals.prolonged_conversation = True

        # Customer repeating same request
        if self._detect_request_repetition(conversation):
            signals.request_repetition = True

        # AI apologizing repeatedly
        if self._count_apologies(conversation) >= 3:
            signals.excessive_apologies = True

        return signals

    def _detect_repeated_questions(
        self,
        conversation: Conversation
    ) -> bool:
        """Detect if customer is repeating same question."""

        customer_messages = [
            m.content for m in conversation.messages
            if m.role == "customer"
        ]

        if len(customer_messages) < 3:
            return False

        # Use embedding similarity to detect repetition
        recent = customer_messages[-4:]
        for i, msg1 in enumerate(recent):
            for msg2 in recent[i+1:]:
                similarity = self._calculate_similarity(msg1, msg2)
                if similarity > 0.85:
                    return True
        return False
```

### 4. Context Signals

```python
class ContextAnalyzer:
    """
    Analyzes conversation context for escalation signals.
    """

    # Issues that are too complex for AI
    COMPLEX_ISSUES = [
        "eu261_compensation",
        "injury_claim",
        "discrimination",
        "lost_unaccompanied_minor",
        "medical_emergency",
        "death_in_family",
        "security_incident"
    ]

    # High-value scenarios
    HIGH_VALUE_THRESHOLDS = {
        "booking_value": 5000,          # USD
        "lifetime_value": 50000,        # USD
        "loyalty_tier": ["gold", "platinum"]
    }

    def analyze(
        self,
        conversation: Conversation,
        customer: Optional[Customer],
        booking: Optional[Booking]
    ) -> ContextSignals:
        """Analyze context for escalation signals."""

        signals = ContextSignals()

        # Complex issue detection
        detected_intent = conversation.detected_intent
        if detected_intent in self.COMPLEX_ISSUES:
            signals.complex_issue = True
            signals.issue_type = detected_intent

        # VIP customer
        if customer:
            if customer.loyalty_tier in self.HIGH_VALUE_THRESHOLDS["loyalty_tier"]:
                signals.vip_customer = True
                signals.vip_tier = customer.loyalty_tier

            if customer.lifetime_value > self.HIGH_VALUE_THRESHOLDS["lifetime_value"]:
                signals.high_value_customer = True

        # High-value booking
        if booking:
            if booking.total_price > self.HIGH_VALUE_THRESHOLDS["booking_value"]:
                signals.high_value_booking = True

        # Time-sensitive issues
        if booking and booking.segments:
            departure = booking.segments[0].flight.departure_time
            hours_until = (departure - datetime.utcnow()).total_seconds() / 3600
            if hours_until < 4:
                signals.time_sensitive = True

        return signals
```

---

## Decision Engine

### Escalation Scoring

```python
class EscalationDecisionEngine:
    """
    Makes escalation decisions based on collected signals.
    """

    def __init__(self, config: EscalationConfig):
        self.config = config

    def evaluate(
        self,
        sentiment: SentimentSignal,
        keywords: KeywordMatch,
        patterns: PatternSignals,
        context: ContextSignals
    ) -> EscalationDecision:
        """Evaluate all signals and make decision."""

        score = 0
        reasons = []

        # Immediate escalation triggers
        if keywords.immediate_escalation:
            return EscalationDecision(
                action=EscalationAction.ESCALATE_HUMAN,
                urgency="immediate",
                reason="Legal/safety keywords detected",
                score=100
            )

        if keywords.human_request:
            return EscalationDecision(
                action=EscalationAction.OFFER_HUMAN,
                urgency="high",
                reason="Customer requested human agent",
                score=90
            )

        # Sentiment scoring
        if sentiment.frustration > self.config.frustration_threshold:
            score += 40
            reasons.append(f"High frustration ({sentiment.frustration:.2f})")

        if sentiment.trend == "increasing" and sentiment.consecutive_negative >= 2:
            score += 20
            reasons.append("Frustration increasing")

        if sentiment.anger > 0.7:
            score += 30
            reasons.append(f"High anger ({sentiment.anger:.2f})")

        # Pattern scoring
        if patterns.repeated_questions:
            score += 25
            reasons.append("Customer repeating questions")

        if patterns.tool_failures >= 2:
            score += 20
            reasons.append(f"{patterns.tool_failures} tool failures")

        if patterns.prolonged_conversation:
            score += 15
            reasons.append("Prolonged conversation")

        # Context scoring
        if context.complex_issue:
            score += 35
            reasons.append(f"Complex issue: {context.issue_type}")

        if context.vip_customer and self.config.vip_always_offer_human:
            score += 25
            reasons.append(f"VIP customer ({context.vip_tier})")

        if context.time_sensitive:
            score += 15
            reasons.append("Time-sensitive situation")

        # Make decision
        if score >= 70:
            action = EscalationAction.ESCALATE_HUMAN
            urgency = "high"
        elif score >= 50:
            action = EscalationAction.OFFER_HUMAN
            urgency = "medium"
        elif score >= 30 and sentiment.frustration > 0.6:
            action = EscalationAction.TRANSFER_COMPLAINTS
            urgency = "medium"
        else:
            action = EscalationAction.CONTINUE
            urgency = "low"

        return EscalationDecision(
            action=action,
            urgency=urgency,
            reason="; ".join(reasons) if reasons else "Normal conversation",
            score=score
        )


class EscalationAction(Enum):
    CONTINUE = "continue"                   # Keep with current agent
    TRANSFER_COMPLAINTS = "transfer_complaints"  # Move to Complaints Agent
    TRANSFER_VIP = "transfer_vip"          # Move to VIP Agent
    OFFER_HUMAN = "offer_human"            # Offer human but don't force
    ESCALATE_HUMAN = "escalate_human"      # Immediately escalate
```

---

## Real-Time Monitoring

### Integration with Conversation Flow

```python
class EscalationMonitor:
    """
    Monitors conversations in real-time for escalation needs.
    """

    def __init__(
        self,
        sentiment_analyzer: SentimentAnalyzer,
        keyword_matcher: KeywordMatcher,
        pattern_detector: PatternDetector,
        context_analyzer: ContextAnalyzer,
        decision_engine: EscalationDecisionEngine
    ):
        self.sentiment = sentiment_analyzer
        self.keywords = keyword_matcher
        self.patterns = pattern_detector
        self.context = context_analyzer
        self.decision = decision_engine

    async def check_escalation(
        self,
        conversation: Conversation,
        new_message: Message,
        customer: Optional[Customer] = None,
        booking: Optional[Booking] = None
    ) -> EscalationDecision:
        """
        Check if escalation is needed after new message.
        Called after each customer message.
        """

        # Collect signals
        sentiment = await self.sentiment.analyze(new_message.content)
        keywords = self.keywords.match(new_message.content)
        patterns = self.patterns.detect(conversation)
        context = self.context.analyze(conversation, customer, booking)

        # Update conversation sentiment history
        conversation.sentiment_history.append(sentiment)
        sentiment.trend = self.sentiment.analyze_trend(conversation.sentiment_history)
        sentiment.consecutive_negative = self._count_consecutive_negative(
            conversation.sentiment_history
        )

        # Make decision
        decision = self.decision.evaluate(
            sentiment, keywords, patterns, context
        )

        # Log for analytics
        await self._log_escalation_check(
            conversation, decision, sentiment, keywords, patterns, context
        )

        return decision

    def _count_consecutive_negative(
        self,
        history: List[SentimentSignal]
    ) -> int:
        """Count consecutive high-frustration messages."""
        count = 0
        for signal in reversed(history):
            if signal.frustration > 0.6:
                count += 1
            else:
                break
        return count
```

---

## Escalation Responses

### Agent Response Templates

```python
ESCALATION_RESPONSES = {
    EscalationAction.OFFER_HUMAN: (
        "I want to make sure you get the help you need. "
        "Would you like me to connect you with one of our specialists?"
    ),

    EscalationAction.ESCALATE_HUMAN: (
        "I understand this is important. Let me connect you with "
        "one of our specialists who can help you better."
    ),

    EscalationAction.TRANSFER_COMPLAINTS: (
        "I'm going to connect you with our customer care team "
        "who are better equipped to help with this situation."
    ),

    EscalationAction.TRANSFER_VIP: (
        "Let me connect you with your personal concierge "
        "who can provide more personalized assistance."
    )
}


async def handle_escalation_decision(
    decision: EscalationDecision,
    conversation: Conversation,
    channel: Channel
) -> Optional[str]:
    """Handle escalation decision and return response if needed."""

    if decision.action == EscalationAction.CONTINUE:
        return None

    if decision.action == EscalationAction.TRANSFER_COMPLAINTS:
        await transfer_to_agent(conversation, "complaints")
        # For chat/email, response is internal
        # For voice (VAPI), this triggers squad transfer
        return ESCALATION_RESPONSES[decision.action]

    if decision.action == EscalationAction.TRANSFER_VIP:
        await transfer_to_agent(conversation, "vip_concierge")
        return ESCALATION_RESPONSES[decision.action]

    if decision.action in [EscalationAction.OFFER_HUMAN, EscalationAction.ESCALATE_HUMAN]:
        # Create ticket for human agent
        ticket = await create_escalation_ticket(
            conversation=conversation,
            reason=decision.reason,
            urgency=decision.urgency
        )

        # Mark conversation as escalated
        conversation.status = "escalated"
        conversation.escalation_ticket_id = ticket.id

        return ESCALATION_RESPONSES[decision.action]
```
