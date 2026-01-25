"""
Call Event Manager for real-time call status updates.

Provides Server-Sent Events (SSE) for frontend to receive call status
updates instead of polling. This is more efficient and provides
immediate updates when calls end.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, AsyncGenerator

logger = logging.getLogger(__name__)


@dataclass
class CallEvent:
    """Event representing a call status change."""

    call_id: str
    event_type: str  # 'started', 'ringing', 'in-progress', 'ended', 'failed'
    data: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def to_sse_format(self) -> str:
        """Format event for SSE transmission."""
        import json
        event_data = {
            "call_id": self.call_id,
            "event_type": self.event_type,
            "timestamp": self.timestamp.isoformat(),
            **self.data,
        }
        return f"event: call_status\ndata: {json.dumps(event_data)}\n\n"


class CallEventManager:
    """
    Manages call event subscriptions and broadcasts.

    Frontend clients can subscribe to call events via SSE,
    and the backend broadcasts events when call status changes.
    """

    def __init__(self):
        # Subscribers: call_id -> list of asyncio.Queue
        self._subscribers: dict[str, list[asyncio.Queue]] = {}
        # All subscribers (for broadcast)
        self._all_subscribers: list[asyncio.Queue] = []

    def subscribe(self, call_id: str | None = None) -> asyncio.Queue:
        """
        Subscribe to call events.

        Args:
            call_id: Optional specific call to subscribe to.
                     If None, subscribes to all call events.

        Returns:
            Queue that will receive CallEvent objects
        """
        queue: asyncio.Queue = asyncio.Queue()

        if call_id:
            if call_id not in self._subscribers:
                self._subscribers[call_id] = []
            self._subscribers[call_id].append(queue)
            logger.debug(f"New subscriber for call {call_id}")
        else:
            self._all_subscribers.append(queue)
            logger.debug("New subscriber for all calls")

        return queue

    def unsubscribe(self, queue: asyncio.Queue, call_id: str | None = None) -> None:
        """
        Unsubscribe from call events.

        Args:
            queue: The queue to unsubscribe
            call_id: The call ID if subscribed to specific call
        """
        if call_id and call_id in self._subscribers:
            try:
                self._subscribers[call_id].remove(queue)
                if not self._subscribers[call_id]:
                    del self._subscribers[call_id]
            except ValueError:
                pass
        else:
            try:
                self._all_subscribers.remove(queue)
            except ValueError:
                pass

    async def publish(self, event: CallEvent) -> int:
        """
        Publish a call event to all relevant subscribers.

        Args:
            event: The call event to publish

        Returns:
            Number of subscribers notified
        """
        notified = 0

        # Notify call-specific subscribers
        if event.call_id in self._subscribers:
            for queue in self._subscribers[event.call_id]:
                try:
                    await queue.put(event)
                    notified += 1
                except Exception as e:
                    logger.error(f"Error publishing to subscriber: {e}")

        # Notify all-events subscribers
        for queue in self._all_subscribers:
            try:
                await queue.put(event)
                notified += 1
            except Exception as e:
                logger.error(f"Error publishing to all-subscriber: {e}")

        if notified > 0:
            logger.info(f"Published {event.event_type} event for call {event.call_id} to {notified} subscribers")

        return notified

    async def publish_call_started(
        self,
        call_id: str,
        customer_phone: str | None = None,
        customer_name: str | None = None,
    ) -> int:
        """Publish a call started event."""
        return await self.publish(CallEvent(
            call_id=call_id,
            event_type="started",
            data={
                "is_active": True,
                "status": "started",
                "customer_phone": customer_phone,
                "customer_name": customer_name,
            },
        ))

    async def publish_call_status(
        self,
        call_id: str,
        status: str,
        is_active: bool = True,
    ) -> int:
        """Publish a call status update event."""
        return await self.publish(CallEvent(
            call_id=call_id,
            event_type=status,
            data={
                "is_active": is_active,
                "status": status,
            },
        ))

    async def publish_call_ended(
        self,
        call_id: str,
        ended_reason: str | None = None,
        duration_seconds: int | None = None,
        transcript: str | None = None,
        summary: str | None = None,
        outcome: str | None = None,
        key_topics: list[str] | None = None,
        recording_url: str | None = None,
        cost: float | None = None,
    ) -> int:
        """Publish a call ended event with full call data."""
        return await self.publish(CallEvent(
            call_id=call_id,
            event_type="ended",
            data={
                "is_active": False,
                "status": "ended",
                "ended_reason": ended_reason,
                "duration_seconds": duration_seconds,
                "transcript": transcript,
                "summary": summary,
                "outcome": outcome,
                "key_topics": key_topics,
                "recording_url": recording_url,
                "cost": cost,
            },
        ))

    def cleanup_call(self, call_id: str) -> None:
        """Clean up subscribers for a specific call."""
        if call_id in self._subscribers:
            del self._subscribers[call_id]
            logger.debug(f"Cleaned up subscribers for call {call_id}")


# -----------------------------------------------------------------------------
# SSE Stream Generator
# -----------------------------------------------------------------------------

async def call_event_stream(
    call_id: str,
    manager: "CallEventManager",
    timeout: float = 300.0,  # 5 minutes default timeout
) -> AsyncGenerator[str, None]:
    """
    Generate SSE stream for call events.

    Args:
        call_id: The call ID to subscribe to
        manager: The call event manager
        timeout: Timeout in seconds for the stream

    Yields:
        SSE formatted event strings
    """
    queue = manager.subscribe(call_id)

    try:
        # Send initial keepalive
        yield ": keepalive\n\n"

        start_time = asyncio.get_event_loop().time()

        while True:
            # Check timeout
            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed > timeout:
                logger.info(f"SSE stream timeout for call {call_id}")
                break

            try:
                # Wait for event with timeout for keepalive
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                yield event.to_sse_format()

                # If call ended, close stream
                if event.event_type == "ended":
                    logger.info(f"Call {call_id} ended, closing SSE stream")
                    break

            except asyncio.TimeoutError:
                # Send keepalive comment
                yield ": keepalive\n\n"

    finally:
        manager.unsubscribe(queue, call_id)


# -----------------------------------------------------------------------------
# Singleton Instance
# -----------------------------------------------------------------------------

_manager: CallEventManager | None = None


def get_call_event_manager() -> CallEventManager:
    """Get the singleton call event manager instance."""
    global _manager
    if _manager is None:
        _manager = CallEventManager()
    return _manager
