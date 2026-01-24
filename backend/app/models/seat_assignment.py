"""
SeatAssignment model - Seat assignments for passengers.
"""

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.booking import Booking
    from app.models.passenger import Passenger
    from app.models.flight_segment import FlightSegment


class SeatAssignment(Base, UUIDMixin, TimestampMixin):
    """
    SeatAssignment model for passenger seat selections.

    Links a passenger to a specific seat on a flight segment.
    """

    __tablename__ = "seat_assignments"

    # Booking relationship (for easy querying)
    booking_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Passenger relationship
    passenger_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("passengers.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Flight segment relationship
    flight_segment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("flight_segments.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Seat info
    seat_number: Mapped[str] = mapped_column(String(5), nullable=False)  # e.g., "14A"
    seat_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=0
    )  # Extra cost for premium seats

    # Seat characteristics (for display)
    is_window: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_aisle: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_exit_row: Mapped[bool] = mapped_column(default=False, nullable=False)
    has_extra_legroom: Mapped[bool] = mapped_column(default=False, nullable=False)

    # Relationships
    booking: Mapped["Booking"] = relationship("Booking", back_populates="seat_assignments")
    passenger: Mapped["Passenger"] = relationship("Passenger", back_populates="seat_assignments")
    flight_segment: Mapped["FlightSegment"] = relationship(
        "FlightSegment", back_populates="seat_assignments"
    )

    # Indexes
    __table_args__ = (
        Index("ix_seat_assignments_booking", "booking_id"),
        Index("ix_seat_assignments_passenger", "passenger_id"),
        Index("ix_seat_assignments_segment", "flight_segment_id"),
        # Ensure unique seat per flight segment
        Index(
            "ix_seat_assignments_segment_seat",
            "flight_segment_id",
            "seat_number",
            unique=True,
        ),
    )

    def __repr__(self) -> str:
        return f"<SeatAssignment {self.seat_number}>"
