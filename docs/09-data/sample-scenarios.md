# Sample Scenarios

## Overview

Pre-built demo scenarios for testing and demonstrations. Each scenario includes a complete customer profile, booking, and conversation context to showcase specific Humoniq capabilities.

---

## Scenario Index

| # | Scenario | Agent | Key Feature |
|---|----------|-------|-------------|
| 1 | Happy Path - Flight Status | Main | Basic tool use |
| 2 | Delayed Flight - Rebooking | Main | Complex booking modification |
| 3 | Frustrated Customer - Complaint | Main → Complaints | Escalation detection + transfer |
| 4 | VIP Customer - Premium Service | Main → VIP | VIP detection + concierge |
| 5 | Cancelled Flight - Compensation | Complaints | Compensation handling |
| 6 | Multi-Issue - Lost Baggage + Delay | Main | Multi-turn, multiple tools |
| 7 | Returning Customer - Memory | Main | Mem0 personalization |
| 8 | Human Escalation Request | Main → Human | Customer-requested escalation |

---

## Scenario 1: Happy Path - Flight Status

### Customer Profile

```json
{
  "id": "demo-customer-001",
  "first_name": "Sarah",
  "last_name": "Johnson",
  "email": "sarah.johnson@email.com",
  "phone": "+1-555-0101",
  "loyalty_tier": "silver",
  "loyalty_id": "SV789456",
  "preferences": {
    "seat": "window",
    "meal": null,
    "contact": "email"
  }
}
```

### Booking

```json
{
  "pnr": "ABC123",
  "status": "confirmed",
  "total_price": 450.00,
  "cabin_class": "economy",
  "passengers": [
    {
      "first_name": "Sarah",
      "last_name": "Johnson",
      "passenger_type": "adult",
      "seat_assignment": "14A"
    }
  ],
  "segments": [
    {
      "flight_number": "AA1234",
      "origin": "LAX",
      "destination": "JFK",
      "departure": "2024-02-15T08:30:00",
      "arrival": "2024-02-15T16:45:00",
      "status": "on_time",
      "gate": "B22",
      "terminal": "4"
    }
  ]
}
```

### Expected Conversation

```
Customer: Hi, I'd like to check on my flight tomorrow

AI: I'd be happy to help you check your flight status. Could you please
    provide your booking reference (PNR) or the flight number?

Customer: It's ABC123

AI: [Calls lookup_booking tool]
    Thank you, Sarah! I found your booking. Here's your flight status:

    Flight AA1234: Los Angeles (LAX) → New York JFK
    Date: Tomorrow, February 15th
    Departure: 8:30 AM from Terminal 4, Gate B22
    Arrival: 4:45 PM
    Status: On Time ✓

    Your seat 14A (window) is confirmed. Is there anything else I can
    help you with?

Customer: No, that's all. Thanks!

AI: You're welcome! Have a great flight tomorrow. Don't forget to
    check in online - you can do that starting 24 hours before departure.
    Safe travels, Sarah!
```

### Tools Called
- `lookup_booking` with PNR "ABC123"
- `get_flight_status` with flight "AA1234"

---

## Scenario 2: Delayed Flight - Rebooking

### Customer Profile

```json
{
  "id": "demo-customer-002",
  "first_name": "Michael",
  "last_name": "Chen",
  "email": "m.chen@company.com",
  "phone": "+1-555-0202",
  "loyalty_tier": "gold",
  "loyalty_id": "GD123456",
  "preferences": {
    "seat": "aisle",
    "meal": null,
    "contact": "sms"
  }
}
```

### Booking (Original - Delayed)

```json
{
  "pnr": "DEL456",
  "status": "confirmed",
  "passengers": [
    {
      "first_name": "Michael",
      "last_name": "Chen",
      "passenger_type": "adult"
    }
  ],
  "segments": [
    {
      "flight_number": "UA789",
      "origin": "SFO",
      "destination": "ORD",
      "departure": "2024-02-15T14:00:00",
      "status": "delayed",
      "delay_minutes": 180,
      "new_departure": "2024-02-15T17:00:00"
    }
  ]
}
```

### Expected Conversation

```
Customer: My flight UA789 is delayed. I have a connecting flight
          at 6pm that I'm going to miss.

AI: [Calls get_flight_status]
    I'm sorry to hear about the delay, Michael. I can see flight
    UA789 from San Francisco to Chicago is currently delayed by
    3 hours, now departing at 5:00 PM.

    You mentioned a connecting flight - let me check your full
    itinerary to help find a solution.

    [Calls lookup_booking]
    I can see you have a connection in Chicago. Let me search for
    alternative options that will get you to your final destination.

    [Calls search_alternative_flights]
    I found these rebooking options for you:

    Option 1: UA567 departing SFO at 10:30 AM (direct to your
    final destination)
    Option 2: AA890 departing SFO at 11:45 AM via DFW

    As a Gold member, I can rebook you at no additional cost.
    Which option works better for you?

Customer: The direct flight at 10:30 please

AI: [Calls modify_booking]
    I've rebooked you on UA567 departing at 10:30 AM. Here are
    your updated details:

    New Flight: UA567 SFO → [Final Destination]
    Departure: 10:30 AM, Gate A12

    I've preserved your aisle seat preference - you're now in 22C.
    Your confirmation has been sent to m.chen@company.com.

    I apologize for the inconvenience caused by the original delay.
    Is there anything else I can help with?
```

### Tools Called
- `get_flight_status` for UA789
- `lookup_booking` with PNR "DEL456"
- `search_alternative_flights` for rebooking options
- `modify_booking` to complete rebooking

---

## Scenario 3: Frustrated Customer - Complaint (Escalation)

### Customer Profile

```json
{
  "id": "demo-customer-003",
  "first_name": "Robert",
  "last_name": "Williams",
  "email": "rwilliams@gmail.com",
  "phone": "+1-555-0303",
  "loyalty_tier": "standard",
  "preferences": {}
}
```

### Booking

```json
{
  "pnr": "FRU789",
  "status": "disrupted",
  "segments": [
    {
      "flight_number": "DL456",
      "status": "cancelled",
      "cancellation_reason": "crew_availability"
    }
  ],
  "disruption_history": [
    {
      "type": "delay",
      "duration_minutes": 120,
      "date": "2024-02-14"
    },
    {
      "type": "cancellation",
      "date": "2024-02-15",
      "reason": "crew_availability"
    }
  ]
}
```

### Expected Conversation (Shows Escalation)

```
Customer: This is absolutely ridiculous! My flight was cancelled
          AGAIN. This is the second time this week!

AI: [Escalation Analysis: frustration=0.85, anger=0.7, trend=increasing]
    I sincerely apologize for this experience, Robert. I can see
    your flight DL456 was cancelled, and this follows a delay
    earlier this week. I completely understand your frustration.

    Let me look at what happened and find a solution for you
    right away.

Customer: I've been stuck at this airport for 6 hours. This is
          unacceptable!

AI: [Escalation Analysis: frustration=0.9, consecutive_negative=2]
    [Decision: Transfer to Complaints Agent]

    You're absolutely right - this is unacceptable, and you
    deserve better. I'm going to connect you with our customer
    care specialist who can help address this situation fully,
    including any compensation you may be entitled to.

    [Transfer to Complaints Agent]

Complaints Agent: Hi Robert, I'm Alex from our customer care team.
    I've reviewed your case and I'm truly sorry for what you've
    been through. Two disruptions in one week is not the
    experience we want for any customer.

    I'd like to:
    1. Get you rebooked on the next available flight
    2. Arrange lounge access while you wait
    3. Discuss compensation for the inconvenience

    Let's start with getting you home. I see there's a flight
    departing in 2 hours...
```

### Escalation Triggers
- High frustration score (0.85+)
- Anger indicators
- Consecutive negative messages
- Context: Multiple disruptions

---

## Scenario 4: VIP Customer - Premium Service

### Customer Profile

```json
{
  "id": "demo-customer-004",
  "first_name": "Elizabeth",
  "last_name": "Sterling",
  "email": "e.sterling@sterling-corp.com",
  "phone": "+1-555-0404",
  "loyalty_tier": "platinum",
  "loyalty_id": "PT000123",
  "lifetime_value": 185000.00,
  "preferences": {
    "seat": "window",
    "meal": "GFML",
    "contact": "phone"
  }
}
```

### Booking

```json
{
  "pnr": "VIP001",
  "status": "confirmed",
  "cabin_class": "first",
  "total_price": 8500.00,
  "segments": [
    {
      "flight_number": "BA178",
      "origin": "JFK",
      "destination": "LHR",
      "cabin": "first",
      "seat": "1A"
    }
  ]
}
```

### Expected Conversation (VIP Detection)

```
Customer: I need to change my flight to London next week

AI: [Calls lookup_booking with customer context]
    [VIP Detection: Platinum tier, high lifetime value]
    [Decision: Transfer to VIP Agent]

    Good afternoon, Ms. Sterling. I see you're one of our
    Platinum members - thank you for your continued loyalty.
    Let me connect you with your personal concierge who can
    provide dedicated assistance.

    [Transfer to VIP Agent]

VIP Concierge: Good afternoon, Elizabeth. This is Victoria, your
    personal concierge. I understand you'd like to change your
    London flight for next week.

    I see your current booking is on BA178 in First Class.
    I have several options available:

    - Same day, earlier departure: BA174 at 6:30 PM
    - Following day: BA178 with your preferred seat 1A available
    - We could also arrange the BA/AA partnership flight with
      Flagship First lounge access at JFK

    Also, I noticed you prefer gluten-free meals - I'll ensure
    that's arranged on whichever flight you choose. Would you
    like me to also arrange ground transportation at Heathrow?
```

### VIP Treatment Elements
- Immediate recognition of status
- Personal concierge transfer
- Proactive preference application
- Additional service offerings
- Deferential, personalized language

---

## Scenario 5: Cancelled Flight - Compensation

### Customer Profile

```json
{
  "id": "demo-customer-005",
  "first_name": "Emma",
  "last_name": "Garcia",
  "email": "emma.garcia@email.com",
  "phone": "+1-555-0505",
  "loyalty_tier": "silver"
}
```

### Booking

```json
{
  "pnr": "CAN123",
  "status": "cancelled",
  "origin": "LHR",
  "destination": "MAD",
  "original_departure": "2024-02-10T14:00:00",
  "cancellation_time": "2024-02-10T10:00:00",
  "cancellation_reason": "airline_operational",
  "eu261_eligible": true,
  "distance_km": 1264
}
```

### Expected Conversation (Compensation)

```
Customer: My flight from London to Madrid was cancelled yesterday
          and I want to claim compensation

AI: I'm sorry to hear about your cancelled flight. Let me look
    up your booking to see what compensation options are available.

    [Calls lookup_booking]
    [Calls check_compensation_eligibility]

    I found your booking, Emma. I can see flight BA7890 from
    London Heathrow to Madrid was cancelled on February 10th.

    Based on EU261 regulations, you are eligible for compensation:

    Route distance: 1,264 km (under 1,500 km category)
    Cancellation notice: Less than 14 days before departure
    Compensation amount: €250

    I can initiate the compensation claim for you right now.
    The amount will be transferred to your original payment
    method within 7-14 business days.

    Would you like me to proceed with the claim?

Customer: Yes please

AI: [Calls create_compensation_claim]

    I've submitted your compensation claim. Here are the details:

    Claim Reference: EU261-2024-78456
    Amount: €250
    Status: Approved - Pending Payment
    Expected payment: Within 14 business days

    You'll receive a confirmation email at emma.garcia@email.com.

    Is there anything else I can help you with regarding this
    booking or any other travel needs?
```

### Tools Called
- `lookup_booking`
- `check_compensation_eligibility` (EU261 rules)
- `create_compensation_claim`

---

## Scenario 6: Multi-Issue - Lost Baggage + Delay

### Context
Customer has both delayed flight AND lost baggage - tests handling multiple issues.

```
Customer: I just landed and my bag didn't arrive. Also, my flight
          was 2 hours late.

AI: I'm sorry to hear about both issues - let me help you with
    each one. First, let me locate your booking to see the details.

    [Calls lookup_booking]

    I found your booking. Let me address both issues:

    **Regarding your delayed flight:**
    I can see flight AA456 was delayed by 2 hours 15 minutes.
    Depending on the reason for the delay, you may be eligible
    for compensation. I'll note this for follow-up.

    **Regarding your baggage:**
    I need to file a missing baggage report. Could you please
    describe your bag? (Color, size, any distinctive features)

Customer: It's a large black Samsonite with a red ribbon on the handle

AI: [Calls create_baggage_report]

    I've filed your baggage report:

    Report Reference: BAG-2024-12345
    Description: Large black Samsonite, red ribbon on handle
    Last seen: Chicago O'Hare
    Tracking status: Active search in progress

    In most cases, bags are located within 24-48 hours. You'll
    receive updates at emma.garcia@email.com.

    If your bag isn't found within 24 hours, you're entitled to
    purchase essential items up to $150 - keep your receipts.

    For the flight delay, I've created a follow-up case. We'll
    contact you within 72 hours regarding any compensation.

    Case Reference: DLY-2024-67890

    Is there anything else I can help with right now?
```

---

## Scenario 7: Returning Customer - Memory (Mem0)

### Customer with History

```json
{
  "id": "demo-customer-007",
  "first_name": "David",
  "last_name": "Kim",
  "memories": [
    {
      "type": "preference",
      "content": "Customer prefers window seats",
      "created": "2024-01-15"
    },
    {
      "type": "preference",
      "content": "Customer is vegetarian - always requests VGML",
      "created": "2024-01-15"
    },
    {
      "type": "issue",
      "content": "Customer had delayed flight AA789 on 2024-01-20, received $200 voucher",
      "created": "2024-01-21"
    },
    {
      "type": "context",
      "content": "Customer frequently travels for business to Singapore",
      "created": "2024-01-28"
    }
  ]
}
```

### Expected Conversation

```
Customer: Hi, I need to book a flight to Singapore next month

AI: [Calls recall_customer_history]

    Welcome back, David! I'd be happy to help you book another
    trip to Singapore.

    Based on your preferences, I'll look for flights with:
    - Window seat availability
    - Vegetarian meal (VGML) options

    What dates are you looking at for your trip?

Customer: March 15th, returning March 22nd

AI: [Calls search_flights]

    I found several options for March 15-22. Here are the best
    matches based on your preferences:

    **Recommended: SQ025**
    - SFO → SIN, March 15 at 11:30 PM
    - 15h 45m direct flight
    - Window seats available in Business and Economy
    - VGML confirmed available
    - Return: SQ026 on March 22

    I also noticed you have a $200 voucher from your previous
    delay - would you like me to apply that to this booking?

Customer: Yes please, that would be great

AI: [Calls create_booking with voucher]
    [Calls remember_preference - new trip confirmed]

    I've applied your $200 voucher. Here's your booking summary:

    Booking: SGP789
    Flights: SQ025 (Mar 15) / SQ026 (Mar 22)
    Seat: 42A (window) - both flights
    Meal: Vegetarian (VGML) confirmed
    Total after voucher: $1,245.00

    I'll remember you're heading to Singapore in March in case
    you need any assistance before your trip. Safe travels, David!
```

### Memory Features Demonstrated
- Preference recall (window, vegetarian)
- Past issue awareness (delay voucher)
- Context awareness (frequent Singapore traveler)
- New memory creation (upcoming trip)

---

## Scenario 8: Human Escalation Request

### Context
Customer explicitly requests human agent.

```
Customer: I need to speak to a real person

AI: [Escalation Analysis: explicit human request]
    [Decision: Offer Human with confirmation]

    Of course, I understand. I can connect you with one of our
    customer service specialists right away.

    Before I transfer you, could you briefly let me know what
    you need help with? This will help me connect you with the
    right specialist and share relevant context so they can
    assist you faster.

Customer: I have a complicated situation with multiple bookings
          that I need to sort out

AI: [Calls create_escalation_ticket]
    [Calls initiate_handoff]

    I understand - that definitely warrants personal attention.
    I'm connecting you with a specialist now who can help sort
    out your multiple bookings.

    Your reference number is: TKT-2024-34567

    I've shared your account details and booking information
    with them so you won't need to repeat yourself.

    Please hold for just a moment...

    [Transfer to Human Agent Queue]
```

### Key Behavior
- Immediate acknowledgment of human request
- No argument or excessive convincing to stay with AI
- Quick context gathering for efficient handoff
- Ticket creation for tracking
- Smooth transition messaging

---

## Loading Demo Scenarios

```python
# scripts/load_demo_scenarios.py

import asyncio
import json
from pathlib import Path

SCENARIOS_DIR = Path("data/demo_scenarios")


async def load_all_scenarios():
    """Load all demo scenarios into database."""

    scenario_files = [
        "01_happy_path.json",
        "02_delayed_rebooking.json",
        "03_frustrated_complaint.json",
        "04_vip_premium.json",
        "05_cancelled_compensation.json",
        "06_multi_issue.json",
        "07_returning_memory.json",
        "08_human_escalation.json",
    ]

    for filename in scenario_files:
        filepath = SCENARIOS_DIR / filename
        if filepath.exists():
            with open(filepath) as f:
                scenario = json.load(f)
                await load_scenario(scenario)
                print(f"Loaded: {filename}")


async def load_scenario(scenario: dict):
    """Load a single scenario into database."""

    async with get_session() as session:
        # Load customer
        if "customer" in scenario:
            await insert_customer(session, scenario["customer"])

        # Load booking
        if "booking" in scenario:
            await insert_booking(session, scenario["booking"])

        # Load memories (for Mem0)
        if "memories" in scenario:
            for memory in scenario["memories"]:
                await add_memory(
                    customer_id=scenario["customer"]["id"],
                    content=memory["content"],
                    memory_type=memory["type"]
                )


if __name__ == "__main__":
    asyncio.run(load_all_scenarios())
```

---

## CLI Quick Reference

```bash
# Load all demo scenarios
python scripts/load_demo_scenarios.py

# Load specific scenario
python scripts/load_demo_scenarios.py --scenario 3

# Reset demos (clear and reload)
python scripts/load_demo_scenarios.py --reset

# List available scenarios
python scripts/load_demo_scenarios.py --list
```
