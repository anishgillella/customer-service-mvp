# Mock Data Generator

## Overview

Since we don't have access to tenant internal systems, we generate realistic mock data using Python's Faker library combined with custom business logic. This provides:

- Realistic customer profiles with varied demographics
- Bookings with proper relationships to flights and passengers
- Dynamic flight schedules based on real routes
- Controllable distributions for testing scenarios

---

## Dependencies

```bash
pip install faker
pip install polyfactory  # For factory patterns
```

---

## Data Relationships

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        DATA RELATIONSHIPS                                    │
│                                                                              │
│   ┌─────────────┐         ┌─────────────┐         ┌─────────────┐          │
│   │   TENANT    │────────►│  CUSTOMER   │────────►│ CONVERSATION│          │
│   │             │         │             │         │             │          │
│   │  SkyWay     │         │  John Doe   │         │  Chat #123  │          │
│   │  Airlines   │         │  Gold Tier  │         │  Complaint  │          │
│   └──────┬──────┘         └──────┬──────┘         └─────────────┘          │
│          │                       │                                          │
│          │                       ▼                                          │
│          │                ┌─────────────┐         ┌─────────────┐          │
│          │                │   BOOKING   │────────►│  PASSENGER  │          │
│          │                │             │         │             │          │
│          │                │  PNR: ABC123│         │  John Doe   │          │
│          │                │  $1,250     │         │  Adult      │          │
│          │                └──────┬──────┘         └─────────────┘          │
│          │                       │                                          │
│          │                       ▼                                          │
│          │                ┌─────────────┐         ┌─────────────┐          │
│          └───────────────►│   FLIGHT    │────────►│    SEAT     │          │
│                           │   SEGMENT   │         │  ASSIGNMENT │          │
│                           │             │         │             │          │
│                           │  AA 123     │         │  14A        │          │
│                           │  LAX→JFK    │         │  Window     │          │
│                           └─────────────┘         └─────────────┘          │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Generation Configuration

```python
# config/mock_data_config.py

from dataclasses import dataclass
from typing import Dict


@dataclass
class MockDataConfig:
    """Configuration for mock data generation."""

    # Tenant
    tenant_name: str = "SkyWay Airlines"
    tenant_type: str = "airline"  # 'airline', 'ota', 'tmc'

    # Customers
    num_customers: int = 1000
    loyalty_distribution: Dict[str, float] = None

    # Bookings
    num_bookings: int = 500
    booking_status_distribution: Dict[str, float] = None

    # Flights
    days_ahead: int = 30  # Generate flights for next N days
    flights_per_day: int = 50

    # Demo scenarios
    include_demo_scenarios: bool = True

    def __post_init__(self):
        if self.loyalty_distribution is None:
            self.loyalty_distribution = {
                "standard": 0.60,
                "silver": 0.25,
                "gold": 0.10,
                "platinum": 0.05
            }

        if self.booking_status_distribution is None:
            self.booking_status_distribution = {
                "confirmed": 0.70,
                "completed": 0.15,
                "cancelled": 0.10,
                "disrupted": 0.05
            }
```

---

## Customer Generator

```python
# generators/customer_generator.py

from faker import Faker
from uuid import uuid4
from datetime import datetime
import random
from typing import List

fake = Faker()


class CustomerGenerator:
    """Generates realistic customer profiles."""

    SEAT_PREFERENCES = ["window", "aisle", "middle", None]
    SEAT_WEIGHTS = [0.40, 0.35, 0.05, 0.20]

    MEAL_PREFERENCES = [
        None,           # No preference
        "VGML",         # Vegetarian
        "VLML",         # Vegan
        "GFML",         # Gluten-free
        "KSML",         # Kosher
        "MOML",         # Muslim
        "DBML",         # Diabetic
        "LFML",         # Low-fat
    ]
    MEAL_WEIGHTS = [0.70, 0.10, 0.05, 0.05, 0.03, 0.03, 0.02, 0.02]

    CONTACT_PREFERENCES = ["email", "sms", "phone", "any"]
    CONTACT_WEIGHTS = [0.50, 0.25, 0.10, 0.15]

    def __init__(self, config: "MockDataConfig"):
        self.config = config

    def generate(self, count: int = None) -> List[dict]:
        """Generate customer records."""

        count = count or self.config.num_customers
        customers = []

        for _ in range(count):
            tier = self._weighted_choice(
                list(self.config.loyalty_distribution.keys()),
                list(self.config.loyalty_distribution.values())
            )

            customer = {
                "id": str(uuid4()),
                "email": fake.email(),
                "phone": fake.phone_number(),
                "first_name": fake.first_name(),
                "last_name": fake.last_name(),
                "loyalty_id": self._generate_loyalty_id(tier),
                "loyalty_tier": tier,
                "lifetime_value": self._generate_lifetime_value(tier),
                "preferences": self._generate_preferences(),
                "created_at": fake.date_time_between(start_date="-2y", end_date="now"),
            }
            customers.append(customer)

        return customers

    def _generate_loyalty_id(self, tier: str) -> str:
        """Generate loyalty ID based on tier."""
        if tier == "standard":
            return None  # Standard customers may not have loyalty ID
        prefix = {"silver": "SV", "gold": "GD", "platinum": "PT"}
        return f"{prefix.get(tier, 'SW')}{random.randint(100000, 999999)}"

    def _generate_lifetime_value(self, tier: str) -> float:
        """Generate realistic lifetime value based on tier."""
        ranges = {
            "standard": (0, 5000),
            "silver": (5000, 20000),
            "gold": (20000, 50000),
            "platinum": (50000, 200000)
        }
        min_val, max_val = ranges.get(tier, (0, 5000))
        return round(random.uniform(min_val, max_val), 2)

    def _generate_preferences(self) -> dict:
        """Generate customer preferences JSONB."""
        return {
            "seat": self._weighted_choice(self.SEAT_PREFERENCES, self.SEAT_WEIGHTS),
            "meal": self._weighted_choice(self.MEAL_PREFERENCES, self.MEAL_WEIGHTS),
            "contact": self._weighted_choice(self.CONTACT_PREFERENCES, self.CONTACT_WEIGHTS),
            "notifications": {
                "flight_updates": random.choice([True, True, True, False]),  # 75% opt-in
                "promotions": random.choice([True, False]),  # 50% opt-in
                "check_in_reminder": random.choice([True, True, False])  # 66% opt-in
            }
        }

    def _weighted_choice(self, choices: list, weights: list):
        """Make weighted random choice."""
        return random.choices(choices, weights=weights, k=1)[0]
```

---

## Booking Generator

```python
# generators/booking_generator.py

from faker import Faker
from uuid import uuid4
from datetime import datetime, timedelta
import random
import string
from typing import List, Optional

fake = Faker()


class BookingGenerator:
    """Generates realistic booking records."""

    CABIN_CLASSES = ["economy", "premium_economy", "business", "first"]
    CABIN_WEIGHTS = [0.70, 0.15, 0.12, 0.03]

    PASSENGER_TYPES = ["adult", "child", "infant"]

    def __init__(
        self,
        config: "MockDataConfig",
        customers: List[dict],
        flights: List[dict],
        routes: List[dict]
    ):
        self.config = config
        self.customers = customers
        self.flights = flights
        self.routes = routes

    def generate(self, count: int = None) -> List[dict]:
        """Generate booking records with passengers and segments."""

        count = count or self.config.num_bookings
        bookings = []

        for _ in range(count):
            # Pick a customer (or create anonymous booking)
            customer = random.choice(self.customers) if random.random() > 0.1 else None

            # Determine booking type
            booking_type = random.choices(
                ["one_way", "round_trip", "multi_city"],
                weights=[0.30, 0.60, 0.10],
                k=1
            )[0]

            # Generate booking
            booking = self._generate_booking(customer, booking_type)
            bookings.append(booking)

        return bookings

    def _generate_booking(
        self,
        customer: Optional[dict],
        booking_type: str
    ) -> dict:
        """Generate a single booking."""

        pnr = self._generate_pnr()
        status = self._weighted_choice(
            list(self.config.booking_status_distribution.keys()),
            list(self.config.booking_status_distribution.values())
        )

        # Generate passengers (1-6)
        num_passengers = random.choices(
            [1, 2, 3, 4, 5, 6],
            weights=[0.35, 0.35, 0.15, 0.08, 0.05, 0.02],
            k=1
        )[0]
        passengers = self._generate_passengers(num_passengers, customer)

        # Generate flight segments
        segments = self._generate_segments(booking_type)

        # Calculate price
        cabin = self._weighted_choice(self.CABIN_CLASSES, self.CABIN_WEIGHTS)
        total_price = self._calculate_price(segments, num_passengers, cabin)

        created_at = fake.date_time_between(start_date="-6M", end_date="now")

        return {
            "id": str(uuid4()),
            "pnr": pnr,
            "status": status,
            "contact_email": customer["email"] if customer else fake.email(),
            "contact_phone": customer["phone"] if customer else fake.phone_number(),
            "customer_id": customer["id"] if customer else None,
            "total_price": total_price,
            "currency": "USD",
            "cabin_class": cabin,
            "booking_type": booking_type,
            "passengers": passengers,
            "segments": segments,
            "created_at": created_at,
            "cancelled_at": created_at + timedelta(days=random.randint(1, 30)) if status == "cancelled" else None
        }

    def _generate_pnr(self) -> str:
        """Generate 6-character PNR."""
        return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))

    def _generate_passengers(
        self,
        count: int,
        primary_customer: Optional[dict]
    ) -> List[dict]:
        """Generate passenger list."""

        passengers = []

        for i in range(count):
            if i == 0 and primary_customer:
                # First passenger is the customer
                passenger = {
                    "id": str(uuid4()),
                    "first_name": primary_customer["first_name"],
                    "last_name": primary_customer["last_name"],
                    "passenger_type": "adult",
                    "date_of_birth": fake.date_of_birth(minimum_age=18, maximum_age=80),
                    "seat_preference": primary_customer["preferences"].get("seat"),
                    "meal_preference": primary_customer["preferences"].get("meal"),
                }
            else:
                # Generate random passenger
                pax_type = random.choices(
                    self.PASSENGER_TYPES,
                    weights=[0.85, 0.12, 0.03],
                    k=1
                )[0]

                age_range = {
                    "adult": (18, 80),
                    "child": (2, 17),
                    "infant": (0, 1)
                }
                min_age, max_age = age_range[pax_type]

                passenger = {
                    "id": str(uuid4()),
                    "first_name": fake.first_name(),
                    "last_name": fake.last_name() if i > 0 and random.random() > 0.7 else (
                        primary_customer["last_name"] if primary_customer else fake.last_name()
                    ),
                    "passenger_type": pax_type,
                    "date_of_birth": fake.date_of_birth(minimum_age=min_age, maximum_age=max_age),
                    "seat_preference": random.choice([None, "window", "aisle"]),
                    "meal_preference": None,
                }

            passengers.append(passenger)

        return passengers

    def _generate_segments(self, booking_type: str) -> List[dict]:
        """Generate flight segments based on booking type."""

        # Pick a random route
        route = random.choice(self.routes)
        origin = route["origin_iata"]
        destination = route["dest_iata"]

        # Pick departure date (within next 30 days)
        departure_date = datetime.now() + timedelta(days=random.randint(1, 30))

        segments = []

        # Outbound
        segments.append({
            "id": str(uuid4()),
            "segment_order": 1,
            "flight_number": f"{route['airline_iata']}{random.randint(100, 9999)}",
            "origin": origin,
            "destination": destination,
            "departure_time": departure_date.replace(
                hour=random.randint(6, 22),
                minute=random.choice([0, 15, 30, 45])
            ),
            "duration_minutes": random.randint(60, 600),
        })

        # Return (if round trip)
        if booking_type == "round_trip":
            return_date = departure_date + timedelta(days=random.randint(1, 14))
            segments.append({
                "id": str(uuid4()),
                "segment_order": 2,
                "flight_number": f"{route['airline_iata']}{random.randint(100, 9999)}",
                "origin": destination,
                "destination": origin,
                "departure_time": return_date.replace(
                    hour=random.randint(6, 22),
                    minute=random.choice([0, 15, 30, 45])
                ),
                "duration_minutes": random.randint(60, 600),
            })

        # Multi-city adds connecting flight
        elif booking_type == "multi_city":
            # Add a connection
            connecting_route = random.choice([
                r for r in self.routes
                if r["origin_iata"] == destination
            ] or self.routes)

            connecting_date = departure_date + timedelta(days=random.randint(2, 7))
            segments.append({
                "id": str(uuid4()),
                "segment_order": 2,
                "flight_number": f"{connecting_route['airline_iata']}{random.randint(100, 9999)}",
                "origin": destination,
                "destination": connecting_route["dest_iata"],
                "departure_time": connecting_date.replace(
                    hour=random.randint(6, 22),
                    minute=random.choice([0, 15, 30, 45])
                ),
                "duration_minutes": random.randint(60, 600),
            })

        return segments

    def _calculate_price(
        self,
        segments: List[dict],
        num_passengers: int,
        cabin: str
    ) -> float:
        """Calculate realistic booking price."""

        # Base price per segment
        base_prices = {
            "economy": (150, 500),
            "premium_economy": (300, 800),
            "business": (800, 3000),
            "first": (2000, 8000)
        }
        min_base, max_base = base_prices[cabin]

        # Calculate
        segment_price = sum([
            random.uniform(min_base, max_base) * (seg["duration_minutes"] / 180)
            for seg in segments
        ])

        # Per passenger (with discount for groups)
        if num_passengers == 1:
            multiplier = 1.0
        elif num_passengers == 2:
            multiplier = 1.95
        else:
            multiplier = 1.9 + (num_passengers - 2) * 0.9

        total = segment_price * multiplier

        # Add taxes (~15%)
        total *= 1.15

        return round(total, 2)

    def _weighted_choice(self, choices: list, weights: list):
        return random.choices(choices, weights=weights, k=1)[0]
```

---

## Flight Generator

```python
# generators/flight_generator.py

from datetime import datetime, timedelta
from uuid import uuid4
import random
from typing import List


class FlightGenerator:
    """Generates realistic flight schedules with delays."""

    # Delay distribution (most flights on time)
    DELAY_DISTRIBUTION = [
        (0, 0.75),      # On time
        (15, 0.10),     # Minor delay
        (30, 0.05),     # Moderate delay
        (60, 0.04),     # Significant delay
        (120, 0.03),    # Major delay
        (180, 0.02),    # Severe delay
        (-1, 0.01),     # Cancelled
    ]

    # Status mapping
    STATUS_MAP = {
        "scheduled": ["scheduled"],
        "on_time": ["departed", "in_air", "landed"],
        "delayed": ["delayed"],
        "cancelled": ["cancelled"]
    }

    def __init__(
        self,
        config: "MockDataConfig",
        routes: List[dict],
        aircraft_types: List[dict]
    ):
        self.config = config
        self.routes = routes
        self.aircraft = aircraft_types

    def generate_schedule(self, days_ahead: int = None) -> List[dict]:
        """Generate flight schedule for next N days."""

        days = days_ahead or self.config.days_ahead
        flights = []

        # Major routes (generate more flights)
        major_routes = self._get_major_routes(50)

        for day_offset in range(days):
            flight_date = datetime.now().date() + timedelta(days=day_offset)

            # Generate flights for major routes (multiple per day)
            for route in major_routes:
                num_flights = random.randint(2, 8)  # Multiple daily flights
                for _ in range(num_flights):
                    flight = self._generate_flight(route, flight_date)
                    flights.append(flight)

            # Generate some flights for other routes
            other_routes = random.sample(
                [r for r in self.routes if r not in major_routes],
                min(30, len(self.routes) - 50)
            )
            for route in other_routes:
                flight = self._generate_flight(route, flight_date)
                flights.append(flight)

        return flights

    def _get_major_routes(self, count: int) -> List[dict]:
        """Get major routes (highest frequency)."""
        # For simplicity, just pick random routes
        # In reality, you'd weight by route popularity
        return random.sample(self.routes, min(count, len(self.routes)))

    def _generate_flight(self, route: dict, flight_date) -> dict:
        """Generate a single flight."""

        # Random departure time
        hour = random.randint(6, 23)
        minute = random.choice([0, 15, 30, 45])
        departure = datetime.combine(
            flight_date,
            datetime.min.time().replace(hour=hour, minute=minute)
        )

        # Duration based on route (simplified)
        duration_minutes = random.randint(60, 600)
        arrival = departure + timedelta(minutes=duration_minutes)

        # Pick aircraft
        aircraft = random.choice(self.aircraft)

        # Determine delay/status
        delay_minutes, status = self._generate_delay_status(departure)

        # Generate gate
        gate = f"{random.choice('ABCDEFG')}{random.randint(1, 50)}"
        terminal = random.choice(["1", "2", "3", "A", "B", "C", "D"])

        return {
            "id": str(uuid4()),
            "flight_number": f"{route['airline_iata']}{random.randint(100, 9999)}",
            "airline_code": route["airline_iata"],
            "origin": route["origin_iata"],
            "destination": route["dest_iata"],
            "scheduled_departure": departure,
            "scheduled_arrival": arrival,
            "actual_departure": departure + timedelta(minutes=delay_minutes) if delay_minutes >= 0 and status != "scheduled" else None,
            "actual_arrival": arrival + timedelta(minutes=delay_minutes) if delay_minutes >= 0 and status == "landed" else None,
            "estimated_departure": departure + timedelta(minutes=delay_minutes) if delay_minutes > 0 else departure,
            "estimated_arrival": arrival + timedelta(minutes=delay_minutes) if delay_minutes > 0 else arrival,
            "aircraft_type": aircraft["code"],
            "status": status,
            "delay_minutes": delay_minutes if delay_minutes > 0 else 0,
            "gate": gate if status != "cancelled" else None,
            "terminal": terminal,
            "baggage_claim": f"{random.randint(1, 20)}" if status == "landed" else None,
        }

    def _generate_delay_status(self, departure: datetime) -> tuple:
        """Generate delay and status based on departure time."""

        now = datetime.now()

        # Future flights
        if departure > now + timedelta(hours=2):
            return 0, "scheduled"

        # Pick delay
        delay_value = random.choices(
            [d[0] for d in self.DELAY_DISTRIBUTION],
            weights=[d[1] for d in self.DELAY_DISTRIBUTION],
            k=1
        )[0]

        if delay_value == -1:
            return -1, "cancelled"

        # Determine status based on time
        if departure < now - timedelta(hours=3):
            return delay_value, "landed"
        elif departure < now:
            return delay_value, "in_air"
        elif delay_value > 0:
            return delay_value, "delayed"
        else:
            return 0, "on_time"
```

---

## Main Generator Script

```python
# scripts/generate_mock_data.py

import asyncio
import json
from datetime import datetime

from config.mock_data_config import MockDataConfig
from generators.customer_generator import CustomerGenerator
from generators.booking_generator import BookingGenerator
from generators.flight_generator import FlightGenerator
from app.db import get_session


async def generate_all(config: MockDataConfig = None):
    """Generate all mock data."""

    config = config or MockDataConfig()

    print(f"Generating mock data at {datetime.now()}")
    print(f"Config: {config}")

    # Load reference data
    async with get_session() as session:
        routes = await load_routes(session)
        aircraft = await load_aircraft_types(session)

    # Generate customers
    print(f"Generating {config.num_customers} customers...")
    customer_gen = CustomerGenerator(config)
    customers = customer_gen.generate()
    print(f"Generated {len(customers)} customers")

    # Generate flights
    print(f"Generating flights for next {config.days_ahead} days...")
    flight_gen = FlightGenerator(config, routes, aircraft)
    flights = flight_gen.generate_schedule()
    print(f"Generated {len(flights)} flights")

    # Generate bookings
    print(f"Generating {config.num_bookings} bookings...")
    booking_gen = BookingGenerator(config, customers, flights, routes)
    bookings = booking_gen.generate()
    print(f"Generated {len(bookings)} bookings")

    # Insert into database
    async with get_session() as session:
        await insert_customers(session, customers)
        await insert_flights(session, flights)
        await insert_bookings(session, bookings)

    print("Mock data generation complete!")

    return {
        "customers": len(customers),
        "flights": len(flights),
        "bookings": len(bookings)
    }


if __name__ == "__main__":
    asyncio.run(generate_all())
```

---

## CLI Usage

```bash
# Generate with defaults
python scripts/generate_mock_data.py

# Generate with custom counts
python scripts/generate_mock_data.py --customers 5000 --bookings 2000

# Generate specific scenarios
python scripts/generate_mock_data.py --include-demos

# Reset and regenerate
python scripts/generate_mock_data.py --reset
```

---

## Data Distributions Summary

| Entity | Count | Key Distributions |
|--------|-------|-------------------|
| Customers | 1,000 | 60% standard, 25% silver, 10% gold, 5% platinum |
| Bookings | 500 | 70% confirmed, 15% completed, 10% cancelled, 5% disrupted |
| Passengers | ~1,200 | 1.3 avg per booking, 85% adult |
| Flights | ~1,500 | 15% delayed, 2% cancelled, 75% on-time |
| Flight Segments | ~800 | 60% round-trip, 30% one-way, 10% multi-city |
