"""
Gmail API Integration.

Handles sending and receiving emails via Gmail API for development.
Production would use Resend (outbound) + dedicated IMAP (inbound).
"""

import base64
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.core.config import settings

logger = logging.getLogger(__name__)


class GmailError(Exception):
    """Gmail integration error."""
    pass


class GmailClient:
    """
    Gmail API client.

    Handles:
    - OAuth2 authentication with refresh token
    - Fetching unread emails
    - Sending emails with HTML formatting
    - Thread management for conversations
    - Marking emails as read
    """

    # Gmail API scopes
    SCOPES = [
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/gmail.modify",
    ]

    def __init__(
        self,
        client_id: str | None = None,
        client_secret: str | None = None,
        refresh_token: str | None = None,
        email_address: str | None = None,
    ):
        """
        Initialize Gmail client.

        Args:
            client_id: Google OAuth client ID
            client_secret: Google OAuth client secret
            refresh_token: OAuth refresh token
            email_address: Gmail address to use
        """
        self.client_id = client_id or getattr(settings, 'gmail_client_id', None)
        self.client_secret = client_secret or getattr(settings, 'gmail_client_secret', None)
        self.refresh_token = refresh_token or getattr(settings, 'gmail_refresh_token', None)
        self.email_address = email_address or getattr(settings, 'gmail_address', None)

        self._service = None
        self._credentials = None

    @property
    def is_configured(self) -> bool:
        """Check if Gmail is properly configured."""
        return bool(
            self.client_id and
            self.client_secret and
            self.refresh_token and
            self.email_address
        )

    def _get_credentials(self) -> Credentials:
        """Get or refresh OAuth credentials."""
        if self._credentials and self._credentials.valid:
            return self._credentials

        if not self.is_configured:
            raise GmailError("Gmail not configured - missing credentials")

        # Create credentials from refresh token
        self._credentials = Credentials(
            token=None,
            refresh_token=self.refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=self.client_id,
            client_secret=self.client_secret,
            scopes=self.SCOPES,
        )

        # Refresh the token
        if self._credentials.expired or not self._credentials.token:
            self._credentials.refresh(Request())

        return self._credentials

    @property
    def service(self):
        """Get lazy-initialized Gmail service."""
        if self._service is None:
            credentials = self._get_credentials()
            self._service = build("gmail", "v1", credentials=credentials)
        return self._service

    async def fetch_unread_emails(
        self,
        max_results: int = 10,
        label_ids: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Fetch unread emails from inbox.

        Args:
            max_results: Maximum number of emails to fetch
            label_ids: Optional label filter (default: INBOX, UNREAD)

        Returns:
            List of email dictionaries with parsed content
        """
        if not self.is_configured:
            logger.warning("Gmail not configured, returning empty list")
            return []

        try:
            # Build query
            labels = label_ids or ["INBOX", "UNREAD"]

            # List messages
            results = self.service.users().messages().list(
                userId="me",
                labelIds=labels,
                maxResults=max_results,
            ).execute()

            messages = results.get("messages", [])

            if not messages:
                return []

            # Fetch full message details
            emails = []
            for msg in messages:
                email_data = await self._get_email_details(msg["id"])
                if email_data:
                    emails.append(email_data)

            logger.info(f"Fetched {len(emails)} unread emails")
            return emails

        except HttpError as e:
            logger.error(f"Gmail API error: {e}")
            raise GmailError(f"Failed to fetch emails: {e}")

    async def _get_email_details(self, message_id: str) -> dict[str, Any] | None:
        """
        Get full email details by message ID.

        Args:
            message_id: Gmail message ID

        Returns:
            Parsed email data
        """
        try:
            message = self.service.users().messages().get(
                userId="me",
                id=message_id,
                format="full",
            ).execute()

            # Parse headers
            headers = {h["name"]: h["value"] for h in message["payload"]["headers"]}

            # Get body
            body = self._extract_body(message["payload"])

            return {
                "id": message["id"],
                "thread_id": message["threadId"],
                "subject": headers.get("Subject", ""),
                "from": headers.get("From", ""),
                "to": headers.get("To", ""),
                "date": headers.get("Date", ""),
                "message_id": headers.get("Message-ID", ""),
                "in_reply_to": headers.get("In-Reply-To"),
                "references": headers.get("References"),
                "body": body,
                "labels": message.get("labelIds", []),
                "snippet": message.get("snippet", ""),
            }

        except HttpError as e:
            logger.error(f"Failed to get email {message_id}: {e}")
            return None

    def _extract_body(self, payload: dict[str, Any]) -> str:
        """
        Extract email body from payload.

        Handles multipart messages and different encodings.
        """
        body = ""

        if "body" in payload and payload["body"].get("data"):
            # Simple message
            body = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8")

        elif "parts" in payload:
            # Multipart message
            for part in payload["parts"]:
                mime_type = part.get("mimeType", "")

                if mime_type == "text/plain":
                    if part["body"].get("data"):
                        body = base64.urlsafe_b64decode(
                            part["body"]["data"]
                        ).decode("utf-8")
                        break
                elif mime_type == "text/html":
                    if part["body"].get("data") and not body:
                        body = base64.urlsafe_b64decode(
                            part["body"]["data"]
                        ).decode("utf-8")
                elif "parts" in part:
                    # Nested multipart
                    body = self._extract_body(part)
                    if body:
                        break

        return body

    async def send_email(
        self,
        to: str,
        subject: str,
        body_html: str,
        body_text: str | None = None,
        thread_id: str | None = None,
        in_reply_to: str | None = None,
        references: str | None = None,
    ) -> dict[str, Any]:
        """
        Send an email.

        Args:
            to: Recipient email address
            subject: Email subject
            body_html: HTML body content
            body_text: Plain text body (optional, auto-generated if not provided)
            thread_id: Gmail thread ID for replies
            in_reply_to: Message-ID being replied to
            references: Reference chain for threading

        Returns:
            Sent message details
        """
        if not self.is_configured:
            logger.warning("Gmail not configured, simulating send")
            return {
                "id": "SIMULATED",
                "thread_id": thread_id or "SIMULATED_THREAD",
                "to": to,
                "subject": subject,
                "simulated": True,
            }

        try:
            # Create message
            message = MIMEMultipart("alternative")
            message["To"] = to
            message["From"] = self.email_address
            message["Subject"] = subject

            # Add threading headers for replies
            if in_reply_to:
                message["In-Reply-To"] = in_reply_to
            if references:
                message["References"] = references

            # Add plain text part
            if not body_text:
                # Strip HTML for plain text version
                import re
                body_text = re.sub(r"<[^>]+>", "", body_html)
                body_text = re.sub(r"\s+", " ", body_text).strip()

            message.attach(MIMEText(body_text, "plain"))
            message.attach(MIMEText(body_html, "html"))

            # Encode message
            raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")

            # Send message
            send_params = {"raw": raw}
            if thread_id:
                send_params["threadId"] = thread_id

            result = self.service.users().messages().send(
                userId="me",
                body=send_params,
            ).execute()

            logger.info(f"Email sent to {to}: {result['id']}")

            return {
                "id": result["id"],
                "thread_id": result.get("threadId"),
                "to": to,
                "subject": subject,
            }

        except HttpError as e:
            logger.error(f"Failed to send email: {e}")
            raise GmailError(f"Failed to send email: {e}")

    async def mark_as_read(self, message_id: str) -> bool:
        """
        Mark an email as read.

        Args:
            message_id: Gmail message ID

        Returns:
            True if successful
        """
        if not self.is_configured:
            return True

        try:
            self.service.users().messages().modify(
                userId="me",
                id=message_id,
                body={"removeLabelIds": ["UNREAD"]},
            ).execute()

            logger.info(f"Marked email {message_id} as read")
            return True

        except HttpError as e:
            logger.error(f"Failed to mark email as read: {e}")
            return False

    async def add_label(self, message_id: str, label_id: str) -> bool:
        """
        Add a label to an email.

        Args:
            message_id: Gmail message ID
            label_id: Label to add

        Returns:
            True if successful
        """
        if not self.is_configured:
            return True

        try:
            self.service.users().messages().modify(
                userId="me",
                id=message_id,
                body={"addLabelIds": [label_id]},
            ).execute()

            logger.info(f"Added label {label_id} to email {message_id}")
            return True

        except HttpError as e:
            logger.error(f"Failed to add label: {e}")
            return False

    async def get_or_create_label(self, label_name: str) -> str | None:
        """
        Get label ID by name, creating if it doesn't exist.

        Args:
            label_name: Name of the label

        Returns:
            Label ID or None
        """
        if not self.is_configured:
            return None

        try:
            # List existing labels
            results = self.service.users().labels().list(userId="me").execute()
            labels = results.get("labels", [])

            # Find existing
            for label in labels:
                if label["name"] == label_name:
                    return label["id"]

            # Create new label
            new_label = self.service.users().labels().create(
                userId="me",
                body={
                    "name": label_name,
                    "labelListVisibility": "labelShow",
                    "messageListVisibility": "show",
                },
            ).execute()

            logger.info(f"Created label: {label_name}")
            return new_label["id"]

        except HttpError as e:
            logger.error(f"Failed to get/create label: {e}")
            return None


# -----------------------------------------------------------------------------
# Utility Functions
# -----------------------------------------------------------------------------


def parse_email_address(email_string: str) -> tuple[str | None, str]:
    """
    Parse email address from "Name <email@example.com>" format.

    Args:
        email_string: Email string to parse

    Returns:
        Tuple of (name, email_address)
    """
    import re

    # Try to match "Name <email>" format
    match = re.match(r'^"?([^"<]+)"?\s*<([^>]+)>$', email_string.strip())
    if match:
        return match.group(1).strip(), match.group(2).strip()

    # Just an email address
    email_match = re.match(r'^([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})$', email_string.strip())
    if email_match:
        return None, email_match.group(1)

    # Return as-is
    return None, email_string.strip()


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_gmail_client: GmailClient | None = None


def get_gmail_client() -> GmailClient:
    """Get the singleton Gmail client instance."""
    global _gmail_client
    if _gmail_client is None:
        _gmail_client = GmailClient()
    return _gmail_client
