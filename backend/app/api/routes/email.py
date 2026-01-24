"""
Email API routes.

Provides endpoints for email channel management:
- Email conversation management (interactive email testing)
- Manual email processing trigger
- Email poller status and control
- Health check
"""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.email_processor import get_email_processor
from app.services.email_conversation import get_email_conversation_service
from app.tasks.email_poller import get_email_poller
from app.integrations.resend_client import get_resend_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/email", tags=["email"])


# -----------------------------------------------------------------------------
# Request/Response Models
# -----------------------------------------------------------------------------


class ProcessEmailsRequest(BaseModel):
    """Request to process emails."""

    max_emails: int = 10


class ProcessEmailsResponse(BaseModel):
    """Response from email processing."""

    processed: int
    results: list[dict[str, Any]]


class PollerStatusResponse(BaseModel):
    """Email poller status."""

    is_running: bool
    poll_interval: int
    last_poll: str | None
    poll_count: int
    emails_processed: int
    errors: int


class TestEmailRequest(BaseModel):
    """Request to send a test email."""

    to: str
    subject: str
    body: str


class SimulateInboundRequest(BaseModel):
    """Request to simulate an inbound email."""

    from_email: str  # Simulated sender email
    from_name: str | None = None  # Simulated sender name
    subject: str
    body: str
    reply_to_email: str | None = None  # Email to send AI response to (defaults to from_email)


class SimulateInboundResponse(BaseModel):
    """Response from simulated inbound email processing."""

    success: bool
    ai_response: str | None = None
    response_sent_to: str | None = None
    email_id: str | None = None
    error: str | None = None


# -----------------------------------------------------------------------------
# Email Conversation Models (Interactive Email Testing)
# -----------------------------------------------------------------------------


class StartConversationRequest(BaseModel):
    """Request to start an email conversation."""

    recipient_email: str  # Your email to receive the AI messages
    initial_prompt: str  # Context/prompt for AI's first message
    tenant_id: str
    customer_name: str | None = None


class StartConversationResponse(BaseModel):
    """Response from starting email conversation."""

    conversation_id: str
    status: str
    recipient_email: str
    subject: str
    ai_message: str
    email_sent: bool
    email_id: str | None = None
    created_at: str


class SendReplyRequest(BaseModel):
    """Request to send a customer reply."""

    reply_content: str


class SendReplyResponse(BaseModel):
    """Response from sending a reply."""

    conversation_id: str
    customer_message: str
    ai_response: str
    email_sent: bool
    email_id: str | None = None
    subject: str


class EmailMessageItem(BaseModel):
    """A single message in an email conversation."""

    id: str
    role: str  # "customer" or "agent"
    content: str
    agent_type: str | None = None
    created_at: str | None = None


class EmailCustomerInfo(BaseModel):
    """Customer info for email conversation."""

    id: str | None = None
    name: str | None = None
    email: str | None = None


class EmailConversationResponse(BaseModel):
    """Full email conversation with messages."""

    conversation_id: str
    status: str
    channel: str
    recipient_email: str | None = None
    subject: str | None = None
    customer: EmailCustomerInfo | None = None
    messages: list[EmailMessageItem]
    created_at: str | None = None


class EmailConversationListItem(BaseModel):
    """Summary of an email conversation for listing."""

    id: str
    status: str
    recipient_email: str | None = None
    subject: str | None = None
    customer_name: str | None = None
    created_at: str | None = None
    message_count: int = 0


# -----------------------------------------------------------------------------
# Email Conversation Endpoints (Interactive Email Testing)
# -----------------------------------------------------------------------------


@router.post("/conversations/start", response_model=StartConversationResponse)
async def start_email_conversation(
    request: StartConversationRequest,
    db: AsyncSession = Depends(get_db),
) -> StartConversationResponse:
    """
    Start a new email conversation.

    The AI generates an initial message and sends a real email to your inbox.
    Use this to test the email flow interactively.

    Example:
        POST /api/v1/email/conversations/start
        {
            "recipient_email": "anish.gillella@gmail.com",
            "initial_prompt": "I need help with my flight booking ABC123",
            "tenant_id": "your-tenant-id",
            "customer_name": "Anish"
        }
    """
    service = get_email_conversation_service()

    try:
        result = await service.start_conversation(
            db=db,
            recipient_email=request.recipient_email,
            initial_prompt=request.initial_prompt,
            tenant_id=request.tenant_id,
            customer_name=request.customer_name,
        )

        return StartConversationResponse(**result)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to start email conversation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/conversations/{conversation_id}/reply", response_model=SendReplyResponse)
async def send_customer_reply(
    conversation_id: str,
    request: SendReplyRequest,
    db: AsyncSession = Depends(get_db),
) -> SendReplyResponse:
    """
    Send a customer reply in an email conversation.

    This simulates the customer replying to the email. The AI will process
    the reply and send a real email response to your inbox.

    Example:
        POST /api/v1/email/conversations/{id}/reply
        {
            "reply_content": "I want to change my seat to a window seat"
        }
    """
    service = get_email_conversation_service()

    try:
        result = await service.send_customer_reply(
            db=db,
            conversation_id=conversation_id,
            reply_content=request.reply_content,
        )

        return SendReplyResponse(**result)

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to send reply: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/conversations/{conversation_id}", response_model=EmailConversationResponse)
async def get_email_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
) -> EmailConversationResponse:
    """
    Get an email conversation with full message history.

    Returns all messages in the conversation, showing both customer
    messages and AI responses.
    """
    service = get_email_conversation_service()

    result = await service.get_conversation(db=db, conversation_id=conversation_id)

    if not result:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return EmailConversationResponse(
        conversation_id=result["conversation_id"],
        status=result["status"],
        channel=result["channel"],
        recipient_email=result.get("recipient_email"),
        subject=result.get("subject"),
        customer=EmailCustomerInfo(**result["customer"]) if result.get("customer") else None,
        messages=[EmailMessageItem(**msg) for msg in result["messages"]],
        created_at=result.get("created_at"),
    )


@router.get("/conversations", response_model=list[EmailConversationListItem])
async def list_email_conversations(
    tenant_id: str,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
) -> list[EmailConversationListItem]:
    """
    List email conversations for a tenant.

    Returns a summary of each conversation for display in a list.
    """
    service = get_email_conversation_service()

    results = await service.list_email_conversations(
        db=db,
        tenant_id=tenant_id,
        limit=limit,
    )

    return [EmailConversationListItem(**item) for item in results]


@router.post("/conversations/{conversation_id}/end")
async def end_email_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """
    End an email conversation.

    Marks the conversation as resolved.
    """
    service = get_email_conversation_service()

    try:
        result = await service.end_conversation(db=db, conversation_id=conversation_id)
        return result

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to end conversation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# -----------------------------------------------------------------------------
# Legacy Email Endpoints
# -----------------------------------------------------------------------------


@router.post("/process", response_model=ProcessEmailsResponse)
async def process_emails(request: ProcessEmailsRequest) -> ProcessEmailsResponse:
    """
    Manually trigger email processing.

    Fetches unread emails and processes them through AI.
    Useful for testing and admin control.
    """
    processor = get_email_processor()

    results = await processor.process_unread_emails(max_emails=request.max_emails)

    return ProcessEmailsResponse(
        processed=len([r for r in results if r.get("success")]),
        results=results,
    )


@router.get("/poller/status", response_model=PollerStatusResponse)
async def get_poller_status() -> PollerStatusResponse:
    """
    Get email poller status.

    Returns current state and statistics.
    """
    poller = get_email_poller()
    stats = poller.stats

    return PollerStatusResponse(
        is_running=stats["is_running"],
        poll_interval=stats["poll_interval"],
        last_poll=stats["last_poll"],
        poll_count=stats["poll_count"],
        emails_processed=stats["emails_processed"],
        errors=stats["errors"],
    )


@router.post("/poller/start")
async def start_poller() -> dict[str, str]:
    """
    Start the email poller.

    Begins polling for new emails at regular intervals.
    """
    poller = get_email_poller()

    if poller.is_running:
        return {"status": "already_running"}

    await poller.start()
    return {"status": "started"}


@router.post("/poller/stop")
async def stop_poller() -> dict[str, str]:
    """
    Stop the email poller.

    Stops polling for new emails.
    """
    poller = get_email_poller()

    if not poller.is_running:
        return {"status": "not_running"}

    await poller.stop()
    return {"status": "stopped"}


@router.post("/poller/poll-once")
async def poll_once() -> dict[str, Any]:
    """
    Trigger a single poll cycle.

    Useful for testing without starting the continuous poller.
    """
    poller = get_email_poller()
    results = await poller.poll_once()

    return {
        "status": "completed",
        "processed": len([r for r in results if r.get("success")]),
        "results": results,
    }


@router.post("/test-send")
async def send_test_email(request: TestEmailRequest) -> dict[str, Any]:
    """
    Send a test email.

    Useful for verifying Resend configuration.
    """
    resend = get_resend_client()

    if not resend.is_configured:
        raise HTTPException(
            status_code=503,
            detail="Resend not configured. Set RESEND_API_KEY environment variable.",
        )

    try:
        result = await resend.send_email(
            to=request.to,
            subject=request.subject,
            html=f"<p>{request.body}</p>",
        )

        return {
            "status": "sent",
            "message_id": result.get("id"),
            "to": request.to,
        }

    except Exception as e:
        logger.error(f"Failed to send test email: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send email: {str(e)}",
        )


@router.post("/simulate-inbound", response_model=SimulateInboundResponse)
async def simulate_inbound_email(request: SimulateInboundRequest) -> SimulateInboundResponse:
    """
    Simulate receiving an inbound email.

    This endpoint:
    1. Accepts email data as if it was received
    2. Processes through the AI orchestrator
    3. Sends a real email response via Resend

    Use this for local development to test the full email flow
    without needing a domain for inbound email.

    Example:
        POST /api/v1/email/simulate-inbound
        {
            "from_email": "customer@example.com",
            "from_name": "John Doe",
            "subject": "Flight status inquiry",
            "body": "What is the status of flight AA123?",
            "reply_to_email": "anish.gillella@gmail.com"  # Where to send AI response
        }
    """
    from uuid import uuid4
    from app.channels.email import get_email_handler
    from app.channels.router import get_message_router

    email_handler = get_email_handler()
    message_router = get_message_router()
    resend = get_resend_client()

    # Where to send the AI response
    response_email = request.reply_to_email or request.from_email

    try:
        # Build simulated email data
        simulated_email = {
            "id": str(uuid4()),
            "thread_id": str(uuid4()),
            "from": f"{request.from_name} <{request.from_email}>" if request.from_name else request.from_email,
            "to": "support@humoniq.ai",  # Simulated recipient
            "subject": request.subject,
            "body": request.body,
            "message_id": f"<{uuid4()}@simulated.local>",
        }

        # Convert to UnifiedMessage
        unified_message = await email_handler.receive_message(simulated_email)

        # Override the sender email for response delivery
        unified_message.metadata["sender_email"] = response_email

        # Route through AI
        channel_response = await message_router.route_message(unified_message)

        # Send response via Resend
        subject = f"Re: {request.subject}"
        result = await resend.send_email(
            to=response_email,
            subject=subject,
            html=channel_response.content,
        )

        logger.info(f"Simulated inbound processed, response sent to {response_email}")

        return SimulateInboundResponse(
            success=True,
            ai_response=channel_response.content[:500] + "..." if len(channel_response.content) > 500 else channel_response.content,
            response_sent_to=response_email,
            email_id=result.get("id"),
        )

    except Exception as e:
        logger.error(f"Failed to process simulated inbound: {e}")
        return SimulateInboundResponse(
            success=False,
            error=str(e),
        )


@router.get("/health")
async def email_health() -> dict[str, Any]:
    """
    Health check for email service.

    Returns configuration status and poller state.
    """
    resend = get_resend_client()
    poller = get_email_poller()

    return {
        "status": "ok" if resend.is_configured else "not_configured",
        "resend_configured": resend.is_configured,
        "poller_running": poller.is_running,
    }
