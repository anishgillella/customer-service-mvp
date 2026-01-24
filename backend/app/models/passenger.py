"""
Passenger model - Passengers on bookings.
"""

import uuid
from datetime import date
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.booking import Booking
    from app.models.seat_assignment import SeatAssignment


class PassengerType(str, Enum):
    """Passenger type categories."""

    ADULT = "adult"
    CHILD = "child"
    INFANT = "infant"


class SeatPreference(str, Enum):
    """Seat preference options."""

    WINDOW = "window"
    AISLE = "aisle"
    MIDDLE = "middle"
    NO_PREFERENCE = "no_preference"


class Passenger(Base, UUIDMixin, TimestampMixin):
    """
    Passenger model for travelers on a booking.

    Each passenger belongs to a single booking.
    """

    __tablename__ = "passengers"

    # Booking relationship
    booking_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Name
    first_name: Mapped[str] = mapped_column(String(255), nullable=False)
    last_name: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str | None] = mapped_column(String(10), nullable=True)  # Mr, Mrs, Ms, Dr

    # Personal info
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    passenger_type: Mapped[PassengerType] = mapped_column(
        String(20), nullable=False, default=PassengerType.ADULT
    )

    # Contact (optional, per passenger)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Travel documents
    passport_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    passport_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    nationality: Mapped[str | None] = mapped_column(String(3), nullable=True)  # ISO country code

    # Preferences
    seat_preference: Mapped[SeatPreference | None] = mapped_column(String(20), nullable=True)
    meal_preference: Mapped[str | None] = mapped_column(String(50), nullable=True)  # VGML, KSML, etc.
    special_requests: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Loyalty
    frequent_flyer_number: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Relationships
    booking: Mapped["Booking"] = relationship("Booking", back_populates="passengers")
    seat_assignments: Mapped[list["SeatAssignment"]] = relationship(
        "SeatAssignment", back_populates="passenger", cascade="all, delete-orphan"
    )

    # Indexes
    __table_args__ = (
        Index("ix_passengers_booking", "booking_id"),
        Index("ix_passengers_last_name", "last_name"),
    )

    def __repr__(self) -> str:
        return f"<Passenger {self.first_name} {self.last_name}>"

    @property
    def full_name(self) -> str:
        """Get full name with title."""
        parts = [self.title, self.first_name, self.last_name]
        return " ".join(p for p in parts if p)

    @property
    def is_adult(self) -> bool:
        """Check if passenger is an adult."""
        return self.passenger_type == PassengerType.ADULT
