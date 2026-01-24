#!/usr/bin/env python3
"""
Twilio Setup Script

This script configures Twilio phone number webhooks to point to your backend.

Usage:
    python scripts/setup_twilio.py

Requirements:
    - TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN in environment
    - TWILIO_PHONE_NUMBER set to your Twilio number
    - WEBHOOK_BASE_URL set to your public URL (e.g., ngrok)
"""

import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load environment variables from root .env
from dotenv import load_dotenv
root_env = Path(__file__).parent.parent.parent / ".env"
load_dotenv(root_env)


def main():
    """Configure Twilio webhooks."""
    from twilio.rest import Client
    from twilio.base.exceptions import TwilioRestException

    # Get credentials
    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    phone_number = os.getenv("TWILIO_PHONE_NUMBER")
    webhook_base_url = os.getenv("WEBHOOK_BASE_URL")

    if not all([account_sid, auth_token, phone_number, webhook_base_url]):
        print("Error: Missing required environment variables:")
        if not account_sid:
            print("  - TWILIO_ACCOUNT_SID")
        if not auth_token:
            print("  - TWILIO_AUTH_TOKEN")
        if not phone_number:
            print("  - TWILIO_PHONE_NUMBER")
        if not webhook_base_url:
            print("  - WEBHOOK_BASE_URL")
        sys.exit(1)

    print("=" * 60)
    print("Twilio SMS Setup")
    print("=" * 60)
    print(f"Account SID: {account_sid[:6]}...{account_sid[-4:]}")
    print(f"Phone Number: {phone_number}")
    print(f"Webhook URL: {webhook_base_url}")
    print()

    # Create client
    client = Client(account_sid, auth_token)

    # Webhook URLs
    sms_webhook = f"{webhook_base_url}/api/v1/twilio/webhook"
    fallback_webhook = f"{webhook_base_url}/api/v1/twilio/fallback"
    status_webhook = f"{webhook_base_url}/api/v1/twilio/status"

    print("Webhook endpoints:")
    print(f"  SMS Webhook: {sms_webhook}")
    print(f"  Fallback: {fallback_webhook}")
    print(f"  Status Callback: {status_webhook}")
    print()

    try:
        # Find the phone number resource
        print(f"Looking up phone number {phone_number}...")
        incoming_numbers = client.incoming_phone_numbers.list(
            phone_number=phone_number
        )

        if not incoming_numbers:
            print(f"Error: Phone number {phone_number} not found in your Twilio account")
            sys.exit(1)

        phone_sid = incoming_numbers[0].sid
        print(f"Found phone number SID: {phone_sid}")
        print()

        # Update webhooks
        print("Updating webhook configuration...")
        updated_number = client.incoming_phone_numbers(phone_sid).update(
            sms_url=sms_webhook,
            sms_method="POST",
            sms_fallback_url=fallback_webhook,
            sms_fallback_method="POST",
        )

        print("✓ Webhooks configured successfully!")
        print()
        print("Configuration:")
        print(f"  SMS URL: {updated_number.sms_url}")
        print(f"  SMS Method: {updated_number.sms_method}")
        print(f"  Fallback URL: {updated_number.sms_fallback_url}")
        print()

        # Test account info
        account = client.api.accounts(account_sid).fetch()
        print("Account Info:")
        print(f"  Name: {account.friendly_name}")
        print(f"  Status: {account.status}")
        print()

        print("=" * 60)
        print("Setup Complete!")
        print("=" * 60)
        print()
        print("Your Twilio phone number is now configured to send incoming")
        print("SMS messages to your backend. Make sure your backend is running")
        print("and accessible at the webhook URL.")
        print()
        print("Test by sending an SMS to your Twilio number:")
        print(f"  {phone_number}")
        print()

    except TwilioRestException as e:
        print(f"Twilio API Error: {e.code} - {e.msg}")
        sys.exit(1)


if __name__ == "__main__":
    main()
