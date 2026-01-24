#!/usr/bin/env python3
"""
VAPI Setup Script.

Creates the three AI assistants and squad configuration for the
Humoniq voice channel.

Usage:
    python scripts/setup_vapi.py

Prerequisites:
    - VAPI_API_KEY environment variable set
    - WEBHOOK_BASE_URL environment variable set (your server's public URL)

This script will:
1. Create Main Support Assistant
2. Create Complaints Handler Assistant
3. Create VIP Concierge Assistant
4. Create a Squad linking all three
5. Print the IDs to add to your .env file
"""

import asyncio
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.integrations.vapi import (
    VAPIClient,
    AssistantConfig,
    VoiceConfig,
    TranscriberConfig,
    SquadConfig,
    SquadMember,
    TransferDestination,
    get_vapi_tools,
)


# -----------------------------------------------------------------------------
# Assistant Configurations
# -----------------------------------------------------------------------------

def get_main_support_config(
    tenant_name: str,
    webhook_url: str,
    webhook_secret: str,
) -> AssistantConfig:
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
- If the customer becomes very frustrated, transfer them to our complaints specialist
- For VIP customers (Gold, Platinum, Diamond members), transfer them to the VIP concierge
- Never make up information - use the tools to look up real data
- If you can't help with something, offer to create a support ticket

Available transfer destinations:
- "Complaints Handler" - for frustrated customers or compensation requests
- "VIP Concierge" - for premium members

Remember: You're speaking, not typing. Keep responses natural and conversational.
Avoid long lists - summarize key points verbally."""

    return AssistantConfig(
        name=f"{tenant_name} Main Support",
        system_prompt=system_prompt,
        first_message=f"Thank you for calling {tenant_name}. How can I help you today?",
        voice=VoiceConfig(
            provider="11labs",
            voice_id="rachel",  # Friendly, professional
            stability=0.5,
            similarity_boost=0.75,
        ),
        transcriber=TranscriberConfig(
            provider="deepgram",
            model="nova-2",
            language="en",
        ),
        tools=get_vapi_tools(),
        end_call_message="Thank you for calling. Have a great day!",
        server_url=webhook_url,
        server_url_secret=webhook_secret,
    )


def get_complaints_config(
    tenant_name: str,
    webhook_url: str,
    webhook_secret: str,
) -> AssistantConfig:
    """Complaints handler assistant configuration."""

    system_prompt = f"""You are a customer care specialist for {tenant_name}.
Customers transferred to you are often frustrated or upset. Your role is to
de-escalate and find resolutions.

Your approach:
1. Acknowledge their frustration with genuine empathy
2. Listen carefully and let them fully explain their issue
3. Apologize sincerely where appropriate - take ownership
4. Focus on finding a practical resolution
5. Offer fair compensation when eligible under EU261 or company policy
6. If you cannot resolve, offer to escalate to a manager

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

    return AssistantConfig(
        name=f"{tenant_name} Customer Care",
        system_prompt=system_prompt,
        first_message="I understand you've been having a difficult experience. I'm here to help make this right. Can you tell me what happened?",
        voice=VoiceConfig(
            provider="11labs",
            voice_id="adam",  # Calm, mature, soothing
            stability=0.6,
            similarity_boost=0.8,
        ),
        transcriber=TranscriberConfig(
            provider="deepgram",
            model="nova-2",
            language="en",
        ),
        tools=get_vapi_tools(),
        end_call_message="Thank you for giving us the opportunity to make this right. Take care.",
        server_url=webhook_url,
        server_url_secret=webhook_secret,
    )


def get_vip_config(
    tenant_name: str,
    webhook_url: str,
    webhook_secret: str,
) -> AssistantConfig:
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

You have all the same tools as main support, plus the authority to offer
premium services and waive fees for VIP customers."""

    return AssistantConfig(
        name=f"{tenant_name} VIP Concierge",
        system_prompt=system_prompt,
        first_message="Good day. As your personal concierge, how may I assist you today?",
        voice=VoiceConfig(
            provider="11labs",
            voice_id="bella",  # Refined, warm, elegant
            stability=0.5,
            similarity_boost=0.8,
        ),
        transcriber=TranscriberConfig(
            provider="deepgram",
            model="nova-2",
            language="en",
        ),
        tools=get_vapi_tools(),
        end_call_message="It's been my pleasure assisting you. Have a wonderful journey.",
        server_url=webhook_url,
        server_url_secret=webhook_secret,
    )


# -----------------------------------------------------------------------------
# Main Setup Function
# -----------------------------------------------------------------------------

async def setup_vapi(
    api_key: str,
    webhook_url: str,
    webhook_secret: str,
    tenant_name: str = "SkyWay Airlines",
) -> dict[str, str]:
    """
    Set up VAPI assistants and squad.

    Returns dict with assistant and squad IDs.
    """
    client = VAPIClient(api_key=api_key)

    print(f"\n{'='*60}")
    print(f"Setting up VAPI for {tenant_name}")
    print(f"Webhook URL: {webhook_url}")
    print(f"{'='*60}\n")

    try:
        # 1. Create Main Support Assistant
        print("Creating Main Support Assistant...")
        main_config = get_main_support_config(tenant_name, webhook_url, webhook_secret)
        main_result = await client.create_assistant(main_config)
        main_id = main_result["id"]
        print(f"  Created: {main_id}")

        # 2. Create Complaints Handler Assistant
        print("Creating Complaints Handler Assistant...")
        complaints_config = get_complaints_config(tenant_name, webhook_url, webhook_secret)
        complaints_result = await client.create_assistant(complaints_config)
        complaints_id = complaints_result["id"]
        print(f"  Created: {complaints_id}")

        # 3. Create VIP Concierge Assistant
        print("Creating VIP Concierge Assistant...")
        vip_config = get_vip_config(tenant_name, webhook_url, webhook_secret)
        vip_result = await client.create_assistant(vip_config)
        vip_id = vip_result["id"]
        print(f"  Created: {vip_id}")

        # 4. Create Squad
        print("Creating Squad...")
        squad_config = SquadConfig(
            name=f"{tenant_name} Support Squad",
            members=[
                SquadMember(
                    assistant_id=main_id,
                    assistant_name="Main Support",
                    destinations=[
                        TransferDestination(
                            assistant_name="Complaints Handler",
                            assistant_id=complaints_id,
                            message="I'm connecting you with our customer care specialist who can better assist you.",
                            description="Transfer when customer is frustrated, angry, or mentions compensation, refund, or complaint",
                        ),
                        TransferDestination(
                            assistant_name="VIP Concierge",
                            assistant_id=vip_id,
                            message="I'm connecting you with your personal concierge.",
                            description="Transfer when VIP/premium customer is identified (Gold, Platinum, Diamond member)",
                        ),
                    ],
                ),
                SquadMember(
                    assistant_id=complaints_id,
                    assistant_name="Complaints Handler",
                    destinations=[
                        TransferDestination(
                            assistant_name="Main Support",
                            assistant_id=main_id,
                            message="Let me connect you back with our support team for any other questions.",
                            description="Transfer back when complaint is resolved and customer needs general help",
                        ),
                    ],
                ),
                SquadMember(
                    assistant_id=vip_id,
                    assistant_name="VIP Concierge",
                    destinations=[],  # VIP doesn't transfer out
                ),
            ],
        )

        squad_result = await client.create_squad(squad_config)
        squad_id = squad_result["id"]
        print(f"  Created: {squad_id}")

        # Print results
        print(f"\n{'='*60}")
        print("Setup Complete! Add these to your .env file:")
        print(f"{'='*60}\n")
        print(f"VAPI_MAIN_ASSISTANT_ID={main_id}")
        print(f"VAPI_COMPLAINTS_ASSISTANT_ID={complaints_id}")
        print(f"VAPI_VIP_ASSISTANT_ID={vip_id}")
        print(f"VAPI_SQUAD_ID={squad_id}")
        print()

        return {
            "main_assistant_id": main_id,
            "complaints_assistant_id": complaints_id,
            "vip_assistant_id": vip_id,
            "squad_id": squad_id,
        }

    finally:
        await client.close()


async def main():
    """Main entry point."""
    # Get configuration from environment
    api_key = os.getenv("VAPI_API_KEY")
    if not api_key:
        print("Error: VAPI_API_KEY environment variable not set")
        print("Get your API key from https://vapi.ai/dashboard")
        sys.exit(1)

    webhook_url = os.getenv("WEBHOOK_BASE_URL", "http://localhost:8000")
    webhook_url = f"{webhook_url}/api/v1/vapi/webhook"

    webhook_secret = os.getenv("VAPI_WEBHOOK_SECRET", "")
    if not webhook_secret:
        print("Warning: VAPI_WEBHOOK_SECRET not set. Webhook verification will be disabled.")
        print("For production, generate a secret and set VAPI_WEBHOOK_SECRET")

    tenant_name = os.getenv("TENANT_NAME", "SkyWay Airlines")

    # Run setup
    result = await setup_vapi(
        api_key=api_key,
        webhook_url=webhook_url,
        webhook_secret=webhook_secret,
        tenant_name=tenant_name,
    )

    return result


if __name__ == "__main__":
    asyncio.run(main())
