# Voice Channel - VAPI Integration

## Overview

Voice is handled through VAPI, which provides:
- Real-time speech-to-text (Deepgram)
- Text-to-speech (ElevenLabs)
- **Squads** - Multi-agent handoffs with different voices
- Webhook-based conversation management

---

## Why VAPI

| Feature | VAPI | Building Ourselves |
|---------|------|-------------------|
| Squads (agent handoffs) | Built-in | Complex to implement |
| Voice quality | ElevenLabs integration | Manual integration |
| Latency | Optimized (~500ms) | Weeks of optimization |
| Phone numbers | Included | Need Twilio separately |
| Cost | ~$0.05-0.15/min | Higher (infra + APIs) |

**Squads** is the killer feature - seamless handoffs between AI agents with different voices/personas.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        PHONE CALL                                    │
│                                                                      │
│   Customer dials: +1-XXX-XXX-XXXX (VAPI number)                     │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                          VAPI                                        │
│                                                                      │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐            │
│   │  Deepgram   │    │  Assistant  │    │ ElevenLabs  │            │
│   │    STT      │───▶│   (LLM)     │───▶│    TTS      │            │
│   │             │    │             │    │             │            │
│   │ "Is my      │    │ Process &   │    │ Speak       │            │
│   │  flight..." │    │ respond     │    │ response    │            │
│   └─────────────┘    └──────┬──────┘    └─────────────┘            │
│                             │                                       │
│                             ▼                                       │
│   ┌─────────────────────────────────────────────────────────────┐  │
│   │                      SQUADS                                  │  │
│   │                                                              │  │
│   │   ┌───────────┐   ┌───────────┐   ┌───────────┐            │  │
│   │   │   Main    │──▶│ Complaints│──▶│    VIP    │            │  │
│   │   │  Support  │   │   Agent   │   │ Concierge │            │  │
│   │   │           │   │           │   │           │            │  │
│   │   │ Voice:    │   │ Voice:    │   │ Voice:    │            │  │
│   │   │ Rachel    │   │ Adam      │   │ Bella     │            │  │
│   │   └───────────┘   └───────────┘   └───────────┘            │  │
│   └─────────────────────────────────────────────────────────────┘  │
│                             │                                       │
│                             │ Webhooks                              │
└─────────────────────────────┼───────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       OUR BACKEND                                    │
│                                                                      │
│   /api/vapi/webhook                                                 │
│   • Receive transcripts                                             │
│   • Execute tool calls                                              │
│   • Return responses                                                │
│   • Log conversations                                               │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## VAPI Setup

### 1. Create VAPI Account

```bash
# Sign up at https://vapi.ai
# Get API key from dashboard
# Free tier includes $10 credits
```

### 2. Environment Variables

```bash
# .env
VAPI_API_KEY=your_vapi_api_key
VAPI_WEBHOOK_SECRET=your_webhook_secret  # For verifying webhooks
```

### 3. Create Assistants

We create 3 assistants (one per agent):

```python
# scripts/setup_vapi.py

import httpx

VAPI_API_KEY = os.getenv("VAPI_API_KEY")
BASE_URL = "https://api.vapi.ai"

async def create_assistant(config: dict) -> str:
    """Create a VAPI assistant and return its ID."""

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/assistant",
            headers={"Authorization": f"Bearer {VAPI_API_KEY}"},
            json=config
        )
        return response.json()["id"]


# Main Support Assistant
main_support_config = {
    "name": "Main Support Agent",
    "model": {
        "provider": "openrouter",
        "model": "anthropic/claude-3.5-sonnet",
        "messages": [
            {
                "role": "system",
                "content": """You are a customer support agent for a travel company.
                Be professional, helpful, and efficient.
                Use tools to look up flight status and booking information.
                If customer becomes frustrated, transfer to Complaints Agent."""
            }
        ],
        "tools": [
            # Tools defined below
        ]
    },
    "voice": {
        "provider": "11labs",
        "voiceId": "rachel",  # Friendly, professional
        "stability": 0.5,
        "similarityBoost": 0.75
    },
    "transcriber": {
        "provider": "deepgram",
        "model": "nova-2",
        "language": "en"
    },
    "firstMessage": "Thank you for calling. How can I help you today?",
    "serverUrl": "https://your-domain.com/api/vapi/webhook"
}

# Complaints Assistant
complaints_config = {
    "name": "Complaints Agent",
    "model": {
        "provider": "openrouter",
        "model": "anthropic/claude-3.5-sonnet",
        "messages": [
            {
                "role": "system",
                "content": """You are a customer care specialist handling complaints.
                Be empathetic, calm, and patient. Never be defensive.
                Focus on resolving the issue and offering fair compensation."""
            }
        ]
    },
    "voice": {
        "provider": "11labs",
        "voiceId": "adam",  # Calm, mature, soothing
        "stability": 0.6,
        "similarityBoost": 0.8
    },
    "firstMessage": "I understand you're having a difficult experience. I'm here to help make this right."
}

# VIP Concierge Assistant
vip_config = {
    "name": "VIP Concierge",
    "model": {
        "provider": "openrouter",
        "model": "anthropic/claude-3.5-sonnet",
        "messages": [
            {
                "role": "system",
                "content": """You are a premium concierge for VIP customers.
                Be sophisticated, personal, and anticipate their needs.
                Offer premium services and personalized attention."""
            }
        ]
    },
    "voice": {
        "provider": "11labs",
        "voiceId": "bella",  # Refined, warm
        "stability": 0.5,
        "similarityBoost": 0.8
    },
    "firstMessage": "Good day. As your personal concierge, how may I assist you today?"
}
```

### 4. Create Squad

```python
# Create a squad that links all assistants

squad_config = {
    "name": "Travel Support Squad",
    "members": [
        {
            "assistantId": main_support_assistant_id,
            "assistantDestinations": [
                {
                    "type": "assistant",
                    "assistantName": "Complaints Agent",
                    "assistantId": complaints_assistant_id,
                    "message": "Let me connect you with our customer care specialist.",
                    "description": "Transfer when customer is frustrated or mentions compensation"
                },
                {
                    "type": "assistant",
                    "assistantName": "VIP Concierge",
                    "assistantId": vip_assistant_id,
                    "message": "I'm connecting you with your personal concierge.",
                    "description": "Transfer when VIP customer is identified"
                }
            ]
        },
        {
            "assistantId": complaints_assistant_id,
            "assistantDestinations": [
                {
                    "type": "assistant",
                    "assistantName": "Main Support",
                    "assistantId": main_support_assistant_id,
                    "description": "Transfer back when issue is resolved"
                }
            ]
        },
        {
            "assistantId": vip_assistant_id,
            "assistantDestinations": []  # VIP doesn't transfer out
        }
    ]
}

async def create_squad(config: dict) -> str:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/squad",
            headers={"Authorization": f"Bearer {VAPI_API_KEY}"},
            json=config
        )
        return response.json()["id"]
```

---

## Webhook Implementation

### Webhook Endpoint

```python
# app/api/routes/vapi.py

from fastapi import APIRouter, Request, HTTPException
from app.services.vapi import VAPIService

router = APIRouter(prefix="/api/vapi", tags=["vapi"])
vapi_service = VAPIService()


@router.post("/webhook")
async def vapi_webhook(request: Request):
    """
    Handle all VAPI webhook events.
    """

    # Verify webhook signature
    signature = request.headers.get("x-vapi-signature")
    body = await request.body()

    if not vapi_service.verify_signature(body, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    event_type = payload.get("message", {}).get("type")

    # Route to appropriate handler
    handlers = {
        "function-call": vapi_service.handle_function_call,
        "transcript": vapi_service.handle_transcript,
        "end-of-call-report": vapi_service.handle_call_end,
        "assistant-request": vapi_service.handle_assistant_request,
        "hang": vapi_service.handle_hang,
        "speech-update": vapi_service.handle_speech_update,
    }

    handler = handlers.get(event_type)
    if handler:
        return await handler(payload)

    return {"status": "ok"}
```

### Function Call Handler

```python
# app/services/vapi.py

class VAPIService:
    """
    Handles VAPI webhook events and tool execution.
    """

    async def handle_function_call(self, payload: dict) -> dict:
        """
        Execute a tool/function requested by the assistant.
        """

        call_id = payload["message"]["call"]["id"]
        function_call = payload["message"]["functionCall"]
        function_name = function_call["name"]
        parameters = function_call["parameters"]

        # Log the tool call
        await self.log_tool_call(call_id, function_name, parameters)

        # Execute the tool
        try:
            result = await self.execute_tool(function_name, parameters)

            return {
                "results": [
                    {
                        "toolCallId": function_call["id"],
                        "result": json.dumps(result)
                    }
                ]
            }

        except Exception as e:
            logger.error(f"Tool execution failed: {e}")
            return {
                "results": [
                    {
                        "toolCallId": function_call["id"],
                        "error": str(e)
                    }
                ]
            }

    async def execute_tool(self, name: str, params: dict) -> dict:
        """
        Execute a tool by name.
        """

        tools = {
            "get_flight_status": self.get_flight_status,
            "lookup_booking": self.lookup_booking,
            "search_flights": self.search_flights,
            "check_eu261_eligibility": self.check_eu261_eligibility,
            "transfer_to_complaints": self.transfer_to_complaints,
            "transfer_to_vip": self.transfer_to_vip,
            # ... more tools
        }

        tool = tools.get(name)
        if not tool:
            raise ValueError(f"Unknown tool: {name}")

        return await tool(**params)

    async def get_flight_status(
        self,
        flight_number: str,
        date: str
    ) -> dict:
        """Get real-time flight status."""

        # Call AeroAPI or AviationStack
        status = await self.flight_service.get_status(flight_number, date)

        return {
            "flight_number": flight_number,
            "status": status.status,
            "scheduled_departure": status.scheduled_departure,
            "estimated_departure": status.estimated_departure,
            "delay_minutes": status.delay_minutes,
            "gate": status.gate
        }
```

### Transcript Handler

```python
async def handle_transcript(self, payload: dict) -> dict:
    """
    Handle real-time transcript updates.
    Store for conversation history.
    """

    call_id = payload["message"]["call"]["id"]
    transcript = payload["message"]["transcript"]
    role = payload["message"]["role"]  # 'user' or 'assistant'

    # Store in database
    await self.store_message(
        call_id=call_id,
        role=role,
        content=transcript,
        channel="voice"
    )

    # Analyze sentiment (for potential escalation)
    if role == "user":
        sentiment = await self.analyze_sentiment(transcript)
        await self.update_call_sentiment(call_id, sentiment)

    return {"status": "ok"}
```

### Call End Handler

```python
async def handle_call_end(self, payload: dict) -> dict:
    """
    Handle end-of-call report.
    Store summary and metrics.
    """

    report = payload["message"]

    call_record = {
        "call_id": report["call"]["id"],
        "started_at": report["startedAt"],
        "ended_at": report["endedAt"],
        "duration_seconds": report["durationSeconds"],
        "cost": report["cost"],
        "ended_reason": report["endedReason"],
        "transcript": report["transcript"],
        "summary": report.get("summary"),
        "recording_url": report.get("recordingUrl")
    }

    # Store call record
    await self.store_call_record(call_record)

    # Update conversation status
    await self.close_conversation(call_record["call_id"])

    # Track metrics
    await self.track_call_metrics(call_record)

    return {"status": "ok"}
```

---

## Tool Definitions

Tools are defined in the assistant configuration:

```python
VAPI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_flight_status",
            "description": "Get real-time status of a flight including delays, gate information, and estimated times",
            "parameters": {
                "type": "object",
                "properties": {
                    "flight_number": {
                        "type": "string",
                        "description": "Flight number like AA123 or BA456"
                    },
                    "date": {
                        "type": "string",
                        "description": "Flight date in YYYY-MM-DD format"
                    }
                },
                "required": ["flight_number", "date"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_booking",
            "description": "Look up a booking by PNR (booking reference) and last name",
            "parameters": {
                "type": "object",
                "properties": {
                    "pnr": {
                        "type": "string",
                        "description": "6-character booking reference"
                    },
                    "last_name": {
                        "type": "string",
                        "description": "Last name on the booking"
                    }
                },
                "required": ["pnr", "last_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "transfer_to_complaints",
            "description": "Transfer the call to the complaints specialist. Use when customer is very frustrated or mentions compensation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Brief reason for transfer"
                    }
                },
                "required": ["reason"]
            }
        }
    }
]
```

---

## Outbound Calls

For proactive notifications (flight delays, cancellations):

```python
# app/services/outbound_calls.py

class OutboundCallService:
    """
    Initiate outbound calls to customers.
    """

    async def call_customer(
        self,
        phone_number: str,
        reason: str,
        context: dict
    ) -> str:
        """
        Initiate an outbound call.
        """

        # Create call via VAPI API
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.vapi.ai/call",
                headers={"Authorization": f"Bearer {VAPI_API_KEY}"},
                json={
                    "assistantId": self.get_assistant_for_reason(reason),
                    "customer": {
                        "number": phone_number
                    },
                    "assistantOverrides": {
                        "firstMessage": self.generate_first_message(reason, context)
                    }
                }
            )

            return response.json()["id"]

    def generate_first_message(self, reason: str, context: dict) -> str:
        """Generate personalized first message for outbound call."""

        templates = {
            "flight_delay": (
                f"Hello, this is calling from {context['airline']} "
                f"regarding your flight {context['flight_number']}. "
                f"I'm calling to let you know about a schedule change."
            ),
            "flight_cancellation": (
                f"Hello, this is {context['airline']} calling about "
                f"an important update to your flight {context['flight_number']}."
            ),
            "rebooking_offer": (
                f"Hello, this is {context['airline']}. We have some "
                f"alternative options available for your disrupted travel."
            )
        }

        return templates.get(reason, "Hello, this is calling with an update about your booking.")


# Usage: Proactive delay notification
async def notify_delay(booking: Booking, delay_info: dict):
    """Called when flight delay detected."""

    call_service = OutboundCallService()

    await call_service.call_customer(
        phone_number=booking.contact_phone,
        reason="flight_delay",
        context={
            "airline": booking.tenant.name,
            "flight_number": delay_info["flight_number"],
            "delay_minutes": delay_info["delay_minutes"],
            "new_departure": delay_info["new_departure"]
        }
    )
```

---

## Voice Configuration Options

### ElevenLabs Voices

| Voice ID | Character | Best For |
|----------|-----------|----------|
| `rachel` | Young, friendly, clear | Main Support |
| `adam` | Mature, calm, warm | Complaints |
| `bella` | Sophisticated, refined | VIP Concierge |
| `antoni` | Professional, authoritative | Announcements |

### Deepgram Settings

```python
transcriber_config = {
    "provider": "deepgram",
    "model": "nova-2",           # Best accuracy
    "language": "en",            # Primary language
    "smartFormat": True,         # Punctuation, formatting
    "keywords": [                # Boost recognition
        "booking reference",
        "PNR",
        "flight number"
    ]
}
```

---

## Testing

### Test Call via VAPI Dashboard

1. Go to VAPI Dashboard → Assistants
2. Click on your assistant
3. Use the "Test Call" feature
4. Or call the assigned phone number

### Test Webhook Locally

```bash
# Use ngrok to expose local server
ngrok http 8000

# Update VAPI assistant serverUrl to ngrok URL
# https://abc123.ngrok.io/api/vapi/webhook
```

### Test Script

```python
# scripts/test_vapi.py

async def test_vapi_integration():
    """Test VAPI webhook handling."""

    # Simulate function call webhook
    payload = {
        "message": {
            "type": "function-call",
            "call": {"id": "test_call_123"},
            "functionCall": {
                "id": "fc_1",
                "name": "get_flight_status",
                "parameters": {
                    "flight_number": "AA123",
                    "date": "2024-01-20"
                }
            }
        }
    }

    response = await vapi_service.handle_function_call(payload)
    print(f"Tool response: {response}")
```

---

## Cost Tracking

```python
# Track VAPI costs per call

async def track_call_metrics(self, call_record: dict):
    """Track call costs and metrics."""

    await self.analytics.track({
        "event": "voice_call_completed",
        "properties": {
            "call_id": call_record["call_id"],
            "duration_seconds": call_record["duration_seconds"],
            "cost_usd": call_record["cost"],
            "ended_reason": call_record["ended_reason"],
            "tenant_id": call_record.get("tenant_id")
        }
    })

    # Also send to Langfuse for LLM cost correlation
    await self.langfuse.trace(
        name=f"voice_call_{call_record['call_id']}",
        metadata={
            "channel": "voice",
            "vapi_cost": call_record["cost"],
            "duration": call_record["duration_seconds"]
        }
    )
```

---

## Error Handling

```python
# Handle common VAPI errors

class VAPIErrorHandler:

    async def handle_error(self, error_type: str, payload: dict):
        """Handle VAPI errors gracefully."""

        handlers = {
            "transcription-error": self.handle_transcription_error,
            "llm-error": self.handle_llm_error,
            "tool-error": self.handle_tool_error,
            "timeout": self.handle_timeout
        }

        handler = handlers.get(error_type, self.handle_unknown_error)
        return await handler(payload)

    async def handle_llm_error(self, payload: dict):
        """LLM failed - use fallback response."""

        return {
            "response": "I apologize, I'm having a brief technical issue. "
                       "Could you please repeat that?"
        }

    async def handle_tool_error(self, payload: dict):
        """Tool failed - inform gracefully."""

        return {
            "response": "I'm having trouble looking that up right now. "
                       "Let me try a different approach."
        }
```
