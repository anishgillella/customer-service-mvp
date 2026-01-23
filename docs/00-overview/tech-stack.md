# Tech Stack

## Overview

The technology choices prioritize:
- Developer productivity
- Real-time capabilities
- AI/LLM integration
- Scalability
- Modern tooling

---

## Backend

### Core Framework

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **Python 3.12** | Primary language | Best AI/ML ecosystem, fast development |
| **FastAPI** | Web framework | Async support, automatic OpenAPI docs, type hints |
| **Pydantic** | Data validation | Strong typing, serialization |
| **Uvicorn** | ASGI server | High performance async server |

### Database

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **PostgreSQL** | Primary database | Robust, feature-rich, pgvector support |
| **pgvector** | Vector storage | RAG embeddings, semantic search |
| **Redis** | Cache & sessions | Fast, pub/sub for real-time |
| **SQLAlchemy** | ORM | Mature, async support |
| **Alembic** | Migrations | Database schema management |

### Background Processing

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **Celery** | Task queue | Distributed task processing |
| **Redis** | Message broker | Already using for cache |
| **Celery Beat** | Scheduling | Periodic tasks (flight monitoring) |

### Real-time

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **WebSockets** | Chat real-time | FastAPI native support |
| **Redis Pub/Sub** | Event distribution | Cross-instance communication |

---

## Frontend

### Core Framework

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **Next.js 14** | React framework | App Router, server components, great DX |
| **React 18** | UI library | Industry standard, component model |
| **TypeScript** | Type safety | Catch errors early, better tooling |

### Styling & UI

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **TailwindCSS** | Utility CSS | Fast development, consistent design |
| **shadcn/ui** | Component library | Beautiful, accessible, customizable |
| **Radix UI** | Primitives | Accessible component primitives |
| **Framer Motion** | Animations | Smooth UI transitions |

### State & Data

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **Zustand** | State management | Simple, minimal boilerplate |
| **TanStack Query** | Data fetching | Caching, background updates |
| **SWR** | Alternative fetching | Stale-while-revalidate pattern |

### Visualization

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **Recharts** | Charts | React-based, customizable |
| **React Flow** | Diagrams | If needed for conversation flows |

---

## AI & LLM

### LLM Gateway

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **OpenRouter** | LLM access | Multiple model providers, single API |

### Models Used (via OpenRouter)

| Use Case | Model | Rationale |
|----------|-------|-----------|
| Agent reasoning | google/gemini-3-flash-preview | Fast inference, strong tool use, cost-effective |
| Response generation | google/gemini-3-flash-preview | Natural, empathetic responses |
| Quick classification | google/gemini-2.5-flash | Ultra-fast, very cost-effective |
| Sentiment analysis | google/gemini-2.5-flash | Good accuracy, low latency |
| Embeddings | openai/text-embedding-3-small | Good quality, low cost |

### Memory

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **Mem0** | Long-term memory | Cross-session personalization |

### Voice

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **VAPI** | Voice AI platform | Squads, real-time, Deepgram+ElevenLabs |
| **Deepgram** | Speech-to-text | Fast, accurate (via VAPI) |
| **ElevenLabs** | Text-to-speech | Natural voices (via VAPI) |

### Observability & Telemetry

| Technology | Purpose | Rationale |
|------------|---------|-----------|
| **Langfuse** | LLM observability | Open source, cost tracking, prompt management |

**Why Langfuse over alternatives:**
- Open source with self-hosting option (data privacy)
- Excellent cost tracking per conversation/agent/model
- Prompt management and versioning
- Built-in evaluations for quality monitoring
- Works seamlessly with OpenRouter
- Generous free tier for development

---

## Communication Channels (Development Stack)

For development and testing, we use a zero-cost stack. For production, consider paid tiers.

### Channel Technologies

| Channel | Technology | Cost | Purpose |
|---------|------------|------|---------|
| **Voice** | VAPI | Free tier ($10 credits) | Inbound/outbound calls with AI |
| **Chat** | Custom WebSocket Widget | $0 | Real-time web chat |
| **Email** | Gmail API | $0 | Async support, confirmations |
| **SMS** | Twilio | Free trial ($15 credits) | Alerts, notifications |

### Why This Stack?

**Voice - VAPI:**
- Squads feature enables seamless agent handoffs
- Built-in Deepgram (STT) + ElevenLabs (TTS)
- $10 free credits sufficient for development
- Production: ~$0.05-0.10 per minute

**Chat - Custom Widget:**
- Full control over UI/UX
- WebSocket for real-time
- No third-party dependencies
- Production: Same (self-hosted)

**Email - Gmail API:**
- Free for development with personal account
- OAuth-based authentication
- Good for testing flows
- Production: Consider Resend or SendGrid ($20-50/mo)

**SMS - Twilio:**
- Industry standard, reliable
- $15.50 free trial credits
- Easy webhook integration
- Production: ~$0.0079/SMS

---

## External Integrations

### Flight Data

| Service | Purpose | Status |
|---------|---------|--------|
| **OpenFlights** | Static reference data (airports, airlines, routes) | ✅ Free public dataset |
| **Mock Generator** | Bookings, customers, flights for demos | ✅ Faker-based |
| **AeroAPI (FlightAware)** | Real-time flight status | Optional (production) |
| **AviationStack** | Flight schedules, airport data | Optional (production) |

### Notifications

| Service | Purpose | Rationale |
|---------|---------|-----------|
| **Twilio** | SMS | Industry standard |
| **SendGrid** or **AWS SES** | Email | Reliable delivery |

---

## Development Tools

### Code Quality

| Tool | Purpose |
|------|---------|
| **Ruff** | Python linting (fast) |
| **Black** | Python formatting |
| **mypy** | Python type checking |
| **ESLint** | JavaScript/TypeScript linting |
| **Prettier** | JavaScript/TypeScript formatting |

### Testing

| Tool | Purpose |
|------|---------|
| **pytest** | Python testing |
| **pytest-asyncio** | Async test support |
| **Jest** | JavaScript testing |
| **Playwright** | E2E testing |

### Development

| Tool | Purpose |
|------|---------|
| **Docker** | Containerization |
| **Docker Compose** | Local development |
| **Poetry** | Python dependency management |
| **pnpm** | JavaScript package management |

---

## Infrastructure (Local Development)

For local development, everything runs in Docker:

| Service | Container |
|---------|-----------|
| PostgreSQL | postgres:16 |
| Redis | redis:7-alpine |
| Backend API | Custom Python image |
| Frontend | Node.js 20 |
| Celery Worker | Same as backend |
| Celery Beat | Same as backend |

---

## Why These Choices?

### Python + FastAPI vs Node.js

- Better AI/ML library ecosystem (LangChain, transformers, etc.)
- Type hints with Pydantic provide similar safety to TypeScript
- FastAPI's async support handles real-time well
- Easier integration with Python-first AI tools

### Next.js 14 vs Other Frameworks

- App Router provides excellent developer experience
- Server components reduce client bundle size
- Built-in API routes if needed
- Great TypeScript support
- Easy deployment options

### PostgreSQL vs Other Databases

- pgvector extension for RAG embeddings (no separate vector DB needed)
- Robust, battle-tested
- Excellent tooling
- JSON support for flexible schemas
- Row-level security for multi-tenancy

### OpenRouter vs Direct API Access

- Single API for multiple LLM providers
- Easy model switching
- Usage tracking
- Fallback between providers
- Cost optimization

### VAPI vs Building Voice Ourselves

- Squads feature for agent handoffs
- Built-in Deepgram + ElevenLabs integration
- Handles real-time audio streaming
- Focus on AI logic, not voice infrastructure

### Mem0 vs Building Memory Ourselves

- Purpose-built for LLM memory
- Handles storage and retrieval
- Graph-based relationships
- Production-ready

---

## Future Considerations

### If Scaling Beyond MVP

| Current | Future Option |
|---------|---------------|
| PostgreSQL | Add read replicas |
| Redis | Redis Cluster |
| Single region | Multi-region |
| Celery | Consider Temporal for complex workflows |

### If Adding Features

| Feature | Technology to Add |
|---------|-------------------|
| Real GDS integration | Amadeus API, Sabre API |
| Payment processing | Stripe |
| Advanced analytics | ClickHouse or TimescaleDB |
| Mobile apps | React Native |
