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
| Main agent reasoning | Claude 3.5 Sonnet | Best reasoning, tool use |
| Response generation | Claude 3.5 Sonnet | Natural, empathetic |
| Quick classification | GPT-4o-mini | Fast, cost-effective |
| Embeddings | text-embedding-3-small | Good quality, low cost |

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

---

## External Integrations

### Flight Data

| Service | Purpose | API Key Status |
|---------|---------|----------------|
| **AeroAPI (FlightAware)** | Real-time flight status | Available |
| **AviationStack** | Flight schedules, airport data | Available |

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
