"""
VAPI Webhook Routes.

Handles all webhook events from VAPI for voice calls:
- Function calls (tool execution)
- Transcripts
- Call end reports
- Status updates
"""

import logging
from typing import Any

from fastapi import APIRouter, Request, HTTPException, status, BackgroundTasks
from fastapi.responses import JSONResponse

from app.channels.voice import get_voice_handler
from app.integrations.vapi import get_vapi_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/vapi", tags=["vapi"])


@router.post("/webhook")
async def vapi_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
) -> JSONResponse:
    """
    Main VAPI webhook endpoint.

    Receives all webhook events from VAPI and routes them to appropriate handlers.
    Must respond quickly (<5s) for function calls.

    Events handled:
    - function-call: Tool execution requests
    - transcript: Real-time transcription updates
    - end-of-call-report: Call completion with summary
    - assistant-request: Dynamic assistant selection
    - hang: Call disconnected
    - speech-update: Speaking status changes
    - status-update: Call status changes
    """
    # Get raw body for signature verification
    body = await request.body()
    signature = request.headers.get("x-vapi-signature", "")

    # Verify webhook signature
    vapi_client = get_vapi_client()
    if not vapi_client.verify_webhook_signature(body, signature):
        logger.warning("Invalid VAPI webhook signature")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )

    # Parse payload
    try:
        payload = await request.json()
    except Exception as e:
        logger.error(f"Failed to parse VAPI webhook payload: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload",
        )

    # Get event type
    event_type = payload.get("message", {}).get("type", "unknown")
    call_id = payload.get("message", {}).get("call", {}).get("id", "unknown")

    logger.info(f"VAPI webhook: {event_type} for call {call_id}")

    # Handle the webhook
    voice_handler = get_voice_handler()

    try:
        response = await voice_handler.handle_webhook(payload)
        return JSONResponse(content=response)

    except Exception as e:
        logger.exception(f"Error handling VAPI webhook: {e}")
        # Return error gracefully - VAPI expects a response
        return JSONResponse(
            content={"status": "error", "message": str(e)},
            status_code=status.HTTP_200_OK,  # Still return 200 to VAPI
        )


@router.post("/outbound-call")
async def initiate_outbound_call(
    request: Request,
) -> dict[str, Any]:
    """
    Initiate an outbound call to a customer.

    Request body:
    {
        "phone_number": "+1234567890",
        "reason": "flight_delay",
        "context": {
            "customer_name": "John",
            "flight_number": "AA123",
            "airline": "SkyWay Airlines"
        },
        "tenant_id": "optional-tenant-id"
    }
    """
    body = await request.json()

    phone_number = body.get("phone_number")
    if not phone_number:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="phone_number is required",
        )

    reason = body.get("reason", "proactive_support")
    context_data = body.get("context", {})
    tenant_id = body.get("tenant_id", "default")

    voice_handler = get_voice_handler()

    try:
        call = await voice_handler.initiate_outbound_call(
            phone_number=phone_number,
            reason=reason,
            context_data=context_data,
            tenant_id=tenant_id,
        )

        return {
            "status": "initiated",
            "call_id": call.get("id"),
            "phone_number": phone_number,
        }

    except Exception as e:
        logger.exception(f"Failed to initiate outbound call: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/calls/{call_id}")
async def get_call_status(call_id: str) -> dict[str, Any]:
    """
    Get the status of a call.

    Returns call context if still active, or fetches from VAPI if ended.
    """
    voice_handler = get_voice_handler()
    context = voice_handler.get_call_context(call_id)

    if context:
        return {
            "status": "active",
            "call_id": context.call_id,
            "conversation_id": context.conversation_id,
            "customer_phone": context.customer_phone,
            "current_agent": context.current_agent,
            "started_at": context.started_at.isoformat(),
            "transcript_length": len(context.transcript),
        }

    # Try to get from VAPI API
    vapi_client = get_vapi_client()
    try:
        call_data = await vapi_client.get_call(call_id)
        return {
            "status": call_data.get("status", "unknown"),
            "call_id": call_id,
            "data": call_data,
        }
    except Exception as e:
        logger.warning(f"Failed to get call from VAPI: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Call {call_id} not found",
        )


@router.post("/calls/{call_id}/end")
async def end_call(call_id: str) -> dict[str, Any]:
    """
    End an active call.
    """
    vapi_client = get_vapi_client()

    try:
        result = await vapi_client.end_call(call_id)
        return {
            "status": "ended",
            "call_id": call_id,
            "result": result,
        }
    except Exception as e:
        logger.exception(f"Failed to end call: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/health")
async def vapi_health() -> dict[str, Any]:
    """
    Health check for VAPI integration.

    Checks if VAPI client is configured.
    """
    vapi_client = get_vapi_client()

    return {
        "status": "healthy",
        "configured": bool(vapi_client.api_key),
        "webhook_secret_configured": bool(vapi_client.webhook_secret),
    }
