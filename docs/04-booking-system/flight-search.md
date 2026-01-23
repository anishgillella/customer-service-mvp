# Flight Search

## Overview

The flight search system combines real flight data from external APIs with mock availability and pricing to provide realistic search results for AI agents.

---

## Data Sources

| Source | Data Type | Usage |
|--------|-----------|-------|
| **AeroAPI** | Real-time status | Live delays, gates, actual times |
| **AviationStack** | Schedules | Flight schedules, routes |
| **Mock Generator** | Availability & Pricing | Seats, fares (for demo) |
| **Static Data** | Aircraft | Seat configurations |

---

## Search Request

### Input Parameters

```python
@dataclass
class FlightSearchRequest:
    """
    Parameters for flight search.
    """
    # Required
    origin: str                    # Airport code (JFK, LAX, LHR)
    destination: str               # Airport code
    departure_date: date           # YYYY-MM-DD

    # Optional
    return_date: Optional[date]    # For round trips
    passengers: PassengerCount     # Adults, children, infants
    cabin_class: CabinClass        # economy, premium_economy, business, first
    direct_only: bool = False      # Only non-stop flights
    flexible_dates: bool = False   # +/- 3 days

    # Filters
    max_stops: int = 2
    preferred_airlines: List[str] = None
    max_price: Optional[float] = None
    departure_time_range: Optional[TimeRange] = None


@dataclass
class PassengerCount:
    adults: int = 1
    children: int = 0
    infants: int = 0

    @property
    def total(self) -> int:
        return self.adults + self.children + self.infants


class CabinClass(Enum):
    ECONOMY = "economy"
    PREMIUM_ECONOMY = "premium_economy"
    BUSINESS = "business"
    FIRST = "first"
```

### Example Request

```python
request = FlightSearchRequest(
    origin="JFK",
    destination="LAX",
    departure_date=date(2024, 3, 15),
    passengers=PassengerCount(adults=2, children=1),
    cabin_class=CabinClass.ECONOMY,
    direct_only=True
)
```

---

## Search Response

### Response Structure

```python
@dataclass
class FlightSearchResponse:
    """
    Search results with flights and metadata.
    """
    # Results
    flights: List[FlightOption]

    # Pagination
    total_results: int
    page: int
    page_size: int

    # Filters available
    available_filters: SearchFilters

    # Search metadata
    search_id: str               # For analytics
    cached: bool                 # Was this from cache
    search_time_ms: int          # Processing time


@dataclass
class FlightOption:
    """
    A single flight option (can be multi-segment).
    """
    id: str                      # Unique option ID
    segments: List[FlightSegment]

    # Timing
    total_duration: timedelta
    connection_time: Optional[timedelta]

    # Pricing (per passenger type)
    pricing: Dict[str, PricingDetail]

    # Availability
    seats_available: int

    # Flags
    is_direct: bool
    overnight: bool
    codeshare: bool


@dataclass
class FlightSegment:
    """
    A single flight leg.
    """
    flight_number: str           # AA123
    airline: AirlineInfo
    aircraft: AircraftInfo

    departure: FlightEndpoint
    arrival: FlightEndpoint

    duration: timedelta
    distance_km: int

    # Status (if within 24 hours)
    status: Optional[FlightStatus]


@dataclass
class FlightEndpoint:
    airport: AirportInfo
    scheduled_time: datetime
    terminal: Optional[str]
    gate: Optional[str]


@dataclass
class PricingDetail:
    base_fare: float
    taxes: float
    fees: float
    total: float
    currency: str
    fare_class: str              # Y, B, M, etc.
    refundable: bool
    changeable: bool
    change_fee: float
```

### Example Response

```json
{
  "flights": [
    {
      "id": "opt_abc123",
      "segments": [
        {
          "flight_number": "AA123",
          "airline": {
            "code": "AA",
            "name": "American Airlines",
            "logo": "https://..."
          },
          "departure": {
            "airport": {
              "code": "JFK",
              "name": "John F. Kennedy International",
              "city": "New York"
            },
            "scheduled_time": "2024-03-15T08:00:00-05:00",
            "terminal": "8"
          },
          "arrival": {
            "airport": {
              "code": "LAX",
              "name": "Los Angeles International",
              "city": "Los Angeles"
            },
            "scheduled_time": "2024-03-15T11:30:00-08:00",
            "terminal": "4"
          },
          "duration": "PT5H30M",
          "aircraft": {
            "code": "777",
            "name": "Boeing 777-300ER"
          }
        }
      ],
      "total_duration": "PT5H30M",
      "is_direct": true,
      "pricing": {
        "adult": {
          "base_fare": 299.00,
          "taxes": 45.50,
          "fees": 15.00,
          "total": 359.50,
          "currency": "USD"
        }
      },
      "seats_available": 23
    }
  ],
  "total_results": 15,
  "available_filters": {
    "airlines": ["AA", "UA", "DL"],
    "stops": [0, 1, 2],
    "departure_times": ["morning", "afternoon", "evening"],
    "price_range": {"min": 299, "max": 850}
  }
}
```

---

## Search Implementation

### Service Layer

```python
class FlightSearchService:
    """
    Handles flight search operations.
    """

    def __init__(
        self,
        aeroapi: AeroAPIClient,
        aviation_stack: AviationStackClient,
        pricing_engine: PricingEngine,
        cache: RedisCache
    ):
        self.aeroapi = aeroapi
        self.aviation_stack = aviation_stack
        self.pricing_engine = pricing_engine
        self.cache = cache

    async def search(
        self,
        request: FlightSearchRequest,
        tenant_id: str
    ) -> FlightSearchResponse:
        """
        Search for available flights.
        """

        # Check cache first
        cache_key = self._build_cache_key(request)
        cached = await self.cache.get(cache_key)
        if cached:
            return FlightSearchResponse(**cached, cached=True)

        # Get flight schedules
        schedules = await self._get_schedules(
            request.origin,
            request.destination,
            request.departure_date
        )

        # Filter by criteria
        filtered = self._apply_filters(schedules, request)

        # Get real-time status for near-term flights
        if request.departure_date <= date.today() + timedelta(days=1):
            filtered = await self._enrich_with_status(filtered)

        # Calculate pricing
        priced = await self._calculate_pricing(
            filtered,
            request.passengers,
            request.cabin_class,
            tenant_id
        )

        # Build response
        response = self._build_response(priced, request)

        # Cache for 5 minutes
        await self.cache.set(cache_key, response, ttl=300)

        return response

    async def _get_schedules(
        self,
        origin: str,
        destination: str,
        departure_date: date
    ) -> List[FlightSchedule]:
        """
        Get flight schedules from AviationStack + mock data.
        """

        # Try AviationStack first
        try:
            schedules = await self.aviation_stack.get_schedules(
                origin, destination, departure_date
            )
        except APIError:
            schedules = []

        # Supplement with mock data for demo purposes
        if len(schedules) < 5:
            mock_schedules = self._generate_mock_schedules(
                origin, destination, departure_date,
                count=10 - len(schedules)
            )
            schedules.extend(mock_schedules)

        return schedules

    def _generate_mock_schedules(
        self,
        origin: str,
        destination: str,
        departure_date: date,
        count: int
    ) -> List[FlightSchedule]:
        """
        Generate realistic mock flight schedules.
        """

        airlines = ['AA', 'UA', 'DL', 'WN', 'B6']
        schedules = []

        for i in range(count):
            airline = random.choice(airlines)
            flight_num = f"{airline}{random.randint(100, 9999)}"

            # Departure between 6am and 10pm
            hour = random.randint(6, 22)
            dep_time = datetime.combine(
                departure_date,
                time(hour, random.choice([0, 15, 30, 45]))
            )

            # Duration based on route (mock)
            duration_hours = random.uniform(2, 6)
            arr_time = dep_time + timedelta(hours=duration_hours)

            schedules.append(FlightSchedule(
                flight_number=flight_num,
                airline_code=airline,
                origin=origin,
                destination=destination,
                departure_time=dep_time,
                arrival_time=arr_time,
                aircraft_type=random.choice(['A320', 'B737', '777', 'A350'])
            ))

        return schedules
```

---

## Real-Time Status Integration

### AeroAPI Integration

```python
class AeroAPIClient:
    """
    Client for FlightAware AeroAPI.
    """

    BASE_URL = "https://aeroapi.flightaware.com/aeroapi"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.session = aiohttp.ClientSession(
            headers={"x-apikey": api_key}
        )

    async def get_flight_status(
        self,
        flight_number: str,
        departure_date: date
    ) -> FlightStatus:
        """
        Get real-time flight status.
        """

        # Format: AA123
        ident = flight_number.replace(" ", "")

        url = f"{self.BASE_URL}/flights/{ident}"
        params = {
            "start": departure_date.isoformat(),
            "end": (departure_date + timedelta(days=1)).isoformat()
        }

        async with self.session.get(url, params=params) as resp:
            data = await resp.json()

            if not data.get("flights"):
                raise FlightNotFoundError(flight_number)

            flight = data["flights"][0]

            return FlightStatus(
                flight_number=flight_number,
                status=self._map_status(flight.get("status")),
                scheduled_departure=flight.get("scheduled_out"),
                actual_departure=flight.get("actual_out"),
                scheduled_arrival=flight.get("scheduled_in"),
                actual_arrival=flight.get("actual_in"),
                delay_minutes=flight.get("departure_delay", 0) // 60,
                gate=flight.get("gate_origin"),
                terminal=flight.get("terminal_origin"),
                baggage_claim=flight.get("baggage_claim")
            )

    def _map_status(self, aero_status: str) -> str:
        """Map AeroAPI status to our status."""
        mapping = {
            "Scheduled": "scheduled",
            "Delayed": "delayed",
            "In Air": "in_air",
            "Landed": "landed",
            "Arrived": "arrived",
            "Cancelled": "cancelled"
        }
        return mapping.get(aero_status, "unknown")
```

---

## Caching Strategy

### Cache Layers

| Data Type | TTL | Key Pattern |
|-----------|-----|-------------|
| Search results | 5 min | `search:{origin}:{dest}:{date}:{hash}` |
| Flight status | 30 sec | `status:{flight}:{date}` |
| Airport info | 24 hours | `airport:{code}` |
| Airline info | 24 hours | `airline:{code}` |

### Cache Implementation

```python
class FlightSearchCache:
    def __init__(self, redis: Redis):
        self.redis = redis

    def _build_search_key(self, request: FlightSearchRequest) -> str:
        """Build cache key for search request."""
        params_hash = hashlib.md5(
            json.dumps({
                "origin": request.origin,
                "destination": request.destination,
                "date": request.departure_date.isoformat(),
                "passengers": request.passengers.total,
                "cabin": request.cabin_class.value,
                "direct": request.direct_only
            }, sort_keys=True).encode()
        ).hexdigest()[:8]

        return f"search:{request.origin}:{request.destination}:{request.departure_date}:{params_hash}"
```

---

## AI Agent Tool

### Tool Definition

```python
@tool(name="search_flights")
async def search_flights(
    origin: str,
    destination: str,
    departure_date: str,
    passengers: int = 1,
    cabin_class: str = "economy",
    direct_only: bool = False
) -> Dict[str, Any]:
    """
    Search for available flights between two airports.

    Args:
        origin: Departure airport code (e.g., JFK, LAX, LHR)
        destination: Arrival airport code
        departure_date: Date in YYYY-MM-DD format or relative ("tomorrow", "next Tuesday")
        passengers: Number of passengers (default 1)
        cabin_class: economy, premium_economy, business, or first
        direct_only: Only return non-stop flights

    Returns:
        List of available flights with pricing
    """

    # Parse relative dates
    parsed_date = parse_date(departure_date)

    # Build request
    request = FlightSearchRequest(
        origin=origin.upper(),
        destination=destination.upper(),
        departure_date=parsed_date,
        passengers=PassengerCount(adults=passengers),
        cabin_class=CabinClass(cabin_class),
        direct_only=direct_only
    )

    # Execute search
    service = get_flight_search_service()
    results = await service.search(request, get_current_tenant_id())

    # Format for AI
    return {
        "success": True,
        "flights": [
            {
                "id": f.id,
                "summary": _format_flight_summary(f),
                "price": f.pricing["adult"].total,
                "duration": str(f.total_duration),
                "stops": len(f.segments) - 1
            }
            for f in results.flights[:5]  # Top 5
        ],
        "total_options": results.total_results,
        "message": f"Found {results.total_results} flights from {origin} to {destination}"
    }


def _format_flight_summary(flight: FlightOption) -> str:
    """Format flight for AI to describe to customer."""
    seg = flight.segments[0]

    if flight.is_direct:
        return (
            f"{seg.flight_number} departing {seg.departure.scheduled_time.strftime('%I:%M %p')} "
            f"arriving {seg.arrival.scheduled_time.strftime('%I:%M %p')} "
            f"({flight.total_duration}) - ${flight.pricing['adult'].total:.2f}"
        )
    else:
        stops = len(flight.segments) - 1
        return (
            f"{seg.flight_number} with {stops} stop(s), "
            f"total {flight.total_duration} - ${flight.pricing['adult'].total:.2f}"
        )
```

---

## Error Handling

| Error | Cause | Response |
|-------|-------|----------|
| `InvalidAirportCode` | Unknown airport | "I don't recognize that airport code. Did you mean...?" |
| `NoFlightsFound` | No availability | "No flights available for that route/date. Shall I try nearby dates?" |
| `APIError` | External API failure | Use cached/mock data, log error |
| `DateInPast` | Past date requested | "That date has already passed. Would you like to search for tomorrow?" |
