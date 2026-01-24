"""
Resend Email Integration.

Simple, modern email API for sending transactional emails.
https://resend.com
"""

import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class ResendError(Exception):
    """Resend integration error."""
    pass


class ResendClient:
    """
    Resend email client.

    Simple API for sending emails - no OAuth complexity.
    """

    BASE_URL = "https://api.resend.com"

    def __init__(self, api_key: str | None = None):
        """
        Initialize Resend client.

        Args:
            api_key: Resend API key (None to use settings)
        """
        self.api_key = api_key or getattr(settings, 'resend_api_key', None)
        self._client: httpx.AsyncClient | None = None

    @property
    def is_configured(self) -> bool:
        """Check if Resend is properly configured."""
        return bool(self.api_key)

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=30.0,
            )
        return self._client

    async def send_email(
        self,
        to: str | list[str],
        subject: str,
        html: str,
        text: str | None = None,
        from_email: str | None = None,
        from_name: str = "Humoniq Support",
        reply_to: str | None = None,
        tags: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """
        Send an email via Resend.

        Args:
            to: Recipient email(s)
            subject: Email subject
            html: HTML body content
            text: Plain text body (optional)
            from_email: Sender email (defaults to onboarding@resend.dev for testing)
            from_name: Sender name
            reply_to: Reply-to address
            tags: Optional tags for tracking

        Returns:
            Response with email ID
        """
        if not self.is_configured:
            logger.warning("Resend not configured, simulating send")
            return {
                "id": "SIMULATED",
                "to": to if isinstance(to, list) else [to],
                "subject": subject,
                "simulated": True,
            }

        # Default from address (Resend's test domain)
        # In production, use your verified domain
        if not from_email:
            from_email = "onboarding@resend.dev"

        # Build request payload
        payload: dict[str, Any] = {
            "from": f"{from_name} <{from_email}>",
            "to": to if isinstance(to, list) else [to],
            "subject": subject,
            "html": html,
        }

        if text:
            payload["text"] = text

        if reply_to:
            payload["reply_to"] = reply_to

        if tags:
            payload["tags"] = tags

        try:
            client = await self._get_client()
            response = await client.post("/emails", json=payload)

            if response.status_code == 200:
                data = response.json()
                logger.info(f"Email sent via Resend: {data.get('id')}")
                return data
            else:
                error_data = response.json()
                error_msg = error_data.get("message", "Unknown error")
                logger.error(f"Resend API error: {response.status_code} - {error_msg}")
                raise ResendError(f"Failed to send email: {error_msg}")

        except httpx.RequestError as e:
            logger.error(f"Resend request error: {e}")
            raise ResendError(f"Request failed: {e}")

    async def send_batch(
        self,
        emails: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        Send multiple emails in batch.

        Args:
            emails: List of email objects with to, subject, html, etc.

        Returns:
            List of responses
        """
        if not self.is_configured:
            return [{"id": "SIMULATED", "simulated": True} for _ in emails]

        try:
            client = await self._get_client()
            response = await client.post("/emails/batch", json=emails)

            if response.status_code == 200:
                return response.json().get("data", [])
            else:
                error_data = response.json()
                raise ResendError(f"Batch send failed: {error_data.get('message')}")

        except httpx.RequestError as e:
            raise ResendError(f"Batch request failed: {e}")

    async def get_email(self, email_id: str) -> dict[str, Any] | None:
        """
        Get email details by ID.

        Args:
            email_id: Resend email ID

        Returns:
            Email details or None
        """
        if not self.is_configured:
            return None

        try:
            client = await self._get_client()
            response = await client.get(f"/emails/{email_id}")

            if response.status_code == 200:
                return response.json()
            return None

        except httpx.RequestError as e:
            logger.error(f"Failed to get email {email_id}: {e}")
            return None

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_resend_client: ResendClient | None = None


def get_resend_client() -> ResendClient:
    """Get the singleton Resend client instance."""
    global _resend_client
    if _resend_client is None:
        _resend_client = ResendClient()
    return _resend_client
