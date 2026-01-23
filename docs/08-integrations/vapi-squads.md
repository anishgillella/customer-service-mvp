# VAPI Integration & Squads

## Overview

VAPI provides the voice AI infrastructure, handling real-time speech-to-text (Deepgram), text-to-speech (ElevenLabs), and conversation management. The Squads feature enables seamless handoffs between different AI personas during a call.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            VAPI VOICE SYSTEM                                 │
│                                                                              │
│   ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐       │
│   │   PHONE CALL    │────►│    DEEPGRAM     │────►│   YOUR SERVER   │       │
│   │   (Inbound)     │     │    (STT)        │     │   (Webhooks)    │       │
│   └─────────────────┘     └─────────────────┘     └────────┬────────┘       │
│                                                             │                │
│                                                             ▼                │
│                                                    ┌─────────────────┐       │
│   ┌─────────────────┐     ┌─────────────────┐     │   VAPI SQUAD    │       │
│   │   SPEAKER       │◄────│   ELEVENLABS    │◄────│                 │       │
│   │   (Audio Out)   │     │   (TTS)         │     │ Main ◄──► Comp  │       │
│   └─────────────────┘     └─────────────────┘     │   │             │       │
│                                                    │   ▼             │       │
│                                                    │  VIP            │       │
│                                                    └─────────────────┘       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## VAPI Configuration

### Environment Variables

```bash
# .env
VAPI_API_KEY=vapi-xxxxxxxxxxxxxxxxxxxx
VAPI_PHONE_NUMBER_ID=pn_xxxxxxxxxxxx
VAPI_WEBHOOK_SECRET=whsec_xxxxxxxxxxxx
```

### Client Setup

```python
import httpx

class VAPIClient:
    """
    VAPI API client.
    """

    BASE_URL = "https://api.vapi.ai"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={"Authorization": f"Bearer {api_key}"}
        )

    async def create_assistant(
        self,
        config: AssistantConfig
    ) -> Dict:
        """Create a VAPI assistant."""

        response = await self.client.post(
            "/assistant",
            json=config.to_dict()
        )
        return response.json()

    async def create_squad(
        self,
        squad_config: SquadConfig
    ) -> Dict:
        """Create a VAPI squad for agent handoffs."""

        response = await self.client.post(
            "/squad",
            json=squad_config.to_dict()
        )
        return response.json()

    async def start_outbound_call(
        self,
        phone_number: str,
        assistant_id: str,
        customer_data: Optional[Dict] = None
    ) -> Dict:
        """Initiate outbound call."""

        response = await self.client.post(
            "/call",
            json={
                "assistantId": assistant_id,
                "phoneNumber": phone_number,
                "customer": customer_data or {}
            }
        )
        return response.json()
```

---

## Squad Configuration

### What is a Squad?

A Squad is a group of VAPI assistants that can transfer calls between each other seamlessly. Each assistant has a different persona but they share conversation context.

### Squad Setup

```python
@dataclass
class SquadConfig:
    """VAPI Squad configuration."""

    name: str
    members: List[SquadMember]
    member_overrides: Optional[Dict] = None


@dataclass
class SquadMember:
    """A member of the squad (an assistant)."""

    assistant_id: str
    assistant_name: str
    destinations: List[TransferDestination]


@dataclass
class TransferDestination:
    """Where this assistant can transfer to."""

    type: str  # "assistant" or "number"
    assistant_name: Optional[str]
    number: Optional[str]
    message: str  # What to say during transfer
    description: str  # When to transfer


def create_travel_support_squad(
    main_assistant_id: str,
    complaints_assistant_id: str,
    vip_assistant_id: str
) -> SquadConfig:
    """Create the travel support squad."""

    return SquadConfig(
        name="Travel Support Squad",
        members=[
            SquadMember(
                assistant_id=main_assistant_id,
                assistant_name="Main Support",
                destinations=[
                    TransferDestination(
                        type="assistant",
                        assistant_name="Complaints Handler",
                        message="I'm connecting you with our customer care specialist.",
                        description="Transfer when customer is frustrated or requests compensation"
                    ),
                    TransferDestination(
                        type="assistant",
                        assistant_name="VIP Concierge",
                        message="I'm connecting you with your personal concierge.",
                        description="Transfer when VIP customer is identified"
                    )
                ]
            ),
            SquadMember(
                assistant_id=complaints_assistant_id,
                assistant_name="Complaints Handler",
                destinations=[
                    TransferDestination(
                        type="assistant",
                        assistant_name="Main Support",
                        message="Let me connect you back with our support team.",
                        description="Transfer back when issue is resolved"
                    )
                ]
            ),
            SquadMember(
                assistant_id=vip_assistant_id,
                assistant_name="VIP Concierge",
                destinations=[]  # VIP doesn't transfer out
            )
        ],
        member_overrides={
            "transcriber": {
                "provider": "deepgram",
                "model": "nova-2"
            },
            "voice": {
                "provider": "11labs"
            }
        }
    )
```

---

## Assistant Configuration

### Main Support Assistant

```python
def create_main_support_assistant(
    tenant: Tenant,
    tools: List[Tool]
) -> AssistantConfig:
    """Create the main support assistant."""

    return AssistantConfig(
        name=f"{tenant.name} Support",
        model={
            "provider": "openrouter",
            "model": "anthropic/claude-3.5-sonnet",
            "systemPrompt": build_main_support_prompt(tenant)
        },
        voice={
            "provider": "11labs",
            "voiceId": tenant.config.voice.voice_id,
            "stability": 0.5,
            "similarityBoost": 0.75
        },
        transcriber={
            "provider": "deepgram",
            "model": "nova-2",
            "language": "en"
        },
        firstMessage=tenant.config.voice.welcome_message,
        endCallMessage=tenant.config.voice.goodbye_message,
        serverUrl=f"{settings.WEBHOOK_BASE_URL}/webhooks/vapi",
        serverUrlSecret=settings.VAPI_WEBHOOK_SECRET,
        tools=[tool.to_vapi_format() for tool in tools],
        maxDurationSeconds=1800,  # 30 minutes
        silenceTimeoutSeconds=30,
        responseDelaySeconds=0.5
    )


def build_main_support_prompt(tenant: Tenant) -> str:
    """Build system prompt for main support agent."""

    return f"""You are a customer support agent for {tenant.name}.
Your role is to help customers with their travel needs.

Personality:
- Professional and efficient
- Friendly but not overly casual
- Clear and concise in your responses
- Proactive in offering help

You can help with:
- Flight status inquiries
- Booking lookups and modifications
- Seat selection
- Check-in assistance
- General travel questions

Important guidelines:
- Always verify the customer's identity before discussing booking details
- If the customer becomes very frustrated, transfer them to our complaints specialist
- For VIP customers (Gold, Platinum), transfer them to the VIP concierge
- Never make up information - use the tools to look up real data
- If you can't help with something, offer to create a support ticket

Available transfer destinations:
- "Complaints Handler" - for frustrated customers or compensation requests
- "VIP Concierge" - for premium customers"""
```

### Complaints Assistant

```python
def create_complaints_assistant(tenant: Tenant) -> AssistantConfig:
    """Create the complaints handling assistant."""

    return AssistantConfig(
        name=f"{tenant.name} Customer Care",
        model={
            "provider": "openrouter",
            "model": "anthropic/claude-3.5-sonnet",
            "systemPrompt": f"""You are a customer care specialist for {tenant.name}.
Customers transferred to you are often frustrated or upset.

Your approach:
1. Acknowledge their frustration with genuine empathy
2. Listen carefully and let them fully explain
3. Apologize sincerely where appropriate
4. Focus on finding a resolution
5. Offer fair compensation when eligible
6. If you cannot resolve, offer to escalate to a manager

Personality:
- Empathetic and understanding
- Patient - never rush the customer
- Calm and reassuring
- Focus on solutions, not blame

Remember:
- Never be defensive
- Never argue with the customer
- Validate their feelings before problem-solving
- Take ownership of the issue"""
        },
        voice={
            "provider": "11labs",
            "voiceId": "ErXwobaYiN019PkySvjV",  # Different, more soothing voice
            "stability": 0.6,
            "similarityBoost": 0.8
        },
        # ... other settings
    )
```

---

## Webhook Handlers

### Webhook Server

```python
from fastapi import FastAPI, Request, HTTPException
import hmac
import hashlib

app = FastAPI()

@app.post("/webhooks/vapi")
async def vapi_webhook(request: Request):
    """Handle VAPI webhooks."""

    # Verify webhook signature
    signature = request.headers.get("x-vapi-signature")
    body = await request.body()

    if not verify_webhook_signature(body, signature):
        raise HTTPException(401, "Invalid signature")

    payload = await request.json()
    event_type = payload.get("type")

    handlers = {
        "assistant-request": handle_assistant_request,
        "function-call": handle_function_call,
        "end-of-call-report": handle_end_of_call,
        "status-update": handle_status_update,
        "transcript": handle_transcript,
        "hang": handle_hang,
        "speech-update": handle_speech_update
    }

    handler = handlers.get(event_type)
    if handler:
        return await handler(payload)

    return {"status": "ignored"}


def verify_webhook_signature(body: bytes, signature: str) -> bool:
    """Verify VAPI webhook signature."""

    expected = hmac.new(
        settings.VAPI_WEBHOOK_SECRET.encode(),
        body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(signature, expected)
```

### Function Call Handler

```python
async def handle_function_call(payload: Dict) -> Dict:
    """Handle tool/function calls from VAPI."""

    call_id = payload.get("call", {}).get("id")
    function_name = payload.get("functionCall", {}).get("name")
    parameters = payload.get("functionCall", {}).get("parameters", {})

    # Get conversation context
    context = await get_call_context(call_id)

    # Execute the tool
    tool = get_tool(function_name)
    if not tool:
        return {
            "result": f"Unknown function: {function_name}"
        }

    try:
        result = await tool.execute(
            parameters=parameters,
            context=context
        )

        return {
            "result": json.dumps(result)
        }

    except ToolError as e:
        return {
            "result": json.dumps({
                "error": str(e),
                "message": "I encountered an issue with that. Let me try another approach."
            })
        }
```

### End of Call Handler

```python
async def handle_end_of_call(payload: Dict) -> Dict:
    """Handle end of call report."""

    call_data = payload.get("call", {})
    call_id = call_data.get("id")

    # Extract conversation data
    transcript = payload.get("transcript", [])
    summary = payload.get("summary")
    duration_seconds = call_data.get("durationSeconds")
    ended_reason = call_data.get("endedReason")

    # Get our conversation record
    conversation = await get_conversation_by_call_id(call_id)

    if conversation:
        # Update conversation
        conversation.ended_at = datetime.utcnow()
        conversation.resolved_by = "ai" if ended_reason != "transferred" else None
        conversation.metadata["transcript"] = transcript
        conversation.metadata["vapi_summary"] = summary
        conversation.metadata["duration_seconds"] = duration_seconds
        await save_conversation(conversation)

        # Extract and save memories
        if conversation.customer_id:
            await extract_and_save_memories(conversation)

        # Track analytics
        await track_call_end(
            conversation_id=conversation.id,
            duration=duration_seconds,
            ended_reason=ended_reason
        )

    return {"status": "processed"}
```

---

## Outbound Calls

### Proactive Calling

```python
class OutboundCallService:
    """Manages outbound proactive calls."""

    def __init__(self, vapi: VAPIClient):
        self.vapi = vapi

    async def call_for_disruption(
        self,
        booking: Booking,
        disruption: FlightDisruption,
        tenant: Tenant
    ):
        """Call customer about flight disruption."""

        # Get customer phone
        phone = booking.contact_phone
        if not phone:
            # Fall back to SMS/email
            return await self._notify_non_voice(booking, disruption)

        # Build context for the call
        customer_data = {
            "name": booking.passengers[0].first_name,
            "pnr": booking.pnr,
            "flight_number": disruption.flight_number,
            "disruption_type": disruption.type,  # delay, cancellation
            "new_time": disruption.new_departure_time,
            "reason": disruption.reason
        }

        # Create outbound call
        call = await self.vapi.start_outbound_call(
            phone_number=phone,
            assistant_id=tenant.config.integrations.vapi_proactive_assistant_id,
            customer_data=customer_data
        )

        # Track the call
        await self._track_outbound_call(
            booking=booking,
            call_id=call["id"],
            reason="disruption_notification"
        )

        return call


def create_proactive_assistant(tenant: Tenant) -> AssistantConfig:
    """Create assistant for outbound proactive calls."""

    return AssistantConfig(
        name=f"{tenant.name} Notifications",
        model={
            "provider": "openrouter",
            "model": "anthropic/claude-3.5-sonnet",
            "systemPrompt": f"""You are calling on behalf of {tenant.name} to notify
a customer about a change to their flight.

The call context will include:
- Customer name
- Flight number
- Type of disruption
- New timing (if applicable)

Your approach:
1. Greet by name
2. Apologize for the disruption
3. Clearly explain what happened
4. Offer solutions (rebooking, refund)
5. Answer any questions
6. Confirm next steps

Be empathetic but efficient. This is an unexpected call so be understanding
if they're surprised or need a moment."""
        },
        firstMessage="Hello, may I speak with {customer.name}?",
        # ... other settings
    )
```

---

## Error Handling

### Common Issues

| Issue | Handling |
|-------|----------|
| Call drops | Log and optionally send SMS follow-up |
| Transcription errors | Use context to clarify |
| Tool failures | Gracefully inform customer, retry |
| Transfer failure | Keep in current assistant |

```python
async def handle_call_error(call_id: str, error: Dict):
    """Handle call errors gracefully."""

    error_type = error.get("type")
    conversation = await get_conversation_by_call_id(call_id)

    if error_type == "transcription_error":
        # Log but continue - often recovers
        logger.warning(f"Transcription error on call {call_id}")

    elif error_type == "call_dropped":
        # Mark conversation as interrupted
        conversation.status = "interrupted"
        conversation.metadata["drop_reason"] = error.get("reason")

        # Send follow-up SMS if we have phone
        if conversation.customer:
            await send_followup_sms(
                phone=conversation.customer.phone,
                message="We're sorry the call was disconnected. Reply CALL to request a callback."
            )

    elif error_type == "transfer_failed":
        # Log but keep in current assistant
        logger.error(f"Transfer failed on call {call_id}: {error}")
```
