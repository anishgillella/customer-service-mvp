"""
Channel handlers for multi-channel communication.

Channels:
- Voice: VAPI-powered voice calls
- Chat: WebSocket-based real-time chat
- Email: Gmail API (dev) / IMAP+SMTP (prod)
- SMS: Twilio integration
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
from app.channels.sms import get_sms_handler, SMSChannelHandler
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
    # SMS
    "get_sms_handler",
    "SMSChannelHandler",
    # Voice
    "get_voice_handler",
    "VoiceChannelHandler",
]
