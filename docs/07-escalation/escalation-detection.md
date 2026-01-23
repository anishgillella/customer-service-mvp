# Escalation Detection

## Overview

The escalation detection system uses LLM-based analysis to monitor conversations for signals indicating the need to transfer to a human agent or different AI persona. This approach leverages the LLM's ability to understand context, nuance, and sentiment—catching subtle signals that rule-based systems miss.

---

## Detection Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     LLM-BASED ESCALATION DETECTION                           │
│                                                                              │
│   ┌───────────────────────────────────────────────────────────────────┐    │
│   │                    LLM ANALYSIS ENGINE                             │    │
│   │                                                                    │    │
│   │   ┌─────────────────────────────────────────────────────────────┐ │    │
│   │   │              UNIFIED CONTEXT + SENTIMENT ANALYSIS            │ │    │
│   │   │                                                              │ │    │
│   │   │  ┌─────────────────┐       ┌─────────────────┐              │ │    │
│   │   │  │   SENTIMENT     │       │    CONTEXT      │              │ │    │
│   │   │  │   Frustration   │       │   Complexity    │              │ │    │
│   │   │  │   Anger         │       │   Urgency       │              │ │    │
│   │   │  │   Trajectory    │       │   VIP Status    │              │ │    │
│   │   │  │   Sarcasm       │       │   Issue Type    │              │ │    │
│   │   │  └────────┬────────┘       └────────┬────────┘              │ │    │
│   │   │           │                         │                        │ │    │
│   │   │           └────────────┬────────────┘                        │ │    │
│   │   │                        ▼                                     │ │    │
│   │   │              ┌─────────────────┐                             │ │    │
│   │   │              │  ESCALATION     │                             │ │    │
│   │   │              │  RECOMMENDATION │                             │ │    │
│   │   │              └─────────────────┘                             │ │    │
│   │   │                                                              │ │    │
│   │   └─────────────────────────────────────────────────────────────┘ │    │
│   │                                                                    │    │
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

## Why LLM-Only Detection?

| Approach | Pros | Cons |
|----------|------|------|
| **Keyword Matching** | Fast, predictable | Misses nuance, false positives |
| **LLM-Based** | Understands context, sarcasm, implicit frustration | Slightly slower, requires tuning |

**Examples where LLM excels:**
- `"Oh, this is just great service"` → Detects sarcasm (negative sentiment)
- `"I've been on hold for 2 hours"` → Understands implicit frustration
- `"My lawyer will hear about this"` → Context determines severity
- `"Never mind, forget it"` → Detects resignation/giving up

---

## Unified Analysis Engine

### Core Analyzer

```python
from dataclasses import dataclass
from typing import Optional, List
from enum import Enum


@dataclass
class EscalationAnalysis:
    """
    Unified LLM analysis result for escalation detection.
    """
    # Sentiment scores (0-1)
    frustration: float
    anger: float
    urgency: float
    satisfaction: float

    # Sentiment trajectory
    sentiment_trend: str          # 'improving', 'stable', 'declining'
    consecutive_negative: int     # Count of negative messages in a row

    # Context understanding
    issue_complexity: str         # 'simple', 'moderate', 'complex', 'beyond_ai'
    customer_intent: str          # 'inquiry', 'complaint', 'demand', 'threat'
    wants_human: bool             # Did they express desire for human?
    time_sensitive: bool          # Is there urgency (same-day travel, etc)?

    # Recommendation
    should_escalate: bool
    escalation_type: str          # 'none', 'complaints_agent', 'vip_agent', 'human'
    confidence: float             # 0-1 confidence in recommendation
    reasoning: str                # Why this recommendation


class EscalationAnalyzer:
    """
    LLM-based escalation analysis engine.
    Uses context + sentiment together for holistic understanding.
    """

    def __init__(self, llm_client, config: "EscalationConfig"):
        self.llm = llm_client
        self.config = config

    async def analyze(
        self,
        conversation: "Conversation",
        customer: Optional["Customer"] = None,
        booking: Optional["Booking"] = None
    ) -> EscalationAnalysis:
        """
        Analyze conversation for escalation signals.
        Single LLM call for unified context + sentiment analysis.
        """

        # Build context for LLM
        context = self._build_analysis_context(
            conversation, customer, booking
        )

        prompt = self._build_analysis_prompt(context)

        response = await self.llm.chat.completions.create(
            model="google/gemini-2.5-flash",  # Fast model for real-time analysis
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.1  # Low temperature for consistent analysis
        )

        result = json.loads(response.choices[0].message.content)

        return EscalationAnalysis(
            frustration=result["sentiment"]["frustration"],
            anger=result["sentiment"]["anger"],
            urgency=result["sentiment"]["urgency"],
            satisfaction=result["sentiment"]["satisfaction"],
            sentiment_trend=result["sentiment"]["trend"],
            consecutive_negative=result["sentiment"]["consecutive_negative"],
            issue_complexity=result["context"]["complexity"],
            customer_intent=result["context"]["intent"],
            wants_human=result["context"]["wants_human"],
            time_sensitive=result["context"]["time_sensitive"],
            should_escalate=result["recommendation"]["should_escalate"],
            escalation_type=result["recommendation"]["type"],
            confidence=result["recommendation"]["confidence"],
            reasoning=result["recommendation"]["reasoning"]
        )

    def _build_analysis_context(
        self,
        conversation: "Conversation",
        customer: Optional["Customer"],
        booking: Optional["Booking"]
    ) -> dict:
        """Build context object for analysis prompt."""

        # Recent conversation (last 10 messages for context)
        recent_messages = conversation.messages[-10:]
        transcript = "\n".join([
            f"{m.role.upper()}: {m.content}"
            for m in recent_messages
        ])

        # Customer context
        customer_context = {}
        if customer:
            customer_context = {
                "loyalty_tier": customer.loyalty_tier,
                "lifetime_value": customer.lifetime_value,
                "previous_complaints": customer.complaint_count,
                "is_vip": customer.loyalty_tier in ["gold", "platinum"]
            }

        # Booking context
        booking_context = {}
        if booking:
            hours_until_departure = None
            if booking.segments:
                departure = booking.segments[0].flight.departure_time
                hours_until = (departure - datetime.utcnow()).total_seconds() / 3600
                hours_until_departure = max(0, hours_until)

            booking_context = {
                "total_value": float(booking.total_price),
                "hours_until_departure": hours_until_departure,
                "has_disruption": booking.has_disruption,
                "passenger_count": len(booking.passengers)
            }

        return {
            "transcript": transcript,
            "message_count": len(conversation.messages),
            "customer": customer_context,
            "booking": booking_context,
            "current_agent": conversation.current_agent
        }

    def _build_analysis_prompt(self, context: dict) -> str:
        """Build the analysis prompt."""

        return f"""Analyze this customer support conversation for escalation needs.

## Conversation Transcript
{context['transcript']}

## Context
- Total messages in conversation: {context['message_count']}
- Current agent: {context['current_agent']}
- Customer info: {json.dumps(context['customer']) if context['customer'] else 'Unknown'}
- Booking info: {json.dumps(context['booking']) if context['booking'] else 'No active booking'}

## Analysis Required

Provide a JSON response with:

```json
{{
  "sentiment": {{
    "frustration": 0.0-1.0,
    "anger": 0.0-1.0,
    "urgency": 0.0-1.0,
    "satisfaction": 0.0-1.0,
    "trend": "improving|stable|declining",
    "consecutive_negative": <int>
  }},
  "context": {{
    "complexity": "simple|moderate|complex|beyond_ai",
    "intent": "inquiry|complaint|demand|threat",
    "wants_human": true|false,
    "time_sensitive": true|false
  }},
  "recommendation": {{
    "should_escalate": true|false,
    "type": "none|complaints_agent|vip_agent|human",
    "confidence": 0.0-1.0,
    "reasoning": "Brief explanation"
  }}
}}
```

## Guidelines

**Escalate to HUMAN when:**
- Customer explicitly requests human agent
- Legal threats or safety concerns
- Issue is beyond AI capability (complex compensation, disputes)
- Customer is extremely upset (anger > 0.8) and not improving
- Customer has given up/resigned tone

**Transfer to COMPLAINTS AGENT when:**
- Customer is frustrated but not furious
- Issue involves compensation or complaints
- Sentiment is declining over conversation

**Transfer to VIP AGENT when:**
- Customer is gold/platinum tier
- High-value booking (>$5000)
- Customer deserves premium service

**Continue with current agent when:**
- Normal inquiry
- Customer is satisfied or neutral
- Issue is being handled appropriately

Consider nuance: sarcasm, resignation, implicit frustration. Look at trajectory, not just current state."""
```

---

## Sentiment Tracking

### Conversation Sentiment History

```python
class SentimentTracker:
    """
    Tracks sentiment across conversation for trend analysis.
    """

    def __init__(self):
        self.history: List[SentimentSnapshot] = []

    def add_snapshot(self, analysis: EscalationAnalysis):
        """Add sentiment snapshot from analysis."""

        self.history.append(SentimentSnapshot(
            timestamp=datetime.utcnow(),
            frustration=analysis.frustration,
            anger=analysis.anger,
            satisfaction=analysis.satisfaction
        ))

    def get_trend(self) -> str:
        """Calculate sentiment trend over recent messages."""

        if len(self.history) < 3:
            return "stable"

        recent = self.history[-5:]
        first_half = recent[:len(recent)//2]
        second_half = recent[len(recent)//2:]

        avg_first = sum(s.frustration for s in first_half) / len(first_half)
        avg_second = sum(s.frustration for s in second_half) / len(second_half)

        if avg_second > avg_first + 0.15:
            return "declining"
        elif avg_second < avg_first - 0.15:
            return "improving"
        return "stable"

    def consecutive_negative_count(self) -> int:
        """Count consecutive high-frustration messages."""

        count = 0
        for snapshot in reversed(self.history):
            if snapshot.frustration > 0.6:
                count += 1
            else:
                break
        return count


@dataclass
class SentimentSnapshot:
    timestamp: datetime
    frustration: float
    anger: float
    satisfaction: float
```

---

## Context-Aware Escalation

### Issue Complexity Assessment

```python
ISSUE_COMPLEXITY_MATRIX = {
    # Simple issues - AI can handle
    "simple": [
        "flight_status_check",
        "booking_lookup",
        "check_in_help",
        "seat_selection",
        "baggage_allowance_info"
    ],

    # Moderate - AI can handle with care
    "moderate": [
        "booking_modification",
        "seat_upgrade_request",
        "special_assistance",
        "loyalty_point_inquiry"
    ],

    # Complex - AI should be cautious, may need human
    "complex": [
        "delay_compensation",
        "lost_baggage_claim",
        "refund_request",
        "booking_dispute"
    ],

    # Beyond AI - Should escalate to human
    "beyond_ai": [
        "eu261_compensation_claim",
        "legal_dispute",
        "discrimination_complaint",
        "medical_emergency",
        "unaccompanied_minor_issue",
        "death_related_rebooking",
        "security_incident"
    ]
}
```

### VIP Detection

```python
class VIPDetector:
    """
    Determines if customer warrants VIP treatment.
    """

    VIP_CRITERIA = {
        "loyalty_tiers": ["gold", "platinum"],
        "lifetime_value_threshold": 50000,  # USD
        "booking_value_threshold": 5000,    # USD
    }

    def is_vip(
        self,
        customer: Optional["Customer"],
        booking: Optional["Booking"]
    ) -> bool:
        """Check if customer qualifies for VIP treatment."""

        if customer:
            if customer.loyalty_tier in self.VIP_CRITERIA["loyalty_tiers"]:
                return True
            if customer.lifetime_value > self.VIP_CRITERIA["lifetime_value_threshold"]:
                return True

        if booking:
            if booking.total_price > self.VIP_CRITERIA["booking_value_threshold"]:
                return True

        return False
```

---

## Decision Engine

### Escalation Decision Making

```python
class EscalationDecisionEngine:
    """
    Makes final escalation decision based on LLM analysis.
    """

    def __init__(self, config: "EscalationConfig"):
        self.config = config

    def decide(
        self,
        analysis: EscalationAnalysis,
        is_vip: bool
    ) -> EscalationDecision:
        """Make escalation decision from analysis."""

        # Trust LLM recommendation if confidence is high
        if analysis.confidence > 0.8:
            return EscalationDecision(
                action=self._map_type_to_action(analysis.escalation_type),
                urgency=self._determine_urgency(analysis),
                reason=analysis.reasoning,
                confidence=analysis.confidence
            )

        # Apply business rules for edge cases
        return self._apply_business_rules(analysis, is_vip)

    def _map_type_to_action(self, escalation_type: str) -> EscalationAction:
        """Map LLM escalation type to action."""

        mapping = {
            "none": EscalationAction.CONTINUE,
            "complaints_agent": EscalationAction.TRANSFER_COMPLAINTS,
            "vip_agent": EscalationAction.TRANSFER_VIP,
            "human": EscalationAction.ESCALATE_HUMAN
        }
        return mapping.get(escalation_type, EscalationAction.CONTINUE)

    def _determine_urgency(self, analysis: EscalationAnalysis) -> str:
        """Determine urgency level."""

        if analysis.anger > 0.8 or analysis.time_sensitive:
            return "immediate"
        elif analysis.frustration > 0.7:
            return "high"
        elif analysis.frustration > 0.5:
            return "medium"
        return "low"

    def _apply_business_rules(
        self,
        analysis: EscalationAnalysis,
        is_vip: bool
    ) -> EscalationDecision:
        """Apply business rules when LLM confidence is low."""

        # VIP always gets premium treatment
        if is_vip and analysis.frustration > 0.3:
            return EscalationDecision(
                action=EscalationAction.TRANSFER_VIP,
                urgency="medium",
                reason="VIP customer with concern",
                confidence=0.7
            )

        # High anger always escalates
        if analysis.anger > 0.8:
            return EscalationDecision(
                action=EscalationAction.ESCALATE_HUMAN,
                urgency="high",
                reason="High customer anger detected",
                confidence=0.9
            )

        # Declining sentiment over time
        if (analysis.sentiment_trend == "declining" and
            analysis.consecutive_negative >= 3):
            return EscalationDecision(
                action=EscalationAction.OFFER_HUMAN,
                urgency="medium",
                reason="Sentiment declining, multiple negative messages",
                confidence=0.6
            )

        # Default: continue with AI
        return EscalationDecision(
            action=EscalationAction.CONTINUE,
            urgency="low",
            reason="Normal conversation flow",
            confidence=0.5
        )


class EscalationAction(Enum):
    CONTINUE = "continue"                       # Keep with current agent
    TRANSFER_COMPLAINTS = "transfer_complaints" # Move to Complaints Agent
    TRANSFER_VIP = "transfer_vip"              # Move to VIP Agent
    OFFER_HUMAN = "offer_human"                # Offer human but don't force
    ESCALATE_HUMAN = "escalate_human"          # Immediately escalate


@dataclass
class EscalationDecision:
    action: EscalationAction
    urgency: str           # 'immediate', 'high', 'medium', 'low'
    reason: str
    confidence: float
```

---

## Real-Time Integration

### Escalation Monitor

```python
class EscalationMonitor:
    """
    Monitors conversations in real-time for escalation needs.
    Integrates with conversation flow.
    """

    def __init__(
        self,
        analyzer: EscalationAnalyzer,
        decision_engine: EscalationDecisionEngine,
        vip_detector: VIPDetector,
        sentiment_tracker: SentimentTracker
    ):
        self.analyzer = analyzer
        self.decision_engine = decision_engine
        self.vip_detector = vip_detector
        self.sentiment_tracker = sentiment_tracker

    async def check_escalation(
        self,
        conversation: "Conversation",
        customer: Optional["Customer"] = None,
        booking: Optional["Booking"] = None
    ) -> EscalationDecision:
        """
        Check if escalation is needed.
        Called after each customer message.
        """

        # Run LLM analysis
        analysis = await self.analyzer.analyze(
            conversation, customer, booking
        )

        # Update sentiment tracking
        self.sentiment_tracker.add_snapshot(analysis)

        # Check VIP status
        is_vip = self.vip_detector.is_vip(customer, booking)

        # Make decision
        decision = self.decision_engine.decide(analysis, is_vip)

        # Log for analytics
        await self._log_check(conversation, analysis, decision)

        return decision

    async def _log_check(
        self,
        conversation: "Conversation",
        analysis: EscalationAnalysis,
        decision: EscalationDecision
    ):
        """Log escalation check for analytics."""

        await analytics.track_event(
            event="escalation_check",
            properties={
                "conversation_id": str(conversation.id),
                "frustration": analysis.frustration,
                "anger": analysis.anger,
                "sentiment_trend": analysis.sentiment_trend,
                "decision_action": decision.action.value,
                "decision_confidence": decision.confidence,
                "reasoning": decision.reason
            }
        )
```

---

## Escalation Responses

### Response Templates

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


async def handle_escalation(
    decision: EscalationDecision,
    conversation: "Conversation",
    channel: "Channel"
) -> Optional[str]:
    """Handle escalation decision and return response if needed."""

    if decision.action == EscalationAction.CONTINUE:
        return None

    # Create ticket for tracking
    if decision.action in [EscalationAction.OFFER_HUMAN, EscalationAction.ESCALATE_HUMAN]:
        ticket = await create_escalation_ticket(
            conversation=conversation,
            reason=decision.reason,
            urgency=decision.urgency
        )
        conversation.escalation_ticket_id = ticket.id

    # Handle transfer
    if decision.action == EscalationAction.TRANSFER_COMPLAINTS:
        await transfer_to_agent(conversation, "complaints")
    elif decision.action == EscalationAction.TRANSFER_VIP:
        await transfer_to_agent(conversation, "vip_concierge")
    elif decision.action == EscalationAction.ESCALATE_HUMAN:
        conversation.status = "escalated"

    return ESCALATION_RESPONSES.get(decision.action)
```

---

## Configuration

### Escalation Config

```python
@dataclass
class EscalationConfig:
    """Configuration for escalation detection."""

    # Thresholds (used when LLM confidence is low)
    frustration_threshold: float = 0.7
    anger_threshold: float = 0.8
    consecutive_negative_threshold: int = 3

    # VIP settings
    vip_frustration_threshold: float = 0.3  # Lower threshold for VIPs

    # Model settings
    analysis_model: str = "google/gemini-2.5-flash"
    analysis_temperature: float = 0.1

    # Logging
    log_all_checks: bool = True
```
