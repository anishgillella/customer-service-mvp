# Humoniq Clone - AI Contact Center for Travel

> A comprehensive AI-powered customer support platform for the travel industry, combining voice AI, chat, email, and SMS channels with intelligent agent routing and human escalation.

---

## Table of Contents

1. [Project Context](#project-context)
2. [What is Humoniq](#what-is-humoniq)
3. [Our Approach](#our-approach)
4. [System Architecture](#system-architecture)
5. [Channels](#channels)
6. [AI Agents & Tools](#ai-agents--tools)
7. [Feature Specifications](#feature-specifications)
8. [AI Strategy](#ai-strategy)
9. [Tech Stack](#tech-stack)
10. [Data Strategy](#data-strategy)
11. [Key Metrics](#key-metrics)
12. [Competitive Advantages](#competitive-advantages)
13. [Documentation Structure](#documentation-structure)

---

## Project Context

This project is a demonstration of deep domain expertise in building AI-powered customer support systems for the travel industry. It showcases:

- **Domain Understanding**: Travel industry pain points, GDS/NDC integrations, customer service workflows
- **Technical Capability**: Multi-channel AI orchestration, real-time voice AI, complex booking systems
- **Product Thinking**: User experience, metrics that matter, enterprise requirements
- **Innovation**: Features and improvements beyond current market offerings

---

## What is Humoniq

[Humoniq](https://humoniq.ai) is a Y Combinator-backed startup building an AI contact center specifically for the travel industry.

### Their Value Proposition

> "By combining AI with human travel agents, we're redefining outsourced customer support for airlines, airports, OTAs, TMCs, and more."

### Their Target Customers

| Segment | What They Offer |
|---------|-----------------|
| **Airlines/Airports** | End-to-end BPO for all customer support operations |
| **Online Travel Agencies (OTAs)** | Make customer support a product differentiator |
| **Travel Management Companies (TMCs)** | AI-first support gateway to augment human teams |

### Their Claimed Results

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Average First Response | 351 sec | 17 sec | **95% faster** |
| Messages Per Incident | 23 msgs | 5 msgs | **78% fewer** |
| Monthly Error Costs | $1000s | $100s | **90% reduction** |
| Human Handling Rate | 100% | 57% | **43% automated** |
| Support NPS Rating | 33 | 72 | **118% improvement** |
| Humans Per 1K Requests | 15 | 6 | **60% fewer staff** |

### Their Key Features

- **Multi-Channel**: Voice, Chat, Email, SMS
- **Voice AI**: Inbound and outbound calls
- **Integrations**: NDC and GDS systems
- **Human Queue**: Expert agents for complex cases
- **The "ENGINE"**: Their AI orchestration layer

---

## Our Approach

### Philosophy

Build a system that is:

1. **AI-First, Human-Backed**: AI handles everything it can (target: 50%+), humans handle what requires empathy, judgment, or system access beyond AI capabilities
2. **Proactive, Not Just Reactive**: Don't wait for customers to complain - alert them before they even know there's a problem
3. **Channel-Agnostic**: Same intelligence across voice, chat, email, SMS - with channel-appropriate responses
4. **Enterprise-Ready**: Multi-tenant, secure, auditable, scalable

### Improvements Over Current Solutions

| Area | Current State | Our Improvement |
|------|---------------|-----------------|
| **Proactive Outreach** | Mostly reactive support | AI monitors flights, reaches out before customer knows about delays |
| **Memory** | Session-based context | Cross-session personalization with Mem0 (remembers preferences, past issues) |
| **Visual AI** | Text/voice only | Analyze damage photos for baggage claims |
| **Voice Experience** | Many agent handoffs | 3 agents with persona-based routing (fewer, smarter handoffs) |
| **Intent Understanding** | Rigid intent taxonomy | LLM naturally understands - no hardcoded 50-intent classification |
| **Agent Architecture** | 10+ specialized agents | 3 agents + many tools (simpler, more maintainable) |
| **Sentiment-Based Routing** | Rule-based triggers | Real-time frustration detection triggers agent switches |

---

## System Architecture

### High-Level Overview

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              CHANNEL LAYER                                       │
│                                                                                  │
│   ┌───────────────┐   ┌───────────────┐   ┌───────────────┐   ┌─────────────┐  │
│   │     VOICE     │   │     CHAT      │   │     EMAIL     │   │     SMS     │  │
│   │    (VAPI)     │   │   (Widget)    │   │  (IMAP/SMTP)  │   │  (Twilio)   │  │
│   │               │   │               │   │               │   │             │  │
│   │ • Inbound     │   │ • WebSocket   │   │ • Inbound     │   │ • Outbound  │  │
│   │   support     │   │ • Real-time   │   │   processing  │   │   alerts    │  │
│   │ • Outbound    │   │ • Rich UI     │   │ • Outbound    │   │ • 2-way     │  │
│   │   proactive   │   │ • File upload │   │   responses   │   │   support   │  │
│   └───────┬───────┘   └───────┬───────┘   └───────┬───────┘   └──────┬──────┘  │
│           │                   │                   │                  │         │
└───────────┼───────────────────┼───────────────────┼──────────────────┼─────────┘
            │                   │                   │                  │
            └───────────────────┴─────────┬─────────┴──────────────────┘
                                          │
                                          ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           UNIFIED MESSAGE ROUTER                                 │
│                                                                                  │
│   • Normalizes all channels to common message format                            │
│   • Maintains conversation state across channels                                │
│   • Identifies tenant and customer                                              │
│   • Routes to appropriate AI agent                                              │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
                                          │
                                          ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         AI UNDERSTANDING (LLM-Powered)                           │
│                                                                                  │
│   The LLM naturally understands customer needs without rigid intent taxonomy:   │
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐  │
│   │  "Is my flight on time?"        → Needs flight status tool              │  │
│   │  "Change to Thursday please"    → Needs booking modification tools      │  │
│   │  "This is ridiculous!"          → High frustration, empathetic response │  │
│   │  "I want compensation"          → Route to Complaints Agent             │  │
│   └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   Entity Extraction (LLM extracts naturally):                                   │
│   • Flight numbers (AA123, BA456)                                               │
│   • Dates ("tomorrow", "next Tuesday", "March 15")                              │
│   • Booking references (PNR codes)                                              │
│   • Passenger names, airports, seat preferences                                 │
│                                                                                  │
│   Sentiment Detection:                                                          │
│   • Frustration level → triggers agent switch or escalation                     │
│   • Urgency → affects response priority                                         │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
                                          │
                                          ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         AGENT SELECTION & ROUTING                                │
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐  │
│   │                                                                          │  │
│   │   Is customer VIP/Premium? ──── Yes ────► VIP CONCIERGE AGENT           │  │
│   │           │                               (sophisticated, personal)      │  │
│   │           │ No                                                           │  │
│   │           ▼                                                              │  │
│   │   Complaint or high frustration? ── Yes ─► COMPLAINTS AGENT             │  │
│   │           │                               (empathetic, calm)             │  │
│   │           │ No                                                           │  │
│   │           ▼                                                              │  │
│   │   MAIN SUPPORT AGENT (default)                                          │  │
│   │   (professional, helpful, efficient)                                    │  │
│   │                                                                          │  │
│   └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   Mid-conversation handoffs (VAPI Squads):                                      │
│   • Frustration increases → seamlessly transfer to Complaints Agent            │
│   • VIP identified mid-call → transfer to VIP Agent                            │
│   • Cannot resolve → escalate to human                                         │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
                                          │
                                          ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           3 AGENTS + SHARED TOOLS                                │
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐  │
│   │                      MAIN SUPPORT AGENT                                  │  │
│   │                      Persona: Professional, helpful, efficient           │  │
│   │                      Handles: 90% of conversations                       │  │
│   │                                                                          │  │
│   │   Tools: get_flight_status, lookup_booking, search_flights,             │  │
│   │          modify_booking, select_seat, add_baggage, process_checkin,     │  │
│   │          get_boarding_pass, search_knowledge_base, get_loyalty_info,    │  │
│   │          cancel_booking, calculate_refund, send_notification            │  │
│   └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐  │
│   │                      COMPLAINTS AGENT                                    │  │
│   │                      Persona: Empathetic, calm, patient                  │  │
│   │                      Voice: Different (soothing, mature)                 │  │
│   │                      Triggers: High frustration, compensation requests   │  │
│   │                                                                          │  │
│   │   Tools: log_complaint, check_compensation_eligibility,                 │  │
│   │          calculate_compensation, offer_resolution, escalate_to_human,   │  │
│   │          lookup_booking, get_flight_status (for context)                │  │
│   └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐  │
│   │                      VIP CONCIERGE AGENT (Optional)                      │  │
│   │                      Persona: Sophisticated, personal, premium           │  │
│   │                      Triggers: Gold/Platinum tier, Business/First class  │  │
│   │                                                                          │  │
│   │   Tools: Same as Main Agent + priority handling                         │  │
│   └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
                                          │
                                          ▼
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              ACTION LAYER (Tools)                                │
│                                                                                  │
│   ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐              │
│   │  FLIGHT     │ │  BOOKING    │ │  KNOWLEDGE  │ │   MEMORY    │              │
│   │  DATA APIs  │ │  SYSTEM     │ │  BASE       │ │   (Mem0)    │              │
│   │             │ │             │ │             │ │             │              │
│   │ • AeroAPI   │ │ • Search    │ │ • Policies  │ │ • Customer  │              │
│   │ • Aviation  │ │ • Create    │ │ • FAQs      │ │   prefs     │              │
│   │   Stack     │ │ • Modify    │ │ • Procedures│ │ • Past      │              │
│   │ • Real-time │ │ • Cancel    │ │ • Per-tenant│ │   issues    │              │
│   │   status    │ │ • Seat maps │ │ • RAG       │ │ • Cross-    │              │
│   │             │ │ • Pricing   │ │   search    │ │   session   │              │
│   └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘              │
│                                                                                  │
│   ┌─────────────┐ ┌─────────────┐ ┌─────────────┐                              │
│   │  TICKET     │ │NOTIFICATION │ │  ANALYTICS  │                              │
│   │  SYSTEM     │ │  SERVICE    │ │  TRACKING   │                              │
│   │             │ │             │ │             │                              │
│   │ • Create    │ │ • Email     │ │ • Events    │                              │
│   │ • Escalate  │ │ • SMS       │ │ • Metrics   │                              │
│   │ • Priority  │ │             │ │ • Logs      │                              │
│   └─────────────┘ └─────────────┘ └─────────────┘                              │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
                                          │
                              ┌───────────┴───────────┐
                              ▼                       ▼
                 ┌────────────────────┐  ┌────────────────────┐
                 │   AI RESOLUTION    │  │  HUMAN ESCALATION  │
                 │                    │  │                    │
                 │ • Direct response  │  │ • Context summary  │
                 │ • Action execution │  │ • Full transcript  │
                 │ • Confirmation     │  │ • Priority queue   │
                 │ • Follow-up        │  │ • Agent interface  │
                 │                    │  │                    │
                 │ Target: 50%+       │  │ Complex cases      │
                 └────────────────────┘  └────────────────────┘
```

### Data Flow Example: Flight Delay Inquiry

```
1. CUSTOMER: "Is my flight AA123 tomorrow still on time?"
                              │
                              ▼
2. CHANNEL LAYER (Voice/Chat)
   • Receive message
   • Identify tenant (which airline/OTA)
   • Start conversation session
                              │
                              ▼
3. UNDERSTANDING LAYER
   • Intent: flight_status_inquiry (confidence: 0.96)
   • Entities: {flight: "AA123", date: "tomorrow"}
   • Sentiment: slightly_anxious (0.3)
   • Language: English
                              │
                              ▼
4. ORCHESTRATION
   • Route to: Flight Status Agent
   • No escalation needed
   • Load customer context from Mem0
                              │
                              ▼
5. FLIGHT STATUS AGENT
   • Call AeroAPI: GET /flights/AA123
   • Response: Delayed 2 hours (weather)
   • Check: rebooking options available?
   • Generate response with empathy (anxious customer)
                              │
                              ▼
6. RESPONSE
   "I just checked on your flight AA123 tomorrow - it's currently
   showing a 2-hour delay due to weather.

   Updated times:
   ✈️ New departure: 4:30 PM (was 2:30 PM)
   🛬 New arrival: 7:45 PM

   Would you like me to:
   1. Set up alerts for any further changes?
   2. Look at alternative flights?"
                              │
                              ▼
7. FOLLOW-UP
   • Save interaction to Mem0
   • Track metrics (response time, resolution)
   • Optionally: set up proactive monitoring
```

---

---

## Channels

### Voice (VAPI)

**Inbound Calls**
- Customer calls dedicated phone number
- VAPI handles speech-to-text (Deepgram)
- AI processes and responds
- Text-to-speech (ElevenLabs) speaks response

**Outbound Calls (Proactive)**
- System initiates call for: delays, cancellations, rebooking offers
- AI conversation with customer
- Customer can opt-out

**VAPI Squads - Agent Handoffs**
- 3 agents with different personas (not 10)
- Warm transfer between agents (seamless, not mentioned to user)
- Context preserved across transfers via VAPI's handoff mechanism

| Agent | Persona | Voice | Triggers |
|-------|---------|-------|----------|
| Main Support | Professional, helpful | Clear, efficient | Default |
| Complaints | Empathetic, calm | Soothing, mature | High frustration, compensation |
| VIP Concierge | Sophisticated | Refined, personal | Premium tier customers |

### Chat Widget

**Embeddable Widget**
```html
<script src="https://cdn.humoniq.ai/widget.js"
        data-tenant-id="airline-123"
        data-theme="light">
</script>
```

**Features**
- Floating button, expandable chat window
- Custom branding per tenant
- Rich messages: cards, carousels, quick replies
- File upload (images for baggage claims)
- Typing indicators
- Message history persistence
- Mobile responsive

### Email Channel

**Inbound Processing**
- Monitor inbox via IMAP
- Thread detection (group related emails)
- Priority scoring based on sentiment/urgency
- Queue for AI processing

**AI Processing**
- Extract key information
- Draft response
- Include relevant booking details
- Attach documents if needed

**Outbound**
- Booking confirmations
- Flight notifications
- Follow-ups

### SMS Channel

**Outbound (Primary)**
- Delay/cancellation alerts
- Gate change notifications
- Check-in reminders
- Boarding reminders

**Inbound (2-way)**
- Quick responses to notifications
- Simple queries

---

## AI Agents & Tools

### Design Philosophy

**Why 3 agents instead of 10?**

Switch agents when the **PERSONA** needs to change, not just the **CAPABILITY**.

| Many Agents (Old) | Few Agents + Tools (New) |
|-------------------|--------------------------|
| 10 specialized agents | 3 agents with different personas |
| Frequent handoffs | Minimal handoffs |
| Each agent limited scope | Each agent has many tools |
| Complex orchestration | Simple routing |

### Agent 1: Main Support Agent

**Handles**: 90% of all conversations

**Persona**: Professional, helpful, efficient

**System Prompt Approach**:
```
You are a customer support agent for [AIRLINE]. You help customers with
their travel needs including flight status, bookings, modifications,
check-in, baggage, and general questions.

Be conversational, helpful, and efficient. Use the tools available to
you to look up information and take actions. Don't ask unnecessary
questions - use context from the conversation.

If a customer becomes very frustrated or requests compensation,
transfer them to the Complaints specialist who is better equipped
to handle those situations with appropriate empathy.
```

**Tools Available**:
| Tool | Purpose |
|------|---------|
| `get_flight_status(flight_number, date)` | Real-time flight status from AeroAPI |
| `lookup_booking(pnr, last_name)` | Retrieve booking details |
| `search_flights(origin, dest, date, passengers)` | Find available flights |
| `modify_booking(pnr, changes)` | Change dates, routes |
| `get_seat_map(flight_id)` | Get aircraft seat map |
| `select_seat(pnr, passenger, seat)` | Assign seat |
| `add_baggage(pnr, quantity)` | Add checked bags |
| `process_checkin(pnr)` | Online check-in |
| `get_boarding_pass(pnr)` | Generate boarding pass |
| `cancel_booking(pnr)` | Cancel and calculate refund |
| `search_knowledge_base(query)` | RAG search for policies/FAQs |
| `get_loyalty_info(member_id)` | Points, tier status |
| `send_notification(type, recipient, content)` | Email/SMS |
| `transfer_to_complaints()` | Handoff to Complaints Agent |
| `transfer_to_vip()` | Handoff to VIP Agent |

### Agent 2: Complaints Agent

**Handles**: Frustrated customers, compensation claims, escalations

**Persona**: Empathetic, calm, patient

**Voice**: Different from Main Agent - soothing, mature tone

**Triggers for Transfer**:
- Frustration detected (sentiment analysis)
- Customer mentions "compensation", "complaint", "ridiculous"
- EU261 or delay compensation requests
- Explicit request to speak to someone about an issue

**System Prompt Approach**:
```
You are a customer care specialist handling complaints and compensation
for [AIRLINE]. Customers transferred to you are often frustrated.

Your approach:
1. Acknowledge their frustration genuinely
2. Listen and let them explain fully
3. Apologize sincerely where appropriate
4. Assess what resolution is possible
5. Offer fair compensation when eligible
6. Escalate to human if you cannot resolve

Be patient. Never be defensive. Focus on resolution.
```

**Tools Available**:
| Tool | Purpose |
|------|---------|
| `lookup_booking(pnr, last_name)` | Get booking context |
| `get_flight_status(flight_number, date)` | Verify delay/cancellation |
| `log_complaint(pnr, category, description)` | Record the issue |
| `check_eu261_eligibility(pnr, issue)` | Check compensation rules |
| `calculate_compensation(pnr, issue_type)` | Determine amount |
| `offer_compensation(pnr, amount, type)` | Make an offer |
| `escalate_to_human(pnr, reason, summary)` | Create ticket for human |

**EU261 Compensation Rules** (built into eligibility tool):
| Delay | Distance | Compensation |
|-------|----------|--------------|
| 3+ hours | < 1500 km | €250 |
| 3+ hours | 1500-3500 km | €400 |
| 4+ hours | > 3500 km | €600 |

### Agent 3: VIP Concierge (Optional)

**Handles**: Premium customers

**Persona**: Sophisticated, personal, premium service

**Triggers for Transfer**:
- Gold/Platinum loyalty tier detected
- Business/First class booking
- High lifetime value customer

**Tools**: Same as Main Agent, but with priority handling and more personalized approach.

---

## AI Understanding

### No Rigid Intent Classification

The LLM naturally understands customer needs. We don't constrain it to a fixed taxonomy.

**Instead of**:
```python
# OLD: Classify into 1 of 50 intents
intent = classify_intent(message, INTENT_LIST)
```

**We do**:
```python
# NEW: LLM understands naturally and selects appropriate tools
response = agent.process(
    message=customer_message,
    tools=available_tools,
    context=conversation_history
)
```

### Entity Extraction

The LLM extracts entities naturally during conversation:

| Entity | Examples | How LLM Handles |
|--------|----------|-----------------|
| Flight Number | "AA123", "flight 456" | Recognizes patterns, asks if ambiguous |
| Date | "tomorrow", "next Tuesday" | Understands relative dates |
| PNR | "ABC123", "my booking" | Asks if not provided |
| Passenger | "John Smith", "me and my wife" | Extracts names, counts |

### Sentiment Detection

Monitor frustration to trigger agent switches:

```python
# Sentiment tracked across conversation
if sentiment.frustration > 0.8:
    # Transfer to Complaints Agent
    await transfer_to_complaints(context_summary)
```

**Escalation Triggers** (LLM-based analysis):
- Sustained high frustration detected by LLM (2+ messages)
- Sentiment trajectory declining over conversation
- Explicit request for human agent
- Repeated failed resolution attempts
- Context indicates issue is beyond AI capability

---

## Feature Specifications

---

### 4. Booking System

#### 4.1 Flight Search

**Search Parameters**:
```typescript
interface FlightSearchRequest {
  origin: string;           // Airport code (JFK, LAX)
  destination: string;      // Airport code
  departureDate: string;    // YYYY-MM-DD
  returnDate?: string;      // For round trips
  passengers: {
    adults: number;
    children: number;
    infants: number;
  };
  cabinClass: 'economy' | 'premium_economy' | 'business' | 'first';
  directOnly?: boolean;
}
```

**Search Results**:
```typescript
interface FlightSearchResult {
  flights: Flight[];
  filters: {
    airlines: string[];
    stops: number[];
    priceRange: { min: number; max: number };
    departureTimeRange: { earliest: string; latest: string };
  };
}

interface Flight {
  id: string;
  airline: string;
  flightNumber: string;
  departure: {
    airport: string;
    time: string;
    terminal: string;
  };
  arrival: {
    airport: string;
    time: string;
    terminal: string;
  };
  duration: string;
  stops: number;
  aircraft: string;
  pricing: {
    economy: number;
    business: number;
    first: number;
  };
  seatsAvailable: {
    economy: number;
    business: number;
    first: number;
  };
}
```

#### 4.2 Booking Management

**Booking Lifecycle**:
```
CREATED → CONFIRMED → CHECKED_IN → COMPLETED
    ↓         ↓
CANCELLED  MODIFIED
```

**Booking Data Model**:
```typescript
interface Booking {
  pnr: string;                    // 6-char reference
  status: BookingStatus;
  createdAt: Date;

  // Flight segments
  segments: FlightSegment[];

  // Passengers
  passengers: Passenger[];

  // Contact
  contactEmail: string;
  contactPhone: string;

  // Pricing
  baseFare: number;
  taxes: number;
  fees: number;
  totalPrice: number;
  currency: string;

  // Ancillaries
  baggage: BaggageSelection[];
  seats: SeatSelection[];
  meals: MealSelection[];

  // Metadata
  tenantId: string;
  loyaltyNumber?: string;
}
```

#### 4.3 Seat Maps

**Aircraft Configurations**:

| Aircraft | Rows | Config | Total Seats |
|----------|------|--------|-------------|
| A320 | 30 | 3-3 | 180 |
| B737-800 | 32 | 3-3 | 189 |
| A350-900 | 40 | 3-3-3 | 350 |
| B777-300ER | 42 | 3-4-3 | 396 |

**Seat Data Model**:
```typescript
interface SeatMap {
  aircraft: string;
  cabins: Cabin[];
}

interface Cabin {
  class: 'first' | 'business' | 'premium_economy' | 'economy';
  rows: Row[];
}

interface Row {
  number: number;
  seats: Seat[];
  isExitRow: boolean;
  hasExtraLegroom: boolean;
}

interface Seat {
  code: string;          // "14A"
  available: boolean;
  price: number;         // Extra cost (0 for standard)
  features: string[];    // ["window", "extra_legroom"]
  restrictions?: string; // "Not suitable for children"
}
```

**Interactive Seat Map UI**:
- SVG-based rendering
- Click to select
- Color coding: available, occupied, selected, premium
- Hover for details
- Price display

#### 4.4 Pricing Engine

**Fare Components**:
```
Total = Base Fare + Taxes + Fees + Ancillaries

Base Fare: Depends on route, date, cabin, availability
Taxes: Government taxes, airport fees
Fees: Booking fee, payment fee
Ancillaries: Baggage, seats, meals
```

**Dynamic Pricing Factors**:
- Days until departure (closer = more expensive)
- Seat availability (fewer seats = higher price)
- Day of week (weekends often cheaper)
- Season (holidays = peak pricing)
- Competition (route-specific)

---

### 5. Knowledge & Memory

#### 5.1 Knowledge Base (RAG)

**Document Types**:
- Policies (refund, cancellation, baggage)
- FAQs
- Procedures (rebooking, claims)
- Route information
- Visa requirements
- COVID/health requirements

**RAG Implementation**:
```python
# Embedding and storage
documents = load_documents("knowledge/")
chunks = chunk_documents(documents, chunk_size=500)
embeddings = embed_chunks(chunks, model="text-embedding-3-small")
store_in_pgvector(embeddings)

# Retrieval
def search_knowledge(query: str, k: int = 5):
    query_embedding = embed(query)
    results = pgvector.similarity_search(query_embedding, k=k)
    return results
```

**Per-Tenant Knowledge**:
- Each tenant has own knowledge base
- Tenant-specific policies
- Branded responses
- Custom FAQ content

#### 5.2 Mem0 Integration

**What We Store**:
```python
# Customer preferences
{
    "customer_id": "cust_123",
    "preferences": {
        "seat": "window",
        "meal": "vegetarian",
        "communication": "email",
        "language": "Spanish"
    },
    "past_issues": [
        {
            "date": "2024-11-15",
            "type": "lost_baggage",
            "resolution": "delivered_next_day",
            "satisfaction": "positive"
        }
    ],
    "loyalty": {
        "tier": "gold",
        "total_flights": 47
    }
}
```

**Use Cases**:
- "Welcome back, Mr. Smith! I see you usually prefer window seats."
- "I notice you had a baggage issue on your last flight - I hope that was resolved satisfactorily."
- "Based on your preferences, I've selected vegetarian meals for this booking."

#### 5.3 Conversation Context

**Session State**:
```python
{
    "session_id": "sess_abc123",
    "channel": "voice",
    "customer": {
        "identified": true,
        "name": "John Smith",
        "pnr": "ABC123"
    },
    "current_booking": { ... },
    "current_agent": "modification_agent",
    "conversation_history": [ ... ],
    "pending_actions": [],
    "sentiment_history": [0.3, 0.4, 0.6, 0.7],  # Increasing frustration
    "start_time": "2024-01-20T10:30:00Z"
}
```

---

### 6. Proactive Features

#### 6.1 Flight Monitoring

**What We Monitor**:
- All flights with active bookings
- Status changes (delays, cancellations, gate changes)
- Weather impact on routes
- Airport disruptions

**Monitoring Architecture**:
```
┌─────────────┐      ┌─────────────┐      ┌─────────────┐
│  Scheduled  │ ───► │  AeroAPI    │ ───► │  Compare    │
│  Job (5min) │      │  Query      │      │  with Last  │
└─────────────┘      └─────────────┘      └─────────────┘
                                                │
                                                ▼
                                          ┌─────────────┐
                                          │  Changes    │
                                          │  Detected?  │
                                          └─────────────┘
                                                │
                              ┌─────────────────┼─────────────────┐
                              ▼                 ▼                 ▼
                        ┌──────────┐     ┌──────────┐     ┌──────────┐
                        │  Delay   │     │  Cancel  │     │   Gate   │
                        │  Alert   │     │  Alert   │     │  Change  │
                        └──────────┘     └──────────┘     └──────────┘
```

#### 6.2 Proactive Notifications

| Trigger | Timing | Channels | Message |
|---------|--------|----------|---------|
| Delay > 30min | Immediately | Push, SMS, Email | Status + new times + rebooking option |
| Cancellation | Immediately | Call, SMS, Email | Status + rebooking options + compensation info |
| Gate change | Immediately | Push, SMS | New gate info |
| Check-in opens | 24h before | Email, Push | Check-in link + seat selection |
| Boarding reminder | 45min before | Push | Gate + boarding time |
| Weather warning | 6h before | Email | Potential impact + what we're doing |

#### 6.3 Intelligent Rebooking

**During Disruptions**:
```python
def suggest_rebooking(cancelled_booking):
    alternatives = search_alternatives(
        origin=cancelled_booking.origin,
        destination=cancelled_booking.destination,
        date_range=(original_date - 1d, original_date + 2d),
        passengers=cancelled_booking.passengers
    )

    ranked = rank_alternatives(alternatives, preferences={
        "minimize_delay": 0.4,
        "same_airline": 0.3,
        "similar_time": 0.2,
        "direct_preferred": 0.1
    })

    return top_3_options(ranked)
```

---

### 7. Escalation & Human Handoff

#### 7.1 Escalation Detection

**Automatic Triggers**:

| Trigger | Threshold | Action |
|---------|-----------|--------|
| Frustration score | > 0.8 for 2+ messages | Offer human option |
| Explicit request | "speak to human" | Immediate transfer |
| Failed resolution | 3+ attempts | Escalate |
| Legal mention | "lawyer", "sue", "court" | Immediate escalate |
| VIP customer | Gold+ tier | Priority queue |
| High value | Booking > $5000 | Priority queue |
| Complexity | EU261 claim | Escalate after assessment |

**Escalation Decision Model**:
```python
def should_escalate(conversation):
    score = 0

    # Sentiment factors
    if conversation.frustration > 0.8:
        score += 30
    if conversation.frustration_increasing:
        score += 20

    # Complexity factors
    if conversation.intent in COMPLEX_INTENTS:
        score += 25
    if conversation.involves_compensation:
        score += 15

    # History factors
    if conversation.failed_attempts > 2:
        score += 30
    if conversation.customer.vip:
        score += 10

    return score > 50
```

#### 7.2 Context Handoff

**What We Send to Human Agent**:
```python
{
    "summary": "Customer frustrated about 3-hour delay on AA123.
                Seeking EU261 compensation. AI assessed eligibility
                as likely valid (€400). Customer wants confirmation
                from human.",

    "customer": {
        "name": "John Smith",
        "loyalty_tier": "Gold",
        "lifetime_value": "$15,000",
        "previous_issues": 2
    },

    "booking": {
        "pnr": "ABC123",
        "route": "JFK → LHR",
        "date": "2024-01-20",
        "class": "Business",
        "value": "$3,500"
    },

    "ai_assessment": {
        "eu261_eligible": true,
        "recommended_compensation": "€400",
        "confidence": 0.85
    },

    "conversation_transcript": [ ... ],

    "suggested_response": "I understand your frustration with the delay.
                          I can confirm you're eligible for €400
                          compensation under EU261. Shall I process
                          that for you now?"
}
```

#### 7.3 Agent Interface (Stub)

**Dashboard Features**:
- Queue of escalated conversations
- Priority sorting (VIP, frustration level, wait time)
- Full context view
- One-click actions
- AI-suggested responses
- Quick response templates

---

### 8. Multi-Tenancy

#### 8.1 Tenant Configuration

```typescript
interface TenantConfig {
  id: string;
  name: string;                    // "SkyWay Airlines"
  type: 'airline' | 'ota' | 'tmc';

  branding: {
    logo: string;
    primaryColor: string;
    secondaryColor: string;
    fontFamily: string;
  };

  voice: {
    welcomeMessage: string;
    voiceId: string;              // ElevenLabs voice
    persona: string;              // "friendly", "professional"
  };

  channels: {
    voice: { enabled: boolean; phoneNumber: string };
    chat: { enabled: boolean; widgetId: string };
    email: { enabled: boolean; inboxAddress: string };
    sms: { enabled: boolean; phoneNumber: string };
  };

  escalation: {
    frustrationThreshold: number;
    maxAttempts: number;
    vipAutoEscalate: boolean;
    complexIntents: string[];
  };

  integrations: {
    gds: { provider: string; credentials: object };
    ndc: { airlines: string[]; credentials: object };
    loyalty: { endpoint: string; apiKey: string };
  };

  policies: {
    refundAuto: { enabled: boolean; maxAmount: number };
    compensationAuto: { enabled: boolean; types: string[] };
  };
}
```

#### 8.2 Tenant Types

| Type | Typical Config | Special Features |
|------|----------------|------------------|
| **Airline** | Full BPO, all channels, deep integration | NDC, loyalty, operations data |
| **OTA** | Customer support focus, multi-airline | Price comparison, multi-carrier booking |
| **TMC** | B2B focus, corporate policies | Policy enforcement, expense integration |

---

### 9. Admin Dashboard

#### 9.1 Overview

```
┌─────────────────────────────────────────────────────────────────┐
│  HUMONIQ ADMIN                              SkyWay Airlines ▼   │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌───────────┐ │
│  │ ACTIVE NOW  │ │ AVG RESPONSE│ │ RESOLUTION  │ │    NPS    │ │
│  │     127     │ │   12 sec    │ │    68%      │ │    74     │ │
│  │  ▲ 15%      │ │  ▼ 8%       │ │  ▲ 5%       │ │  ▲ 3      │ │
│  └─────────────┘ └─────────────┘ └─────────────┘ └───────────┘ │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ CONVERSATIONS TODAY                                      │   │
│  │                                                          │   │
│  │  1200 ┤                                    ╭─╮          │   │
│  │  1000 ┤                              ╭─────╯ │          │   │
│  │   800 ┤                        ╭─────╯       │          │   │
│  │   600 ┤                  ╭─────╯             │          │   │
│  │   400 ┤            ╭─────╯                   │          │   │
│  │   200 ┤      ╭─────╯                         │          │   │
│  │     0 ┼──────╯                               ╰──────    │   │
│  │       8am  10am  12pm  2pm   4pm   6pm   8pm            │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────┐ ┌─────────────────────────────┐   │
│  │ TOP INTENTS TODAY       │ │ RECENT ESCALATIONS          │   │
│  │                         │ │                             │   │
│  │ Flight Status    45%    │ │ • John S. - EU261 claim    │   │
│  │ Booking Change   22%    │ │ • Mary T. - Lost baggage   │   │
│  │ Seat Selection   12%    │ │ • Bob K. - Refund dispute  │   │
│  │ Cancellation      8%    │ │ • Jane D. - VIP complaint  │   │
│  │ Other           13%     │ │                             │   │
│  └─────────────────────────┘ └─────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

#### 9.2 Key Screens

| Screen | Purpose |
|--------|---------|
| **Dashboard** | Overview metrics, real-time stats |
| **Conversations** | List/search all conversations |
| **Conversation Detail** | Full transcript, AI decisions, actions taken |
| **Escalation Queue** | Pending human handoffs |
| **Knowledge Base** | Manage policies, FAQs |
| **Analytics** | Deep dive metrics, trends |
| **Settings** | Tenant config, integrations, users |

---

### 10. Analytics & Metrics

#### 10.1 Key Performance Indicators

| Metric | Definition | Target |
|--------|------------|--------|
| **First Response Time** | Time from message to AI response | < 20 sec |
| **Messages Per Incident** | Avg messages to resolve | < 6 |
| **AI Resolution Rate** | % resolved without human | > 50% |
| **Human Handling Rate** | % requiring human | < 50% |
| **Escalation Rate** | % escalated | < 30% |
| **Customer Satisfaction** | Post-conversation rating | > 4.0/5 |
| **NPS** | Net Promoter Score | > 70 |
| **Average Handle Time** | Total conversation duration | < 5 min |

#### 10.2 Analytics Dashboards

**Operational Dashboard**:
- Real-time conversation volume
- Active conversations by channel
- Queue depth
- Response times

**Performance Dashboard**:
- Resolution rates over time
- Intent distribution
- Escalation reasons
- Agent performance

**Customer Dashboard**:
- Satisfaction trends
- Common complaints
- Repeat contact rate
- Customer effort score

---

## AI Strategy

### Model Selection

| Component | Model | Reasoning |
|-----------|-------|-----------|
| **Agent Reasoning** | google/gemini-3-flash-preview via OpenRouter | Fast inference, strong tool use, cost-effective |
| **Response Generation** | google/gemini-3-flash-preview via OpenRouter | Natural, empathetic responses |
| **Quick Classification** | google/gemini-2.5-flash via OpenRouter | Ultra-fast, very cost-effective |
| **Sentiment Analysis** | google/gemini-2.5-flash via OpenRouter | Good accuracy, low latency |
| **Summarization** | google/gemini-2.5-flash via OpenRouter | Efficient for summaries |
| **Embeddings** | openai/text-embedding-3-small via OpenRouter | Good quality, low cost |
| **Voice STT** | Deepgram (via VAPI) | Real-time, accurate |
| **Voice TTS** | ElevenLabs (via VAPI) | Natural sounding |

### Cost Optimization

1. **Classify first** - Route simple queries to cheaper processing
2. **Cache responses** - FAQ answers, flight status (with TTL)
3. **Structured outputs** - JSON mode reduces tokens
4. **Batch processing** - Email, analytics in batches

### Prompt Engineering Principles

1. **Role clarity** - Each agent has clear purpose
2. **Tool descriptions** - Clear, unambiguous tool docs
3. **Examples** - Few-shot examples for edge cases
4. **Guardrails** - Prevent hallucination, stay on topic
5. **Personality** - Consistent brand voice

---

## Tech Stack

### Backend

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Runtime** | Python 3.12 | Main language |
| **Framework** | FastAPI | API server |
| **Database** | PostgreSQL | Primary data store |
| **Vector Store** | pgvector | RAG embeddings |
| **Cache** | Redis | Session state, caching |
| **Task Queue** | Celery | Background jobs |
| **WebSocket** | FastAPI WebSockets | Real-time chat |

### Frontend

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Framework** | Next.js 14 | React framework |
| **Styling** | TailwindCSS | Utility CSS |
| **Components** | shadcn/ui | UI components |
| **State** | Zustand | State management |
| **Data Fetching** | TanStack Query | API calls, caching |
| **Charts** | Recharts | Analytics visualization |
| **Animations** | Framer Motion | UI animations |

### External Services

| Service | Purpose | API Key Status |
|---------|---------|----------------|
| **OpenRouter** | LLM gateway | Needed |
| **VAPI** | Voice AI | Needed |
| **AeroAPI** | Flight data (production) | Optional (using mock data for MVP) |
| **AviationStack** | Flight schedules (production) | Optional (using mock data for MVP) |
| **OpenFlights** | Static reference data | ✅ Free (public dataset) |
| **Mem0** | Long-term memory | Needed |
| **Langfuse** | LLM observability & cost tracking | Needed (or self-host) |
| **Deepgram** | Speech-to-text | Via VAPI |
| **ElevenLabs** | Text-to-speech | Via VAPI |

---

## Data Strategy

Since we don't have access to tenant internal systems (CRM, booking systems, loyalty platforms), all data for Humoniq is either:

1. **Static Reference Data** - Downloaded from free public datasets
2. **Generated Mock Data** - Created using Faker and custom logic
3. **Optional Real-Time APIs** - For production use when budget allows

### Static Reference Data (OpenFlights)

| Data | Source | Records |
|------|--------|---------|
| **Airports** | OpenFlights dataset | ~5,000 |
| **Airlines** | OpenFlights dataset | ~1,000 |
| **Routes** | OpenFlights dataset | ~40,000 |
| **Aircraft Types** | Manual curation | ~50 |

### Generated Mock Data

| Data | Generation Method |
|------|-------------------|
| **Customers** | Faker (names, emails, phones) |
| **Bookings** | Faker + realistic patterns |
| **Flights** | Generated from routes + schedules |
| **Tickets/Support Cases** | Scenario-based generation |
| **Pricing** | Algorithm based on route/date |
| **Seat Maps** | Fixed aircraft configs |
| **Loyalty Accounts** | Generated with tier distribution |

### Optional Production APIs

| Data | Source | Usage |
|------|--------|-------|
| **Live Flight Status** | AeroAPI | Real-time status (when available) |
| **Flight Schedules** | AviationStack | Future flights (when available) |

### Sample Tenants

| Tenant | Type | Brand |
|--------|------|-------|
| **SkyWay Airlines** | Airline | Blue, professional |
| **TravelEase** | OTA | Green, friendly |
| **CorporateJet TMC** | TMC | Gray, business |

---

## Key Metrics We're Targeting

| Metric | Industry Avg | Our Target | Humoniq Claims |
|--------|--------------|------------|----------------|
| First Response | 351 sec | < 20 sec | 17 sec |
| Messages/Incident | 23 | < 6 | 5 |
| Human Handling | 100% | < 50% | 57% |
| NPS | 33 | > 70 | 72 |
| Humans/1K Requests | 15 | < 6 | 6 |

---

## Competitive Advantages

### vs Browser Agents (Operator, etc.)

| Factor | Browser Agents | Our Platform |
|--------|----------------|--------------|
| Speed | 10-20 sec/action | < 1 sec |
| Voice | No real-time voice | Full VAPI integration |
| Backend Access | Only web interfaces | Direct system integration |
| Proactive | Reactive only | Monitors and alerts |
| Enterprise | Consumer-focused | Multi-tenant, compliant |
| Scale | Limited concurrency | Thousands simultaneous |

### vs Traditional BPOs

| Factor | Traditional BPO | Our Platform |
|--------|-----------------|--------------|
| Response Time | Minutes | Seconds |
| Availability | Business hours | 24/7 |
| Consistency | Varies by agent | Consistent AI |
| Scaling | Hire & train | Instant |
| Cost | Per agent | Per interaction |

### vs Generic AI Chatbots

| Factor | Generic Chatbot | Our Platform |
|--------|-----------------|--------------|
| Domain Knowledge | Generic | Travel-specific |
| Integrations | Basic | GDS, NDC, flight APIs |
| Voice | Limited | Full VAPI with squads |
| Actions | Informational | Transactional |
| Escalation | Simple handoff | Context-rich transfer |

---

## Documentation Structure

```
docs/
├── README.md                       # This file - comprehensive overview
│
├── 00-overview/                     # ✅ COMPLETE
│   ├── product-vision.md           # Why we're building this
│   ├── system-architecture.md      # Detailed architecture diagrams
│   └── tech-stack.md               # Technology decisions & rationale
│
├── 01-foundation/                   # ✅ COMPLETE
│   ├── project-structure.md        # Code organization
│   ├── database-schema.md          # Full PostgreSQL schema
│   ├── authentication.md           # Auth implementation
│   └── multi-tenancy.md            # Tenant isolation & config
│
├── 02-core-ai/                      # ✅ COMPLETE
│   ├── ai-orchestration.md         # How the 3 agents coordinate
│   ├── agent-prompts.md            # System prompts for each agent
│   ├── tools-reference.md          # All available tools documented
│   ├── sentiment-escalation.md     # Frustration detection & handoffs
│   └── observability-costs.md      # Langfuse integration, cost tracking, telemetry
│
├── 03-channels/                     # ✅ COMPLETE
│   ├── overview.md                 # Multi-channel strategy
│   ├── voice-vapi.md               # VAPI integration & squads
│   ├── chat-widget.md              # Widget implementation
│   ├── email-channel.md            # Email processing
│   └── sms-channel.md              # SMS notifications
│
├── 04-booking-system/
│   ├── overview.md                 # Booking architecture
│   ├── flight-search.md            # Search implementation
│   ├── booking-management.md       # CRUD operations
│   ├── seat-maps.md                # Seat selection UI
│   └── pricing-engine.md           # Fare calculation
│
├── 05-knowledge-memory/
│   ├── knowledge-base-rag.md       # RAG implementation
│   ├── mem0-integration.md         # Long-term memory
│   └── conversation-context.md     # Session management
│
├── 06-admin-analytics/
│   ├── admin-dashboard.md          # Admin UI design
│   ├── analytics.md                # Metrics & tracking
│   └── tenant-configuration.md     # Per-tenant settings
│
├── 07-escalation/
│   ├── escalation-detection.md     # When to escalate
│   ├── ticket-system.md            # Ticket creation
│   └── human-handoff.md            # Context transfer to humans
│
├── 08-integrations/
│   ├── openrouter.md               # LLM gateway setup
│   ├── vapi-squads.md              # Voice AI & handoffs
│   ├── flight-apis.md              # AeroAPI, AviationStack
│   └── mem0.md                     # Memory service setup
│
└── 09-data/
    ├── data-sources.md             # OpenFlights data, static reference data
    ├── mock-generator.md           # Faker-based generators
    └── sample-scenarios.md         # Pre-built demo scenarios
```

---

## Next Steps

1. **Set up project structure** - Initialize Python backend, Next.js frontend
2. **Database schema** - PostgreSQL tables for tenants, bookings, conversations
3. **Core AI agents** - Main Support + Complaints + VIP with tools
4. **VAPI integration** - Voice with squads for agent handoffs
5. **Chat widget** - Embeddable widget + web interface
6. **Booking system** - Mock with real flight data from AeroAPI
7. **Knowledge base** - RAG over policies and FAQs
8. **Email/SMS channels** - Notifications and async support
9. **Admin dashboard** - Configuration and analytics
10. **Testing & Polish** - End-to-end scenarios, demo preparation
