# Conversation Context

## Overview

Conversation context manages the state of active conversations, including message history, identified entities, current booking context, and session data. It enables coherent multi-turn conversations across all channels.

---

## Context Data Model

### Session State

```python
@dataclass
class ConversationSession:
    """
    Complete state of an active conversation.
    """
    # Identifiers
    session_id: str
    conversation_id: UUID
    tenant_id: UUID

    # Channel info
    channel: Channel
    channel_metadata: Dict[str, Any]  # Channel-specific data

    # Customer identification
    customer: Optional[CustomerProfile]
    is_authenticated: bool

    # Current context
    current_booking: Optional[BookingContext]
    mentioned_flights: List[FlightReference]
    mentioned_dates: List[DateReference]

    # Conversation state
    current_agent: AgentType
    messages: List[Message]
    tools_used: List[ToolCall]

    # Sentiment tracking
    sentiment_history: List[SentimentScore]
    current_sentiment: SentimentScore

    # Timing
    started_at: datetime
    last_activity: datetime
    timeout_at: datetime

    # Flags
    awaiting_input: bool
    pending_confirmation: Optional[PendingAction]
    escalated: bool


class Channel(Enum):
    VOICE = "voice"
    CHAT = "chat"
    EMAIL = "email"
    SMS = "sms"


class AgentType(Enum):
    MAIN_SUPPORT = "main_support"
    COMPLAINTS = "complaints"
    VIP_CONCIERGE = "vip_concierge"
```

### Entity References

```python
@dataclass
class BookingContext:
    """
    Current booking being discussed.
    """
    pnr: str
    booking: Booking
    passengers: List[Passenger]
    flights: List[Flight]

    # What aspect is being discussed
    focus: Optional[str]  # 'seats', 'dates', 'cancel', etc.


@dataclass
class FlightReference:
    """
    A flight mentioned in conversation.
    """
    flight_number: str
    date: Optional[date]
    mentioned_at: datetime
    resolved: bool  # Did we find actual flight?
    flight_id: Optional[UUID]


@dataclass
class DateReference:
    """
    A date mentioned in conversation.
    """
    raw_text: str           # "tomorrow", "next Tuesday"
    resolved_date: date     # Actual date
    mentioned_at: datetime


@dataclass
class PendingAction:
    """
    Action awaiting customer confirmation.
    """
    action_type: str        # 'book', 'cancel', 'modify'
    description: str
    data: Dict[str, Any]
    expires_at: datetime
```

---

## Session Management

### Session Lifecycle

```
┌──────────────────┐
│  SESSION START   │
│                  │
│  • New message   │
│  • Identify      │
│    tenant        │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│ CUSTOMER LOOKUP  │
│                  │
│  • Match phone/  │
│    email         │
│  • Load history  │
│  • Load memories │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│ ACTIVE SESSION   │◄──────────────┐
│                  │               │
│  • Process msgs  │               │
│  • Track state   │               │
│  • Update ctx    │               │
└────────┬─────────┘               │
         │                         │
         │ ◄── New message ────────┘
         │
         ▼ (Timeout or resolved)
┌──────────────────┐
│  SESSION END     │
│                  │
│  • Save summary  │
│  • Extract       │
│    memories      │
│  • Update DB     │
└──────────────────┘
```

### Session Store (Redis)

```python
class SessionStore:
    """
    Redis-based session storage.
    """

    def __init__(self, redis: Redis):
        self.redis = redis
        self.session_ttl = 3600  # 1 hour default

    def _session_key(self, session_id: str) -> str:
        return f"session:{session_id}"

    async def create_session(
        self,
        tenant_id: UUID,
        channel: Channel,
        customer_identifier: str
    ) -> ConversationSession:
        """Create a new session."""

        session_id = str(uuid4())

        session = ConversationSession(
            session_id=session_id,
            conversation_id=uuid4(),
            tenant_id=tenant_id,
            channel=channel,
            channel_metadata={},
            customer=None,
            is_authenticated=False,
            current_booking=None,
            mentioned_flights=[],
            mentioned_dates=[],
            current_agent=AgentType.MAIN_SUPPORT,
            messages=[],
            tools_used=[],
            sentiment_history=[],
            current_sentiment=SentimentScore(neutral=1.0),
            started_at=datetime.utcnow(),
            last_activity=datetime.utcnow(),
            timeout_at=datetime.utcnow() + timedelta(hours=1),
            awaiting_input=False,
            pending_confirmation=None,
            escalated=False
        )

        await self._save_session(session)
        return session

    async def get_session(self, session_id: str) -> Optional[ConversationSession]:
        """Retrieve session by ID."""

        key = self._session_key(session_id)
        data = await self.redis.get(key)

        if not data:
            return None

        return ConversationSession(**json.loads(data))

    async def update_session(self, session: ConversationSession):
        """Update session state."""

        session.last_activity = datetime.utcnow()
        await self._save_session(session)

    async def _save_session(self, session: ConversationSession):
        """Save session to Redis."""

        key = self._session_key(session.session_id)
        data = json.dumps(session, default=str)
        await self.redis.setex(key, self.session_ttl, data)

    async def end_session(self, session_id: str):
        """End and cleanup session."""

        session = await self.get_session(session_id)
        if session:
            # Persist to database
            await self._persist_conversation(session)
            # Remove from Redis
            await self.redis.delete(self._session_key(session_id))
```

---

## Context Updates

### Adding Messages

```python
async def add_message(
    session: ConversationSession,
    role: str,
    content: str,
    channel: Channel
) -> Message:
    """Add a message to the conversation."""

    message = Message(
        id=uuid4(),
        conversation_id=session.conversation_id,
        role=role,
        content=content,
        channel=channel.value,
        created_at=datetime.utcnow()
    )

    session.messages.append(message)

    # Extract entities from message
    if role == "customer":
        await extract_and_update_entities(session, content)

    # Update sentiment
    if role == "customer":
        sentiment = await analyze_sentiment(content)
        session.sentiment_history.append(sentiment)
        session.current_sentiment = sentiment

    return message
```

### Entity Extraction

```python
async def extract_and_update_entities(
    session: ConversationSession,
    message: str
):
    """Extract entities from customer message and update context."""

    # Extract flight references
    flight_pattern = r'\b([A-Z]{2})\s?(\d{1,4})\b'
    matches = re.findall(flight_pattern, message.upper())
    for airline, number in matches:
        flight_ref = FlightReference(
            flight_number=f"{airline}{number}",
            date=None,  # Try to infer from context
            mentioned_at=datetime.utcnow(),
            resolved=False,
            flight_id=None
        )
        session.mentioned_flights.append(flight_ref)

    # Extract date references
    date_refs = parse_date_references(message)
    for raw, resolved in date_refs:
        session.mentioned_dates.append(DateReference(
            raw_text=raw,
            resolved_date=resolved,
            mentioned_at=datetime.utcnow()
        ))

    # Extract PNR if mentioned
    pnr_pattern = r'\b([A-Z0-9]{6})\b'
    pnr_matches = re.findall(pnr_pattern, message.upper())
    for pnr in pnr_matches:
        if looks_like_pnr(pnr):
            # Try to load booking
            booking = await lookup_booking(pnr, session.tenant_id)
            if booking:
                session.current_booking = BookingContext(
                    pnr=pnr,
                    booking=booking,
                    passengers=booking.passengers,
                    flights=[s.flight for s in booking.segments]
                )
```

### Date Parsing

```python
def parse_date_references(text: str) -> List[Tuple[str, date]]:
    """
    Parse natural language date references.
    """
    today = date.today()
    references = []

    # Relative dates
    patterns = {
        r'\btoday\b': today,
        r'\btomorrow\b': today + timedelta(days=1),
        r'\byesterday\b': today - timedelta(days=1),
        r'\bnext week\b': today + timedelta(weeks=1),
        r'\bnext month\b': today + timedelta(days=30),
    }

    for pattern, resolved in patterns.items():
        if re.search(pattern, text.lower()):
            match = re.search(pattern, text.lower())
            references.append((match.group(), resolved))

    # Day names
    days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
    for i, day in enumerate(days):
        if f"next {day}" in text.lower():
            days_ahead = (i - today.weekday()) % 7 or 7
            days_ahead += 7  # "next" means the one after this week
            references.append((f"next {day}", today + timedelta(days=days_ahead)))
        elif day in text.lower():
            days_ahead = (i - today.weekday()) % 7 or 7
            references.append((day, today + timedelta(days=days_ahead)))

    # Explicit dates (March 15, 2024 or 3/15/24)
    # ... additional date parsing logic

    return references
```

---

## Context for AI Agents

### Building Agent Context

```python
def build_agent_context(session: ConversationSession) -> str:
    """
    Build context string for AI agent.
    """

    sections = []

    # Customer info
    if session.customer:
        sections.append(f"""**Customer:**
- Name: {session.customer.name}
- Loyalty: {session.customer.loyalty_tier or 'Standard'}
- Phone: {session.customer.phone}""")

    # Current booking
    if session.current_booking:
        b = session.current_booking
        flights = ", ".join([f.flight_number for f in b.flights])
        sections.append(f"""**Current Booking ({b.pnr}):**
- Flights: {flights}
- Passengers: {len(b.passengers)}
- Status: {b.booking.status.value}""")

    # Recent entities
    if session.mentioned_flights:
        recent = session.mentioned_flights[-3:]
        sections.append(f"""**Mentioned Flights:**
{chr(10).join([f'- {f.flight_number}' for f in recent])}""")

    if session.mentioned_dates:
        recent = session.mentioned_dates[-3:]
        sections.append(f"""**Mentioned Dates:**
{chr(10).join([f'- {d.raw_text} ({d.resolved_date})' for d in recent])}""")

    # Pending action
    if session.pending_confirmation:
        p = session.pending_confirmation
        sections.append(f"""**Awaiting Confirmation:**
{p.description}""")

    # Sentiment
    if session.sentiment_history:
        avg_frustration = sum(s.frustration for s in session.sentiment_history[-5:]) / min(5, len(session.sentiment_history))
        if avg_frustration > 0.6:
            sections.append("**Note:** Customer showing signs of frustration. Be empathetic.")

    return "\n\n".join(sections) if sections else "No prior context."
```

### Conversation History Format

```python
def format_conversation_history(
    messages: List[Message],
    max_messages: int = 20
) -> List[Dict[str, str]]:
    """
    Format messages for LLM context.
    """

    recent = messages[-max_messages:]

    formatted = []
    for msg in recent:
        if msg.role == "customer":
            formatted.append({"role": "user", "content": msg.content})
        elif msg.role == "agent":
            formatted.append({"role": "assistant", "content": msg.content})
        # System messages can be included or filtered

    return formatted
```

---

## Cross-Channel Continuity

### Session Resumption

```python
async def find_or_create_session(
    tenant_id: UUID,
    channel: Channel,
    customer_identifier: str  # Phone or email
) -> ConversationSession:
    """
    Find active session or create new one.
    """

    # First, try to find customer
    customer = await find_customer(tenant_id, customer_identifier)

    if customer:
        # Look for active session for this customer
        active_session = await find_active_session(tenant_id, customer.id)

        if active_session:
            # Resume existing session
            if active_session.channel != channel:
                # Channel switch - log it
                active_session.channel = channel
                active_session.messages.append(Message(
                    role="system",
                    content=f"Customer switched to {channel.value} channel"
                ))
            return active_session

    # Create new session
    session = await session_store.create_session(
        tenant_id=tenant_id,
        channel=channel,
        customer_identifier=customer_identifier
    )

    if customer:
        session.customer = customer
        # Load customer context
        session.customer_context = await load_customer_context(
            tenant_id, customer.id
        )

    return session
```

### Channel-Specific Metadata

```python
# Voice (VAPI)
session.channel_metadata = {
    "call_id": "vapi_call_123",
    "caller_number": "+1234567890",
    "vapi_assistant": "main_support"
}

# Chat (WebSocket)
session.channel_metadata = {
    "socket_id": "ws_abc123",
    "user_agent": "Mozilla/5.0...",
    "page_url": "https://airline.com/support"
}

# Email
session.channel_metadata = {
    "email_thread_id": "thread_xyz",
    "subject": "Re: Flight delay question",
    "from_address": "customer@email.com"
}

# SMS
session.channel_metadata = {
    "twilio_sid": "SM123...",
    "from_number": "+1234567890"
}
```

---

## Session Timeout & Cleanup

### Timeout Handling

```python
async def check_session_timeout(session: ConversationSession):
    """
    Check if session has timed out.
    """

    now = datetime.utcnow()

    # Check inactivity
    inactive_minutes = (now - session.last_activity).total_seconds() / 60

    timeout_minutes = {
        Channel.VOICE: 2,       # Short timeout for voice
        Channel.CHAT: 30,       # Longer for chat
        Channel.EMAIL: 1440,    # 24 hours for email
        Channel.SMS: 60         # 1 hour for SMS
    }

    if inactive_minutes > timeout_minutes[session.channel]:
        await end_session_with_summary(session)
        return True

    return False
```

### Session Cleanup

```python
async def end_session_with_summary(session: ConversationSession):
    """
    End session and persist summary.
    """

    # Generate summary
    summary = await generate_conversation_summary(session.messages)

    # Save to database
    conversation = Conversation(
        id=session.conversation_id,
        tenant_id=session.tenant_id,
        customer_id=session.customer.id if session.customer else None,
        channel=session.channel.value,
        status="resolved" if not session.escalated else "escalated",
        current_agent=session.current_agent.value,
        started_at=session.started_at,
        ended_at=datetime.utcnow(),
        summary=summary,
        message_count=len(session.messages)
    )
    await db.insert(conversation)

    # Save messages
    for msg in session.messages:
        msg.conversation_id = conversation.id
        await db.insert(msg)

    # Extract and save memories
    if session.customer:
        await extract_and_save_memories(session)

    # Remove from Redis
    await session_store.end_session(session.session_id)
```
