"""
Email Conversation Service.

Manages interactive email conversations with real outbound emails
and simulated inbound replies for development/testing.
"""

import logging
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.conversation import Channel, Conversation, ConversationStatus
from app.models.message import Message, MessageRole
from app.models.customer import Customer
from app.models.tenant import Tenant
from app.channels.router import get_message_router
from app.channels.base import UnifiedMessage, Direction, Channel as ChannelEnum
from app.integrations.resend_client import get_resend_client

logger = logging.getLogger(__name__)


class EmailConversationService:
    """
    Email conversation service for interactive email testing.

    Features:
    - Start email conversations (AI initiates)
    - Send AI responses as real emails
    - Simulate customer replies
    - Track full conversation history
    """

    def __init__(self):
        self._resend = get_resend_client()
        self._router = get_message_router()
        self._default_from_name = "Humoniq Support"

    async def start_conversation(
        self,
        db: AsyncSession,
        recipient_email: str,
        initial_prompt: str,
        tenant_id: str,
        customer_name: str | None = None,
    ) -> dict[str, Any]:
        """
        Start a new email conversation.

        The AI generates an initial message based on the prompt and sends
        a real email to the recipient.

        Args:
            db: Database session
            recipient_email: Email address to send to (your Gmail for testing)
            initial_prompt: Prompt for AI to generate initial message
            tenant_id: Tenant ID
            customer_name: Optional customer name

        Returns:
            Conversation details with first message
        """
        # Get or create tenant
        tenant_result = await db.execute(
            select(Tenant).where(Tenant.id == uuid.UUID(tenant_id))
        )
        tenant = tenant_result.scalar_one_or_none()
        if not tenant:
            raise ValueError(f"Tenant {tenant_id} not found")

        # Create or get customer
        customer_result = await db.execute(
            select(Customer).where(
                Customer.email == recipient_email,
                Customer.tenant_id == uuid.UUID(tenant_id)
            )
        )
        customer = customer_result.scalar_one_or_none()

        if not customer:
            # Parse customer name into first/last name
            first_name = None
            last_name = None
            if customer_name:
                name_parts = customer_name.strip().split(" ", 1)
                first_name = name_parts[0]
                last_name = name_parts[1] if len(name_parts) > 1 else None

            customer = Customer(
                tenant_id=uuid.UUID(tenant_id),
                email=recipient_email,
                first_name=first_name,
                last_name=last_name,
            )
            db.add(customer)
            await db.flush()

        # Create conversation
        conversation = Conversation(
            tenant_id=uuid.UUID(tenant_id),
            customer_id=customer.id,
            channel=Channel.EMAIL,
            status=ConversationStatus.ACTIVE,
            current_agent="main_support",
            conversation_metadata={
                "email_thread": True,
                "recipient_email": recipient_email,
                "subject": f"Support Conversation - {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            },
        )
        db.add(conversation)
        await db.flush()

        # Create system message for the initial prompt context
        system_msg = Message(
            conversation_id=conversation.id,
            role=MessageRole.SYSTEM,
            content=f"Starting email conversation. Context: {initial_prompt}",
            channel=Channel.EMAIL,
        )
        db.add(system_msg)

        # Generate AI response using the orchestrator
        unified_message = UnifiedMessage(
            tenant_id=tenant_id,
            channel=ChannelEnum.EMAIL,
            direction=Direction.INBOUND,
            customer_identifier=recipient_email,
            content=initial_prompt,
            content_type="text",
            metadata={
                "conversation_id": str(conversation.id),
                "is_initial": True,
            },
        )

        # Route through AI to get response
        channel_response = await self._router.route_message(unified_message)
        ai_content = channel_response.content

        # Save AI message to database
        ai_message = Message(
            conversation_id=conversation.id,
            role=MessageRole.AGENT,
            content=ai_content,
            channel=Channel.EMAIL,
            agent_type="main_support",
        )
        db.add(ai_message)

        # Send real email
        subject = conversation.conversation_metadata.get("subject", "Support Inquiry")
        email_result = await self._resend.send_email(
            to=recipient_email,
            subject=subject,
            html=self._format_html_email(ai_content, is_ai=True),
            text=self._strip_html(ai_content),
            from_name=self._default_from_name,
        )

        # Update metadata with email info
        conversation.conversation_metadata["last_email_id"] = email_result.get("id")

        await db.commit()

        return {
            "conversation_id": str(conversation.id),
            "status": "started",
            "recipient_email": recipient_email,
            "subject": subject,
            "ai_message": ai_content,
            "email_sent": True,
            "email_id": email_result.get("id"),
            "created_at": conversation.created_at.isoformat() if conversation.created_at else datetime.now().isoformat(),
        }

    async def send_customer_reply(
        self,
        db: AsyncSession,
        conversation_id: str,
        reply_content: str,
    ) -> dict[str, Any]:
        """
        Simulate a customer reply and get AI response.

        The customer reply is stored in the database, then AI generates
        a response and sends a real email.

        Args:
            db: Database session
            conversation_id: Conversation ID
            reply_content: Customer's reply content

        Returns:
            AI response details
        """
        # Get conversation with messages
        result = await db.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .options(selectinload(Conversation.customer))
            .where(Conversation.id == uuid.UUID(conversation_id))
        )
        conversation = result.scalar_one_or_none()

        if not conversation:
            raise ValueError(f"Conversation {conversation_id} not found")

        if not conversation.is_active:
            raise ValueError("Conversation is not active")

        recipient_email = conversation.conversation_metadata.get("recipient_email")
        subject = conversation.conversation_metadata.get("subject", "Support Inquiry")

        # Save customer message
        customer_msg = Message(
            conversation_id=conversation.id,
            role=MessageRole.CUSTOMER,
            content=reply_content,
            channel=Channel.EMAIL,
        )
        db.add(customer_msg)
        await db.flush()

        # Generate AI response
        unified_message = UnifiedMessage(
            tenant_id=str(conversation.tenant_id),
            channel=ChannelEnum.EMAIL,
            direction=Direction.INBOUND,
            customer_identifier=recipient_email,
            content=reply_content,
            content_type="text",
            metadata={
                "conversation_id": str(conversation.id),
                "subject": subject,
            },
        )

        channel_response = await self._router.route_message(unified_message)
        ai_content = channel_response.content

        # Save AI message
        ai_message = Message(
            conversation_id=conversation.id,
            role=MessageRole.AGENT,
            content=ai_content,
            channel=Channel.EMAIL,
            agent_type="main_support",
        )
        db.add(ai_message)

        # Send real email with Re: prefix
        reply_subject = f"Re: {subject}" if not subject.startswith("Re:") else subject
        email_result = await self._resend.send_email(
            to=recipient_email,
            subject=reply_subject,
            html=self._format_html_email(ai_content, is_ai=True),
            text=self._strip_html(ai_content),
            from_name=self._default_from_name,
        )

        # Update conversation metadata
        conversation.conversation_metadata["last_email_id"] = email_result.get("id")
        conversation.conversation_metadata["message_count"] = len(conversation.messages) + 2

        await db.commit()

        return {
            "conversation_id": str(conversation.id),
            "customer_message": reply_content,
            "ai_response": ai_content,
            "email_sent": True,
            "email_id": email_result.get("id"),
            "subject": reply_subject,
        }

    async def get_conversation(
        self,
        db: AsyncSession,
        conversation_id: str,
    ) -> dict[str, Any] | None:
        """
        Get conversation with full message history.

        Args:
            db: Database session
            conversation_id: Conversation ID

        Returns:
            Conversation with messages or None
        """
        result = await db.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .options(selectinload(Conversation.customer))
            .where(Conversation.id == uuid.UUID(conversation_id))
        )
        conversation = result.scalar_one_or_none()

        if not conversation:
            return None

        # Sort messages by created_at
        messages = sorted(
            conversation.messages,
            key=lambda m: m.created_at or datetime.min
        )

        return {
            "conversation_id": str(conversation.id),
            "status": conversation.status.value if hasattr(conversation.status, 'value') else (conversation.status or "unknown"),
            "channel": "email",
            "recipient_email": conversation.conversation_metadata.get("recipient_email"),
            "subject": conversation.conversation_metadata.get("subject"),
            "customer": {
                "id": str(conversation.customer.id) if conversation.customer else None,
                "name": conversation.customer.full_name if conversation.customer else None,
                "email": conversation.customer.email if conversation.customer else None,
            } if conversation.customer else None,
            "messages": [
                {
                    "id": str(msg.id),
                    "role": msg.role.value if isinstance(msg.role, MessageRole) else msg.role,
                    "content": msg.content,
                    "agent_type": msg.agent_type,
                    "created_at": msg.created_at.isoformat() if msg.created_at else None,
                }
                for msg in messages
                if msg.role != MessageRole.SYSTEM  # Hide system messages
            ],
            "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
            "metadata": conversation.conversation_metadata,
        }

    async def list_email_conversations(
        self,
        db: AsyncSession,
        tenant_id: str,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """
        List email conversations for a tenant.

        Args:
            db: Database session
            tenant_id: Tenant ID
            limit: Max conversations to return

        Returns:
            List of conversation summaries
        """
        result = await db.execute(
            select(Conversation)
            .options(selectinload(Conversation.customer))
            .where(
                Conversation.tenant_id == uuid.UUID(tenant_id),
                Conversation.channel == Channel.EMAIL,
            )
            .order_by(Conversation.created_at.desc())
            .limit(limit)
        )
        conversations = result.scalars().all()

        return [
            {
                "id": str(conv.id),
                "status": conv.status.value if hasattr(conv.status, 'value') else (conv.status or "unknown"),
                "recipient_email": conv.conversation_metadata.get("recipient_email"),
                "subject": conv.conversation_metadata.get("subject"),
                "customer_name": conv.customer.full_name if conv.customer else None,
                "created_at": conv.created_at.isoformat() if conv.created_at else None,
                "message_count": conv.conversation_metadata.get("message_count", 0),
            }
            for conv in conversations
        ]

    async def end_conversation(
        self,
        db: AsyncSession,
        conversation_id: str,
    ) -> dict[str, Any]:
        """
        End an email conversation.

        Args:
            db: Database session
            conversation_id: Conversation ID

        Returns:
            Final status
        """
        result = await db.execute(
            select(Conversation).where(Conversation.id == uuid.UUID(conversation_id))
        )
        conversation = result.scalar_one_or_none()

        if not conversation:
            raise ValueError(f"Conversation {conversation_id} not found")

        conversation.status = ConversationStatus.RESOLVED
        conversation.ended_at = datetime.utcnow()

        await db.commit()

        return {
            "conversation_id": str(conversation.id),
            "status": "resolved",
            "ended_at": conversation.ended_at.isoformat(),
        }

    def _format_html_email(self, content: str, is_ai: bool = True) -> str:
        """Format content as HTML email."""
        # If content is already HTML, use it
        if "<html" in content.lower() or "<p>" in content.lower():
            return content

        # Convert plain text to HTML
        paragraphs = content.split("\n\n")
        html_parts = []

        for para in paragraphs:
            para = para.strip()
            if para:
                # Convert single newlines to <br>
                para = para.replace("\n", "<br>")
                html_parts.append(f"<p>{para}</p>")

        body = "\n".join(html_parts)

        return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
        }}
        p {{ margin: 1em 0; }}
        .footer {{
            margin-top: 30px;
            padding-top: 15px;
            border-top: 1px solid #eee;
            font-size: 12px;
            color: #666;
        }}
    </style>
</head>
<body>
    {body}
    <div class="footer">
        <p>SkyWay Airlines Customer Support<br>
        Powered by Humoniq AI</p>
    </div>
</body>
</html>
"""

    def _strip_html(self, content: str) -> str:
        """Strip HTML tags for plain text version."""
        import re
        # Remove HTML tags
        clean = re.sub(r'<[^>]+>', '', content)
        # Normalize whitespace
        clean = re.sub(r'\s+', ' ', clean).strip()
        return clean


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_service: EmailConversationService | None = None


def get_email_conversation_service() -> EmailConversationService:
    """Get the singleton email conversation service instance."""
    global _service
    if _service is None:
        _service = EmailConversationService()
    return _service
