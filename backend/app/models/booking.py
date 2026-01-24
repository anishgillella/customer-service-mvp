"""
Booking model - Flight bookings with PNR.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant
    from app.models.passenger import Passenger
    from app.models.flight_segment import FlightSegment
    from app.models.seat_assignment import SeatAssignment
    from app.models.conversation import Conversation


class BookingStatus(str, Enum):
    """Booking lifecycle states."""

    PENDING = "pending"  # Created but not confirmed
    CONFIRMED = "confirmed"  # Confirmed and active
    CHECKED_IN = "checked_in"  # Passenger checked in
    COMPLETED = "completed"  # Travel completed
    CANCELLED = "cancelled"  # Cancelled
    MODIFIED = "modified"  # Modified (status after change)


class Booking(Base, UUIDMixin, TimestampMixin):
    """
    Booking model for flight reservations.

    Each booking has a unique PNR (Passenger Name Record) within a tenant.
    """

    __tablename__ = "bookings"

    # Tenant relationship
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Booking reference
    pnr: Mapped[str] = mapped_column(String(10), nullable=False)  # 6-char reference

    # Status
    status: Mapped[BookingStatus] = mapped_column(
        String(50), nullable=False, default=BookingStatus.PENDING
    )

    # Contact info
    contact_email: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Pricing
    base_fare: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    taxes: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    fees: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")

    # Loyalty
    loyalty_number: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Cancellation tracking
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Relationships
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="bookings")
    passengers: Mapped[list["Passenger"]] = relationship(
        "Passenger", back_populates="booking", cascade="all, delete-orphan"
    )
    segments: Mapped[list["FlightSegment"]] = relationship(
        "FlightSegment", back_populates="booking", cascade="all, delete-orphan"
    )
    seat_assignments: Mapped[list["SeatAssignment"]] = relationship(
        "SeatAssignment", back_populates="booking", cascade="all, delete-orphan"
    )
    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation", back_populates="booking"
    )

    # Indexes
    __table_args__ = (
        Index("ix_bookings_tenant_pnr", "tenant_id", "pnr", unique=True),
        Index("ix_bookings_tenant_status", "tenant_id", "status"),
        Index("ix_bookings_contact_email", "tenant_id", "contact_email"),
        Index("ix_bookings_tenant", "tenant_id"),
    )

    def __repr__(self) -> str:
        return f"<Booking {self.pnr} ({self.status})>"

    @property
    def is_active(self) -> bool:
        """Check if booking is active (not cancelled or completed)."""
        return self.status not in (BookingStatus.CANCELLED, BookingStatus.COMPLETED)

    @property
    def can_modify(self) -> bool:
        """Check if booking can be modified."""
        return self.status in (BookingStatus.CONFIRMED, BookingStatus.PENDING)

    @property
    def can_cancel(self) -> bool:
        """Check if booking can be cancelled."""
        return self.status in (
            BookingStatus.CONFIRMED,
            BookingStatus.PENDING,
            BookingStatus.MODIFIED,
        )
