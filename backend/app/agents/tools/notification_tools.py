"""
Notification tools for AI agents.

Provides ability to send notifications via email, SMS, etc.
"""

import logging
import random
from datetime import datetime, timezone
from typing import Any, ClassVar

from app.agents.tools.base import BaseTool, ToolContext, ToolResult

logger = logging.getLogger(__name__)


# Notification templates
TEMPLATES = {
    "booking_confirmation": {
        "subject": "Booking Confirmation - {pnr}",
        "body": "Your booking {pnr} has been confirmed. Flight {flight} departing {date}.",
    },
    "booking_modification": {
        "subject": "Booking Modified - {pnr}",
        "body": "Your booking {pnr} has been modified as requested.",
    },
    "booking_cancellation": {
        "subject": "Booking Cancelled - {pnr}",
        "body": "Your booking {pnr} has been cancelled. Refund details: {refund_amount}",
    },
    "checkin_reminder": {
        "subject": "Check-in Now Open - {pnr}",
        "body": "Online check-in is now open for your flight {flight} on {date}. Check in now to select your seat.",
    },
    "flight_delay_alert": {
        "subject": "Flight Delay Notice - {flight}",
        "body": "Your flight {flight} is delayed. New departure time: {new_time}. Reason: {reason}",
    },
    "gate_change_alert": {
        "subject": "Gate Change - {flight}",
        "body": "Gate change for {flight}: Please proceed to Gate {new_gate}.",
    },
    "compensation_offer": {
        "subject": "Compensation Offer - {reference}",
        "body": "We would like to offer you {amount} {currency} as compensation for {reason}.",
    },
    "custom": {
        "subject": "{subject}",
        "body": "{body}",
    },
}


class SendNotificationTool(BaseTool):
    """
    Sends a notification to a customer.
    """

    name: ClassVar[str] = "send_notification"
    description: ClassVar[str] = (
        "Send a notification to the customer via email or SMS. "
        "Use this to: "
        "1) Send booking confirmations, "
        "2) Alert about flight changes, "
        "3) Send check-in reminders, "
        "4) Confirm actions taken. "
        "Choose the appropriate template and provide required variables."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "channel": {
                    "type": "string",
                    "enum": ["email", "sms", "both"],
                    "description": "Notification channel",
                    "default": "email",
                },
                "template": {
                    "type": "string",
                    "enum": list(TEMPLATES.keys()),
                    "description": "Notification template to use",
                },
                "recipient": {
                    "type": "object",
                    "description": "Recipient details",
                    "properties": {
                        "email": {"type": "string"},
                        "phone": {"type": "string"},
                        "name": {"type": "string"},
                    },
                },
                "variables": {
                    "type": "object",
                    "description": "Template variables (e.g., pnr, flight, date)",
                    "additionalProperties": {"type": "string"},
                },
            },
            "required": ["template", "recipient"],
        }

    async def execute(
        self,
        context: ToolContext,
        template: str,
        recipient: dict[str, str],
        channel: str = "email",
        variables: dict[str, str] | None = None,
    ) -> ToolResult:
        """Send a notification."""
        logger.info(f"Sending {template} notification via {channel}")

        if template not in TEMPLATES:
            return ToolResult.fail(
                "INVALID_TEMPLATE",
                f"Unknown template: {template}",
                suggestions=[f"Available templates: {list(TEMPLATES.keys())}"],
            )

        variables = variables or {}

        # Format template
        template_data = TEMPLATES[template]
        try:
            subject = template_data["subject"].format(**variables)
            body = template_data["body"].format(**variables)
        except KeyError as e:
            return ToolResult.fail(
                "MISSING_VARIABLE",
                f"Missing template variable: {e}",
                details={"required_variables": list(template_data["subject"].split("{"))},
            )

        # Simulate sending
        notifications_sent = []

        if channel in ("email", "both") and recipient.get("email"):
            notifications_sent.append({
                "channel": "email",
                "recipient": recipient["email"],
                "status": "sent",
                "message_id": f"msg_{random.randint(100000, 999999)}",
            })

        if channel in ("sms", "both") and recipient.get("phone"):
            notifications_sent.append({
                "channel": "sms",
                "recipient": recipient["phone"],
                "status": "sent",
                "message_id": f"sms_{random.randint(100000, 999999)}",
            })

        if not notifications_sent:
            return ToolResult.fail(
                "NO_RECIPIENT",
                "No valid recipient for the selected channel",
                suggestions=[
                    f"Channel '{channel}' requires {'email' if channel == 'email' else 'phone'} in recipient",
                ],
            )

        return ToolResult.ok({
            "success": True,
            "notifications_sent": notifications_sent,
            "template_used": template,
            "subject": subject,
            "sent_at": datetime.now(timezone.utc).isoformat(),
        })
