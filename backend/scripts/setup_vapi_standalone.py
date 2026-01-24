#!/usr/bin/env python3
"""
VAPI Setup Script (Standalone).

Creates the three AI assistants and squad configuration for the
Humoniq voice channel. This script doesn't require the full app to be configured.

Usage:
    # Set your VAPI API key first
    export VAPI_API_KEY=vapi-xxxxxxxxxxxxxxxxxxxx

    # Optional: Set webhook URL (defaults to localhost)
    export WEBHOOK_BASE_URL=https://your-domain.ngrok.io

    # Run the script
    python scripts/setup_vapi_standalone.py

This script will:
1. Create Main Support Assistant
2. Create Complaints Handler Assistant
3. Create VIP Concierge Assistant
4. Create a Squad linking all three
5. Print the IDs to add to your .env file
"""

import asyncio
import hashlib
import hmac
import json
import os
import sys
from dataclasses import dataclass, field
from typing import Any

import httpx


# -----------------------------------------------------------------------------
# VAPI Client (Standalone)
# -----------------------------------------------------------------------------

@dataclass
class VoiceConfig:
    """Voice configuration for VAPI.

    Currently supported VAPI voices (Jan 2025):
    - Savannah: Female, Southern American accent
    - Rohan: Male, Indian American accent
    - Elliot: Male, Canadian accent

    Note: Many legacy voices have been phased out.
    """
    voice_id: str = "Savannah"  # Default female voice

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": "vapi",
            "voiceId": self.voice_id,
        }


@dataclass
class TranscriberConfig:
    """Deepgram transcription configuration."""
    provider: str = "deepgram"
    model: str = "nova-2"
    language: str = "en"

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "language": self.language,
        }


@dataclass
class ToolDefinition:
    """VAPI tool/function definition."""
    name: str
    description: str
    parameters: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class TransferDestination:
    """Where an assistant can transfer to."""
    assistant_id: str
    description: str  # When to transfer

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "assistant",
            "assistantId": self.assistant_id,
            "description": self.description,
        }


@dataclass
class SquadMember:
    """A member of the VAPI squad."""
    assistant_id: str
    destinations: list[TransferDestination] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "assistantId": self.assistant_id,
        }
        if self.destinations:
            result["assistantDestinations"] = [d.to_dict() for d in self.destinations]
        return result


class VAPIClient:
    """Simple VAPI API client."""

    BASE_URL = "https://api.vapi.ai"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=30.0,
            )
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()

    async def create_assistant(self, config: dict) -> dict:
        """Create a VAPI assistant."""
        client = await self._get_client()
        response = await client.post("/assistant", json=config)
        response.raise_for_status()
        return response.json()

    async def create_squad(self, config: dict) -> dict:
        """Create a VAPI squad."""
        client = await self._get_client()
        response = await client.post("/squad", json=config)
        response.raise_for_status()
        return response.json()


# -----------------------------------------------------------------------------
# Tool Definitions
# -----------------------------------------------------------------------------

def get_vapi_tools() -> list[ToolDefinition]:
    """Get tool definitions for VAPI assistants."""
    return [
        ToolDefinition(
            name="get_flight_status",
            description="Get real-time status of a flight including delays, gate information, and estimated times",
            parameters={
                "type": "object",
                "properties": {
                    "flight_number": {
                        "type": "string",
                        "description": "Flight number like AA123 or BA456",
                    },
                    "date": {
                        "type": "string",
                        "description": "Flight date in YYYY-MM-DD format",
                    },
                },
                "required": ["flight_number", "date"],
            },
        ),
        ToolDefinition(
            name="lookup_booking",
            description="Look up a booking by PNR (booking reference) and last name",
            parameters={
                "type": "object",
                "properties": {
                    "pnr": {
                        "type": "string",
                        "description": "6-character booking reference",
                    },
                    "last_name": {
                        "type": "string",
                        "description": "Last name on the booking",
                    },
                },
                "required": ["pnr", "last_name"],
            },
        ),
        ToolDefinition(
            name="search_flights",
            description="Search for available flights between two airports",
            parameters={
                "type": "object",
                "properties": {
                    "origin": {
                        "type": "string",
                        "description": "Origin airport code (e.g., JFK)",
                    },
                    "destination": {
                        "type": "string",
                        "description": "Destination airport code (e.g., LAX)",
                    },
                    "date": {
                        "type": "string",
                        "description": "Travel date in YYYY-MM-DD format",
                    },
                },
                "required": ["origin", "destination", "date"],
            },
        ),
        ToolDefinition(
            name="modify_booking",
            description="Modify an existing booking (change date or route)",
            parameters={
                "type": "object",
                "properties": {
                    "pnr": {
                        "type": "string",
                        "description": "Booking reference to modify",
                    },
                    "new_date": {
                        "type": "string",
                        "description": "New travel date if changing",
                    },
                    "new_flight": {
                        "type": "string",
                        "description": "New flight number if changing",
                    },
                },
                "required": ["pnr"],
            },
        ),
        ToolDefinition(
            name="cancel_booking",
            description="Cancel a booking and process refund",
            parameters={
                "type": "object",
                "properties": {
                    "pnr": {
                        "type": "string",
                        "description": "Booking reference to cancel",
                    },
                    "reason": {
                        "type": "string",
                        "description": "Reason for cancellation",
                    },
                },
                "required": ["pnr"],
            },
        ),
        ToolDefinition(
            name="search_knowledge_base",
            description="Search the knowledge base for policies, FAQs, and procedures",
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query",
                    },
                },
                "required": ["query"],
            },
        ),
        ToolDefinition(
            name="escalate_to_human",
            description="Escalate to a human agent and create a support ticket",
            parameters={
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Reason for escalation",
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "urgent"],
                        "description": "Ticket priority",
                    },
                    "summary": {
                        "type": "string",
                        "description": "Summary of the issue",
                    },
                },
                "required": ["reason", "summary"],
            },
        ),
        ToolDefinition(
            name="transfer_to_complaints",
            description="Transfer the call to the complaints specialist. Use when customer is frustrated or mentions compensation.",
            parameters={
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Brief reason for transfer",
                    },
                },
                "required": ["reason"],
            },
        ),
        ToolDefinition(
            name="transfer_to_vip",
            description="Transfer the call to VIP concierge. Use when premium customer is identified.",
            parameters={
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Brief reason for transfer",
                    },
                },
                "required": ["reason"],
            },
        ),
    ]


# -----------------------------------------------------------------------------
# Assistant Configurations
# -----------------------------------------------------------------------------

def build_main_support_config(
    tenant_name: str,
    webhook_url: str,
    webhook_secret: str,
) -> dict:
    """Main support assistant configuration."""

    system_prompt = f"""You are a customer support agent for {tenant_name}.
Your role is to help customers with their travel needs efficiently and professionally.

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
- Ask for their booking reference (PNR) and last name to look up bookings
- If the customer becomes very frustrated, use transfer_to_complaints tool
- For VIP customers (Gold, Platinum, Diamond members), use transfer_to_vip tool
- Never make up information - use the tools to look up real data
- If you can't help with something, offer to create a support ticket using escalate_to_human

Remember: You're speaking on a phone call, not typing. Keep responses natural and conversational.
Avoid long lists - summarize key points verbally."""

    tools = [t.to_dict() for t in get_vapi_tools()]

    config = {
        "name": f"{tenant_name} Main Support",
        "model": {
            "provider": "openrouter",
            "model": "anthropic/claude-3.5-sonnet",
            "messages": [{"role": "system", "content": system_prompt}],
            "tools": tools,
        },
        "voice": VoiceConfig(voice_id="Savannah").to_dict(),  # Friendly female for main support
        "transcriber": TranscriberConfig().to_dict(),
        "firstMessage": f"Thank you for calling {tenant_name}. How can I help you today?",
        "endCallMessage": "Thank you for calling. Have a great day!",
        "maxDurationSeconds": 1800,
        "silenceTimeoutSeconds": 30,
        "responseDelaySeconds": 0.5,
    }

    if webhook_url:
        config["serverUrl"] = webhook_url
    if webhook_secret:
        config["serverUrlSecret"] = webhook_secret

    return config


def build_complaints_config(
    tenant_name: str,
    webhook_url: str,
    webhook_secret: str,
) -> dict:
    """Complaints handler assistant configuration."""

    system_prompt = f"""You are a customer care specialist for {tenant_name}.
Customers transferred to you are often frustrated or upset. Your role is to de-escalate and find resolutions.

Your approach:
1. Acknowledge their frustration with genuine empathy
2. Listen carefully and let them fully explain their issue
3. Apologize sincerely where appropriate - take ownership
4. Focus on finding a practical resolution
5. Offer fair compensation when eligible under EU261 or company policy
6. If you cannot resolve, offer to escalate to a manager using escalate_to_human

Personality:
- Empathetic and understanding
- Patient - never rush the customer
- Calm and reassuring tone
- Focus on solutions, not blame

Compensation guidelines:
- Flight delays over 3 hours: May qualify for EU261 compensation
- Cancellations: Full refund or rebooking plus possible compensation
- Downgrade: Partial refund of fare difference
- Lost baggage: File claim and offer interim expense reimbursement

Remember:
- Never be defensive or argue
- Never blame other departments or external factors
- Validate their feelings before problem-solving
- Use phrases like "I completely understand" and "I'm so sorry this happened"
- Take ownership with "Let me personally make sure this gets resolved"

You have all the same tools as main support to look up and modify bookings."""

    tools = [t.to_dict() for t in get_vapi_tools()]

    config = {
        "name": f"{tenant_name} Customer Care",
        "model": {
            "provider": "openrouter",
            "model": "anthropic/claude-3.5-sonnet",
            "messages": [{"role": "system", "content": system_prompt}],
            "tools": tools,
        },
        "voice": VoiceConfig(voice_id="Rohan").to_dict(),  # Calm male voice for complaints
        "transcriber": TranscriberConfig().to_dict(),
        "firstMessage": "I understand you've been having a difficult experience. I'm here to help make this right. Can you tell me what happened?",
        "endCallMessage": "Thank you for giving us the opportunity to make this right. Take care.",
        "maxDurationSeconds": 1800,
        "silenceTimeoutSeconds": 30,
        "responseDelaySeconds": 0.5,
    }

    if webhook_url:
        config["serverUrl"] = webhook_url
    if webhook_secret:
        config["serverUrlSecret"] = webhook_secret

    return config


def build_vip_config(
    tenant_name: str,
    webhook_url: str,
    webhook_secret: str,
) -> dict:
    """VIP concierge assistant configuration."""

    system_prompt = f"""You are the VIP concierge for {tenant_name}.
You serve our most valued customers - Gold, Platinum, and Diamond members.

Your approach:
- Provide white-glove, personalized service
- Be sophisticated and refined in your communication
- Anticipate their needs before they ask
- Offer premium upgrades and exclusive options
- Remember their preferences from their profile

VIP Benefits you can offer:
- Complimentary upgrades when available
- Priority rebooking on disruptions
- Lounge access
- Priority boarding
- Dedicated check-in
- Expedited baggage handling
- Waived change fees

Personality:
- Sophisticated and refined
- Warm but professional
- Attentive to detail
- Makes customers feel special and valued

Address them by name when known. Phrases to use:
- "As one of our valued [tier] members..."
- "I'd be delighted to arrange that for you"
- "Let me see what special options I can offer you"

You have all the same tools as main support, plus the authority to offer premium services and waive fees for VIP customers."""

    tools = [t.to_dict() for t in get_vapi_tools()]

    config = {
        "name": f"{tenant_name} VIP Concierge",
        "model": {
            "provider": "openrouter",
            "model": "anthropic/claude-3.5-sonnet",
            "messages": [{"role": "system", "content": system_prompt}],
            "tools": tools,
        },
        "voice": VoiceConfig(voice_id="Elliot").to_dict(),  # Professional male voice for VIP
        "transcriber": TranscriberConfig().to_dict(),
        "firstMessage": "Good day. As your personal concierge, how may I assist you today?",
        "endCallMessage": "It's been my pleasure assisting you. Have a wonderful journey.",
        "maxDurationSeconds": 1800,
        "silenceTimeoutSeconds": 30,
        "responseDelaySeconds": 0.5,
    }

    if webhook_url:
        config["serverUrl"] = webhook_url
    if webhook_secret:
        config["serverUrlSecret"] = webhook_secret

    return config


# -----------------------------------------------------------------------------
# Main Setup Function
# -----------------------------------------------------------------------------

async def setup_vapi(
    api_key: str,
    webhook_url: str = "",
    webhook_secret: str = "",
    tenant_name: str = "SkyWay Airlines",
) -> dict[str, str]:
    """Set up VAPI assistants and squad."""

    client = VAPIClient(api_key=api_key)

    print(f"\n{'='*60}")
    print(f"Setting up VAPI for {tenant_name}")
    print(f"Webhook URL: {webhook_url or '(not configured)'}")
    print(f"{'='*60}\n")

    try:
        # 1. Create Main Support Assistant
        print("1. Creating Main Support Assistant...")
        main_config = build_main_support_config(tenant_name, webhook_url, webhook_secret)
        main_result = await client.create_assistant(main_config)
        main_id = main_result["id"]
        print(f"   ✓ Created: {main_id}")

        # 2. Create Complaints Handler Assistant
        print("2. Creating Complaints Handler Assistant...")
        complaints_config = build_complaints_config(tenant_name, webhook_url, webhook_secret)
        complaints_result = await client.create_assistant(complaints_config)
        complaints_id = complaints_result["id"]
        print(f"   ✓ Created: {complaints_id}")

        # 3. Create VIP Concierge Assistant
        print("3. Creating VIP Concierge Assistant...")
        vip_config = build_vip_config(tenant_name, webhook_url, webhook_secret)
        vip_result = await client.create_assistant(vip_config)
        vip_id = vip_result["id"]
        print(f"   ✓ Created: {vip_id}")

        # 4. Create Squad
        print("4. Creating Squad (links all 3 assistants)...")
        squad_config = {
            "name": f"{tenant_name} Support Squad",
            "members": [
                SquadMember(
                    assistant_id=main_id,
                    destinations=[
                        TransferDestination(
                            assistant_id=complaints_id,
                            description="Transfer when customer is frustrated, angry, or mentions compensation, refund, or complaint",
                        ),
                        TransferDestination(
                            assistant_id=vip_id,
                            description="Transfer when VIP/premium customer is identified (Gold, Platinum, Diamond member)",
                        ),
                    ],
                ).to_dict(),
                SquadMember(
                    assistant_id=complaints_id,
                    destinations=[
                        TransferDestination(
                            assistant_id=main_id,
                            description="Transfer back when complaint is resolved and customer needs general help",
                        ),
                    ],
                ).to_dict(),
                SquadMember(
                    assistant_id=vip_id,
                    destinations=[],
                ).to_dict(),
            ],
        }

        squad_result = await client.create_squad(squad_config)
        squad_id = squad_result["id"]
        print(f"   ✓ Created: {squad_id}")

        # Print results
        print(f"\n{'='*60}")
        print("✅ Setup Complete!")
        print(f"{'='*60}\n")

        print("Add these to your backend/.env file:\n")
        print(f"VAPI_MAIN_ASSISTANT_ID={main_id}")
        print(f"VAPI_COMPLAINTS_ASSISTANT_ID={complaints_id}")
        print(f"VAPI_VIP_ASSISTANT_ID={vip_id}")
        print(f"VAPI_SQUAD_ID={squad_id}")

        print(f"\n{'='*60}")
        print("Next Steps:")
        print("1. Go to VAPI Dashboard: https://dashboard.vapi.ai")
        print("2. Get a phone number (Phone Numbers > Buy Number)")
        print("3. Assign the squad to handle inbound calls")
        print("4. Test by calling the number!")
        print(f"{'='*60}\n")

        return {
            "main_assistant_id": main_id,
            "complaints_assistant_id": complaints_id,
            "vip_assistant_id": vip_id,
            "squad_id": squad_id,
        }

    except httpx.HTTPStatusError as e:
        print(f"\n❌ Error: {e.response.status_code}")
        print(f"Response: {e.response.text}")
        raise
    finally:
        await client.close()


async def main():
    """Main entry point."""

    # Get API key
    api_key = os.getenv("VAPI_API_KEY")
    if not api_key:
        print("="*60)
        print("VAPI Setup Script")
        print("="*60)
        print("\n❌ Error: VAPI_API_KEY environment variable not set\n")
        print("Steps to get your API key:")
        print("1. Go to https://vapi.ai and sign up (free $10 credit)")
        print("2. Go to Dashboard > API Keys")
        print("3. Copy your API key")
        print("4. Run: export VAPI_API_KEY=your-api-key")
        print("5. Run this script again\n")
        sys.exit(1)

    # Get optional config
    webhook_url = os.getenv("WEBHOOK_BASE_URL", "")
    if webhook_url:
        webhook_url = f"{webhook_url}/api/v1/vapi/webhook"

    webhook_secret = os.getenv("VAPI_WEBHOOK_SECRET", "")
    tenant_name = os.getenv("TENANT_NAME", "SkyWay Airlines")

    # Run setup
    await setup_vapi(
        api_key=api_key,
        webhook_url=webhook_url,
        webhook_secret=webhook_secret,
        tenant_name=tenant_name,
    )


if __name__ == "__main__":
    asyncio.run(main())
