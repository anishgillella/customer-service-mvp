"""
Tests for SMS channel handler.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.channels.base import Channel, Direction, ChannelResponse
from app.channels.sms import SMSChannelHandler, get_sms_handler
from app.integrations.twilio import TwilioClient, parse_twilio_webhook


class TestParseWebhook:
    """Tests for Twilio webhook parsing."""

    def test_parse_basic_sms(self):
        """Test parsing a basic SMS webhook."""
        form_data = {
            "MessageSid": "SM123abc",
            "AccountSid": "AC456def",
            "From": "+15551234567",
            "To": "+15559876543",
            "Body": "Hello, I need help with my booking",
            "NumMedia": "0",
            "SmsStatus": "received",
        }

        parsed = parse_twilio_webhook(form_data)

        assert parsed["message_sid"] == "SM123abc"
        assert parsed["from"] == "+15551234567"
        assert parsed["to"] == "+15559876543"
        assert parsed["body"] == "Hello, I need help with my booking"
        assert parsed["num_media"] == 0
        assert parsed["media"] == []

    def test_parse_mms_with_media(self):
        """Test parsing MMS with media attachments."""
        form_data = {
            "MessageSid": "MM789xyz",
            "From": "+15551234567",
            "To": "+15559876543",
            "Body": "Here's my boarding pass",
            "NumMedia": "2",
            "MediaContentType0": "image/jpeg",
            "MediaUrl0": "https://api.twilio.com/media/image1.jpg",
            "MediaContentType1": "application/pdf",
            "MediaUrl1": "https://api.twilio.com/media/doc.pdf",
        }

        parsed = parse_twilio_webhook(form_data)

        assert parsed["num_media"] == 2
        assert len(parsed["media"]) == 2
        assert parsed["media"][0]["content_type"] == "image/jpeg"
        assert parsed["media"][1]["content_type"] == "application/pdf"

    def test_parse_with_location(self):
        """Test parsing SMS with location data."""
        form_data = {
            "MessageSid": "SM123",
            "From": "+15551234567",
            "To": "+15559876543",
            "Body": "Test",
            "NumMedia": "0",
            "FromCity": "San Francisco",
            "FromState": "CA",
            "FromZip": "94102",
            "FromCountry": "US",
        }

        parsed = parse_twilio_webhook(form_data)

        assert parsed["from_city"] == "San Francisco"
        assert parsed["from_state"] == "CA"
        assert parsed["from_zip"] == "94102"
        assert parsed["from_country"] == "US"


class TestSMSChannelHandler:
    """Tests for SMS channel handler."""

    @pytest.fixture
    def mock_twilio(self):
        """Create mock Twilio client."""
        client = MagicMock(spec=TwilioClient)
        client.is_configured = True
        client.send_sms = AsyncMock(return_value={
            "sid": "SM123",
            "status": "sent",
            "to": "+15551234567",
        })
        return client

    @pytest.fixture
    def handler(self, mock_twilio):
        """Create handler with mock Twilio client."""
        return SMSChannelHandler(twilio_client=mock_twilio)

    def test_channel_type(self, handler):
        """Test channel type property."""
        assert handler.channel_type == Channel.SMS

    @pytest.mark.asyncio
    async def test_receive_message(self, handler):
        """Test converting Twilio webhook to UnifiedMessage."""
        form_data = {
            "MessageSid": "SM123",
            "From": "+15551234567",
            "To": "+15559876543",
            "Body": "I need to change my flight",
            "NumMedia": "0",
        }

        message = await handler.receive_message(form_data)

        assert message.channel == Channel.SMS
        assert message.direction == Direction.INBOUND
        assert message.customer_identifier == "+15551234567"
        assert message.content == "I need to change my flight"
        assert message.content_type == "text"
        assert message.metadata["message_sid"] == "SM123"

    @pytest.mark.asyncio
    async def test_receive_message_with_media(self, handler):
        """Test receiving MMS with attachments."""
        form_data = {
            "MessageSid": "MM456",
            "From": "+15551234567",
            "To": "+15559876543",
            "Body": "Here's my confirmation",
            "NumMedia": "1",
            "MediaContentType0": "image/png",
            "MediaUrl0": "https://api.twilio.com/media/img.png",
        }

        message = await handler.receive_message(form_data)

        assert len(message.attachments) == 1
        assert message.attachments[0].content_type == "image/png"
        assert message.attachments[0].url == "https://api.twilio.com/media/img.png"

    @pytest.mark.asyncio
    async def test_format_response(self, handler):
        """Test formatting response for SMS."""
        response = await handler.format_response(
            content="Your flight **ABC123** has been changed.",
            rich_content={"tools_used": ["modify_booking"]}
        )

        assert response.content_type == "text"
        # Markdown should be stripped
        assert "**" not in response.content
        # Content should be preserved
        assert "ABC123" in response.content

    @pytest.mark.asyncio
    async def test_send_response(self, handler, mock_twilio):
        """Test sending SMS response."""
        from app.channels.base import UnifiedMessage

        message = UnifiedMessage(
            customer_identifier="+15551234567",
            channel=Channel.SMS,
            content="Help me",
        )

        response = ChannelResponse(
            content="How can I help you today?",
            content_type="text",
        )

        result = await handler.send_response(message, response)

        assert result is True
        mock_twilio.send_sms.assert_called_once()
        call_args = mock_twilio.send_sms.call_args
        assert call_args.kwargs["to"] == "+15551234567"
        assert call_args.kwargs["body"] == "How can I help you today?"


class TestMessageSplitting:
    """Tests for SMS message segmentation."""

    @pytest.fixture
    def handler(self):
        """Create handler for testing."""
        mock_twilio = MagicMock(spec=TwilioClient)
        mock_twilio.is_configured = True
        return SMSChannelHandler(twilio_client=mock_twilio)

    def test_short_message_no_split(self, handler):
        """Test that short messages aren't split."""
        content = "Hello, your flight is confirmed."
        segments = handler._split_message(content)

        assert len(segments) == 1
        assert segments[0] == content

    def test_long_message_split(self, handler):
        """Test that long messages are split."""
        # Create message longer than 160 chars
        content = "Thank you for contacting us about your flight. " * 10

        segments = handler._split_message(content)

        assert len(segments) > 1
        # Each segment should be <= 160 chars
        for segment in segments:
            assert len(segment) <= 160

    def test_split_on_sentence_boundary(self, handler):
        """Test that splits prefer sentence boundaries."""
        content = (
            "Your booking is confirmed. Your reference number is ABC123. "
            "Please arrive at the airport 2 hours early. Have a great flight!"
        )

        segments = handler._split_message(content)

        # Should split on sentence boundary when possible
        for segment in segments:
            # Each segment should end cleanly (not mid-word)
            assert not segment.endswith("-")


class TestTwilioClient:
    """Tests for Twilio client."""

    def test_not_configured(self):
        """Test client without credentials."""
        client = TwilioClient(
            account_sid="",
            auth_token="",
            phone_number="",
        )

        assert client.is_configured is False

    def test_configured(self):
        """Test client with credentials."""
        client = TwilioClient(
            account_sid="AC123",
            auth_token="token123",
            phone_number="+15551234567",
        )

        assert client.is_configured is True

    @pytest.mark.asyncio
    async def test_send_sms_not_configured(self):
        """Test sending when not configured returns simulated response."""
        client = TwilioClient(
            account_sid="",
            auth_token="",
            phone_number="",
        )

        result = await client.send_sms(
            to="+15551234567",
            body="Test message",
        )

        assert result["simulated"] is True
        assert result["to"] == "+15551234567"
