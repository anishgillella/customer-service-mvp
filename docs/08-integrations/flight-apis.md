# Flight APIs Integration

## Overview

We integrate with real flight data APIs for accurate, real-time flight information. This includes AeroAPI (FlightAware) for real-time status and AviationStack for schedules and route data.

---

## API Sources

| API | Purpose | Data |
|-----|---------|------|
| **AeroAPI (FlightAware)** | Real-time flight tracking | Status, delays, gates, actual times |
| **AviationStack** | Schedules & static data | Future flights, routes, airports |
| **OpenFlights** | Static reference data | Airports, airlines (free dataset) |

---

## AeroAPI Integration

### Configuration

```python
# .env
AEROAPI_KEY=xxxxxxxxxxxxxxxxxxxx
AEROAPI_BASE_URL=https://aeroapi.flightaware.com/aeroapi
```

### Client Implementation

```python
import httpx
from datetime import date, datetime, timedelta
from typing import Optional, List

class AeroAPIClient:
    """
    FlightAware AeroAPI client for real-time flight data.
    """

    BASE_URL = "https://aeroapi.flightaware.com/aeroapi"

    def __init__(self, api_key: str):
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers={"x-apikey": api_key},
            timeout=30.0
        )

    async def get_flight(
        self,
        flight_ident: str,
        departure_date: Optional[date] = None
    ) -> FlightInfo:
        """
        Get flight information by flight number.

        Args:
            flight_ident: Flight identifier (e.g., "AA123", "UAL456")
            departure_date: Optional date to filter results
        """

        # Format flight ident (remove spaces)
        ident = flight_ident.replace(" ", "").upper()

        # Build query params
        params = {}
        if departure_date:
            params["start"] = departure_date.isoformat()
            params["end"] = (departure_date + timedelta(days=1)).isoformat()

        response = await self.client.get(
            f"/flights/{ident}",
            params=params
        )
        response.raise_for_status()

        data = response.json()
        flights = data.get("flights", [])

        if not flights:
            raise FlightNotFoundError(f"No flights found for {flight_ident}")

        # Return first matching flight
        return self._parse_flight(flights[0])

    async def get_flight_track(
        self,
        flight_id: str
    ) -> FlightTrack:
        """Get flight track (position history)."""

        response = await self.client.get(
            f"/flights/{flight_id}/track"
        )
        response.raise_for_status()

        return self._parse_track(response.json())

    async def search_flights(
        self,
        origin: str,
        destination: str,
        start_date: date,
        end_date: Optional[date] = None
    ) -> List[FlightInfo]:
        """Search for flights on a route."""

        params = {
            "origin": origin.upper(),
            "destination": destination.upper(),
            "type": "Airline",
            "start": start_date.isoformat()
        }

        if end_date:
            params["end"] = end_date.isoformat()

        response = await self.client.get(
            "/schedules",
            params=params
        )
        response.raise_for_status()

        data = response.json()
        return [self._parse_flight(f) for f in data.get("flights", [])]

    def _parse_flight(self, data: dict) -> FlightInfo:
        """Parse AeroAPI flight response."""

        return FlightInfo(
            flight_id=data.get("fa_flight_id"),
            flight_number=data.get("ident"),
            airline_code=data.get("operator"),
            aircraft_type=data.get("aircraft_type"),

            # Origin
            origin=data.get("origin", {}).get("code"),
            origin_city=data.get("origin", {}).get("city"),
            origin_terminal=data.get("terminal_origin"),
            origin_gate=data.get("gate_origin"),

            # Destination
            destination=data.get("destination", {}).get("code"),
            destination_city=data.get("destination", {}).get("city"),
            destination_terminal=data.get("terminal_destination"),
            destination_gate=data.get("gate_destination"),

            # Times
            scheduled_departure=self._parse_time(data.get("scheduled_out")),
            actual_departure=self._parse_time(data.get("actual_out")),
            estimated_departure=self._parse_time(data.get("estimated_out")),

            scheduled_arrival=self._parse_time(data.get("scheduled_in")),
            actual_arrival=self._parse_time(data.get("actual_in")),
            estimated_arrival=self._parse_time(data.get("estimated_in")),

            # Status
            status=self._map_status(data.get("status")),
            departure_delay=data.get("departure_delay", 0),
            arrival_delay=data.get("arrival_delay", 0),

            # Baggage
            baggage_claim=data.get("baggage_claim")
        )

    def _map_status(self, aero_status: str) -> str:
        """Map AeroAPI status to our status."""

        mapping = {
            "Scheduled": "scheduled",
            "Delayed": "delayed",
            "En Route / On Time": "in_air",
            "En Route / Delayed": "in_air_delayed",
            "Landed": "landed",
            "Arrived": "arrived",
            "Cancelled": "cancelled",
            "Diverted": "diverted"
        }
        return mapping.get(aero_status, "unknown")
```

---

## AviationStack Integration

### Configuration

```python
# .env
AVIATIONSTACK_KEY=xxxxxxxxxxxxxxxxxxxx
AVIATIONSTACK_BASE_URL=http://api.aviationstack.com/v1
```

### Client Implementation

```python
class AviationStackClient:
    """
    AviationStack API client for schedules and reference data.
    """

    BASE_URL = "http://api.aviationstack.com/v1"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = httpx.AsyncClient(
            base_url=self.BASE_URL,
            timeout=30.0
        )

    async def get_schedules(
        self,
        origin: Optional[str] = None,
        destination: Optional[str] = None,
        flight_number: Optional[str] = None,
        airline_code: Optional[str] = None,
        flight_date: Optional[date] = None
    ) -> List[FlightSchedule]:
        """Get flight schedules."""

        params = {
            "access_key": self.api_key,
            "flight_status": "scheduled"
        }

        if origin:
            params["dep_iata"] = origin.upper()
        if destination:
            params["arr_iata"] = destination.upper()
        if flight_number:
            params["flight_iata"] = flight_number.upper()
        if airline_code:
            params["airline_iata"] = airline_code.upper()
        if flight_date:
            params["flight_date"] = flight_date.isoformat()

        response = await self.client.get("/flights", params=params)
        response.raise_for_status()

        data = response.json()
        return [self._parse_schedule(f) for f in data.get("data", [])]

    async def get_airports(
        self,
        search: Optional[str] = None
    ) -> List[Airport]:
        """Get airport information."""

        params = {"access_key": self.api_key}
        if search:
            params["search"] = search

        response = await self.client.get("/airports", params=params)
        response.raise_for_status()

        data = response.json()
        return [self._parse_airport(a) for a in data.get("data", [])]

    async def get_airlines(
        self,
        search: Optional[str] = None
    ) -> List[Airline]:
        """Get airline information."""

        params = {"access_key": self.api_key}
        if search:
            params["search"] = search

        response = await self.client.get("/airlines", params=params)
        response.raise_for_status()

        data = response.json()
        return [self._parse_airline(a) for a in data.get("data", [])]

    def _parse_schedule(self, data: dict) -> FlightSchedule:
        """Parse AviationStack flight data."""

        departure = data.get("departure", {})
        arrival = data.get("arrival", {})
        flight = data.get("flight", {})

        return FlightSchedule(
            flight_number=flight.get("iata"),
            airline_code=data.get("airline", {}).get("iata"),

            origin=departure.get("iata"),
            destination=arrival.get("iata"),

            scheduled_departure=self._parse_time(departure.get("scheduled")),
            scheduled_arrival=self._parse_time(arrival.get("scheduled")),

            terminal_departure=departure.get("terminal"),
            terminal_arrival=arrival.get("terminal"),
            gate_departure=departure.get("gate")
        )
```

---

## Unified Flight Service

### Combining Data Sources

```python
class FlightService:
    """
    Unified flight data service combining multiple sources.
    """

    def __init__(
        self,
        aeroapi: AeroAPIClient,
        aviationstack: AviationStackClient,
        cache: RedisCache
    ):
        self.aeroapi = aeroapi
        self.aviationstack = aviationstack
        self.cache = cache

    async def get_flight_status(
        self,
        flight_number: str,
        departure_date: date
    ) -> FlightStatus:
        """
        Get real-time flight status.
        Uses AeroAPI for real-time data.
        """

        # Check cache (30 second TTL)
        cache_key = f"flight:{flight_number}:{departure_date}"
        cached = await self.cache.get(cache_key)
        if cached:
            return FlightStatus(**cached)

        try:
            flight = await self.aeroapi.get_flight(
                flight_number,
                departure_date
            )

            status = FlightStatus(
                flight_number=flight.flight_number,
                origin=flight.origin,
                destination=flight.destination,
                scheduled_departure=flight.scheduled_departure,
                scheduled_arrival=flight.scheduled_arrival,
                actual_departure=flight.actual_departure,
                actual_arrival=flight.actual_arrival,
                status=flight.status,
                delay_minutes=flight.departure_delay // 60 if flight.departure_delay else 0,
                gate=flight.origin_gate,
                terminal=flight.origin_terminal,
                baggage_claim=flight.baggage_claim
            )

            # Cache for 30 seconds
            await self.cache.set(cache_key, status.dict(), ttl=30)

            return status

        except FlightNotFoundError:
            # Try AviationStack as fallback
            schedules = await self.aviationstack.get_schedules(
                flight_number=flight_number,
                flight_date=departure_date
            )

            if schedules:
                return FlightStatus.from_schedule(schedules[0])

            raise

    async def search_flights(
        self,
        origin: str,
        destination: str,
        departure_date: date
    ) -> List[FlightOption]:
        """
        Search for flights between airports.
        Combines schedule data with mock availability.
        """

        # Check cache (5 minute TTL)
        cache_key = f"search:{origin}:{destination}:{departure_date}"
        cached = await self.cache.get(cache_key)
        if cached:
            return [FlightOption(**f) for f in cached]

        # Get schedules from AviationStack
        schedules = await self.aviationstack.get_schedules(
            origin=origin,
            destination=destination,
            flight_date=departure_date
        )

        # If few results, supplement with mock data
        if len(schedules) < 5:
            mock = self._generate_mock_flights(
                origin, destination, departure_date,
                count=10 - len(schedules)
            )
            schedules.extend(mock)

        # Convert to flight options with pricing
        options = [
            await self._to_flight_option(s)
            for s in schedules
        ]

        # Cache for 5 minutes
        await self.cache.set(
            cache_key,
            [o.dict() for o in options],
            ttl=300
        )

        return options
```

---

## AI Agent Tools

### Flight Status Tool

```python
@tool(name="get_flight_status")
async def get_flight_status(
    flight_number: str,
    date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get real-time status for a flight.

    Args:
        flight_number: Flight number (e.g., "AA123", "UA 456")
        date: Flight date (YYYY-MM-DD or "today", "tomorrow")

    Returns:
        Current flight status including delays, gates, and times
    """

    # Parse date
    parsed_date = parse_date(date) if date else datetime.now().date()

    service = get_flight_service()

    try:
        status = await service.get_flight_status(
            flight_number=flight_number,
            departure_date=parsed_date
        )

        # Format response for AI
        delay_msg = ""
        if status.delay_minutes > 0:
            delay_msg = f" (delayed {status.delay_minutes} minutes)"

        return {
            "success": True,
            "flight": {
                "number": status.flight_number,
                "route": f"{status.origin} → {status.destination}",
                "status": status.status,
                "departure": status.scheduled_departure.strftime("%I:%M %p"),
                "arrival": status.scheduled_arrival.strftime("%I:%M %p"),
                "delay_minutes": status.delay_minutes,
                "gate": status.gate,
                "terminal": status.terminal
            },
            "message": f"Flight {status.flight_number} is {status.status}{delay_msg}. "
                      f"Departing from {status.origin} gate {status.gate or 'TBA'} "
                      f"at {status.scheduled_departure.strftime('%I:%M %p')}."
        }

    except FlightNotFoundError:
        return {
            "success": False,
            "error": "flight_not_found",
            "message": f"I couldn't find flight {flight_number} on {parsed_date.strftime('%B %d')}. "
                      "Please verify the flight number and date."
        }
```

---

## Caching Strategy

| Data Type | TTL | Key Pattern |
|-----------|-----|-------------|
| Real-time status | 30 sec | `flight:{number}:{date}` |
| Flight search | 5 min | `search:{origin}:{dest}:{date}` |
| Airport info | 24 hours | `airport:{code}` |
| Airline info | 24 hours | `airline:{code}` |

---

## Error Handling

```python
class FlightAPIError(Exception):
    """Base exception for flight API errors."""
    pass

class FlightNotFoundError(FlightAPIError):
    """Flight not found."""
    pass

class APIRateLimitError(FlightAPIError):
    """API rate limit exceeded."""
    pass

class APIConnectionError(FlightAPIError):
    """Cannot connect to API."""
    pass


async def with_fallback(
    primary: Callable,
    fallback: Callable,
    *args, **kwargs
):
    """Execute with fallback on failure."""

    try:
        return await primary(*args, **kwargs)
    except (FlightAPIError, httpx.RequestError) as e:
        logger.warning(f"Primary API failed: {e}, trying fallback")
        return await fallback(*args, **kwargs)
```
