"""
Database models for Humoniq.

All models are imported here for easy access and to ensure
they are registered with SQLAlchemy before migrations.
"""

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDMixin
from app.models.tenant import Tenant, TenantStatus, TenantType
from app.models.user import User, UserRole
from app.models.customer import Customer, LoyaltyTier
from app.models.flight import Flight, FlightStatus
from app.models.booking import Booking, BookingStatus
from app.models.passenger import Passenger, PassengerType, SeatPreference
from app.models.flight_segment import FlightSegment, CabinClass
from app.models.seat_assignment import SeatAssignment
from app.models.conversation import (
    Conversation,
    ConversationStatus,
    Channel,
    AgentType,
    ResolvedBy,
)
from app.models.message import Message, MessageRole
from app.models.ticket import Ticket, TicketStatus, TicketPriority
from app.models.knowledge_document import KnowledgeDocument, DocumentCategory
from app.models.analytics_event import AnalyticsEvent
from app.models.conversation_analytics import (
    ConversationAnalytics,
    IntentCategory,
    Sentiment,
    SentimentTrend,
    ResolutionStatus,
    EffortLevel,
    Complexity,
    UrgencyLevel,
    ChurnRisk,
    RevenueImpact,
    EscalationRisk,
)

__all__ = [
    # Base
    "Base",
    "TimestampMixin",
    "SoftDeleteMixin",
    "UUIDMixin",
    # Tenant
    "Tenant",
    "TenantType",
    "TenantStatus",
    # User
    "User",
    "UserRole",
    # Customer
    "Customer",
    "LoyaltyTier",
    # Flight
    "Flight",
    "FlightStatus",
    # Booking
    "Booking",
    "BookingStatus",
    # Passenger
    "Passenger",
    "PassengerType",
    "SeatPreference",
    # FlightSegment
    "FlightSegment",
    "CabinClass",
    # SeatAssignment
    "SeatAssignment",
    # Conversation
    "Conversation",
    "ConversationStatus",
    "Channel",
    "AgentType",
    "ResolvedBy",
    # Message
    "Message",
    "MessageRole",
    # Ticket
    "Ticket",
    "TicketStatus",
    "TicketPriority",
    # KnowledgeDocument
    "KnowledgeDocument",
    "DocumentCategory",
    # AnalyticsEvent
    "AnalyticsEvent",
    # ConversationAnalytics
    "ConversationAnalytics",
    "IntentCategory",
    "Sentiment",
    "SentimentTrend",
    "ResolutionStatus",
    "EffortLevel",
    "Complexity",
    "UrgencyLevel",
    "ChurnRisk",
    "RevenueImpact",
    "EscalationRisk",
]
