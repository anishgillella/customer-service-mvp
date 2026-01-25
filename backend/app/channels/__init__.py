"""
Channel handlers for multi-channel communication.

Channels:
- Voice: VAPI-powered voice calls
- Chat: WebSocket-based real-time chat
- Email: Resend API for sending, Gmail for receiving
"""

from app.channels.base import (
    Channel,
    UnifiedMessage,
    Attachment,
    ChannelHandler,
    ChannelResponse,
    Direction,
)
from app.channels.router import get_message_router, setup_router
from app.channels.voice import get_voice_handler, VoiceChannelHandler

__all__ = [
    # Base classes
    "Channel",
    "UnifiedMessage",
    "Attachment",
    "ChannelHandler",
    "ChannelResponse",
    "Direction",
    # Router
    "get_message_router",
    "setup_router",
    # Voice
    "get_voice_handler",
    "VoiceChannelHandler",
]
