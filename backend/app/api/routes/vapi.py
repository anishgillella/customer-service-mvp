"""
VAPI Webhook Routes.

Handles all webhook events from VAPI for voice calls:
- Function calls (tool execution)
- Transcripts
- Call end reports
- Status updates
- SSE stream for real-time call status updates
"""

import logging
from typing import Any

from fastapi import APIRouter, Request, HTTPException, status, BackgroundTasks
from fastapi.responses import JSONResponse, StreamingResponse

from app.channels.voice import get_voice_handler
from app.channels.call_events import get_call_event_manager, call_event_stream
from app.integrations.vapi import get_vapi_client
from app.integrations.openrouter import get_openrouter_client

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

    except ValueError as e:
        # Validation errors (phone number format, missing config)
        logger.warning(f"Outbound call validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )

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

    Always fetches the actual status from VAPI API to ensure accuracy.
    Uses local context only for supplementary data (transcript, customer info).
    """
    voice_handler = get_voice_handler()
    context = voice_handler.get_call_context(call_id)

    # Always check VAPI API for the actual call status
    # Local context may be stale if webhook didn't arrive
    vapi_client = get_vapi_client()
    try:
        call_data = await vapi_client.get_call(call_id)
        vapi_status = call_data.get("status", "unknown")

        # Log full response for debugging
        logger.info(f"VAPI call data for {call_id}: status={vapi_status}")
        logger.info(f"  - transcript: {bool(call_data.get('transcript'))}")
        logger.info(f"  - summary: {call_data.get('summary')}")
        logger.info(f"  - duration: {call_data.get('durationSeconds')}")
        logger.info(f"  - recording: {bool(call_data.get('recordingUrl'))}")

        # Check if call is ended
        is_ended = vapi_status in ("ended", "failed", "busy", "no-answer")

        # Clean up local context if call has ended (webhook may not have arrived)
        if is_ended and context:
            voice_handler.end_call(call_id)
            logger.info(f"Cleaned up local context for ended call {call_id}")

        # Get transcript - prefer local context for real-time updates during active call
        transcript = call_data.get("transcript", "")

        # VAPI may store summary in 'analysis' field
        summary = call_data.get("summary") or call_data.get("analysis", {}).get("summary")
        outcome = None
        key_topics = []

        # Generate summary using Gemini 2.5 Flash if call ended with transcript but no summary
        if is_ended and transcript and not summary:
            try:
                logger.info(f"Generating summary for call {call_id} using Gemini 2.5 Flash")
                llm_client = get_openrouter_client()

                # Get customer name from call data if available
                customer_name = call_data.get("customer", {}).get("name")

                summary_result = await llm_client.generate_call_summary(
                    transcript=transcript,
                    customer_name=customer_name,
                    call_type="airline customer service",
                )

                summary = summary_result.get("summary", "")
                outcome = summary_result.get("outcome", "unknown")
                key_topics = summary_result.get("key_topics", [])

                logger.info(f"Generated summary for call {call_id}: {summary[:100]}...")

            except Exception as e:
                logger.error(f"Failed to generate summary for call {call_id}: {e}")

        # Build response with VAPI data as source of truth
        response = {
            "status": vapi_status,
            "is_active": not is_ended,
            "call_id": call_id,
            "ended_reason": call_data.get("endedReason"),
            "duration_seconds": call_data.get("durationSeconds"),
            "transcript": transcript,
            "summary": summary,
            "outcome": outcome,
            "key_topics": key_topics,
            "recording_url": call_data.get("recordingUrl"),
            "cost": call_data.get("cost"),
        }

        # Add supplementary data from local context if available and call is active
        if context and not is_ended:
            response["conversation_id"] = context.conversation_id
            response["customer_phone"] = context.customer_phone
            response["current_agent"] = context.current_agent
            # Include real-time transcript from webhooks if VAPI transcript is empty
            if not transcript and context.transcript:
                response["transcript"] = context.transcript

        return response
    except Exception as e:
        logger.warning(f"Failed to get call from VAPI: {e}")
        # If we can't find the call, assume it's ended
        return {
            "status": "ended",
            "is_active": False,
            "call_id": call_id,
            "ended_reason": "unknown",
        }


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


@router.get("/calls/{call_id}/events")
async def call_events_stream(call_id: str) -> StreamingResponse:
    """
    Server-Sent Events stream for real-time call status updates.

    Subscribe to this endpoint to receive immediate updates when:
    - Call status changes (ringing, in-progress, etc.)
    - Call ends (with transcript, summary, duration, etc.)

    This is more efficient than polling the call status endpoint.

    Example usage (JavaScript):
    ```javascript
    const eventSource = new EventSource(`/api/v1/vapi/calls/${callId}/events`);
    eventSource.addEventListener('call_status', (event) => {
        const data = JSON.parse(event.data);
        if (!data.is_active) {
            // Call ended
            eventSource.close();
        }
    });
    ```
    """
    event_manager = get_call_event_manager()

    return StreamingResponse(
        call_event_stream(call_id, event_manager),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )
