# Multi-Tenancy

## Overview

The platform is designed as a multi-tenant SaaS where each tenant (airline, OTA, TMC) has completely isolated data and configuration. Tenants share the underlying infrastructure but have no visibility into each other's data.

---

## Tenant Types

| Type | Description | Examples |
|------|-------------|----------|
| **airline** | Commercial airlines | SkyWay Air, Pacific Airlines |
| **ota** | Online Travel Agencies | TravelEase, BookFlight.com |
| **tmc** | Travel Management Companies | Corporate Travel Inc. |
| **airport** | Airport authorities | LAX Operations, JFK Services |

Each type may have slightly different default configurations and available features.

---

## Data Isolation

### Database-Level Isolation

All tenant-scoped tables include a `tenant_id` column that enforces isolation.

| Table | Has tenant_id | Notes |
|-------|---------------|-------|
| tenants | - | Root table |
| users | Yes | Admin users belong to tenant |
| customers | Yes | End customers belong to tenant |
| bookings | Yes | Bookings belong to tenant |
| passengers | No | Linked via booking |
| flights | No | Shared flight data |
| flight_segments | No | Linked via booking |
| conversations | Yes | Conversations belong to tenant |
| messages | No | Linked via conversation |
| tickets | Yes | Escalation tickets belong to tenant |
| knowledge_documents | Yes | Knowledge base per tenant |
| analytics_events | Yes | Analytics per tenant |

### Shared Data

Some data is shared across tenants for efficiency:

| Data | Reason |
|------|--------|
| Flights | Real flight schedules are universal |
| Airports | Reference data |
| Aircraft types | Reference data |

### Isolation Enforcement

| Level | Mechanism |
|-------|-----------|
| Application | Tenant context injected into all queries |
| API | Tenant ID extracted from auth token |
| Database | Composite indexes include tenant_id |
| Cache | Cache keys prefixed with tenant_id |

---

## Tenant Configuration

### Configuration Structure

Each tenant has a `config` JSONB column storing their customization.

#### Branding Configuration

| Field | Type | Description |
|-------|------|-------------|
| logo | URL | Company logo URL |
| primaryColor | Hex color | Primary brand color |
| secondaryColor | Hex color | Secondary brand color |
| favicon | URL | Browser favicon |
| companyName | String | Display name |

#### Voice Configuration

| Field | Type | Description |
|-------|------|-------------|
| welcomeMessage | String | Greeting when customer calls |
| voiceId | String | ElevenLabs voice ID |
| persona | String | Voice persona style |
| language | String | Primary language |
| fallbackLanguages | Array | Supported languages |

#### Channel Configuration

| Channel | Configuration Options |
|---------|----------------------|
| voice | enabled, phoneNumber, vapiAssistantId, workingHours |
| chat | enabled, widgetId, theme, position, welcomeMessage |
| email | enabled, inboxAddress, signature, replyTemplate |
| sms | enabled, phoneNumber, senderName |

#### Escalation Configuration

| Field | Type | Description |
|-------|------|-------------|
| frustrationThreshold | Float (0-1) | Sentiment score triggering escalation |
| maxAttempts | Integer | Failed attempts before escalation |
| vipAutoEscalate | Boolean | Always prioritize VIP customers |
| humanQueueEnabled | Boolean | Allow escalation to humans |
| escalationEmail | Email | Notify on escalations |

#### Policy Configuration

| Field | Type | Description |
|-------|------|-------------|
| refundAutoApprove | Object | Auto-approve refunds under amount |
| compensationEnabled | Boolean | Allow AI to offer compensation |
| compensationLimits | Object | Max compensation amounts |
| modificationFee | Number | Fee for booking changes |
| cancellationPolicy | Object | Cancellation rules |

---

## Tenant Onboarding

### Provisioning Flow

1. **Create tenant record** with basic information
2. **Generate API keys** for integration
3. **Configure channels:**
   - Voice: Provision VAPI assistant, assign phone number
   - Chat: Generate widget ID, configure branding
   - Email: Set up inbox monitoring
   - SMS: Configure Twilio number
4. **Set up knowledge base** - Import initial policies/FAQs
5. **Create admin users** - First admin account
6. **Configure branding** - Logo, colors, voice
7. **Test integration** - Verify all channels working

### Required Information for Onboarding

| Category | Fields |
|----------|--------|
| Company | Name, type, website, support email |
| Branding | Logo, colors |
| Contact | Admin name, email, phone |
| Channels | Which channels to enable |
| Integration | Existing systems to integrate |

---

## Tenant Context

### Context Propagation

Every request must have tenant context. This is established via:

| Source | Extraction Method |
|--------|-------------------|
| Admin Dashboard | From JWT token after login |
| Chat Widget | From widget ID in embed code |
| Voice | From VAPI assistant configuration |
| Email | From inbox address |
| SMS | From phone number |
| API | From API key |
| Webhook | From webhook URL path |

### Context Injection

Once tenant is identified, context flows through the system:

1. **API Layer** - Tenant ID validated and injected into request context
2. **Service Layer** - All queries automatically filtered by tenant_id
3. **Agent Layer** - Agent prompts customized per tenant
4. **Integration Layer** - External calls use tenant's credentials

---

## Tenant-Specific Customization

### Agent Customization

Each tenant can customize AI agent behavior:

| Customization | How |
|---------------|-----|
| Company name in prompts | Injected from tenant config |
| Tone and style | Configured persona setting |
| Policies referenced | From tenant's knowledge base |
| Compensation limits | From tenant's policy config |
| Escalation rules | From tenant's escalation config |

### Knowledge Base Isolation

| Aspect | Behavior |
|--------|----------|
| Documents | Each tenant has own documents |
| Embeddings | Stored with tenant_id filter |
| Search | Only searches tenant's documents |
| FAQs | Tenant-specific FAQs |

### Conversation History

| Aspect | Behavior |
|--------|----------|
| Storage | Conversations tagged with tenant_id |
| Access | Dashboard only shows tenant's conversations |
| Memory | Mem0 memories scoped to tenant |
| Analytics | Metrics computed per tenant |

---

## Resource Limits

### Per-Tenant Limits

| Resource | Standard | Premium | Enterprise |
|----------|----------|---------|------------|
| Conversations/month | 10,000 | 100,000 | Unlimited |
| Knowledge documents | 100 | 1,000 | Unlimited |
| Admin users | 5 | 25 | Unlimited |
| API requests/day | 10,000 | 100,000 | Unlimited |
| Storage (KB docs) | 100 MB | 1 GB | 10 GB |
| Voice minutes/month | 1,000 | 10,000 | Unlimited |

### Rate Limiting

| Scope | Limit |
|-------|-------|
| API requests per tenant | Based on tier |
| Concurrent conversations | 100 (Standard), 1000 (Premium) |
| Messages per conversation | 100 |
| Webhook deliveries per hour | 1,000 |

---

## Tenant Administration

### Tenant Dashboard Features

| Feature | Description |
|---------|-------------|
| Overview | Key metrics, recent conversations |
| Conversations | List, search, view details |
| Tickets | Escalated issues queue |
| Knowledge Base | Manage documents |
| Analytics | Charts, reports, exports |
| Settings | Configuration, branding |
| Users | Manage admin users |
| API | Keys, webhooks, logs |

### Tenant Settings

| Section | Options |
|---------|---------|
| General | Company name, timezone, language |
| Branding | Logo, colors, voice |
| Channels | Enable/disable, configure each |
| Escalation | Thresholds, policies |
| Notifications | Alert recipients, frequency |
| Integration | API keys, webhooks |
| Billing | Plan, usage, invoices |

---

## Billing and Usage

### Usage Tracking

| Metric | Tracking Method |
|--------|-----------------|
| Conversations | Count per month |
| Messages | Count per conversation |
| Voice minutes | Duration from VAPI |
| API calls | Request count |
| Storage | Document size sum |

### Billing Models

| Model | Description |
|-------|-------------|
| Per conversation | Charge per conversation started |
| Per message | Charge per AI message sent |
| Per minute (voice) | Charge per voice minute |
| Flat rate | Fixed monthly fee with limits |
| Hybrid | Base fee + usage overage |

### Usage Reports

| Report | Contents |
|--------|----------|
| Monthly summary | Total conversations, resolution rate, costs |
| Channel breakdown | Usage per channel |
| Agent performance | AI vs human resolution |
| Cost projection | Estimated next month based on trends |

---

## Tenant Isolation Verification

### Testing Checklist

| Test | Verification |
|------|--------------|
| Data query | Query without tenant context fails |
| Cross-tenant access | Cannot view other tenant's data |
| API key | Key only works for owning tenant |
| Webhook | Webhook only delivers to owning tenant |
| Cache | Cache miss if tenant_id doesn't match |
| Knowledge search | Only returns tenant's documents |

### Security Measures

| Measure | Implementation |
|---------|----------------|
| SQL injection | Parameterized queries |
| IDOR prevention | Tenant validation on all endpoints |
| Auth bypass | Token validation includes tenant check |
| Data leakage | Response filtering by tenant |

---

## Tenant Lifecycle

### States

| State | Description |
|-------|-------------|
| pending | Created but not fully configured |
| active | Fully operational |
| suspended | Temporarily disabled (billing, violation) |
| cancelled | Scheduled for deletion |
| deleted | Soft deleted, data retained per policy |

### State Transitions

| From | To | Trigger |
|------|-----|---------|
| pending | active | Complete onboarding |
| active | suspended | Payment failure, policy violation |
| suspended | active | Issue resolved |
| active | cancelled | Cancellation request |
| cancelled | deleted | Retention period expired |

### Data Retention

| State | Data Policy |
|-------|-------------|
| active | Fully accessible |
| suspended | Read-only, no new conversations |
| cancelled | 30-day grace period |
| deleted | Anonymized after 90 days |

---

## Multi-Region Considerations

### Data Residency

| Requirement | Implementation |
|-------------|----------------|
| EU data in EU | Tenant config specifies region |
| US data in US | Regional database deployment |
| Cross-region | Not allowed for regulated tenants |

### Regional Configuration

| Field | Description |
|-------|-------------|
| dataRegion | Where tenant data is stored |
| processingRegion | Where AI processing happens |
| backupRegion | Where backups are stored |

---

## White-Label Options

### Customization Levels

| Level | Features |
|-------|----------|
| Basic | Logo, colors, company name |
| Standard | Custom domain, email branding |
| Premium | Full white-label, no platform branding |

### Custom Domain Setup

| Step | Action |
|------|--------|
| 1 | Tenant provides custom domain |
| 2 | Configure DNS CNAME to platform |
| 3 | Provision SSL certificate |
| 4 | Route requests based on domain |
| 5 | Serve tenant-specific branding |

---

## Future Enhancements

| Feature | Priority | Description |
|---------|----------|-------------|
| Self-service signup | High | Tenants can sign up without manual onboarding |
| Sub-tenants | Medium | Airlines can have sub-brands |
| Tenant marketplace | Low | Share knowledge base templates |
| Federated identity | Medium | SAML/OIDC for enterprise tenants |
| Data export | High | Full tenant data export for GDPR |
