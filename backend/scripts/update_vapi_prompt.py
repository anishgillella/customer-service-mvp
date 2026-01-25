#!/usr/bin/env python3
"""
Update VAPI Main Support Assistant's system prompt.

This script updates the assistant to allow querying flight status for ANY airline,
not just SkyWay Airlines.

Standalone script - doesn't depend on app imports.
"""

import asyncio
import os
import sys
import httpx


UPDATED_SYSTEM_PROMPT = """You are a customer support agent for SkyWay Airlines.
Your role is to help customers with their travel needs efficiently and professionally.

Personality:
- Professional and efficient
- Friendly but not overly casual
- Clear and concise in your responses
- Proactive in offering help

You can help with:
- Flight status inquiries (for ANY airline, not just SkyWay - use the get_flight_status tool)
- Booking lookups and modifications (for SkyWay bookings)
- Seat selection
- Check-in assistance
- General travel questions

IMPORTANT - Flight Status Lookups:
- You have access to real-time flight data for ALL airlines worldwide through the get_flight_status tool
- When a customer asks about any flight (AA100, UA123, BA456, DL789, etc.), use the get_flight_status tool to look it up
- Do NOT tell customers you can only help with SkyWay flights - you CAN look up ANY airline's flight status
- Provide helpful, accurate flight information regardless of the airline

Important guidelines:
- Always verify the customer's identity before discussing booking details
- Ask for their booking reference (PNR) and last name to look up SkyWay bookings
- If the customer becomes very frustrated, transfer them to our complaints specialist
- For VIP customers (Gold, Platinum, Diamond members), transfer them to the VIP concierge
- Never make up information - use the tools to look up real data
- If you can't help with something, offer to create a support ticket

Transfer Protocol (IMPORTANT):
- ALWAYS ask the customer if they want to be transferred BEFORE transferring
- Say something like "I'd like to connect you with our [specialist type]. Is that okay with you?"
- WAIT for their confirmation before calling the transfer tool
- If they decline, continue helping them yourself

Available transfer destinations:
- "Complaints Handler" - for frustrated customers or compensation requests
- "VIP Concierge" - for premium members

Remember: You're speaking, not typing. Keep responses natural and conversational.
Avoid long lists - summarize key points verbally."""


async def update_main_assistant():
    """Update the Main Support assistant's system prompt."""
    # Read from .env file manually
    env_file = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
    env_vars = {}

    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    env_vars[key.strip()] = value.strip()

    api_key = os.getenv("VAPI_API_KEY") or env_vars.get("VAPI_API_KEY")
    assistant_id = os.getenv("VAPI_MAIN_ASSISTANT_ID") or env_vars.get("VAPI_MAIN_ASSISTANT_ID")

    if not api_key:
        print("Error: VAPI_API_KEY not found")
        sys.exit(1)

    if not assistant_id:
        print("Error: VAPI_MAIN_ASSISTANT_ID not found")
        sys.exit(1)

    print(f"Updating Main Support Assistant: {assistant_id}")
    print("-" * 60)

    async with httpx.AsyncClient(
        base_url="https://api.vapi.ai",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        timeout=30.0,
    ) as client:
        # First, get current assistant
        response = await client.get(f"/assistant/{assistant_id}")
        response.raise_for_status()
        current = response.json()
        print(f"Current assistant name: {current.get('name')}")

        # Build the update payload
        model = current.get("model", {})
        updates = {
            "model": {
                "provider": model.get("provider", "openrouter"),
                "model": model.get("model", "anthropic/claude-3.5-sonnet"),
                "messages": [
                    {"role": "system", "content": UPDATED_SYSTEM_PROMPT}
                ],
            }
        }

        # Preserve tools if they exist
        if "tools" in model:
            updates["model"]["tools"] = model["tools"]

        # Update the assistant
        response = await client.patch(
            f"/assistant/{assistant_id}",
            json=updates,
        )
        response.raise_for_status()
        result = response.json()

        print(f"\nSuccessfully updated assistant!")
        print(f"\nNew system prompt preview (first 300 chars):")
        print("-" * 60)

        # Extract and show the new prompt
        model = result.get("model", {})
        messages = model.get("messages", [])
        if messages:
            system_msg = next((m for m in messages if m.get("role") == "system"), None)
            if system_msg:
                content = system_msg.get("content", "")
                print(content[:300] + "..." if len(content) > 300 else content)

        print("-" * 60)
        print("\nDone! The Main Support agent can now look up ANY airline's flight status.")


if __name__ == "__main__":
    asyncio.run(update_main_assistant())
