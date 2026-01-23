# Data Sources

## Overview

Since we don't have access to tenant internal systems (CRM, booking systems, loyalty platforms), all data for Humoniq is either:

1. **Static Reference Data** - Downloaded from free public datasets
2. **Generated Mock Data** - Created using Faker and custom logic
3. **Optional Real-Time APIs** - For production use when budget allows

This approach enables:
- Fully functional demos without external dependencies
- Realistic data that mirrors real-world scenarios
- Easy testing of edge cases (delays, complaints, VIP handling)

---

## Data Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           DATA LAYER                                         │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                    STATIC REFERENCE DATA                             │   │
│   │                    (Downloaded Once, Refreshed Periodically)         │   │
│   │                                                                      │   │
│   │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌───────────┐  │   │
│   │   │  AIRPORTS   │  │  AIRLINES   │  │   ROUTES    │  │ AIRCRAFT  │  │   │
│   │   │  7,000+     │  │  6,000+     │  │  67,000+    │  │   ~50     │  │   │
│   │   │  OpenFlights│  │  OpenFlights│  │  OpenFlights│  │  Manual   │  │   │
│   │   └─────────────┘  └─────────────┘  └─────────────┘  └───────────┘  │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                    GENERATED MOCK DATA                               │   │
│   │                    (Created on Seed, Regenerated as Needed)          │   │
│   │                                                                      │   │
│   │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌───────────┐  │   │
│   │   │  CUSTOMERS  │  │  BOOKINGS   │  │   FLIGHTS   │  │  TICKETS  │  │   │
│   │   │  1,000+     │  │  500+       │  │  Dynamic    │  │  50+      │  │   │
│   │   │  Faker      │  │  Faker      │  │  Generated  │  │  Faker    │  │   │
│   │   └─────────────┘  └─────────────┘  └─────────────┘  └───────────┘  │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                    OPTIONAL REAL-TIME APIs                           │   │
│   │                    (Production Use, Requires API Keys)               │   │
│   │                                                                      │   │
│   │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                 │   │
│   │   │  AEROAPI    │  │ AVIATIONSTACK│ │   WEATHER   │                 │   │
│   │   │  Real-time  │  │  Schedules  │  │  Conditions │                 │   │
│   │   │  $0.01/call │  │  Free tier  │  │  Optional   │                 │   │
│   │   └─────────────┘  └─────────────┘  └─────────────┘                 │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Static Reference Data

### OpenFlights Dataset

**Source**: https://openflights.org/data.html
**License**: Open Database License (ODbL) - Free to use
**Refresh**: Quarterly or as needed

#### Airports

**File**: `airports.dat` (CSV)
**Records**: 7,698 airports worldwide

| Field | Description | Example |
|-------|-------------|---------|
| id | OpenFlights ID | 3830 |
| name | Airport name | "Los Angeles International Airport" |
| city | City name | "Los Angeles" |
| country | Country | "United States" |
| iata | IATA code | "LAX" |
| icao | ICAO code | "KLAX" |
| latitude | Decimal degrees | 33.9425 |
| longitude | Decimal degrees | -118.408 |
| altitude | Feet | 125 |
| timezone | Hours offset | -8 |
| dst | DST rule | "A" |
| tz_database | Timezone name | "America/Los_Angeles" |

```python
# Download and load
import pandas as pd

AIRPORTS_URL = "https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat"

airports_df = pd.read_csv(
    AIRPORTS_URL,
    header=None,
    names=[
        "id", "name", "city", "country", "iata", "icao",
        "latitude", "longitude", "altitude", "timezone",
        "dst", "tz_database", "type", "source"
    ]
)

# Filter to major airports with IATA codes
major_airports = airports_df[
    (airports_df["iata"].notna()) &
    (airports_df["iata"] != "\\N") &
    (airports_df["iata"].str.len() == 3)
]
```

#### Airlines

**File**: `airlines.dat` (CSV)
**Records**: 6,162 airlines

| Field | Description | Example |
|-------|-------------|---------|
| id | OpenFlights ID | 24 |
| name | Airline name | "American Airlines" |
| alias | Alias | "AA" |
| iata | IATA code | "AA" |
| icao | ICAO code | "AAL" |
| callsign | Callsign | "AMERICAN" |
| country | Country | "United States" |
| active | Is active | "Y" |

```python
AIRLINES_URL = "https://raw.githubusercontent.com/jpatokal/openflights/master/data/airlines.dat"

airlines_df = pd.read_csv(
    AIRLINES_URL,
    header=None,
    names=["id", "name", "alias", "iata", "icao", "callsign", "country", "active"]
)

# Filter to active airlines with IATA codes
active_airlines = airlines_df[
    (airlines_df["active"] == "Y") &
    (airlines_df["iata"].notna()) &
    (airlines_df["iata"] != "\\N")
]
```

#### Routes

**File**: `routes.dat` (CSV)
**Records**: 67,663 routes

| Field | Description | Example |
|-------|-------------|---------|
| airline | Airline IATA | "AA" |
| airline_id | OpenFlights ID | 24 |
| source | Origin IATA | "LAX" |
| source_id | OpenFlights ID | 3830 |
| dest | Destination IATA | "JFK" |
| dest_id | OpenFlights ID | 3797 |
| codeshare | Is codeshare | "Y" or "" |
| stops | Number of stops | 0 |
| equipment | Aircraft types | "738 320" |

```python
ROUTES_URL = "https://raw.githubusercontent.com/jpatokal/openflights/master/data/routes.dat"

routes_df = pd.read_csv(
    ROUTES_URL,
    header=None,
    names=[
        "airline", "airline_id", "source", "source_id",
        "dest", "dest_id", "codeshare", "stops", "equipment"
    ]
)

# Direct routes only
direct_routes = routes_df[routes_df["stops"] == 0]
```

---

### Aircraft Types

**Source**: Manual curation from common aircraft
**Records**: ~50 types

```python
AIRCRAFT_TYPES = [
    # Narrow-body (domestic/short-haul)
    {"code": "A319", "name": "Airbus A319", "category": "narrow", "seats": 140, "range_nm": 3700},
    {"code": "A320", "name": "Airbus A320", "category": "narrow", "seats": 180, "range_nm": 3300},
    {"code": "A321", "name": "Airbus A321", "category": "narrow", "seats": 220, "range_nm": 3200},
    {"code": "B737", "name": "Boeing 737-800", "category": "narrow", "seats": 175, "range_nm": 2935},
    {"code": "B738", "name": "Boeing 737 MAX 8", "category": "narrow", "seats": 178, "range_nm": 3550},
    {"code": "E190", "name": "Embraer E190", "category": "regional", "seats": 100, "range_nm": 2400},

    # Wide-body (long-haul)
    {"code": "A350", "name": "Airbus A350-900", "category": "wide", "seats": 325, "range_nm": 8100},
    {"code": "A380", "name": "Airbus A380", "category": "wide", "seats": 550, "range_nm": 8000},
    {"code": "B777", "name": "Boeing 777-300ER", "category": "wide", "seats": 365, "range_nm": 7370},
    {"code": "B787", "name": "Boeing 787-9", "category": "wide", "seats": 290, "range_nm": 7635},
    {"code": "B789", "name": "Boeing 787-10", "category": "wide", "seats": 330, "range_nm": 6430},
]
```

---

## Database Tables for Reference Data

### airports

```sql
CREATE TABLE airports (
    id SERIAL PRIMARY KEY,
    iata VARCHAR(3) UNIQUE NOT NULL,
    icao VARCHAR(4),
    name VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    country VARCHAR(100) NOT NULL,
    latitude DECIMAL(9, 6),
    longitude DECIMAL(9, 6),
    timezone VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_airports_iata ON airports(iata);
CREATE INDEX idx_airports_city ON airports(city);
```

### airlines

```sql
CREATE TABLE airlines (
    id SERIAL PRIMARY KEY,
    iata VARCHAR(2) UNIQUE NOT NULL,
    icao VARCHAR(3),
    name VARCHAR(255) NOT NULL,
    country VARCHAR(100),
    active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_airlines_iata ON airlines(iata);
```

### aircraft_types

```sql
CREATE TABLE aircraft_types (
    id SERIAL PRIMARY KEY,
    code VARCHAR(10) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    category VARCHAR(20) NOT NULL,  -- 'regional', 'narrow', 'wide'
    typical_seats INTEGER,
    range_nm INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### routes

```sql
CREATE TABLE routes (
    id SERIAL PRIMARY KEY,
    airline_iata VARCHAR(2) NOT NULL,
    origin_iata VARCHAR(3) NOT NULL,
    destination_iata VARCHAR(3) NOT NULL,
    typical_duration_minutes INTEGER,
    distance_km INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),

    UNIQUE (airline_iata, origin_iata, destination_iata)
);

CREATE INDEX idx_routes_origin ON routes(origin_iata);
CREATE INDEX idx_routes_destination ON routes(destination_iata);
CREATE INDEX idx_routes_airline ON routes(airline_iata);
```

---

## Data Loading Script

```python
# scripts/load_reference_data.py

import asyncio
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_session
from app.models import Airport, Airline, AircraftType, Route

OPENFLIGHTS_BASE = "https://raw.githubusercontent.com/jpatokal/openflights/master/data"


async def load_airports(session: AsyncSession):
    """Load airports from OpenFlights."""

    print("Loading airports...")
    df = pd.read_csv(
        f"{OPENFLIGHTS_BASE}/airports.dat",
        header=None,
        names=[
            "id", "name", "city", "country", "iata", "icao",
            "latitude", "longitude", "altitude", "timezone",
            "dst", "tz_database", "type", "source"
        ]
    )

    # Filter valid IATA codes
    df = df[(df["iata"].notna()) & (df["iata"] != "\\N") & (df["iata"].str.len() == 3)]

    airports = [
        Airport(
            iata=row["iata"],
            icao=row["icao"] if row["icao"] != "\\N" else None,
            name=row["name"],
            city=row["city"],
            country=row["country"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            timezone=row["tz_database"] if row["tz_database"] != "\\N" else None
        )
        for _, row in df.iterrows()
    ]

    session.add_all(airports)
    await session.commit()
    print(f"Loaded {len(airports)} airports")


async def load_airlines(session: AsyncSession):
    """Load airlines from OpenFlights."""

    print("Loading airlines...")
    df = pd.read_csv(
        f"{OPENFLIGHTS_BASE}/airlines.dat",
        header=None,
        names=["id", "name", "alias", "iata", "icao", "callsign", "country", "active"]
    )

    # Filter active airlines with IATA codes
    df = df[
        (df["active"] == "Y") &
        (df["iata"].notna()) &
        (df["iata"] != "\\N") &
        (df["iata"].str.len() == 2)
    ]

    airlines = [
        Airline(
            iata=row["iata"],
            icao=row["icao"] if row["icao"] != "\\N" else None,
            name=row["name"],
            country=row["country"] if row["country"] != "\\N" else None,
            active=True
        )
        for _, row in df.iterrows()
    ]

    session.add_all(airlines)
    await session.commit()
    print(f"Loaded {len(airlines)} airlines")


async def load_routes(session: AsyncSession):
    """Load routes from OpenFlights."""

    print("Loading routes...")
    df = pd.read_csv(
        f"{OPENFLIGHTS_BASE}/routes.dat",
        header=None,
        names=[
            "airline", "airline_id", "source", "source_id",
            "dest", "dest_id", "codeshare", "stops", "equipment"
        ]
    )

    # Direct routes only, valid IATA codes
    df = df[
        (df["stops"] == 0) &
        (df["airline"].str.len() == 2) &
        (df["source"].str.len() == 3) &
        (df["dest"].str.len() == 3)
    ]

    # Deduplicate
    df = df.drop_duplicates(subset=["airline", "source", "dest"])

    routes = [
        Route(
            airline_iata=row["airline"],
            origin_iata=row["source"],
            destination_iata=row["dest"]
        )
        for _, row in df.iterrows()
    ]

    session.add_all(routes)
    await session.commit()
    print(f"Loaded {len(routes)} routes")


async def load_aircraft_types(session: AsyncSession):
    """Load aircraft types (manual data)."""

    print("Loading aircraft types...")
    types = [
        AircraftType(code="A319", name="Airbus A319", category="narrow", typical_seats=140, range_nm=3700),
        AircraftType(code="A320", name="Airbus A320", category="narrow", typical_seats=180, range_nm=3300),
        AircraftType(code="A321", name="Airbus A321", category="narrow", typical_seats=220, range_nm=3200),
        AircraftType(code="B737", name="Boeing 737-800", category="narrow", typical_seats=175, range_nm=2935),
        AircraftType(code="B738", name="Boeing 737 MAX 8", category="narrow", typical_seats=178, range_nm=3550),
        AircraftType(code="E190", name="Embraer E190", category="regional", typical_seats=100, range_nm=2400),
        AircraftType(code="A350", name="Airbus A350-900", category="wide", typical_seats=325, range_nm=8100),
        AircraftType(code="A380", name="Airbus A380", category="wide", typical_seats=550, range_nm=8000),
        AircraftType(code="B777", name="Boeing 777-300ER", category="wide", typical_seats=365, range_nm=7370),
        AircraftType(code="B787", name="Boeing 787-9", category="wide", typical_seats=290, range_nm=7635),
        AircraftType(code="B789", name="Boeing 787-10", category="wide", typical_seats=330, range_nm=6430),
    ]

    session.add_all(types)
    await session.commit()
    print(f"Loaded {len(types)} aircraft types")


async def main():
    """Load all reference data."""

    async with get_session() as session:
        await load_airports(session)
        await load_airlines(session)
        await load_aircraft_types(session)
        await load_routes(session)

    print("Reference data loaded successfully!")


if __name__ == "__main__":
    asyncio.run(main())
```

---

## Usage

### Initial Setup

```bash
# Load reference data (run once)
python scripts/load_reference_data.py
```

### Refresh Data

```bash
# Re-download and reload (quarterly)
python scripts/load_reference_data.py --refresh
```

---

## Data Counts Summary

| Table | Records | Source | Refresh |
|-------|---------|--------|---------|
| airports | ~5,000 | OpenFlights | Quarterly |
| airlines | ~1,000 | OpenFlights | Quarterly |
| aircraft_types | ~50 | Manual | As needed |
| routes | ~40,000 | OpenFlights | Quarterly |
