# Database Schema

## Overview

PostgreSQL database with the following characteristics:
- Multi-tenant with tenant_id on all tables
- Soft deletes where appropriate
- Audit timestamps (created_at, updated_at)
- pgvector extension for embeddings

---

## Entity Relationship Diagram

```
┌─────────────────┐       ┌─────────────────┐
│     tenants     │       │      users      │
│─────────────────│       │─────────────────│
│ id (PK)         │◄──────│ tenant_id (FK)  │
│ name            │       │ id (PK)         │
│ type            │       │ email           │
│ config (JSONB)  │       │ password_hash   │
│ ...             │       │ role            │
└────────┬────────┘       └─────────────────┘
         │
         │
         ▼
┌─────────────────┐       ┌─────────────────┐
│    bookings     │       │   passengers    │
│─────────────────│       │─────────────────│
│ tenant_id (FK)  │◄──────│ booking_id (FK) │
│ id (PK)         │       │ id (PK)         │
│ pnr             │       │ first_name      │
│ status          │       │ last_name       │
│ contact_email   │       │ ...             │
│ ...             │       └─────────────────┘
└────────┬────────┘
         │
         │
         ▼
┌─────────────────┐       ┌─────────────────┐
│ flight_segments │       │    flights      │
│─────────────────│       │─────────────────│
│ booking_id (FK) │       │ id (PK)         │
│ flight_id (FK)  │──────►│ flight_number   │
│ cabin_class     │       │ origin          │
│ ...             │       │ destination     │
└─────────────────┘       │ departure_time  │
                          │ ...             │
                          └─────────────────┘

┌─────────────────┐       ┌─────────────────┐
│  conversations  │       │    messages     │
│─────────────────│       │─────────────────│
│ tenant_id (FK)  │◄──────│ conversation_id │
│ id (PK)         │       │ id (PK)         │
│ customer_id     │       │ role            │
│ channel         │       │ content         │
│ status          │       │ ...             │
│ ...             │       └─────────────────┘
└────────┬────────┘
         │
         ▼
┌─────────────────┐       ┌─────────────────┐
│    tickets      │       │ knowledge_docs  │
│─────────────────│       │─────────────────│
│ tenant_id (FK)  │       │ tenant_id (FK)  │
│ conversation_id │       │ id (PK)         │
│ id (PK)         │       │ title           │
│ status          │       │ content         │
│ priority        │       │ embedding       │
│ ...             │       │ ...             │
└─────────────────┘       └─────────────────┘
```

---

## Tables

### tenants

Stores travel company (customer) information.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| name | VARCHAR(255) | NOT NULL | Company name |
| slug | VARCHAR(100) | UNIQUE, NOT NULL | URL-friendly identifier |
| type | VARCHAR(50) | NOT NULL | 'airline', 'ota', 'tmc' |
| config | JSONB | NOT NULL, DEFAULT '{}' | Configuration (branding, settings) |
| created_at | TIMESTAMP | NOT NULL | Creation time |
| updated_at | TIMESTAMP | NOT NULL | Last update time |
| deleted_at | TIMESTAMP | NULL | Soft delete |

Config JSONB structure:
- branding: { logo, primaryColor, secondaryColor }
- voice: { welcomeMessage, voiceId, persona }
- channels: { voice: {}, chat: {}, email: {}, sms: {} }
- escalation: { frustrationThreshold, maxAttempts }
- policies: { refundAuto: {}, compensationAuto: {} }

---

### users

Admin users who access the dashboard.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| tenant_id | UUID | FK → tenants | Owning tenant |
| email | VARCHAR(255) | UNIQUE, NOT NULL | Login email |
| password_hash | VARCHAR(255) | NOT NULL | Hashed password |
| name | VARCHAR(255) | NOT NULL | Display name |
| role | VARCHAR(50) | NOT NULL | 'admin', 'agent', 'viewer' |
| created_at | TIMESTAMP | NOT NULL | Creation time |
| updated_at | TIMESTAMP | NOT NULL | Last update time |
| last_login_at | TIMESTAMP | NULL | Last login |

---

### customers

End customers who interact with support.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| tenant_id | UUID | FK → tenants | Owning tenant |
| email | VARCHAR(255) | NULL | Customer email |
| phone | VARCHAR(50) | NULL | Customer phone |
| first_name | VARCHAR(255) | NULL | First name |
| last_name | VARCHAR(255) | NULL | Last name |
| loyalty_id | VARCHAR(100) | NULL | Loyalty program ID |
| loyalty_tier | VARCHAR(50) | NULL | 'standard', 'silver', 'gold', 'platinum' |
| preferences | JSONB | DEFAULT '{}' | Stored preferences |
| created_at | TIMESTAMP | NOT NULL | First seen |
| updated_at | TIMESTAMP | NOT NULL | Last update |

Unique constraint: (tenant_id, email) or (tenant_id, phone)

---

### bookings

Flight bookings (mock data for demo).

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| tenant_id | UUID | FK → tenants | Owning tenant |
| pnr | VARCHAR(10) | NOT NULL | Booking reference (6-char) |
| status | VARCHAR(50) | NOT NULL | 'confirmed', 'cancelled', 'completed' |
| contact_email | VARCHAR(255) | NOT NULL | Primary contact email |
| contact_phone | VARCHAR(50) | NULL | Contact phone |
| total_price | DECIMAL(10,2) | NOT NULL | Total booking price |
| currency | VARCHAR(3) | NOT NULL | Currency code (USD, EUR) |
| created_at | TIMESTAMP | NOT NULL | Booking time |
| updated_at | TIMESTAMP | NOT NULL | Last modification |
| cancelled_at | TIMESTAMP | NULL | Cancellation time |

Unique constraint: (tenant_id, pnr)

---

### passengers

Passengers on bookings.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| booking_id | UUID | FK → bookings | Parent booking |
| first_name | VARCHAR(255) | NOT NULL | First name |
| last_name | VARCHAR(255) | NOT NULL | Last name |
| date_of_birth | DATE | NULL | DOB |
| passenger_type | VARCHAR(20) | NOT NULL | 'adult', 'child', 'infant' |
| seat_preference | VARCHAR(20) | NULL | 'window', 'aisle', 'middle' |
| meal_preference | VARCHAR(50) | NULL | Special meal code |

---

### flights

Flight schedule information.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| flight_number | VARCHAR(10) | NOT NULL | e.g., 'AA123' |
| airline_code | VARCHAR(3) | NOT NULL | e.g., 'AA' |
| origin | VARCHAR(3) | NOT NULL | Origin airport code |
| destination | VARCHAR(3) | NOT NULL | Destination airport code |
| scheduled_departure | TIMESTAMP | NOT NULL | Scheduled departure |
| scheduled_arrival | TIMESTAMP | NOT NULL | Scheduled arrival |
| aircraft_type | VARCHAR(20) | NULL | e.g., 'A320', 'B737' |
| status | VARCHAR(50) | NULL | 'scheduled', 'delayed', 'cancelled' |
| actual_departure | TIMESTAMP | NULL | Actual departure (if departed) |
| actual_arrival | TIMESTAMP | NULL | Actual arrival (if arrived) |
| delay_minutes | INTEGER | NULL | Delay in minutes |
| gate | VARCHAR(10) | NULL | Departure gate |

Index: (flight_number, scheduled_departure)

---

### flight_segments

Links bookings to flights with booking-specific info.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| booking_id | UUID | FK → bookings | Parent booking |
| flight_id | UUID | FK → flights | Flight reference |
| segment_order | INTEGER | NOT NULL | Order in itinerary (1, 2, ...) |
| cabin_class | VARCHAR(20) | NOT NULL | 'economy', 'business', 'first' |
| fare_basis | VARCHAR(20) | NULL | Fare code |

---

### seat_assignments

Seat assignments for passengers.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| booking_id | UUID | FK → bookings | Parent booking |
| passenger_id | UUID | FK → passengers | Passenger |
| flight_segment_id | UUID | FK → flight_segments | Flight segment |
| seat_number | VARCHAR(5) | NOT NULL | e.g., '14A' |
| seat_price | DECIMAL(10,2) | DEFAULT 0 | Extra seat cost |

Unique: (flight_segment_id, seat_number)

---

### conversations

Customer support conversations.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| tenant_id | UUID | FK → tenants | Owning tenant |
| customer_id | UUID | FK → customers, NULL | Identified customer |
| channel | VARCHAR(20) | NOT NULL | 'voice', 'chat', 'email', 'sms' |
| status | VARCHAR(20) | NOT NULL | 'active', 'resolved', 'escalated' |
| current_agent | VARCHAR(50) | NULL | 'main', 'complaints', 'vip' |
| booking_id | UUID | FK → bookings, NULL | Related booking |
| started_at | TIMESTAMP | NOT NULL | Conversation start |
| ended_at | TIMESTAMP | NULL | Conversation end |
| resolved_by | VARCHAR(20) | NULL | 'ai', 'human' |
| satisfaction_score | INTEGER | NULL | 1-5 rating |
| metadata | JSONB | DEFAULT '{}' | Channel-specific data |

---

### messages

Individual messages in conversations.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| conversation_id | UUID | FK → conversations | Parent conversation |
| role | VARCHAR(20) | NOT NULL | 'customer', 'agent', 'system' |
| agent_type | VARCHAR(50) | NULL | Which AI agent responded |
| content | TEXT | NOT NULL | Message content |
| channel | VARCHAR(20) | NOT NULL | Channel used |
| sentiment_score | FLOAT | NULL | -1 to 1 sentiment |
| tools_called | JSONB | NULL | Tools invoked |
| created_at | TIMESTAMP | NOT NULL | Message time |

---

### tickets

Escalation tickets for human review.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| tenant_id | UUID | FK → tenants | Owning tenant |
| conversation_id | UUID | FK → conversations | Source conversation |
| status | VARCHAR(20) | NOT NULL | 'open', 'in_progress', 'resolved' |
| priority | VARCHAR(20) | NOT NULL | 'low', 'medium', 'high', 'urgent' |
| reason | VARCHAR(255) | NOT NULL | Escalation reason |
| summary | TEXT | NULL | AI-generated summary |
| assigned_to | UUID | FK → users, NULL | Assigned agent |
| created_at | TIMESTAMP | NOT NULL | Creation time |
| resolved_at | TIMESTAMP | NULL | Resolution time |
| resolution_notes | TEXT | NULL | How it was resolved |

---

### knowledge_documents

Knowledge base for RAG.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| tenant_id | UUID | FK → tenants | Owning tenant |
| title | VARCHAR(255) | NOT NULL | Document title |
| category | VARCHAR(100) | NOT NULL | 'policy', 'faq', 'procedure' |
| content | TEXT | NOT NULL | Document content |
| embedding | VECTOR(1536) | NULL | OpenAI embedding |
| metadata | JSONB | DEFAULT '{}' | Additional metadata |
| created_at | TIMESTAMP | NOT NULL | Creation time |
| updated_at | TIMESTAMP | NOT NULL | Last update |
| published | BOOLEAN | DEFAULT true | Is active |

Index: Using pgvector for similarity search

---

### analytics_events

Event tracking for analytics.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK | Unique identifier |
| tenant_id | UUID | FK → tenants | Owning tenant |
| event_type | VARCHAR(100) | NOT NULL | Event type |
| conversation_id | UUID | NULL | Related conversation |
| properties | JSONB | DEFAULT '{}' | Event data |
| created_at | TIMESTAMP | NOT NULL | Event time |

Index: (tenant_id, event_type, created_at)

---

## Indexes

### Primary Indexes

All tables have primary key indexes on `id`.

### Foreign Key Indexes

All foreign key columns should be indexed.

### Query-Specific Indexes

| Table | Index | Columns | Purpose |
|-------|-------|---------|---------|
| bookings | ix_bookings_pnr | (tenant_id, pnr) | PNR lookup |
| conversations | ix_conversations_status | (tenant_id, status, started_at) | Active conversations |
| messages | ix_messages_conversation | (conversation_id, created_at) | Message history |
| tickets | ix_tickets_status | (tenant_id, status, priority) | Open tickets |
| flights | ix_flights_number_date | (flight_number, scheduled_departure) | Flight lookup |

### Vector Index

| Table | Index | Type | Purpose |
|-------|-------|------|---------|
| knowledge_documents | ix_knowledge_embedding | ivfflat | Similarity search |

---

## Multi-Tenancy

All tenant-scoped tables include:
- `tenant_id` column with foreign key to `tenants`
- Index on `tenant_id` (usually part of composite index)
- Application-level enforcement of tenant context

Tables without tenant_id (shared):
- `flights` (shared flight data)
- System configuration tables
