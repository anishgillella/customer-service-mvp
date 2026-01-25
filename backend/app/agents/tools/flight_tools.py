"""
Flight-related tools for AI agents.

Provides access to flight status and search functionality.
Uses real APIs (AviationStack/FlightAware) when configured,
falls back to mock data for development.
"""

import logging
from datetime import datetime
from typing import Any, ClassVar

from app.agents.tools.base import BaseTool, ToolContext, ToolResult, ToolErrorCode

logger = logging.getLogger(__name__)


class GetFlightStatusTool(BaseTool):
    """
    Retrieves real-time status for a specific flight.

    Uses AviationStack or FlightAware when configured,
    otherwise falls back to realistic mock data.
    """

    name: ClassVar[str] = "get_flight_status"
    description: ClassVar[str] = (
        "Get real-time status of a flight including departure/arrival times, "
        "delays, gate information, and current status. Use this when a customer "
        "asks about their flight status, delays, or arrival times."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "flight_number": {
                    "type": "string",
                    "description": "Flight number (e.g., 'AA123', 'BA456')",
                },
                "date": {
                    "type": "string",
                    "description": "Flight date in YYYY-MM-DD format",
                },
            },
            "required": ["flight_number", "date"],
        }

    async def execute(
        self,
        context: ToolContext,
        flight_number: str,
        date: str,
    ) -> ToolResult:
        """Get flight status using real APIs or mock data."""
        logger.info(f"Getting flight status for {flight_number} on {date}")

        # Validate date format
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                f"Invalid date format: {date}. Use YYYY-MM-DD.",
                suggestions=["Use format like '2024-01-20'"],
            )

        # Use the flight data service
        from app.integrations.flight_apis import get_flight_service

        flight_service = get_flight_service()
        flight = await flight_service.get_flight_status(flight_number, date)

        if flight is None:
            return ToolResult.fail(
                ToolErrorCode.NOT_FOUND,
                f"No flight found for {flight_number} on {date}",
                details={"flight_number": flight_number, "date": date},
                suggestions=[
                    "Verify the flight number is correct (e.g., AA123)",
                    "Check the date is correct",
                    "The flight may not operate on this date",
                ],
            )

        return ToolResult.ok(flight)


class SearchFlightsTool(BaseTool):
    """
    Searches for available flights between two airports.

    Returns flight options with pricing for rebooking scenarios.
    """

    name: ClassVar[str] = "search_flights"
    description: ClassVar[str] = (
        "Search for available flights between two airports on a specific date. "
        "Use this when a customer wants to book a new flight or find alternatives. "
        "Returns multiple flight options with prices and availability."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "origin": {
                    "type": "string",
                    "description": "Origin airport code (e.g., 'JFK', 'LAX')",
                },
                "destination": {
                    "type": "string",
                    "description": "Destination airport code (e.g., 'LHR', 'CDG')",
                },
                "departure_date": {
                    "type": "string",
                    "description": "Departure date in YYYY-MM-DD format",
                },
                "passengers": {
                    "type": "object",
                    "description": "Passenger counts",
                    "properties": {
                        "adults": {"type": "integer", "default": 1},
                        "children": {"type": "integer", "default": 0},
                        "infants": {"type": "integer", "default": 0},
                    },
                },
                "cabin_class": {
                    "type": "string",
                    "enum": ["economy", "premium_economy", "business", "first"],
                    "description": "Preferred cabin class",
                },
            },
            "required": ["origin", "destination", "departure_date"],
        }

    async def execute(
        self,
        context: ToolContext,
        origin: str,
        destination: str,
        departure_date: str,
        passengers: dict[str, int] | None = None,
        cabin_class: str = "economy",
    ) -> ToolResult:
        """Search for flights using real APIs or mock data."""
        logger.info(f"Searching flights {origin} -> {destination} on {departure_date}")

        origin = origin.upper()
        destination = destination.upper()

        if origin == destination:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                "Origin and destination cannot be the same",
            )

        # Validate date
        try:
            datetime.strptime(departure_date, "%Y-%m-%d")
        except ValueError:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                f"Invalid date format: {departure_date}. Use YYYY-MM-DD.",
            )

        passengers = passengers or {"adults": 1, "children": 0, "infants": 0}

        # Use the flight data service
        from app.integrations.flight_apis import get_flight_service

        flight_service = get_flight_service()
        flights = await flight_service.search_flights(
            origin=origin,
            destination=destination,
            date=departure_date,
            passengers=passengers,
            cabin_class=cabin_class,
        )

        if not flights:
            return ToolResult.fail(
                ToolErrorCode.NOT_FOUND,
                f"No flights found from {origin} to {destination} on {departure_date}",
                suggestions=[
                    "Try a different date",
                    "Check if the airport codes are correct",
                    "Consider nearby airports",
                ],
            )

        # Calculate summary stats
        total_passengers = passengers.get("adults", 1) + passengers.get("children", 0)

        return ToolResult.ok({
            "search_id": f"search_{hash(f'{origin}{destination}{departure_date}') % 100000}",
            "flights": flights,
            "filters": {
                "airlines": list(set(
                    f["segments"][0].get("airline", "Unknown")
                    for f in flights if f.get("segments")
                )),
                "stops": list(set(f.get("stops", 0) for f in flights)),
                "price_range": {
                    "min": min(f["pricing"]["total"] for f in flights) if flights else 0,
                    "max": max(f["pricing"]["total"] for f in flights) if flights else 0,
                },
            },
            "passengers": total_passengers,
            "total_results": len(flights),
        })
