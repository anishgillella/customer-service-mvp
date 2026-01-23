# System Architecture

## Overview

The system follows a layered architecture with clear separation of concerns:

1. **Channel Layer** - Handles different communication channels
2. **Message Router** - Normalizes and routes messages
3. **AI Layer** - Understanding, routing, and agent execution
4. **Action Layer** - Tools and integrations
5. **Data Layer** - Persistence and state management

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CHANNEL LAYER                                   │
│                                                                              │
│   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐    │
│   │    VOICE    │   │    CHAT     │   │    EMAIL    │   │     SMS     │    │
│   │   (VAPI)    │   │  (Widget)   │   │ (IMAP/SMTP) │   │  (Twilio)   │    │
│   └──────┬──────┘   └──────┬──────┘   └──────┬──────┘   └──────┬──────┘    │
│          │                 │                 │                 │            │
└──────────┼─────────────────┼─────────────────┼─────────────────┼────────────┘
           │                 │                 │                 │
           └─────────────────┴────────┬────────┴─────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          MESSAGE ROUTER                                      │
│                                                                              │
│   • Normalize messages to common format                                     │
│   • Identify tenant from context                                            │
│   • Authenticate/identify customer                                          │
│   • Maintain conversation state                                             │
│   • Route to appropriate processing                                         │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                             AI LAYER                                         │
│                                                                              │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                     UNDERSTANDING                                    │  │
│   │   • Natural language comprehension (no rigid intents)               │  │
│   │   • Entity extraction (flights, dates, PNRs, names)                 │  │
│   │   • Sentiment analysis (frustration, urgency)                       │  │
│   │   • Language detection                                              │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                      │                                       │
│                                      ▼                                       │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                     AGENT ROUTING                                    │  │
│   │   • VIP customer? → VIP Concierge Agent                             │  │
│   │   • High frustration? → Complaints Agent                            │  │
│   │   • Default → Main Support Agent                                    │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                      │                                       │
│                                      ▼                                       │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                     AGENT EXECUTION                                  │  │
│   │                                                                      │  │
│   │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │  │
│   │   │    MAIN     │  │ COMPLAINTS  │  │     VIP     │                │  │
│   │   │   SUPPORT   │  │   AGENT     │  │  CONCIERGE  │                │  │
│   │   │    AGENT    │  │             │  │    AGENT    │                │  │
│   │   └─────────────┘  └─────────────┘  └─────────────┘                │  │
│   │                                                                      │  │
│   │   Each agent: LLM + System Prompt + Available Tools                 │  │
│   │   Handoffs via VAPI Squads (voice) or internal routing (chat)       │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           ACTION LAYER (Tools)                               │
│                                                                              │
│   ┌───────────────┐  ┌───────────────┐  ┌───────────────┐                  │
│   │  FLIGHT APIs  │  │    BOOKING    │  │   KNOWLEDGE   │                  │
│   │               │  │    SYSTEM     │  │     BASE      │                  │
│   │ • AeroAPI     │  │ • Search      │  │ • Policies    │                  │
│   │ • AviationStk │  │ • CRUD        │  │ • FAQs        │                  │
│   │ • Real-time   │  │ • Seat maps   │  │ • RAG search  │                  │
│   └───────────────┘  └───────────────┘  └───────────────┘                  │
│                                                                              │
│   ┌───────────────┐  ┌───────────────┐  ┌───────────────┐                  │
│   │    MEMORY     │  │ NOTIFICATIONS │  │    TICKETS    │                  │
│   │    (Mem0)     │  │               │  │               │                  │
│   │ • Preferences │  │ • Email       │  │ • Create      │                  │
│   │ • History     │  │ • SMS         │  │ • Escalate    │                  │
│   └───────────────┘  └───────────────┘  └───────────────┘                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            DATA LAYER                                        │
│                                                                              │
│   ┌───────────────┐  ┌───────────────┐  ┌───────────────┐                  │
│   │  PostgreSQL   │  │     Redis     │  │   pgvector    │                  │
│   │               │  │               │  │               │                  │
│   │ • Tenants     │  │ • Sessions    │  │ • Knowledge   │                  │
│   │ • Bookings    │  │ • Cache       │  │   embeddings  │                  │
│   │ • Convos      │  │ • Pub/Sub     │  │               │                  │
│   │ • Tickets     │  │               │  │               │                  │
│   └───────────────┘  └───────────────┘  └───────────────┘                  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Component Details

### Channel Layer

Each channel has specific responsibilities:

| Channel | Inbound | Outbound | Real-time | Technology |
|---------|---------|----------|-----------|------------|
| Voice | Customer calls | Proactive calls | Yes | VAPI |
| Chat | Widget messages | - | Yes (WebSocket) | Custom widget |
| Email | Support emails | Confirmations | No | IMAP/SMTP |
| SMS | Reply to alerts | Notifications | No | Twilio |

### Message Router

Responsibilities:
- **Normalization**: Convert channel-specific formats to unified message format
- **Tenant Identification**: Determine which tenant this conversation belongs to
- **Customer Identification**: Match to existing customer or create new
- **Session Management**: Create/resume conversation sessions
- **Routing Decision**: Determine which agent should handle

Unified Message Format:
- Message ID
- Conversation ID
- Tenant ID
- Customer ID (if identified)
- Channel type
- Content (text, structured data)
- Attachments (if any)
- Timestamp
- Metadata (channel-specific)

### AI Layer

**Understanding Component**:
- Uses LLM to understand customer intent naturally
- Extracts entities without rigid patterns
- Analyzes sentiment continuously
- No hardcoded intent classification

**Routing Component**:
- Checks customer tier (VIP detection)
- Checks sentiment (frustration detection)
- Applies tenant-specific routing rules
- Selects appropriate agent

**Agent Execution**:
- Each agent is an LLM with:
  - Specific system prompt (persona)
  - Set of available tools
  - Access to conversation context
  - Ability to handoff to other agents

### Action Layer (Tools)

Tools are functions the AI can call. Each tool has:
- Name and description
- Input parameters
- Output format
- Error handling

Categories:
- **Flight APIs**: Real-time data from AeroAPI/AviationStack
- **Booking System**: Internal mock system for CRUD operations
- **Knowledge Base**: RAG search over policies and FAQs
- **Memory**: Mem0 for customer preferences and history
- **Notifications**: Send emails and SMS
- **Tickets**: Create escalation tickets

### Data Layer

**PostgreSQL** (Primary Database):
- Tenant configuration
- Booking data (mock)
- Conversation logs
- Support tickets
- User accounts
- Analytics events

**Redis** (Cache & Real-time):
- Conversation session state
- Rate limiting
- Pub/Sub for real-time updates
- Temporary data cache

**pgvector** (Vector Store):
- Knowledge base embeddings
- Semantic search for RAG

---

## Data Flow Examples

### Example 1: Voice Call - Flight Status

```
1. Customer calls VAPI phone number
2. VAPI transcribes: "Is my flight AA123 tomorrow on time?"
3. VAPI sends to our webhook
4. Message Router:
   - Identifies tenant from phone number
   - Creates new conversation session
5. AI Layer:
   - Understanding: Needs flight status, flight=AA123, date=tomorrow
   - Routing: No frustration, not VIP → Main Support Agent
6. Main Support Agent:
   - Calls get_flight_status tool
   - Tool queries AeroAPI
   - Returns: Flight delayed 30 minutes
7. Agent generates response
8. Response sent to VAPI
9. VAPI speaks response to customer
```

### Example 2: Chat - Frustrated Customer

```
1. Customer sends via chat widget: "This is ridiculous! 3 hour delay!"
2. WebSocket delivers to backend
3. Message Router:
   - Identifies tenant from widget ID
   - Resumes existing conversation
4. AI Layer:
   - Understanding: Complaint about delay, high frustration (0.85)
   - Routing: Frustration > 0.8 → Transfer to Complaints Agent
5. Complaints Agent:
   - Different persona: empathetic, patient
   - Acknowledges frustration
   - Calls lookup_booking to get context
   - Calls check_eu261_eligibility
   - Offers compensation if eligible
6. Response sent via WebSocket to chat widget
```

### Example 3: Proactive Notification

```
1. Background job runs every 5 minutes
2. Queries AeroAPI for all monitored flights
3. Detects: Flight AA123 now delayed 2 hours (was on-time)
4. Looks up all bookings for this flight
5. For each affected customer:
   - Retrieves notification preferences
   - Sends SMS via Twilio
   - Logs notification in database
6. Optionally: Initiates outbound call for major disruptions
```

---

## Multi-Tenancy Architecture

Each tenant (airline, OTA, etc.) is completely isolated:

```
┌─────────────────────────────────────────────────────────────────┐
│                     PLATFORM (Shared)                            │
│                                                                  │
│   • Infrastructure                                              │
│   • Core AI processing                                          │
│   • Channel integrations                                        │
│   • Common tools                                                │
│                                                                  │
├──────────────────┬──────────────────┬──────────────────────────┤
│   TENANT A       │   TENANT B       │   TENANT C               │
│   (SkyWay Air)   │   (TravelEase)   │   (Corporate TMC)        │
│                  │                  │                          │
│ • Own bookings   │ • Own bookings   │ • Own bookings           │
│ • Own knowledge  │ • Own knowledge  │ • Own knowledge          │
│ • Own branding   │ • Own branding   │ • Own branding           │
│ • Own analytics  │ • Own analytics  │ • Own analytics          │
│ • Own users      │ • Own users      │ • Own users              │
│                  │                  │                          │
└──────────────────┴──────────────────┴──────────────────────────┘
```

Tenant isolation enforced at:
- Database level (tenant_id on all tables)
- API level (tenant context in all requests)
- Storage level (separate knowledge base per tenant)

---

## Scalability Considerations

### Horizontal Scaling

| Component | Scaling Approach |
|-----------|------------------|
| API Server | Multiple instances behind load balancer |
| WebSocket | Sticky sessions or Redis pub/sub for state |
| Background Jobs | Distributed task queue (Celery) |
| Database | Read replicas, connection pooling |

### Performance Targets

| Metric | Target |
|--------|--------|
| Voice latency (end-to-end) | < 500ms |
| Chat response time | < 2 seconds |
| API response time (p95) | < 200ms |
| Concurrent conversations | 1000+ per instance |

---

## Security Architecture

### Authentication Layers

1. **Tenant Admin Users**: Email/password, session-based
2. **Customer Identification**: PNR + Last Name, optional SMS/email verification
3. **API Access**: API keys for integrations

### Data Protection

- All data encrypted at rest
- TLS for all connections
- PII handling per tenant policies
- Audit logging for all actions
- Conversation data retention policies

### Tenant Isolation

- Row-level security in database
- Separate API keys per tenant
- No cross-tenant data access possible
- Tenant-specific encryption keys (optional)
