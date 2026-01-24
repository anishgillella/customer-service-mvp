"""
Unified Message Router.

Routes messages from all channels through a common processing pipeline:
1. Receive message from channel
2. Convert to UnifiedMessage format
3. Identify tenant and customer
4. Find or create conversation
5. Route to AI orchestration
6. Format response for channel
7. Send response

This ensures consistent behavior across voice, chat, email, and SMS.
"""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from app.channels.base import (
    Channel,
    ChannelHandler,
    ChannelResponse,
    Direction,
    UnifiedMessage,
)
from app.agents.orchestrator import get_orchestrator
from app.agents.base import CustomerInfo, TenantInfo, AgentResponse

logger = logging.getLogger(__name__)


@dataclass
class ConversationRecord:
    """
    Cross-channel conversation record.

    Tracks conversations that may span multiple channels.
    """

    id: str
    tenant_id: str
    customer_id: str | None = None
    customer_identifier: str = ""  # Phone, email, or session ID
    channels_used: list[Channel] = field(default_factory=list)
    started_at: datetime = field(default_factory=datetime.utcnow)
    last_activity: datetime = field(default_factory=datetime.utcnow)
    message_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class MessageRouter:
    """
    Routes messages across all channels.

    Responsibilities:
    - Normalize messages to common format
    - Identify tenant and customer
    - Maintain cross-channel conversation state
    - Route to AI orchestration
    - Format and send responses
    """

    # Conversation timeout (hours)
    CONVERSATION_TIMEOUT_HOURS = 24

    def __init__(self):
        self._handlers: dict[Channel, ChannelHandler] = {}
        self._conversations: dict[str, ConversationRecord] = {}
        self._customer_conversations: dict[str, str] = {}  # identifier -> conv_id

    def register_handler(self, handler: ChannelHandler) -> None:
        """Register a channel handler."""
        self._handlers[handler.channel_type] = handler
        logger.info(f"Registered handler for {handler.channel_type.value}")

    def get_handler(self, channel: Channel) -> ChannelHandler | None:
        """Get handler for a channel."""
        return self._handlers.get(channel)

    async def route_message(
        self,
        message: UnifiedMessage,
    ) -> ChannelResponse:
        """
        Route an incoming message through the pipeline.

        Args:
            message: Unified message from any channel

        Returns:
            ChannelResponse to send back
        """
        logger.info(
            f"Routing message from {message.channel.value}: "
            f"customer={message.customer_identifier}"
        )

        # Find or create conversation
        conversation = await self.get_or_create_conversation(
            tenant_id=message.tenant_id,
            customer_identifier=message.customer_identifier,
            channel=message.channel,
        )

        # Update message with conversation ID
        message.conversation_id = conversation.id

        # Get or identify customer
        customer_info = await self._identify_customer(
            tenant_id=message.tenant_id,
            identifier=message.customer_identifier,
            channel=message.channel,
        )

        # Get tenant info
        tenant_info = await self._get_tenant_info(message.tenant_id)

        # Route through AI orchestration
        orchestrator = get_orchestrator()

        # Ensure conversation exists in orchestrator
        state = orchestrator.get_conversation_state(conversation.id)
        if state is None:
            state = await orchestrator.start_conversation(
                conversation_id=conversation.id,
                tenant=tenant_info,
                customer=customer_info,
                initial_message=message.content if message.content_type == "text" else None,
                channel=message.channel.value,
            )

        # Process message
        response = await orchestrator.process_message(
            conversation_id=conversation.id,
            message=message.content,
        )

        # Update conversation record
        conversation.last_activity = datetime.utcnow()
        conversation.message_count += 1
        if message.channel not in conversation.channels_used:
            conversation.channels_used.append(message.channel)

        # Format response for channel
        handler = self.get_handler(message.channel)
        if handler:
            channel_response = await handler.format_response(
                content=response.content,
                rich_content=self._build_rich_content(response),
            )
        else:
            channel_response = ChannelResponse(
                content=response.content,
                content_type="text",
            )

        return channel_response

    async def get_or_create_conversation(
        self,
        tenant_id: str,
        customer_identifier: str,
        channel: Channel,
    ) -> ConversationRecord:
        """
        Find existing conversation or create new one.

        Links conversations across channels for same customer.
        """
        # Check for existing active conversation
        conv_key = f"{tenant_id}:{customer_identifier}"
        existing_id = self._customer_conversations.get(conv_key)

        if existing_id and existing_id in self._conversations:
            conversation = self._conversations[existing_id]

            # Check if still active (within timeout)
            age = datetime.utcnow() - conversation.last_activity
            if age < timedelta(hours=self.CONVERSATION_TIMEOUT_HOURS):
                logger.info(f"Continuing conversation {existing_id}")
                return conversation

            # Conversation expired, clean up
            logger.info(f"Conversation {existing_id} expired, creating new")
            del self._conversations[existing_id]
            del self._customer_conversations[conv_key]

        # Create new conversation
        conversation = ConversationRecord(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            customer_identifier=customer_identifier,
            channels_used=[channel],
        )

        self._conversations[conversation.id] = conversation
        self._customer_conversations[conv_key] = conversation.id

        logger.info(f"Created new conversation {conversation.id}")
        return conversation

    async def _identify_customer(
        self,
        tenant_id: str,
        identifier: str,
        channel: Channel,
    ) -> CustomerInfo | None:
        """
        Identify customer by their identifier.

        In production, this would look up the customer in the database.
        """
        # For now, return basic info based on identifier
        # In production: query database by phone/email

        if not identifier:
            return None

        return CustomerInfo(
            id=None,  # Unknown until looked up
            name=None,
            email=identifier if "@" in identifier else None,
            phone=identifier if identifier.startswith("+") else None,
        )

    async def _get_tenant_info(self, tenant_id: str) -> TenantInfo:
        """
        Get tenant information.

        In production, this would fetch from database.
        """
        # Default tenant info (would come from database)
        return TenantInfo(
            id=tenant_id,
            name="SkyWay Airlines",
            company_type="airline",
            support_email="support@skyway.com",
            support_phone="1-800-SKY-WAYS",
        )

    def _build_rich_content(self, response: AgentResponse) -> dict[str, Any] | None:
        """Build rich content from agent response."""
        if not response.tool_calls:
            return None

        # Could build buttons, cards based on tool results
        return {
            "tools_used": [tc.get("tool") for tc in response.tool_calls],
        }

    def get_conversation(self, conversation_id: str) -> ConversationRecord | None:
        """Get a conversation by ID."""
        return self._conversations.get(conversation_id)

    def end_conversation(self, conversation_id: str) -> None:
        """End and clean up a conversation."""
        conversation = self._conversations.pop(conversation_id, None)
        if conversation:
            # Clean up customer mapping
            conv_key = f"{conversation.tenant_id}:{conversation.customer_identifier}"
            if self._customer_conversations.get(conv_key) == conversation_id:
                del self._customer_conversations[conv_key]

            logger.info(f"Ended conversation {conversation_id}")


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_router: MessageRouter | None = None


def get_message_router() -> MessageRouter:
    """Get the singleton message router instance."""
    global _router
    if _router is None:
        _router = MessageRouter()
    return _router


def setup_router() -> MessageRouter:
    """Set up the message router with all channel handlers."""
    router = get_message_router()

    # Register voice handler
    try:
        from app.channels.voice import get_voice_handler
        router.register_handler(get_voice_handler())
    except ImportError:
        logger.warning("Voice handler not available")

    # Register SMS handler
    try:
        from app.channels.sms import get_sms_handler
        router.register_handler(get_sms_handler())
    except ImportError:
        logger.warning("SMS handler not available")

    # Register chat handler
    try:
        from app.channels.chat import get_chat_handler
        router.register_handler(get_chat_handler())
    except ImportError:
        logger.warning("Chat handler not available")

    # Register email handler
    try:
        from app.channels.email import get_email_handler
        router.register_handler(get_email_handler())
    except ImportError:
        logger.warning("Email handler not available")

    return router
