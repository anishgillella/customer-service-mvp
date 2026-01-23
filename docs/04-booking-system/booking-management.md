# Booking Management

## Overview

This document covers the complete lifecycle of booking operations: creating, retrieving, modifying, and cancelling bookings.

---

## Booking Data Model

### Core Booking Entity

```python
@dataclass
class Booking:
    """
    Complete booking record.
    """
    # Identifiers
    id: UUID
    pnr: str                        # 6-char reference (ABC123)
    tenant_id: UUID

    # Status
    status: BookingStatus
    created_at: datetime
    updated_at: datetime

    # Contact
    contact_email: str
    contact_phone: Optional[str]

    # Passengers
    passengers: List[Passenger]

    # Flight segments
    segments: List[BookingSegment]

    # Pricing
    base_fare: Decimal
    taxes: Decimal
    fees: Decimal
    total_price: Decimal
    currency: str

    # Ancillaries
    baggage: List[BaggageSelection]
    seats: List[SeatSelection]
    meals: List[MealSelection]

    # Metadata
    loyalty_number: Optional[str]
    special_requests: List[str]
    booking_source: str             # 'chat', 'voice', 'email', 'web'


class BookingStatus(Enum):
    CREATED = "created"
    CONFIRMED = "confirmed"
    CHECKED_IN = "checked_in"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    MODIFIED = "modified"


@dataclass
class Passenger:
    id: UUID
    booking_id: UUID

    # Name (as on ID)
    first_name: str
    last_name: str
    middle_name: Optional[str]

    # Details
    date_of_birth: date
    gender: str
    passenger_type: PassengerType   # adult, child, infant

    # Documents
    passport_number: Optional[str]
    passport_expiry: Optional[date]
    nationality: Optional[str]

    # Preferences
    seat_preference: Optional[str]   # window, aisle, middle
    meal_preference: Optional[str]   # vegetarian, vegan, halal, etc.

    # Loyalty
    loyalty_number: Optional[str]


@dataclass
class BookingSegment:
    id: UUID
    booking_id: UUID
    flight_id: UUID

    segment_order: int              # 1, 2, 3... for multi-leg
    cabin_class: CabinClass
    fare_basis: str                 # Fare code

    # Associated flight details
    flight: Flight


@dataclass
class SeatSelection:
    id: UUID
    booking_id: UUID
    passenger_id: UUID
    segment_id: UUID

    seat_number: str                # "14A"
    seat_price: Decimal
    features: List[str]             # ['window', 'extra_legroom']
```

---

## Create Booking

### Process Flow

```
Customer Request
       │
       ▼
┌──────────────────┐
│ Validate Input   │
│ - Passengers     │
│ - Flight exists  │
│ - Availability   │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│ Generate PNR     │
│ (unique per      │
│  tenant)         │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│ Calculate Price  │
│ - Base fare      │
│ - Taxes          │
│ - Fees           │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│ Create Records   │
│ - Booking        │
│ - Passengers     │
│ - Segments       │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│ Send Confirm     │
│ - Email          │
│ - Update memory  │
└──────────────────┘
```

### Service Implementation

```python
class BookingService:
    """
    Manages booking operations.
    """

    def __init__(
        self,
        db: Database,
        pricing: PricingEngine,
        notification: NotificationService,
        memory: Mem0Client
    ):
        self.db = db
        self.pricing = pricing
        self.notification = notification
        self.memory = memory

    async def create_booking(
        self,
        request: CreateBookingRequest,
        tenant_id: UUID,
        conversation_id: Optional[str] = None
    ) -> Booking:
        """
        Create a new booking.
        """

        # Validate flight availability
        flight = await self._get_flight(request.flight_id)
        if not flight:
            raise FlightNotFoundError(request.flight_id)

        available_seats = await self._check_availability(
            flight.id,
            request.cabin_class,
            len(request.passengers)
        )
        if available_seats < len(request.passengers):
            raise InsufficientAvailabilityError(
                f"Only {available_seats} seats available"
            )

        # Generate unique PNR
        pnr = await self._generate_unique_pnr(tenant_id)

        # Calculate pricing
        pricing = await self.pricing.calculate(
            flight=flight,
            passengers=request.passengers,
            cabin_class=request.cabin_class,
            ancillaries=request.ancillaries
        )

        # Create booking record
        async with self.db.transaction():
            booking = Booking(
                id=uuid4(),
                pnr=pnr,
                tenant_id=tenant_id,
                status=BookingStatus.CONFIRMED,
                contact_email=request.contact_email,
                contact_phone=request.contact_phone,
                base_fare=pricing.base_fare,
                taxes=pricing.taxes,
                fees=pricing.fees,
                total_price=pricing.total,
                currency=pricing.currency,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            await self.db.insert(booking)

            # Create passengers
            for pax_data in request.passengers:
                passenger = Passenger(
                    id=uuid4(),
                    booking_id=booking.id,
                    **pax_data
                )
                await self.db.insert(passenger)

            # Create flight segment
            segment = BookingSegment(
                id=uuid4(),
                booking_id=booking.id,
                flight_id=flight.id,
                segment_order=1,
                cabin_class=request.cabin_class,
                fare_basis=pricing.fare_basis
            )
            await self.db.insert(segment)

            # Decrement inventory
            await self._decrement_inventory(
                flight.id,
                request.cabin_class,
                len(request.passengers)
            )

        # Send confirmation
        await self.notification.send_booking_confirmation(booking)

        # Store in memory for future reference
        if request.customer_id:
            await self.memory.add(
                user_id=str(request.customer_id),
                content=f"Booked flight {flight.flight_number} on {flight.departure_date} (PNR: {pnr})",
                metadata={"type": "booking", "pnr": pnr}
            )

        return booking

    async def _generate_unique_pnr(self, tenant_id: UUID) -> str:
        """Generate a unique PNR for this tenant."""
        max_attempts = 10

        for _ in range(max_attempts):
            pnr = generate_pnr()

            # Check uniqueness within tenant
            existing = await self.db.query(Booking).filter(
                Booking.tenant_id == tenant_id,
                Booking.pnr == pnr
            ).first()

            if not existing:
                return pnr

        raise PNRGenerationError("Could not generate unique PNR")
```

### AI Agent Tool

```python
@tool(name="create_booking")
async def create_booking(
    flight_id: str,
    passengers: List[Dict],
    contact_email: str,
    contact_phone: Optional[str] = None,
    cabin_class: str = "economy"
) -> Dict[str, Any]:
    """
    Create a new flight booking.

    Args:
        flight_id: ID of the flight to book (from search_flights)
        passengers: List of passenger details, each with:
            - first_name: First name as on ID
            - last_name: Last name as on ID
            - date_of_birth: YYYY-MM-DD
            - passenger_type: adult, child, or infant
        contact_email: Email for confirmation
        contact_phone: Phone number (optional)
        cabin_class: economy, premium_economy, business, first

    Returns:
        Booking confirmation with PNR
    """

    service = get_booking_service()

    try:
        booking = await service.create_booking(
            CreateBookingRequest(
                flight_id=flight_id,
                passengers=passengers,
                contact_email=contact_email,
                contact_phone=contact_phone,
                cabin_class=CabinClass(cabin_class)
            ),
            tenant_id=get_current_tenant_id(),
            conversation_id=get_current_conversation_id()
        )

        return {
            "success": True,
            "pnr": booking.pnr,
            "total_price": float(booking.total_price),
            "currency": booking.currency,
            "message": f"Booking confirmed! Your reference is {booking.pnr}. "
                      f"Total: {booking.currency} {booking.total_price:.2f}. "
                      f"Confirmation sent to {contact_email}."
        }

    except InsufficientAvailabilityError as e:
        return {
            "success": False,
            "error": "insufficient_availability",
            "message": f"Sorry, there aren't enough seats available. {str(e)}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": "booking_failed",
            "message": f"I couldn't complete the booking: {str(e)}"
        }
```

---

## Lookup Booking

### Implementation

```python
async def lookup_booking(
    self,
    pnr: str,
    last_name: str,
    tenant_id: UUID
) -> Optional[Booking]:
    """
    Retrieve booking by PNR and last name verification.
    """

    booking = await self.db.query(Booking).filter(
        Booking.tenant_id == tenant_id,
        Booking.pnr == pnr.upper()
    ).first()

    if not booking:
        return None

    # Verify last name matches at least one passenger
    passengers = await self.db.query(Passenger).filter(
        Passenger.booking_id == booking.id
    ).all()

    last_name_match = any(
        p.last_name.upper() == last_name.upper()
        for p in passengers
    )

    if not last_name_match:
        raise LastNameMismatchError(
            "Last name doesn't match any passenger on this booking"
        )

    # Load related data
    booking.passengers = passengers
    booking.segments = await self._load_segments(booking.id)
    booking.seats = await self._load_seats(booking.id)
    booking.baggage = await self._load_baggage(booking.id)

    return booking
```

### AI Agent Tool

```python
@tool(name="lookup_booking")
async def lookup_booking(
    pnr: str,
    last_name: str
) -> Dict[str, Any]:
    """
    Retrieve booking details by PNR and last name.

    Args:
        pnr: 6-character booking reference (e.g., ABC123)
        last_name: Last name of any passenger on the booking

    Returns:
        Complete booking details including flights, passengers, and status
    """

    service = get_booking_service()

    try:
        booking = await service.lookup_booking(
            pnr=pnr.upper(),
            last_name=last_name,
            tenant_id=get_current_tenant_id()
        )

        if not booking:
            return {
                "success": False,
                "error": "not_found",
                "message": f"I couldn't find a booking with reference {pnr}. "
                          "Please check the PNR and try again."
            }

        return {
            "success": True,
            "booking": {
                "pnr": booking.pnr,
                "status": booking.status.value,
                "passengers": [
                    f"{p.first_name} {p.last_name}"
                    for p in booking.passengers
                ],
                "flights": [
                    {
                        "flight": s.flight.flight_number,
                        "from": s.flight.origin,
                        "to": s.flight.destination,
                        "date": s.flight.departure_time.strftime("%B %d, %Y"),
                        "time": s.flight.departure_time.strftime("%I:%M %p"),
                        "cabin": s.cabin_class.value
                    }
                    for s in booking.segments
                ],
                "total_price": float(booking.total_price),
                "currency": booking.currency
            },
            "message": f"Found booking {pnr} for {booking.passengers[0].first_name} {booking.passengers[0].last_name}"
        }

    except LastNameMismatchError:
        return {
            "success": False,
            "error": "verification_failed",
            "message": "The last name doesn't match our records. "
                      "Please verify and try again."
        }
```

---

## Modify Booking

### Allowed Modifications

| Modification | Conditions | Fees |
|-------------|------------|------|
| Date change | Same route, availability | $75-200 + fare diff |
| Name correction | Minor typos only | $0-50 |
| Add passenger | Availability | Full fare |
| Remove passenger | > 24hrs before | Refund minus fee |
| Upgrade cabin | Availability | Fare difference |
| Add baggage | Anytime | Baggage fee |
| Change seats | Availability | Seat fee difference |

### Implementation

```python
async def modify_booking(
    self,
    pnr: str,
    modifications: ModificationRequest,
    tenant_id: UUID
) -> ModificationResult:
    """
    Apply modifications to an existing booking.
    """

    booking = await self.lookup_booking(pnr, modifications.last_name, tenant_id)

    if not booking:
        raise BookingNotFoundError(pnr)

    if booking.status in [BookingStatus.CANCELLED, BookingStatus.COMPLETED]:
        raise BookingNotModifiableError(
            f"Cannot modify {booking.status.value} booking"
        )

    # Calculate modification fees
    fees = await self._calculate_modification_fees(booking, modifications)

    async with self.db.transaction():
        # Apply each modification
        if modifications.new_date:
            await self._change_date(booking, modifications.new_date, fees.date_change_fee)

        if modifications.passengers_to_add:
            await self._add_passengers(booking, modifications.passengers_to_add)

        if modifications.cabin_upgrade:
            await self._upgrade_cabin(booking, modifications.cabin_upgrade)

        if modifications.baggage:
            await self._add_baggage(booking, modifications.baggage)

        if modifications.seats:
            await self._change_seats(booking, modifications.seats)

        # Update booking
        booking.status = BookingStatus.MODIFIED
        booking.updated_at = datetime.utcnow()
        booking.total_price += fees.total
        await self.db.update(booking)

    # Send modification confirmation
    await self.notification.send_modification_confirmation(booking, modifications, fees)

    return ModificationResult(
        success=True,
        booking=booking,
        fees_charged=fees.total,
        changes_made=modifications.summary()
    )
```

---

## Cancel Booking

### Cancellation Rules

```python
@dataclass
class CancellationPolicy:
    """
    Tenant-specific cancellation rules.
    """

    # Time-based rules (hours before departure)
    full_refund_hours: int = 24           # 100% refund if > 24 hrs
    partial_refund_hours: int = 4         # 50% refund if > 4 hrs
    no_refund_hours: int = 0              # 0% refund if < 4 hrs

    # Fees
    cancellation_fee: Decimal = Decimal("75.00")

    # Non-refundable fares
    allow_non_refundable_cancel: bool = True
    non_refundable_credit: bool = True    # Issue credit instead

    def calculate_refund(
        self,
        booking: Booking,
        departure_time: datetime
    ) -> RefundCalculation:
        hours_until = (departure_time - datetime.utcnow()).total_seconds() / 3600

        if hours_until > self.full_refund_hours:
            refund_percent = 100
        elif hours_until > self.partial_refund_hours:
            refund_percent = 50
        else:
            refund_percent = 0

        gross_refund = booking.total_price * (refund_percent / 100)
        net_refund = max(Decimal("0"), gross_refund - self.cancellation_fee)

        return RefundCalculation(
            gross_amount=gross_refund,
            cancellation_fee=self.cancellation_fee,
            net_refund=net_refund,
            refund_method="original_payment"
        )
```

### AI Agent Tool

```python
@tool(name="cancel_booking")
async def cancel_booking(
    pnr: str,
    last_name: str,
    reason: Optional[str] = None
) -> Dict[str, Any]:
    """
    Cancel a booking and calculate refund.

    Args:
        pnr: Booking reference
        last_name: Passenger last name for verification
        reason: Optional cancellation reason

    Returns:
        Cancellation confirmation with refund details
    """

    service = get_booking_service()

    try:
        # First get refund estimate
        estimate = await service.get_cancellation_estimate(pnr, last_name)

        return {
            "success": True,
            "action": "confirm_cancellation",
            "pnr": pnr,
            "refund_estimate": {
                "gross": float(estimate.gross_amount),
                "fee": float(estimate.cancellation_fee),
                "net_refund": float(estimate.net_refund),
                "currency": estimate.currency
            },
            "message": f"I can cancel booking {pnr}. "
                      f"The refund would be {estimate.currency} {estimate.net_refund:.2f} "
                      f"(after a {estimate.currency} {estimate.cancellation_fee:.2f} cancellation fee). "
                      f"Would you like me to proceed?"
        }

    except BookingNotFoundError:
        return {
            "success": False,
            "error": "not_found",
            "message": f"I couldn't find booking {pnr}."
        }
```

---

## Check-In

### Process

```python
async def process_checkin(
    self,
    pnr: str,
    last_name: str,
    tenant_id: UUID,
    passengers_to_checkin: Optional[List[UUID]] = None
) -> CheckinResult:
    """
    Process online check-in.
    """

    booking = await self.lookup_booking(pnr, last_name, tenant_id)

    # Validate check-in window (24 hrs - 1 hr before departure)
    departure = booking.segments[0].flight.departure_time
    hours_until = (departure - datetime.utcnow()).total_seconds() / 3600

    if hours_until > 24:
        raise CheckinNotOpenError(
            f"Check-in opens 24 hours before departure. "
            f"Check-in will open at {(departure - timedelta(hours=24)).strftime('%B %d at %I:%M %p')}"
        )

    if hours_until < 1:
        raise CheckinClosedError(
            "Online check-in is closed. Please check in at the airport."
        )

    # Check in passengers
    passengers = passengers_to_checkin or [p.id for p in booking.passengers]
    checked_in = []

    for pax_id in passengers:
        passenger = next((p for p in booking.passengers if p.id == pax_id), None)
        if passenger:
            # Generate boarding pass
            boarding_pass = await self._generate_boarding_pass(booking, passenger)
            checked_in.append({
                "passenger": passenger,
                "boarding_pass": boarding_pass
            })

    # Update booking status
    if len(checked_in) == len(booking.passengers):
        booking.status = BookingStatus.CHECKED_IN
        await self.db.update(booking)

    return CheckinResult(
        success=True,
        checked_in_passengers=checked_in,
        booking_status=booking.status
    )
```

---

## Error Handling

| Error | HTTP Code | Response |
|-------|-----------|----------|
| `BookingNotFoundError` | 404 | "Booking not found" |
| `LastNameMismatchError` | 403 | "Verification failed" |
| `BookingNotModifiableError` | 400 | "Cannot modify this booking" |
| `InsufficientAvailabilityError` | 409 | "Not enough seats" |
| `CheckinNotOpenError` | 400 | "Check-in not yet open" |
| `CheckinClosedError` | 400 | "Check-in closed" |
