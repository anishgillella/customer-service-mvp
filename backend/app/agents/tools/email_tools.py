"""
Email tools for AI agents.

Provides ability to send emails directly to customers during conversations.
This is particularly useful for voice agents when customers request
confirmation emails, booking details, etc.
"""

import logging
from datetime import datetime, timezone
from typing import Any, ClassVar

from app.agents.tools.base import BaseTool, ToolContext, ToolResult, ToolErrorCode

logger = logging.getLogger(__name__)


class SendEmailTool(BaseTool):
    """
    Sends a custom email to a customer.

    Use this tool when a customer on a call requests:
    - "Send me an email with my booking details"
    - "Can you email me the flight information?"
    - "I'd like a confirmation email"
    - "Email me the refund details"

    This tool sends a real email via Resend API.
    """

    name: ClassVar[str] = "send_email"
    description: ClassVar[str] = (
        "Send an email to the customer. Use this when the customer asks you to "
        "send them information via email, such as booking confirmations, flight "
        "details, itineraries, receipts, or any other information they request. "
        "You must have the customer's email address to use this tool."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "to_email": {
                    "type": "string",
                    "description": "Recipient's email address",
                },
                "subject": {
                    "type": "string",
                    "description": "Email subject line",
                },
                "body": {
                    "type": "string",
                    "description": (
                        "Email body content. Can include booking details, flight "
                        "information, confirmation numbers, etc. Write in a clear, "
                        "professional tone."
                    ),
                },
                "include_booking_details": {
                    "type": "boolean",
                    "description": "If true and a PNR is available in context, include booking details",
                    "default": False,
                },
                "pnr": {
                    "type": "string",
                    "description": "Optional PNR to include booking details for",
                },
            },
            "required": ["to_email", "subject", "body"],
        }

    async def execute(
        self,
        context: ToolContext,
        to_email: str,
        subject: str,
        body: str,
        include_booking_details: bool = False,
        pnr: str | None = None,
    ) -> ToolResult:
        """Send an email to the customer."""
        logger.info(f"Sending email to {to_email}: {subject}")

        # Validate email
        if not to_email or "@" not in to_email:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                "Invalid email address",
                suggestions=["Ask the customer for their email address"],
            )

        # Build email content
        email_body = body

        # If booking details requested and PNR provided, fetch and append
        if include_booking_details and pnr:
            booking_info = await self._get_booking_info(pnr)
            if booking_info:
                email_body += f"\n\n--- Booking Details ---\n{booking_info}"

        # Build HTML email
        html_body = self._build_html_email(
            body=email_body,
            customer_name=context.customer.name if context.customer else None,
            tenant_name=context.tenant.name if context.tenant else "SkyWay Airlines",
        )

        # Send via Resend
        try:
            from app.integrations.resend_client import get_resend_client

            resend = get_resend_client()

            result = await resend.send_email(
                to=to_email,
                subject=subject,
                html=html_body,
                text=email_body,
            )

            email_id = result.get("id", "SIMULATED")

            logger.info(f"Email sent successfully: {email_id}")

            return ToolResult.ok({
                "success": True,
                "email_id": email_id,
                "recipient": to_email,
                "subject": subject,
                "sent_at": datetime.now(timezone.utc).isoformat(),
                "message": f"Email sent successfully to {to_email}",
            })

        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return ToolResult.fail(
                ToolErrorCode.EXTERNAL_SERVICE_ERROR,
                f"Failed to send email: {str(e)}",
                suggestions=["Try again or offer to provide information verbally"],
            )

    async def _get_booking_info(self, pnr: str) -> str | None:
        """Get formatted booking information for inclusion in email."""
        from app.agents.tools.booking_tools import _get_or_create_mock_booking

        # Try to get booking (using mock for MVP)
        # In production, would query actual reservation system
        booking = _get_or_create_mock_booking(pnr, "UNKNOWN")

        if not booking:
            return None

        # Format booking info
        segments = booking.get("segments", [])
        passengers = booking.get("passengers", [])
        pricing = booking.get("pricing", {})

        info_lines = [
            f"Booking Reference: {booking.get('pnr')}",
            f"Status: {booking.get('status', 'Unknown').upper()}",
        ]

        if passengers:
            pax_names = ", ".join([
                f"{p.get('first_name', '')} {p.get('last_name', '')}"
                for p in passengers
            ])
            info_lines.append(f"Passengers: {pax_names}")

        if segments:
            info_lines.append("\nFlight Details:")
            for seg in segments:
                info_lines.append(
                    f"  Flight: {seg.get('flight_number')}"
                )
                info_lines.append(
                    f"  Route: {seg.get('origin')} → {seg.get('destination')}"
                )
                info_lines.append(
                    f"  Departure: {seg.get('departure')}"
                )
                info_lines.append(
                    f"  Class: {seg.get('cabin_class', 'Economy').title()}"
                )

        if pricing:
            info_lines.append(f"\nTotal Paid: ${pricing.get('total', 0):.2f} {pricing.get('currency', 'USD')}")

        return "\n".join(info_lines)

    def _build_html_email(
        self,
        body: str,
        customer_name: str | None = None,
        tenant_name: str = "SkyWay Airlines",
    ) -> str:
        """Build an HTML email from plain text body."""
        # Convert newlines to <br> and paragraphs
        html_body = body.replace("\n\n", "</p><p>").replace("\n", "<br>")

        greeting = f"Dear {customer_name}," if customer_name else "Dear Valued Customer,"

        return f"""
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
            padding: 0;
        }}
        .header {{
            background-color: #0066cc;
            color: white;
            padding: 20px;
            text-align: center;
        }}
        .header h1 {{
            margin: 0;
            font-size: 24px;
        }}
        .content {{
            padding: 30px 20px;
            background-color: #ffffff;
        }}
        .greeting {{
            font-size: 16px;
            margin-bottom: 20px;
        }}
        .body-text {{
            font-size: 15px;
        }}
        .body-text p {{
            margin: 15px 0;
        }}
        .booking-details {{
            background-color: #f8f9fa;
            border-left: 4px solid #0066cc;
            padding: 15px;
            margin: 20px 0;
            font-family: monospace;
            font-size: 14px;
            white-space: pre-wrap;
        }}
        .footer {{
            background-color: #f5f5f5;
            padding: 20px;
            text-align: center;
            font-size: 12px;
            color: #666;
        }}
        .footer p {{
            margin: 5px 0;
        }}
        .contact-info {{
            margin-top: 15px;
            padding-top: 15px;
            border-top: 1px solid #ddd;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>{tenant_name}</h1>
    </div>
    <div class="content">
        <p class="greeting">{greeting}</p>
        <div class="body-text">
            <p>{html_body}</p>
        </div>
    </div>
    <div class="footer">
        <p>This email was sent by our AI assistant at your request.</p>
        <p>If you did not request this email, please disregard it.</p>
        <div class="contact-info">
            <p><strong>{tenant_name}</strong></p>
            <p>For assistance, call 1-800-SKY-WAYS or reply to this email.</p>
        </div>
    </div>
</body>
</html>
"""


class GetCustomerEmailTool(BaseTool):
    """
    Retrieves the customer's email from their booking or profile.

    Use this when you need to send an email but don't have the
    customer's email address yet.
    """

    name: ClassVar[str] = "get_customer_email"
    description: ClassVar[str] = (
        "Look up the customer's email address from their booking or profile. "
        "Use this if you need to send an email but don't have their email address. "
        "Requires either a PNR (booking reference) or customer phone number."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "pnr": {
                    "type": "string",
                    "description": "Booking reference (PNR) to look up email from",
                },
                "phone": {
                    "type": "string",
                    "description": "Customer phone number to look up email from",
                },
            },
        }

    async def execute(
        self,
        context: ToolContext,
        pnr: str | None = None,
        phone: str | None = None,
    ) -> ToolResult:
        """Get customer email from booking or profile."""
        logger.info(f"Looking up customer email: pnr={pnr}, phone={phone}")

        if not pnr and not phone:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                "Either PNR or phone number is required",
                suggestions=[
                    "Ask the customer for their booking reference",
                    "Ask the customer for their email directly",
                ],
            )

        # Try to get from booking
        if pnr:
            from app.agents.tools.booking_tools import MOCK_BOOKINGS

            # Check mock bookings
            for key, booking in MOCK_BOOKINGS.items():
                if booking.get("pnr", "").upper() == pnr.upper():
                    email = booking.get("contact", {}).get("email")
                    if email:
                        return ToolResult.ok({
                            "email": email,
                            "source": "booking",
                            "pnr": pnr.upper(),
                        })

            # Try creating mock booking to get email
            from app.agents.tools.booking_tools import _get_or_create_mock_booking
            booking = _get_or_create_mock_booking(pnr, "CUSTOMER")
            if booking:
                email = booking.get("contact", {}).get("email")
                if email:
                    return ToolResult.ok({
                        "email": email,
                        "source": "booking",
                        "pnr": pnr.upper(),
                    })

        # If phone provided but no booking found
        if phone:
            # In production, would look up customer by phone
            # For MVP, return not found
            return ToolResult.fail(
                ToolErrorCode.NOT_FOUND,
                "Could not find email for this phone number",
                suggestions=["Ask the customer for their email directly"],
            )

        return ToolResult.fail(
            ToolErrorCode.NOT_FOUND,
            "Could not find customer email",
            suggestions=[
                "Ask the customer for their email address",
                "Verify the booking reference is correct",
            ],
        )
