"""
Flight-related tools for AI agents.

Provides access to flight status and search functionality.
Uses mock data for MVP, designed for easy swap to real APIs.
"""

import logging
import random
from datetime import datetime, timedelta, timezone
from typing import Any, ClassVar

from app.agents.tools.base import BaseTool, ToolContext, ToolResult, ToolErrorCode

logger = logging.getLogger(__name__)


# Mock data for flights
MOCK_AIRLINES = {
    "AA": "American Airlines",
    "UA": "United Airlines",
    "DL": "Delta Air Lines",
    "BA": "British Airways",
    "LH": "Lufthansa",
    "AF": "Air France",
}

MOCK_AIRPORTS = {
    "JFK": {"name": "John F. Kennedy International Airport", "city": "New York", "timezone": "America/New_York"},
    "LAX": {"name": "Los Angeles International Airport", "city": "Los Angeles", "timezone": "America/Los_Angeles"},
    "LHR": {"name": "Heathrow Airport", "city": "London", "timezone": "Europe/London"},
    "CDG": {"name": "Charles de Gaulle Airport", "city": "Paris", "timezone": "Europe/Paris"},
    "FRA": {"name": "Frankfurt Airport", "city": "Frankfurt", "timezone": "Europe/Berlin"},
    "SFO": {"name": "San Francisco International Airport", "city": "San Francisco", "timezone": "America/Los_Angeles"},
    "ORD": {"name": "O'Hare International Airport", "city": "Chicago", "timezone": "America/Chicago"},
    "DFW": {"name": "Dallas/Fort Worth International Airport", "city": "Dallas", "timezone": "America/Chicago"},
}

DELAY_REASONS = [
    "Weather conditions at destination",
    "Air traffic control restrictions",
    "Late arrival of incoming aircraft",
    "Crew scheduling",
    "Technical inspection required",
    "Airport congestion",
]


def _generate_mock_flight(flight_number: str, date_str: str) -> dict[str, Any] | None:
    """Generate mock flight data for a given flight number and date."""
    # Parse flight number (e.g., AA123)
    if len(flight_number) < 3:
        return None

    airline_code = flight_number[:2].upper()
    if airline_code not in MOCK_AIRLINES:
        return None

    # Use flight number as seed for consistent mock data
    seed = hash(f"{flight_number}_{date_str}")
    random.seed(seed)

    # Pick random origin and destination
    airports = list(MOCK_AIRPORTS.keys())
    origin = random.choice(airports)
    destination = random.choice([a for a in airports if a != origin])

    # Generate times
    try:
        base_date = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return None

    departure_hour = random.randint(6, 22)
    departure_minute = random.choice([0, 15, 30, 45])
    scheduled_departure = base_date.replace(
        hour=departure_hour,
        minute=departure_minute,
        tzinfo=timezone.utc,
    )

    # Flight duration 1-12 hours depending on route
    duration_hours = random.randint(1, 12)
    scheduled_arrival = scheduled_departure + timedelta(hours=duration_hours)

    # Determine status (weighted)
    status_weights = {
        "scheduled": 0.6,
        "delayed": 0.2,
        "on_time": 0.1,
        "boarding": 0.05,
        "departed": 0.03,
        "cancelled": 0.02,
    }
    status = random.choices(list(status_weights.keys()), weights=list(status_weights.values()))[0]

    delay_minutes = 0
    delay_reason = None
    if status == "delayed":
        delay_minutes = random.choice([30, 45, 60, 90, 120, 180, 240])
        delay_reason = random.choice(DELAY_REASONS)

    estimated_departure = scheduled_departure + timedelta(minutes=delay_minutes)
    estimated_arrival = scheduled_arrival + timedelta(minutes=delay_minutes)

    return {
        "flight_number": flight_number.upper(),
        "airline": MOCK_AIRLINES[airline_code],
        "airline_code": airline_code,
        "status": status,
        "origin": {
            "code": origin,
            "name": MOCK_AIRPORTS[origin]["name"],
            "city": MOCK_AIRPORTS[origin]["city"],
            "terminal": str(random.randint(1, 8)),
            "gate": f"{random.choice('ABCDEFGH')}{random.randint(1, 50)}",
        },
        "destination": {
            "code": destination,
            "name": MOCK_AIRPORTS[destination]["name"],
            "city": MOCK_AIRPORTS[destination]["city"],
            "terminal": str(random.randint(1, 8)),
            "gate": f"{random.choice('ABCDEFGH')}{random.randint(1, 50)}",
        },
        "scheduled": {
            "departure": scheduled_departure.isoformat(),
            "arrival": scheduled_arrival.isoformat(),
        },
        "estimated": {
            "departure": estimated_departure.isoformat(),
            "arrival": estimated_arrival.isoformat(),
        },
        "delay_minutes": delay_minutes,
        "delay_reason": delay_reason,
        "aircraft": {
            "type": random.choice(["Boeing 737-800", "Airbus A320", "Boeing 777-300ER", "Airbus A350-900"]),
            "registration": f"N{random.randint(10000, 99999)}",
        },
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }


class GetFlightStatusTool(BaseTool):
    """
    Retrieves real-time status for a specific flight.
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
        """Get flight status."""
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

        # Generate mock flight data
        flight = _generate_mock_flight(flight_number, date)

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
                "direct_only": {
                    "type": "boolean",
                    "description": "Only show non-stop flights",
                    "default": False,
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
        direct_only: bool = False,
    ) -> ToolResult:
        """Search for flights."""
        logger.info(f"Searching flights {origin} -> {destination} on {departure_date}")

        # Validate airports
        origin = origin.upper()
        destination = destination.upper()

        if origin not in MOCK_AIRPORTS:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                f"Unknown airport code: {origin}",
                suggestions=[f"Valid airports: {', '.join(MOCK_AIRPORTS.keys())}"],
            )

        if destination not in MOCK_AIRPORTS:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                f"Unknown airport code: {destination}",
                suggestions=[f"Valid airports: {', '.join(MOCK_AIRPORTS.keys())}"],
            )

        if origin == destination:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                "Origin and destination cannot be the same",
            )

        # Validate date
        try:
            base_date = datetime.strptime(departure_date, "%Y-%m-%d")
        except ValueError:
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                f"Invalid date format: {departure_date}. Use YYYY-MM-DD.",
            )

        passengers = passengers or {"adults": 1, "children": 0, "infants": 0}

        # Generate mock flight results
        seed = hash(f"{origin}_{destination}_{departure_date}")
        random.seed(seed)

        num_flights = random.randint(3, 8)
        flights = []

        for i in range(num_flights):
            airline_code = random.choice(list(MOCK_AIRLINES.keys()))
            flight_number = f"{airline_code}{random.randint(100, 999)}"

            # Generate departure time
            departure_hour = 6 + int((i / num_flights) * 16)  # Spread throughout day
            departure_minute = random.choice([0, 15, 30, 45])
            departure_time = base_date.replace(
                hour=departure_hour,
                minute=departure_minute,
                tzinfo=timezone.utc,
            )

            # Duration based on rough distance
            duration_hours = random.randint(2, 10)
            arrival_time = departure_time + timedelta(hours=duration_hours)

            # Stops
            stops = 0 if direct_only else random.choices([0, 1, 2], weights=[0.5, 0.35, 0.15])[0]
            if stops > 0 and direct_only:
                continue

            # Pricing
            base_price = random.randint(200, 800)
            cabin_multipliers = {
                "economy": 1.0,
                "premium_economy": 1.5,
                "business": 3.0,
                "first": 5.0,
            }
            multiplier = cabin_multipliers.get(cabin_class, 1.0)
            total_passengers = passengers.get("adults", 1) + passengers.get("children", 0)

            flight = {
                "id": f"offer_{i}_{hash(flight_number) % 10000}",
                "segments": [
                    {
                        "flight_number": flight_number,
                        "airline": MOCK_AIRLINES[airline_code],
                        "origin": origin,
                        "destination": destination,
                        "departure": departure_time.isoformat(),
                        "arrival": arrival_time.isoformat(),
                        "duration": f"PT{duration_hours}H",
                        "aircraft": random.choice(["Boeing 737-800", "Airbus A320", "Boeing 777"]),
                        "cabin_class": cabin_class,
                    }
                ],
                "stops": stops,
                "total_duration": f"PT{duration_hours}H",
                "pricing": {
                    "total": round(base_price * multiplier * total_passengers, 2),
                    "currency": "USD",
                    "per_passenger": round(base_price * multiplier, 2),
                    "breakdown": {
                        "base_fare": round(base_price * multiplier * 0.85, 2),
                        "taxes": round(base_price * multiplier * 0.12, 2),
                        "fees": round(base_price * multiplier * 0.03, 2),
                    },
                },
                "seats_available": random.randint(1, 30),
                "fare_rules": {
                    "changeable": random.choice([True, False]),
                    "change_fee": 75.00 if random.random() > 0.5 else 0,
                    "refundable": random.choice([True, False]),
                },
            }
            flights.append(flight)

        # Sort by price
        flights.sort(key=lambda x: x["pricing"]["total"])

        return ToolResult.ok({
            "search_id": f"search_{hash(f'{origin}{destination}{departure_date}') % 100000}",
            "flights": flights,
            "filters": {
                "airlines": list(set(f["segments"][0]["airline"] for f in flights)),
                "stops": list(set(f["stops"] for f in flights)),
                "price_range": {
                    "min": min(f["pricing"]["total"] for f in flights) if flights else 0,
                    "max": max(f["pricing"]["total"] for f in flights) if flights else 0,
                },
            },
            "total_results": len(flights),
        })
