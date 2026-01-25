"""
Communications API endpoints.

Provides unified access to all customer communications across channels
(Voice, SMS, Email, Chat).
"""

import logging
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.core.database import DBSession
from app.services.communication import get_communication_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/communications", tags=["communications"])


# -----------------------------------------------------------------------------
# Request/Response Models
# -----------------------------------------------------------------------------

class CommunicationSummary(BaseModel):
    """Summary of a communication for list views."""

    id: str
    channel: str
    status: str
    customer: dict | None
    started_at: str | None
    ended_at: str | None
    duration_seconds: int | None
    summary: str | None
    current_agent: str | None
    # Channel-specific
    recording_url: str | None = None
    ended_reason: str | None = None
    has_transcript: bool | None = None
    subject: str | None = None
    recipient_email: str | None = None


class CommunicationListResponse(BaseModel):
    """Response for communication list endpoint."""

    communications: list[dict]
    total: int
    limit: int
    offset: int


class CommunicationDetail(BaseModel):
    """Full details of a communication."""

    id: str
    channel: str
    channel_session_id: str | None
    status: str
    current_agent: str | None
    started_at: str | None
    ended_at: str | None
    duration_seconds: int | None
    resolution_summary: str | None
    resolved_by: str | None
    satisfaction_score: int | None
    feedback_text: str | None
    customer: dict | None
    messages: list[dict]
    metadata: dict
    # Voice-specific
    transcript: str | None = None
    summary: str | None = None
    recording_url: str | None = None
    ended_reason: str | None = None
    cost: float | None = None
    outcome: str | None = None
    key_topics: list[str] | None = None
    # Email-specific
    subject: str | None = None
    recipient_email: str | None = None


# -----------------------------------------------------------------------------
# Endpoints
# NOTE: Static routes MUST be defined BEFORE dynamic routes like /{communication_id}
# -----------------------------------------------------------------------------

@router.get("", response_model=CommunicationListResponse)
async def list_communications(
    db: DBSession,
    tenant_id: str = Query(..., description="Tenant ID"),
    channel: Literal["all", "voice", "chat", "email", "sms"] = Query(
        "all", description="Filter by channel"
    ),
    customer_id: str | None = Query(None, description="Filter by customer ID"),
    status: str | None = Query(None, description="Filter by status"),
    search: str | None = Query(None, description="Search in transcript/summary"),
    limit: int = Query(50, ge=1, le=100, description="Max results"),
    offset: int = Query(0, ge=0, description="Skip first N results"),
) -> dict[str, Any]:
    """
    List all communications with optional filtering.

    Filters:
    - channel: voice, chat, email, sms, or all
    - customer_id: Filter by specific customer
    - status: active, waiting, resolved, escalated, abandoned
    - search: Full-text search in transcript and summary

    Returns paginated list with total count.
    """
    service = get_communication_service()

    try:
        result = await service.list_communications(
            db=db,
            tenant_id=tenant_id,
            channel=channel,
            customer_id=customer_id,
            status=status,
            search=search,
            limit=limit,
            offset=offset,
        )
        return result

    except Exception as e:
        logger.exception(f"Failed to list communications: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/grouped-by-customer")
async def list_communications_grouped_by_customer(
    db: DBSession,
    tenant_id: str = Query(..., description="Tenant ID"),
    channel: Literal["all", "voice", "chat", "email", "sms"] = Query(
        "all", description="Filter by channel"
    ),
    status: str | None = Query(None, description="Filter by status"),
    search: str | None = Query(None, description="Search in transcript/summary"),
    limit: int = Query(50, ge=1, le=100, description="Max customer results"),
    offset: int = Query(0, ge=0, description="Skip first N customers"),
) -> dict[str, Any]:
    """
    List communications grouped by customer.

    Returns customers with their communication history, ordered by most recent interaction.
    Each customer includes all their communications across all channels.
    """
    service = get_communication_service()

    try:
        result = await service.list_communications_grouped(
            db=db,
            tenant_id=tenant_id,
            channel=channel,
            status=status,
            search=search,
            limit=limit,
            offset=offset,
        )
        return result

    except Exception as e:
        logger.exception(f"Failed to list grouped communications: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/stats/summary")
async def get_communication_stats(
    db: DBSession,
    tenant_id: str = Query(..., description="Tenant ID"),
) -> dict[str, Any]:
    """
    Get communication statistics summary.

    Returns counts by channel, status, and recent activity.
    """
    service = get_communication_service()

    try:
        # Get counts for each channel
        voice_result = await service.list_communications(
            db=db, tenant_id=tenant_id, channel="voice", limit=1
        )
        chat_result = await service.list_communications(
            db=db, tenant_id=tenant_id, channel="chat", limit=1
        )
        email_result = await service.list_communications(
            db=db, tenant_id=tenant_id, channel="email", limit=1
        )
        sms_result = await service.list_communications(
            db=db, tenant_id=tenant_id, channel="sms", limit=1
        )

        return {
            "by_channel": {
                "voice": voice_result["total"],
                "chat": chat_result["total"],
                "email": email_result["total"],
                "sms": sms_result["total"],
            },
            "total": (
                voice_result["total"]
                + chat_result["total"]
                + email_result["total"]
                + sms_result["total"]
            ),
        }

    except Exception as e:
        logger.exception(f"Failed to get communication stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@router.get("/customer/{customer_id}/history")
async def get_customer_communication_history(
    customer_id: str,
    db: DBSession,
    tenant_id: str = Query(..., description="Tenant ID"),
    limit: int = Query(20, ge=1, le=100, description="Max results"),
) -> list[dict[str, Any]]:
    """
    Get communication history for a specific customer.

    Returns all communications (across all channels) for this customer,
    sorted by most recent first.
    """
    service = get_communication_service()

    try:
        result = await service.get_customer_history(
            db=db,
            customer_id=customer_id,
            tenant_id=tenant_id,
            limit=limit,
        )
        return result

    except Exception as e:
        logger.exception(f"Failed to get customer history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# -----------------------------------------------------------------------------
# Dynamic routes with {communication_id} - MUST come AFTER static routes
# -----------------------------------------------------------------------------

@router.get("/{communication_id}")
async def get_communication(
    communication_id: str,
    db: DBSession,
) -> dict[str, Any]:
    """
    Get full details of a specific communication.

    Returns:
    - Full conversation details
    - All messages in the conversation
    - Channel-specific data (transcript, recording for voice, subject for email, etc.)
    """
    service = get_communication_service()

    try:
        result = await service.get_communication(
            db=db,
            conversation_id=communication_id,
        )

        if not result:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Communication {communication_id} not found",
            )

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to get communication {communication_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )
