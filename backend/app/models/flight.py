"""
Flight model - Flight schedule and status information.

Note: Flights are shared across all tenants (no tenant_id).
"""

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin


class FlightStatus(str, Enum):
    """Flight status values."""

    SCHEDULED = "scheduled"
    DELAYED = "delayed"
    BOARDING = "boarding"
    DEPARTED = "departed"
    IN_AIR = "in_air"
    LANDED = "landed"
    ARRIVED = "arrived"
    CANCELLED = "cancelled"
    DIVERTED = "diverted"


class Flight(Base, UUIDMixin, TimestampMixin):
    """
    Flight model for schedule and real-time status.

    This is shared data (no tenant_id) as flight information
    is universal across all travel companies.
    """

    __tablename__ = "flights"

    # Flight identification
    flight_number: Mapped[str] = mapped_column(String(10), nullable=False)  # e.g., AA123
    airline_code: Mapped[str] = mapped_column(String(3), nullable=False)  # e.g., AA

    # Route
    origin: Mapped[str] = mapped_column(String(3), nullable=False)  # Airport code
    destination: Mapped[str] = mapped_column(String(3), nullable=False)  # Airport code

    # Schedule
    scheduled_departure: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    scheduled_arrival: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    # Actual times (filled when available)
    actual_departure: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    actual_arrival: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Status
    status: Mapped[FlightStatus] = mapped_column(
        String(50), nullable=False, default=FlightStatus.SCHEDULED
    )
    delay_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Aircraft
    aircraft_type: Mapped[str | None] = mapped_column(String(20), nullable=True)  # e.g., A320

    # Airport info
    departure_terminal: Mapped[str | None] = mapped_column(String(10), nullable=True)
    departure_gate: Mapped[str | None] = mapped_column(String(10), nullable=True)
    arrival_terminal: Mapped[str | None] = mapped_column(String(10), nullable=True)
    arrival_gate: Mapped[str | None] = mapped_column(String(10), nullable=True)

    # Relationships
    segments: Mapped[list["FlightSegment"]] = relationship(
        "FlightSegment", back_populates="flight"
    )

    # Indexes
    __table_args__ = (
        Index("ix_flights_number_date", "flight_number", "scheduled_departure"),
        Index("ix_flights_origin_date", "origin", "scheduled_departure"),
        Index("ix_flights_destination_date", "destination", "scheduled_departure"),
        Index("ix_flights_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<Flight {self.flight_number} {self.origin}->{self.destination}>"

    @property
    def is_delayed(self) -> bool:
        """Check if flight is delayed."""
        return self.status == FlightStatus.DELAYED or (
            self.delay_minutes is not None and self.delay_minutes > 0
        )

    @property
    def duration_minutes(self) -> int:
        """Calculate scheduled flight duration in minutes."""
        delta = self.scheduled_arrival - self.scheduled_departure
        return int(delta.total_seconds() / 60)


# Import here to avoid circular imports
from app.models.flight_segment import FlightSegment
