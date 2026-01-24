#!/usr/bin/env python3
"""
Update existing VAPI assistants to use OpenAI/GPT-4o-mini.

Usage:
    cd backend
    python scripts/update_vapi_assistants.py
"""

import asyncio
import os
import sys
from pathlib import Path

import httpx

# Load .env from root
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent.parent / ".env")


async def update_assistant(client: httpx.AsyncClient, assistant_id: str, name: str) -> bool:
    """Update an assistant to use OpenAI/GPT-4o-mini."""
    try:
        # Update only the model configuration
        response = await client.patch(
            f"/assistant/{assistant_id}",
            json={
                "model": {
                    "provider": "openai",
                    "model": "gpt-4o-mini",
                }
            }
        )
        response.raise_for_status()
        print(f"   ✓ Updated {name}: {assistant_id}")
        return True
    except httpx.HTTPStatusError as e:
        print(f"   ✗ Failed to update {name}: {e.response.status_code}")
        print(f"     Response: {e.response.text}")
        return False


async def main():
    """Update all VAPI assistants."""

    # Get configuration from environment
    api_key = os.getenv("VAPI_API_KEY")
    main_id = os.getenv("VAPI_MAIN_ASSISTANT_ID")
    complaints_id = os.getenv("VAPI_COMPLAINTS_ASSISTANT_ID")
    vip_id = os.getenv("VAPI_VIP_ASSISTANT_ID")

    if not api_key:
        print("❌ Error: VAPI_API_KEY not set in .env")
        sys.exit(1)

    if not all([main_id, complaints_id, vip_id]):
        print("❌ Error: Missing assistant IDs in .env")
        print(f"   VAPI_MAIN_ASSISTANT_ID: {main_id or 'NOT SET'}")
        print(f"   VAPI_COMPLAINTS_ASSISTANT_ID: {complaints_id or 'NOT SET'}")
        print(f"   VAPI_VIP_ASSISTANT_ID: {vip_id or 'NOT SET'}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("Updating VAPI Assistants to OpenAI/GPT-4o-mini")
    print("=" * 60 + "\n")

    async with httpx.AsyncClient(
        base_url="https://api.vapi.ai",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        timeout=30.0,
    ) as client:

        # Update all three assistants
        results = []

        print("1. Updating Main Support Assistant...")
        results.append(await update_assistant(client, main_id, "Main Support"))

        print("2. Updating Complaints Handler Assistant...")
        results.append(await update_assistant(client, complaints_id, "Complaints Handler"))

        print("3. Updating VIP Concierge Assistant...")
        results.append(await update_assistant(client, vip_id, "VIP Concierge"))

    print("\n" + "=" * 60)
    if all(results):
        print("✅ All assistants updated successfully!")
        print("\nConfiguration:")
        print("  - Provider: OpenAI")
        print("  - Model: gpt-4o-mini")
    else:
        print("⚠️  Some updates failed. Check the errors above.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
