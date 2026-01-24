"""
Email Polling Scheduler.

Background task that polls for new emails at regular intervals
and processes them through the AI orchestration layer.
"""

import asyncio
import logging
from datetime import datetime
from typing import Callable

from app.services.email_processor import get_email_processor
from app.integrations.gmail import get_gmail_client

logger = logging.getLogger(__name__)


class EmailPoller:
    """
    Background email polling service.

    Polls for new emails at configurable intervals and
    processes them through the email processor service.
    """

    def __init__(
        self,
        poll_interval: int = 30,  # seconds
        max_emails_per_poll: int = 10,
    ):
        """
        Initialize the email poller.

        Args:
            poll_interval: Seconds between polls (default: 30)
            max_emails_per_poll: Maximum emails to process per poll
        """
        self.poll_interval = poll_interval
        self.max_emails_per_poll = max_emails_per_poll

        self._is_running = False
        self._task: asyncio.Task | None = None
        self._last_poll: datetime | None = None
        self._poll_count = 0
        self._emails_processed = 0
        self._errors = 0

        # Callbacks
        self._on_email_processed: list[Callable] = []
        self._on_error: list[Callable] = []

    @property
    def is_running(self) -> bool:
        """Check if the poller is running."""
        return self._is_running

    @property
    def stats(self) -> dict:
        """Get poller statistics."""
        return {
            "is_running": self._is_running,
            "poll_interval": self.poll_interval,
            "last_poll": self._last_poll.isoformat() if self._last_poll else None,
            "poll_count": self._poll_count,
            "emails_processed": self._emails_processed,
            "errors": self._errors,
        }

    async def start(self) -> None:
        """
        Start the email polling service.

        Runs as a background asyncio task.
        """
        if self._is_running:
            logger.warning("Email poller is already running")
            return

        # Check if Gmail is configured
        gmail_client = get_gmail_client()
        if not gmail_client.is_configured:
            logger.warning(
                "Gmail not configured - email poller will not start. "
                "Set GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN, "
                "and GMAIL_ADDRESS environment variables."
            )
            return

        # Set up email processor
        processor = get_email_processor()
        await processor.setup_labels()

        self._is_running = True
        self._task = asyncio.create_task(self._poll_loop())

        logger.info(
            f"Email poller started (interval: {self.poll_interval}s, "
            f"max per poll: {self.max_emails_per_poll})"
        )

    async def stop(self) -> None:
        """Stop the email polling service."""
        if not self._is_running:
            return

        self._is_running = False

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        logger.info("Email poller stopped")

    async def poll_once(self) -> list[dict]:
        """
        Perform a single poll cycle.

        Useful for manual triggering or testing.

        Returns:
            List of processing results
        """
        processor = get_email_processor()

        try:
            results = await processor.process_unread_emails(
                max_emails=self.max_emails_per_poll
            )

            self._last_poll = datetime.utcnow()
            self._poll_count += 1

            for result in results:
                if result.get("success"):
                    self._emails_processed += 1
                    await self._notify_email_processed(result)
                else:
                    self._errors += 1
                    await self._notify_error(result)

            return results

        except Exception as e:
            logger.error(f"Error during poll: {e}")
            self._errors += 1
            await self._notify_error({"error": str(e)})
            return []

    async def _poll_loop(self) -> None:
        """
        Main polling loop.

        Runs continuously until stopped.
        """
        logger.info("Email polling loop started")

        while self._is_running:
            try:
                await self.poll_once()
            except Exception as e:
                logger.error(f"Error in poll loop: {e}")

            # Wait for next poll interval
            await asyncio.sleep(self.poll_interval)

        logger.info("Email polling loop ended")

    def on_email_processed(self, callback: Callable) -> None:
        """Register a callback for processed emails."""
        self._on_email_processed.append(callback)

    def on_error(self, callback: Callable) -> None:
        """Register a callback for errors."""
        self._on_error.append(callback)

    async def _notify_email_processed(self, result: dict) -> None:
        """Notify callbacks of processed email."""
        for callback in self._on_email_processed:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(result)
                else:
                    callback(result)
            except Exception as e:
                logger.error(f"Error in email processed callback: {e}")

    async def _notify_error(self, error: dict) -> None:
        """Notify callbacks of error."""
        for callback in self._on_error:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(error)
                else:
                    callback(error)
            except Exception as e:
                logger.error(f"Error in error callback: {e}")


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_poller: EmailPoller | None = None


def get_email_poller() -> EmailPoller:
    """Get the singleton email poller instance."""
    global _poller
    if _poller is None:
        _poller = EmailPoller()
    return _poller


async def start_email_poller() -> None:
    """Start the email poller service."""
    poller = get_email_poller()
    await poller.start()


async def stop_email_poller() -> None:
    """Stop the email poller service."""
    poller = get_email_poller()
    await poller.stop()
