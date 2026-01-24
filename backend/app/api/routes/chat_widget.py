"""
Chat Widget API routes.

Provides endpoints for the embeddable chat widget:
- Session creation
- WebSocket connection
- File upload URLs
- Health check
"""

import logging
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.channels.chat import get_chat_handler
from app.channels.router import get_message_router
from app.channels.websocket_manager import (
    WidgetMessage,
    get_websocket_manager,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/widget", tags=["chat-widget"])


# -----------------------------------------------------------------------------
# Request/Response Models
# -----------------------------------------------------------------------------


class CreateSessionRequest(BaseModel):
    """Request to create a new chat session."""

    tenant_id: str
    visitor_id: str | None = None  # For returning visitors
    metadata: dict[str, Any] | None = None


class SessionResponse(BaseModel):
    """Response with session details."""

    session_id: str
    tenant_id: str
    websocket_url: str
    created_at: str


class UploadUrlRequest(BaseModel):
    """Request for a file upload URL."""

    session_id: str
    filename: str
    content_type: str
    size: int  # bytes


class UploadUrlResponse(BaseModel):
    """Response with upload URL."""

    upload_url: str
    file_id: str
    expires_at: str


class WidgetConfigResponse(BaseModel):
    """Widget configuration for a tenant."""

    tenant_id: str
    welcome_message: str
    theme: dict[str, Any]
    features: dict[str, bool]


# -----------------------------------------------------------------------------
# REST Endpoints
# -----------------------------------------------------------------------------


@router.post("/session", response_model=SessionResponse)
async def create_session(request: CreateSessionRequest) -> SessionResponse:
    """
    Create a new chat widget session.

    This should be called when the widget loads on a page.
    Returns session ID and WebSocket URL for real-time communication.
    """
    ws_manager = get_websocket_manager()

    # Create session
    session = ws_manager.create_session(
        tenant_id=request.tenant_id,
        visitor_id=request.visitor_id,
    )

    # Store any initial metadata
    if request.metadata:
        session.metadata.update(request.metadata)

    logger.info(
        f"Created widget session {session.id} for tenant {request.tenant_id}"
    )

    return SessionResponse(
        session_id=session.id,
        tenant_id=request.tenant_id,
        websocket_url=f"/api/v1/widget/ws/{session.id}",
        created_at=session.connected_at.isoformat(),
    )


@router.get("/session/{session_id}")
async def get_session(session_id: str) -> dict[str, Any]:
    """
    Get session details.

    Returns session info and connection status.
    """
    ws_manager = get_websocket_manager()
    session = ws_manager.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    return {
        "session_id": session.id,
        "tenant_id": session.tenant_id,
        "visitor_id": session.visitor_id,
        "conversation_id": session.conversation_id,
        "is_connected": session.is_connected,
        "connected_at": session.connected_at.isoformat(),
        "last_activity": session.last_activity.isoformat(),
    }


@router.delete("/session/{session_id}")
async def end_session(session_id: str) -> dict[str, str]:
    """
    End a chat session.

    Closes WebSocket connection and cleans up resources.
    """
    ws_manager = get_websocket_manager()
    session = ws_manager.get_session(session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    ws_manager.end_session(session_id)

    return {"status": "ended", "session_id": session_id}


@router.post("/upload-url", response_model=UploadUrlResponse)
async def get_upload_url(request: UploadUrlRequest) -> UploadUrlResponse:
    """
    Get a URL for uploading a file.

    For local development, returns a local upload endpoint.
    In production, would return a presigned S3/cloud URL.
    """
    ws_manager = get_websocket_manager()
    session = ws_manager.get_session(request.session_id)

    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Validate file size (10MB limit)
    max_size = 10 * 1024 * 1024  # 10MB
    if request.size > max_size:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size is {max_size // (1024*1024)}MB",
        )

    # Validate content type
    allowed_types = [
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/webp",
        "application/pdf",
        "text/plain",
    ]
    if request.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"File type not allowed. Allowed types: {', '.join(allowed_types)}",
        )

    # Generate file ID
    file_id = str(uuid.uuid4())
    expires_at = datetime.utcnow() + timedelta(hours=1)

    # For local development, use local upload endpoint
    # In production, generate presigned S3 URL
    upload_url = f"/api/v1/widget/upload/{file_id}"

    return UploadUrlResponse(
        upload_url=upload_url,
        file_id=file_id,
        expires_at=expires_at.isoformat(),
    )


@router.post("/upload/{file_id}")
async def upload_file(file_id: str) -> dict[str, str]:
    """
    Upload a file (local development endpoint).

    In production, files go directly to S3 via presigned URL.
    """
    # For now, just acknowledge - actual file handling would go here
    # In a real implementation:
    # 1. Receive file from request body
    # 2. Save to local uploads directory
    # 3. Return access URL

    uploads_dir = Path("uploads")
    uploads_dir.mkdir(exist_ok=True)

    # Would save file here...

    return {
        "status": "uploaded",
        "file_id": file_id,
        "url": f"/uploads/{file_id}",
    }


@router.get("/config/{tenant_id}", response_model=WidgetConfigResponse)
async def get_widget_config(tenant_id: str) -> WidgetConfigResponse:
    """
    Get widget configuration for a tenant.

    Returns theme, welcome message, and feature flags.
    """
    # In production, fetch from database
    # For now, return defaults
    return WidgetConfigResponse(
        tenant_id=tenant_id,
        welcome_message="Hello! How can I help you today?",
        theme={
            "primary_color": "#0066cc",
            "header_text": "Support Chat",
            "position": "bottom-right",
        },
        features={
            "file_upload": True,
            "typing_indicators": True,
            "read_receipts": True,
            "rich_content": True,
        },
    )


@router.get("/health")
async def widget_health() -> dict[str, Any]:
    """
    Health check for widget service.

    Returns service status and session statistics.
    """
    ws_manager = get_websocket_manager()
    stats = ws_manager.get_session_count()

    return {
        "status": "ok",
        "sessions": stats,
    }


# -----------------------------------------------------------------------------
# WebSocket Endpoint
# -----------------------------------------------------------------------------


@router.websocket("/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    tenant_id: str = Query(None),
):
    """
    WebSocket endpoint for real-time chat.

    Protocol:
    - Client connects with session_id in path
    - Server sends welcome message on connect
    - Client sends messages with type: 'message', 'typing', 'read'
    - Server responds with AI-generated replies
    - Server sends typing indicators during processing
    """
    ws_manager = get_websocket_manager()
    chat_handler = get_chat_handler()
    message_router = get_message_router()

    # Get or validate session
    session = ws_manager.get_session(session_id)

    if not session:
        # If session doesn't exist but tenant_id provided, create it
        if tenant_id:
            session = ws_manager.create_session(tenant_id=tenant_id)
            # Update session_id to match the path
            ws_manager._sessions[session_id] = session
            ws_manager._sessions[session_id].id = session_id
            del ws_manager._sessions[session.id]
            session = ws_manager._sessions[session_id]
        else:
            await websocket.close(code=4004, reason="Session not found")
            return

    # Connect WebSocket to session
    session = await ws_manager.connect(websocket, session_id)
    if not session:
        return

    logger.info(f"WebSocket connected for session {session_id}")

    try:
        while True:
            # Receive message
            widget_message = await ws_manager.receive_message(session_id, websocket)

            if widget_message is None:
                # Disconnected
                break

            # Handle different message types
            if widget_message.type == "typing":
                # Customer is typing - could notify agents
                continue

            elif widget_message.type == "read":
                # Customer read messages
                continue

            elif widget_message.type == "message":
                # Process through AI

                # Send typing indicator
                await ws_manager.send_typing_indicator(session_id, True)

                try:
                    # Convert to UnifiedMessage
                    unified_message = await chat_handler.receive_message({
                        "session_id": session_id,
                        "tenant_id": session.tenant_id,
                        "content": widget_message.content,
                        "visitor_id": session.visitor_id,
                        "attachments": widget_message.metadata.get("attachments", []),
                    })

                    # Route through AI
                    channel_response = await message_router.route_message(
                        unified_message
                    )

                    # Update session with conversation ID
                    if unified_message.conversation_id:
                        session.conversation_id = unified_message.conversation_id

                    # Stop typing indicator
                    await ws_manager.send_typing_indicator(session_id, False)

                    # Send response
                    await chat_handler.send_response(unified_message, channel_response)

                except Exception as e:
                    logger.error(f"Error processing message: {e}")
                    await ws_manager.send_typing_indicator(session_id, False)

                    # Send error message
                    await ws_manager.send_to_session(
                        session_id,
                        WidgetMessage(
                            type="error",
                            content="Sorry, I encountered an error. Please try again.",
                            metadata={"error": str(e)},
                        ),
                    )

            else:
                logger.warning(f"Unknown message type: {widget_message.type}")

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for session {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error for session {session_id}: {e}")
    finally:
        await ws_manager.disconnect(session_id)
