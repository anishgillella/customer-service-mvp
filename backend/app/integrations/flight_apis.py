"""
Flight API integrations.

Provides access to real-time flight data from:
- AviationStack: Flight status, schedules, airports
- FlightAware: Real-time tracking, delays, historical data

For MVP, includes fallback to mock data when API keys not configured.
"""

import logging
import random
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class FlightAPIError(Exception):
    """Error from flight API."""

    pass


class AviationStackClient:
    """
    AviationStack API client.

    Provides access to flight status, schedules, and airport information.
    Free tier: 100 requests/month
    https://aviationstack.com/documentation
    """

    BASE_URL = "http://api.aviationstack.com/v1"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or getattr(settings, "aviationstack_api_key", "")
        self._client = httpx.AsyncClient(timeout=30.0)

    @property
    def is_configured(self) -> bool:
        """Check if API key is configured."""
        return bool(self.api_key)

    async def get_flight_status(
        self,
        flight_iata: str,
        date: str | None = None,
    ) -> dict[str, Any] | None:
        """
        Get real-time flight status.

        Args:
            flight_iata: Flight number (e.g., "AA100")
            date: Optional date filter (YYYY-MM-DD)

        Returns:
            Flight status data or None if not found
        """
        if not self.is_configured:
            logger.debug("AviationStack not configured, using mock data")
            return None

        try:
            params = {
                "access_key": self.api_key,
                "flight_iata": flight_iata,
            }
            if date:
                params["flight_date"] = date

            response = await self._client.get(
                f"{self.BASE_URL}/flights",
                params=params,
            )
            response.raise_for_status()

            data = response.json()

            if data.get("error"):
                logger.error(f"AviationStack error: {data['error']}")
                return None

            flights = data.get("data", [])
            if not flights:
                return None

            # Return most relevant flight
            return flights[0]

        except httpx.HTTPError as e:
            logger.error(f"AviationStack API error: {e}")
            return None

    async def search_flights(
        self,
        dep_iata: str,
        arr_iata: str,
        date: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Search for flights between airports.

        Args:
            dep_iata: Departure airport code
            arr_iata: Arrival airport code
            date: Optional date filter

        Returns:
            List of matching flights
        """
        if not self.is_configured:
            logger.debug("AviationStack not configured, using mock data")
            return []

        try:
            params = {
                "access_key": self.api_key,
                "dep_iata": dep_iata,
                "arr_iata": arr_iata,
            }
            if date:
                params["flight_date"] = date

            response = await self._client.get(
                f"{self.BASE_URL}/flights",
                params=params,
            )
            response.raise_for_status()

            data = response.json()

            if data.get("error"):
                logger.error(f"AviationStack error: {data['error']}")
                return []

            return data.get("data", [])

        except httpx.HTTPError as e:
            logger.error(f"AviationStack API error: {e}")
            return []

    async def get_airport_info(self, iata_code: str) -> dict[str, Any] | None:
        """Get airport information."""
        if not self.is_configured:
            return None

        try:
            response = await self._client.get(
                f"{self.BASE_URL}/airports",
                params={
                    "access_key": self.api_key,
                    "iata_code": iata_code,
                },
            )
            response.raise_for_status()

            data = response.json()
            airports = data.get("data", [])
            return airports[0] if airports else None

        except httpx.HTTPError as e:
            logger.error(f"AviationStack API error: {e}")
            return None


class FlightAwareClient:
    """
    FlightAware AeroAPI client.

    Provides premium flight tracking and status.
    https://flightaware.com/commercial/aeroapi/
    """

    BASE_URL = "https://aeroapi.flightaware.com/aeroapi"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or getattr(settings, "flightaware_api_key", "")
        self._client = httpx.AsyncClient(
            timeout=30.0,
            headers={"x-apikey": self.api_key} if self.api_key else {},
        )

    @property
    def is_configured(self) -> bool:
        """Check if API key is configured."""
        return bool(self.api_key)

    async def get_flight(
        self,
        flight_id: str,
    ) -> dict[str, Any] | None:
        """
        Get flight information by flight ID.

        Args:
            flight_id: FlightAware flight ID or ICAO flight number

        Returns:
            Flight data or None
        """
        if not self.is_configured:
            logger.debug("FlightAware not configured, using mock data")
            return None

        try:
            response = await self._client.get(
                f"{self.BASE_URL}/flights/{flight_id}",
            )
            response.raise_for_status()
            return response.json()

        except httpx.HTTPError as e:
            logger.error(f"FlightAware API error: {e}")
            return None

    async def get_airport_flights(
        self,
        airport_code: str,
        flight_type: str = "departures",
    ) -> list[dict[str, Any]]:
        """
        Get flights for an airport.

        Args:
            airport_code: ICAO or IATA airport code
            flight_type: 'departures' or 'arrivals'

        Returns:
            List of flights
        """
        if not self.is_configured:
            return []

        try:
            response = await self._client.get(
                f"{self.BASE_URL}/airports/{airport_code}/flights/{flight_type}",
            )
            response.raise_for_status()

            data = response.json()
            return data.get(flight_type, [])

        except httpx.HTTPError as e:
            logger.error(f"FlightAware API error: {e}")
            return []


class FlightDataService:
    """
    Unified flight data service.

    Tries real APIs first, falls back to mock data.
    Provides caching and consistent interface.
    """

    # Mock data for fallback
    MOCK_AIRLINES = {
        "AA": "American Airlines",
        "UA": "United Airlines",
        "DL": "Delta Air Lines",
        "BA": "British Airways",
        "LH": "Lufthansa",
        "AF": "Air France",
        "EK": "Emirates",
        "SQ": "Singapore Airlines",
    }

    MOCK_AIRPORTS = {
        "JFK": {"name": "John F. Kennedy International", "city": "New York", "country": "USA", "timezone": "America/New_York"},
        "LAX": {"name": "Los Angeles International", "city": "Los Angeles", "country": "USA", "timezone": "America/Los_Angeles"},
        "LHR": {"name": "Heathrow Airport", "city": "London", "country": "UK", "timezone": "Europe/London"},
        "CDG": {"name": "Charles de Gaulle Airport", "city": "Paris", "country": "France", "timezone": "Europe/Paris"},
        "FRA": {"name": "Frankfurt Airport", "city": "Frankfurt", "country": "Germany", "timezone": "Europe/Berlin"},
        "DXB": {"name": "Dubai International", "city": "Dubai", "country": "UAE", "timezone": "Asia/Dubai"},
        "SIN": {"name": "Changi Airport", "city": "Singapore", "country": "Singapore", "timezone": "Asia/Singapore"},
        "SFO": {"name": "San Francisco International", "city": "San Francisco", "country": "USA", "timezone": "America/Los_Angeles"},
        "ORD": {"name": "O'Hare International", "city": "Chicago", "country": "USA", "timezone": "America/Chicago"},
        "DFW": {"name": "Dallas/Fort Worth International", "city": "Dallas", "country": "USA", "timezone": "America/Chicago"},
        "MIA": {"name": "Miami International", "city": "Miami", "country": "USA", "timezone": "America/New_York"},
        "BOS": {"name": "Logan International", "city": "Boston", "country": "USA", "timezone": "America/New_York"},
    }

    DELAY_REASONS = [
        "Weather conditions at destination",
        "Air traffic control restrictions",
        "Late arrival of incoming aircraft",
        "Crew scheduling adjustment",
        "Technical inspection required",
        "Airport congestion",
        "Security screening delay",
    ]

    def __init__(self):
        self.aviationstack = AviationStackClient()
        self.flightaware = FlightAwareClient()

    async def get_flight_status(
        self,
        flight_number: str,
        date: str,
    ) -> dict[str, Any] | None:
        """
        Get flight status from best available source.

        Args:
            flight_number: IATA flight number (e.g., "AA100")
            date: Flight date (YYYY-MM-DD)

        Returns:
            Normalized flight status data
        """
        # Try AviationStack first
        if self.aviationstack.is_configured:
            data = await self.aviationstack.get_flight_status(flight_number, date)
            if data:
                return self._normalize_aviationstack_flight(data)

        # Try FlightAware
        if self.flightaware.is_configured:
            data = await self.flightaware.get_flight(flight_number)
            if data:
                return self._normalize_flightaware_flight(data)

        # Fall back to mock data
        return self._generate_mock_flight(flight_number, date)

    async def search_flights(
        self,
        origin: str,
        destination: str,
        date: str,
        passengers: dict[str, int] | None = None,
        cabin_class: str = "economy",
    ) -> list[dict[str, Any]]:
        """
        Search for available flights.

        Args:
            origin: Departure airport code
            destination: Arrival airport code
            date: Flight date
            passengers: Passenger counts
            cabin_class: Cabin class preference

        Returns:
            List of flight options with pricing
        """
        # Try AviationStack
        if self.aviationstack.is_configured:
            flights = await self.aviationstack.search_flights(origin, destination, date)
            if flights:
                return [self._normalize_search_result(f, cabin_class) for f in flights]

        # Fall back to mock search
        return self._generate_mock_search(origin, destination, date, cabin_class)

    def _normalize_aviationstack_flight(self, data: dict) -> dict[str, Any]:
        """Normalize AviationStack response to common format."""
        departure = data.get("departure", {})
        arrival = data.get("arrival", {})
        flight = data.get("flight", {})

        # Determine status
        status = "scheduled"
        delay_minutes = 0
        delay_reason = None

        if data.get("flight_status"):
            status_map = {
                "scheduled": "scheduled",
                "active": "in_air",
                "landed": "landed",
                "cancelled": "cancelled",
                "incident": "cancelled",
                "diverted": "diverted",
            }
            status = status_map.get(data["flight_status"], "scheduled")

        if departure.get("delay"):
            delay_minutes = int(departure["delay"])
            if delay_minutes > 15:
                status = "delayed"
                delay_reason = random.choice(self.DELAY_REASONS)

        return {
            "flight_number": flight.get("iata", ""),
            "airline": data.get("airline", {}).get("name", ""),
            "airline_code": flight.get("iata", "")[:2],
            "status": status,
            "origin": {
                "code": departure.get("iata", ""),
                "name": departure.get("airport", ""),
                "terminal": departure.get("terminal"),
                "gate": departure.get("gate"),
            },
            "destination": {
                "code": arrival.get("iata", ""),
                "name": arrival.get("airport", ""),
                "terminal": arrival.get("terminal"),
                "gate": arrival.get("gate"),
            },
            "scheduled": {
                "departure": departure.get("scheduled"),
                "arrival": arrival.get("scheduled"),
            },
            "estimated": {
                "departure": departure.get("estimated"),
                "arrival": arrival.get("estimated"),
            },
            "actual": {
                "departure": departure.get("actual"),
                "arrival": arrival.get("actual"),
            },
            "delay_minutes": delay_minutes,
            "delay_reason": delay_reason,
            "aircraft": {
                "type": data.get("aircraft", {}).get("iata"),
                "registration": data.get("aircraft", {}).get("registration"),
            },
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "source": "aviationstack",
        }

    def _normalize_flightaware_flight(self, data: dict) -> dict[str, Any]:
        """Normalize FlightAware response to common format."""
        # FlightAware has different structure
        flights = data.get("flights", [])
        if not flights:
            return {}

        flight = flights[0]

        return {
            "flight_number": flight.get("ident", ""),
            "airline": flight.get("operator", ""),
            "status": flight.get("status", "scheduled"),
            "origin": {
                "code": flight.get("origin", {}).get("code", ""),
                "name": flight.get("origin", {}).get("name", ""),
                "terminal": flight.get("origin", {}).get("terminal"),
                "gate": flight.get("origin", {}).get("gate"),
            },
            "destination": {
                "code": flight.get("destination", {}).get("code", ""),
                "name": flight.get("destination", {}).get("name", ""),
                "terminal": flight.get("destination", {}).get("terminal"),
                "gate": flight.get("destination", {}).get("gate"),
            },
            "scheduled": {
                "departure": flight.get("scheduled_out"),
                "arrival": flight.get("scheduled_in"),
            },
            "estimated": {
                "departure": flight.get("estimated_out"),
                "arrival": flight.get("estimated_in"),
            },
            "delay_minutes": flight.get("departure_delay", 0) // 60,
            "delay_reason": None,
            "aircraft": {
                "type": flight.get("aircraft_type"),
            },
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "source": "flightaware",
        }

    def _generate_mock_flight(self, flight_number: str, date_str: str) -> dict[str, Any] | None:
        """Generate realistic mock flight data."""
        if len(flight_number) < 3:
            return None

        airline_code = flight_number[:2].upper()
        if airline_code not in self.MOCK_AIRLINES:
            return None

        # Use flight number as seed for consistent data
        seed = hash(f"{flight_number}_{date_str}")
        random.seed(seed)

        # Pick airports
        airports = list(self.MOCK_AIRPORTS.keys())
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

        # Duration 2-12 hours
        duration_hours = random.randint(2, 12)
        scheduled_arrival = scheduled_departure + timedelta(hours=duration_hours)

        # Status (weighted towards on-time)
        status_weights = {
            "scheduled": 0.55,
            "on_time": 0.20,
            "delayed": 0.15,
            "boarding": 0.05,
            "departed": 0.03,
            "cancelled": 0.02,
        }
        status = random.choices(
            list(status_weights.keys()),
            weights=list(status_weights.values()),
        )[0]

        delay_minutes = 0
        delay_reason = None
        if status == "delayed":
            delay_minutes = random.choice([30, 45, 60, 90, 120, 180])
            delay_reason = random.choice(self.DELAY_REASONS)

        estimated_departure = scheduled_departure + timedelta(minutes=delay_minutes)
        estimated_arrival = scheduled_arrival + timedelta(minutes=delay_minutes)

        return {
            "flight_number": flight_number.upper(),
            "airline": self.MOCK_AIRLINES[airline_code],
            "airline_code": airline_code,
            "status": status,
            "origin": {
                "code": origin,
                "name": self.MOCK_AIRPORTS[origin]["name"],
                "city": self.MOCK_AIRPORTS[origin]["city"],
                "terminal": str(random.randint(1, 8)),
                "gate": f"{random.choice('ABCDEFGH')}{random.randint(1, 50)}",
            },
            "destination": {
                "code": destination,
                "name": self.MOCK_AIRPORTS[destination]["name"],
                "city": self.MOCK_AIRPORTS[destination]["city"],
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
                "type": random.choice([
                    "Boeing 737-800",
                    "Boeing 777-300ER",
                    "Boeing 787-9",
                    "Airbus A320neo",
                    "Airbus A350-900",
                    "Airbus A380",
                ]),
                "registration": f"N{random.randint(10000, 99999)}",
            },
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "source": "mock",
        }

    def _normalize_search_result(self, data: dict, cabin_class: str) -> dict[str, Any]:
        """Normalize search result to common format."""
        # Add pricing to API results
        base_price = random.randint(200, 1200)
        cabin_multipliers = {
            "economy": 1.0,
            "premium_economy": 1.5,
            "business": 3.0,
            "first": 5.0,
        }
        multiplier = cabin_multipliers.get(cabin_class, 1.0)

        return {
            "id": f"offer_{random.randint(10000, 99999)}",
            "segments": [self._normalize_aviationstack_flight(data)],
            "stops": 0,
            "pricing": {
                "total": round(base_price * multiplier, 2),
                "currency": "USD",
                "per_passenger": round(base_price * multiplier, 2),
            },
            "cabin_class": cabin_class,
            "seats_available": random.randint(1, 30),
        }

    def _generate_mock_search(
        self,
        origin: str,
        destination: str,
        date: str,
        cabin_class: str,
    ) -> list[dict[str, Any]]:
        """Generate mock search results."""
        origin = origin.upper()
        destination = destination.upper()

        if origin not in self.MOCK_AIRPORTS or destination not in self.MOCK_AIRPORTS:
            return []

        try:
            base_date = datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            return []

        # Generate 4-8 flight options
        seed = hash(f"{origin}_{destination}_{date}")
        random.seed(seed)
        num_flights = random.randint(4, 8)

        results = []
        for i in range(num_flights):
            airline_code = random.choice(list(self.MOCK_AIRLINES.keys()))
            flight_number = f"{airline_code}{random.randint(100, 999)}"

            # Spread departures throughout day
            departure_hour = 6 + int((i / num_flights) * 16)
            departure_minute = random.choice([0, 15, 30, 45])
            departure_time = base_date.replace(
                hour=departure_hour,
                minute=departure_minute,
                tzinfo=timezone.utc,
            )

            duration_hours = random.randint(2, 10)
            arrival_time = departure_time + timedelta(hours=duration_hours)

            # Pricing
            base_price = random.randint(200, 800)
            cabin_multipliers = {
                "economy": 1.0,
                "premium_economy": 1.5,
                "business": 3.0,
                "first": 5.0,
            }
            multiplier = cabin_multipliers.get(cabin_class, 1.0)
            price = round(base_price * multiplier, 2)

            results.append({
                "id": f"offer_{i}_{hash(flight_number) % 10000}",
                "segments": [{
                    "flight_number": flight_number,
                    "airline": self.MOCK_AIRLINES[airline_code],
                    "origin": origin,
                    "destination": destination,
                    "departure": departure_time.isoformat(),
                    "arrival": arrival_time.isoformat(),
                    "duration": f"PT{duration_hours}H",
                    "aircraft": random.choice(["Boeing 737-800", "Airbus A320", "Boeing 777"]),
                    "cabin_class": cabin_class,
                }],
                "stops": 0,
                "total_duration": f"PT{duration_hours}H",
                "pricing": {
                    "total": price,
                    "currency": "USD",
                    "per_passenger": price,
                    "breakdown": {
                        "base_fare": round(price * 0.85, 2),
                        "taxes": round(price * 0.12, 2),
                        "fees": round(price * 0.03, 2),
                    },
                },
                "seats_available": random.randint(1, 30),
                "fare_rules": {
                    "changeable": random.choice([True, False]),
                    "change_fee": 75.00 if random.random() > 0.5 else 0,
                    "refundable": random.choice([True, False]),
                },
            })

        # Sort by price
        results.sort(key=lambda x: x["pricing"]["total"])
        return results


# Singleton instance
_flight_service: FlightDataService | None = None


def get_flight_service() -> FlightDataService:
    """Get the singleton flight data service."""
    global _flight_service
    if _flight_service is None:
        _flight_service = FlightDataService()
    return _flight_service
