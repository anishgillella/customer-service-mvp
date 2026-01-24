#!/usr/bin/env python3
"""
Configure VAPI Phone Number for Inbound/Outbound Calls.

This script helps you:
1. List available phone numbers in your VAPI account
2. Assign a phone number to your Main Support assistant (for inbound)
3. Get the phone number ID for outbound calls

Usage:
    cd backend
    python scripts/configure_vapi_phone.py

Prerequisites:
    - Purchase a phone number in VAPI Dashboard: https://dashboard.vapi.ai/phone-numbers
    - Have your VAPI_API_KEY set in .env
"""

import asyncio
import os
import sys
from pathlib import Path

import httpx

# Load .env from root
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent.parent / ".env")


async def list_phone_numbers(client: httpx.AsyncClient) -> list[dict]:
    """List all phone numbers in the VAPI account."""
    response = await client.get("/phone-number")
    response.raise_for_status()
    return response.json()


async def get_phone_number(client: httpx.AsyncClient, phone_id: str) -> dict:
    """Get details of a specific phone number."""
    response = await client.get(f"/phone-number/{phone_id}")
    response.raise_for_status()
    return response.json()


async def update_phone_number(
    client: httpx.AsyncClient,
    phone_id: str,
    assistant_id: str | None = None,
    squad_id: str | None = None,
) -> dict:
    """Update a phone number to assign an assistant or squad for inbound calls."""
    body = {}
    if assistant_id:
        body["assistantId"] = assistant_id
    if squad_id:
        body["squadId"] = squad_id

    response = await client.patch(f"/phone-number/{phone_id}", json=body)
    response.raise_for_status()
    return response.json()


async def main():
    """Main entry point."""

    # Get configuration from environment
    api_key = os.getenv("VAPI_API_KEY")
    main_assistant_id = os.getenv("VAPI_MAIN_ASSISTANT_ID")
    squad_id = os.getenv("VAPI_SQUAD_ID")

    if not api_key:
        print("❌ Error: VAPI_API_KEY not set in .env")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("VAPI Phone Number Configuration")
    print("=" * 60 + "\n")

    async with httpx.AsyncClient(
        base_url="https://api.vapi.ai",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        timeout=30.0,
    ) as client:

        # List phone numbers
        print("📞 Fetching your VAPI phone numbers...\n")
        try:
            phone_numbers = await list_phone_numbers(client)
        except httpx.HTTPStatusError as e:
            print(f"❌ Failed to list phone numbers: {e.response.status_code}")
            print(f"   {e.response.text}")
            sys.exit(1)

        if not phone_numbers:
            print("❌ No phone numbers found in your VAPI account.")
            print("\nTo add a phone number:")
            print("1. Go to https://dashboard.vapi.ai/phone-numbers")
            print("2. Click 'Buy Number' or 'Import Number'")
            print("3. Run this script again")
            sys.exit(0)

        print(f"Found {len(phone_numbers)} phone number(s):\n")
        for i, phone in enumerate(phone_numbers, 1):
            print(f"  {i}. {phone.get('number', 'Unknown')}")
            print(f"     ID: {phone.get('id')}")
            print(f"     Provider: {phone.get('provider', 'Unknown')}")
            current_assistant = phone.get("assistantId")
            current_squad = phone.get("squadId")
            if current_squad:
                print(f"     Assigned to Squad: {current_squad}")
            elif current_assistant:
                print(f"     Assigned to Assistant: {current_assistant}")
            else:
                print("     ⚠️  Not assigned to any assistant")
            print()

        # Select a phone number
        if len(phone_numbers) == 1:
            selected = phone_numbers[0]
            print(f"Using the only phone number: {selected.get('number')}")
        else:
            while True:
                try:
                    choice = input(f"Select a phone number (1-{len(phone_numbers)}): ")
                    idx = int(choice) - 1
                    if 0 <= idx < len(phone_numbers):
                        selected = phone_numbers[idx]
                        break
                    print("Invalid selection")
                except ValueError:
                    print("Please enter a number")

        phone_id = selected.get("id")
        phone_number = selected.get("number")

        # Ask what to do
        print(f"\n{'='*60}")
        print(f"Selected: {phone_number} (ID: {phone_id})")
        print("=" * 60 + "\n")

        print("Options:")
        print("  1. Assign to Main Support Assistant (single agent)")
        print("  2. Assign to Squad (multi-agent with handoffs)")
        print("  3. Just show the phone number ID (for .env)")
        print("  4. Exit")

        choice = input("\nSelect an option (1-4): ").strip()

        if choice == "1":
            if not main_assistant_id:
                print("\n❌ VAPI_MAIN_ASSISTANT_ID not set in .env")
                sys.exit(1)

            print(f"\nAssigning {phone_number} to Main Support Assistant...")
            result = await update_phone_number(client, phone_id, assistant_id=main_assistant_id)
            print(f"✅ Phone number assigned to assistant: {main_assistant_id}")

        elif choice == "2":
            if not squad_id:
                print("\n❌ VAPI_SQUAD_ID not set in .env")
                sys.exit(1)

            print(f"\nAssigning {phone_number} to Squad...")
            result = await update_phone_number(client, phone_id, squad_id=squad_id)
            print(f"✅ Phone number assigned to squad: {squad_id}")

        elif choice == "3":
            pass  # Just show the ID below

        else:
            print("\nExiting.")
            sys.exit(0)

        # Print the phone number ID for .env
        print(f"\n{'='*60}")
        print("📋 Add this to your .env file for outbound calls:")
        print("=" * 60)
        print(f"\nVAPI_PHONE_NUMBER_ID={phone_id}\n")

        print("=" * 60)
        print("✅ Configuration Complete!")
        print("=" * 60)
        print(f"\nInbound: Customers can call {phone_number}")
        print("         → AI assistant will answer automatically")
        print(f"\nOutbound: Click 'Call Customer' in the UI")
        print(f"         → System will call from {phone_number}")
        print()


if __name__ == "__main__":
    asyncio.run(main())
