# Admin Dashboard

## Overview

The admin dashboard provides tenant administrators with tools to monitor performance, manage conversations, configure settings, and analyze customer support operations.

---

## Dashboard Layout

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  ┌────────┐                                                    ┌──────────┐ │
│  │ LOGO   │  HUMONIQ ADMIN                      Welcome, John │ Settings │ │
│  └────────┘                                                    └──────────┘ │
├────────────────────┬────────────────────────────────────────────────────────┤
│                    │                                                         │
│   📊 Dashboard     │                                                         │
│                    │   ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐     │
│   💬 Conversations │   │ ACTIVE  │ │ AVG     │ │ AI      │ │   NPS   │     │
│                    │   │   127   │ │ 12 sec  │ │  68%    │ │   74    │     │
│   📞 Escalations   │   │ ▲ 15%   │ │ ▼ 8%    │ │ ▲ 5%    │ │ ▲ 3     │     │
│                    │   └─────────┘ └─────────┘ └─────────┘ └─────────┘     │
│   📚 Knowledge     │                                                         │
│                    │   ┌───────────────────────────────────────────────┐    │
│   📈 Analytics     │   │           CONVERSATIONS TODAY                 │    │
│                    │   │                                               │    │
│   ⚙️  Settings     │   │    1200 ┤                      ╭──╮          │    │
│                    │   │    1000 ┤                ╭─────╯  │          │    │
│   👥 Team          │   │     800 ┤          ╭─────╯        │          │    │
│                    │   │     600 ┤    ╭─────╯              │          │    │
│                    │   │     400 ┤────╯                    ╰────      │    │
│                    │   │         8am   12pm   4pm    8pm              │    │
│                    │   └───────────────────────────────────────────────┘    │
│                    │                                                         │
│                    │   ┌─────────────────────┐ ┌─────────────────────┐      │
│                    │   │ TOP INTENTS         │ │ RECENT ESCALATIONS  │      │
│                    │   │                     │ │                     │      │
│                    │   │ Flight Status  45%  │ │ • John S. - EU261   │      │
│                    │   │ Booking Change 22%  │ │ • Mary T. - Baggage │      │
│                    │   │ Seat Selection 12%  │ │ • Bob K. - Refund   │      │
│                    │   └─────────────────────┘ └─────────────────────┘      │
│                    │                                                         │
└────────────────────┴────────────────────────────────────────────────────────┘
```

---

## Navigation Structure

### Main Sections

| Section | Purpose | Key Features |
|---------|---------|--------------|
| **Dashboard** | Overview metrics | KPIs, charts, alerts |
| **Conversations** | Browse all conversations | Search, filter, view details |
| **Escalations** | Human escalation queue | Priority sorting, assign, resolve |
| **Knowledge** | Knowledge base management | CRUD documents, categories |
| **Analytics** | Deep dive metrics | Custom reports, exports |
| **Settings** | Tenant configuration | Channels, branding, escalation rules |
| **Team** | User management | Roles, permissions |

---

## Dashboard Components

### Key Metrics Cards

```typescript
interface MetricCard {
  title: string;
  value: string | number;
  change: number;          // Percentage change
  changeDirection: 'up' | 'down';
  changeIsGood: boolean;   // Is increase good or bad?
  period: string;          // "vs last week"
  icon: string;
}

const DASHBOARD_METRICS: MetricCard[] = [
  {
    title: "Active Conversations",
    value: 127,
    change: 15,
    changeDirection: "up",
    changeIsGood: true,
    period: "right now"
  },
  {
    title: "Avg Response Time",
    value: "12 sec",
    change: 8,
    changeDirection: "down",
    changeIsGood: true,
    period: "vs last week"
  },
  {
    title: "AI Resolution Rate",
    value: "68%",
    change: 5,
    changeDirection: "up",
    changeIsGood: true,
    period: "vs last week"
  },
  {
    title: "NPS Score",
    value: 74,
    change: 3,
    changeDirection: "up",
    changeIsGood: true,
    period: "vs last month"
  }
];
```

### Conversations Chart

```typescript
interface ConversationChartData {
  timestamp: string;
  total: number;
  ai_resolved: number;
  human_handled: number;
}

// Hourly data for today
const chartData: ConversationChartData[] = [
  { timestamp: "8:00 AM", total: 45, ai_resolved: 32, human_handled: 13 },
  { timestamp: "9:00 AM", total: 78, ai_resolved: 55, human_handled: 23 },
  // ...
];
```

### Recent Escalations Widget

```typescript
interface EscalationPreview {
  id: string;
  customer_name: string;
  reason: string;
  priority: 'low' | 'medium' | 'high' | 'urgent';
  waiting_time: string;
  sentiment: number;
}
```

---

## Conversations Page

### Conversation List

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  CONVERSATIONS                              🔍 Search    [Filter ▼] [Export]│
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌─────┬────────────┬───────────┬──────────┬──────────┬──────────┬───────┐ │
│  │ ○   │ Customer   │ Channel   │ Status   │ Agent    │ Started  │ Msgs  │ │
│  ├─────┼────────────┼───────────┼──────────┼──────────┼──────────┼───────┤ │
│  │ 🟢  │ John Smith │ 📞 Voice  │ Active   │ Main     │ 2 min    │ 5     │ │
│  │ 🟢  │ Mary Jones │ 💬 Chat   │ Active   │ Complain │ 5 min    │ 12    │ │
│  │ 🟡  │ Bob Wilson │ 📧 Email  │ Pending  │ Main     │ 1 hour   │ 3     │ │
│  │ 🔴  │ Jane Doe   │ 💬 Chat   │ Escalate │ Human    │ 15 min   │ 8     │ │
│  │ ⚪  │ Tom Brown  │ 📱 SMS    │ Resolved │ AI       │ 2 hours  │ 4     │ │
│  └─────┴────────────┴───────────┴──────────┴──────────┴──────────┴───────┘ │
│                                                                              │
│  Showing 1-20 of 1,247 conversations                        [< 1 2 3 ... >] │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Filters

```typescript
interface ConversationFilters {
  status: ('active' | 'pending' | 'resolved' | 'escalated')[];
  channel: ('voice' | 'chat' | 'email' | 'sms')[];
  agent: ('main_support' | 'complaints' | 'vip' | 'human')[];
  dateRange: { start: Date; end: Date };
  search: string;
  minSentiment: number;
  hasBooking: boolean;
}
```

### Conversation Detail View

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  ← Back to Conversations                                                     │
│                                                                              │
│  ┌───────────────────────────────────┬──────────────────────────────────┐   │
│  │                                   │                                   │   │
│  │  CONVERSATION #abc123             │  CUSTOMER INFO                    │   │
│  │  Started: Jan 20, 2024 10:30 AM   │                                   │   │
│  │  Channel: Voice                   │  John Smith                       │   │
│  │  Status: Resolved                 │  john@email.com                   │   │
│  │  Agent: Main Support              │  +1 234 567 8900                  │   │
│  │                                   │  Loyalty: Gold                    │   │
│  │                                   │                                   │   │
│  │  ─────────────────────────────    │  ─────────────────────────────    │   │
│  │                                   │                                   │   │
│  │  👤 Is my flight on time?         │  BOOKING                          │   │
│  │     10:30 AM                      │                                   │   │
│  │                                   │  PNR: ABC123                      │   │
│  │  🤖 I checked flight AA123 and    │  Flight: AA123                    │   │
│  │     it's currently on time,       │  JFK → LAX                        │   │
│  │     departing at 2:30 PM.         │  Jan 21, 2024                     │   │
│  │     10:31 AM                      │                                   │   │
│  │     📎 get_flight_status          │  ─────────────────────────────    │   │
│  │                                   │                                   │   │
│  │  👤 Great, can I change my seat?  │  SENTIMENT                        │   │
│  │     10:31 AM                      │                                   │   │
│  │                                   │  😊 Positive (0.8)                │   │
│  │  🤖 Of course! I see you're in    │  Trend: ↑ Improving               │   │
│  │     seat 23C. Would you prefer    │                                   │   │
│  │     a window seat?                │  ─────────────────────────────    │   │
│  │     10:32 AM                      │                                   │   │
│  │     📎 get_seat_map               │  TOOLS USED                       │   │
│  │                                   │                                   │   │
│  │                                   │  • get_flight_status              │   │
│  │                                   │  • lookup_booking                 │   │
│  │                                   │  • get_seat_map                   │   │
│  │                                   │  • select_seat                    │   │
│  │                                   │                                   │   │
│  └───────────────────────────────────┴──────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Knowledge Base Management

### Document List

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  KNOWLEDGE BASE                                    [+ New Document] [Import]│
├─────────────────────────────────────────────────────────────────────────────┤
│  Categories: [All] [Policies] [FAQs] [Procedures]                           │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 📄 Refund Policy                                           Policy    │   │
│  │    Last updated: Jan 15, 2024                              ✓ Active  │   │
│  │    Covers refundable and non-refundable tickets                      │   │
│  │                                                      [Edit] [Delete] │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ 📄 Baggage FAQ                                             FAQ       │   │
│  │    Last updated: Jan 10, 2024                              ✓ Active  │   │
│  │    Common questions about checked and carry-on baggage              │   │
│  │                                                      [Edit] [Delete] │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │ 📄 EU261 Compensation Procedure                           Procedure  │   │
│  │    Last updated: Dec 20, 2023                              ✓ Active  │   │
│  │    How to handle EU261 compensation claims                          │   │
│  │                                                      [Edit] [Delete] │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Document Editor

```typescript
interface DocumentEditor {
  title: string;
  category: 'policy' | 'faq' | 'procedure' | 'general';
  content: string;         // Markdown editor
  tags: string[];
  published: boolean;
  effectiveDate?: Date;
  expiryDate?: Date;
}
```

---

## Settings Page

### Sections

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  SETTINGS                                                                    │
├────────────────────┬────────────────────────────────────────────────────────┤
│                    │                                                         │
│   General          │  BRANDING                                               │
│   ─────────        │                                                         │
│   Branding         │  Company Name: [SkyWay Airlines          ]              │
│   Channels         │                                                         │
│   Escalation       │  Logo: [Upload]  [current-logo.png]                     │
│   AI Behavior      │                                                         │
│   Integrations     │  Primary Color: [#0066CC]  ████                        │
│   Team             │  Secondary Color: [#00CC66] ████                        │
│                    │                                                         │
│                    │  ─────────────────────────────────────────────────────  │
│                    │                                                         │
│                    │  WELCOME MESSAGES                                       │
│                    │                                                         │
│                    │  Voice:                                                 │
│                    │  [Thank you for calling SkyWay Airlines. How can I    ]│
│                    │  [help you today?                                      ]│
│                    │                                                         │
│                    │  Chat:                                                  │
│                    │  [Hi! I'm your SkyWay assistant. How can I help?      ]│
│                    │                                                         │
│                    │                                    [Save Changes]       │
│                    │                                                         │
└────────────────────┴────────────────────────────────────────────────────────┘
```

### Channel Configuration

```typescript
interface ChannelSettings {
  voice: {
    enabled: boolean;
    phoneNumber: string;
    welcomeMessage: string;
    voiceId: string;
    workingHours: WorkingHours;
  };
  chat: {
    enabled: boolean;
    widgetPosition: 'bottom-right' | 'bottom-left';
    theme: 'light' | 'dark' | 'auto';
    welcomeMessage: string;
  };
  email: {
    enabled: boolean;
    inboundAddress: string;
    signature: string;
    autoReply: boolean;
  };
  sms: {
    enabled: boolean;
    phoneNumber: string;
    senderName: string;
  };
}
```

### Escalation Rules

```typescript
interface EscalationSettings {
  frustrationThreshold: number;     // 0-1, default 0.8
  maxAIAttempts: number;            // Before forcing escalation
  vipAutoEscalate: boolean;         // Always offer human for VIPs
  autoEscalateKeywords: string[];   // ['lawyer', 'sue', etc.]
  escalationMessage: string;        // What to say when escalating
  notifyOnEscalation: string[];     // Email addresses to notify
}
```

---

## API Endpoints

### Dashboard API

```python
@router.get("/dashboard/metrics")
async def get_dashboard_metrics(
    tenant_id: UUID = Depends(get_current_tenant)
) -> DashboardMetrics:
    """Get key metrics for dashboard."""

    return DashboardMetrics(
        active_conversations=await count_active_conversations(tenant_id),
        avg_response_time=await calculate_avg_response_time(tenant_id),
        ai_resolution_rate=await calculate_ai_resolution_rate(tenant_id),
        nps_score=await get_latest_nps(tenant_id),
        # Comparisons
        active_change=await calculate_change("active", tenant_id),
        response_time_change=await calculate_change("response_time", tenant_id)
    )


@router.get("/dashboard/chart")
async def get_conversation_chart(
    tenant_id: UUID = Depends(get_current_tenant),
    period: str = "today",  # today, week, month
    interval: str = "hour"  # hour, day
) -> List[ChartDataPoint]:
    """Get conversation volume over time."""
    pass


@router.get("/dashboard/escalations")
async def get_recent_escalations(
    tenant_id: UUID = Depends(get_current_tenant),
    limit: int = 5
) -> List[EscalationPreview]:
    """Get recent escalations for dashboard widget."""
    pass
```

### Conversations API

```python
@router.get("/conversations")
async def list_conversations(
    tenant_id: UUID = Depends(get_current_tenant),
    status: Optional[List[str]] = Query(None),
    channel: Optional[List[str]] = Query(None),
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20
) -> PaginatedResponse[ConversationSummary]:
    """List conversations with filters."""
    pass


@router.get("/conversations/{conversation_id}")
async def get_conversation_detail(
    conversation_id: UUID,
    tenant_id: UUID = Depends(get_current_tenant)
) -> ConversationDetail:
    """Get full conversation with messages and metadata."""
    pass
```

---

## Frontend Components

### React Component Structure

```
components/
├── dashboard/
│   ├── MetricCard.tsx
│   ├── ConversationChart.tsx
│   ├── EscalationWidget.tsx
│   ├── IntentBreakdown.tsx
│   └── Dashboard.tsx
│
├── conversations/
│   ├── ConversationList.tsx
│   ├── ConversationFilters.tsx
│   ├── ConversationDetail.tsx
│   ├── MessageBubble.tsx
│   └── CustomerPanel.tsx
│
├── knowledge/
│   ├── DocumentList.tsx
│   ├── DocumentEditor.tsx
│   └── CategoryTabs.tsx
│
├── settings/
│   ├── SettingsLayout.tsx
│   ├── BrandingSettings.tsx
│   ├── ChannelSettings.tsx
│   ├── EscalationSettings.tsx
│   └── TeamSettings.tsx
│
└── shared/
    ├── Sidebar.tsx
    ├── Header.tsx
    ├── DataTable.tsx
    ├── Pagination.tsx
    └── Charts.tsx
```

### State Management

```typescript
// Using Zustand for state management

interface DashboardStore {
  metrics: DashboardMetrics | null;
  chartData: ChartDataPoint[];
  escalations: EscalationPreview[];
  isLoading: boolean;

  fetchMetrics: () => Promise<void>;
  fetchChartData: (period: string) => Promise<void>;
  refreshAll: () => Promise<void>;
}

const useDashboardStore = create<DashboardStore>((set) => ({
  metrics: null,
  chartData: [],
  escalations: [],
  isLoading: true,

  fetchMetrics: async () => {
    const metrics = await api.get('/dashboard/metrics');
    set({ metrics });
  },

  fetchChartData: async (period) => {
    const data = await api.get(`/dashboard/chart?period=${period}`);
    set({ chartData: data });
  },

  refreshAll: async () => {
    set({ isLoading: true });
    await Promise.all([
      useDashboardStore.getState().fetchMetrics(),
      useDashboardStore.getState().fetchChartData('today')
    ]);
    set({ isLoading: false });
  }
}));
```
