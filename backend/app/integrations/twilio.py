"""
Twilio SMS Integration.

Handles sending and receiving SMS messages via Twilio.
"""

import hashlib
import hmac
import base64
import logging
from typing import Any

from twilio.rest import Client
from twilio.request_validator import RequestValidator
from twilio.base.exceptions import TwilioRestException

from app.core.config import settings

logger = logging.getLogger(__name__)


class TwilioError(Exception):
    """Twilio integration error."""
    pass


class TwilioClient:
    """
    Twilio SMS client.

    Handles:
    - Sending SMS messages
    - Validating incoming webhook requests
    - Managing messaging sessions
    """

    def __init__(
        self,
        account_sid: str | None = None,
        auth_token: str | None = None,
        phone_number: str | None = None,
    ):
        """
        Initialize Twilio client.

        Args:
            account_sid: Twilio account SID (None to use settings)
            auth_token: Twilio auth token (None to use settings)
            phone_number: Twilio phone number to send from (None to use settings)
        """
        # Only fall back to settings if None (not empty string)
        self.account_sid = account_sid if account_sid is not None else settings.twilio_account_sid
        self.auth_token = auth_token if auth_token is not None else settings.twilio_auth_token
        self.phone_number = phone_number if phone_number is not None else settings.twilio_phone_number

        self._client: Client | None = None
        self._validator: RequestValidator | None = None

    @property
    def is_configured(self) -> bool:
        """Check if Twilio is properly configured."""
        return bool(
            self.account_sid and
            self.auth_token and
            self.phone_number
        )

    @property
    def client(self) -> Client:
        """Get lazy-initialized Twilio client."""
        if self._client is None:
            if not self.is_configured:
                raise TwilioError("Twilio not configured - missing credentials")
            self._client = Client(self.account_sid, self.auth_token)
        return self._client

    @property
    def validator(self) -> RequestValidator:
        """Get lazy-initialized request validator."""
        if self._validator is None:
            if not self.auth_token:
                raise TwilioError("Cannot validate - missing auth token")
            self._validator = RequestValidator(self.auth_token)
        return self._validator

    def validate_request(
        self,
        url: str,
        params: dict[str, str],
        signature: str,
    ) -> bool:
        """
        Validate incoming Twilio webhook request.

        Args:
            url: The full webhook URL
            params: Request parameters/body
            signature: X-Twilio-Signature header

        Returns:
            True if request is valid from Twilio
        """
        if not signature:
            logger.warning("Missing Twilio signature")
            return False

        try:
            is_valid = self.validator.validate(url, params, signature)
            if not is_valid:
                logger.warning("Invalid Twilio signature")
            return is_valid
        except Exception as e:
            logger.error(f"Signature validation error: {e}")
            return False

    async def send_sms(
        self,
        to: str,
        body: str,
        media_urls: list[str] | None = None,
        status_callback: str | None = None,
    ) -> dict[str, Any]:
        """
        Send an SMS message.

        Args:
            to: Recipient phone number (E.164 format)
            body: Message content
            media_urls: Optional list of media URLs (MMS)
            status_callback: Optional webhook for delivery status

        Returns:
            Message details including SID
        """
        if not self.is_configured:
            logger.warning("Twilio not configured, simulating send")
            return {
                "sid": "SIMULATED",
                "status": "sent",
                "to": to,
                "body": body,
                "simulated": True,
            }

        try:
            message_params = {
                "from_": self.phone_number,
                "to": to,
                "body": body,
            }

            if media_urls:
                message_params["media_url"] = media_urls

            if status_callback:
                message_params["status_callback"] = status_callback

            message = self.client.messages.create(**message_params)

            logger.info(f"SMS sent to {to}: {message.sid}")

            return {
                "sid": message.sid,
                "status": message.status,
                "to": message.to,
                "from": message.from_,
                "body": body[:50] + "..." if len(body) > 50 else body,
                "date_sent": message.date_sent.isoformat() if message.date_sent else None,
                "price": message.price,
                "price_unit": message.price_unit,
            }

        except TwilioRestException as e:
            logger.error(f"Twilio API error: {e.code} - {e.msg}")
            raise TwilioError(f"Failed to send SMS: {e.msg}")

    async def get_message(self, message_sid: str) -> dict[str, Any] | None:
        """
        Get message details by SID.

        Args:
            message_sid: The Twilio message SID

        Returns:
            Message details or None if not found
        """
        if not self.is_configured:
            return None

        try:
            message = self.client.messages(message_sid).fetch()

            return {
                "sid": message.sid,
                "status": message.status,
                "direction": message.direction,
                "from": message.from_,
                "to": message.to,
                "body": message.body,
                "num_segments": message.num_segments,
                "date_created": message.date_created.isoformat() if message.date_created else None,
                "date_sent": message.date_sent.isoformat() if message.date_sent else None,
                "error_code": message.error_code,
                "error_message": message.error_message,
            }

        except TwilioRestException as e:
            logger.error(f"Failed to fetch message {message_sid}: {e.msg}")
            return None

    async def lookup_phone(self, phone_number: str) -> dict[str, Any] | None:
        """
        Look up phone number details.

        Args:
            phone_number: Phone number to look up

        Returns:
            Phone details or None
        """
        if not self.is_configured:
            return None

        try:
            lookup = self.client.lookups.v2.phone_numbers(phone_number).fetch()

            return {
                "phone_number": lookup.phone_number,
                "national_format": lookup.national_format,
                "country_code": lookup.country_code,
                "valid": lookup.valid,
                "calling_country_code": lookup.calling_country_code,
            }

        except TwilioRestException as e:
            logger.error(f"Phone lookup failed: {e.msg}")
            return None


# Singleton instance
_twilio_client: TwilioClient | None = None


def get_twilio_client() -> TwilioClient:
    """Get the singleton Twilio client instance."""
    global _twilio_client
    if _twilio_client is None:
        _twilio_client = TwilioClient()
    return _twilio_client


def parse_twilio_webhook(form_data: dict[str, str]) -> dict[str, Any]:
    """
    Parse Twilio webhook payload into structured data.

    Args:
        form_data: Form data from Twilio webhook

    Returns:
        Parsed message data
    """
    return {
        # Message identification
        "message_sid": form_data.get("MessageSid", ""),
        "account_sid": form_data.get("AccountSid", ""),

        # Sender/Recipient
        "from": form_data.get("From", ""),
        "to": form_data.get("To", ""),

        # Content
        "body": form_data.get("Body", ""),
        "num_media": int(form_data.get("NumMedia", "0")),

        # Media attachments (if any)
        "media": [
            {
                "content_type": form_data.get(f"MediaContentType{i}", ""),
                "url": form_data.get(f"MediaUrl{i}", ""),
            }
            for i in range(int(form_data.get("NumMedia", "0")))
            if form_data.get(f"MediaUrl{i}")
        ],

        # Location (if available)
        "from_city": form_data.get("FromCity"),
        "from_state": form_data.get("FromState"),
        "from_zip": form_data.get("FromZip"),
        "from_country": form_data.get("FromCountry"),

        # SMS specific
        "sms_status": form_data.get("SmsStatus"),
        "sms_sid": form_data.get("SmsSid"),

        # API version
        "api_version": form_data.get("ApiVersion"),
    }
