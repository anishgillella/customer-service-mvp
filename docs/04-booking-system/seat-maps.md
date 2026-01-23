# Seat Maps

## Overview

The seat map system provides interactive seat selection for passengers. It includes aircraft configurations, real-time availability, and pricing for premium seats.

---

## Aircraft Configurations

### Supported Aircraft Types

| Aircraft | Rows | Config | Total Seats | Cabins |
|----------|------|--------|-------------|--------|
| A320 | 30 | 3-3 | 180 | Economy only |
| A321 | 36 | 3-3 | 220 | Economy + Business |
| B737-800 | 32 | 3-3 | 189 | Economy only |
| B737 MAX 8 | 30 | 3-3 | 178 | Economy + Premium |
| A350-900 | 40 | 3-3-3 | 350 | All classes |
| B777-300ER | 42 | 3-4-3 | 396 | All classes |
| B787-9 | 38 | 3-3-3 | 290 | All classes |

### Configuration Data Model

```python
@dataclass
class AircraftConfig:
    """
    Complete aircraft seat configuration.
    """
    aircraft_type: str              # A320, B777, etc.
    aircraft_name: str              # "Airbus A320"

    # Cabins front to back
    cabins: List[CabinConfig]

    # Aircraft-wide features
    has_wifi: bool
    has_power_outlets: bool
    has_entertainment: bool

    # Visual
    svg_template: str               # SVG template for rendering


@dataclass
class CabinConfig:
    """
    Configuration for a single cabin class.
    """
    cabin_class: CabinClass         # first, business, premium, economy
    start_row: int
    end_row: int
    seat_letters: str               # "ABCDEF" or "ABCDEFGHJ"
    aisle_after: List[str]          # ["C", "D"] means aisle after C and D

    # Row-level configurations
    rows: List[RowConfig]


@dataclass
class RowConfig:
    """
    Per-row configuration.
    """
    row_number: int
    row_type: RowType               # standard, exit, bulkhead

    # Seat-level overrides
    missing_seats: List[str]        # ["A", "F"] for rows with no window
    blocked_seats: List[str]        # Crew seats, etc.

    # Features
    extra_legroom: bool
    bassinet_available: bool


class RowType(Enum):
    STANDARD = "standard"
    EXIT = "exit"
    BULKHEAD = "bulkhead"
    PREMIUM = "premium"
```

### Example: A320 Configuration

```python
A320_CONFIG = AircraftConfig(
    aircraft_type="A320",
    aircraft_name="Airbus A320",
    cabins=[
        CabinConfig(
            cabin_class=CabinClass.ECONOMY,
            start_row=1,
            end_row=30,
            seat_letters="ABCDEF",
            aisle_after=["C"],
            rows=[
                RowConfig(row_number=1, row_type=RowType.BULKHEAD, extra_legroom=True),
                RowConfig(row_number=12, row_type=RowType.EXIT, extra_legroom=True),
                RowConfig(row_number=13, row_type=RowType.EXIT, extra_legroom=True),
                # Rows 2-11, 14-30 are standard
            ]
        )
    ],
    has_wifi=True,
    has_power_outlets=True,
    has_entertainment=False
)
```

---

## Seat Data Model

```python
@dataclass
class Seat:
    """
    Individual seat on an aircraft.
    """
    code: str                       # "14A"
    row: int                        # 14
    letter: str                     # "A"

    # Status
    available: bool
    status: SeatStatus              # available, occupied, blocked

    # Characteristics
    seat_type: SeatType             # window, middle, aisle
    features: List[SeatFeature]     # extra_legroom, power, etc.
    restrictions: List[str]         # "No children", "Emergency exit capable"

    # Pricing
    price: Decimal                  # Additional cost (0 for standard)
    price_tier: str                 # "standard", "preferred", "extra_legroom"

    # Position for rendering
    position_x: int
    position_y: int


class SeatStatus(Enum):
    AVAILABLE = "available"
    OCCUPIED = "occupied"           # Already booked
    BLOCKED = "blocked"             # Crew, disabled
    HELD = "held"                   # Temporarily held


class SeatType(Enum):
    WINDOW = "window"
    MIDDLE = "middle"
    AISLE = "aisle"


class SeatFeature(Enum):
    EXTRA_LEGROOM = "extra_legroom"
    POWER_OUTLET = "power"
    EXIT_ROW = "exit_row"
    BASSINET = "bassinet"
    NO_RECLINE = "no_recline"       # Last row, exit row
```

---

## Get Seat Map

### Service Implementation

```python
class SeatMapService:
    """
    Manages seat map operations.
    """

    def __init__(self, db: Database, cache: RedisCache):
        self.db = db
        self.cache = cache
        self.configs = load_aircraft_configs()

    async def get_seat_map(
        self,
        flight_id: UUID,
        cabin_class: Optional[CabinClass] = None
    ) -> SeatMap:
        """
        Get seat map for a flight with availability.
        """

        # Get flight and aircraft type
        flight = await self.db.get(Flight, flight_id)
        if not flight:
            raise FlightNotFoundError(flight_id)

        config = self.configs.get(flight.aircraft_type)
        if not config:
            raise AircraftConfigNotFoundError(flight.aircraft_type)

        # Get booked seats
        booked = await self._get_booked_seats(flight_id)
        blocked = await self._get_blocked_seats(flight_id)

        # Build seat map
        cabins = []
        for cabin_config in config.cabins:
            if cabin_class and cabin_config.cabin_class != cabin_class:
                continue

            rows = []
            for row_num in range(cabin_config.start_row, cabin_config.end_row + 1):
                row_config = self._get_row_config(cabin_config, row_num)
                seats = []

                for letter in cabin_config.seat_letters:
                    seat_code = f"{row_num}{letter}"

                    if letter in row_config.missing_seats:
                        continue

                    status = SeatStatus.AVAILABLE
                    if seat_code in booked:
                        status = SeatStatus.OCCUPIED
                    elif seat_code in blocked or letter in row_config.blocked_seats:
                        status = SeatStatus.BLOCKED

                    seat = Seat(
                        code=seat_code,
                        row=row_num,
                        letter=letter,
                        available=(status == SeatStatus.AVAILABLE),
                        status=status,
                        seat_type=self._determine_seat_type(letter, cabin_config),
                        features=self._get_seat_features(row_config, letter),
                        restrictions=self._get_restrictions(row_config),
                        price=self._calculate_seat_price(row_config, letter),
                        price_tier=self._get_price_tier(row_config, letter)
                    )
                    seats.append(seat)

                rows.append(SeatRow(
                    row_number=row_num,
                    row_type=row_config.row_type,
                    seats=seats
                ))

            cabins.append(Cabin(
                cabin_class=cabin_config.cabin_class,
                rows=rows
            ))

        return SeatMap(
            flight_id=flight_id,
            aircraft=AircraftInfo(
                type=config.aircraft_type,
                name=config.aircraft_name
            ),
            cabins=cabins,
            legend=self._build_legend()
        )

    def _determine_seat_type(
        self,
        letter: str,
        cabin_config: CabinConfig
    ) -> SeatType:
        """Determine if seat is window, middle, or aisle."""
        letters = cabin_config.seat_letters
        aisles = cabin_config.aisle_after

        # Window = first or last letter
        if letter == letters[0] or letter == letters[-1]:
            return SeatType.WINDOW

        # Aisle = adjacent to an aisle
        letter_idx = letters.index(letter)
        if letter in aisles or (letter_idx > 0 and letters[letter_idx - 1] in aisles):
            return SeatType.AISLE

        return SeatType.MIDDLE

    def _calculate_seat_price(
        self,
        row_config: RowConfig,
        letter: str
    ) -> Decimal:
        """Calculate additional price for seat."""

        base_price = Decimal("0")

        # Extra legroom rows
        if row_config.extra_legroom:
            base_price += Decimal("45.00")

        # Exit rows slightly more
        if row_config.row_type == RowType.EXIT:
            base_price += Decimal("10.00")

        # Window and aisle preferred
        # (calculated separately based on seat_type)

        return base_price
```

---

## Seat Selection

### Process Flow

```
Customer: "I'd like a window seat"
                │
                ▼
┌──────────────────────────────┐
│ Get seat map for flight      │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ Filter available window seats│
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ Present options with prices  │
│ "14A - $0, 12A - $45"        │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ Customer selects 14A         │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ Hold seat (5 min timeout)    │
└──────────────┬───────────────┘
               │
               ▼
┌──────────────────────────────┐
│ Confirm assignment           │
└──────────────────────────────┘
```

### Implementation

```python
async def select_seat(
    self,
    booking_id: UUID,
    passenger_id: UUID,
    segment_id: UUID,
    seat_code: str
) -> SeatSelection:
    """
    Assign a seat to a passenger.
    """

    # Validate booking ownership
    booking = await self.db.get(Booking, booking_id)
    if not booking:
        raise BookingNotFoundError(booking_id)

    passenger = await self.db.get(Passenger, passenger_id)
    if not passenger or passenger.booking_id != booking_id:
        raise PassengerNotFoundError(passenger_id)

    segment = await self.db.get(BookingSegment, segment_id)
    if not segment or segment.booking_id != booking_id:
        raise SegmentNotFoundError(segment_id)

    # Get seat map and validate availability
    seat_map = await self.get_seat_map(segment.flight_id)
    seat = seat_map.get_seat(seat_code)

    if not seat:
        raise SeatNotFoundError(seat_code)

    if not seat.available:
        raise SeatUnavailableError(f"Seat {seat_code} is not available")

    # Check restrictions
    if seat.restrictions:
        for restriction in seat.restrictions:
            if not self._passenger_meets_restriction(passenger, restriction):
                raise SeatRestrictionError(
                    f"Passenger cannot sit in {seat_code}: {restriction}"
                )

    async with self.db.transaction():
        # Remove existing seat selection for this passenger/segment
        await self.db.delete(
            SeatAssignment,
            SeatAssignment.passenger_id == passenger_id,
            SeatAssignment.segment_id == segment_id
        )

        # Create new assignment
        assignment = SeatAssignment(
            id=uuid4(),
            booking_id=booking_id,
            passenger_id=passenger_id,
            segment_id=segment_id,
            seat_number=seat_code,
            seat_price=seat.price
        )
        await self.db.insert(assignment)

        # Update booking total if seat has additional cost
        if seat.price > 0:
            booking.total_price += seat.price
            await self.db.update(booking)

    return assignment
```

---

## AI Agent Tools

### Get Seat Map Tool

```python
@tool(name="get_seat_map")
async def get_seat_map(
    flight_id: str,
    cabin_class: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get available seats for a flight.

    Args:
        flight_id: Flight ID from booking or search
        cabin_class: Optional filter for specific cabin (economy, business, first)

    Returns:
        Seat map with availability and pricing
    """

    service = get_seat_map_service()
    seat_map = await service.get_seat_map(
        flight_id=UUID(flight_id),
        cabin_class=CabinClass(cabin_class) if cabin_class else None
    )

    # Summarize for AI
    available_by_type = {"window": [], "aisle": [], "middle": []}
    extra_legroom = []

    for cabin in seat_map.cabins:
        for row in cabin.rows:
            for seat in row.seats:
                if seat.available:
                    available_by_type[seat.seat_type.value].append({
                        "code": seat.code,
                        "price": float(seat.price)
                    })
                    if SeatFeature.EXTRA_LEGROOM in seat.features:
                        extra_legroom.append(seat.code)

    return {
        "success": True,
        "aircraft": seat_map.aircraft.name,
        "summary": {
            "window_seats": len(available_by_type["window"]),
            "aisle_seats": len(available_by_type["aisle"]),
            "middle_seats": len(available_by_type["middle"]),
            "extra_legroom": len(extra_legroom)
        },
        "available_window": available_by_type["window"][:5],
        "available_aisle": available_by_type["aisle"][:5],
        "extra_legroom_seats": extra_legroom[:5],
        "message": f"The {seat_map.aircraft.name} has "
                  f"{len(available_by_type['window'])} window seats, "
                  f"{len(available_by_type['aisle'])} aisle seats, and "
                  f"{len(extra_legroom)} extra legroom options available."
    }
```

### Select Seat Tool

```python
@tool(name="select_seat")
async def select_seat(
    pnr: str,
    passenger_name: str,
    seat: str,
    segment_number: int = 1
) -> Dict[str, Any]:
    """
    Select a specific seat for a passenger.

    Args:
        pnr: Booking reference
        passenger_name: Full name of passenger (e.g., "John Smith")
        seat: Seat code (e.g., "14A", "23C")
        segment_number: Which flight segment (1 for first flight, 2 for return)

    Returns:
        Confirmation of seat assignment
    """

    service = get_seat_map_service()

    try:
        result = await service.select_seat_by_name(
            pnr=pnr,
            passenger_name=passenger_name,
            seat_code=seat.upper(),
            segment_number=segment_number,
            tenant_id=get_current_tenant_id()
        )

        price_msg = ""
        if result.seat_price > 0:
            price_msg = f" This seat has an additional cost of ${result.seat_price:.2f}."

        return {
            "success": True,
            "seat": result.seat_number,
            "passenger": passenger_name,
            "price": float(result.seat_price),
            "message": f"I've assigned seat {result.seat_number} to {passenger_name}.{price_msg}"
        }

    except SeatUnavailableError:
        return {
            "success": False,
            "error": "seat_unavailable",
            "message": f"Sorry, seat {seat} is no longer available. Would you like me to suggest some alternatives?"
        }

    except SeatRestrictionError as e:
        return {
            "success": False,
            "error": "seat_restricted",
            "message": str(e)
        }
```

---

## Seat Map Rendering (Frontend)

### SVG-Based Rendering

```typescript
interface SeatMapProps {
  seatMap: SeatMap;
  selectedSeats: string[];
  onSeatClick: (seatCode: string) => void;
}

const SeatMapViewer: React.FC<SeatMapProps> = ({
  seatMap,
  selectedSeats,
  onSeatClick
}) => {
  const getSeatColor = (seat: Seat): string => {
    if (selectedSeats.includes(seat.code)) return '#22c55e'; // Green
    if (!seat.available) return '#6b7280'; // Gray
    if (seat.features.includes('extra_legroom')) return '#3b82f6'; // Blue
    return '#e5e7eb'; // Light gray
  };

  return (
    <svg viewBox="0 0 200 800" className="seat-map">
      {/* Aircraft outline */}
      <path d="M100,0 L150,100 L150,700 L100,800 L50,700 L50,100 Z"
            fill="#f3f4f6" stroke="#d1d5db" />

      {/* Cabins */}
      {seatMap.cabins.map(cabin => (
        <g key={cabin.cabinClass} className={`cabin-${cabin.cabinClass}`}>
          {cabin.rows.map(row => (
            <g key={row.rowNumber} className="seat-row">
              {row.seats.map(seat => (
                <g key={seat.code}
                   onClick={() => seat.available && onSeatClick(seat.code)}
                   className={seat.available ? 'cursor-pointer' : 'cursor-not-allowed'}>
                  <rect
                    x={seat.positionX}
                    y={seat.positionY}
                    width={16}
                    height={18}
                    rx={2}
                    fill={getSeatColor(seat)}
                  />
                  <text
                    x={seat.positionX + 8}
                    y={seat.positionY + 12}
                    fontSize={8}
                    textAnchor="middle"
                    fill={seat.available ? '#1f2937' : '#9ca3af'}
                  >
                    {seat.letter}
                  </text>
                </g>
              ))}
              {/* Row number */}
              <text x={25} y={row.seats[0]?.positionY + 12} fontSize={8}>
                {row.rowNumber}
              </text>
            </g>
          ))}
        </g>
      ))}
    </svg>
  );
};
```

### Legend

```typescript
const SeatLegend: React.FC = () => (
  <div className="flex gap-4 text-sm">
    <div className="flex items-center gap-1">
      <div className="w-4 h-4 bg-gray-200 rounded" />
      <span>Available</span>
    </div>
    <div className="flex items-center gap-1">
      <div className="w-4 h-4 bg-gray-500 rounded" />
      <span>Occupied</span>
    </div>
    <div className="flex items-center gap-1">
      <div className="w-4 h-4 bg-blue-500 rounded" />
      <span>Extra Legroom</span>
    </div>
    <div className="flex items-center gap-1">
      <div className="w-4 h-4 bg-green-500 rounded" />
      <span>Selected</span>
    </div>
  </div>
);
```
