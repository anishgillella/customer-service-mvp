"""
External service integrations.

Provides clients for:
- OpenRouter: LLM gateway for AI agents
- Flight APIs: AviationStack and FlightAware for real-time flight data
- Resend: Email delivery
- VAPI: Voice AI
"""

from app.integrations.openrouter import OpenRouterClient
from app.integrations.flight_apis import (
    FlightDataService,
    AviationStackClient,
    FlightAwareClient,
    get_flight_service,
)

__all__ = [
    "OpenRouterClient",
    "FlightDataService",
    "AviationStackClient",
    "FlightAwareClient",
    "get_flight_service",
]
