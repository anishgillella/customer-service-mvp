# SMS Channel - Twilio

## Overview

SMS is handled through Twilio, primarily for:
- **Outbound notifications** (delays, gate changes, reminders)
- **2-way conversations** (customers can reply)

**Development Stack:**
- Twilio free trial ($15 credits)
- Your personal phone number for testing

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                    OUTBOUND SMS (Notifications)                      │
│                                                                      │
│   Flight Delay Detected                                             │
│          │                                                          │
│          ▼                                                          │
│   Our Backend ─────▶ Twilio API ─────▶ Customer Phone               │
│                                                                      │
│   "Your flight AA123 is delayed 2 hours. New departure: 4:30 PM"   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                    INBOUND SMS (Replies)                             │
│                                                                      │
│   Customer replies: "HELP" or "Show me options"                     │
│          │                                                          │
│          ▼                                                          │
│   Twilio Webhook ─────▶ Our Backend ─────▶ AI Processing            │
│          │                                                          │
│          ▼                                                          │
│   Twilio API ─────▶ Response to Customer                            │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Twilio Setup

### 1. Create Twilio Account

```bash
# Sign up at https://www.twilio.com
# Free trial includes:
# - $15 in credits
# - Free trial phone number
# - Ability to send to verified numbers
```

### 2. Get Phone Number

```bash
# In Twilio Console:
# 1. Phone Numbers → Buy a Number
# 2. Select country and capabilities (SMS)
# 3. Purchase (~$1/month)

# For free trial, you get one free number
```

### 3. Configure Webhook

```bash
# In Twilio Console:
# 1. Phone Numbers → Active Numbers → Your Number
# 2. Under "Messaging":
#    - "A MESSAGE COMES IN" → Webhook
#    - URL: https://your-domain.com/api/sms/webhook
#    - Method: POST
```

### 4. Environment Variables

```bash
# .env

# From Twilio Console (Account → Account Info)
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token

# Your Twilio phone number
TWILIO_PHONE_NUMBER=+1234567890

# For development: your personal phone to receive test SMS
TEST_PHONE_NUMBER=+1987654321
```

---

## Implementation

### Twilio Client

```python
# app/integrations/twilio_sms.py

from twilio.rest import Client
from twilio.request_validator import RequestValidator
import os

class TwilioSMSClient:
    """
    Twilio SMS client for sending and receiving messages.
    """

    def __init__(self):
        self.account_sid = os.getenv('TWILIO_ACCOUNT_SID')
        self.auth_token = os.getenv('TWILIO_AUTH_TOKEN')
        self.phone_number = os.getenv('TWILIO_PHONE_NUMBER')

        self.client = Client(self.account_sid, self.auth_token)
        self.validator = RequestValidator(self.auth_token)

    async def send_sms(
        self,
        to: str,
        body: str,
        status_callback: str = None
    ) -> str:
        """
        Send an SMS message.

        Args:
            to: Recipient phone number (E.164 format: +1234567890)
            body: Message text (max 1600 chars, will be split into segments)
            status_callback: URL to receive delivery status

        Returns:
            Message SID
        """

        message = self.client.messages.create(
            body=body,
            from_=self.phone_number,
            to=to,
            status_callback=status_callback
        )

        return message.sid

    async def send_notification(
        self,
        to: str,
        template: str,
        variables: dict
    ) -> str:
        """
        Send a templated notification SMS.
        """

        body = self._render_template(template, variables)
        return await self.send_sms(to, body)

    def _render_template(self, template: str, variables: dict) -> str:
        """Render SMS template with variables."""

        templates = {
            'flight_delay': (
                "{airline}: Flight {flight} delayed {delay_hours}hr. "
                "New dep: {new_time}. "
                "Reply HELP for options or CALL for callback."
            ),
            'flight_cancelled': (
                "{airline}: Flight {flight} CANCELLED. "
                "We're rebooking you. Check email or reply CALL for immediate help."
            ),
            'gate_change': (
                "{airline}: Gate change for {flight}. "
                "New gate: {new_gate}. Boarding starts {boarding_time}."
            ),
            'checkin_reminder': (
                "{airline}: Check-in now open for {flight} on {date}. "
                "Visit {checkin_url} or reply CHECKIN."
            ),
            'boarding_reminder': (
                "{airline}: Boarding soon! {flight} gate {gate} closes in 20min. "
                "Please proceed to gate."
            )
        }

        template_str = templates.get(template, template)
        return template_str.format(**variables)

    def verify_webhook(self, url: str, params: dict, signature: str) -> bool:
        """Verify Twilio webhook signature."""

        return self.validator.validate(url, params, signature)
```

---

## Webhook Handler

```python
# app/api/routes/sms.py

from fastapi import APIRouter, Request, HTTPException, Form
from twilio.twiml.messaging_response import MessagingResponse
from app.integrations.twilio_sms import TwilioSMSClient
from app.services.sms_processor import SMSProcessor

router = APIRouter(prefix="/api/sms", tags=["sms"])
twilio_client = TwilioSMSClient()
sms_processor = SMSProcessor()


@router.post("/webhook")
async def sms_webhook(
    request: Request,
    From: str = Form(...),
    To: str = Form(...),
    Body: str = Form(...),
    MessageSid: str = Form(...)
):
    """
    Handle incoming SMS from Twilio.
    """

    # Verify webhook signature
    signature = request.headers.get("X-Twilio-Signature", "")
    url = str(request.url)
    params = dict(await request.form())

    if not twilio_client.verify_webhook(url, params, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")

    # Process the incoming message
    response_text = await sms_processor.process_incoming(
        from_number=From,
        to_number=To,
        body=Body,
        message_sid=MessageSid
    )

    # Return TwiML response
    twiml = MessagingResponse()
    twiml.message(response_text)

    return Response(content=str(twiml), media_type="application/xml")


@router.post("/status")
async def sms_status_callback(
    request: Request,
    MessageSid: str = Form(...),
    MessageStatus: str = Form(...),
    To: str = Form(...)
):
    """
    Handle SMS delivery status updates.
    """

    # Log delivery status
    await sms_processor.update_delivery_status(
        message_sid=MessageSid,
        status=MessageStatus,
        to_number=To
    )

    return {"status": "ok"}
```

---

## SMS Processor

```python
# app/services/sms_processor.py

from app.integrations.twilio_sms import TwilioSMSClient
from app.services.conversation import ConversationService
from app.services.ai import AIService

class SMSProcessor:
    """
    Processes incoming SMS and generates responses.
    """

    def __init__(self):
        self.twilio = TwilioSMSClient()
        self.conversation_service = ConversationService()
        self.ai_service = AIService()

    async def process_incoming(
        self,
        from_number: str,
        to_number: str,
        body: str,
        message_sid: str
    ) -> str:
        """
        Process incoming SMS and return response.
        """

        # Normalize phone number
        from_number = self._normalize_phone(from_number)

        # Check for quick commands
        quick_response = await self._handle_quick_commands(body, from_number)
        if quick_response:
            return quick_response

        # Get or create conversation
        conversation = await self.conversation_service.get_or_create_by_identifier(
            tenant_id=self._get_tenant_id(),
            identifier=from_number,
            identifier_type='phone',
            channel='sms'
        )

        # Store incoming message
        await self.conversation_service.add_message(
            conversation_id=conversation.id,
            role='customer',
            content=body,
            metadata={'message_sid': message_sid}
        )

        # Process through AI
        response = await self.ai_service.process_message(
            conversation_id=conversation.id,
            message=body
        )

        # Format for SMS (160 char segments)
        sms_response = self._format_for_sms(response.text)

        # Store outgoing message
        await self.conversation_service.add_message(
            conversation_id=conversation.id,
            role='agent',
            content=sms_response
        )

        return sms_response

    async def _handle_quick_commands(
        self,
        body: str,
        from_number: str
    ) -> str | None:
        """
        Handle quick SMS commands without AI processing.
        """

        command = body.strip().upper()

        if command == 'HELP':
            return (
                "Reply with:\n"
                "STATUS - Flight status\n"
                "CHECKIN - Online check-in\n"
                "CALL - Request callback\n"
                "STOP - Unsubscribe"
            )

        if command == 'STOP':
            await self._unsubscribe(from_number)
            return "You've been unsubscribed. Reply START to resubscribe."

        if command == 'START':
            await self._resubscribe(from_number)
            return "Welcome back! You'll receive flight notifications again."

        if command == 'CALL':
            await self._request_callback(from_number)
            return "Got it! We'll call you within 10 minutes."

        if command == 'STATUS':
            status = await self._get_quick_status(from_number)
            return status

        if command == 'CHECKIN':
            return await self._get_checkin_link(from_number)

        return None  # Not a quick command, use AI

    def _format_for_sms(self, text: str, max_length: int = 160) -> str:
        """
        Format text for SMS.
        Keep under 160 chars if possible, otherwise Twilio will split.
        """

        # Remove markdown formatting
        text = text.replace('**', '').replace('*', '')
        text = text.replace('- ', '• ')

        # Truncate if too long
        if len(text) > 320:  # Allow 2 segments max for AI responses
            text = text[:317] + "..."

        return text

    def _normalize_phone(self, phone: str) -> str:
        """Normalize phone to E.164 format."""

        # Remove any non-digit characters except +
        import re
        phone = re.sub(r'[^\d+]', '', phone)

        # Ensure starts with +
        if not phone.startswith('+'):
            phone = '+' + phone

        return phone

    async def update_delivery_status(
        self,
        message_sid: str,
        status: str,
        to_number: str
    ):
        """Track SMS delivery status."""

        # Status can be: queued, sent, delivered, failed, undelivered

        if status in ['failed', 'undelivered']:
            logger.warning(f"SMS delivery failed: {message_sid} to {to_number}")
            # Could trigger fallback (email, voice call)

        await self.analytics.track({
            'event': 'sms_status',
            'message_sid': message_sid,
            'status': status,
            'to': to_number
        })
```

---

## Notification Service

```python
# app/services/notifications.py

from app.integrations.twilio_sms import TwilioSMSClient

class NotificationService:
    """
    Send proactive notifications to customers.
    """

    def __init__(self):
        self.twilio = TwilioSMSClient()

    async def notify_flight_delay(
        self,
        booking: Booking,
        delay_info: dict
    ):
        """
        Notify customer about flight delay.
        """

        if not booking.contact_phone:
            return  # No phone number

        # Check notification preferences
        if not await self._should_notify_sms(booking.customer_id):
            return

        await self.twilio.send_notification(
            to=booking.contact_phone,
            template='flight_delay',
            variables={
                'airline': booking.tenant.name,
                'flight': delay_info['flight_number'],
                'delay_hours': delay_info['delay_hours'],
                'new_time': delay_info['new_departure_time']
            }
        )

        # Log notification
        await self._log_notification(booking.id, 'flight_delay', 'sms')

    async def notify_gate_change(
        self,
        booking: Booking,
        gate_info: dict
    ):
        """
        Notify customer about gate change.
        """

        if not booking.contact_phone:
            return

        await self.twilio.send_notification(
            to=booking.contact_phone,
            template='gate_change',
            variables={
                'airline': booking.tenant.name,
                'flight': gate_info['flight_number'],
                'new_gate': gate_info['new_gate'],
                'boarding_time': gate_info['boarding_time']
            }
        )

    async def send_checkin_reminder(
        self,
        booking: Booking
    ):
        """
        Send check-in reminder 24 hours before departure.
        """

        if not booking.contact_phone:
            return

        await self.twilio.send_notification(
            to=booking.contact_phone,
            template='checkin_reminder',
            variables={
                'airline': booking.tenant.name,
                'flight': booking.segments[0].flight_number,
                'date': booking.segments[0].departure.strftime('%b %d'),
                'checkin_url': f"https://app.example.com/checkin/{booking.pnr}"
            }
        )

    async def send_boarding_reminder(
        self,
        booking: Booking,
        gate: str
    ):
        """
        Send boarding reminder 45 minutes before departure.
        """

        if not booking.contact_phone:
            return

        await self.twilio.send_notification(
            to=booking.contact_phone,
            template='boarding_reminder',
            variables={
                'airline': booking.tenant.name,
                'flight': booking.segments[0].flight_number,
                'gate': gate
            }
        )
```

---

## Scheduled Notifications

```python
# app/tasks/notifications.py

from celery import Celery
from datetime import datetime, timedelta
from app.services.notifications import NotificationService

celery_app = Celery('notifications')


@celery_app.task
async def send_checkin_reminders():
    """
    Send check-in reminders for flights departing in ~24 hours.
    Runs every hour.
    """

    notification_service = NotificationService()

    # Find bookings with departure in 23-25 hours
    now = datetime.utcnow()
    window_start = now + timedelta(hours=23)
    window_end = now + timedelta(hours=25)

    bookings = await get_bookings_in_window(window_start, window_end)

    for booking in bookings:
        # Skip if already sent
        if await has_sent_notification(booking.id, 'checkin_reminder'):
            continue

        await notification_service.send_checkin_reminder(booking)


@celery_app.task
async def send_boarding_reminders():
    """
    Send boarding reminders 45 minutes before departure.
    Runs every 5 minutes.
    """

    notification_service = NotificationService()

    now = datetime.utcnow()
    window_start = now + timedelta(minutes=40)
    window_end = now + timedelta(minutes=50)

    bookings = await get_checked_in_bookings_in_window(window_start, window_end)

    for booking in bookings:
        if await has_sent_notification(booking.id, 'boarding_reminder'):
            continue

        # Get current gate
        flight = await get_flight_status(booking.segments[0].flight_number)

        await notification_service.send_boarding_reminder(
            booking,
            gate=flight.gate
        )


# Schedule
celery_app.conf.beat_schedule = {
    'checkin-reminders': {
        'task': 'app.tasks.notifications.send_checkin_reminders',
        'schedule': 3600.0,  # Every hour
    },
    'boarding-reminders': {
        'task': 'app.tasks.notifications.send_boarding_reminders',
        'schedule': 300.0,  # Every 5 minutes
    },
}
```

---

## Testing

### Send Test SMS

```python
# scripts/test_sms.py

import asyncio
import os
from app.integrations.twilio_sms import TwilioSMSClient

async def test_send_sms():
    client = TwilioSMSClient()

    # Send to your test phone
    test_phone = os.getenv('TEST_PHONE_NUMBER')

    message_sid = await client.send_sms(
        to=test_phone,
        body="Test message from Humoniq! Reply HELP for options."
    )

    print(f"Sent SMS: {message_sid}")


async def test_template():
    client = TwilioSMSClient()
    test_phone = os.getenv('TEST_PHONE_NUMBER')

    message_sid = await client.send_notification(
        to=test_phone,
        template='flight_delay',
        variables={
            'airline': 'SkyWay',
            'flight': 'AA123',
            'delay_hours': 2,
            'new_time': '4:30 PM'
        }
    )

    print(f"Sent notification: {message_sid}")


if __name__ == '__main__':
    asyncio.run(test_send_sms())
```

### Test Webhook Locally

```bash
# Use ngrok to expose local server
ngrok http 8000

# Update Twilio webhook URL:
# https://abc123.ngrok.io/api/sms/webhook

# Send SMS to your Twilio number
# Check logs for incoming webhook
```

---

## Cost Management

### Twilio Pricing

| Item | Cost |
|------|------|
| SMS outbound (US) | $0.0079/message |
| SMS inbound (US) | $0.0079/message |
| Phone number | $1.00/month |
| MMS outbound | $0.02/message |

### Free Trial Limits

- $15 in credits (~1,900 SMS)
- Can only send to verified phone numbers
- Messages include "Sent from Twilio trial account" prefix

### Cost Optimization

```python
# Track SMS costs
async def track_sms_cost(message_sid: str, direction: str):
    cost_per_sms = 0.0079  # US rate

    await analytics.track({
        'event': 'sms_sent',
        'message_sid': message_sid,
        'direction': direction,
        'cost_usd': cost_per_sms
    })
```

---

## SMS Best Practices

### Character Limits

| Type | Limit |
|------|-------|
| Standard SMS | 160 characters |
| Concatenated SMS | 153 chars/segment (7 chars for headers) |
| Max segments | 10 (1530 chars total) |

### Compliance

```python
# Required for US SMS
# 1. STOP/START/HELP keywords
# 2. Opt-out mechanism
# 3. Business identification

# All templates include:
# - Airline/company name
# - HELP option
# - STOP option (for marketing)
```

### Delivery Optimization

```python
# Send during reasonable hours
def should_send_sms(customer_timezone: str) -> bool:
    """Check if it's a reasonable hour to send SMS."""

    from datetime import datetime
    import pytz

    tz = pytz.timezone(customer_timezone or 'America/New_York')
    local_time = datetime.now(tz)
    hour = local_time.hour

    # Send between 8 AM and 9 PM local time
    return 8 <= hour <= 21
```

---

## Error Handling

```python
class SMSErrorHandler:

    async def handle_send_error(self, error: Exception, to: str, body: str):
        """Handle SMS send failures."""

        if "unverified" in str(error).lower():
            # Trial account limitation
            logger.warning(f"Cannot send to unverified number: {to}")
            return

        if "blacklisted" in str(error).lower():
            # Number opted out
            await self.mark_unsubscribed(to)
            return

        # Log error and potentially retry
        logger.error(f"SMS send failed: {error}")

        # Queue for retry
        await self.queue_for_retry(to, body)
```
