# Analytics & Metrics

## Overview

The analytics system tracks all conversation events, agent performance, and customer satisfaction to provide insights into support operations.

---

## Metrics Framework

### Key Performance Indicators (KPIs)

| Metric | Definition | Target | Calculation |
|--------|------------|--------|-------------|
| **First Response Time** | Time from customer message to AI response | < 20 sec | Avg of all first responses |
| **Messages Per Incident** | Average messages to resolve | < 6 | Total messages / resolved conversations |
| **AI Resolution Rate** | % resolved without human | > 50% | AI resolved / total resolved |
| **Escalation Rate** | % escalated to human | < 30% | Escalated / total |
| **Customer Satisfaction** | Post-conversation rating | > 4.0/5 | Avg of ratings |
| **NPS Score** | Net Promoter Score | > 70 | (Promoters - Detractors) / Total × 100 |
| **Average Handle Time** | Total conversation duration | < 5 min | Avg duration of resolved |

### Metric Hierarchy

```
                    ┌─────────────────────┐
                    │   BUSINESS IMPACT   │
                    │                     │
                    │  • Cost per contact │
                    │  • Customer churn   │
                    │  • Revenue impact   │
                    └──────────┬──────────┘
                               │
           ┌───────────────────┼───────────────────┐
           ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│   EFFICIENCY    │ │    QUALITY      │ │   EXPERIENCE    │
│                 │ │                 │ │                 │
│ • Response time │ │ • Resolution    │ │ • CSAT          │
│ • Handle time   │ │   rate          │ │ • NPS           │
│ • AI automation │ │ • Error rate    │ │ • Effort score  │
│ • Messages/case │ │ • Reopen rate   │ │ • Sentiment     │
└────────┬────────┘ └────────┬────────┘ └────────┬────────┘
         │                   │                   │
         └───────────────────┼───────────────────┘
                             ▼
                    ┌─────────────────────┐
                    │   OPERATIONAL       │
                    │                     │
                    │  • Volume by hour   │
                    │  • Channel mix      │
                    │  • Intent breakdown │
                    │  • Agent workload   │
                    └─────────────────────┘
```

---

## Event Tracking

### Event Schema

```python
@dataclass
class AnalyticsEvent:
    """
    Base analytics event.
    """
    id: UUID
    tenant_id: UUID
    event_type: str
    timestamp: datetime
    properties: Dict[str, Any]

    # Context
    conversation_id: Optional[UUID]
    customer_id: Optional[UUID]
    agent_type: Optional[str]
    channel: Optional[str]


# Event types
class EventType(Enum):
    # Conversation lifecycle
    CONVERSATION_STARTED = "conversation.started"
    CONVERSATION_ENDED = "conversation.ended"
    CONVERSATION_ESCALATED = "conversation.escalated"

    # Messages
    MESSAGE_RECEIVED = "message.received"
    MESSAGE_SENT = "message.sent"

    # AI actions
    TOOL_CALLED = "tool.called"
    AGENT_SWITCHED = "agent.switched"

    # Resolution
    ISSUE_RESOLVED = "issue.resolved"
    RATING_RECEIVED = "rating.received"

    # Errors
    ERROR_OCCURRED = "error.occurred"
```

### Event Tracking Implementation

```python
class AnalyticsService:
    """
    Tracks and stores analytics events.
    """

    def __init__(self, db: Database, queue: Celery):
        self.db = db
        self.queue = queue

    async def track(
        self,
        event_type: EventType,
        properties: Dict[str, Any],
        context: Optional[EventContext] = None
    ):
        """Track an analytics event."""

        event = AnalyticsEvent(
            id=uuid4(),
            tenant_id=context.tenant_id if context else None,
            event_type=event_type.value,
            timestamp=datetime.utcnow(),
            properties=properties,
            conversation_id=context.conversation_id if context else None,
            customer_id=context.customer_id if context else None,
            agent_type=context.agent_type if context else None,
            channel=context.channel if context else None
        )

        # Async insert (don't block main flow)
        self.queue.send_task('store_analytics_event', args=[event])

    async def track_conversation_start(
        self,
        conversation_id: UUID,
        channel: str,
        customer_id: Optional[UUID]
    ):
        await self.track(
            EventType.CONVERSATION_STARTED,
            {
                "channel": channel,
                "customer_identified": customer_id is not None
            },
            EventContext(
                conversation_id=conversation_id,
                customer_id=customer_id,
                channel=channel
            )
        )

    async def track_tool_call(
        self,
        tool_name: str,
        duration_ms: int,
        success: bool,
        context: EventContext
    ):
        await self.track(
            EventType.TOOL_CALLED,
            {
                "tool": tool_name,
                "duration_ms": duration_ms,
                "success": success
            },
            context
        )

    async def track_resolution(
        self,
        conversation_id: UUID,
        resolved_by: str,  # 'ai' or 'human'
        duration_seconds: int,
        message_count: int
    ):
        await self.track(
            EventType.ISSUE_RESOLVED,
            {
                "resolved_by": resolved_by,
                "duration_seconds": duration_seconds,
                "message_count": message_count
            },
            EventContext(conversation_id=conversation_id)
        )
```

---

## Aggregated Metrics

### Metric Calculations

```python
class MetricsCalculator:
    """
    Calculates aggregated metrics from events.
    """

    async def calculate_first_response_time(
        self,
        tenant_id: UUID,
        start: datetime,
        end: datetime
    ) -> float:
        """Calculate average first response time in seconds."""

        query = """
        SELECT AVG(first_response_ms) / 1000 as avg_seconds
        FROM (
            SELECT
                c.id,
                MIN(m.created_at) - c.started_at as first_response_ms
            FROM conversations c
            JOIN messages m ON m.conversation_id = c.id
            WHERE c.tenant_id = :tenant_id
              AND c.started_at BETWEEN :start AND :end
              AND m.role = 'agent'
            GROUP BY c.id
        ) subq
        """

        result = await self.db.execute(query, {
            "tenant_id": tenant_id,
            "start": start,
            "end": end
        })
        return result.scalar() or 0

    async def calculate_ai_resolution_rate(
        self,
        tenant_id: UUID,
        start: datetime,
        end: datetime
    ) -> float:
        """Calculate percentage of conversations resolved by AI."""

        query = """
        SELECT
            COUNT(CASE WHEN resolved_by = 'ai' THEN 1 END)::float /
            NULLIF(COUNT(CASE WHEN status = 'resolved' THEN 1 END), 0) * 100
        FROM conversations
        WHERE tenant_id = :tenant_id
          AND started_at BETWEEN :start AND :end
        """

        result = await self.db.execute(query, {
            "tenant_id": tenant_id,
            "start": start,
            "end": end
        })
        return result.scalar() or 0

    async def calculate_messages_per_incident(
        self,
        tenant_id: UUID,
        start: datetime,
        end: datetime
    ) -> float:
        """Calculate average messages per resolved conversation."""

        query = """
        SELECT AVG(message_count)
        FROM (
            SELECT c.id, COUNT(m.id) as message_count
            FROM conversations c
            JOIN messages m ON m.conversation_id = c.id
            WHERE c.tenant_id = :tenant_id
              AND c.started_at BETWEEN :start AND :end
              AND c.status = 'resolved'
            GROUP BY c.id
        ) subq
        """

        result = await self.db.execute(query, {
            "tenant_id": tenant_id,
            "start": start,
            "end": end
        })
        return result.scalar() or 0

    async def calculate_nps(
        self,
        tenant_id: UUID,
        start: datetime,
        end: datetime
    ) -> int:
        """
        Calculate Net Promoter Score.
        NPS = (Promoters% - Detractors%) * 100
        Promoters: 9-10, Passives: 7-8, Detractors: 0-6
        """

        query = """
        SELECT
            (COUNT(CASE WHEN satisfaction_score >= 9 THEN 1 END)::float -
             COUNT(CASE WHEN satisfaction_score <= 6 THEN 1 END)::float) /
            NULLIF(COUNT(*), 0) * 100
        FROM conversations
        WHERE tenant_id = :tenant_id
          AND started_at BETWEEN :start AND :end
          AND satisfaction_score IS NOT NULL
        """

        result = await self.db.execute(query, {
            "tenant_id": tenant_id,
            "start": start,
            "end": end
        })
        return int(result.scalar() or 0)
```

---

## Analytics Dashboards

### Operational Dashboard

```python
@dataclass
class OperationalMetrics:
    """Real-time operational metrics."""

    # Current state
    active_conversations: int
    conversations_in_queue: int
    avg_wait_time_seconds: float

    # Today's performance
    total_conversations_today: int
    resolved_today: int
    escalated_today: int

    # Hourly volume
    hourly_volume: List[HourlyVolume]

    # Channel breakdown
    channel_distribution: Dict[str, int]

    # Agent distribution
    agent_distribution: Dict[str, int]


@dataclass
class HourlyVolume:
    hour: int
    total: int
    ai_resolved: int
    human_handled: int
    escalated: int
```

### Performance Dashboard

```python
@dataclass
class PerformanceMetrics:
    """Performance metrics over time."""

    period: str  # 'day', 'week', 'month'

    # Response metrics
    avg_first_response_time: float
    first_response_trend: List[TrendPoint]

    # Resolution metrics
    ai_resolution_rate: float
    resolution_rate_trend: List[TrendPoint]

    # Efficiency metrics
    messages_per_incident: float
    avg_handle_time: float

    # Comparison to previous period
    vs_previous: Dict[str, float]


@dataclass
class TrendPoint:
    date: date
    value: float
```

### Customer Dashboard

```python
@dataclass
class CustomerMetrics:
    """Customer satisfaction metrics."""

    # Satisfaction
    avg_csat: float
    csat_distribution: Dict[int, int]  # 1-5 ratings

    # NPS
    nps_score: int
    promoters_percent: float
    passives_percent: float
    detractors_percent: float

    # Sentiment
    avg_sentiment: float
    sentiment_trend: List[TrendPoint]

    # Repeat contact rate
    repeat_contact_rate: float
```

---

## Custom Reports

### Report Builder

```python
@dataclass
class ReportDefinition:
    """Custom report configuration."""

    name: str
    description: str

    # Time range
    period_type: str  # 'relative' or 'absolute'
    relative_period: Optional[str]  # 'last_7_days', 'last_month'
    absolute_start: Optional[datetime]
    absolute_end: Optional[datetime]

    # Metrics to include
    metrics: List[str]

    # Dimensions for breakdown
    group_by: List[str]  # 'channel', 'agent', 'hour', 'day'

    # Filters
    filters: Dict[str, Any]

    # Output
    format: str  # 'table', 'chart', 'export'


class ReportGenerator:
    """Generates custom reports."""

    async def generate(
        self,
        definition: ReportDefinition,
        tenant_id: UUID
    ) -> ReportResult:
        """Generate report based on definition."""

        # Build query
        query = self._build_query(definition, tenant_id)

        # Execute
        data = await self.db.execute(query)

        # Format results
        return self._format_results(data, definition)

    def _build_query(
        self,
        definition: ReportDefinition,
        tenant_id: UUID
    ) -> str:
        """Build SQL query for report."""

        select_parts = []
        for metric in definition.metrics:
            select_parts.append(METRIC_SQL[metric])

        group_parts = []
        for dim in definition.group_by:
            group_parts.append(DIMENSION_SQL[dim])

        # Build full query
        query = f"""
        SELECT
            {', '.join(group_parts)},
            {', '.join(select_parts)}
        FROM conversations c
        LEFT JOIN messages m ON m.conversation_id = c.id
        WHERE c.tenant_id = '{tenant_id}'
          AND c.started_at BETWEEN '{definition.start}' AND '{definition.end}'
        GROUP BY {', '.join([str(i+1) for i in range(len(group_parts))])}
        ORDER BY 1
        """

        return query
```

### Scheduled Reports

```python
@dataclass
class ScheduledReport:
    """Scheduled report configuration."""

    id: UUID
    tenant_id: UUID
    report_definition: ReportDefinition

    # Schedule
    frequency: str  # 'daily', 'weekly', 'monthly'
    day_of_week: Optional[int]  # For weekly
    day_of_month: Optional[int]  # For monthly
    time: time

    # Delivery
    recipients: List[str]  # Email addresses
    format: str  # 'pdf', 'csv', 'xlsx'

    # Status
    enabled: bool
    last_run: Optional[datetime]
    next_run: datetime


# Celery task for scheduled reports
@celery.task
def send_scheduled_report(report_id: str):
    """Generate and send scheduled report."""

    report = get_scheduled_report(report_id)
    result = generate_report(report.report_definition, report.tenant_id)

    # Format as attachment
    attachment = format_report(result, report.format)

    # Send email
    send_email(
        to=report.recipients,
        subject=f"Scheduled Report: {report.report_definition.name}",
        body="Please find your scheduled report attached.",
        attachments=[attachment]
    )
```

---

## Data Export

### Export Formats

```python
class DataExporter:
    """Exports analytics data."""

    async def export_conversations(
        self,
        tenant_id: UUID,
        start: datetime,
        end: datetime,
        format: str
    ) -> bytes:
        """Export conversation data."""

        conversations = await self.get_conversations(tenant_id, start, end)

        if format == 'csv':
            return self._to_csv(conversations)
        elif format == 'json':
            return self._to_json(conversations)
        elif format == 'xlsx':
            return self._to_excel(conversations)

    def _to_csv(self, data: List[Dict]) -> bytes:
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)
        return output.getvalue().encode()
```

---

## Real-Time Analytics

### WebSocket Updates

```python
class AnalyticsWebSocket:
    """Real-time analytics updates via WebSocket."""

    async def subscribe(
        self,
        websocket: WebSocket,
        tenant_id: UUID
    ):
        """Subscribe to real-time analytics updates."""

        await websocket.accept()

        # Subscribe to Redis pub/sub
        pubsub = self.redis.pubsub()
        await pubsub.subscribe(f"analytics:{tenant_id}")

        try:
            async for message in pubsub.listen():
                if message['type'] == 'message':
                    await websocket.send_json(json.loads(message['data']))
        finally:
            await pubsub.unsubscribe()

    async def publish_update(
        self,
        tenant_id: UUID,
        update_type: str,
        data: Dict
    ):
        """Publish analytics update."""

        await self.redis.publish(
            f"analytics:{tenant_id}",
            json.dumps({
                "type": update_type,
                "data": data,
                "timestamp": datetime.utcnow().isoformat()
            })
        )
```

### Live Metrics

```typescript
// Frontend: Subscribe to live metrics
const useLiveMetrics = (tenantId: string) => {
  const [metrics, setMetrics] = useState<LiveMetrics | null>(null);

  useEffect(() => {
    const ws = new WebSocket(`wss://api.example.com/analytics/live?tenant=${tenantId}`);

    ws.onmessage = (event) => {
      const update = JSON.parse(event.data);

      switch (update.type) {
        case 'metrics_update':
          setMetrics(update.data);
          break;
        case 'new_conversation':
          setMetrics(prev => ({
            ...prev,
            activeConversations: prev.activeConversations + 1
          }));
          break;
        // ... handle other update types
      }
    };

    return () => ws.close();
  }, [tenantId]);

  return metrics;
};
```
