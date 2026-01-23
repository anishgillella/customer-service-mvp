# Pricing Engine

## Overview

The pricing engine calculates fares dynamically based on multiple factors. For MVP, we use a mock pricing algorithm that produces realistic results without connecting to actual revenue management systems.

---

## Pricing Components

```
┌─────────────────────────────────────────────────────────────────┐
│                      TOTAL PRICE                                 │
│                                                                  │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │                    BASE FARE                             │  │
│   │   Route base × Cabin multiplier × Demand factor          │  │
│   └─────────────────────────────────────────────────────────┘  │
│                            +                                     │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │                     TAXES                                │  │
│   │   Government taxes + Airport fees + Security fees        │  │
│   └─────────────────────────────────────────────────────────┘  │
│                            +                                     │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │                     FEES                                 │  │
│   │   Booking fee + Payment fee + Service charges            │  │
│   └─────────────────────────────────────────────────────────┘  │
│                            +                                     │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │                  ANCILLARIES                             │  │
│   │   Baggage + Seats + Meals + Insurance                    │  │
│   └─────────────────────────────────────────────────────────┘  │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Pricing Model

### Data Structures

```python
@dataclass
class PriceCalculation:
    """
    Complete price breakdown for a booking.
    """
    # Per passenger type
    fares: Dict[PassengerType, FareBreakdown]

    # Totals
    base_total: Decimal
    tax_total: Decimal
    fee_total: Decimal
    ancillary_total: Decimal
    grand_total: Decimal

    currency: str
    fare_basis: str                 # Fare code (Y, B, M, etc.)

    # Metadata
    rules: FareRules
    calculated_at: datetime


@dataclass
class FareBreakdown:
    """
    Fare breakdown for one passenger type.
    """
    passenger_type: PassengerType   # adult, child, infant
    quantity: int

    base_fare: Decimal
    taxes: Decimal
    fees: Decimal
    per_passenger: Decimal
    total: Decimal


@dataclass
class FareRules:
    """
    Rules associated with this fare.
    """
    refundable: bool
    changeable: bool
    change_fee: Decimal
    cancel_fee: Decimal
    advance_purchase_days: int
    min_stay: Optional[int]         # Minimum nights
    max_stay: Optional[int]         # Maximum nights
    blackout_dates: List[date]
```

---

## Pricing Factors

### Base Fare Calculation

```python
class PricingEngine:
    """
    Calculates fares based on multiple factors.
    """

    # Base prices per km for economy (in USD cents)
    BASE_RATE_PER_KM = Decimal("0.08")

    # Cabin class multipliers
    CABIN_MULTIPLIERS = {
        CabinClass.ECONOMY: Decimal("1.0"),
        CabinClass.PREMIUM_ECONOMY: Decimal("1.8"),
        CabinClass.BUSINESS: Decimal("4.0"),
        CabinClass.FIRST: Decimal("8.0")
    }

    # Day of week factors
    DAY_OF_WEEK_FACTORS = {
        0: Decimal("1.1"),   # Monday - business travel
        1: Decimal("1.1"),   # Tuesday - business travel
        2: Decimal("1.0"),   # Wednesday
        3: Decimal("1.1"),   # Thursday - business travel
        4: Decimal("1.2"),   # Friday - weekend start
        5: Decimal("1.0"),   # Saturday - leisure
        6: Decimal("1.15"),  # Sunday - return travel
    }

    def calculate_base_fare(
        self,
        route: Route,
        departure_date: date,
        cabin_class: CabinClass
    ) -> Decimal:
        """
        Calculate base fare before taxes and fees.
        """

        # Distance-based pricing
        distance_price = route.distance_km * self.BASE_RATE_PER_KM

        # Apply cabin multiplier
        cabin_price = distance_price * self.CABIN_MULTIPLIERS[cabin_class]

        # Apply demand factor (days until departure)
        demand_factor = self._calculate_demand_factor(departure_date)
        demand_price = cabin_price * demand_factor

        # Apply day of week factor
        dow_factor = self.DAY_OF_WEEK_FACTORS[departure_date.weekday()]
        dow_price = demand_price * dow_factor

        # Apply route competitiveness factor
        route_factor = self._get_route_factor(route)
        final_price = dow_price * route_factor

        # Round to nearest dollar
        return Decimal(round(final_price, 0))

    def _calculate_demand_factor(self, departure_date: date) -> Decimal:
        """
        Higher prices as departure approaches.
        """
        days_until = (departure_date - date.today()).days

        if days_until <= 0:
            return Decimal("2.5")     # Same day - premium
        elif days_until <= 3:
            return Decimal("2.0")     # Very last minute
        elif days_until <= 7:
            return Decimal("1.5")     # Last week
        elif days_until <= 14:
            return Decimal("1.2")     # Two weeks out
        elif days_until <= 30:
            return Decimal("1.0")     # Sweet spot
        elif days_until <= 60:
            return Decimal("0.9")     # Early booking
        else:
            return Decimal("0.85")    # Very early

    def _get_route_factor(self, route: Route) -> Decimal:
        """
        Adjust based on route competitiveness.
        Competitive routes (JFK-LAX) cheaper, monopoly routes more expensive.
        """
        # Mock: use route_id hash to generate consistent factor
        hash_val = hash(f"{route.origin}{route.destination}") % 100
        return Decimal("0.8") + Decimal(hash_val) / Decimal("250")
```

### Availability-Based Pricing

```python
def apply_availability_factor(
    self,
    base_price: Decimal,
    seats_remaining: int,
    total_seats: int
) -> Decimal:
    """
    Increase price as seats sell out.
    """
    occupancy = 1 - (seats_remaining / total_seats)

    if occupancy >= 0.95:
        factor = Decimal("1.5")    # Nearly sold out
    elif occupancy >= 0.85:
        factor = Decimal("1.3")    # High demand
    elif occupancy >= 0.70:
        factor = Decimal("1.15")   # Moderate demand
    elif occupancy >= 0.50:
        factor = Decimal("1.0")    # Normal
    else:
        factor = Decimal("0.9")    # Low demand discount

    return base_price * factor
```

---

## Taxes and Fees

### Tax Components

```python
@dataclass
class TaxBreakdown:
    """
    Itemized tax breakdown.
    """
    # US-specific taxes
    us_excise_tax: Decimal          # 7.5% of base fare (US domestic)
    segment_fee: Decimal            # $4.50 per segment
    security_fee: Decimal           # $5.60 per enplanement
    pfc: Decimal                    # Passenger Facility Charge ($4.50 per airport)

    # International taxes
    international_departure_tax: Decimal
    international_arrival_tax: Decimal
    fuel_surcharge: Decimal

    # Carrier fees
    carrier_surcharge: Decimal


class TaxCalculator:
    """
    Calculates taxes and fees.
    """

    def calculate_taxes(
        self,
        base_fare: Decimal,
        route: Route,
        segments: int
    ) -> TaxBreakdown:
        """
        Calculate all applicable taxes.
        """

        if route.is_domestic_us:
            return self._calculate_us_domestic_taxes(base_fare, route, segments)
        elif route.is_international:
            return self._calculate_international_taxes(base_fare, route, segments)
        else:
            return self._calculate_generic_taxes(base_fare, route, segments)

    def _calculate_us_domestic_taxes(
        self,
        base_fare: Decimal,
        route: Route,
        segments: int
    ) -> TaxBreakdown:
        """Calculate US domestic flight taxes."""

        return TaxBreakdown(
            us_excise_tax=base_fare * Decimal("0.075"),
            segment_fee=Decimal("4.50") * segments,
            security_fee=Decimal("5.60") * 2,  # Each way
            pfc=Decimal("4.50") * len(route.airports),
            international_departure_tax=Decimal("0"),
            international_arrival_tax=Decimal("0"),
            fuel_surcharge=Decimal("0"),
            carrier_surcharge=Decimal("0")
        )

    def _calculate_international_taxes(
        self,
        base_fare: Decimal,
        route: Route,
        segments: int
    ) -> TaxBreakdown:
        """Calculate international flight taxes."""

        return TaxBreakdown(
            us_excise_tax=Decimal("0"),
            segment_fee=Decimal("0"),
            security_fee=Decimal("5.60"),
            pfc=Decimal("0"),
            international_departure_tax=Decimal("40.00"),
            international_arrival_tax=Decimal("20.00"),
            fuel_surcharge=base_fare * Decimal("0.15"),
            carrier_surcharge=Decimal("50.00")
        )
```

### Fee Structure

```python
@dataclass
class FeeStructure:
    """
    Booking fees (tenant-configurable).
    """
    booking_fee: Decimal = Decimal("0.00")       # Per booking
    service_fee: Decimal = Decimal("0.00")       # Per passenger
    payment_fee_percent: Decimal = Decimal("0")  # % of total

    # Channel-specific fees
    agent_fee: Decimal = Decimal("0.00")         # Phone booking
    web_discount: Decimal = Decimal("0.00")      # Online booking discount
```

---

## Passenger Type Pricing

### Discounts by Passenger Type

```python
PASSENGER_DISCOUNTS = {
    PassengerType.ADULT: Decimal("1.0"),      # Full fare
    PassengerType.CHILD: Decimal("0.75"),     # 25% off
    PassengerType.INFANT: Decimal("0.10"),    # 90% off (lap infant)
}

def calculate_passenger_fares(
    self,
    base_fare: Decimal,
    taxes: TaxBreakdown,
    passengers: PassengerCount
) -> Dict[PassengerType, FareBreakdown]:
    """
    Calculate fares for each passenger type.
    """

    fares = {}
    total_taxes = taxes.total()

    for pax_type, count in [
        (PassengerType.ADULT, passengers.adults),
        (PassengerType.CHILD, passengers.children),
        (PassengerType.INFANT, passengers.infants)
    ]:
        if count == 0:
            continue

        discount = PASSENGER_DISCOUNTS[pax_type]
        pax_base = base_fare * discount
        pax_taxes = total_taxes * discount

        fares[pax_type] = FareBreakdown(
            passenger_type=pax_type,
            quantity=count,
            base_fare=pax_base,
            taxes=pax_taxes,
            fees=Decimal("0"),  # Fees typically per booking, not per pax
            per_passenger=pax_base + pax_taxes,
            total=(pax_base + pax_taxes) * count
        )

    return fares
```

---

## Ancillaries

### Baggage Pricing

```python
@dataclass
class BaggagePricing:
    """
    Baggage fee structure.
    """
    first_checked: Decimal = Decimal("35.00")
    second_checked: Decimal = Decimal("45.00")
    additional: Decimal = Decimal("150.00")
    overweight_fee: Decimal = Decimal("100.00")  # Over 50 lbs
    oversize_fee: Decimal = Decimal("150.00")    # Over 62 linear inches

    # Included bags by fare class
    included_bags: Dict[CabinClass, int] = field(default_factory=lambda: {
        CabinClass.ECONOMY: 0,
        CabinClass.PREMIUM_ECONOMY: 1,
        CabinClass.BUSINESS: 2,
        CabinClass.FIRST: 3
    })


def calculate_baggage_fees(
    self,
    cabin_class: CabinClass,
    checked_bags: int,
    passengers: int
) -> Decimal:
    """
    Calculate total baggage fees.
    """
    pricing = self.baggage_pricing
    included = pricing.included_bags[cabin_class]
    paid_bags = max(0, checked_bags - included) * passengers

    total = Decimal("0")
    for i in range(paid_bags):
        bag_num = (i % (checked_bags - included)) + 1  # Per passenger
        if bag_num == 1:
            total += pricing.first_checked
        elif bag_num == 2:
            total += pricing.second_checked
        else:
            total += pricing.additional

    return total
```

### Seat Pricing

```python
SEAT_TIER_PRICING = {
    "standard": Decimal("0.00"),
    "preferred": Decimal("15.00"),      # Aisle/window in good rows
    "extra_legroom": Decimal("45.00"),  # Exit rows, bulkhead
    "premium": Decimal("75.00"),        # Best economy seats
}
```

---

## Fare Classes

### Economy Fare Classes

```python
@dataclass
class FareClass:
    """
    Fare class definition.
    """
    code: str                       # Y, B, M, H, K, etc.
    name: str
    cabin: CabinClass
    refundable: bool
    changeable: bool
    change_fee: Decimal
    cancel_fee: Decimal
    advance_purchase: int           # Days before departure
    price_factor: Decimal           # Multiplier on base


ECONOMY_FARE_CLASSES = [
    FareClass(
        code="Y",
        name="Full Economy",
        cabin=CabinClass.ECONOMY,
        refundable=True,
        changeable=True,
        change_fee=Decimal("0"),
        cancel_fee=Decimal("0"),
        advance_purchase=0,
        price_factor=Decimal("1.5")
    ),
    FareClass(
        code="B",
        name="Economy Flex",
        cabin=CabinClass.ECONOMY,
        refundable=False,
        changeable=True,
        change_fee=Decimal("75"),
        cancel_fee=Decimal("150"),
        advance_purchase=3,
        price_factor=Decimal("1.2")
    ),
    FareClass(
        code="M",
        name="Economy Standard",
        cabin=CabinClass.ECONOMY,
        refundable=False,
        changeable=True,
        change_fee=Decimal("150"),
        cancel_fee=Decimal("200"),
        advance_purchase=7,
        price_factor=Decimal("1.0")
    ),
    FareClass(
        code="K",
        name="Economy Saver",
        cabin=CabinClass.ECONOMY,
        refundable=False,
        changeable=False,
        change_fee=Decimal("250"),
        cancel_fee=Decimal("0"),  # No refund
        advance_purchase=14,
        price_factor=Decimal("0.8")
    ),
]
```

---

## Complete Pricing Flow

```python
async def calculate_price(
    self,
    flight: Flight,
    passengers: PassengerCount,
    cabin_class: CabinClass,
    ancillaries: Optional[AncillarySelection] = None
) -> PriceCalculation:
    """
    Complete pricing calculation.
    """

    # 1. Calculate base fare
    route = await self._get_route(flight.origin, flight.destination)
    base_fare = self.calculate_base_fare(route, flight.departure_date, cabin_class)

    # 2. Apply availability factor
    availability = await self._get_availability(flight.id, cabin_class)
    adjusted_fare = self.apply_availability_factor(
        base_fare,
        availability.seats_remaining,
        availability.total_seats
    )

    # 3. Determine fare class
    days_until = (flight.departure_date - date.today()).days
    fare_class = self._select_fare_class(days_until, cabin_class)
    final_base = adjusted_fare * fare_class.price_factor

    # 4. Calculate taxes
    taxes = self.tax_calculator.calculate_taxes(
        final_base,
        route,
        segments=1
    )

    # 5. Calculate fees
    fees = self._calculate_fees(final_base)

    # 6. Calculate per-passenger fares
    passenger_fares = self.calculate_passenger_fares(
        final_base,
        taxes,
        passengers
    )

    # 7. Calculate ancillaries
    ancillary_total = Decimal("0")
    if ancillaries:
        ancillary_total = self._calculate_ancillaries(
            ancillaries,
            cabin_class,
            passengers.total
        )

    # 8. Build final calculation
    base_total = sum(f.base_fare * f.quantity for f in passenger_fares.values())
    tax_total = sum(f.taxes * f.quantity for f in passenger_fares.values())

    return PriceCalculation(
        fares=passenger_fares,
        base_total=base_total,
        tax_total=tax_total,
        fee_total=fees,
        ancillary_total=ancillary_total,
        grand_total=base_total + tax_total + fees + ancillary_total,
        currency="USD",
        fare_basis=fare_class.code,
        rules=FareRules(
            refundable=fare_class.refundable,
            changeable=fare_class.changeable,
            change_fee=fare_class.change_fee,
            cancel_fee=fare_class.cancel_fee,
            advance_purchase_days=fare_class.advance_purchase
        ),
        calculated_at=datetime.utcnow()
    )
```

---

## AI Agent Integration

The pricing engine is called internally by booking tools. Agents don't directly call pricing, but can explain prices:

```python
@tool(name="explain_price")
async def explain_price(
    flight_id: str,
    cabin_class: str = "economy"
) -> Dict[str, Any]:
    """
    Get price breakdown for a flight.

    Args:
        flight_id: Flight to price
        cabin_class: Cabin class

    Returns:
        Detailed price breakdown
    """

    engine = get_pricing_engine()
    calculation = await engine.calculate_price(
        flight_id=flight_id,
        passengers=PassengerCount(adults=1),
        cabin_class=CabinClass(cabin_class)
    )

    return {
        "success": True,
        "breakdown": {
            "base_fare": float(calculation.base_total),
            "taxes": float(calculation.tax_total),
            "fees": float(calculation.fee_total),
            "total": float(calculation.grand_total)
        },
        "fare_rules": {
            "refundable": calculation.rules.refundable,
            "changeable": calculation.rules.changeable,
            "change_fee": float(calculation.rules.change_fee)
        },
        "message": f"The fare is ${calculation.grand_total:.2f} "
                  f"(${calculation.base_total:.2f} base + "
                  f"${calculation.tax_total:.2f} taxes). "
                  f"{'Refundable' if calculation.rules.refundable else 'Non-refundable'}."
    }
```
