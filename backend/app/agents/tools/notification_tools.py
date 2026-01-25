"""
Notification tools for AI agents.

Provides ability to send notifications via email.
"""

import logging
from datetime import datetime, timezone
from typing import Any, ClassVar

from app.agents.tools.base import BaseTool, ToolContext, ToolResult, ToolErrorCode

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
    Sends a notification to a customer via email.
    """

    name: ClassVar[str] = "send_notification"
    description: ClassVar[str] = (
        "Send a notification to the customer via email. "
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
                        "name": {"type": "string"},
                    },
                    "required": ["email"],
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
        variables: dict[str, str] | None = None,
    ) -> ToolResult:
        """Send a notification via email."""
        logger.info(f"Sending {template} notification via email")

        if template not in TEMPLATES:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                f"Unknown template: {template}",
                suggestions=[f"Available templates: {list(TEMPLATES.keys())}"],
            )

        if not recipient.get("email"):
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                "Email address is required",
                suggestions=["Provide recipient.email"],
            )

        variables = variables or {}

        # Format template
        template_data = TEMPLATES[template]
        try:
            subject = template_data["subject"].format(**variables)
            body = template_data["body"].format(**variables)
        except KeyError as e:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                f"Missing template variable: {e}",
                details={"template": template},
            )

        # Send via Resend
        try:
            from app.integrations.resend_client import get_resend_client

            resend = get_resend_client()

            # Build HTML content
            html_body = f"""
            <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                <div style="background-color: #0066cc; color: white; padding: 20px; text-align: center;">
                    <h1>SkyWay Airlines</h1>
                </div>
                <div style="padding: 20px;">
                    <p>{body}</p>
                </div>
                <div style="background-color: #f5f5f5; padding: 15px; font-size: 12px; text-align: center;">
                    <p>This is an automated message from SkyWay Airlines.</p>
                </div>
            </div>
            """

            result = await resend.send_email(
                to=recipient["email"],
                subject=subject,
                html=html_body,
                text=body,
            )

            return ToolResult.ok({
                "success": True,
                "email_id": result.get("id"),
                "recipient": recipient["email"],
                "subject": subject,
                "template_used": template,
                "sent_at": datetime.now(timezone.utc).isoformat(),
            })

        except Exception as e:
            logger.error(f"Failed to send email notification: {e}")
            return ToolResult.fail(
                ToolErrorCode.EXTERNAL_SERVICE_ERROR,
                f"Failed to send email: {str(e)}",
            )
