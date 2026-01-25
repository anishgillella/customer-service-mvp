"""
Seed script to create comprehensive analytics data for dashboards.

Creates 12 months of data with:
- ~50 customers with varying loyalty tiers
- ~100 conversations with realistic patterns (voice, chat, email, SMS)
- Full VAPI call data (transcripts, sentiment per turn, agent switches)
- Customer journey sequences (booking → call → email → SMS follow-up)
- Messages for each conversation
- Bookings and flights
- Tickets for escalated conversations
- Analytics events

Patterns included:
- Peak hours (9am-6pm business hours)
- Weekday bias (Mon-Fri busier)
- Seasonal trends (holiday spikes in Dec, summer travel Jun-Aug)
- Escalation patterns (frustrated customers, VIP handling)
- Channel distribution (voice 35%, chat 30%, email 20%, SMS 15%)
- Customer journey mapping with proper timestamp sequences

Run with: python -m scripts.seed_analytics_data
"""

import asyncio
import random
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, delete

from app.core.database import async_session_maker
from app.models import (
    AgentType,
    AnalyticsEvent,
    Booking,
    BookingStatus,
    CabinClass,
    Channel,
    Conversation,
    ConversationStatus,
    Customer,
    Flight,
    FlightSegment,
    FlightStatus,
    LoyaltyTier,
    Message,
    MessageRole,
    Passenger,
    PassengerType,
    ResolvedBy,
    SeatPreference,
    Tenant,
    TenantStatus,
    TenantType,
    Ticket,
    TicketPriority,
    TicketStatus,
)

# Configuration
NUM_CUSTOMERS = 50
NUM_CONVERSATIONS = 100
NUM_BOOKINGS = 40
NUM_FLIGHTS = 30
NUM_CUSTOMER_JOURNEYS = 25  # Customers with full journey sequences

# Sample data
FIRST_NAMES = [
    "James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda",
    "David", "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica",
    "Thomas", "Sarah", "Charles", "Karen", "Christopher", "Lisa", "Daniel", "Nancy",
    "Matthew", "Betty", "Anthony", "Margaret", "Mark", "Sandra", "Donald", "Ashley",
    "Steven", "Kimberly", "Paul", "Emily", "Andrew", "Donna", "Joshua", "Michelle",
    "Kenneth", "Dorothy", "Kevin", "Carol", "Brian", "Amanda", "George", "Melissa",
    "Timothy", "Deborah"
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
    "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Walker",
    "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores"
]

AIRPORTS = ["JFK", "LAX", "ORD", "DFW", "DEN", "SFO", "SEA", "LAS", "MCO", "MIA",
            "ATL", "BOS", "PHX", "IAH", "MSP", "DTW", "PHL", "LGA", "FLL", "BWI"]

AIRLINES = ["AA", "UA", "DL", "SW", "B6", "AS", "NK", "F9", "HA", "WN"]

AIRCRAFT_TYPES = ["A320", "A321", "B737", "B738", "B739", "B77W", "B788", "A319", "E175", "CRJ9"]

# Voice call transcripts - realistic conversations
VOICE_TRANSCRIPTS = {
    "flight_status": [
        {"role": "agent", "text": "Thank you for calling SkyWay Airlines. My name is Alex. How may I assist you today?"},
        {"role": "customer", "text": "Hi, I'm calling to check the status of my flight tomorrow."},
        {"role": "agent", "text": "I'd be happy to help you with that. Could you please confirm your booking reference?"},
        {"role": "customer", "text": "Yes, the booking reference is ABC123."},
        {"role": "agent", "text": "Thank you. I can see your booking here. Your flight is currently scheduled to depart on time. Would you like me to send you a notification if there are any changes?"},
        {"role": "customer", "text": "Yes, that would be great. Can you send it to my phone?"},
        {"role": "agent", "text": "I've set up SMS notifications for your flight. Is there anything else I can help you with today?"},
        {"role": "customer", "text": "No, that's all. Thank you!"},
        {"role": "agent", "text": "You're welcome! Have a wonderful flight. Thank you for choosing SkyWay Airlines."},
    ],
    "seat_change": [
        {"role": "agent", "text": "Welcome to SkyWay Airlines. I'm here to help. What can I do for you today?"},
        {"role": "customer", "text": "I need to change my seat assignment. I'm in a middle seat and need an aisle."},
        {"role": "agent", "text": "I completely understand. Let me pull up your reservation. Could you provide your booking reference?"},
        {"role": "customer", "text": "It's XYZ789."},
        {"role": "agent", "text": "I have seat 18D available which is an aisle with extra legroom. Would you like that one?"},
        {"role": "customer", "text": "That sounds perfect!"},
        {"role": "agent", "text": "Done! I've updated your seat. You'll receive an updated boarding pass via email."},
        {"role": "customer", "text": "Thank you so much!"},
    ],
    "complaint": [
        {"role": "agent", "text": "Thank you for calling SkyWay Airlines. How may I help you?"},
        {"role": "customer", "text": "I'm really frustrated. My flight was delayed 4 hours and I missed my connection!"},
        {"role": "agent", "text": "I'm truly sorry to hear about your experience. Let me look into this and see what we can do."},
        {"role": "customer", "text": "I had to stay overnight at the airport. This is unacceptable!"},
        {"role": "agent", "text": "I completely understand your frustration. Under our policy, you're eligible for compensation. I'll process a refund and add a travel voucher to your account."},
        {"role": "customer", "text": "Okay, I appreciate you handling this."},
        {"role": "agent", "text": "You'll receive $150 refund and a $200 voucher. Again, I apologize for the inconvenience."},
    ],
    "vip_concierge": [
        {"role": "agent", "text": "Good afternoon, SkyWay Platinum Concierge. This is Michael. How may I assist you?"},
        {"role": "customer", "text": "Hi, I'd like to upgrade to first class for my flight tomorrow if possible."},
        {"role": "agent", "text": "Absolutely. As a Platinum member, you have priority access. Let me check availability."},
        {"role": "customer", "text": "Great, thank you."},
        {"role": "agent", "text": "Excellent news! I can offer you a complimentary upgrade to seat 2A in First Class."},
        {"role": "customer", "text": "That would be wonderful!"},
        {"role": "agent", "text": "Done! You'll have lounge access and priority boarding. Anything else I can arrange?"},
        {"role": "customer", "text": "Can you arrange a car service from the airport?"},
        {"role": "agent", "text": "Of course! I'll coordinate with our partner. You'll receive driver details via text."},
    ],
}

# Email templates
EMAIL_TEMPLATES = {
    "booking_inquiry": {
        "subject": "Question about booking {pnr}",
        "customer": "Hi, I made a booking with reference {pnr} but haven't received confirmation. Can you resend it?\n\nThank you,\n{name}",
        "agent": "Dear {name},\n\nI've located your booking {pnr} and resent the confirmation to {email}.\n\nPlease check your spam folder if you don't see it.\n\nBest regards,\nSkyWay Support",
    },
    "refund_request": {
        "subject": "Refund Request - {pnr}",
        "customer": "Hello,\n\nMy flight was cancelled. I would like a full refund.\n\nBooking: {pnr}\n\nRegards,\n{name}",
        "agent": "Dear {name},\n\nI've initiated a full refund of ${amount}. Please allow 5-7 business days.\n\nWe've also added a $50 travel credit.\n\nBest regards,\nSkyWay Refunds",
    },
    "special_assistance": {
        "subject": "Special Assistance Request - {pnr}",
        "customer": "I'm traveling on {date} and require wheelchair assistance.\n\nBooking: {pnr}\n\nThank you,\n{name}",
        "agent": "Dear {name},\n\nWheelchair assistance has been added to booking {pnr}. Please arrive 2.5 hours early.\n\nSafe travels,\nSkyWay Accessibility Team",
    },
}

# SMS templates
SMS_TEMPLATES = {
    "notification": [
        "SkyWay: Flight {flight} to {dest} is on time. Gate {gate}. Boarding soon.",
        "SkyWay: Gate change! Flight {flight} now departing from Gate {gate}.",
        "SkyWay: Flight {flight} delayed {delay} min. New departure: {time}.",
    ],
    "confirmation": [
        "SkyWay: Booking confirmed! Ref: {pnr}. {origin}→{dest} on {date}. Details: skyway.com/manage",
    ],
    "reminder": [
        "SkyWay: Online check-in open for your flight tomorrow! skyway.com/checkin Ref: {pnr}",
    ],
    "survey": [
        "SkyWay: How was your flight? Reply 1-5 to rate. Your feedback helps us improve!",
    ],
    "customer_inquiry": [
        "Hi, need to change my flight tomorrow. Is that possible?",
        "What's the baggage allowance for my flight?",
        "Can I add an extra bag to booking {pnr}?",
    ],
    "agent_response": [
        "You can modify at skyway.com/manage or call 1-800-SKY-WAYS. Reply HELP for options.",
        "Your flight includes 1 carry-on + 1 personal item. Checked: $30 first bag. skyway.com/bags",
        "Extra bag added! Total: ${amount}. Confirmation emailed.",
    ],
}

CONVERSATION_TOPICS = [
    "flight status inquiry", "booking modification", "seat change",
    "baggage inquiry", "refund request", "rebooking", "loyalty question",
    "special assistance", "meal preference", "upgrade request",
    "check-in help", "lost baggage", "delay compensation", "visa requirements"
]

RESOLUTION_SUMMARIES = [
    "Provided flight status update. Customer satisfied.",
    "Successfully changed seat assignment.",
    "Processed booking modification. Confirmation sent.",
    "Explained baggage policies and tracking.",
    "Initiated refund. Customer informed of timeline.",
    "Rebooked on next available flight.",
    "Updated meal preference.",
    "Assisted with check-in process.",
    "Filed baggage claim with reference.",
    "Explained compensation policy.",
    "Upgraded using loyalty points.",
    "Arranged special assistance.",
]

ESCALATION_REASONS = [
    "Customer requesting supervisor",
    "Policy exception needed",
    "Complex rebooking required",
    "VIP urgent request",
    "Service complaint",
    "Disputed charge",
    "Medical emergency",
    "High frustration detected"
]

VAPI_VOICES = ["alloy", "echo", "fable", "onyx", "nova", "shimmer"]


def random_date_in_range(start: datetime, end: datetime) -> datetime:
    delta = end - start
    random_seconds = random.randint(0, int(delta.total_seconds()))
    return start + timedelta(seconds=random_seconds)


def weighted_random_hour() -> int:
    if random.random() < 0.7:
        return random.randint(9, 17)
    return random.randint(6, 8) if random.random() < 0.5 else random.randint(18, 22)


def weighted_random_weekday(base_date: datetime) -> datetime:
    if base_date.weekday() >= 5 and random.random() < 0.75:
        base_date += timedelta(days=7 - base_date.weekday())
    return base_date


def get_seasonal_multiplier(month: int) -> float:
    weights = {1: 0.8, 2: 0.7, 3: 0.9, 4: 1.0, 5: 1.0, 6: 1.3,
               7: 1.4, 8: 1.3, 9: 0.9, 10: 0.8, 11: 1.1, 12: 1.5}
    return weights.get(month, 1.0)


def generate_pnr() -> str:
    chars = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(random.choice(chars) for _ in range(6))


def generate_phone() -> str:
    return f"+1{random.randint(200, 999)}{random.randint(200, 999)}{random.randint(1000, 9999)}"


def generate_email(first_name: str, last_name: str) -> str:
    domains = ["gmail.com", "yahoo.com", "outlook.com", "icloud.com"]
    suffix = random.randint(1, 999) if random.random() < 0.3 else ""
    return f"{first_name.lower()}.{last_name.lower()}{suffix}@{random.choice(domains)}"


def generate_loyalty_id() -> str:
    return f"SKY{random.randint(100000000, 999999999)}"


def generate_vapi_call_id() -> str:
    return f"call_{uuid4().hex[:24]}"


def generate_vapi_metadata(conv_type: str, duration: int, phone: str, agents: list, is_vip: bool) -> dict:
    """Generate comprehensive VAPI call metadata."""
    num_turns = random.randint(4, 12)
    sentiment_timeline = []

    base = -0.5 if conv_type == "complaint" else 0.3
    for i in range(num_turns):
        if conv_type == "complaint":
            score = base + min(0.12 * i, 0.7) + random.uniform(-0.1, 0.1)
        else:
            score = base + random.uniform(-0.2, 0.3)
        sentiment_timeline.append({
            "turn": i + 1,
            "score": round(max(-1, min(1, score)), 2),
            "timestamp_offset_ms": i * random.randint(5000, 15000),
        })

    return {
        "vapi": {
            "call_id": generate_vapi_call_id(),
            "squad_id": f"squad_{uuid4().hex[:16]}",
            "assistant_id": f"asst_{uuid4().hex[:16]}",
            "voice": random.choice(VAPI_VOICES),
            "model": random.choice(["gpt-4", "gpt-4-turbo", "claude-3-sonnet"]),
            "phone_number": {"caller": phone, "callee": "+18005927297"},
            "call_status": "completed",
            "ended_reason": random.choice(["customer-ended", "assistant-ended"]),
        },
        "call_metrics": {
            "duration_seconds": duration,
            "wait_time_seconds": random.randint(5, 45),
            "hold_time_seconds": random.randint(0, 60) if random.random() < 0.3 else 0,
            "talk_time_seconds": int(duration * 0.85),
            "silence_percentage": round(random.uniform(5, 15), 1),
            "interruption_count": random.randint(0, 3),
        },
        "agent_switches": [
            {"from_agent": agents[i-1] if i > 0 else None,
             "to_agent": agents[min(i, len(agents)-1)],
             "reason": "initial" if i == 0 else random.choice(["escalation", "vip_routing"]),
             "timestamp_offset_ms": i * random.randint(30000, 120000)}
            for i in range(len(agents))
        ],
        "sentiment_timeline": sentiment_timeline,
        "frustration_detected": conv_type == "complaint",
        "vip_flag": is_vip,
        "tools_called": [
            {"name": "lookup_booking", "success": True, "duration_ms": random.randint(200, 800)},
            {"name": "check_flight_status", "success": True, "duration_ms": random.randint(300, 1000)},
        ],
        "transcript_available": True,
        "cost": {
            "llm_tokens": random.randint(1000, 5000),
            "voice_minutes": round(duration / 60, 2),
            "total_usd": round(random.uniform(0.05, 0.25), 4),
        },
    }


def generate_email_metadata(email_type: str, thread_len: int = 1) -> dict:
    return {
        "email": {
            "thread_id": f"thread_{uuid4().hex[:16]}",
            "message_id": f"msg_{uuid4().hex[:20]}",
            "in_reply_to": f"msg_{uuid4().hex[:20]}" if thread_len > 1 else None,
            "thread_length": thread_len,
            "has_attachments": random.random() < 0.2,
            "priority": "high" if email_type == "refund_request" else "normal",
        },
        "email_type": email_type,
        "auto_categorized": True,
        "category_confidence": round(random.uniform(0.85, 0.99), 2),
    }


def generate_sms_metadata(sms_type: str, is_inbound: bool) -> dict:
    return {
        "sms": {
            "message_id": f"sms_{uuid4().hex[:16]}",
            "direction": "inbound" if is_inbound else "outbound",
            "carrier": random.choice(["Twilio", "Vonage"]),
            "segments": random.randint(1, 3),
        },
        "sms_type": sms_type,
        "auto_reply": not is_inbound and random.random() < 0.4,
    }


async def get_or_create_tenant(session) -> Tenant:
    result = await session.execute(select(Tenant).where(Tenant.slug == "skyway-airlines"))
    tenant = result.scalar_one_or_none()

    if not tenant:
        tenant = Tenant(
            name="SkyWay Airlines",
            slug="skyway-airlines",
            type=TenantType.AIRLINE,
            status=TenantStatus.ACTIVE,
            support_email="support@skyway.example.com",
            website="https://skyway.example.com",
            config={
                "branding": {"primary_color": "#3B82F6", "company_name": "SkyWay Airlines"},
                "voice": {"welcome_message": "Thank you for calling SkyWay Airlines.", "language": "en"},
                "channels": {"voice": {"enabled": True}, "chat": {"enabled": True}, "email": {"enabled": True}, "sms": {"enabled": True}},
                "escalation": {"frustration_threshold": 0.7, "max_attempts": 3},
            },
        )
        session.add(tenant)
        await session.flush()
        print(f"Created tenant: {tenant.name}")
    else:
        print(f"Using existing tenant: {tenant.name}")
    return tenant


async def clear_existing_data(session, tenant: Tenant):
    print("Clearing existing data...")
    await session.execute(delete(AnalyticsEvent).where(AnalyticsEvent.tenant_id == tenant.id))
    await session.execute(delete(Ticket).where(Ticket.tenant_id == tenant.id))
    await session.execute(delete(Message))
    await session.execute(delete(Conversation).where(Conversation.tenant_id == tenant.id))
    await session.execute(delete(FlightSegment))
    await session.execute(delete(Passenger))
    await session.execute(delete(Booking).where(Booking.tenant_id == tenant.id))
    await session.execute(delete(Customer).where(Customer.tenant_id == tenant.id))
    await session.execute(delete(Flight))
    await session.flush()
    print("Existing data cleared.")


async def create_customers(session, tenant: Tenant) -> list[Customer]:
    customers = []
    tier_dist = [(LoyaltyTier.STANDARD, 0.50), (LoyaltyTier.SILVER, 0.25),
                 (LoyaltyTier.GOLD, 0.15), (LoyaltyTier.PLATINUM, 0.10)]

    for _ in range(NUM_CUSTOMERS):
        first, last = random.choice(FIRST_NAMES), random.choice(LAST_NAMES)
        rand, cumul, tier = random.random(), 0, LoyaltyTier.STANDARD
        for t, p in tier_dist:
            cumul += p
            if rand < cumul:
                tier = t
                break

        customer = Customer(
            tenant_id=tenant.id, email=generate_email(first, last), phone=generate_phone(),
            first_name=first, last_name=last,
            loyalty_id=generate_loyalty_id() if random.random() > 0.2 else None,
            loyalty_tier=tier,
            preferences={"seat_preference": random.choice(["window", "aisle", "no_preference"]),
                        "communication_preference": random.choice(["email", "sms", "phone"])},
        )
        customers.append(customer)
        session.add(customer)

    await session.flush()
    print(f"Created {len(customers)} customers")
    return customers


async def create_flights(session) -> list[Flight]:
    flights = []
    now = datetime.now()

    for _ in range(NUM_FLIGHTS):
        days_ago = random.randint(0, 365)
        flight_date = now - timedelta(days=days_ago)
        scheduled_departure = flight_date.replace(hour=random.randint(6, 22), minute=random.choice([0, 15, 30, 45]), second=0, microsecond=0)
        scheduled_arrival = scheduled_departure + timedelta(minutes=random.randint(60, 360))
        origin, dest = random.sample(AIRPORTS, 2)
        airline = random.choice(AIRLINES)

        status = FlightStatus.SCHEDULED if flight_date.date() >= now.date() else random.choice([FlightStatus.ARRIVED] * 8 + [FlightStatus.DELAYED, FlightStatus.CANCELLED])
        delay = random.choice([15, 30, 45, 60, 90, 120]) if status == FlightStatus.DELAYED else None

        flight = Flight(
            flight_number=f"{airline}{random.randint(100, 9999)}", airline_code=airline,
            origin=origin, destination=dest,
            scheduled_departure=scheduled_departure, scheduled_arrival=scheduled_arrival,
            actual_departure=scheduled_departure + timedelta(minutes=delay or 0) if status == FlightStatus.ARRIVED else None,
            actual_arrival=scheduled_arrival + timedelta(minutes=delay or 0) if status == FlightStatus.ARRIVED else None,
            status=status, delay_minutes=delay, aircraft_type=random.choice(AIRCRAFT_TYPES),
            departure_terminal=str(random.randint(1, 8)),
            departure_gate=f"{random.choice('ABCDEFGH')}{random.randint(1, 50)}",
        )
        flights.append(flight)
        session.add(flight)

    await session.flush()
    print(f"Created {len(flights)} flights")
    return flights


async def create_bookings(session, tenant: Tenant, customers: list[Customer], flights: list[Flight]) -> list[Booking]:
    bookings = []

    for _ in range(NUM_BOOKINGS):
        customer, flight = random.choice(customers), random.choice(flights)
        base_fare = Decimal(str(random.randint(100, 800)))
        total = base_fare + base_fare * Decimal("0.15") + Decimal(str(random.randint(20, 60)))

        status = BookingStatus.CANCELLED if flight.status == FlightStatus.CANCELLED else (
            BookingStatus.COMPLETED if flight.status == FlightStatus.ARRIVED else
            random.choice([BookingStatus.CONFIRMED, BookingStatus.CHECKED_IN]))

        booking = Booking(
            tenant_id=tenant.id, pnr=generate_pnr(), status=status,
            contact_email=customer.email or generate_email(customer.first_name or "Guest", customer.last_name or "User"),
            contact_phone=customer.phone, base_fare=base_fare, taxes=base_fare * Decimal("0.15"),
            fees=Decimal(str(random.randint(20, 60))), total_price=total, currency="USD",
            loyalty_number=customer.loyalty_id,
        )
        session.add(booking)
        await session.flush()

        session.add(Passenger(
            booking_id=booking.id, first_name=customer.first_name or "Unknown",
            last_name=customer.last_name or "Passenger", passenger_type=PassengerType.ADULT,
            email=customer.email, phone=customer.phone,
            seat_preference=random.choice([SeatPreference.WINDOW, SeatPreference.AISLE]),
        ))
        session.add(FlightSegment(
            booking_id=booking.id, flight_id=flight.id, segment_order=1,
            cabin_class=random.choice([CabinClass.ECONOMY] * 7 + [CabinClass.BUSINESS] * 2 + [CabinClass.FIRST]),
            fare_basis=random.choice(["Y", "B", "M", "Q"]), fare_amount=base_fare,
            checked_in=status == BookingStatus.CHECKED_IN,
        ))
        bookings.append(booking)

    await session.flush()
    print(f"Created {len(bookings)} bookings")
    return bookings


async def create_customer_journey(session, tenant: Tenant, customer: Customer, booking: Booking, flight: Flight, start: datetime) -> list[Conversation]:
    """Create full customer journey with proper timestamp sequence."""
    conversations = []
    is_vip = customer.loyalty_tier in [LoyaltyTier.GOLD, LoyaltyTier.PLATINUM]
    phone = customer.phone or generate_phone()
    journey_id = str(uuid4())
    current_time = start

    # Step 1: Booking confirmation SMS
    sms1 = Conversation(
        tenant_id=tenant.id, customer_id=customer.id, booking_id=booking.id,
        channel=Channel.SMS, channel_session_id=f"sms_{uuid4().hex[:12]}",
        status=ConversationStatus.RESOLVED, current_agent=AgentType.MAIN_SUPPORT,
        started_at=current_time, ended_at=current_time + timedelta(seconds=5),
        resolved_by=ResolvedBy.AI, resolution_summary="Booking confirmation sent.",
        conversation_metadata={**generate_sms_metadata("confirmation", False), "journey_id": journey_id, "journey_step": 1},
    )
    session.add(sms1)
    await session.flush()

    msg1 = Message(conversation_id=sms1.id, role=MessageRole.AGENT, channel=Channel.SMS,
                   agent_type=AgentType.MAIN_SUPPORT,
                   content=SMS_TEMPLATES["confirmation"][0].format(pnr=booking.pnr, origin=flight.origin, dest=flight.destination, date=flight.scheduled_departure.strftime("%b %d")))
    msg1.created_at = current_time
    session.add(msg1)
    conversations.append(sms1)

    # Step 2: Check-in reminder (24h before)
    current_time = flight.scheduled_departure - timedelta(hours=24)
    if current_time > start:
        sms2 = Conversation(
            tenant_id=tenant.id, customer_id=customer.id, booking_id=booking.id,
            channel=Channel.SMS, channel_session_id=f"sms_{uuid4().hex[:12]}",
            status=ConversationStatus.RESOLVED, current_agent=AgentType.MAIN_SUPPORT,
            started_at=current_time, ended_at=current_time + timedelta(seconds=5),
            resolved_by=ResolvedBy.AI, resolution_summary="Check-in reminder sent.",
            conversation_metadata={**generate_sms_metadata("reminder", False), "journey_id": journey_id, "journey_step": 2},
        )
        session.add(sms2)
        await session.flush()

        msg2 = Message(conversation_id=sms2.id, role=MessageRole.AGENT, channel=Channel.SMS,
                       agent_type=AgentType.MAIN_SUPPORT,
                       content=SMS_TEMPLATES["reminder"][0].format(pnr=booking.pnr))
        msg2.created_at = current_time
        session.add(msg2)
        conversations.append(sms2)

    # Step 3: Voice call (inquiry)
    call_time = start + timedelta(hours=random.randint(24, 72))
    if call_time < flight.scheduled_departure:
        conv_type = "vip_concierge" if is_vip else random.choice(["flight_status", "seat_change"])
        duration = random.randint(180, 600)
        agent = AgentType.VIP_CONCIERGE if is_vip else AgentType.MAIN_SUPPORT
        agents = [agent.value]

        voice = Conversation(
            tenant_id=tenant.id, customer_id=customer.id, booking_id=booking.id,
            channel=Channel.VOICE, channel_session_id=generate_vapi_call_id(),
            status=ConversationStatus.RESOLVED, current_agent=agent,
            started_at=call_time, ended_at=call_time + timedelta(seconds=duration),
            resolved_by=ResolvedBy.AI, resolution_summary=f"Handled {conv_type.replace('_', ' ')}.",
            satisfaction_score=random.choice([4, 5]) if is_vip else random.choice([3, 4, 5]),
            conversation_metadata={**generate_vapi_metadata(conv_type, duration, phone, agents, is_vip),
                                  "journey_id": journey_id, "journey_step": 3, "topic": conv_type},
        )
        session.add(voice)
        await session.flush()

        transcript = VOICE_TRANSCRIPTS.get(conv_type, VOICE_TRANSCRIPTS["flight_status"])
        msg_time = call_time
        for turn in transcript:
            msg = Message(
                conversation_id=voice.id,
                role=MessageRole.CUSTOMER if turn["role"] == "customer" else MessageRole.AGENT,
                content=turn["text"], channel=Channel.VOICE,
                agent_type=agent if turn["role"] == "agent" else None,
                sentiment_score=round(random.uniform(0.2, 0.8), 2),
            )
            msg.created_at = msg_time
            session.add(msg)
            msg_time += timedelta(seconds=random.randint(5, 15))
        conversations.append(voice)

    # Step 4: Email follow-up
    if random.random() < 0.5:
        email_time = call_time + timedelta(hours=random.randint(1, 24)) if call_time else start + timedelta(days=2)
        email_type = random.choice(["booking_inquiry", "special_assistance"])
        template = EMAIL_TEMPLATES[email_type]

        email = Conversation(
            tenant_id=tenant.id, customer_id=customer.id, booking_id=booking.id,
            channel=Channel.EMAIL, channel_session_id=f"email_{uuid4().hex[:12]}",
            status=ConversationStatus.RESOLVED, current_agent=AgentType.MAIN_SUPPORT,
            started_at=email_time, ended_at=email_time + timedelta(hours=random.randint(1, 4)),
            resolved_by=ResolvedBy.AI, resolution_summary=f"Handled {email_type} via email.",
            conversation_metadata={**generate_email_metadata(email_type, 2),
                                  "journey_id": journey_id, "journey_step": 4,
                                  "subject": template["subject"].format(pnr=booking.pnr)},
        )
        session.add(email)
        await session.flush()

        name = f"{customer.first_name} {customer.last_name}"
        cust_msg = Message(conversation_id=email.id, role=MessageRole.CUSTOMER, channel=Channel.EMAIL,
                          content=template["customer"].format(pnr=booking.pnr, name=name, email=customer.email, date=flight.scheduled_departure.strftime("%B %d")),
                          sentiment_score=round(random.uniform(0, 0.5), 2))
        cust_msg.created_at = email_time
        session.add(cust_msg)

        agent_msg = Message(conversation_id=email.id, role=MessageRole.AGENT, channel=Channel.EMAIL,
                           agent_type=AgentType.MAIN_SUPPORT, sentiment_score=0.8,
                           content=template["agent"].format(pnr=booking.pnr, name=name, email=customer.email, amount=str(booking.total_price)))
        agent_msg.created_at = email_time + timedelta(hours=random.randint(1, 3))
        session.add(agent_msg)
        conversations.append(email)

    # Step 5: Post-flight survey
    if flight.status == FlightStatus.ARRIVED:
        survey_time = flight.scheduled_arrival + timedelta(hours=random.randint(2, 24))
        survey = Conversation(
            tenant_id=tenant.id, customer_id=customer.id, booking_id=booking.id,
            channel=Channel.SMS, channel_session_id=f"sms_{uuid4().hex[:12]}",
            status=ConversationStatus.RESOLVED, current_agent=AgentType.MAIN_SUPPORT,
            started_at=survey_time, ended_at=survey_time + timedelta(minutes=random.randint(5, 60)),
            resolved_by=ResolvedBy.CUSTOMER,
            satisfaction_score=random.choice([4, 5]) if is_vip else random.choice([3, 4, 5]),
            conversation_metadata={**generate_sms_metadata("survey", False), "journey_id": journey_id, "journey_step": 5},
        )
        session.add(survey)
        await session.flush()

        survey_msg = Message(conversation_id=survey.id, role=MessageRole.AGENT, channel=Channel.SMS,
                            agent_type=AgentType.MAIN_SUPPORT, content=SMS_TEMPLATES["survey"][0])
        survey_msg.created_at = survey_time
        session.add(survey_msg)

        if random.random() < 0.4:
            response = Message(conversation_id=survey.id, role=MessageRole.CUSTOMER, channel=Channel.SMS,
                              content=str(survey.satisfaction_score))
            response.created_at = survey_time + timedelta(minutes=random.randint(5, 60))
            session.add(response)
        conversations.append(survey)

    await session.flush()
    return conversations


async def create_standalone_conversations(session, tenant: Tenant, customers: list, bookings: list, flights: list, count: int) -> list[Conversation]:
    """Create standalone conversations (not journey-based)."""
    conversations = []
    now = datetime.now()
    channel_weights = [(Channel.VOICE, 0.35), (Channel.CHAT, 0.30), (Channel.EMAIL, 0.20), (Channel.SMS, 0.15)]

    for _ in range(count):
        customer = random.choice(customers)
        booking = random.choice(bookings) if random.random() < 0.6 else None

        month = random.choices(range(1, 13), weights=[get_seasonal_multiplier(m) for m in range(1, 13)])[0]
        year = now.year if month <= now.month else now.year - 1
        conv_date = datetime(year, month, random.randint(1, 28), weighted_random_hour(), random.randint(0, 59))
        conv_date = weighted_random_weekday(conv_date)

        rand, cumul, channel = random.random(), 0, Channel.VOICE
        for ch, w in channel_weights:
            cumul += w
            if rand < cumul:
                channel = ch
                break

        is_vip = customer.loyalty_tier in [LoyaltyTier.GOLD, LoyaltyTier.PLATINUM]
        is_escalated = random.random() < (0.10 if is_vip else 0.18)
        is_resolved = random.random() < (0.95 if is_vip else 0.85) and not is_escalated

        status = ConversationStatus.ESCALATED if is_escalated else (ConversationStatus.RESOLVED if is_resolved else random.choice([ConversationStatus.ABANDONED, ConversationStatus.WAITING]))
        agent = AgentType.VIP_CONCIERGE if is_vip and random.random() < 0.7 else (AgentType.COMPLAINTS if is_escalated else AgentType.MAIN_SUPPORT)

        duration = {"voice": random.randint(120, 900), "chat": random.randint(300, 1800),
                   "sms": random.randint(60, 3600), "email": random.randint(3600, 172800)}.get(channel.value, 600)

        topic = random.choice(CONVERSATION_TOPICS)
        if channel == Channel.VOICE:
            metadata = {**generate_vapi_metadata("complaint" if is_escalated else topic.split()[0], duration, customer.phone or generate_phone(), [agent.value], is_vip), "topic": topic}
        elif channel == Channel.EMAIL:
            metadata = {**generate_email_metadata(topic.split()[0], random.randint(1, 4)), "topic": topic}
        elif channel == Channel.SMS:
            metadata = {**generate_sms_metadata(topic.split()[0], random.random() < 0.6), "topic": topic}
        else:
            metadata = {"topic": topic, "sentiment_history": [{"score": round(random.uniform(-0.3, 0.8), 2), "turn": i} for i in range(random.randint(2, 8))]}

        satisfaction = None
        if is_resolved:
            satisfaction = random.choices([4, 5], weights=[30, 70])[0] if is_vip else random.choices([3, 4, 5], weights=[20, 40, 40])[0]
        elif is_escalated:
            satisfaction = random.choices([1, 2, 3], weights=[30, 40, 30])[0]

        conv = Conversation(
            tenant_id=tenant.id, customer_id=customer.id, booking_id=booking.id if booking else None,
            channel=channel, channel_session_id=f"{channel.value}_{uuid4().hex[:12]}",
            status=status, current_agent=agent, started_at=conv_date,
            ended_at=conv_date + timedelta(seconds=duration) if status in [ConversationStatus.RESOLVED, ConversationStatus.ABANDONED] else None,
            resolved_by=ResolvedBy.AI if is_resolved and not is_escalated else (ResolvedBy.HUMAN if is_escalated and random.random() < 0.7 else None),
            resolution_summary=random.choice(RESOLUTION_SUMMARIES) if is_resolved else None,
            satisfaction_score=satisfaction, conversation_metadata=metadata,
        )
        session.add(conv)
        conversations.append(conv)

    await session.flush()
    print(f"Created {len(conversations)} standalone conversations")
    return conversations


async def create_messages_for_conversations(session, conversations: list[Conversation]):
    """Create messages for conversations without them."""
    count = 0
    for conv in conversations:
        result = await session.execute(select(Message).where(Message.conversation_id == conv.id).limit(1))
        if result.scalar_one_or_none():
            continue

        exchanges = {"email": random.randint(1, 4), "chat": random.randint(3, 10),
                    "sms": random.randint(2, 6), "voice": random.randint(4, 12)}.get(conv.channel.value, 4)

        current_time = conv.started_at
        for i in range(exchanges):
            cust = Message(conversation_id=conv.id, role=MessageRole.CUSTOMER, channel=conv.channel,
                          content=f"Customer message about {conv.conversation_metadata.get('topic', 'inquiry')}.",
                          sentiment_score=round(random.uniform(-0.5, 0.8), 2))
            cust.created_at = current_time
            session.add(cust)
            count += 1

            current_time += timedelta(seconds=random.randint(5, 120))
            agent = Message(conversation_id=conv.id, role=MessageRole.AGENT, channel=conv.channel,
                           agent_type=conv.current_agent, content=random.choice(RESOLUTION_SUMMARIES),
                           sentiment_score=round(random.uniform(0.5, 0.9), 2),
                           input_tokens=random.randint(100, 500), output_tokens=random.randint(50, 300))
            agent.created_at = current_time
            session.add(agent)
            count += 1
            current_time += timedelta(seconds=random.randint(10, 300))

    await session.flush()
    print(f"Created {count} messages")


async def create_tickets(session, tenant: Tenant, conversations: list[Conversation]):
    tickets = []
    for conv in [c for c in conversations if c.status == ConversationStatus.ESCALATED]:
        customer = await session.get(Customer, conv.customer_id)
        priority = TicketPriority.URGENT if customer and customer.loyalty_tier == LoyaltyTier.PLATINUM else (
            TicketPriority.HIGH if customer and customer.loyalty_tier == LoyaltyTier.GOLD else TicketPriority.MEDIUM)

        days_ago = (datetime.now() - conv.started_at).days
        status = random.choice([TicketStatus.RESOLVED, TicketStatus.CLOSED]) if days_ago > 7 else (
            random.choice([TicketStatus.IN_PROGRESS, TicketStatus.RESOLVED]) if days_ago > 2 else TicketStatus.OPEN)

        ticket = Ticket(
            tenant_id=tenant.id, conversation_id=conv.id, status=status, priority=priority,
            reason=random.choice(ESCALATION_REASONS), category=random.choice(["booking", "refund", "complaint"]),
            summary=f"Issue: {conv.conversation_metadata.get('topic', 'inquiry')}",
            ai_assessment="Frustration detected. Escalated for review.",
            resolved_at=conv.ended_at if status in [TicketStatus.RESOLVED, TicketStatus.CLOSED] else None,
            first_response_at=conv.started_at + timedelta(minutes=random.randint(5, 60)) if status != TicketStatus.OPEN else None,
            sla_deadline=conv.started_at + timedelta(hours=4 if priority == TicketPriority.URGENT else 24),
        )
        ticket.created_at = conv.started_at
        tickets.append(ticket)
        session.add(ticket)

    await session.flush()
    print(f"Created {len(tickets)} tickets")
    return tickets


async def create_analytics_events(session, tenant: Tenant, conversations: list[Conversation]):
    events = []
    for conv in conversations:
        event = AnalyticsEvent(
            tenant_id=tenant.id, event_type="conversation_started",
            conversation_id=conv.id, customer_id=conv.customer_id,
            properties={"channel": conv.channel.value, "agent_type": conv.current_agent.value if conv.current_agent else None},
        )
        event.created_at = conv.started_at
        events.append(event)
        session.add(event)

        if conv.channel == Channel.VOICE:
            call_evt = AnalyticsEvent(
                tenant_id=tenant.id, event_type="call_connected",
                conversation_id=conv.id, customer_id=conv.customer_id,
                properties={"call_id": conv.conversation_metadata.get("vapi", {}).get("call_id"),
                           "wait_time": conv.conversation_metadata.get("call_metrics", {}).get("wait_time_seconds")},
            )
            call_evt.created_at = conv.started_at
            session.add(call_evt)

        elif conv.channel == Channel.SMS:
            sms_evt = AnalyticsEvent(
                tenant_id=tenant.id,
                event_type="sms_sent" if conv.conversation_metadata.get("sms", {}).get("direction") != "inbound" else "sms_received",
                conversation_id=conv.id, customer_id=conv.customer_id,
                properties={"sms_type": conv.conversation_metadata.get("sms_type")},
            )
            sms_evt.created_at = conv.started_at
            session.add(sms_evt)

        if conv.ended_at:
            end_evt = AnalyticsEvent(
                tenant_id=tenant.id, event_type="conversation_ended",
                conversation_id=conv.id, customer_id=conv.customer_id,
                properties={"status": conv.status.value, "channel": conv.channel.value,
                           "duration_seconds": (conv.ended_at - conv.started_at).total_seconds(),
                           "satisfaction_score": conv.satisfaction_score},
            )
            end_evt.created_at = conv.ended_at
            session.add(end_evt)

        if conv.status == ConversationStatus.ESCALATED:
            esc_evt = AnalyticsEvent(
                tenant_id=tenant.id, event_type="escalation_triggered",
                conversation_id=conv.id, customer_id=conv.customer_id,
                properties={"channel": conv.channel.value, "reason": "frustration_detected"},
            )
            esc_evt.created_at = conv.started_at + timedelta(minutes=random.randint(1, 10))
            session.add(esc_evt)

        if conv.satisfaction_score:
            sat_evt = AnalyticsEvent(
                tenant_id=tenant.id, event_type="satisfaction_received",
                conversation_id=conv.id, customer_id=conv.customer_id,
                properties={"score": conv.satisfaction_score, "channel": conv.channel.value},
            )
            sat_evt.created_at = conv.ended_at or conv.started_at + timedelta(hours=1)
            session.add(sat_evt)
            events.append(sat_evt)

    await session.flush()
    print(f"Created {len(events)} analytics events")


async def seed_analytics_data():
    print("=" * 60)
    print("Seeding comprehensive analytics data...")
    print("=" * 60)

    async with async_session_maker() as session:
        tenant = await get_or_create_tenant(session)
        await clear_existing_data(session, tenant)

        customers = await create_customers(session, tenant)
        flights = await create_flights(session)
        bookings = await create_bookings(session, tenant, customers, flights)

        # Create customer journeys
        all_convs = []
        journey_customers = random.sample(customers, min(NUM_CUSTOMER_JOURNEYS, len(customers)))
        print(f"Creating {len(journey_customers)} customer journeys...")

        for customer in journey_customers:
            cust_bookings = [b for b in bookings if b.contact_email == customer.email]
            booking = cust_bookings[0] if cust_bookings else random.choice(bookings)

            result = await session.execute(select(FlightSegment).where(FlightSegment.booking_id == booking.id))
            segment = result.scalar_one_or_none()
            flight = await session.get(Flight, segment.flight_id) if segment else random.choice(flights)

            journey_start = flight.scheduled_departure - timedelta(days=random.randint(1, 7))
            journey_convs = await create_customer_journey(session, tenant, customer, booking, flight, journey_start)
            all_convs.extend(journey_convs)

        print(f"Created {len(all_convs)} journey conversations")

        # Create standalone conversations
        remaining = max(0, NUM_CONVERSATIONS - len(all_convs))
        standalone = await create_standalone_conversations(session, tenant, customers, bookings, flights, remaining)
        all_convs.extend(standalone)

        await create_messages_for_conversations(session, all_convs)
        await create_tickets(session, tenant, all_convs)
        await create_analytics_events(session, tenant, all_convs)

        await session.commit()

    print("=" * 60)
    print("Analytics data seeding completed!")
    print("=" * 60)
    print(f"\nSummary:")
    print(f"  - Customers: {NUM_CUSTOMERS}")
    print(f"  - Customer Journeys: {NUM_CUSTOMER_JOURNEYS}")
    print(f"  - Total Conversations: ~{NUM_CONVERSATIONS}")
    print(f"  - Flights: {NUM_FLIGHTS}")
    print(f"  - Bookings: {NUM_BOOKINGS}")
    print(f"\nData features:")
    print("  - Full VAPI call data (transcripts, sentiment, agent switches)")
    print("  - SMS channel with notifications and two-way conversations")
    print("  - Email threads with realistic content")
    print("  - Customer journey sequences with proper timestamps")
    print("  - Channel mix: voice 35%, chat 30%, email 20%, SMS 15%")
    print("  - Seasonal trends, business hours, weekday preferences")


if __name__ == "__main__":
    asyncio.run(seed_analytics_data())
