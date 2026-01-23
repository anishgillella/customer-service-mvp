# Product Vision

## What We're Building

An AI-powered contact center platform specifically designed for the travel industry. The platform handles customer support across voice, chat, email, and SMS channels, using intelligent AI agents that can resolve most inquiries automatically while seamlessly escalating complex cases to human agents.

---

## Target Market

### Primary Customers (B2B)

| Segment | Description | Key Needs |
|---------|-------------|-----------|
| **Airlines** | Commercial airlines of all sizes | High volume support, disruption handling, loyalty integration |
| **Online Travel Agencies (OTAs)** | Booking platforms like Expedia, Kayak | Multi-airline support, price comparisons, booking modifications |
| **Travel Management Companies (TMCs)** | Corporate travel managers | Policy enforcement, expense tracking, traveler management |
| **Airports** | Airport authorities | Flight information, services, lost & found |

### End Users (B2B2C)

Travelers who need support with:
- Flight status and information
- Booking modifications and cancellations
- Check-in assistance
- Baggage issues
- Compensation claims
- General travel questions

---

## Core Value Proposition

### For Travel Companies

| Problem | Our Solution |
|---------|--------------|
| **High support costs** | AI handles 50%+ of inquiries, reducing human agent needs |
| **Slow response times** | Sub-20 second first response vs industry average of 351 seconds |
| **Inconsistent quality** | AI provides consistent, accurate responses every time |
| **Scaling challenges** | AI scales instantly during disruptions (weather, cancellations) |
| **Reactive support** | Proactive notifications before customers even know about issues |

### For Travelers

| Problem | Our Solution |
|---------|--------------|
| **Long hold times** | Immediate AI response, no waiting |
| **Repeating information** | Memory across sessions - system knows your preferences |
| **Channel switching** | Consistent experience across voice, chat, email |
| **Frustrating bots** | Natural conversation, knows when to bring in humans |

---

## Product Principles

### 1. AI-First, Human-Backed

The AI should handle everything it's capable of handling well. Humans are reserved for:
- Situations requiring genuine empathy (death in family, medical emergencies)
- Complex multi-booking scenarios
- Legal/compliance issues
- Cases where AI has failed multiple times

**Target**: 50%+ AI resolution rate (Humoniq claims 43%)

### 2. Proactive, Not Just Reactive

Don't wait for customers to discover problems. The system should:
- Monitor all booked flights for status changes
- Alert customers about delays before they find out themselves
- Offer rebooking options proactively during disruptions
- Send check-in reminders
- Notify about gate changes

### 3. Persona-Based Agent Routing

Different situations need different conversation approaches:

| Situation | Agent | Persona |
|-----------|-------|---------|
| Standard inquiries | Main Support | Professional, efficient |
| Frustrated customer | Complaints | Empathetic, patient |
| Premium customer | VIP Concierge | Sophisticated, personal |

Switch agents based on **persona needs**, not just capabilities. All agents have access to the same tools.

### 4. Natural Understanding

No rigid intent classification. The LLM naturally understands:
- What the customer needs
- Relevant entities (flight numbers, dates, names)
- Emotional state
- When to escalate

### 5. Enterprise-Ready

Built for real business use:
- Multi-tenant: Each customer has isolated data and configuration
- Auditable: Full conversation logs and decision tracking
- Secure: No customer data exposure, proper authentication
- Scalable: Handle thousands of concurrent conversations

---

## Key Differentiators

### vs Humoniq (Reference Company)

| Area | Humoniq | Our Approach |
|------|---------|--------------|
| Agent Architecture | Multiple specialized agents | 3 persona-based agents + shared tools |
| Intent Classification | Likely structured taxonomy | Natural LLM understanding |
| Memory | Unknown | Cross-session with Mem0 |
| Proactive | Not emphasized | Core feature - flight monitoring |

### vs Browser Agents (Operator, etc.)

| Factor | Browser Agents | Our Platform |
|--------|----------------|--------------|
| Speed | 10-20 sec/action | Sub-second |
| Voice | Not real-time capable | Full voice support via VAPI |
| Backend access | Web interfaces only | Direct API/system integration |
| Enterprise features | Consumer-focused | Multi-tenant, compliant |

### vs Traditional BPOs

| Factor | Traditional BPO | Our Platform |
|--------|-----------------|--------------|
| Response time | Minutes | Seconds |
| Availability | Business hours | 24/7 |
| Consistency | Varies by agent | Consistent AI |
| Scaling | Weeks to hire/train | Instant |

---

## Success Metrics

### Operational Metrics

| Metric | Industry Avg | Target | Humoniq Claims |
|--------|--------------|--------|----------------|
| First Response Time | 351 sec | < 20 sec | 17 sec |
| Messages Per Incident | 23 | < 6 | 5 |
| AI Resolution Rate | 0% | > 50% | 43% |
| Human Handling Rate | 100% | < 50% | 57% |

### Business Metrics

| Metric | Target |
|--------|--------|
| NPS Score | > 70 (industry avg: 33) |
| Customer Satisfaction | > 4.0/5 |
| Cost per Contact | 60% reduction vs pure human |
| Humans per 1K Requests | < 6 (industry: 15) |

---

## Scope Boundaries

### In Scope (MVP)

- Voice support (VAPI with squads)
- Chat widget (embeddable)
- Email processing
- SMS notifications
- Flight status (real APIs)
- Mock booking system (search, modify, cancel)
- Knowledge base (RAG)
- Long-term memory (Mem0)
- Multi-tenant admin dashboard
- Basic analytics

### Out of Scope (MVP)

- Actual payment processing
- Real GDS/NDC integration (mock instead)
- Mobile apps
- Social media channels
- Advanced fraud detection
- Real human agent workforce management

---

## User Journeys

### Journey 1: Flight Status Check (Happy Path)

1. Customer calls/chats: "Is my flight AA123 tomorrow on time?"
2. AI extracts: flight=AA123, date=tomorrow
3. AI calls AeroAPI, gets status
4. AI responds with status, offers to set up alerts
5. Resolution in under 30 seconds

### Journey 2: Frustrated Customer with Delay

1. Customer calls: "This is ridiculous! My flight was delayed 4 hours!"
2. AI detects high frustration
3. AI transfers to Complaints Agent (different voice/persona)
4. Complaints Agent: "I'm so sorry for this frustration. Let me look into this..."
5. Checks EU261 eligibility
6. Offers appropriate compensation
7. If customer accepts: processes compensation
8. If customer escalates: creates ticket for human with full context

### Journey 3: Proactive Notification

1. System detects flight delay (monitoring job)
2. System finds all passengers on that flight
3. For each passenger:
   - Sends SMS: "Your flight AA123 is delayed 2 hours..."
   - Optionally initiates outbound call if major disruption
   - Offers rebooking options

### Journey 4: Complex Modification

1. Customer: "I need to change my flight to next Thursday and also add my wife"
2. AI: "I can help with that. Let me look up your booking first. What's your booking reference?"
3. Customer provides PNR
4. AI looks up booking, searches availability for new date
5. AI: "I found availability. Adding a passenger will cost $X and the date change fee is $Y. Would you like to proceed?"
6. Customer confirms
7. AI processes modification, sends confirmation email
