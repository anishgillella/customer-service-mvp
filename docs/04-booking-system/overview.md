# Booking System Overview

## Introduction

The booking system is a **mock implementation** that simulates a real airline/OTA booking engine. It provides realistic booking operations without connecting to actual GDS (Global Distribution System) or NDC (New Distribution Capability) APIs.

This allows AI agents to perform complete booking workflows during demos while maintaining realistic data structures and business logic.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           BOOKING SYSTEM                                     │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                        BOOKING SERVICE                               │  │
│   │                                                                      │  │
│   │   • Search flights                                                  │  │
│   │   • Create bookings                                                 │  │
│   │   • Modify bookings                                                 │  │
│   │   • Cancel bookings                                                 │  │
│   │   • Manage passengers                                               │  │
│   │   • Handle ancillaries                                              │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                      │                                       │
│           ┌──────────────────────────┼──────────────────────────┐           │
│           ▼                          ▼                          ▼           │
│   ┌───────────────┐          ┌───────────────┐          ┌───────────────┐  │
│   │    FLIGHT     │          │    PRICING    │          │   INVENTORY   │  │
│   │    SERVICE    │          │    ENGINE     │          │   MANAGER     │  │
│   │               │          │               │          │               │  │
│   │ • Real-time   │          │ • Base fares  │          │ • Seat maps   │  │
│   │   status via  │          │ • Taxes/fees  │          │ • Availability│  │
│   │   AeroAPI     │          │ • Ancillaries │          │ • Overbooking │  │
│   │ • Schedules   │          │ • Dynamic     │          │               │  │
│   └───────────────┘          └───────────────┘          └───────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              DATABASE                                        │
│                                                                              │
│   bookings │ passengers │ flight_segments │ seat_assignments │ flights     │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Data Flow

### Creating a Booking

```
1. Customer: "Book me on AA123 tomorrow"
                    │
                    ▼
2. AI Agent extracts: flight=AA123, date=tomorrow
                    │
                    ▼
3. search_flights() tool called
   ├── Query flight schedules
   ├── Check availability
   ├── Calculate pricing
   └── Return options
                    │
                    ▼
4. Customer confirms selection
                    │
                    ▼
5. create_booking() tool called
   ├── Generate PNR
   ├── Create booking record
   ├── Add passengers
   ├── Assign flight segments
   ├── Calculate total price
   └── Send confirmation
                    │
                    ▼
6. Booking confirmed with PNR: ABC123
```

---

## Key Components

### 1. Flight Service

Responsible for flight data:

| Function | Source | Purpose |
|----------|--------|---------|
| Real-time status | AeroAPI | Live delays, gates, cancellations |
| Schedules | AviationStack + Mock | Future flight availability |
| Aircraft info | Static data | Seat configurations |

### 2. Pricing Engine

Calculates fares dynamically:

```
Total Price = Base Fare + Taxes + Fees + Ancillaries

Base Fare factors:
├── Route distance
├── Days until departure
├── Cabin class
├── Seat availability
└── Day of week
```

### 3. Inventory Manager

Manages availability:

- Seat maps per aircraft type
- Real-time seat availability
- Overbooking logic (for realism)
- Ancillary inventory (meals, bags)

---

## Booking Lifecycle

```
                    ┌─────────────┐
                    │   CREATED   │
                    └──────┬──────┘
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
      ┌───────────────┐         ┌───────────────┐
      │   CONFIRMED   │         │   CANCELLED   │
      └───────┬───────┘         └───────────────┘
              │
              ├────────────┐
              ▼            ▼
      ┌───────────────┐  ┌───────────────┐
      │  CHECKED_IN   │  │   MODIFIED    │
      └───────┬───────┘  └───────┬───────┘
              │                  │
              ▼                  │
      ┌───────────────┐         │
      │   COMPLETED   │◄────────┘
      └───────────────┘
```

### Status Definitions

| Status | Description | Allowed Actions |
|--------|-------------|-----------------|
| `created` | Booking initiated, pending payment | Confirm, Cancel |
| `confirmed` | Payment received, booking active | Modify, Cancel, Check-in |
| `checked_in` | Passenger checked in | View boarding pass |
| `completed` | Flight completed | View history |
| `cancelled` | Booking cancelled | View refund status |
| `modified` | Changes made to booking | Same as confirmed |

---

## PNR Generation

Passenger Name Record (PNR) format:

```python
def generate_pnr() -> str:
    """
    Generate a 6-character alphanumeric PNR.
    Format: [A-Z0-9]{6}
    Examples: ABC123, XY7890, KLMNOP
    """
    import random
    import string

    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choices(chars, k=6))
```

### PNR Rules

- 6 characters, alphanumeric
- Unique per tenant
- Used for booking lookup
- Combined with last name for verification

---

## Integration with AI Agents

### Available Tools

| Tool | Purpose | Agent Access |
|------|---------|--------------|
| `search_flights` | Find available flights | All agents |
| `lookup_booking` | Retrieve booking by PNR | All agents |
| `create_booking` | Create new booking | Main, VIP |
| `modify_booking` | Change booking details | Main, VIP |
| `cancel_booking` | Cancel and refund | Main, VIP, Complaints |
| `get_seat_map` | Get aircraft seat layout | All agents |
| `select_seat` | Assign seat to passenger | Main, VIP |
| `add_baggage` | Add checked bags | Main, VIP |
| `process_checkin` | Check in passenger | Main, VIP |
| `get_boarding_pass` | Generate boarding pass | All agents |

### Tool Response Format

All booking tools return structured responses:

```python
@dataclass
class ToolResponse:
    success: bool
    data: Optional[Dict[str, Any]]
    error: Optional[str]
    message: str  # Human-readable summary for AI
```

---

## Multi-Tenancy

Each tenant can have:

- **Own bookings** - Isolated booking data
- **Custom pricing rules** - Different fare structures
- **Branded confirmations** - Tenant branding on emails
- **Specific aircraft** - Different fleet configurations

```python
# All booking queries include tenant filter
bookings = await db.query(Booking).filter(
    Booking.tenant_id == tenant_id,
    Booking.pnr == pnr
).first()
```

---

## Files in This Section

| Document | Description |
|----------|-------------|
| [flight-search.md](./flight-search.md) | Flight search implementation |
| [booking-management.md](./booking-management.md) | CRUD operations |
| [seat-maps.md](./seat-maps.md) | Seat selection and maps |
| [pricing-engine.md](./pricing-engine.md) | Fare calculation logic |
