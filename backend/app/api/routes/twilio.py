"""
Twilio API routes for SMS webhook handling.

These endpoints receive webhooks from Twilio for:
- Incoming SMS messages
- Delivery status updates
- Message status callbacks
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Form, Header, HTTPException, Request, Response
from twilio.twiml.messaging_response import MessagingResponse

from app.integrations.twilio import get_twilio_client, parse_twilio_webhook
from app.channels.sms import get_sms_handler
from app.channels.router import get_message_router

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/twilio", tags=["twilio"])


def _validate_twilio_request(
    request: Request,
    form_data: dict[str, str],
    signature: str | None,
) -> bool:
    """
    Validate that a request actually came from Twilio.

    Args:
        request: The FastAPI request
        form_data: Parsed form data
        signature: X-Twilio-Signature header

    Returns:
        True if valid
    """
    # In development, skip validation if no signature
    if not signature:
        logger.warning("No Twilio signature present - skipping validation")
        return True

    twilio = get_twilio_client()

    # Build full URL
    url = str(request.url)

    return twilio.validate_request(url, form_data, signature)


@router.post("/webhook")
async def handle_sms_webhook(
    request: Request,
    x_twilio_signature: Annotated[str | None, Header()] = None,
):
    """
    Handle incoming SMS webhooks from Twilio.

    This endpoint is called by Twilio when:
    - A customer sends an SMS to your Twilio number

    Returns TwiML response with any reply.
    """
    # Parse form data
    form_data = await request.form()
    form_dict = {key: str(value) for key, value in form_data.items()}

    # Validate request
    if not _validate_twilio_request(request, form_dict, x_twilio_signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    # Log incoming SMS
    parsed = parse_twilio_webhook(form_dict)
    logger.info(
        f"Incoming SMS from {parsed['from']} to {parsed['to']}: "
        f"{parsed['body'][:100]}..."
    )

    # Get SMS handler and router
    sms_handler = get_sms_handler()
    message_router = get_message_router()

    try:
        # Convert to unified message
        message = await sms_handler.receive_message(form_dict)

        # Route through AI processing
        channel_response = await message_router.route_message(message)

        # Build TwiML response
        twiml = MessagingResponse()
        twiml.message(channel_response.content)

        return Response(
            content=str(twiml),
            media_type="application/xml",
        )

    except Exception as e:
        logger.error(f"Error processing SMS: {e}")

        # Return error response
        twiml = MessagingResponse()
        twiml.message(
            "We're sorry, we couldn't process your message. "
            "Please try again or call our support line."
        )

        return Response(
            content=str(twiml),
            media_type="application/xml",
        )


@router.post("/status")
async def handle_status_callback(
    request: Request,
    x_twilio_signature: Annotated[str | None, Header()] = None,
):
    """
    Handle SMS delivery status callbacks.

    This endpoint receives status updates for outgoing messages:
    - queued, failed, sent, delivered, undelivered
    """
    form_data = await request.form()
    form_dict = {key: str(value) for key, value in form_data.items()}

    # Validate request
    if not _validate_twilio_request(request, form_dict, x_twilio_signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    # Extract status info
    message_sid = form_dict.get("MessageSid", "")
    message_status = form_dict.get("MessageStatus", "")
    to_number = form_dict.get("To", "")
    error_code = form_dict.get("ErrorCode")
    error_message = form_dict.get("ErrorMessage")

    # Log status update
    if error_code:
        logger.error(
            f"SMS delivery failed: {message_sid} to {to_number} - "
            f"Error {error_code}: {error_message}"
        )
    else:
        logger.info(
            f"SMS status update: {message_sid} to {to_number} - {message_status}"
        )

    # Could update database with delivery status here
    # For now, just acknowledge

    return Response(status_code=200)


@router.post("/fallback")
async def handle_fallback(
    request: Request,
    x_twilio_signature: Annotated[str | None, Header()] = None,
):
    """
    Fallback handler for SMS processing errors.

    Twilio calls this if the main webhook fails or times out.
    """
    form_data = await request.form()
    form_dict = {key: str(value) for key, value in form_data.items()}

    # Validate request
    if not _validate_twilio_request(request, form_dict, x_twilio_signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    parsed = parse_twilio_webhook(form_dict)
    logger.warning(
        f"Fallback handler called for SMS from {parsed['from']}: {parsed['body']}"
    )

    # Return simple apology response
    twiml = MessagingResponse()
    twiml.message(
        "We're experiencing technical difficulties. "
        "Please try again later or call 1-800-SKY-WAYS for immediate assistance."
    )

    return Response(
        content=str(twiml),
        media_type="application/xml",
    )


@router.get("/health")
async def twilio_health():
    """
    Health check for Twilio integration.

    Returns configuration status.
    """
    twilio = get_twilio_client()

    return {
        "status": "ok" if twilio.is_configured else "not_configured",
        "has_account_sid": bool(twilio.account_sid),
        "has_auth_token": bool(twilio.auth_token),
        "has_phone_number": bool(twilio.phone_number),
        "phone_number": twilio.phone_number[-4:] if twilio.phone_number else None,
    }
