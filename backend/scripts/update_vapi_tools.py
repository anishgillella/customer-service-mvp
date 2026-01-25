#!/usr/bin/env python3
"""
Update VAPI assistants with the latest tool definitions.

This script updates all three assistants (Main Support, Complaints, VIP)
with the complete set of tools from our backend.

Usage:
    cd backend
    python scripts/update_vapi_tools.py
"""

import asyncio
import os
import sys
from pathlib import Path

import httpx

# Load .env from root
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent.parent / ".env")


def get_tools() -> list[dict]:
    """
    Get all tool definitions for VAPI assistants.

    These mirror the tools in app/agents/tools/ formatted for VAPI.
    """
    return [
        {
            "type": "function",
            "function": {
                "name": "get_flight_status",
                "description": (
                    "Get real-time status of a flight including delays, gate information, "
                    "and estimated times. Use when customer asks about flight status."
                ),
                "parameters": {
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
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_flights",
                "description": "Search for available flights between two airports",
                "parameters": {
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
            },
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
                            "description": "6-character booking reference",
                        },
                        "last_name": {
                            "type": "string",
                            "description": "Last name on the booking",
                        },
                    },
                    "required": ["pnr", "last_name"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "modify_booking",
                "description": "Modify an existing booking (change date or route)",
                "parameters": {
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
            },
        },
        {
            "type": "function",
            "function": {
                "name": "cancel_booking",
                "description": "Cancel a booking and process refund",
                "parameters": {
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
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_seat_map",
                "description": (
                    "Get available seats on a flight for seat selection. Shows seat map "
                    "with available and occupied seats. Use when customer wants to "
                    "choose or change their seat."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pnr": {
                            "type": "string",
                            "description": "6-character booking reference (PNR)",
                        },
                        "segment_id": {
                            "type": "string",
                            "description": "Flight segment ID (usually 'seg_1' for the first flight)",
                        },
                    },
                    "required": ["pnr"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "select_seat",
                "description": (
                    "Select or change a seat for a passenger on a booking. Use after "
                    "showing available seats from get_seat_map."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pnr": {
                            "type": "string",
                            "description": "6-character booking reference (PNR)",
                        },
                        "seat": {
                            "type": "string",
                            "description": "Desired seat (e.g., '12A', '23F')",
                        },
                        "passenger_id": {
                            "type": "string",
                            "description": "Passenger ID (usually 'pax_1')",
                        },
                        "segment_id": {
                            "type": "string",
                            "description": "Flight segment ID",
                        },
                    },
                    "required": ["pnr", "seat"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_knowledge_base",
                "description": "Search the knowledge base for policies, FAQs, and procedures",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search query",
                        },
                    },
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "send_email",
                "description": (
                    "Send an email to the customer. Use when customer asks you to "
                    "send them information via email, such as flight details, booking "
                    "confirmation, or any other information discussed during the call."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "to_email": {
                            "type": "string",
                            "description": "Recipient's email address",
                        },
                        "subject": {
                            "type": "string",
                            "description": "Email subject line",
                        },
                        "body": {
                            "type": "string",
                            "description": "Email body content (can include details discussed)",
                        },
                        "pnr": {
                            "type": "string",
                            "description": "Optional PNR to include booking details",
                        },
                    },
                    "required": ["to_email", "subject", "body"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_customer_email",
                "description": (
                    "Get the customer's email address from their booking. Use before "
                    "sending an email if you don't have their email address."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pnr": {
                            "type": "string",
                            "description": "Booking reference (PNR) to look up email from",
                        },
                        "phone": {
                            "type": "string",
                            "description": "Customer phone number to look up email from",
                        },
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "escalate_to_human",
                "description": "Escalate to a human agent and create a support ticket",
                "parameters": {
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
            },
        },
        {
            "type": "function",
            "function": {
                "name": "transfer_to_complaints",
                "description": (
                    "Transfer the call to the complaints specialist. "
                    "IMPORTANT: Before using this tool, you MUST first ask the customer if they would "
                    "like to be transferred. Say something like: 'I'd like to connect you with our "
                    "customer care specialist who can better assist with your concern. Is that okay?' "
                    "Only call this tool AFTER the customer agrees to the transfer."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "reason": {
                            "type": "string",
                            "description": "Brief reason for transfer",
                        },
                    },
                    "required": ["reason"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "transfer_to_vip",
                "description": (
                    "Transfer the call to VIP concierge for premium customers. "
                    "IMPORTANT: Before using this tool, you MUST first inform the customer and ask "
                    "if they'd like to be transferred. Say something like: 'As a valued member, I'd "
                    "like to connect you with your dedicated VIP concierge for personalized service. "
                    "Would you like me to transfer you?' Only call this tool AFTER the customer agrees."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "reason": {
                            "type": "string",
                            "description": "Brief reason for transfer",
                        },
                    },
                    "required": ["reason"],
                },
            },
        },
    ]


async def update_assistant_tools(
    client: httpx.AsyncClient,
    assistant_id: str,
    name: str,
    tools: list[dict],
) -> bool:
    """Update an assistant's tools."""
    try:
        # Get current assistant config
        response = await client.get(f"/assistant/{assistant_id}")
        response.raise_for_status()
        current = response.json()

        # Build update with current model config + new tools
        update = {
            "model": {
                **current.get("model", {}),
                "tools": tools,
            }
        }

        # Update assistant
        response = await client.patch(
            f"/assistant/{assistant_id}",
            json=update,
        )
        response.raise_for_status()
        print(f"   ✓ Updated {name}: {len(tools)} tools configured")
        return True

    except httpx.HTTPStatusError as e:
        print(f"   ✗ Failed to update {name}: {e.response.status_code}")
        try:
            print(f"     Response: {e.response.json()}")
        except Exception:
            print(f"     Response: {e.response.text}")
        return False


async def main():
    """Update all VAPI assistants with tools."""

    # Get configuration from environment
    api_key = os.getenv("VAPI_API_KEY")
    main_id = os.getenv("VAPI_MAIN_ASSISTANT_ID")
    complaints_id = os.getenv("VAPI_COMPLAINTS_ASSISTANT_ID")
    vip_id = os.getenv("VAPI_VIP_ASSISTANT_ID")
    webhook_url = os.getenv("WEBHOOK_BASE_URL", "http://localhost:8000")

    if not api_key:
        print("❌ Error: VAPI_API_KEY not set in .env")
        sys.exit(1)

    if not all([main_id, complaints_id, vip_id]):
        print("❌ Error: Missing assistant IDs in .env")
        print(f"   VAPI_MAIN_ASSISTANT_ID: {main_id or 'NOT SET'}")
        print(f"   VAPI_COMPLAINTS_ASSISTANT_ID: {complaints_id or 'NOT SET'}")
        print(f"   VAPI_VIP_ASSISTANT_ID: {vip_id or 'NOT SET'}")
        sys.exit(1)

    tools = get_tools()

    print("\n" + "=" * 60)
    print("Updating VAPI Assistants with Tools")
    print("=" * 60)
    print(f"\nTools to configure: {len(tools)}")
    for t in tools:
        print(f"  - {t['function']['name']}")
    print(f"\nWebhook URL: {webhook_url}/api/v1/vapi/webhook")
    print()

    async with httpx.AsyncClient(
        base_url="https://api.vapi.ai",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        timeout=30.0,
    ) as client:

        results = []

        print("1. Updating Main Support Assistant...")
        results.append(await update_assistant_tools(client, main_id, "Main Support", tools))

        print("2. Updating Complaints Handler Assistant...")
        results.append(await update_assistant_tools(client, complaints_id, "Complaints Handler", tools))

        print("3. Updating VIP Concierge Assistant...")
        results.append(await update_assistant_tools(client, vip_id, "VIP Concierge", tools))

    print("\n" + "=" * 60)
    if all(results):
        print("✅ All assistants updated successfully!")
        print(f"\nNext steps:")
        print(f"  1. Ensure your webhook is accessible at:")
        print(f"     {webhook_url}/api/v1/vapi/webhook")
        print(f"  2. Test by making a call to your VAPI phone number")
        print(f"  3. Ask the assistant to use one of the tools")
    else:
        print("⚠️  Some updates failed. Check the errors above.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
