"""
FlightSegment model - Links bookings to flights with booking-specific info.
"""

import uuid
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.booking import Booking
    from app.models.flight import Flight
    from app.models.seat_assignment import SeatAssignment


class CabinClass(str, Enum):
    """Cabin class options."""

    ECONOMY = "economy"
    PREMIUM_ECONOMY = "premium_economy"
    BUSINESS = "business"
    FIRST = "first"


class FlightSegment(Base, UUIDMixin, TimestampMixin):
    """
    FlightSegment model linking bookings to flights.

    Contains booking-specific information like cabin class and fare basis.
    """

    __tablename__ = "flight_segments"

    # Booking relationship
    booking_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Flight relationship
    flight_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("flights.id", ondelete="SET NULL"),
        nullable=True,  # Allow null if flight is deleted
    )

    # Segment order in itinerary (1, 2, 3...)
    segment_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Cabin and fare
    cabin_class: Mapped[CabinClass] = mapped_column(
        String(20), nullable=False, default=CabinClass.ECONOMY
    )
    fare_basis: Mapped[str | None] = mapped_column(String(20), nullable=True)  # Fare code
    fare_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)

    # Check-in status
    checked_in: Mapped[bool] = mapped_column(default=False, nullable=False)
    boarding_pass_issued: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Relationships
    booking: Mapped["Booking"] = relationship("Booking", back_populates="segments")
    flight: Mapped["Flight"] = relationship("Flight", back_populates="segments")
    seat_assignments: Mapped[list["SeatAssignment"]] = relationship(
        "SeatAssignment", back_populates="flight_segment", cascade="all, delete-orphan"
    )

    # Indexes
    __table_args__ = (
        Index("ix_flight_segments_booking", "booking_id"),
        Index("ix_flight_segments_flight", "flight_id"),
        Index("ix_flight_segments_booking_order", "booking_id", "segment_order"),
    )

    def __repr__(self) -> str:
        return f"<FlightSegment booking={self.booking_id} segment={self.segment_order}>"
