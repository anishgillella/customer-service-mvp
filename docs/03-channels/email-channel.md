# Email Channel - Gmail API

## Overview

Email is handled through Gmail API for development, providing both inbound (receiving) and outbound (sending) capabilities using your personal Gmail account.

**Development Stack:**
- **Inbound**: Gmail API (polling for new emails)
- **Outbound**: Gmail API (sending responses)
- **Cost**: $0 (using personal Gmail)

**Production Migration**: For production, switch to Resend (outbound) + dedicated IMAP (inbound).

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                     CUSTOMER SENDS EMAIL                             │
│                                                                      │
│   customer@example.com  ─────▶  your-test@gmail.com                 │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        GMAIL API                                     │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                    POLLING JOB                               │   │
│   │                                                              │   │
│   │   Every 30 seconds:                                         │   │
│   │   1. Check for new unread emails                            │   │
│   │   2. Fetch email content                                    │   │
│   │   3. Mark as read                                           │   │
│   │   4. Send to processing                                     │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       OUR BACKEND                                    │
│                                                                      │
│   Email Processor ────▶ AI Orchestration ────▶ Response Generator   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      SEND RESPONSE                                   │
│                                                                      │
│   Gmail API  ─────▶  customer@example.com                           │
│   (as reply to original thread)                                      │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Gmail API Setup

### 1. Create Google Cloud Project

```bash
# Go to https://console.cloud.google.com
# 1. Create new project: "Humoniq Dev"
# 2. Enable Gmail API:
#    - APIs & Services → Library → Search "Gmail API" → Enable
# 3. Configure OAuth consent screen:
#    - User Type: External (for testing)
#    - App name: "Humoniq Dev"
#    - Scopes: gmail.readonly, gmail.send, gmail.modify
# 4. Create OAuth credentials:
#    - APIs & Services → Credentials → Create Credentials → OAuth client ID
#    - Application type: Desktop app
#    - Download JSON
```

### 2. Get Refresh Token

```python
# scripts/gmail_auth.py

from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle
import os

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.modify'
]

def get_credentials():
    """Get Gmail API credentials via OAuth flow."""

    creds = None

    # Check for existing token
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)

    # If no valid credentials, run OAuth flow
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json',  # Downloaded from Google Cloud Console
                SCOPES
            )
            creds = flow.run_local_server(port=0)

        # Save for future use
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)

    # Print refresh token for .env
    print(f"GMAIL_REFRESH_TOKEN={creds.refresh_token}")

    return creds

if __name__ == '__main__':
    get_credentials()
```

### 3. Environment Variables

```bash
# .env

# From Google Cloud Console (OAuth client)
GMAIL_CLIENT_ID=your_client_id.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=your_client_secret

# From running gmail_auth.py script
GMAIL_REFRESH_TOKEN=your_refresh_token

# Your Gmail address for testing
GMAIL_ADDRESS=your-test@gmail.com
```

---

## Implementation

### Gmail Client

```python
# app/integrations/gmail.py

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import base64
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

class GmailClient:
    """
    Gmail API client for sending and receiving emails.
    """

    def __init__(self):
        self.credentials = self._get_credentials()
        self.service = build('gmail', 'v1', credentials=self.credentials)
        self.user_id = 'me'  # Authenticated user

    def _get_credentials(self) -> Credentials:
        """Build credentials from environment variables."""

        return Credentials(
            token=None,
            refresh_token=os.getenv('GMAIL_REFRESH_TOKEN'),
            token_uri='https://oauth2.googleapis.com/token',
            client_id=os.getenv('GMAIL_CLIENT_ID'),
            client_secret=os.getenv('GMAIL_CLIENT_SECRET'),
            scopes=[
                'https://www.googleapis.com/auth/gmail.readonly',
                'https://www.googleapis.com/auth/gmail.send',
                'https://www.googleapis.com/auth/gmail.modify'
            ]
        )

    async def get_unread_emails(self, max_results: int = 10) -> list:
        """
        Fetch unread emails from inbox.
        """

        try:
            # Search for unread emails
            results = self.service.users().messages().list(
                userId=self.user_id,
                q='is:unread in:inbox',
                maxResults=max_results
            ).execute()

            messages = results.get('messages', [])

            emails = []
            for msg in messages:
                email_data = await self.get_email(msg['id'])
                emails.append(email_data)

            return emails

        except HttpError as e:
            logger.error(f"Gmail API error: {e}")
            return []

    async def get_email(self, message_id: str) -> dict:
        """
        Get full email content by ID.
        """

        message = self.service.users().messages().get(
            userId=self.user_id,
            id=message_id,
            format='full'
        ).execute()

        # Parse headers
        headers = {h['name']: h['value'] for h in message['payload']['headers']}

        # Parse body
        body = self._get_body(message['payload'])

        return {
            'id': message_id,
            'thread_id': message['threadId'],
            'from': headers.get('From', ''),
            'to': headers.get('To', ''),
            'subject': headers.get('Subject', ''),
            'date': headers.get('Date', ''),
            'body': body,
            'snippet': message.get('snippet', ''),
            'labels': message.get('labelIds', [])
        }

    def _get_body(self, payload: dict) -> str:
        """Extract email body from payload."""

        if 'body' in payload and payload['body'].get('data'):
            return base64.urlsafe_b64decode(payload['body']['data']).decode('utf-8')

        if 'parts' in payload:
            for part in payload['parts']:
                if part['mimeType'] == 'text/plain':
                    if part['body'].get('data'):
                        return base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
                elif part['mimeType'] == 'text/html':
                    if part['body'].get('data'):
                        # Could convert HTML to text here
                        return base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')

        return ''

    async def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        thread_id: str = None,
        html: bool = False
    ) -> str:
        """
        Send an email (or reply to a thread).
        """

        message = MIMEMultipart('alternative')
        message['To'] = to
        message['From'] = os.getenv('GMAIL_ADDRESS')
        message['Subject'] = subject

        # Add body
        if html:
            message.attach(MIMEText(body, 'html'))
        else:
            message.attach(MIMEText(body, 'plain'))

        # Encode
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')

        body_data = {'raw': raw}

        # If replying to thread
        if thread_id:
            body_data['threadId'] = thread_id

        try:
            sent = self.service.users().messages().send(
                userId=self.user_id,
                body=body_data
            ).execute()

            return sent['id']

        except HttpError as e:
            logger.error(f"Failed to send email: {e}")
            raise

    async def mark_as_read(self, message_id: str):
        """Mark email as read."""

        self.service.users().messages().modify(
            userId=self.user_id,
            id=message_id,
            body={'removeLabelIds': ['UNREAD']}
        ).execute()

    async def add_label(self, message_id: str, label: str):
        """Add a label to an email."""

        self.service.users().messages().modify(
            userId=self.user_id,
            id=message_id,
            body={'addLabelIds': [label]}
        ).execute()
```

---

## Email Processing Service

```python
# app/services/email_processor.py

from app.integrations.gmail import GmailClient
from app.services.conversation import ConversationService
from app.services.ai import AIService

class EmailProcessor:
    """
    Processes incoming emails through AI agents.
    """

    def __init__(self):
        self.gmail = GmailClient()
        self.conversation_service = ConversationService()
        self.ai_service = AIService()

    async def process_new_emails(self):
        """
        Poll for and process new emails.
        Called periodically by scheduler.
        """

        emails = await self.gmail.get_unread_emails()

        for email in emails:
            try:
                await self.process_email(email)
            except Exception as e:
                logger.error(f"Failed to process email {email['id']}: {e}")

    async def process_email(self, email: dict):
        """
        Process a single email.
        """

        # Extract sender info
        sender_email = self._parse_email_address(email['from'])
        subject = email['subject']
        body = email['body']

        # Check if this is a reply (existing thread)
        conversation = await self.find_existing_conversation(email['thread_id'])

        if not conversation:
            # New conversation
            conversation = await self.conversation_service.create_conversation(
                tenant_id=self.get_tenant_id(),  # Dev: use default tenant
                channel='email',
                customer_identifier=sender_email,
                metadata={
                    'thread_id': email['thread_id'],
                    'subject': subject
                }
            )

        # Store incoming message
        await self.conversation_service.add_message(
            conversation_id=conversation.id,
            role='customer',
            content=body,
            metadata={'email_id': email['id']}
        )

        # Mark as read
        await self.gmail.mark_as_read(email['id'])

        # Process through AI
        response = await self.ai_service.process_message(
            conversation_id=conversation.id,
            message=body
        )

        # Send reply
        await self.send_reply(
            to=sender_email,
            subject=f"Re: {subject}",
            body=response.text,
            thread_id=email['thread_id'],
            conversation_id=conversation.id
        )

    async def send_reply(
        self,
        to: str,
        subject: str,
        body: str,
        thread_id: str,
        conversation_id: str
    ):
        """
        Send AI response as email reply.
        """

        # Format response as email
        formatted_body = self._format_email_response(body)

        # Send via Gmail
        message_id = await self.gmail.send_email(
            to=to,
            subject=subject,
            body=formatted_body,
            thread_id=thread_id,
            html=True
        )

        # Store outgoing message
        await self.conversation_service.add_message(
            conversation_id=conversation_id,
            role='agent',
            content=body,
            metadata={'email_id': message_id}
        )

    def _format_email_response(self, text: str) -> str:
        """
        Format AI response as HTML email.
        """

        # Convert markdown-like formatting to HTML
        html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto;">
                {self._text_to_html(text)}

                <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">

                <p style="color: #666; font-size: 12px;">
                    This response was generated by our AI support assistant.
                    If you need to speak with a human, please reply with "HUMAN"
                    or call us at 1-800-XXX-XXXX.
                </p>
            </div>
        </body>
        </html>
        """

        return html

    def _text_to_html(self, text: str) -> str:
        """Convert plain text to HTML paragraphs."""

        paragraphs = text.split('\n\n')
        html_paragraphs = [f"<p>{p.replace(chr(10), '<br>')}</p>" for p in paragraphs]
        return ''.join(html_paragraphs)

    def _parse_email_address(self, from_header: str) -> str:
        """Extract email address from 'Name <email>' format."""

        import re
        match = re.search(r'<(.+?)>', from_header)
        if match:
            return match.group(1)
        return from_header

    async def find_existing_conversation(self, thread_id: str):
        """Find conversation by Gmail thread ID."""

        return await self.conversation_service.find_by_metadata(
            key='thread_id',
            value=thread_id
        )
```

---

## Polling Scheduler

```python
# app/tasks/email_poller.py

from celery import Celery
from celery.schedules import crontab
from app.services.email_processor import EmailProcessor

celery_app = Celery('email_poller')

# Configure Celery Beat schedule
celery_app.conf.beat_schedule = {
    'poll-emails': {
        'task': 'app.tasks.email_poller.poll_emails',
        'schedule': 30.0,  # Every 30 seconds
    },
}


@celery_app.task
async def poll_emails():
    """
    Celery task to poll for new emails.
    """

    processor = EmailProcessor()
    await processor.process_new_emails()


# Alternative: Simple async scheduler without Celery
import asyncio

async def email_polling_loop():
    """
    Simple polling loop for development.
    """

    processor = EmailProcessor()

    while True:
        try:
            await processor.process_new_emails()
        except Exception as e:
            logger.error(f"Email polling error: {e}")

        await asyncio.sleep(30)  # Poll every 30 seconds


# Start polling on app startup
@app.on_event("startup")
async def start_email_polling():
    asyncio.create_task(email_polling_loop())
```

---

## Email Templates

### Booking Confirmation

```python
# app/templates/email/booking_confirmation.py

def booking_confirmation_template(booking: dict) -> str:
    return f"""
    <html>
    <body style="font-family: Arial, sans-serif; color: #333;">
        <div style="max-width: 600px; margin: 0 auto; padding: 20px;">

            <h1 style="color: #0066cc;">Booking Confirmed!</h1>

            <p>Dear {booking['passenger_name']},</p>

            <p>Your booking has been confirmed. Here are your details:</p>

            <div style="background: #f5f5f5; padding: 20px; border-radius: 8px; margin: 20px 0;">
                <h2 style="margin-top: 0;">Booking Reference: {booking['pnr']}</h2>

                <table style="width: 100%; border-collapse: collapse;">
                    <tr>
                        <td style="padding: 8px 0;"><strong>Flight:</strong></td>
                        <td>{booking['flight_number']}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px 0;"><strong>Date:</strong></td>
                        <td>{booking['date']}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px 0;"><strong>Route:</strong></td>
                        <td>{booking['origin']} → {booking['destination']}</td>
                    </tr>
                    <tr>
                        <td style="padding: 8px 0;"><strong>Departure:</strong></td>
                        <td>{booking['departure_time']}</td>
                    </tr>
                </table>
            </div>

            <p>
                <a href="{booking['manage_booking_url']}"
                   style="background: #0066cc; color: white; padding: 12px 24px;
                          text-decoration: none; border-radius: 4px; display: inline-block;">
                    Manage Booking
                </a>
            </p>

            <p style="color: #666; font-size: 12px; margin-top: 30px;">
                If you have any questions, simply reply to this email and
                our AI assistant will help you.
            </p>

        </div>
    </body>
    </html>
    """
```

### Flight Delay Notification

```python
def flight_delay_template(delay_info: dict) -> str:
    return f"""
    <html>
    <body style="font-family: Arial, sans-serif; color: #333;">
        <div style="max-width: 600px; margin: 0 auto; padding: 20px;">

            <h1 style="color: #ff6600;">⚠️ Flight Schedule Change</h1>

            <p>Dear {delay_info['passenger_name']},</p>

            <p>We're writing to inform you about a change to your upcoming flight:</p>

            <div style="background: #fff3e0; padding: 20px; border-radius: 8px;
                        border-left: 4px solid #ff6600; margin: 20px 0;">

                <h3 style="margin-top: 0;">Flight {delay_info['flight_number']}</h3>

                <table style="width: 100%;">
                    <tr>
                        <td><strong>Original departure:</strong></td>
                        <td><s>{delay_info['original_time']}</s></td>
                    </tr>
                    <tr>
                        <td><strong>New departure:</strong></td>
                        <td style="color: #ff6600; font-weight: bold;">
                            {delay_info['new_time']}
                        </td>
                    </tr>
                    <tr>
                        <td><strong>Delay:</strong></td>
                        <td>{delay_info['delay_hours']} hours</td>
                    </tr>
                    <tr>
                        <td><strong>Reason:</strong></td>
                        <td>{delay_info['reason']}</td>
                    </tr>
                </table>
            </div>

            <p><strong>What you can do:</strong></p>
            <ul>
                <li>Keep this booking and arrive at the new time</li>
                <li>Request rebooking on an alternative flight</li>
                <li>Cancel for a full refund</li>
            </ul>

            <p>
                <a href="{delay_info['rebooking_url']}"
                   style="background: #0066cc; color: white; padding: 12px 24px;
                          text-decoration: none; border-radius: 4px; display: inline-block;">
                    View Options
                </a>
            </p>

        </div>
    </body>
    </html>
    """
```

---

## Testing

### Send Test Email

```python
# scripts/test_email.py

import asyncio
from app.integrations.gmail import GmailClient

async def test_send():
    client = GmailClient()

    # Send test email
    message_id = await client.send_email(
        to="your-other-email@example.com",
        subject="Test from Humoniq",
        body="<h1>Hello!</h1><p>This is a test email.</p>",
        html=True
    )

    print(f"Sent email: {message_id}")


async def test_receive():
    client = GmailClient()

    # Get unread emails
    emails = await client.get_unread_emails()

    for email in emails:
        print(f"From: {email['from']}")
        print(f"Subject: {email['subject']}")
        print(f"Body: {email['body'][:200]}...")
        print("---")


if __name__ == '__main__':
    asyncio.run(test_send())
    # asyncio.run(test_receive())
```

### Test Email Processing

```python
# scripts/test_email_processor.py

import asyncio
from app.services.email_processor import EmailProcessor

async def test_processing():
    processor = EmailProcessor()

    # Manually trigger processing
    await processor.process_new_emails()

    print("Processed new emails")


if __name__ == '__main__':
    asyncio.run(test_processing())
```

---

## Rate Limits

Gmail API has usage limits:

| Quota | Limit |
|-------|-------|
| Queries per day | 1,000,000,000 |
| Queries per 100 seconds per user | 250 |
| Send limit (regular Gmail) | 500 emails/day |
| Send limit (Workspace) | 2,000 emails/day |

For development with personal Gmail, 500 emails/day is plenty.

---

## Production Migration

When ready for production:

```python
# Production email stack:
# - Outbound: Resend or SendGrid
# - Inbound: Dedicated IMAP or SendGrid Inbound Parse

# The EmailProcessor interface stays the same,
# just swap the GmailClient for ResendClient + IMAPClient
```
