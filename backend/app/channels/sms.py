"""
SMS Channel Handler.

Handles SMS communication via Twilio.
"""

import logging
from datetime import datetime
from typing import Any

from app.channels.base import (
    Attachment,
    Channel,
    ChannelHandler,
    ChannelResponse,
    Direction,
    UnifiedMessage,
)
from app.integrations.twilio import (
    get_twilio_client,
    parse_twilio_webhook,
    TwilioClient,
    TwilioError,
)
from app.core.config import settings

logger = logging.getLogger(__name__)


class SMSChannelHandler(ChannelHandler):
    """
    SMS channel handler for Twilio.

    Converts Twilio webhook payloads to UnifiedMessage format
    and sends responses via Twilio SMS API.
    """

    # SMS character limits
    SMS_SEGMENT_SIZE = 160  # Standard SMS
    SMS_SEGMENT_SIZE_UNICODE = 70  # Unicode SMS
    MAX_SEGMENTS = 10  # Maximum segments per message

    def __init__(self, twilio_client: TwilioClient | None = None):
        """
        Initialize SMS handler.

        Args:
            twilio_client: Optional custom Twilio client
        """
        self._twilio = twilio_client or get_twilio_client()
        self._default_tenant_id = "default"  # For incoming SMS, we'll route by phone

    @property
    def channel_type(self) -> Channel:
        return Channel.SMS

    def _get_tenant_from_phone(self, to_number: str) -> str:
        """
        Determine tenant ID from the destination Twilio phone number.

        In production, this would look up the tenant by their assigned
        Twilio phone number in the database.
        """
        # For now, return default tenant
        # In production: query database by phone number
        return self._default_tenant_id

    async def receive_message(self, raw_data: dict[str, str]) -> UnifiedMessage:
        """
        Convert Twilio SMS webhook to UnifiedMessage.

        Args:
            raw_data: Form data from Twilio webhook

        Returns:
            UnifiedMessage for processing
        """
        # Parse the Twilio webhook data
        parsed = parse_twilio_webhook(raw_data)

        # Get tenant from destination phone number
        tenant_id = self._get_tenant_from_phone(parsed["to"])

        # Build attachments from media
        attachments = []
        for i, media in enumerate(parsed.get("media", [])):
            if media.get("url"):
                attachments.append(
                    Attachment(
                        id=f"{parsed['message_sid']}_media_{i}",
                        filename=f"media_{i}",
                        content_type=media.get("content_type", "application/octet-stream"),
                        size=0,  # Size not provided by Twilio
                        url=media["url"],
                    )
                )

        # Build metadata
        metadata = {
            "message_sid": parsed["message_sid"],
            "sms_sid": parsed.get("sms_sid"),
            "account_sid": parsed.get("account_sid"),
            "num_media": parsed["num_media"],
            "api_version": parsed.get("api_version"),
        }

        # Add location if available
        if parsed.get("from_city"):
            metadata["location"] = {
                "city": parsed.get("from_city"),
                "state": parsed.get("from_state"),
                "zip": parsed.get("from_zip"),
                "country": parsed.get("from_country"),
            }

        # Create unified message
        message = UnifiedMessage(
            tenant_id=tenant_id,
            channel=Channel.SMS,
            direction=Direction.INBOUND,
            customer_identifier=parsed["from"],  # Sender's phone number
            content=parsed["body"],
            content_type="text",
            attachments=attachments,
            timestamp=datetime.utcnow(),
            metadata=metadata,
        )

        logger.info(
            f"Received SMS from {parsed['from']}: "
            f"{parsed['body'][:50]}{'...' if len(parsed['body']) > 50 else ''}"
        )

        return message

    async def send_response(
        self,
        message: UnifiedMessage,
        response: ChannelResponse,
    ) -> bool:
        """
        Send SMS response via Twilio.

        Args:
            message: Original inbound message (for recipient phone)
            response: Response to send

        Returns:
            True if sent successfully
        """
        recipient = message.customer_identifier

        if not recipient:
            logger.error("Cannot send SMS: no recipient phone number")
            return False

        try:
            # Split long messages into segments if needed
            content = response.content
            segments = self._split_message(content)

            if len(segments) > self.MAX_SEGMENTS:
                logger.warning(
                    f"Message too long ({len(segments)} segments), truncating"
                )
                segments = segments[:self.MAX_SEGMENTS]

            # Get media URLs from attachments
            media_urls = None
            if response.attachments:
                media_urls = [a.url for a in response.attachments[:10]]  # Twilio max 10

            # Send each segment
            for i, segment in enumerate(segments):
                # Only include media in first segment
                segment_media = media_urls if i == 0 else None

                await self._twilio.send_sms(
                    to=recipient,
                    body=segment,
                    media_urls=segment_media,
                    status_callback=self._get_status_callback(),
                )

            logger.info(
                f"Sent SMS response to {recipient}: "
                f"{len(segments)} segment(s)"
            )

            return True

        except TwilioError as e:
            logger.error(f"Failed to send SMS to {recipient}: {e}")
            return False

    async def format_response(
        self,
        content: str,
        rich_content: dict[str, Any] | None = None,
    ) -> ChannelResponse:
        """
        Format response for SMS channel.

        SMS is plain text only, so we strip any formatting and
        simplify rich content to text.
        """
        # Clean up content for SMS
        formatted = self._format_for_sms(content)

        # Add any rich content as text appendix
        if rich_content:
            appendix = self._rich_content_to_text(rich_content)
            if appendix:
                formatted = f"{formatted}\n\n{appendix}"

        return ChannelResponse(
            content=formatted,
            content_type="text",
            rich_content=None,  # SMS doesn't support rich content
        )

    def _format_for_sms(self, content: str) -> str:
        """
        Format content for SMS delivery.

        - Removes markdown formatting
        - Simplifies URLs
        - Keeps content concise
        """
        import re

        # Remove markdown bold/italic
        content = re.sub(r'\*\*(.+?)\*\*', r'\1', content)
        content = re.sub(r'\*(.+?)\*', r'\1', content)
        content = re.sub(r'__(.+?)__', r'\1', content)
        content = re.sub(r'_(.+?)_', r'\1', content)

        # Convert markdown links to plain text
        content = re.sub(r'\[(.+?)\]\((.+?)\)', r'\1: \2', content)

        # Remove excessive whitespace
        content = re.sub(r'\n{3,}', '\n\n', content)
        content = re.sub(r'[ \t]+', ' ', content)

        return content.strip()

    def _split_message(self, content: str) -> list[str]:
        """
        Split message into SMS segments.

        Tries to split on sentence boundaries when possible.
        """
        # Check if we need to split
        segment_size = self.SMS_SEGMENT_SIZE

        # Check for Unicode characters
        if any(ord(c) > 127 for c in content):
            segment_size = self.SMS_SEGMENT_SIZE_UNICODE

        if len(content) <= segment_size:
            return [content]

        segments = []
        remaining = content

        while remaining:
            if len(remaining) <= segment_size:
                segments.append(remaining)
                break

            # Try to split on sentence boundary
            segment = remaining[:segment_size]

            # Look for last sentence end
            for sep in ['. ', '? ', '! ', '\n']:
                last_sep = segment.rfind(sep)
                if last_sep > segment_size // 2:  # Only if past halfway
                    segment = remaining[:last_sep + len(sep)]
                    break
            else:
                # Fall back to word boundary
                last_space = segment.rfind(' ')
                if last_space > segment_size // 2:
                    segment = remaining[:last_space + 1]

            segments.append(segment.strip())
            remaining = remaining[len(segment):].strip()

        return segments

    def _rich_content_to_text(self, rich_content: dict[str, Any]) -> str:
        """Convert rich content to text appendix."""
        parts = []

        # Tools used
        if tools := rich_content.get("tools_used"):
            parts.append(f"[Used: {', '.join(tools)}]")

        # Buttons as options
        if buttons := rich_content.get("buttons"):
            options = [f"{i+1}. {b.get('text', b)}" for i, b in enumerate(buttons)]
            parts.append("Options: " + " | ".join(options))

        return " ".join(parts) if parts else ""

    def _get_status_callback(self) -> str | None:
        """Get the status callback URL for delivery tracking."""
        base_url = settings.webhook_base_url
        if base_url:
            return f"{base_url}/api/v1/twilio/status"
        return None


# Singleton instance
_sms_handler: SMSChannelHandler | None = None


def get_sms_handler() -> SMSChannelHandler:
    """Get the singleton SMS handler instance."""
    global _sms_handler
    if _sms_handler is None:
        _sms_handler = SMSChannelHandler()
    return _sms_handler
