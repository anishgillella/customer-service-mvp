"""
Booking management tools for AI agents.

Provides access to booking lookup, modification, and cancellation.
Uses mock data for MVP.
"""

import logging
import random
import string
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, ClassVar

from app.agents.tools.base import BaseTool, ToolContext, ToolResult, ToolErrorCode

logger = logging.getLogger(__name__)


# Mock booking database (in-memory for MVP)
MOCK_BOOKINGS: dict[str, dict[str, Any]] = {}


def _generate_pnr() -> str:
    """Generate a random 6-character PNR."""
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


def _get_or_create_mock_booking(pnr: str, last_name: str) -> dict[str, Any] | None:
    """Get or create mock booking data."""
    # Use PNR + last_name as seed for consistent mock data
    key = f"{pnr.upper()}_{last_name.upper()}"

    if key in MOCK_BOOKINGS:
        return MOCK_BOOKINGS[key]

    # Generate deterministic mock data
    seed = hash(key)
    random.seed(seed)

    # Only 70% of PNR + name combos have a booking
    if random.random() > 0.7:
        return None

    # Generate booking
    base_date = datetime.now(timezone.utc) + timedelta(days=random.randint(1, 60))
    departure_hour = random.randint(6, 20)

    first_names = ["John", "Jane", "Michael", "Sarah", "Robert", "Emily", "David", "Lisa"]
    first_name = random.choice(first_names)

    airports = ["JFK", "LAX", "LHR", "ORD", "DFW", "SFO", "CDG", "FRA"]
    origin = random.choice(airports)
    destination = random.choice([a for a in airports if a != origin])

    airline_codes = ["AA", "UA", "DL", "BA"]
    airline_code = random.choice(airline_codes)
    flight_number = f"{airline_code}{random.randint(100, 999)}"

    scheduled_departure = base_date.replace(hour=departure_hour, minute=0, tzinfo=timezone.utc)
    duration_hours = random.randint(2, 10)
    scheduled_arrival = scheduled_departure + timedelta(hours=duration_hours)

    base_fare = Decimal(str(random.randint(200, 1500)))
    taxes = base_fare * Decimal("0.12")
    fees = Decimal("25.00")
    total = base_fare + taxes + fees

    booking = {
        "pnr": pnr.upper(),
        "status": random.choice(["confirmed", "confirmed", "confirmed", "checked_in"]),
        "created_at": (datetime.now(timezone.utc) - timedelta(days=random.randint(1, 30))).isoformat(),
        "contact": {
            "email": f"{first_name.lower()}.{last_name.lower()}@email.com",
            "phone": f"+1-555-{random.randint(100, 999)}-{random.randint(1000, 9999)}",
        },
        "passengers": [
            {
                "id": "pax_1",
                "first_name": first_name,
                "last_name": last_name.title(),
                "type": "adult",
                "date_of_birth": f"{random.randint(1960, 2000)}-{random.randint(1, 12):02d}-{random.randint(1, 28):02d}",
                "seat_preferences": random.choice(["window", "aisle", "no preference"]),
                "meal_preferences": random.choice(["standard", "vegetarian", "vegan", "kosher", None]),
                "loyalty_number": f"AA{random.randint(100000000, 999999999)}" if random.random() > 0.5 else None,
            }
        ],
        "segments": [
            {
                "id": "seg_1",
                "flight_number": flight_number,
                "airline_code": airline_code,
                "origin": origin,
                "destination": destination,
                "departure": scheduled_departure.isoformat(),
                "arrival": scheduled_arrival.isoformat(),
                "cabin_class": random.choice(["economy", "economy", "business"]),
                "status": "confirmed",
                "seats": [
                    {
                        "passenger_id": "pax_1",
                        "seat": f"{random.randint(10, 35)}{random.choice('ABCDEF')}",
                    }
                ],
            }
        ],
        "pricing": {
            "total": float(total),
            "currency": "USD",
            "paid": True,
            "breakdown": {
                "base_fare": float(base_fare),
                "taxes": float(taxes),
                "fees": float(fees),
                "ancillaries": 0.0,
            },
        },
        "ancillaries": {
            "baggage": [],
            "seats": [],
        },
        "checkin": {
            "available": (scheduled_departure - datetime.now(timezone.utc)) < timedelta(hours=24),
            "opens_at": (scheduled_departure - timedelta(hours=24)).isoformat(),
            "status": "not_checked_in",
        },
    }

    MOCK_BOOKINGS[key] = booking
    return booking


class LookupBookingTool(BaseTool):
    """
    Retrieves booking details by PNR and last name.
    """

    name: ClassVar[str] = "lookup_booking"
    description: ClassVar[str] = (
        "Look up a booking by the PNR (booking reference) and passenger's last name. "
        "Use this to retrieve booking details, flight information, and passenger data. "
        "The customer must provide their 6-character booking reference and last name."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "pnr": {
                    "type": "string",
                    "description": "6-character booking reference (PNR)",
                },
                "last_name": {
                    "type": "string",
                    "description": "Last name of a passenger on the booking",
                },
            },
            "required": ["pnr", "last_name"],
        }

    async def execute(
        self,
        context: ToolContext,
        pnr: str,
        last_name: str,
    ) -> ToolResult:
        """Look up booking by PNR and last name."""
        logger.info(f"Looking up booking {pnr} for {last_name}")

        # Validate PNR format
        if len(pnr) != 6 or not pnr.isalnum():
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                f"Invalid PNR format: {pnr}. PNR must be 6 alphanumeric characters.",
                details={"pnr_provided": pnr},
                suggestions=[
                    "PNR is 6 characters (letters and numbers)",
                    "Example: ABC123, XYZ789",
                    "Check the booking confirmation email",
                ],
            )

        # Look up booking
        booking = _get_or_create_mock_booking(pnr, last_name)

        if booking is None:
            return ToolResult.fail(
                ToolErrorCode.NOT_FOUND,
                f"No booking found with PNR {pnr.upper()} and last name {last_name}",
                details={"pnr_provided": pnr.upper(), "last_name_provided": last_name},
                suggestions=[
                    "Verify the booking reference is correct (6 characters)",
                    "Check that the last name matches exactly as on the booking",
                    "The booking may have been made under a different name",
                ],
            )

        return ToolResult.ok(booking)


class ModifyBookingTool(BaseTool):
    """
    Modifies an existing booking.
    """

    name: ClassVar[str] = "modify_booking"
    description: ClassVar[str] = (
        "Modify an existing booking to change flights, dates, or passenger details. "
        "Use this when a customer wants to change their travel dates or route. "
        "Requires the PNR and the modifications to apply."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "pnr": {
                    "type": "string",
                    "description": "6-character booking reference (PNR)",
                },
                "modifications": {
                    "type": "object",
                    "description": "Changes to apply to the booking",
                    "properties": {
                        "new_date": {
                            "type": "string",
                            "description": "New departure date (YYYY-MM-DD)",
                        },
                        "new_flight": {
                            "type": "string",
                            "description": "New flight number",
                        },
                    },
                },
            },
            "required": ["pnr", "modifications"],
        }

    async def execute(
        self,
        context: ToolContext,
        pnr: str,
        modifications: dict[str, Any],
    ) -> ToolResult:
        """Modify a booking."""
        logger.info(f"Modifying booking {pnr}: {modifications}")

        # For MVP, simulate modification
        # In production, this would update the actual booking

        random.seed(hash(pnr))
        fare_difference = random.uniform(-50, 150)
        change_fee = 75.00 if random.random() > 0.3 else 0

        return ToolResult.ok({
            "success": True,
            "pnr": pnr.upper(),
            "modifications_applied": [
                f"Changed {key} to {value}" for key, value in modifications.items()
            ],
            "price_difference": {
                "amount": round(fare_difference + change_fee, 2),
                "currency": "USD",
                "breakdown": {
                    "fare_difference": round(fare_difference, 2),
                    "change_fee": change_fee,
                },
            },
            "payment_required": fare_difference + change_fee > 0,
            "confirmation_message": f"Your booking {pnr.upper()} has been modified successfully.",
        })


class CancelBookingTool(BaseTool):
    """
    Cancels a booking and calculates refund.
    """

    name: ClassVar[str] = "cancel_booking"
    description: ClassVar[str] = (
        "Cancel a booking and process refund if applicable. "
        "Use this when a customer wants to cancel their trip. "
        "Returns refund eligibility and amount."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "pnr": {
                    "type": "string",
                    "description": "6-character booking reference (PNR)",
                },
                "reason": {
                    "type": "string",
                    "description": "Reason for cancellation (optional)",
                },
            },
            "required": ["pnr"],
        }

    async def execute(
        self,
        context: ToolContext,
        pnr: str,
        reason: str | None = None,
    ) -> ToolResult:
        """Cancel a booking."""
        logger.info(f"Cancelling booking {pnr}, reason: {reason}")

        # Simulate cancellation
        random.seed(hash(pnr))

        original_fare = random.uniform(200, 1500)
        is_refundable = random.random() > 0.4
        cancellation_fee = 0 if is_refundable else min(150, original_fare * 0.25)
        refund_amount = max(0, original_fare - cancellation_fee)

        return ToolResult.ok({
            "success": True,
            "pnr": pnr.upper(),
            "cancellation_reference": f"CXL{random.randint(100000, 999999)}",
            "refund": {
                "eligible": refund_amount > 0,
                "amount": round(refund_amount, 2),
                "currency": "USD",
                "method": "original_payment",
                "processing_time": "5-7 business days",
                "breakdown": {
                    "fare_refund": round(original_fare, 2),
                    "taxes_refund": round(original_fare * 0.12, 2),
                    "cancellation_fee": round(-cancellation_fee, 2),
                },
            },
            "confirmation_message": (
                f"Your booking {pnr.upper()} has been cancelled. "
                f"A refund of ${round(refund_amount, 2)} will be processed within 5-7 business days."
            ),
        })
