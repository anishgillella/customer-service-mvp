"""
VAPI Voice AI Integration Client.

Provides:
- Assistant creation and management
- Squad (multi-agent) configuration
- Outbound call initiation
- Webhook signature verification
"""

import hashlib
import hmac
import json
import logging
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class VoiceConfig:
    """ElevenLabs voice configuration."""

    provider: str = "11labs"
    voice_id: str = "rachel"  # Default friendly voice
    stability: float = 0.5
    similarity_boost: float = 0.75

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "voiceId": self.voice_id,
            "stability": self.stability,
            "similarityBoost": self.similarity_boost,
        }


@dataclass
class TranscriberConfig:
    """Deepgram transcription configuration."""

    provider: str = "deepgram"
    model: str = "nova-2"
    language: str = "en"
    smart_format: bool = True
    keywords: list[str] = field(default_factory=lambda: [
        "booking reference", "PNR", "flight number", "confirmation"
    ])

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "language": self.language,
            "smartFormat": self.smart_format,
            "keywords": self.keywords,
        }


@dataclass
class ToolDefinition:
    """VAPI tool/function definition."""

    name: str
    description: str
    parameters: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


@dataclass
class TransferDestination:
    """Where an assistant can transfer to."""

    assistant_name: str
    assistant_id: str
    message: str  # What to say during transfer
    description: str  # When to transfer

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "assistant",
            "assistantName": self.assistant_name,
            "assistantId": self.assistant_id,
            "message": self.message,
            "description": self.description,
        }


@dataclass
class AssistantConfig:
    """VAPI Assistant configuration."""

    name: str
    system_prompt: str
    first_message: str
    voice: VoiceConfig = field(default_factory=VoiceConfig)
    transcriber: TranscriberConfig = field(default_factory=TranscriberConfig)
    tools: list[ToolDefinition] = field(default_factory=list)
    model_provider: str = "openrouter"
    model_name: str = "anthropic/claude-3.5-sonnet"
    end_call_message: str = "Thank you for calling. Goodbye!"
    max_duration_seconds: int = 1800  # 30 minutes
    silence_timeout_seconds: int = 30
    response_delay_seconds: float = 0.5
    server_url: str = ""
    server_url_secret: str = ""

    def to_dict(self) -> dict[str, Any]:
        config = {
            "name": self.name,
            "model": {
                "provider": self.model_provider,
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": self.system_prompt}
                ],
            },
            "voice": self.voice.to_dict(),
            "transcriber": self.transcriber.to_dict(),
            "firstMessage": self.first_message,
            "endCallMessage": self.end_call_message,
            "maxDurationSeconds": self.max_duration_seconds,
            "silenceTimeoutSeconds": self.silence_timeout_seconds,
            "responseDelaySeconds": self.response_delay_seconds,
        }

        if self.tools:
            config["model"]["tools"] = [t.to_dict() for t in self.tools]

        if self.server_url:
            config["serverUrl"] = self.server_url
        if self.server_url_secret:
            config["serverUrlSecret"] = self.server_url_secret

        return config


@dataclass
class SquadMember:
    """A member of the VAPI squad."""

    assistant_id: str
    assistant_name: str
    destinations: list[TransferDestination] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "assistantId": self.assistant_id,
            "assistantName": self.assistant_name,
            "assistantDestinations": [d.to_dict() for d in self.destinations],
        }


@dataclass
class SquadConfig:
    """VAPI Squad configuration."""

    name: str
    members: list[SquadMember]
    member_overrides: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        config = {
            "name": self.name,
            "members": [m.to_dict() for m in self.members],
        }
        if self.member_overrides:
            config["memberOverrides"] = self.member_overrides
        return config


class VAPIError(Exception):
    """VAPI API error."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        response: dict | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.response = response


class VAPIClient:
    """
    VAPI API client.

    Handles:
    - Assistant CRUD
    - Squad management
    - Call initiation
    - Webhook verification
    """

    BASE_URL = "https://api.vapi.ai"

    def __init__(self, api_key: str | None = None):
        """
        Initialize VAPI client.

        Args:
            api_key: VAPI API key. If not provided, uses settings.
        """
        self.api_key = api_key or settings.vapi_api_key
        self.webhook_secret = settings.vapi_webhook_secret
        self._client: httpx.AsyncClient | None = None

        if not self.api_key:
            logger.warning("VAPI API key not configured")

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=30.0,
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def verify_webhook_signature(self, body: bytes, signature: str) -> bool:
        """
        Verify VAPI webhook signature.

        Args:
            body: Raw request body
            signature: X-Vapi-Signature header value

        Returns:
            True if signature is valid
        """
        if not self.webhook_secret:
            logger.warning("VAPI webhook secret not configured, skipping verification")
            return True

        expected = hmac.new(
            self.webhook_secret.encode(),
            body,
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(signature or "", expected)

    # -------------------------------------------------------------------------
    # Assistant Management
    # -------------------------------------------------------------------------

    async def create_assistant(self, config: AssistantConfig) -> dict[str, Any]:
        """
        Create a new VAPI assistant.

        Args:
            config: Assistant configuration

        Returns:
            Created assistant data including ID
        """
        client = await self._get_client()

        try:
            response = await client.post("/assistant", json=config.to_dict())
            response.raise_for_status()
            data = response.json()
            logger.info(f"Created assistant: {data.get('id')}")
            return data

        except httpx.HTTPStatusError as e:
            error_body = e.response.json() if e.response.content else {}
            raise VAPIError(
                f"Failed to create assistant: {e.response.status_code}",
                status_code=e.response.status_code,
                response=error_body,
            ) from e

    async def get_assistant(self, assistant_id: str) -> dict[str, Any]:
        """Get an assistant by ID."""
        client = await self._get_client()

        try:
            response = await client.get(f"/assistant/{assistant_id}")
            response.raise_for_status()
            return response.json()

        except httpx.HTTPStatusError as e:
            raise VAPIError(
                f"Failed to get assistant: {e.response.status_code}",
                status_code=e.response.status_code,
            ) from e

    async def update_assistant(
        self,
        assistant_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        """Update an assistant."""
        client = await self._get_client()

        try:
            response = await client.patch(
                f"/assistant/{assistant_id}",
                json=updates,
            )
            response.raise_for_status()
            return response.json()

        except httpx.HTTPStatusError as e:
            raise VAPIError(
                f"Failed to update assistant: {e.response.status_code}",
                status_code=e.response.status_code,
            ) from e

    async def delete_assistant(self, assistant_id: str) -> None:
        """Delete an assistant."""
        client = await self._get_client()

        try:
            response = await client.delete(f"/assistant/{assistant_id}")
            response.raise_for_status()
            logger.info(f"Deleted assistant: {assistant_id}")

        except httpx.HTTPStatusError as e:
            raise VAPIError(
                f"Failed to delete assistant: {e.response.status_code}",
                status_code=e.response.status_code,
            ) from e

    # -------------------------------------------------------------------------
    # Squad Management
    # -------------------------------------------------------------------------

    async def create_squad(self, config: SquadConfig) -> dict[str, Any]:
        """
        Create a new VAPI squad.

        Args:
            config: Squad configuration

        Returns:
            Created squad data including ID
        """
        client = await self._get_client()

        try:
            response = await client.post("/squad", json=config.to_dict())
            response.raise_for_status()
            data = response.json()
            logger.info(f"Created squad: {data.get('id')}")
            return data

        except httpx.HTTPStatusError as e:
            error_body = e.response.json() if e.response.content else {}
            raise VAPIError(
                f"Failed to create squad: {e.response.status_code}",
                status_code=e.response.status_code,
                response=error_body,
            ) from e

    async def get_squad(self, squad_id: str) -> dict[str, Any]:
        """Get a squad by ID."""
        client = await self._get_client()

        try:
            response = await client.get(f"/squad/{squad_id}")
            response.raise_for_status()
            return response.json()

        except httpx.HTTPStatusError as e:
            raise VAPIError(
                f"Failed to get squad: {e.response.status_code}",
                status_code=e.response.status_code,
            ) from e

    # -------------------------------------------------------------------------
    # Call Management
    # -------------------------------------------------------------------------

    async def start_outbound_call(
        self,
        phone_number: str,
        assistant_id: str | None = None,
        squad_id: str | None = None,
        phone_number_id: str | None = None,
        customer_data: dict[str, Any] | None = None,
        assistant_overrides: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Initiate an outbound call.

        Args:
            phone_number: Customer phone number (E.164 format)
            assistant_id: Assistant to use (or squad_id)
            squad_id: Squad to use (or assistant_id)
            phone_number_id: VAPI phone number ID to call from
            customer_data: Customer context data (name goes to customer, rest to variableValues)
            assistant_overrides: Override assistant settings

        Returns:
            Call data including ID
        """
        if not assistant_id and not squad_id:
            raise ValueError("Either assistant_id or squad_id must be provided")

        client = await self._get_client()

        # Build customer object - VAPI only accepts: number, name, extension
        customer = {"number": phone_number}

        # Extract customer name if provided (VAPI accepts 'name' in customer object)
        if customer_data:
            if "customer_name" in customer_data:
                customer["name"] = customer_data["customer_name"]
            elif "name" in customer_data:
                customer["name"] = customer_data["name"]

        body: dict[str, Any] = {
            "customer": customer,
        }

        if phone_number_id:
            body["phoneNumberId"] = phone_number_id
        if assistant_id:
            body["assistantId"] = assistant_id
        if squad_id:
            body["squadId"] = squad_id

        # Put context data in assistantOverrides.variableValues (not in customer object)
        if customer_data or assistant_overrides:
            overrides = assistant_overrides.copy() if assistant_overrides else {}

            # Add context as variable values that the assistant can use
            if customer_data:
                variable_values = overrides.get("variableValues", {})
                for key, value in customer_data.items():
                    if key not in ("customer_name", "name"):  # Already handled above
                        variable_values[key] = value
                if variable_values:
                    overrides["variableValues"] = variable_values

            if overrides:
                body["assistantOverrides"] = overrides

        try:
            logger.info(f"Starting outbound call with body: {body}")
            response = await client.post("/call", json=body)
            response.raise_for_status()
            data = response.json()
            logger.info(f"Started outbound call: {data.get('id')}")
            return data

        except httpx.HTTPStatusError as e:
            error_body = {}
            try:
                error_body = e.response.json() if e.response.content else {}
            except Exception:
                error_body = {"raw": e.response.text}

            logger.error(f"VAPI outbound call failed: {e.response.status_code}")
            logger.error(f"VAPI error response: {error_body}")
            logger.error(f"Request body was: {body}")

            raise VAPIError(
                f"Failed to start call: {e.response.status_code} - {error_body}",
                status_code=e.response.status_code,
                response=error_body,
            ) from e

    async def get_call(self, call_id: str) -> dict[str, Any]:
        """Get call details by ID."""
        client = await self._get_client()

        try:
            response = await client.get(f"/call/{call_id}")
            response.raise_for_status()
            return response.json()

        except httpx.HTTPStatusError as e:
            raise VAPIError(
                f"Failed to get call: {e.response.status_code}",
                status_code=e.response.status_code,
            ) from e

    async def end_call(self, call_id: str) -> dict[str, Any]:
        """End an active call."""
        client = await self._get_client()

        try:
            response = await client.post(f"/call/{call_id}/end")
            response.raise_for_status()
            return response.json()

        except httpx.HTTPStatusError as e:
            # If call is already ended or not found, return gracefully
            if e.response.status_code in (400, 404):
                # Try to get call status to return current state
                try:
                    call_data = await self.get_call(call_id)
                    return {
                        "status": call_data.get("status", "ended"),
                        "already_ended": True,
                        "call_id": call_id,
                    }
                except Exception:
                    return {
                        "status": "ended",
                        "already_ended": True,
                        "call_id": call_id,
                    }

            raise VAPIError(
                f"Failed to end call: {e.response.status_code}",
                status_code=e.response.status_code,
            ) from e


# -----------------------------------------------------------------------------
# Tool Definitions for VAPI Assistants
# -----------------------------------------------------------------------------

def get_vapi_tools() -> list[ToolDefinition]:
    """
    Get tool definitions for VAPI assistants.

    These mirror the tools in app/agents/tools/ but formatted for VAPI.
    """
    return [
        ToolDefinition(
            name="get_flight_status",
            description="Get real-time status of a flight including delays, gate information, and estimated times",
            parameters={
                "type": "object",
                "properties": {
                    "flight_number": {
                        "type": "string",
                        "description": "Flight number like AA123 or BA456",
                    },
                    "date": {
                        "type": "string",
                        "description": "Flight date in YYYY-MM-DD format",
                    },
                },
                "required": ["flight_number", "date"],
            },
        ),
        ToolDefinition(
            name="lookup_booking",
            description="Look up a booking by PNR (booking reference) and last name",
            parameters={
                "type": "object",
                "properties": {
                    "pnr": {
                        "type": "string",
                        "description": "6-character booking reference",
                    },
                    "last_name": {
                        "type": "string",
                        "description": "Last name on the booking",
                    },
                },
                "required": ["pnr", "last_name"],
            },
        ),
        ToolDefinition(
            name="search_flights",
            description="Search for available flights between two airports",
            parameters={
                "type": "object",
                "properties": {
                    "origin": {
                        "type": "string",
                        "description": "Origin airport code (e.g., JFK)",
                    },
                    "destination": {
                        "type": "string",
                        "description": "Destination airport code (e.g., LAX)",
                    },
                    "date": {
                        "type": "string",
                        "description": "Travel date in YYYY-MM-DD format",
                    },
                },
                "required": ["origin", "destination", "date"],
            },
        ),
        ToolDefinition(
            name="modify_booking",
            description="Modify an existing booking (change date or route)",
            parameters={
                "type": "object",
                "properties": {
                    "pnr": {
                        "type": "string",
                        "description": "Booking reference to modify",
                    },
                    "new_date": {
                        "type": "string",
                        "description": "New travel date if changing",
                    },
                    "new_flight": {
                        "type": "string",
                        "description": "New flight number if changing",
                    },
                },
                "required": ["pnr"],
            },
        ),
        ToolDefinition(
            name="cancel_booking",
            description="Cancel a booking and process refund",
            parameters={
                "type": "object",
                "properties": {
                    "pnr": {
                        "type": "string",
                        "description": "Booking reference to cancel",
                    },
                    "reason": {
                        "type": "string",
                        "description": "Reason for cancellation",
                    },
                },
                "required": ["pnr"],
            },
        ),
        ToolDefinition(
            name="search_knowledge_base",
            description="Search the knowledge base for policies, FAQs, and procedures",
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query",
                    },
                },
                "required": ["query"],
            },
        ),
        ToolDefinition(
            name="escalate_to_human",
            description="Escalate to a human agent and create a support ticket",
            parameters={
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Reason for escalation",
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "urgent"],
                        "description": "Ticket priority",
                    },
                    "summary": {
                        "type": "string",
                        "description": "Summary of the issue",
                    },
                },
                "required": ["reason", "summary"],
            },
        ),
        ToolDefinition(
            name="transfer_to_complaints",
            description=(
                "Transfer the call to the complaints specialist. "
                "IMPORTANT: Before using this tool, you MUST first ask the customer if they would "
                "like to be transferred. Say something like: 'I'd like to connect you with our "
                "customer care specialist who can better assist with your concern. Is that okay?' "
                "Only call this tool AFTER the customer agrees to the transfer."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Brief reason for transfer",
                    },
                },
                "required": ["reason"],
            },
        ),
        ToolDefinition(
            name="transfer_to_vip",
            description=(
                "Transfer the call to VIP concierge for premium customers. "
                "IMPORTANT: Before using this tool, you MUST first inform the customer and ask "
                "if they'd like to be transferred. Say something like: 'As a valued member, I'd "
                "like to connect you with your dedicated VIP concierge for personalized service. "
                "Would you like me to transfer you?' Only call this tool AFTER the customer agrees."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "Brief reason for transfer",
                    },
                },
                "required": ["reason"],
            },
        ),
        ToolDefinition(
            name="send_email",
            description=(
                "Send an email to the customer. Use this when the customer asks you to "
                "send them information via email, such as flight details, booking "
                "confirmation, or any other information discussed during the call."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "subject": {
                        "type": "string",
                        "description": "Email subject line",
                    },
                    "body": {
                        "type": "string",
                        "description": "Email body content (can include details discussed)",
                    },
                    "email_type": {
                        "type": "string",
                        "enum": ["flight_status", "booking_confirmation", "itinerary", "general"],
                        "description": "Type of email to send",
                    },
                },
                "required": ["subject", "body"],
            },
        ),
        ToolDefinition(
            name="get_customer_email",
            description=(
                "Get the customer's email address. Use this before sending an email "
                "if you don't already have their email address."
            ),
            parameters={
                "type": "object",
                "properties": {},
                "required": [],
            },
        ),
        ToolDefinition(
            name="get_seat_map",
            description=(
                "Get available seats on a flight for seat selection. Shows seat map "
                "with available and occupied seats. Use this when a customer wants "
                "to choose or change their seat."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "pnr": {
                        "type": "string",
                        "description": "6-character booking reference (PNR)",
                    },
                    "segment_id": {
                        "type": "string",
                        "description": "Flight segment ID (usually 'seg_1' for the first flight)",
                    },
                },
                "required": ["pnr"],
            },
        ),
        ToolDefinition(
            name="select_seat",
            description=(
                "Select or change a seat for a passenger on a booking. Use this after "
                "showing available seats from get_seat_map. Requires the PNR and desired seat."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "pnr": {
                        "type": "string",
                        "description": "6-character booking reference (PNR)",
                    },
                    "seat": {
                        "type": "string",
                        "description": "Desired seat (e.g., '12A', '23F')",
                    },
                    "passenger_id": {
                        "type": "string",
                        "description": "Passenger ID (usually 'pax_1')",
                    },
                    "segment_id": {
                        "type": "string",
                        "description": "Flight segment ID",
                    },
                },
                "required": ["pnr", "seat"],
            },
        ),
    ]


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_client: VAPIClient | None = None


def get_vapi_client() -> VAPIClient:
    """Get the singleton VAPI client instance."""
    global _client
    if _client is None:
        _client = VAPIClient()
    return _client
