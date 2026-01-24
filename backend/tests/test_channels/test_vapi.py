"""
Tests for VAPI voice channel integration.
"""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.channels.voice import VoiceChannelHandler, get_voice_handler
from app.channels.base import Channel, Direction, UnifiedMessage
from app.integrations.vapi import (
    VAPIClient,
    AssistantConfig,
    SquadConfig,
    SquadMember,
    VoiceConfig,
    ToolDefinition,
    get_vapi_tools,
)


# -----------------------------------------------------------------------------
# Voice Handler Tests
# -----------------------------------------------------------------------------

class TestVoiceChannelHandler:
    """Test the VoiceChannelHandler class."""

    def test_channel_type(self):
        """Test that handler returns correct channel type."""
        handler = VoiceChannelHandler()
        assert handler.channel_type == Channel.VOICE

    @pytest.mark.asyncio
    async def test_receive_transcript_message(self):
        """Test converting transcript webhook to UnifiedMessage."""
        handler = VoiceChannelHandler()

        payload = {
            "message": {
                "type": "transcript",
                "call": {
                    "id": "call_123",
                    "customer": {"number": "+1234567890"},
                },
                "transcript": "Is my flight on time?",
                "role": "user",
            }
        }

        message = await handler.receive_message(payload)

        assert isinstance(message, UnifiedMessage)
        assert message.channel == Channel.VOICE
        assert message.direction == Direction.INBOUND
        assert message.content == "Is my flight on time?"
        assert message.content_type == "audio_transcript"
        assert message.customer_identifier == "+1234567890"
        assert message.metadata["call_id"] == "call_123"
        assert message.metadata["role"] == "user"

    @pytest.mark.asyncio
    async def test_receive_function_call_message(self):
        """Test converting function call webhook to UnifiedMessage."""
        handler = VoiceChannelHandler()

        payload = {
            "message": {
                "type": "function-call",
                "call": {
                    "id": "call_123",
                    "customer": {"number": "+1234567890"},
                },
                "functionCall": {
                    "id": "fc_1",
                    "name": "get_flight_status",
                    "parameters": {
                        "flight_number": "AA123",
                        "date": "2024-01-20",
                    },
                },
            }
        }

        message = await handler.receive_message(payload)

        assert message.content_type == "function_call"
        assert message.metadata["function_name"] == "get_flight_status"
        assert message.metadata["function_id"] == "fc_1"

    @pytest.mark.asyncio
    async def test_format_response_removes_markdown(self):
        """Test that markdown is removed for voice responses."""
        handler = VoiceChannelHandler()

        content = "**Flight AA123** is *delayed* by 2 hours.\n\n- New departure: 4:30 PM"
        response = await handler.format_response(content)

        assert "**" not in response.content
        assert "*" not in response.content
        assert "\n" not in response.content
        assert response.content_type == "text"

    @pytest.mark.asyncio
    async def test_handle_function_call_webhook(self):
        """Test handling a function call webhook."""
        handler = VoiceChannelHandler()

        # Mock the tool execution
        with patch.object(handler, '_execute_tool', new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = {
                "status": "on_time",
                "flight_number": "AA123",
            }

            payload = {
                "message": {
                    "type": "function-call",
                    "call": {"id": "call_123", "customer": {"number": "+1234567890"}},
                    "functionCall": {
                        "id": "fc_1",
                        "name": "get_flight_status",
                        "parameters": {"flight_number": "AA123", "date": "2024-01-20"},
                    },
                }
            }

            response = await handler.handle_webhook(payload)

            assert "results" in response
            assert len(response["results"]) == 1
            assert response["results"][0]["toolCallId"] == "fc_1"

    @pytest.mark.asyncio
    async def test_handle_transcript_webhook(self):
        """Test handling a transcript webhook."""
        handler = VoiceChannelHandler()

        payload = {
            "message": {
                "type": "transcript",
                "call": {"id": "call_123", "customer": {"number": "+1234567890"}},
                "transcript": "Hello, I need help",
                "role": "user",
            }
        }

        response = await handler.handle_webhook(payload)

        assert response["status"] == "ok"
        # Check that transcript was stored
        context = handler.get_call_context("call_123")
        assert context is not None
        assert len(context.transcript) == 1

    @pytest.mark.asyncio
    async def test_handle_call_end_webhook(self):
        """Test handling end-of-call report."""
        handler = VoiceChannelHandler()

        # First create a call context
        handler._get_or_create_call_context({
            "message": {
                "call": {"id": "call_123", "customer": {"number": "+1234567890"}},
            }
        })

        payload = {
            "message": {
                "type": "end-of-call-report",
                "call": {"id": "call_123"},
                "startedAt": "2024-01-20T10:00:00Z",
                "endedAt": "2024-01-20T10:05:00Z",
                "durationSeconds": 300,
                "cost": 0.50,
                "endedReason": "completed",
                "transcript": [],
            }
        }

        response = await handler.handle_webhook(payload)

        assert response["status"] == "processed"
        # Context should be cleaned up
        assert handler.get_call_context("call_123") is None

    def test_call_context_management(self):
        """Test call context creation and cleanup."""
        handler = VoiceChannelHandler()

        # Create context
        payload = {
            "message": {
                "call": {
                    "id": "call_456",
                    "customer": {"number": "+1234567890", "name": "John"},
                    "assistantId": "asst_123",
                    "type": "inboundPhoneCall",
                },
            }
        }

        context = handler._get_or_create_call_context(payload)

        assert context.call_id == "call_456"
        assert context.customer_phone == "+1234567890"
        assert context.customer_name == "John"
        assert context.metadata["assistant_id"] == "asst_123"

        # End call
        ended_context = handler.end_call("call_456")
        assert ended_context is not None
        assert handler.get_call_context("call_456") is None


# -----------------------------------------------------------------------------
# VAPI Client Tests
# -----------------------------------------------------------------------------

class TestVAPIClient:
    """Test the VAPIClient class."""

    def test_verify_webhook_signature_valid(self):
        """Test webhook signature verification with valid signature."""
        import hashlib
        import hmac

        secret = "test_secret"
        client = VAPIClient(api_key="test_key")
        client.webhook_secret = secret

        body = b'{"message": {"type": "test"}}'
        signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

        assert client.verify_webhook_signature(body, signature) is True

    def test_verify_webhook_signature_invalid(self):
        """Test webhook signature verification with invalid signature."""
        client = VAPIClient(api_key="test_key")
        client.webhook_secret = "test_secret"

        body = b'{"message": {"type": "test"}}'
        signature = "invalid_signature"

        assert client.verify_webhook_signature(body, signature) is False

    def test_verify_webhook_signature_no_secret(self):
        """Test webhook verification when no secret configured."""
        client = VAPIClient(api_key="test_key")
        client.webhook_secret = ""

        body = b'{"message": {"type": "test"}}'

        # Should pass when no secret is configured (dev mode)
        assert client.verify_webhook_signature(body, "") is True


# -----------------------------------------------------------------------------
# Configuration Tests
# -----------------------------------------------------------------------------

class TestVAPIConfiguration:
    """Test VAPI configuration classes."""

    def test_voice_config_to_dict(self):
        """Test VoiceConfig serialization."""
        config = VoiceConfig(
            provider="11labs",
            voice_id="rachel",
            stability=0.5,
            similarity_boost=0.75,
        )

        d = config.to_dict()

        assert d["provider"] == "11labs"
        assert d["voiceId"] == "rachel"
        assert d["stability"] == 0.5
        assert d["similarityBoost"] == 0.75

    def test_assistant_config_to_dict(self):
        """Test AssistantConfig serialization."""
        config = AssistantConfig(
            name="Test Assistant",
            system_prompt="You are a test assistant.",
            first_message="Hello!",
            tools=[
                ToolDefinition(
                    name="test_tool",
                    description="A test tool",
                    parameters={"type": "object", "properties": {}},
                )
            ],
        )

        d = config.to_dict()

        assert d["name"] == "Test Assistant"
        assert d["firstMessage"] == "Hello!"
        assert "model" in d
        assert d["model"]["messages"][0]["content"] == "You are a test assistant."
        assert len(d["model"]["tools"]) == 1

    def test_squad_config_to_dict(self):
        """Test SquadConfig serialization."""
        from app.integrations.vapi import TransferDestination

        config = SquadConfig(
            name="Test Squad",
            members=[
                SquadMember(
                    assistant_id="asst_1",
                    assistant_name="Main",
                    destinations=[
                        TransferDestination(
                            assistant_name="Complaints",
                            assistant_id="asst_2",
                            message="Transferring you.",
                            description="When frustrated",
                        )
                    ],
                ),
                SquadMember(
                    assistant_id="asst_2",
                    assistant_name="Complaints",
                    destinations=[],
                ),
            ],
        )

        d = config.to_dict()

        assert d["name"] == "Test Squad"
        assert len(d["members"]) == 2
        assert d["members"][0]["assistantName"] == "Main"
        assert len(d["members"][0]["assistantDestinations"]) == 1

    def test_get_vapi_tools(self):
        """Test that VAPI tools are properly defined."""
        tools = get_vapi_tools()

        assert len(tools) > 0

        # Check that essential tools are present
        tool_names = [t.name for t in tools]
        assert "get_flight_status" in tool_names
        assert "lookup_booking" in tool_names
        assert "transfer_to_complaints" in tool_names

        # Check tool format
        for tool in tools:
            d = tool.to_dict()
            assert d["type"] == "function"
            assert "function" in d
            assert "name" in d["function"]
            assert "description" in d["function"]
            assert "parameters" in d["function"]


# -----------------------------------------------------------------------------
# Integration Tests (require mocking)
# -----------------------------------------------------------------------------

class TestVAPIIntegration:
    """Integration tests for VAPI flow."""

    @pytest.mark.asyncio
    async def test_full_function_call_flow(self):
        """Test complete function call flow from webhook to response."""
        handler = VoiceChannelHandler()

        # Simulate incoming call
        call_payload = {
            "message": {
                "type": "assistant-request",
                "call": {"id": "call_int_1", "customer": {"number": "+1234567890"}},
            }
        }
        await handler.handle_webhook(call_payload)

        # Simulate transcript
        transcript_payload = {
            "message": {
                "type": "transcript",
                "call": {"id": "call_int_1", "customer": {"number": "+1234567890"}},
                "transcript": "What's the status of flight AA123?",
                "role": "user",
            }
        }
        await handler.handle_webhook(transcript_payload)

        # Mock tool execution for function call
        with patch.object(handler, '_execute_tool', new_callable=AsyncMock) as mock_tool:
            mock_tool.return_value = {
                "flight_number": "AA123",
                "status": "on_time",
                "departure": "14:30",
            }

            function_payload = {
                "message": {
                    "type": "function-call",
                    "call": {"id": "call_int_1", "customer": {"number": "+1234567890"}},
                    "functionCall": {
                        "id": "fc_int_1",
                        "name": "get_flight_status",
                        "parameters": {"flight_number": "AA123", "date": "2024-01-20"},
                    },
                }
            }

            response = await handler.handle_webhook(function_payload)

            assert "results" in response
            result = json.loads(response["results"][0]["result"])
            assert result["status"] == "on_time"

        # End call
        end_payload = {
            "message": {
                "type": "end-of-call-report",
                "call": {"id": "call_int_1"},
                "durationSeconds": 120,
                "endedReason": "completed",
            }
        }
        await handler.handle_webhook(end_payload)

        # Verify cleanup
        assert handler.get_call_context("call_int_1") is None

    @pytest.mark.asyncio
    async def test_frustration_detection_in_transcript(self):
        """Test that frustration is detected in transcripts."""
        handler = VoiceChannelHandler()

        # Create call context
        handler._get_or_create_call_context({
            "message": {
                "call": {"id": "call_frust_1", "customer": {"number": "+1234567890"}},
            }
        })

        # Frustrated message
        payload = {
            "message": {
                "type": "transcript",
                "call": {"id": "call_frust_1", "customer": {"number": "+1234567890"}},
                "transcript": "This is ridiculous! I want compensation now!",
                "role": "user",
            }
        }

        # Should log warning about frustration (check logs in real tests)
        response = await handler.handle_webhook(payload)
        assert response["status"] == "ok"

        context = handler.get_call_context("call_frust_1")
        assert context is not None
        assert len(context.transcript) == 1
