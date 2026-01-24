"""
Email Processor Service.

Processes incoming emails through the AI orchestration layer
and sends responses back via email.
"""

import logging
from typing import Any

from app.channels.email import get_email_handler
from app.channels.router import get_message_router
from app.integrations.gmail import get_gmail_client, GmailClient

logger = logging.getLogger(__name__)


class EmailProcessor:
    """
    Email processing service.

    Responsibilities:
    - Fetch unread emails
    - Process through AI orchestration
    - Send responses
    - Track conversation threads
    - Handle escalations
    """

    def __init__(
        self,
        gmail_client: GmailClient | None = None,
    ):
        self._gmail_client = gmail_client or get_gmail_client()
        self._email_handler = get_email_handler()
        self._message_router = get_message_router()

        # Track processed emails to avoid duplicates
        self._processed_emails: set[str] = set()

        # Label for processed emails
        self._processed_label_id: str | None = None

    async def process_unread_emails(self, max_emails: int = 10) -> list[dict[str, Any]]:
        """
        Process all unread emails.

        Args:
            max_emails: Maximum number of emails to process

        Returns:
            List of processing results
        """
        if not self._gmail_client.is_configured:
            logger.warning("Gmail not configured, skipping email processing")
            return []

        results = []

        try:
            # Fetch unread emails
            emails = await self._gmail_client.fetch_unread_emails(max_results=max_emails)

            logger.info(f"Found {len(emails)} unread emails to process")

            for email in emails:
                email_id = email.get("id")

                # Skip if already processed
                if email_id in self._processed_emails:
                    continue

                try:
                    result = await self.process_email(email)
                    results.append(result)
                except Exception as e:
                    logger.error(f"Error processing email {email_id}: {e}")
                    results.append({
                        "email_id": email_id,
                        "success": False,
                        "error": str(e),
                    })

        except Exception as e:
            logger.error(f"Error fetching emails: {e}")

        return results

    async def process_email(self, email_data: dict[str, Any]) -> dict[str, Any]:
        """
        Process a single email.

        Args:
            email_data: Email data from Gmail API

        Returns:
            Processing result
        """
        email_id = email_data.get("id")
        thread_id = email_data.get("thread_id")

        logger.info(f"Processing email {email_id} in thread {thread_id}")

        try:
            # Convert to UnifiedMessage
            unified_message = await self._email_handler.receive_message(email_data)

            # Check for human escalation
            if unified_message.content.startswith("[HUMAN_ESCALATION_REQUESTED]"):
                return await self._handle_escalation(email_data, unified_message)

            # Route through AI
            channel_response = await self._message_router.route_message(unified_message)

            # Send response
            success = await self._email_handler.send_response(
                unified_message, channel_response
            )

            # Mark as read
            await self._gmail_client.mark_as_read(email_id)

            # Track as processed
            self._processed_emails.add(email_id)

            # Add processed label if available
            if self._processed_label_id:
                await self._gmail_client.add_label(email_id, self._processed_label_id)

            return {
                "email_id": email_id,
                "thread_id": thread_id,
                "success": success,
                "from": email_data.get("from"),
                "subject": email_data.get("subject"),
                "response_sent": success,
            }

        except Exception as e:
            logger.error(f"Error processing email {email_id}: {e}")
            raise

    async def _handle_escalation(
        self,
        email_data: dict[str, Any],
        message: Any,
    ) -> dict[str, Any]:
        """
        Handle human escalation request.

        Args:
            email_data: Original email data
            message: UnifiedMessage

        Returns:
            Processing result
        """
        email_id = email_data.get("id")

        logger.info(f"Human escalation requested for email {email_id}")

        # In production:
        # 1. Create a ticket in support system
        # 2. Forward to human agents
        # 3. Send acknowledgment to customer

        # For now, send acknowledgment
        ack_content = """
        <p>Thank you for your message. I understand you'd like to speak with a human agent.</p>
        <p>I've forwarded your request to our support team. A human agent will respond
        to this email within 2-4 business hours.</p>
        <p>If this is urgent, please call us at <strong>1-800-SKY-WAYS</strong>.</p>
        """

        from app.channels.base import ChannelResponse

        ack_response = ChannelResponse(
            content=ack_content,
            content_type="html",
            metadata={"escalation": True},
        )

        success = await self._email_handler.send_response(message, ack_response)

        # Mark as read but add escalation label
        await self._gmail_client.mark_as_read(email_id)

        # Get or create escalation label
        escalation_label = await self._gmail_client.get_or_create_label("Escalation")
        if escalation_label:
            await self._gmail_client.add_label(email_id, escalation_label)

        self._processed_emails.add(email_id)

        return {
            "email_id": email_id,
            "thread_id": email_data.get("thread_id"),
            "success": success,
            "from": email_data.get("from"),
            "subject": email_data.get("subject"),
            "escalated": True,
        }

    async def setup_labels(self) -> None:
        """
        Set up Gmail labels for email processing.
        """
        if not self._gmail_client.is_configured:
            return

        # Create/get processed label
        self._processed_label_id = await self._gmail_client.get_or_create_label(
            "Humoniq/Processed"
        )

        logger.info(f"Email processor labels configured")

    def clear_processed_cache(self) -> None:
        """Clear the processed emails cache."""
        self._processed_emails.clear()
        logger.info("Cleared processed emails cache")


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_processor: EmailProcessor | None = None


def get_email_processor() -> EmailProcessor:
    """Get the singleton email processor instance."""
    global _processor
    if _processor is None:
        _processor = EmailProcessor()
    return _processor
