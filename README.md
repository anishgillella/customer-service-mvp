# Humoniq - AI Contact Center for Travel

> AI-powered customer support platform for the travel industry with voice, chat, email, and SMS channels.

---

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 18+
- Poetry (Python package manager)
- PostgreSQL database (Supabase)

### 1. Environment Setup

All configuration is in a single `.env` file in the root folder:

```bash
# Copy the example and fill in your credentials
cp .env.example .env
```

### 2. Start Backend

```bash
cd backend

# Install dependencies
poetry install

# Run database migrations
poetry run alembic upgrade head

# Seed initial data (optional)
poetry run python -m scripts.seed

# Start the server
poetry run uvicorn app.main:app --reload --port 8000
```

**Backend API**: http://localhost:8000
**Swagger Docs**: http://localhost:8000/docs
**ReDoc**: http://localhost:8000/redoc

### 3. Start Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

**Frontend**: http://localhost:3000

### 4. Start ngrok (for webhooks)

For VAPI voice and Twilio SMS webhooks to work, you need a public URL:

```bash
ngrok http 8000
```

Update `WEBHOOK_BASE_URL` in `.env` with the ngrok URL.

---

## Project Structure

```
calgary-v1/
├── .env                    # Shared environment variables
├── README.md               # This file
│
├── backend/                # FastAPI Python backend
│   ├── app/
│   │   ├── api/            # API routes
│   │   ├── agents/         # AI agents (orchestrator, tools)
│   │   ├── channels/       # Voice, SMS, Email handlers
│   │   ├── core/           # Config, database, auth
│   │   ├── integrations/   # VAPI, Twilio, etc.
│   │   ├── models/         # SQLAlchemy models
│   │   └── main.py         # FastAPI app entry
│   ├── scripts/            # Setup scripts
│   ├── tests/              # Test suite
│   └── pyproject.toml      # Python dependencies
│
├── frontend/               # Next.js React frontend
│   ├── app/                # Next.js app router pages
│   ├── components/         # React components
│   ├── lib/                # Utilities, API client, hooks
│   └── package.json        # Node dependencies
│
└── docs/                   # Project documentation
```

---

## Implementation Status

### Phase 1: Foundation ✅ Complete
- [x] FastAPI backend with async SQLAlchemy
- [x] PostgreSQL database with Supabase
- [x] Multi-tenant architecture
- [x] JWT authentication with refresh tokens
- [x] User management (CRUD)
- [x] Next.js frontend with shadcn/ui

### Phase 2: AI Agents ✅ Complete
- [x] Agent orchestrator with conversation state
- [x] Main Support Agent with travel tools
- [x] Complaints Agent for escalations
- [x] VIP Concierge Agent for premium customers
- [x] Frustration detection and agent handoffs
- [x] OpenRouter LLM integration (Gemini models)
- [x] Persistent conversations with history

### Phase 3: Channels (In Progress)
- [x] **Voice (VAPI)** - Backend integration
- [x] **Voice (VAPI)** - Frontend voice call button
- [x] **SMS (Twilio)** - Full integration
- [ ] Chat Widget - Embeddable widget
- [ ] Email Channel - Gmail/IMAP

### Phase 4-9: Planned
- [ ] Booking System (flight search, modifications)
- [ ] Knowledge Base (RAG with pgvector)
- [ ] Proactive Notifications
- [ ] Human Escalation Queue
- [ ] Analytics Dashboard
- [ ] Production Hardening

---

## Channels

### Voice (VAPI)

Browser-based voice calls using VAPI with intelligent agent routing.

**Features:**
- Voice call button in chat UI
- Real-time speech-to-text/text-to-speech
- Agent handoffs via VAPI Squads
- Transcript integration with chat

**Setup:**
```bash
cd backend
poetry run python scripts/setup_vapi_standalone.py
```

### SMS (Twilio)

Two-way SMS messaging for notifications and support.

**Features:**
- Inbound SMS routed to AI agents
- Outbound notifications
- Message segmentation for long texts
- Delivery status tracking

**Setup:**
```bash
cd backend
poetry run python scripts/setup_twilio.py
```

**Test:** Send an SMS to your Twilio number (see `.env`)

---

## Environment Variables

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL connection string |
| `OPENROUTER_API_KEY` | OpenRouter API key for LLM |
| `VAPI_API_KEY` | VAPI private key |
| `NEXT_PUBLIC_VAPI_PUBLIC_KEY` | VAPI public key (frontend) |
| `NEXT_PUBLIC_VAPI_ASSISTANT_ID` | VAPI main assistant ID |
| `TWILIO_ACCOUNT_SID` | Twilio account SID |
| `TWILIO_AUTH_TOKEN` | Twilio auth token |
| `TWILIO_PHONE_NUMBER` | Twilio phone number |
| `WEBHOOK_BASE_URL` | Public URL for webhooks (ngrok) |

---

## API Endpoints

### Authentication
- `POST /api/v1/auth/login` - User login
- `POST /api/v1/auth/refresh` - Refresh token
- `POST /api/v1/auth/logout` - Logout
- `GET /api/v1/auth/me` - Current user

### Conversations
- `POST /api/v1/conversations` - Start conversation
- `POST /api/v1/conversations/{id}/messages` - Send message
- `GET /api/v1/conversations/{id}` - Get state
- `GET /api/v1/conversations/{id}/history` - Get history
- `POST /api/v1/conversations/{id}/end` - End conversation

### Channel Webhooks
- `POST /api/v1/vapi/webhook` - VAPI voice webhooks
- `POST /api/v1/twilio/webhook` - Twilio SMS webhooks
- `POST /api/v1/twilio/status` - SMS delivery status

### Admin
- `GET /api/v1/tenants` - List tenants
- `GET /api/v1/users` - List users

---

## Development

### Running Tests

```bash
# Backend tests
cd backend
poetry run pytest -v

# Frontend type check
cd frontend
npm run build
```

### Code Style

```bash
# Backend formatting
cd backend
poetry run black .
poetry run ruff check .

# Frontend linting
cd frontend
npm run lint
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     CHANNEL LAYER                            │
│   Voice (VAPI)  │  Chat  │  Email  │  SMS (Twilio)         │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                 UNIFIED MESSAGE ROUTER                       │
│   Normalizes all channels → Routes to AI → Sends response   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    AI ORCHESTRATOR                           │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Main Support │  │  Complaints  │  │VIP Concierge │      │
│  │    Agent     │  │    Agent     │  │    Agent     │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
│                                                              │
│  Frustration Detection → Agent Handoffs → Human Escalation  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      TOOLS LAYER                             │
│   Flight Status │ Bookings │ Knowledge Base │ Notifications │
└─────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | Python 3.12, FastAPI, SQLAlchemy |
| Frontend | Next.js 14, React, TailwindCSS, shadcn/ui |
| Database | PostgreSQL (Supabase) |
| LLM | OpenRouter (Gemini models) |
| Voice | VAPI |
| SMS | Twilio |
| Auth | JWT with refresh tokens |

---

## Demo Credentials

**Admin User:**
- Email: `admin@demo.com`
- Password: `Demo123!`

---

## License

Private - All rights reserved.
