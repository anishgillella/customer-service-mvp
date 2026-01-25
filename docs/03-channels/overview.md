# Channels Overview

## Introduction

The platform supports three communication channels, each optimized for different customer interaction scenarios. All channels share the same AI agents, tools, and context management - only the delivery mechanism differs.

---

## Channel Stack (Development)

| Channel | Technology | Cost | Purpose |
|---------|------------|------|---------|
| **Voice** | VAPI | Free tier ($10 credits) | Inbound/outbound calls |
| **Chat** | Custom Widget + WebSocket | $0 | Real-time web chat |
| **Email** | Resend API | Free tier | Async support, confirmations |

**Note:** This is a development stack. For production, consider paid VAPI and Resend tiers.

---

## Architecture

```
+-----------------------------------------------------------------------------+
|                              CUSTOMERS                                       |
|                                                                              |
|   Phone Call           Web Chat            Email                            |
|                                                                              |
+-------+-----------------+-----------------+----------------------------------+
        |                 |                 |
        v                 v                 v
+---------------+ +---------------+ +---------------+
|     VAPI      | |   WebSocket   | |  Resend API   |
|               | |   Server      | |               |
| - Deepgram    | |               | | - Inbound     |
| - ElevenLabs  | | - Real-time   | | - Outbound    |
| - Squads      | | - Typing      | | - HTML emails |
+-------+-------+ +-------+-------+ +-------+-------+
        |                 |                 |
        +-----------------+--------+--------+
                                   |
                                   v
+-----------------------------------------------------------------------------+
|                         UNIFIED MESSAGE ROUTER                               |
|                                                                              |
|   - Normalize all messages to common format                                 |
|   - Identify tenant and customer                                            |
|   - Maintain cross-channel conversation state                               |
|   - Route to AI orchestration layer                                         |
|                                                                              |
+-----------------------------------------------------------------------------+
                                   |
                                   v
+-----------------------------------------------------------------------------+
|                         AI ORCHESTRATION                                     |
|                                                                              |
|   Same agents, tools, and logic for ALL channels                            |
|                                                                              |
+-----------------------------------------------------------------------------+
```

---

## Channel Characteristics

| Aspect | Voice | Chat | Email |
|--------|-------|------|-------|
| **Latency** | Real-time | Real-time | Async (minutes) |
| **Session** | Single call | Persistent | Thread-based |
| **Rich Content** | Audio only | Text, images, buttons | Full HTML, attachments |
| **Agent Handoff** | VAPI Squads | Internal routing | N/A |
| **Best For** | Complex issues, urgent | General support | Detailed issues, docs |

---

## Unified Message Format

All channels convert to a common message format:

```python
@dataclass
class UnifiedMessage:
    """
    Common message format across all channels.
    """
    # Identity
    id: str                          # Unique message ID
    conversation_id: str             # Conversation thread
    tenant_id: str                   # Which tenant

    # Source
    channel: str                     # 'voice', 'chat', 'email'
    direction: str                   # 'inbound', 'outbound'

    # Customer
    customer_id: Optional[str]       # If identified
    customer_identifier: str         # Phone, email, or session ID

    # Content
    content: str                     # Text content
    content_type: str                # 'text', 'audio_transcript', 'html'
    attachments: List[Attachment]    # Files, images

    # Metadata
    timestamp: datetime
    metadata: Dict[str, Any]         # Channel-specific data

    # For replies
    reply_to: Optional[str]          # Original message ID


@dataclass
class Attachment:
    id: str
    filename: str
    content_type: str                # MIME type
    size: int                        # Bytes
    url: str                         # Download URL
```

---

## Channel Selection Logic

### When Customers Reach Out

| Channel | Common Scenarios |
|---------|------------------|
| **Voice** | Urgent issues, complex problems, older demographics |
| **Chat** | Quick questions, browsing website, tech-savvy users |
| **Email** | Detailed complaints, documentation needed, non-urgent |

### When We Reach Out (Proactive)

| Scenario | Primary Channel | Fallback |
|----------|-----------------|----------|
| Flight delay (< 2 hours) | Email | - |
| Flight cancellation | Voice call | Email |
| Gate change | Email | - |
| Check-in reminder | Email | - |
| Boarding reminder | Email | - |
| Booking confirmation | Email | - |
| Compensation offer | Email | Voice call |

---

## Cross-Channel Continuity

Customers can switch channels mid-conversation:

```
1. Customer calls about delay         [Voice - VAPI]
2. Agent offers to send details
3. Email sent with options            [Email - Resend]
4. Customer replies to email          [Email - Resend]
5. Conversation continues seamlessly
```

### Implementation

```python
class ConversationManager:
    """
    Manages conversations across channels.
    """

    async def get_or_create_conversation(
        self,
        tenant_id: str,
        customer_identifier: str,
        channel: str
    ) -> Conversation:
        """
        Find existing conversation or create new one.
        Links conversations across channels for same customer.
        """

        # Try to find customer by identifier (phone, email)
        customer = await self.find_customer(tenant_id, customer_identifier)

        if customer:
            # Check for active conversation (last 24 hours)
            active_conv = await self.find_active_conversation(
                tenant_id=tenant_id,
                customer_id=customer.id,
                max_age_hours=24
            )

            if active_conv:
                # Continue existing conversation on new channel
                await self.log_channel_switch(active_conv.id, channel)
                return active_conv

        # Create new conversation
        return await self.create_conversation(
            tenant_id=tenant_id,
            customer_id=customer.id if customer else None,
            channel=channel,
            customer_identifier=customer_identifier
        )
```

---

## Tenant Channel Configuration

Each tenant can enable/disable channels:

```python
@dataclass
class TenantChannelConfig:
    """
    Per-tenant channel settings.
    """

    voice: VoiceConfig = None
    chat: ChatConfig = None
    email: EmailConfig = None


@dataclass
class VoiceConfig:
    enabled: bool = False
    phone_number: str = None          # VAPI number
    vapi_assistant_id: str = None     # VAPI assistant
    welcome_message: str = "Thank you for calling {company}. How can I help?"
    voice_id: str = "rachel"          # ElevenLabs voice
    working_hours: Dict = None        # When to accept calls


@dataclass
class ChatConfig:
    enabled: bool = True
    widget_id: str = None             # Unique widget identifier
    theme: Dict = None                # Colors, branding
    welcome_message: str = "Hi! How can I help you today?"
    position: str = "bottom-right"    # Widget position


@dataclass
class EmailConfig:
    enabled: bool = False
    inbound_address: str = None       # support@tenant.com
    resend_api_key: str = None        # Resend API key
    signature: str = None             # Email signature
    auto_reply: bool = True           # Send acknowledgment
```

---

## Response Formatting

Same AI response, formatted per channel:

### Example: Flight Delay Information

**Voice (spoken):**
```
Your flight AA123 is currently delayed by 2 hours.
The new departure time is 4:30 PM instead of 2:30 PM.
Would you like me to look at alternative flights?
```

**Chat (with buttons):**
```
Flight Status Update

Your flight **AA123** is delayed:
- Original: 2:30 PM
- New time: **4:30 PM**
- Delay: 2 hours
- Reason: Weather at destination

[View Alternatives] [Set Up Alerts] [I'm OK with this]
```

**Email (HTML):**
```html
<h2>Flight Status Update</h2>
<p>Dear John,</p>
<p>Your flight AA123 from New York (JFK) to Los Angeles (LAX)
is currently delayed:</p>

<table>
  <tr><td>Original departure:</td><td>2:30 PM</td></tr>
  <tr><td>New departure:</td><td><strong>4:30 PM</strong></td></tr>
  <tr><td>Delay:</td><td>2 hours</td></tr>
  <tr><td>Reason:</td><td>Weather conditions</td></tr>
</table>

<p><a href="...">View alternative flights</a></p>
```

---

## Error Handling by Channel

| Channel | Error Scenario | Handling |
|---------|---------------|----------|
| **Voice** | VAPI unavailable | "We're experiencing issues. Please try again or use our chat." |
| **Chat** | WebSocket disconnected | Auto-reconnect, show "Reconnecting..." |
| **Email** | Send failure | Retry 3x, then queue for manual review |

---

## Metrics by Channel

| Metric | Voice | Chat | Email |
|--------|-------|------|-------|
| First response time | < 3s | < 5s | < 1hr |
| Resolution rate target | 40% | 50% | 60% |
| Customer satisfaction | Survey after call | In-chat rating | Email survey |
| Cost per interaction | ~$0.50-1.00 | ~$0.05 | ~$0.01 |

---

## Development Setup

### Prerequisites

```bash
# Environment variables needed
VAPI_API_KEY=           # From VAPI dashboard
RESEND_API_KEY=         # From Resend dashboard
RESEND_FROM_EMAIL=      # Your verified sender email
```

### Testing Each Channel

```bash
# Voice: Use VAPI dashboard to test calls
# Chat: Open http://localhost:3000/chat
# Email: Use the email testing endpoints
```

---

## Files in This Section

| Document | Description |
|----------|-------------|
| [voice-vapi.md](./voice-vapi.md) | VAPI integration, Squads, webhooks |
| [chat-widget.md](./chat-widget.md) | WebSocket implementation, widget embedding |
| [email-channel.md](./email-channel.md) | Resend API setup, inbound/outbound |
