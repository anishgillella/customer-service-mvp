# Project Structure

## Overview

The project is organized as a monorepo with separate backend and frontend directories.

---

## Directory Structure

```
humoniq/
├── backend/                    # Python FastAPI backend
│   ├── app/
│   │   ├── api/               # API endpoints
│   │   │   ├── routes/        # Route handlers
│   │   │   └── deps.py        # Dependencies (auth, db)
│   │   │
│   │   ├── core/              # Core configuration
│   │   │   ├── config.py      # Settings
│   │   │   └── security.py    # Auth helpers
│   │   │
│   │   ├── models/            # SQLAlchemy models
│   │   │   ├── tenant.py
│   │   │   ├── booking.py
│   │   │   ├── conversation.py
│   │   │   └── ...
│   │   │
│   │   ├── schemas/           # Pydantic schemas
│   │   │   ├── tenant.py
│   │   │   ├── booking.py
│   │   │   └── ...
│   │   │
│   │   ├── services/          # Business logic
│   │   │   ├── booking.py
│   │   │   ├── flight.py
│   │   │   └── ...
│   │   │
│   │   ├── agents/            # AI agents
│   │   │   ├── main_support.py
│   │   │   ├── complaints.py
│   │   │   ├── vip.py
│   │   │   └── tools/         # Agent tools
│   │   │       ├── flight.py
│   │   │       ├── booking.py
│   │   │       └── ...
│   │   │
│   │   ├── channels/          # Channel handlers
│   │   │   ├── voice.py       # VAPI webhooks
│   │   │   ├── chat.py        # WebSocket
│   │   │   ├── email.py       # Email processing
│   │   │   └── sms.py         # SMS/Twilio
│   │   │
│   │   ├── integrations/      # External services
│   │   │   ├── openrouter.py
│   │   │   ├── vapi.py
│   │   │   ├── aeroapi.py
│   │   │   ├── mem0.py
│   │   │   └── twilio.py
│   │   │
│   │   ├── tasks/             # Celery tasks
│   │   │   ├── flight_monitor.py
│   │   │   └── notifications.py
│   │   │
│   │   └── main.py            # FastAPI app entry
│   │
│   ├── migrations/            # Alembic migrations
│   ├── tests/                 # pytest tests
│   ├── pyproject.toml         # Poetry config
│   └── Dockerfile
│
├── frontend/                   # Next.js frontend
│   ├── app/                   # App router pages
│   │   ├── (admin)/          # Admin dashboard routes
│   │   │   ├── dashboard/
│   │   │   ├── conversations/
│   │   │   ├── knowledge/
│   │   │   ├── settings/
│   │   │   └── layout.tsx
│   │   │
│   │   ├── (auth)/           # Auth routes
│   │   │   ├── login/
│   │   │   └── layout.tsx
│   │   │
│   │   ├── chat/             # Demo chat interface
│   │   └── layout.tsx
│   │
│   ├── components/            # React components
│   │   ├── ui/               # shadcn/ui components
│   │   ├── chat/             # Chat-specific
│   │   ├── dashboard/        # Dashboard-specific
│   │   └── shared/           # Shared components
│   │
│   ├── lib/                   # Utilities
│   │   ├── api.ts            # API client
│   │   ├── utils.ts
│   │   └── hooks/            # Custom hooks
│   │
│   ├── public/               # Static files
│   ├── package.json
│   └── Dockerfile
│
├── widget/                     # Embeddable chat widget
│   ├── src/
│   │   ├── Widget.tsx
│   │   └── index.ts
│   ├── package.json
│   └── build config
│
├── knowledge/                  # Knowledge base content
│   ├── policies/              # Policy documents
│   └── faqs/                  # FAQ documents
│
├── docker-compose.yml          # Local development
├── .env.example               # Environment template
└── docs/                      # This documentation
```

---

## Backend Organization

### API Layer (`app/api/`)

Routes organized by domain:

| File | Endpoints |
|------|-----------|
| `routes/tenants.py` | Tenant CRUD, configuration |
| `routes/bookings.py` | Booking operations |
| `routes/conversations.py` | Conversation history |
| `routes/webhooks.py` | VAPI, Twilio webhooks |
| `routes/admin.py` | Admin dashboard APIs |
| `routes/auth.py` | Authentication |

### Models Layer (`app/models/`)

SQLAlchemy models for database tables:

| Model | Purpose |
|-------|---------|
| `Tenant` | Travel company configuration |
| `User` | Admin users |
| `Booking` | Flight bookings (mock) |
| `Passenger` | Passenger details |
| `Flight` | Flight information |
| `Conversation` | Conversation sessions |
| `Message` | Individual messages |
| `Ticket` | Escalation tickets |
| `KnowledgeDocument` | Knowledge base items |

### Services Layer (`app/services/`)

Business logic separated from API handlers:

| Service | Responsibility |
|---------|---------------|
| `BookingService` | Booking CRUD, modifications |
| `FlightService` | Flight status, search |
| `ConversationService` | Conversation management |
| `KnowledgeService` | RAG search |
| `NotificationService` | Email, SMS sending |

### Agents Layer (`app/agents/`)

AI agent definitions and tools:

| Agent | File |
|-------|------|
| Main Support | `main_support.py` |
| Complaints | `complaints.py` |
| VIP Concierge | `vip.py` |

Tools organized by domain:
- `tools/flight.py` - Flight status, search
- `tools/booking.py` - Booking operations
- `tools/knowledge.py` - RAG search
- `tools/notification.py` - Send notifications
- `tools/escalation.py` - Create tickets

### Channels Layer (`app/channels/`)

Channel-specific handling:

| Channel | Responsibilities |
|---------|-----------------|
| `voice.py` | VAPI webhook handling, response formatting |
| `chat.py` | WebSocket connections, message routing |
| `email.py` | IMAP polling, email parsing, responses |
| `sms.py` | Twilio webhook, SMS formatting |

---

## Frontend Organization

### App Router Structure

```
app/
├── (admin)/                   # Admin routes (requires auth)
│   ├── layout.tsx            # Admin layout with sidebar
│   ├── dashboard/
│   │   └── page.tsx          # Main dashboard
│   ├── conversations/
│   │   ├── page.tsx          # Conversation list
│   │   └── [id]/page.tsx     # Conversation detail
│   ├── knowledge/
│   │   └── page.tsx          # Knowledge base management
│   └── settings/
│       └── page.tsx          # Tenant settings
│
├── (auth)/                    # Auth routes (public)
│   ├── layout.tsx
│   └── login/page.tsx
│
├── chat/                      # Demo chat (public)
│   └── page.tsx
│
└── api/                       # API routes (if needed)
```

### Component Organization

```
components/
├── ui/                        # shadcn/ui base components
│   ├── button.tsx
│   ├── input.tsx
│   ├── dialog.tsx
│   └── ...
│
├── chat/                      # Chat-specific
│   ├── ChatWindow.tsx
│   ├── MessageBubble.tsx
│   ├── ChatInput.tsx
│   └── TypingIndicator.tsx
│
├── dashboard/                 # Dashboard-specific
│   ├── MetricCard.tsx
│   ├── ConversationList.tsx
│   ├── AnalyticsChart.tsx
│   └── Sidebar.tsx
│
└── shared/                    # Shared across app
    ├── Header.tsx
    ├── Loading.tsx
    └── ErrorBoundary.tsx
```

---

## Widget Structure

The embeddable chat widget is a separate build:

```
widget/
├── src/
│   ├── Widget.tsx            # Main widget component
│   ├── ChatContainer.tsx     # Chat UI
│   ├── api.ts               # WebSocket connection
│   └── index.ts             # Entry point, mount function
│
├── package.json
├── tsconfig.json
└── vite.config.ts            # Build config for UMD bundle
```

Output: Single JavaScript file that can be embedded with a script tag.

---

## Configuration Files

### Backend (`backend/`)

| File | Purpose |
|------|---------|
| `pyproject.toml` | Poetry dependencies, scripts |
| `alembic.ini` | Migration config |
| `.env` | Environment variables (not in git) |
| `Dockerfile` | Production container |

### Frontend (`frontend/`)

| File | Purpose |
|------|---------|
| `package.json` | Dependencies, scripts |
| `next.config.js` | Next.js configuration |
| `tailwind.config.js` | Tailwind customization |
| `tsconfig.json` | TypeScript config |
| `.env.local` | Environment variables (not in git) |

---

## Naming Conventions

### Files

| Type | Convention | Example |
|------|------------|---------|
| Python modules | snake_case | `flight_service.py` |
| Python classes | PascalCase | `FlightService` |
| TypeScript files | PascalCase for components | `ChatWindow.tsx` |
| TypeScript utils | camelCase | `formatDate.ts` |

### Database

| Type | Convention | Example |
|------|------------|---------|
| Tables | plural snake_case | `bookings`, `flight_segments` |
| Columns | snake_case | `created_at`, `tenant_id` |
| Indexes | `ix_table_column` | `ix_bookings_pnr` |
| Foreign keys | `fk_table_column` | `fk_bookings_tenant_id` |

### API

| Type | Convention | Example |
|------|------------|---------|
| Endpoints | plural kebab-case | `/api/v1/bookings` |
| Query params | camelCase | `?tenantId=123` |
| Request body | camelCase | `{ "firstName": "John" }` |
