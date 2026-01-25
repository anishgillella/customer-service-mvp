"""
Communication Service.

Unified service for managing all customer communications across channels
(Voice, Email, Chat).

Features:
- Save voice calls to database when they end
- List all communications with filtering
- Get communication details
- Search across transcripts
"""

import logging
import uuid
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import select, or_, and_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Channel, Conversation, ConversationStatus, AgentType
from app.models.message import Message, MessageRole
from app.models.customer import Customer

logger = logging.getLogger(__name__)

# Type alias for channel filter
ChannelFilter = Literal["all", "voice", "chat", "email"]


class CommunicationService:
    """
    Unified communication service.

    Provides a single interface to manage all customer communications
    regardless of channel.
    """

    # -------------------------------------------------------------------------
    # Voice Call Persistence
    # -------------------------------------------------------------------------

    async def save_voice_call(
        self,
        db: AsyncSession,
        call_id: str,
        tenant_id: str,
        call_data: dict[str, Any],
        context_data: dict[str, Any] | None = None,
    ) -> Conversation:
        """
        Save a voice call to the database when it ends.

        Args:
            db: Database session
            call_id: VAPI call ID
            tenant_id: Tenant ID (must be a valid UUID)
            call_data: Call data from VAPI end-of-call report
            context_data: Additional context (customer_phone, transcript list, etc.)

        Returns:
            Created Conversation record

        Raises:
            ValueError: If tenant_id is not a valid UUID
        """
        context_data = context_data or {}

        # Extract data from call report
        customer_phone = (
            call_data.get("call", {}).get("customer", {}).get("number")
            or context_data.get("customer_phone")
        )
        customer_name = (
            call_data.get("call", {}).get("customer", {}).get("name")
            or context_data.get("customer_name")
        )

        # Normalize phone number for matching (remove all non-digits except +)
        def normalize_phone(phone: str | None) -> str | None:
            if not phone:
                return None
            # Keep only digits
            digits = "".join(c for c in phone if c.isdigit())
            # Add +1 prefix for US numbers if not present
            if len(digits) == 10:
                return f"+1{digits}"
            elif len(digits) == 11 and digits.startswith("1"):
                return f"+{digits}"
            elif len(digits) > 0:
                return f"+{digits}"
            return None

        normalized_phone = normalize_phone(customer_phone)

        # SMART TENANT DETECTION:
        # 1. First, try to find existing customer by phone (WITHOUT tenant filter)
        # 2. If found, use their tenant_id (this auto-detects the tenant from phone)
        # 3. If not found, fall back to provided tenant_id or DEFAULT_TENANT_ID
        customer = None
        customer_id = None
        tenant_uuid = None

        if normalized_phone:
            # Search for customer by phone across ALL tenants
            # Try exact match first
            customer_result = await db.execute(
                select(Customer).where(Customer.phone == normalized_phone)
            )
            customer = customer_result.scalar_one_or_none()

            # If no exact match, try matching last 10 digits
            if not customer:
                digits_only = normalized_phone.lstrip("+")
                if len(digits_only) >= 10:
                    last_10 = digits_only[-10:]
                    customer_result = await db.execute(
                        select(Customer).where(Customer.phone.like(f"%{last_10}"))
                    )
                    customer = customer_result.scalar_one_or_none()
                    if customer:
                        logger.info(
                            f"Matched customer by last 10 digits: {customer_phone} -> {customer.phone}"
                        )

            if customer:
                # Found existing customer - use THEIR tenant_id
                tenant_uuid = customer.tenant_id
                customer_id = customer.id
                logger.info(
                    f"Auto-detected tenant {tenant_uuid} from customer phone {normalized_phone}"
                )

        # If no customer found, need to determine tenant_id for new records
        if not tenant_uuid:
            # Try to use provided tenant_id, then fall back to DEFAULT_TENANT_ID
            try:
                tenant_uuid = uuid.UUID(tenant_id)
            except (ValueError, AttributeError):
                # Invalid tenant_id provided, this is expected for inbound calls
                from app.core.config import settings
                if settings.default_tenant_id:
                    try:
                        tenant_uuid = uuid.UUID(settings.default_tenant_id)
                        logger.info(f"Using DEFAULT_TENANT_ID: {tenant_uuid}")
                    except (ValueError, AttributeError):
                        pass

            if not tenant_uuid:
                logger.error(
                    f"Cannot determine tenant for call {call_id}. "
                    "Customer not found and no valid DEFAULT_TENANT_ID configured."
                )
                raise ValueError(
                    f"Cannot determine tenant_id for call. Set DEFAULT_TENANT_ID "
                    f"or ensure customer exists with phone {customer_phone}"
                )

            # Create new customer if we have a name
            if not customer and customer_name and normalized_phone:
                name_parts = customer_name.strip().split(" ", 1) if customer_name else []
                customer = Customer(
                    tenant_id=tenant_uuid,
                    phone=normalized_phone,
                    first_name=name_parts[0] if name_parts else None,
                    last_name=name_parts[1] if len(name_parts) > 1 else None,
                )
                db.add(customer)
                await db.flush()
                customer_id = customer.id
                logger.info(f"Created new customer {customer_id} for phone {normalized_phone}")

        # Parse timestamps
        started_at = None
        ended_at = None
        if call_data.get("startedAt"):
            try:
                started_at = datetime.fromisoformat(
                    call_data["startedAt"].replace("Z", "+00:00")
                )
            except (ValueError, AttributeError):
                started_at = datetime.utcnow()
        else:
            started_at = datetime.utcnow()

        if call_data.get("endedAt"):
            try:
                ended_at = datetime.fromisoformat(
                    call_data["endedAt"].replace("Z", "+00:00")
                )
            except (ValueError, AttributeError):
                ended_at = datetime.utcnow()
        else:
            ended_at = datetime.utcnow()

        # Determine status based on ended reason
        ended_reason = call_data.get("endedReason", "")
        status = ConversationStatus.RESOLVED
        if ended_reason in ("customer-did-not-answer", "no-answer", "busy"):
            status = ConversationStatus.ABANDONED
        elif ended_reason == "customer-ended-call":
            status = ConversationStatus.RESOLVED

        # Get transcript (could be string or list)
        transcript = call_data.get("transcript")
        if isinstance(transcript, list):
            # Format list into readable transcript
            transcript_text = "\n".join([
                f"{t.get('role', 'unknown').upper()}: {t.get('content', t.get('text', ''))}"
                for t in transcript
            ])
        else:
            transcript_text = transcript or ""

        # Also use context transcript if available
        context_transcript = context_data.get("transcript", [])
        if context_transcript and not transcript_text:
            transcript_text = "\n".join([
                f"{t.get('role', 'unknown').upper()}: {t.get('content', '')}"
                for t in context_transcript
            ])

        # Get current agent from context
        current_agent = context_data.get("current_agent", "main_support")

        # Build metadata
        metadata = {
            "call_id": call_id,
            "duration_seconds": call_data.get("durationSeconds"),
            "ended_reason": ended_reason,
            "transcript": transcript_text,
            "summary": call_data.get("summary"),
            "recording_url": call_data.get("recordingUrl"),
            "cost": call_data.get("cost"),
            "call_type": call_data.get("call", {}).get("type", "unknown"),
            "assistant_id": call_data.get("call", {}).get("assistantId"),
            "squad_id": call_data.get("call", {}).get("squadId"),
            "customer_phone": customer_phone,
            "customer_name": customer_name,
        }

        # Create conversation record
        conversation = Conversation(
            tenant_id=tenant_uuid,
            customer_id=customer_id,
            channel=Channel.VOICE,
            channel_session_id=call_id,
            status=status,
            current_agent=current_agent,
            started_at=started_at,
            ended_at=ended_at,
            resolved_by="ai",
            resolution_summary=call_data.get("summary"),
            conversation_metadata=metadata,
        )
        db.add(conversation)
        await db.flush()

        # Create message records from transcript
        if context_transcript:
            for i, t in enumerate(context_transcript):
                role = t.get("role", "user")
                content = t.get("content", "")

                if role in ("user", "customer"):
                    msg_role = MessageRole.CUSTOMER
                elif role in ("assistant", "agent", "bot"):
                    msg_role = MessageRole.AGENT
                else:
                    msg_role = MessageRole.SYSTEM

                message = Message(
                    conversation_id=conversation.id,
                    role=msg_role,
                    content=content,
                    channel=Channel.VOICE,
                    agent_type=current_agent if msg_role == MessageRole.AGENT else None,
                )
                db.add(message)

        await db.commit()

        logger.info(
            f"Saved voice call {call_id} to conversation {conversation.id}, "
            f"duration={metadata.get('duration_seconds')}s"
        )

        return conversation

    # -------------------------------------------------------------------------
    # List & Filter Communications
    # -------------------------------------------------------------------------

    async def list_communications(
        self,
        db: AsyncSession,
        tenant_id: str,
        channel: ChannelFilter = "all",
        customer_id: str | None = None,
        status: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """
        List communications with filtering.

        Args:
            db: Database session
            tenant_id: Tenant ID
            channel: Filter by channel (all, voice, chat, email, sms)
            customer_id: Filter by customer ID
            status: Filter by status (active, resolved, escalated, abandoned)
            search: Search in transcript/summary
            limit: Max results
            offset: Skip first N results

        Returns:
            Dict with communications list and total count
        """
        # Build base query
        query = (
            select(Conversation)
            .options(selectinload(Conversation.customer))
            .where(Conversation.tenant_id == uuid.UUID(tenant_id))
        )

        # Apply channel filter
        if channel != "all":
            channel_map = {
                "voice": Channel.VOICE,
                "chat": Channel.CHAT,
                "email": Channel.EMAIL,
            }
            if channel in channel_map:
                query = query.where(Conversation.channel == channel_map[channel])

        # Apply customer filter
        if customer_id:
            query = query.where(Conversation.customer_id == uuid.UUID(customer_id))

        # Apply status filter
        if status:
            status_map = {
                "active": ConversationStatus.ACTIVE,
                "waiting": ConversationStatus.WAITING,
                "resolved": ConversationStatus.RESOLVED,
                "escalated": ConversationStatus.ESCALATED,
                "abandoned": ConversationStatus.ABANDONED,
            }
            if status in status_map:
                query = query.where(Conversation.status == status_map[status])

        # Apply search (searches in metadata JSONB)
        if search:
            search_pattern = f"%{search.lower()}%"
            # Search in resolution_summary and metadata->transcript
            query = query.where(
                or_(
                    func.lower(Conversation.resolution_summary).contains(search.lower()),
                    func.lower(
                        Conversation.conversation_metadata["transcript"].astext
                    ).contains(search.lower()),
                    func.lower(
                        Conversation.conversation_metadata["summary"].astext
                    ).contains(search.lower()),
                )
            )

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0

        # Apply pagination and ordering
        query = query.order_by(Conversation.started_at.desc()).offset(offset).limit(limit)

        # Execute
        result = await db.execute(query)
        conversations = result.scalars().all()

        # Format results
        communications = []
        for conv in conversations:
            metadata = conv.conversation_metadata or {}

            comm = {
                "id": str(conv.id),
                "channel": conv.channel.value if isinstance(conv.channel, Channel) else conv.channel,
                "status": conv.status.value if isinstance(conv.status, ConversationStatus) else conv.status,
                "customer": None,
                "started_at": conv.started_at.isoformat() if conv.started_at else None,
                "ended_at": conv.ended_at.isoformat() if conv.ended_at else None,
                "duration_seconds": conv.duration_seconds or metadata.get("duration_seconds"),
                "summary": conv.resolution_summary or metadata.get("summary"),
                "current_agent": conv.current_agent,
            }

            # Add customer info
            if conv.customer:
                comm["customer"] = {
                    "id": str(conv.customer.id),
                    "name": conv.customer.full_name,
                    "email": conv.customer.email,
                    "phone": conv.customer.phone,
                }
            elif metadata.get("customer_phone") or metadata.get("customer_name"):
                comm["customer"] = {
                    "id": None,
                    "name": metadata.get("customer_name"),
                    "phone": metadata.get("customer_phone"),
                    "email": metadata.get("recipient_email"),
                }

            # Add channel-specific fields
            if conv.channel == Channel.VOICE:
                comm["recording_url"] = metadata.get("recording_url")
                comm["ended_reason"] = metadata.get("ended_reason")
                comm["has_transcript"] = bool(metadata.get("transcript"))
            elif conv.channel == Channel.EMAIL:
                comm["subject"] = metadata.get("subject")
                comm["recipient_email"] = metadata.get("recipient_email")

            communications.append(comm)

        return {
            "communications": communications,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    # -------------------------------------------------------------------------
    # Get Communication Details
    # -------------------------------------------------------------------------

    async def get_communication(
        self,
        db: AsyncSession,
        conversation_id: str,
    ) -> dict[str, Any] | None:
        """
        Get full details of a communication.

        Args:
            db: Database session
            conversation_id: Conversation ID

        Returns:
            Communication details or None
        """
        result = await db.execute(
            select(Conversation)
            .options(selectinload(Conversation.customer))
            .options(selectinload(Conversation.messages))
            .where(Conversation.id == uuid.UUID(conversation_id))
        )
        conv = result.scalar_one_or_none()

        if not conv:
            return None

        metadata = conv.conversation_metadata or {}

        # Sort messages by created_at
        messages = sorted(
            conv.messages,
            key=lambda m: m.created_at or datetime.min
        )

        communication = {
            "id": str(conv.id),
            "channel": conv.channel.value if isinstance(conv.channel, Channel) else conv.channel,
            "channel_session_id": conv.channel_session_id,
            "status": conv.status.value if isinstance(conv.status, ConversationStatus) else conv.status,
            "current_agent": conv.current_agent,
            "started_at": conv.started_at.isoformat() if conv.started_at else None,
            "ended_at": conv.ended_at.isoformat() if conv.ended_at else None,
            "duration_seconds": conv.duration_seconds or metadata.get("duration_seconds"),
            "resolution_summary": conv.resolution_summary,
            "resolved_by": conv.resolved_by,
            "satisfaction_score": conv.satisfaction_score,
            "feedback_text": conv.feedback_text,
            "customer": None,
            "messages": [
                {
                    "id": str(msg.id),
                    "role": msg.role.value if isinstance(msg.role, MessageRole) else msg.role,
                    "content": msg.content,
                    "agent_type": msg.agent_type,
                    "created_at": msg.created_at.isoformat() if msg.created_at else None,
                    "sentiment_score": msg.sentiment_score,
                    "frustration_score": msg.frustration_score,
                }
                for msg in messages
                if msg.role != MessageRole.SYSTEM
            ],
            "metadata": metadata,
        }

        # Add customer info
        if conv.customer:
            communication["customer"] = {
                "id": str(conv.customer.id),
                "name": conv.customer.full_name,
                "email": conv.customer.email,
                "phone": conv.customer.phone,
                "loyalty_tier": conv.customer.loyalty_tier,
            }

        # Add channel-specific fields
        if conv.channel == Channel.VOICE:
            communication["transcript"] = metadata.get("transcript")
            communication["summary"] = metadata.get("summary") or conv.resolution_summary
            communication["recording_url"] = metadata.get("recording_url")
            communication["ended_reason"] = metadata.get("ended_reason")
            communication["cost"] = metadata.get("cost")
            communication["outcome"] = metadata.get("outcome")
            communication["key_topics"] = metadata.get("key_topics", [])
        elif conv.channel == Channel.EMAIL:
            communication["subject"] = metadata.get("subject")
            communication["recipient_email"] = metadata.get("recipient_email")

        return communication

    # -------------------------------------------------------------------------
    # Grouped Communications (by Customer)
    # -------------------------------------------------------------------------

    async def list_communications_grouped(
        self,
        db: AsyncSession,
        tenant_id: str,
        channel: ChannelFilter = "all",
        status: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """
        List communications grouped by customer.

        Returns customers with their communication history, ordered by most recent interaction.

        Args:
            db: Database session
            tenant_id: Tenant ID
            channel: Filter by channel
            status: Filter by status
            search: Search in transcript/summary
            limit: Max customer results
            offset: Skip first N customers

        Returns:
            Dict with customer_groups list and total count
        """
        # First get all matching communications
        all_comms_result = await self.list_communications(
            db=db,
            tenant_id=tenant_id,
            channel=channel,
            status=status,
            search=search,
            limit=500,  # Get enough to group
            offset=0,
        )
        all_comms = all_comms_result["communications"]

        # Group by customer
        customer_groups: dict[str, dict] = {}

        for comm in all_comms:
            # Get customer identifier (id, phone, email, or name)
            customer = comm.get("customer") or {}
            customer_id = customer.get("id")
            customer_phone = customer.get("phone")
            customer_email = customer.get("email")
            customer_name = customer.get("name") or "Unknown Customer"

            # Create unique key for customer
            if customer_id:
                key = f"id:{customer_id}"
            elif customer_phone:
                key = f"phone:{customer_phone}"
            elif customer_email:
                key = f"email:{customer_email}"
            else:
                key = f"name:{customer_name}"

            if key not in customer_groups:
                customer_groups[key] = {
                    "customer_id": customer_id,
                    "customer_name": customer_name,
                    "customer_email": customer_email,
                    "customer_phone": customer_phone,
                    "communications": [],
                    "channel_counts": {"voice": 0, "chat": 0, "email": 0, "sms": 0},
                    "total_communications": 0,
                    "has_active": False,
                    "last_interaction": None,
                }

            group = customer_groups[key]
            group["communications"].append(comm)
            group["total_communications"] += 1

            # Track channel counts
            ch = comm.get("channel", "chat")
            if ch in group["channel_counts"]:
                group["channel_counts"][ch] += 1

            # Track if any are active
            if comm.get("status") == "active":
                group["has_active"] = True

            # Track last interaction
            comm_time = comm.get("started_at")
            if comm_time:
                if not group["last_interaction"] or comm_time > group["last_interaction"]:
                    group["last_interaction"] = comm_time

        # Convert to list and sort by last interaction
        groups_list = list(customer_groups.values())
        groups_list.sort(
            key=lambda g: g["last_interaction"] or "",
            reverse=True
        )

        # Apply pagination
        total = len(groups_list)
        paginated = groups_list[offset:offset + limit]

        return {
            "customer_groups": paginated,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    # -------------------------------------------------------------------------
    # Customer Communication History
    # -------------------------------------------------------------------------

    async def get_customer_history(
        self,
        db: AsyncSession,
        customer_id: str,
        tenant_id: str,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """
        Get communication history for a specific customer.

        Args:
            db: Database session
            customer_id: Customer ID
            tenant_id: Tenant ID
            limit: Max communications to return

        Returns:
            List of communications for this customer
        """
        result = await self.list_communications(
            db=db,
            tenant_id=tenant_id,
            customer_id=customer_id,
            limit=limit,
        )
        return result["communications"]


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_service: CommunicationService | None = None


def get_communication_service() -> CommunicationService:
    """Get the singleton communication service instance."""
    global _service
    if _service is None:
        _service = CommunicationService()
    return _service
