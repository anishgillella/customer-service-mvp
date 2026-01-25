"""
Voice Channel Handler - VAPI Integration.

Handles:
- Inbound call processing via webhooks
- Outbound call initiation
- Tool execution during calls
- Transcript logging
- Call end reporting
"""

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.channels.base import (
    Channel,
    ChannelHandler,
    ChannelResponse,
    Direction,
    UnifiedMessage,
)
from app.integrations.vapi import get_vapi_client, VAPIClient
from app.agents.orchestrator import get_orchestrator
from app.agents.base import CustomerInfo, TenantInfo
from app.core.config import settings
from app.channels.call_events import get_call_event_manager

logger = logging.getLogger(__name__)


@dataclass
class CallContext:
    """Context for an active voice call."""

    call_id: str
    conversation_id: str
    tenant_id: str
    customer_phone: str
    customer_id: str | None = None
    customer_name: str | None = None
    started_at: datetime = field(default_factory=datetime.utcnow)
    current_agent: str = "main_support"
    transcript: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class VoiceChannelHandler(ChannelHandler):
    """
    Voice channel handler using VAPI.

    Processes webhook events from VAPI and executes tools.
    """

    def __init__(self):
        self._vapi: VAPIClient = get_vapi_client()
        self._active_calls: dict[str, CallContext] = {}

    @property
    def channel_type(self) -> Channel:
        return Channel.VOICE

    async def receive_message(self, raw_data: Any) -> UnifiedMessage:
        """
        Convert VAPI webhook payload to UnifiedMessage.

        Args:
            raw_data: VAPI webhook payload

        Returns:
            UnifiedMessage from transcript
        """
        message_type = raw_data.get("message", {}).get("type")
        call_data = raw_data.get("message", {}).get("call", {})
        call_id = call_data.get("id", "")

        # Get or create call context
        context = self._get_or_create_call_context(raw_data)

        if message_type == "transcript":
            # Real-time transcript update
            transcript = raw_data.get("message", {}).get("transcript", "")
            role = raw_data.get("message", {}).get("role", "user")

            return UnifiedMessage(
                id=str(uuid.uuid4()),
                conversation_id=context.conversation_id,
                tenant_id=context.tenant_id,
                channel=Channel.VOICE,
                direction=Direction.INBOUND if role == "user" else Direction.OUTBOUND,
                customer_id=context.customer_id,
                customer_identifier=context.customer_phone,
                content=transcript,
                content_type="audio_transcript",
                metadata={
                    "call_id": call_id,
                    "role": role,
                    "event_type": message_type,
                },
            )

        elif message_type == "function-call":
            # Tool/function call request
            function_call = raw_data.get("message", {}).get("functionCall", {})

            return UnifiedMessage(
                id=str(uuid.uuid4()),
                conversation_id=context.conversation_id,
                tenant_id=context.tenant_id,
                channel=Channel.VOICE,
                direction=Direction.INBOUND,
                customer_id=context.customer_id,
                customer_identifier=context.customer_phone,
                content=json.dumps(function_call),
                content_type="function_call",
                metadata={
                    "call_id": call_id,
                    "function_name": function_call.get("name"),
                    "function_id": function_call.get("id"),
                    "event_type": message_type,
                },
            )

        else:
            # Other event types
            return UnifiedMessage(
                id=str(uuid.uuid4()),
                conversation_id=context.conversation_id,
                tenant_id=context.tenant_id,
                channel=Channel.VOICE,
                direction=Direction.INBOUND,
                customer_id=context.customer_id,
                customer_identifier=context.customer_phone,
                content=json.dumps(raw_data),
                content_type="event",
                metadata={
                    "call_id": call_id,
                    "event_type": message_type,
                },
            )

    async def send_response(
        self,
        message: UnifiedMessage,
        response: ChannelResponse,
    ) -> bool:
        """
        Send a response in a voice call.

        For voice, responses are handled by VAPI directly.
        This is used for returning tool results.
        """
        # Voice responses are returned via webhook response, not sent separately
        return True

    async def format_response(
        self,
        content: str,
        rich_content: dict[str, Any] | None = None,
    ) -> ChannelResponse:
        """
        Format a response for voice.

        Voice responses should be conversational and clear.
        """
        # Remove markdown formatting for voice
        spoken_content = content
        spoken_content = spoken_content.replace("**", "")
        spoken_content = spoken_content.replace("*", "")
        spoken_content = spoken_content.replace("- ", "")
        spoken_content = spoken_content.replace("\n", " ")

        return ChannelResponse(
            content=spoken_content,
            content_type="text",
            metadata={"original_rich_content": rich_content},
        )

    # -------------------------------------------------------------------------
    # Call Context Management
    # -------------------------------------------------------------------------

    def _get_or_create_call_context(self, payload: dict[str, Any]) -> CallContext:
        """Get or create call context from webhook payload."""
        call_data = payload.get("message", {}).get("call", {})
        call_id = call_data.get("id", "")

        if call_id in self._active_calls:
            return self._active_calls[call_id]

        # Create new context (for inbound calls or if context wasn't stored)
        customer = call_data.get("customer", {})
        phone_number = customer.get("number", "")

        # Use default_tenant_id from settings (should be a valid UUID)
        # This is used for inbound calls where tenant cannot be derived
        tenant_id = settings.default_tenant_id
        if not tenant_id:
            logger.warning(
                f"No default_tenant_id configured for inbound call {call_id}. "
                "Set DEFAULT_TENANT_ID in environment to enable database storage."
            )
            tenant_id = "no-tenant-configured"

        context = CallContext(
            call_id=call_id,
            conversation_id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            customer_phone=phone_number,
            customer_name=customer.get("name"),
            metadata={
                "assistant_id": call_data.get("assistantId"),
                "squad_id": call_data.get("squadId"),
                "type": call_data.get("type"),  # 'inboundPhoneCall', 'outboundPhoneCall'
            },
        )

        self._active_calls[call_id] = context
        logger.info(f"Created call context for {call_id} with tenant_id={tenant_id}")
        return context

    def get_call_context(self, call_id: str) -> CallContext | None:
        """Get call context by call ID."""
        return self._active_calls.get(call_id)

    def end_call(self, call_id: str) -> CallContext | None:
        """End a call and remove context."""
        context = self._active_calls.pop(call_id, None)
        if context:
            logger.info(f"Ended call context for {call_id}")
        return context

    # -------------------------------------------------------------------------
    # Webhook Event Handlers
    # -------------------------------------------------------------------------

    async def handle_webhook(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Main webhook handler - routes to specific handlers.

        Args:
            payload: VAPI webhook payload

        Returns:
            Response to return to VAPI
        """
        event_type = payload.get("message", {}).get("type")

        handlers = {
            "function-call": self._handle_function_call,
            "transcript": self._handle_transcript,
            "end-of-call-report": self._handle_call_end,
            "assistant-request": self._handle_assistant_request,
            "hang": self._handle_hang,
            "speech-update": self._handle_speech_update,
            "status-update": self._handle_status_update,
        }

        handler = handlers.get(event_type)
        if handler:
            try:
                return await handler(payload)
            except Exception as e:
                logger.exception(f"Error handling {event_type}: {e}")
                return {"status": "error", "message": str(e)}

        logger.debug(f"Unhandled event type: {event_type}")
        return {"status": "ok"}

    async def _handle_function_call(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Handle tool/function call from VAPI.

        Executes the requested tool and returns the result.
        """
        call_data = payload.get("message", {}).get("call", {})
        call_id = call_data.get("id")
        function_call = payload.get("message", {}).get("functionCall", {})

        function_name = function_call.get("name")
        function_id = function_call.get("id")
        parameters = function_call.get("parameters", {})

        logger.info(f"Function call: {function_name} with params {parameters}")

        # Get call context
        context = self.get_call_context(call_id)

        try:
            # Execute the tool
            result = await self._execute_tool(function_name, parameters, context)

            return {
                "results": [
                    {
                        "toolCallId": function_id,
                        "result": json.dumps(result),
                    }
                ]
            }

        except Exception as e:
            logger.exception(f"Tool execution failed: {function_name}")
            return {
                "results": [
                    {
                        "toolCallId": function_id,
                        "error": str(e),
                    }
                ]
            }

    async def _execute_tool(
        self,
        name: str,
        params: dict[str, Any],
        context: CallContext | None,
    ) -> dict[str, Any]:
        """
        Execute a tool by name.

        Routes to the appropriate tool from app/agents/tools/.
        """
        # Import tools lazily to avoid circular imports
        from app.agents.tools import (
            get_flight_status,
            lookup_booking,
            search_flights,
            modify_booking,
            cancel_booking,
            search_knowledge_base,
            escalate_to_human,
            get_seat_map,
            select_seat,
            send_email,
            get_customer_email,
        )
        from app.agents.base import ToolContext, TenantInfo, CustomerInfo

        # Build tool context
        tenant = TenantInfo(
            id=context.tenant_id if context else "default",
            name="SkyWay Airlines",
            company_type="airline",
            support_email="support@skyway.com",
            support_phone="1-800-SKY-WAYS",
        )

        tool_context = ToolContext(
            conversation_id=context.conversation_id if context else "",
            tenant=tenant,
            customer_id=context.customer_id if context else None,
            booking_pnr=None,
            channel="voice",
        )

        # Tool mapping
        tools = {
            "get_flight_status": get_flight_status,
            "lookup_booking": lookup_booking,
            "search_flights": search_flights,
            "modify_booking": modify_booking,
            "cancel_booking": cancel_booking,
            "search_knowledge_base": search_knowledge_base,
            "escalate_to_human": escalate_to_human,
            "get_seat_map": get_seat_map,
            "select_seat": select_seat,
            "send_email": send_email,
            "get_customer_email": get_customer_email,
            "transfer_to_complaints": self._handle_transfer_to_complaints,
            "transfer_to_vip": self._handle_transfer_to_vip,
        }

        tool_func = tools.get(name)
        if not tool_func:
            raise ValueError(f"Unknown tool: {name}")

        # Execute tool
        if name.startswith("transfer_to_"):
            # Transfer tools need special handling
            return await tool_func(params, context)
        else:
            return await tool_func(tool_context, **params)

    async def _handle_transfer_to_complaints(
        self,
        params: dict[str, Any],
        context: CallContext | None,
    ) -> dict[str, Any]:
        """Handle transfer to complaints agent."""
        reason = params.get("reason", "Customer requested")

        if context:
            context.current_agent = "complaints"
            logger.info(f"Transferring call {context.call_id} to complaints: {reason}")

        return {
            "status": "transferred",
            "to": "complaints",
            "reason": reason,
            "message": "Transferring you to our customer care specialist.",
        }

    async def _handle_transfer_to_vip(
        self,
        params: dict[str, Any],
        context: CallContext | None,
    ) -> dict[str, Any]:
        """Handle transfer to VIP concierge."""
        reason = params.get("reason", "VIP customer")

        if context:
            context.current_agent = "vip_concierge"
            logger.info(f"Transferring call {context.call_id} to VIP: {reason}")

        return {
            "status": "transferred",
            "to": "vip_concierge",
            "reason": reason,
            "message": "Transferring you to your personal concierge.",
        }

    async def _handle_transcript(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Handle real-time transcript updates."""
        call_data = payload.get("message", {}).get("call", {})
        call_id = call_data.get("id")
        transcript = payload.get("message", {}).get("transcript", "")
        role = payload.get("message", {}).get("role", "user")

        # Get context and store transcript
        context = self.get_call_context(call_id)
        if context:
            context.transcript.append({
                "role": role,
                "content": transcript,
                "timestamp": datetime.utcnow().isoformat(),
            })

        # Could analyze sentiment here for real-time escalation
        if role == "user":
            # Quick sentiment check (in production, use LLM)
            frustration_keywords = [
                "frustrated", "angry", "ridiculous", "terrible",
                "compensation", "sue", "lawyer", "complaint"
            ]
            if any(kw in transcript.lower() for kw in frustration_keywords):
                logger.warning(f"Frustration detected in call {call_id}")

        return {"status": "ok"}

    async def _handle_call_end(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Handle end-of-call report."""
        report = payload.get("message", {})
        call_data = report.get("call", {})
        call_id = call_data.get("id")

        # Extract call data
        call_record = {
            "call_id": call_id,
            "startedAt": report.get("startedAt"),
            "endedAt": report.get("endedAt"),
            "durationSeconds": report.get("durationSeconds"),
            "cost": report.get("cost"),
            "endedReason": report.get("endedReason"),
            "transcript": report.get("transcript"),
            "summary": report.get("summary"),
            "recordingUrl": report.get("recordingUrl"),
            "call": call_data,
        }

        logger.info(
            f"Call {call_id} ended: {call_record['durationSeconds']}s, "
            f"reason={call_record['endedReason']}, cost=${call_record.get('cost', 0)}"
        )

        # Clean up context and get call context data
        context = self.end_call(call_id)

        # Broadcast call ended event to SSE subscribers
        event_manager = get_call_event_manager()
        await event_manager.publish_call_ended(
            call_id=call_id,
            ended_reason=call_record.get("endedReason"),
            duration_seconds=call_record.get("durationSeconds"),
            transcript=call_record.get("transcript"),
            summary=call_record.get("summary"),
            recording_url=call_record.get("recordingUrl"),
            cost=call_record.get("cost"),
        )

        # Save call to database
        await self._save_call_to_database(call_id, call_record, context)

        return {"status": "processed"}

    async def _save_call_to_database(
        self,
        call_id: str,
        call_data: dict[str, Any],
        context: CallContext | None,
    ) -> None:
        """
        Save call data to database for communication history.

        Args:
            call_id: VAPI call ID
            call_data: Call data from end-of-call report
            context: Call context with transcript history
        """
        try:
            from app.core.database import async_session_maker
            from app.services.communication import get_communication_service

            # Determine tenant_id
            tenant_id = context.tenant_id if context else "default"

            # Build context data from call context
            context_data = {}
            if context:
                context_data = {
                    "customer_phone": context.customer_phone,
                    "customer_name": context.customer_name,
                    "customer_id": context.customer_id,
                    "current_agent": context.current_agent,
                    "transcript": context.transcript,  # List of transcript entries
                    "conversation_id": context.conversation_id,
                }

            # Get communication service and save
            comm_service = get_communication_service()

            async with async_session_maker() as db:
                await comm_service.save_voice_call(
                    db=db,
                    call_id=call_id,
                    tenant_id=tenant_id,
                    call_data=call_data,
                    context_data=context_data,
                )

            logger.info(f"Saved call {call_id} to communication history")

        except Exception as e:
            # Don't fail the webhook response if DB save fails
            logger.exception(f"Failed to save call {call_id} to database: {e}")

    async def _handle_assistant_request(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Handle dynamic assistant configuration request."""
        # This is called when VAPI needs assistant configuration
        # Can be used for dynamic assistant selection

        call_data = payload.get("message", {}).get("call", {})
        phone_number = call_data.get("customer", {}).get("number", "")

        # Could look up customer by phone number and select appropriate assistant
        logger.info(f"Assistant request for {phone_number}")

        # Return default assistant or squad
        if settings.vapi_squad_id:
            return {"squadId": settings.vapi_squad_id}
        elif settings.vapi_main_assistant_id:
            return {"assistantId": settings.vapi_main_assistant_id}

        return {"status": "ok"}

    async def _handle_hang(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Handle call hang/disconnect event."""
        call_data = payload.get("message", {}).get("call", {})
        call_id = call_data.get("id")

        logger.info(f"Call {call_id} hung up")
        self.end_call(call_id)

        # Broadcast hang event to SSE subscribers
        event_manager = get_call_event_manager()
        await event_manager.publish_call_ended(
            call_id=call_id,
            ended_reason="hang",
        )

        return {"status": "ok"}

    async def _handle_speech_update(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Handle speech status updates (started/stopped speaking)."""
        # Could be used for interruption handling
        return {"status": "ok"}

    async def _handle_status_update(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Handle call status updates."""
        call_data = payload.get("message", {}).get("call", {})
        call_id = call_data.get("id")
        status = payload.get("message", {}).get("status")

        logger.info(f"Call {call_id} status update: {status}")

        # Broadcast status update to SSE subscribers
        event_manager = get_call_event_manager()
        is_active = status not in ("ended", "failed")
        await event_manager.publish_call_status(
            call_id=call_id,
            status=status,
            is_active=is_active,
        )

        return {"status": "ok"}

    # -------------------------------------------------------------------------
    # Outbound Calls
    # -------------------------------------------------------------------------

    async def initiate_outbound_call(
        self,
        phone_number: str,
        reason: str,
        context_data: dict[str, Any],
        tenant_id: str = "default",
    ) -> dict[str, Any]:
        """
        Initiate an outbound call to a customer.

        Args:
            phone_number: Customer phone (E.164 format)
            reason: Reason for call (e.g., "flight_delay", "proactive_support")
            context_data: Context to pass to the assistant
            tenant_id: Tenant identifier

        Returns:
            Call data from VAPI
        """
        # Validate and normalize phone number to E.164 format
        # Remove any non-digit characters except +
        cleaned = "".join(c for c in phone_number if c.isdigit() or c == "+")

        if not cleaned.startswith("+"):
            # If 10 digits, assume US number and add +1
            if len(cleaned) == 10:
                cleaned = f"+1{cleaned}"
                logger.info(f"Assumed US number, formatted as: {cleaned}")
            # If 11 digits starting with 1, add +
            elif len(cleaned) == 11 and cleaned.startswith("1"):
                cleaned = f"+{cleaned}"
                logger.info(f"Added + prefix: {cleaned}")
            else:
                cleaned = f"+{cleaned}"
                logger.warning(f"Added + prefix, please verify format: {cleaned}")

        phone_number = cleaned

        # Validate E.164 format (should be + followed by 10-15 digits)
        digits_only = phone_number[1:] if phone_number.startswith("+") else phone_number
        if not (10 <= len(digits_only) <= 15 and digits_only.isdigit()):
            raise ValueError(
                f"Invalid phone number format: {phone_number}. "
                f"Must be E.164 format (e.g., +14155551234 for US)"
            )

        # Log configuration for debugging
        logger.info(f"Outbound call configuration:")
        logger.info(f"  - phone_number: {phone_number}")
        logger.info(f"  - vapi_phone_number_id: {settings.vapi_phone_number_id}")
        logger.info(f"  - vapi_squad_id: {settings.vapi_squad_id}")
        logger.info(f"  - vapi_main_assistant_id: {settings.vapi_main_assistant_id}")

        # Generate first message based on reason
        first_message = self._generate_first_message(reason, context_data)

        # Determine squad or assistant
        squad_id = settings.vapi_squad_id if settings.vapi_squad_id else None
        assistant_id = settings.vapi_main_assistant_id if not squad_id else None

        if not squad_id and not assistant_id:
            raise ValueError("No squad_id or assistant_id configured for VAPI")

        if not settings.vapi_phone_number_id:
            raise ValueError("No vapi_phone_number_id configured - needed for outbound calls")

        # Start call
        call = await self._vapi.start_outbound_call(
            phone_number=phone_number,
            squad_id=squad_id,
            assistant_id=assistant_id,
            phone_number_id=settings.vapi_phone_number_id,
            customer_data=context_data,
            assistant_overrides={"firstMessage": first_message} if first_message else None,
        )

        call_id = call.get("id")
        logger.info(f"Initiated outbound call to {phone_number}: {call_id}")

        # Store call context with correct tenant_id for webhook processing
        if call_id:
            context = CallContext(
                call_id=call_id,
                conversation_id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                customer_phone=phone_number,
                customer_name=context_data.get("customer_name"),
                metadata={
                    "assistant_id": assistant_id,
                    "squad_id": squad_id,
                    "type": "outboundPhoneCall",
                    "reason": reason,
                },
            )
            self._active_calls[call_id] = context
            logger.info(f"Stored call context for {call_id} with tenant_id={tenant_id}")

        return call

    def _generate_first_message(
        self,
        reason: str,
        context: dict[str, Any],
    ) -> str | None:
        """Generate personalized first message for outbound call."""
        templates = {
            "flight_delay": (
                f"Hello, this is calling from {context.get('airline', 'SkyWay Airlines')} "
                f"regarding your flight {context.get('flight_number', '')}. "
                f"I'm calling to let you know about a schedule change."
            ),
            "flight_cancellation": (
                f"Hello, this is {context.get('airline', 'SkyWay Airlines')} calling about "
                f"an important update to your flight {context.get('flight_number', '')}."
            ),
            "rebooking_offer": (
                f"Hello, this is {context.get('airline', 'SkyWay Airlines')}. We have some "
                f"alternative options available for your disrupted travel."
            ),
            "proactive_support": (
                f"Hello, this is {context.get('airline', 'SkyWay Airlines')} calling with "
                f"an update about your booking."
            ),
        }

        return templates.get(reason)


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_handler: VoiceChannelHandler | None = None


def get_voice_handler() -> VoiceChannelHandler:
    """Get the singleton voice handler instance."""
    global _handler
    if _handler is None:
        _handler = VoiceChannelHandler()
    return _handler
