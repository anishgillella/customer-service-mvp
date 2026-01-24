"""
Email Channel Handler.

Handles email communication via Resend (simple API) or
Gmail API (OAuth-based).
"""

import logging
import re
import uuid
from typing import Any

from app.channels.base import (
    Attachment,
    Channel,
    ChannelHandler,
    ChannelResponse,
    Direction,
    UnifiedMessage,
)
from app.integrations.resend_client import (
    ResendClient,
    get_resend_client,
)


def parse_email_address(email_string: str) -> tuple[str | None, str]:
    """
    Parse email address from "Name <email@example.com>" format.
    """
    match = re.match(r'^"?([^"<]+)"?\s*<([^>]+)>$', email_string.strip())
    if match:
        return match.group(1).strip(), match.group(2).strip()
    email_match = re.match(r'^([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})$', email_string.strip())
    if email_match:
        return None, email_match.group(1)
    return None, email_string.strip()

logger = logging.getLogger(__name__)


# HTML email template
EMAIL_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
        }}
        .header {{
            border-bottom: 2px solid #0066cc;
            padding-bottom: 15px;
            margin-bottom: 20px;
        }}
        .content {{
            padding: 20px 0;
        }}
        .footer {{
            border-top: 1px solid #eee;
            padding-top: 15px;
            margin-top: 20px;
            font-size: 12px;
            color: #666;
        }}
        .button {{
            display: inline-block;
            padding: 10px 20px;
            background-color: #0066cc;
            color: white;
            text-decoration: none;
            border-radius: 5px;
            margin: 10px 0;
        }}
        .info-box {{
            background-color: #f5f5f5;
            border-left: 4px solid #0066cc;
            padding: 15px;
            margin: 15px 0;
        }}
    </style>
</head>
<body>
    <div class="header">
        <strong>{company_name}</strong>
    </div>
    <div class="content">
        {content}
    </div>
    <div class="footer">
        <p>This is an automated response from our AI assistant. If you need to speak with a human agent,
        please reply with "HUMAN" and we'll connect you with our support team.</p>
        <p>&copy; {company_name}. All rights reserved.</p>
    </div>
</body>
</html>
"""


class EmailChannelHandler(ChannelHandler):
    """
    Channel handler for email communication.

    Features:
    - Resend API for sending emails (simple, no OAuth)
    - HTML email formatting
    - Thread management for conversation continuity
    - Attachment support
    - Human escalation detection
    """

    def __init__(self, resend_client: ResendClient | None = None):
        self._resend_client = resend_client or get_resend_client()
        self._company_name = "SkyWay Airlines"  # Would come from tenant config

    @property
    def channel_type(self) -> Channel:
        return Channel.EMAIL

    async def receive_message(self, raw_data: Any) -> UnifiedMessage:
        """
        Convert email data to UnifiedMessage.

        Args:
            raw_data: Dict containing email data:
                - id: Gmail message ID
                - thread_id: Gmail thread ID
                - from: Sender email
                - to: Recipient email
                - subject: Email subject
                - body: Email body text
                - message_id: Email Message-ID header
                - in_reply_to: In-Reply-To header
                - references: References header

        Returns:
            UnifiedMessage in common format
        """
        # Parse sender
        sender_name, sender_email = parse_email_address(raw_data.get("from", ""))

        # Extract tenant from recipient email
        # In production, map email addresses to tenants
        recipient = raw_data.get("to", "")
        tenant_id = self._get_tenant_from_email(recipient)

        # Clean body text (remove signatures, quoted text)
        body = self._clean_email_body(raw_data.get("body", ""))

        # Check for human escalation request
        if self._is_human_request(body):
            body = "[HUMAN_ESCALATION_REQUESTED] " + body

        return UnifiedMessage(
            tenant_id=tenant_id,
            channel=Channel.EMAIL,
            direction=Direction.INBOUND,
            customer_identifier=sender_email,
            content=body,
            content_type="text",
            metadata={
                "email_id": raw_data.get("id"),
                "thread_id": raw_data.get("thread_id"),
                "subject": raw_data.get("subject"),
                "sender_name": sender_name,
                "sender_email": sender_email,
                "message_id": raw_data.get("message_id"),
                "in_reply_to": raw_data.get("in_reply_to"),
                "references": raw_data.get("references"),
                "labels": raw_data.get("labels", []),
            },
        )

    async def send_response(
        self,
        message: UnifiedMessage,
        response: ChannelResponse,
    ) -> bool:
        """
        Send an email response.

        Args:
            message: The original inbound message
            response: The response to send

        Returns:
            True if sent successfully
        """
        metadata = message.metadata
        sender_email = metadata.get("sender_email")
        subject = metadata.get("subject", "")

        if not sender_email:
            logger.error("No sender email in message metadata")
            return False

        # Add Re: prefix if not already present
        if not subject.lower().startswith("re:"):
            subject = f"Re: {subject}"

        try:
            # Get plain text from metadata if available
            plain_text = response.metadata.get("plain_text") if response.metadata else None

            result = await self._resend_client.send_email(
                to=sender_email,
                subject=subject,
                html=response.content,
                text=plain_text,
                reply_to=metadata.get("sender_email"),
            )

            logger.info(f"Sent email response to {sender_email}: {result.get('id')}")
            return True

        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False

    async def format_response(
        self,
        content: str,
        rich_content: dict[str, Any] | None = None,
    ) -> ChannelResponse:
        """
        Format a response for email.

        Converts plain text/markdown to HTML email.

        Args:
            content: Raw response content
            rich_content: Optional rich content (buttons, cards)

        Returns:
            Formatted ChannelResponse with HTML content
        """
        # Convert content to HTML paragraphs
        html_content = self._text_to_html(content)

        # Add rich content if present
        if rich_content:
            html_content += self._format_rich_content_html(rich_content)

        # Wrap in email template
        full_html = EMAIL_TEMPLATE.format(
            company_name=self._company_name,
            content=html_content,
        )

        return ChannelResponse(
            content=full_html,
            content_type="html",
            rich_content=rich_content,
            metadata={
                "plain_text": content,  # Keep plain text for alt body
            },
        )

    def _get_tenant_from_email(self, email: str) -> str:
        """
        Determine tenant from email address.

        In production, would look up email-to-tenant mapping.
        """
        # Default tenant for now
        # Would map support@skyway.com -> tenant_skyway, etc.
        return "default_tenant"

    def _clean_email_body(self, body: str) -> str:
        """
        Clean email body text.

        Removes:
        - Email signatures
        - Quoted previous messages
        - Excessive whitespace
        """
        if not body:
            return ""

        # Remove common signature markers and everything after
        signature_markers = [
            r"\n--\s*\n",  # Standard signature marker
            r"\n___+\n",  # Underline signature
            r"\nSent from my iPhone",
            r"\nSent from my Android",
            r"\nGet Outlook for",
        ]

        for marker in signature_markers:
            match = re.search(marker, body, re.IGNORECASE)
            if match:
                body = body[: match.start()]

        # Remove quoted text (lines starting with >)
        lines = body.split("\n")
        cleaned_lines = [
            line for line in lines if not line.strip().startswith(">")
        ]
        body = "\n".join(cleaned_lines)

        # Remove "On ... wrote:" patterns
        body = re.sub(
            r"On .+? wrote:.*$", "", body, flags=re.MULTILINE | re.DOTALL
        )

        # Clean up whitespace
        body = re.sub(r"\n{3,}", "\n\n", body)
        body = body.strip()

        return body

    def _is_human_request(self, body: str) -> bool:
        """
        Check if the email requests human assistance.

        Args:
            body: Email body text

        Returns:
            True if human escalation requested
        """
        human_keywords = [
            r"\bhuman\b",
            r"\bagent\b",
            r"\boperator\b",
            r"\bsupervisor\b",
            r"\bmanager\b",
            r"\bspeak to someone\b",
            r"\btalk to someone\b",
            r"\breal person\b",
        ]

        body_lower = body.lower()
        for keyword in human_keywords:
            if re.search(keyword, body_lower):
                return True

        return False

    def _text_to_html(self, text: str) -> str:
        """
        Convert plain text to HTML paragraphs.

        Args:
            text: Plain text content

        Returns:
            HTML formatted content
        """
        if not text:
            return ""

        # Escape HTML characters
        import html
        text = html.escape(text)

        # Convert markdown-style formatting
        # Bold: **text** or __text__
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"__(.+?)__", r"<strong>\1</strong>", text)

        # Italic: *text* or _text_
        text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
        text = re.sub(r"_(.+?)_", r"<em>\1</em>", text)

        # Convert URLs to links
        text = re.sub(
            r"(https?://[^\s]+)",
            r'<a href="\1">\1</a>',
            text,
        )

        # Convert line breaks to paragraphs
        paragraphs = text.split("\n\n")
        html_parts = []

        for para in paragraphs:
            para = para.strip()
            if para:
                # Check if it's a list
                if para.startswith("- ") or para.startswith("* "):
                    items = para.split("\n")
                    list_items = "".join(
                        f"<li>{item.lstrip('- *').strip()}</li>"
                        for item in items
                        if item.strip()
                    )
                    html_parts.append(f"<ul>{list_items}</ul>")
                else:
                    # Regular paragraph
                    para = para.replace("\n", "<br>")
                    html_parts.append(f"<p>{para}</p>")

        return "\n".join(html_parts)

    def _format_rich_content_html(self, rich_content: dict[str, Any]) -> str:
        """
        Format rich content as HTML for email.

        Args:
            rich_content: Rich content dict (buttons, cards, etc.)

        Returns:
            HTML string
        """
        html_parts = []

        # Format buttons as links
        if "buttons" in rich_content:
            for btn in rich_content["buttons"]:
                label = btn.get("label", btn.get("text", "Click here"))
                url = btn.get("url", "#")
                html_parts.append(
                    f'<a href="{url}" class="button">{label}</a>'
                )

        # Format cards as info boxes
        if "cards" in rich_content:
            for card in rich_content["cards"]:
                title = card.get("title", "")
                subtitle = card.get("subtitle", "")
                fields = card.get("fields", [])

                card_html = f"<div class='info-box'><strong>{title}</strong>"
                if subtitle:
                    card_html += f"<br><em>{subtitle}</em>"

                if fields:
                    card_html += "<ul>"
                    for field in fields:
                        card_html += f"<li><strong>{field.get('label', '')}:</strong> {field.get('value', '')}</li>"
                    card_html += "</ul>"

                card_html += "</div>"
                html_parts.append(card_html)

        # Format tools used info
        if "tools_used" in rich_content:
            tools = rich_content["tools_used"]
            if tools:
                html_parts.append(
                    f"<p><em>I used the following to help you: {', '.join(tools)}</em></p>"
                )

        return "\n".join(html_parts)


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_handler: EmailChannelHandler | None = None


def get_email_handler() -> EmailChannelHandler:
    """Get the singleton email handler instance."""
    global _handler
    if _handler is None:
        _handler = EmailChannelHandler()
    return _handler
