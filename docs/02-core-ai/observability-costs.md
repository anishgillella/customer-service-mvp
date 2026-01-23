# Observability & Cost Management

## Overview

Operating AI agents in production requires comprehensive observability to understand performance, debug issues, and control costs. This document covers our telemetry strategy, cost tracking, and the use of Langfuse as our primary LLM observability platform.

---

## Why Langfuse?

We chose **Langfuse** as our LLM observability platform for several reasons:

### Comparison with Alternatives

| Feature | Langfuse | LangSmith | Helicone | Custom Solution |
|---------|----------|-----------|----------|-----------------|
| **Open Source** | Yes (self-host option) | No | No | N/A |
| **Cost Tracking** | Excellent | Good | Good | Must build |
| **Tracing** | Full nested traces | Full nested traces | Basic | Must build |
| **Prompt Management** | Yes | Yes | No | Must build |
| **Evaluations** | Built-in | Built-in | Limited | Must build |
| **Multi-model Support** | Yes (OpenRouter, etc.) | LangChain focused | Yes | Must build |
| **Self-hosting** | Docker/K8s | No | No | N/A |
| **Pricing** | Free tier + paid | Paid | Paid | Infrastructure cost |
| **Data Privacy** | Self-host option | Cloud only | Cloud only | Full control |

### Why Langfuse Wins for Us

1. **Open Source & Self-Hostable** - We can run it on our infrastructure for data privacy
2. **Excellent Cost Tracking** - Automatic cost calculation per trace/conversation
3. **OpenRouter Compatible** - Works seamlessly with our LLM gateway
4. **Prompt Management** - Version and deploy prompts without code changes
5. **Nested Traces** - Perfect for tracking agent → tool → LLM call hierarchies
6. **Evaluations** - Built-in scoring for quality monitoring
7. **Generous Free Tier** - 50k observations/month free for development

---

## Architecture

### Telemetry Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                        APPLICATION LAYER                             │
│                                                                      │
│   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐              │
│   │   Agent     │   │    Tool     │   │    LLM      │              │
│   │  Execution  │   │   Calls     │   │   Calls     │              │
│   └──────┬──────┘   └──────┬──────┘   └──────┬──────┘              │
│          │                 │                 │                      │
│          └─────────────────┴─────────────────┘                      │
│                            │                                        │
│                            ▼                                        │
│   ┌─────────────────────────────────────────────────────────────┐  │
│   │                  LANGFUSE SDK                                │  │
│   │                                                              │  │
│   │   • Trace context propagation                               │  │
│   │   • Automatic cost calculation                              │  │
│   │   • Latency measurement                                     │  │
│   │   • Token counting                                          │  │
│   └─────────────────────────────────────────────────────────────┘  │
│                            │                                        │
└────────────────────────────┼────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     LANGFUSE PLATFORM                                │
│                                                                      │
│   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐              │
│   │   Traces    │   │   Prompts   │   │ Evaluations │              │
│   │   Storage   │   │  Management │   │   & Scores  │              │
│   └─────────────┘   └─────────────┘   └─────────────┘              │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐  │
│   │                    DASHBOARDS                                │  │
│   │                                                              │  │
│   │   • Cost by tenant/agent/model                              │  │
│   │   • Latency percentiles                                     │  │
│   │   • Token usage trends                                      │  │
│   │   • Error rates                                             │  │
│   └─────────────────────────────────────────────────────────────┘  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Trace Hierarchy

Each conversation creates a trace with nested spans:

```
TRACE: conversation_abc123
│
├── SPAN: message_processing
│   ├── SPAN: sentiment_analysis
│   │   └── GENERATION: google/gemini-2.5-flash (sentiment)
│   │       ├── Input tokens: 150
│   │       ├── Output tokens: 50
│   │       ├── Cost: $0.0003
│   │       └── Latency: 180ms
│   │
│   ├── SPAN: agent_selection
│   │
│   └── SPAN: agent_execution (main_support)
│       ├── GENERATION: google/gemini-3-flash-preview (reasoning)
│       │   ├── Input tokens: 2500
│       │   ├── Output tokens: 350
│       │   ├── Cost: $0.0039
│       │   └── Latency: 1200ms
│       │
│       ├── SPAN: tool_call (get_flight_status)
│       │   ├── Latency: 320ms
│       │   └── Status: success
│       │
│       └── SPAN: tool_call (lookup_booking)
│           ├── Latency: 180ms
│           └── Status: success
│
├── Total Cost: $0.0123
├── Total Latency: 2595ms
└── Status: resolved
```

---

## Implementation

### Langfuse Setup

```python
# app/core/observability.py

from langfuse import Langfuse
from langfuse.decorators import observe, langfuse_context
from functools import wraps
import os

# Initialize Langfuse client
langfuse = Langfuse(
    public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
    secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
    host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),  # Or self-hosted URL
)

# Model pricing configuration (cents per 1K tokens)
# Note: Check OpenRouter for current pricing
MODEL_COSTS = {
    # Primary models (Google Gemini via OpenRouter)
    "google/gemini-3-flash-preview": {"input": 0.01, "output": 0.04},
    "google/gemini-2.5-flash": {"input": 0.0075, "output": 0.03},
    # Fallback models
    "anthropic/claude-3.5-sonnet": {"input": 0.3, "output": 1.5},
    # Embeddings
    "openai/text-embedding-3-small": {"input": 0.002, "output": 0},
}


def get_model_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Calculate cost in USD for a model call."""
    costs = MODEL_COSTS.get(model, {"input": 0.1, "output": 0.3})  # Default fallback
    return (
        (input_tokens / 1000) * costs["input"] +
        (output_tokens / 1000) * costs["output"]
    ) / 100  # Convert cents to dollars
```

### Tracing Conversations

```python
# app/services/conversation.py

from langfuse.decorators import observe
from app.core.observability import langfuse

class ConversationService:

    @observe(name="process_conversation")
    async def process_message(
        self,
        conversation_id: str,
        message: Message,
        tenant_id: str
    ) -> AgentResponse:
        """
        Process a message with full Langfuse tracing.
        """

        # Set trace metadata
        langfuse_context.update_current_trace(
            name=f"conversation_{conversation_id}",
            user_id=message.customer_id,
            session_id=conversation_id,
            metadata={
                "tenant_id": tenant_id,
                "channel": message.channel,
                "agent": "main_support"
            },
            tags=["production", tenant_id]
        )

        # Analyze sentiment (traced automatically via decorator)
        sentiment = await self.analyze_sentiment(message)

        # Select and execute agent
        agent = await self.select_agent(sentiment, message)
        response = await agent.process(message)

        # Score the trace
        langfuse_context.score_current_trace(
            name="resolution",
            value=1 if response.resolved else 0,
            comment="AI resolved without escalation" if response.resolved else "Required escalation"
        )

        langfuse_context.score_current_trace(
            name="customer_sentiment",
            value=sentiment.satisfaction,
            comment=f"Frustration: {sentiment.frustration}"
        )

        return response

    @observe(name="sentiment_analysis")
    async def analyze_sentiment(self, message: Message) -> SentimentAnalysis:
        """Sentiment analysis with tracing."""
        # Implementation...
        pass
```

### Tracing LLM Calls

```python
# app/integrations/openrouter.py

from langfuse.decorators import observe
from langfuse.openai import OpenAI  # Langfuse-wrapped OpenAI client

class OpenRouterClient:
    def __init__(self):
        # Use Langfuse-wrapped client for automatic tracing
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY"),
        )

    @observe(as_type="generation")
    async def complete(
        self,
        model: str,
        messages: list,
        temperature: float = 0.7,
        **kwargs
    ) -> CompletionResponse:
        """
        Make LLM call with automatic Langfuse tracing.
        """

        # Update generation metadata
        langfuse_context.update_current_observation(
            model=model,
            metadata={"temperature": temperature, **kwargs}
        )

        response = await self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            **kwargs
        )

        # Langfuse automatically captures:
        # - Input/output tokens
        # - Cost (if model pricing configured)
        # - Latency
        # - Full prompt and response

        return response
```

### Tracing Tool Calls

```python
# app/agents/tools/base.py

from langfuse.decorators import observe

class BaseTool:
    @observe(name="tool_execution")
    async def execute(self, **params) -> ToolResult:
        """Execute tool with tracing."""

        langfuse_context.update_current_observation(
            metadata={
                "tool_name": self.name,
                "parameters": params
            }
        )

        try:
            result = await self._execute(**params)

            langfuse_context.update_current_observation(
                metadata={"status": "success"}
            )

            return result

        except Exception as e:
            langfuse_context.update_current_observation(
                metadata={"status": "error", "error": str(e)}
            )
            raise


# Example tool implementation
class GetFlightStatusTool(BaseTool):
    name = "get_flight_status"

    @observe(name="get_flight_status")
    async def _execute(self, flight_number: str, date: str) -> dict:
        """Get flight status from AeroAPI."""

        # Make API call
        response = await self.aeroapi.get_flight(flight_number, date)

        return response
```

---

## Cost Tracking

### Cost Dimensions

We track costs across multiple dimensions:

| Dimension | Description | Use Case |
|-----------|-------------|----------|
| **Per Tenant** | Total cost for each customer | Billing, profitability |
| **Per Conversation** | Cost of each support interaction | Efficiency metrics |
| **Per Agent** | Cost by agent type | Optimization targets |
| **Per Model** | Cost by LLM model | Model selection decisions |
| **Per Tool** | Cost of tool executions | Tool optimization |
| **Per Channel** | Cost by voice/chat/email | Channel strategy |

### Cost Aggregation

```python
# app/services/analytics.py

from langfuse import Langfuse

class CostAnalytics:
    def __init__(self):
        self.langfuse = Langfuse()

    async def get_tenant_costs(
        self,
        tenant_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> TenantCostReport:
        """
        Get cost breakdown for a tenant.
        """

        # Query Langfuse for traces with tenant tag
        traces = self.langfuse.get_traces(
            tags=[tenant_id],
            from_timestamp=start_date,
            to_timestamp=end_date
        )

        # Aggregate costs
        total_cost = sum(t.total_cost or 0 for t in traces)
        conversation_count = len(traces)

        # Breakdown by model
        model_costs = defaultdict(float)
        for trace in traces:
            for observation in trace.observations:
                if observation.type == "GENERATION":
                    model_costs[observation.model] += observation.calculated_total_cost or 0

        # Breakdown by agent
        agent_costs = defaultdict(float)
        for trace in traces:
            agent = trace.metadata.get("agent", "unknown")
            agent_costs[agent] += trace.total_cost or 0

        return TenantCostReport(
            tenant_id=tenant_id,
            period={"start": start_date, "end": end_date},
            total_cost=total_cost,
            conversation_count=conversation_count,
            cost_per_conversation=total_cost / max(conversation_count, 1),
            by_model=dict(model_costs),
            by_agent=dict(agent_costs)
        )

    async def get_cost_trends(
        self,
        tenant_id: str,
        days: int = 30
    ) -> List[DailyCost]:
        """
        Get daily cost trends for a tenant.
        """

        daily_costs = []

        for day_offset in range(days):
            date = datetime.utcnow() - timedelta(days=day_offset)
            start = date.replace(hour=0, minute=0, second=0)
            end = date.replace(hour=23, minute=59, second=59)

            traces = self.langfuse.get_traces(
                tags=[tenant_id],
                from_timestamp=start,
                to_timestamp=end
            )

            daily_costs.append(DailyCost(
                date=date.date(),
                total_cost=sum(t.total_cost or 0 for t in traces),
                conversation_count=len(traces)
            ))

        return daily_costs
```

### Cost Alerts

```python
# app/services/alerts.py

@dataclass
class CostAlert:
    name: str
    condition: Callable[[CostMetrics], bool]
    severity: str
    message: str

COST_ALERTS = [
    CostAlert(
        name="daily_budget_exceeded",
        condition=lambda m: m.daily_cost > m.daily_budget,
        severity="critical",
        message="Daily cost budget exceeded"
    ),
    CostAlert(
        name="cost_per_conversation_high",
        condition=lambda m: m.cost_per_conversation > 0.50,  # $0.50 per conversation
        severity="warning",
        message="Cost per conversation exceeds $0.50"
    ),
    CostAlert(
        name="token_usage_spike",
        condition=lambda m: m.hourly_tokens > m.avg_hourly_tokens * 2,
        severity="warning",
        message="Token usage spike detected (2x normal)"
    ),
    CostAlert(
        name="expensive_model_overuse",
        condition=lambda m: m.opus_percentage > 0.1,  # More than 10% using Opus
        severity="info",
        message="High usage of expensive models"
    )
]
```

### Cost Optimization Strategies

```python
# app/core/cost_optimization.py

class CostOptimizer:
    """
    Strategies to reduce LLM costs while maintaining quality.
    """

    # 1. Model routing based on complexity
    async def select_model(self, task: str, complexity: str) -> str:
        """Route to appropriate model based on task complexity."""

        MODEL_ROUTING = {
            "sentiment_analysis": "google/gemini-2.5-flash",  # Fast, cheap
            "simple_query": "google/gemini-2.5-flash",
            "complex_reasoning": "google/gemini-3-flash-preview",
            "complaints_handling": "google/gemini-3-flash-preview",  # Needs empathy
            "summarization": "google/gemini-2.5-flash",
            "embedding": "openai/text-embedding-3-small"
        }

        return MODEL_ROUTING.get(task, "google/gemini-2.5-flash")

    # 2. Response caching
    async def get_cached_response(self, query_hash: str) -> Optional[str]:
        """Check cache for similar queries (FAQ-type questions)."""
        return await self.cache.get(f"response:{query_hash}")

    async def cache_response(self, query_hash: str, response: str, ttl: int = 300):
        """Cache response for similar future queries."""
        await self.cache.set(f"response:{query_hash}", response, ttl=ttl)

    # 3. Prompt optimization
    def optimize_prompt(self, prompt: str, context: str) -> str:
        """Reduce token count while preserving meaning."""

        # Truncate conversation history to last N messages
        # Remove redundant instructions
        # Compress verbose context

        return optimized_prompt

    # 4. Batch processing for non-real-time tasks
    async def batch_process(self, items: List[dict], task: str) -> List[dict]:
        """Process multiple items in single LLM call when possible."""

        # Combine items into single prompt
        # Process together
        # Split results

        return results
```

---

## Performance Monitoring

### Key Metrics

| Metric | Description | Target | Alert Threshold |
|--------|-------------|--------|-----------------|
| **LLM Latency (p50)** | Median response time | < 1.5s | > 3s |
| **LLM Latency (p95)** | 95th percentile | < 3s | > 5s |
| **Tool Latency (p95)** | External API calls | < 500ms | > 2s |
| **End-to-End Latency** | Total message processing | < 3s | > 5s |
| **Error Rate** | Failed LLM calls | < 1% | > 5% |
| **Token Efficiency** | Output/Input ratio | 0.1-0.3 | > 0.5 |

### Latency Tracking

```python
# Automatic via Langfuse decorators

@observe(name="agent_execution")
async def execute_agent(self, message: Message) -> Response:
    """
    Langfuse automatically tracks:
    - Start time
    - End time
    - Duration
    - Nested span durations
    """

    # 1. LLM reasoning call (tracked)
    reasoning = await self.llm.complete(...)

    # 2. Tool calls (tracked)
    for tool_call in reasoning.tool_calls:
        result = await self.execute_tool(tool_call)

    # 3. Response generation (tracked)
    response = await self.llm.complete(...)

    return response
```

### Dashboard Queries

```python
# Langfuse dashboard custom queries

# Average cost per conversation by tenant
SELECT
    metadata->>'tenant_id' as tenant,
    AVG(total_cost) as avg_cost,
    COUNT(*) as conversations
FROM traces
WHERE timestamp > NOW() - INTERVAL '7 days'
GROUP BY tenant
ORDER BY avg_cost DESC;

# Latency percentiles by agent
SELECT
    metadata->>'agent' as agent,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY latency) as p50,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latency) as p95,
    PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY latency) as p99
FROM observations
WHERE type = 'SPAN' AND name = 'agent_execution'
GROUP BY agent;

# Token usage trends
SELECT
    DATE_TRUNC('hour', timestamp) as hour,
    SUM(usage->>'input_tokens')::int as input_tokens,
    SUM(usage->>'output_tokens')::int as output_tokens,
    SUM(calculated_total_cost) as cost
FROM observations
WHERE type = 'GENERATION'
GROUP BY hour
ORDER BY hour;
```

---

## Prompt Management

### Using Langfuse Prompt Management

```python
# app/agents/prompts.py

from langfuse import Langfuse

class PromptManager:
    def __init__(self):
        self.langfuse = Langfuse()

    async def get_prompt(
        self,
        name: str,
        version: Optional[str] = None,
        variables: dict = None
    ) -> str:
        """
        Fetch prompt from Langfuse with variable substitution.
        """

        # Fetch prompt (latest or specific version)
        prompt = self.langfuse.get_prompt(
            name=name,
            version=version,  # None = latest production version
            type="text"
        )

        # Compile with variables
        compiled = prompt.compile(**variables) if variables else prompt.prompt

        return compiled

    async def get_agent_prompt(
        self,
        agent_type: str,
        tenant: TenantConfig,
        customer: Optional[CustomerProfile] = None
    ) -> str:
        """
        Get agent prompt with tenant customization.
        """

        variables = {
            "company_name": tenant.name,
            "company_type": tenant.type,
            "support_email": tenant.config.support_email,
            "current_date": datetime.now().strftime("%B %d, %Y"),
            "max_compensation": tenant.config.policies.max_auto_compensation
        }

        if customer:
            variables["customer_name"] = f"{customer.first_name} {customer.last_name}"
            variables["loyalty_tier"] = customer.loyalty_tier or "Standard"

        return await self.get_prompt(
            name=f"agent_{agent_type}",
            variables=variables
        )
```

### Prompt Versioning Workflow

```
┌─────────────────────────────────────────────────────────────────────┐
│                     PROMPT DEVELOPMENT WORKFLOW                      │
│                                                                      │
│   1. DRAFT                                                          │
│      └── Create/edit prompt in Langfuse UI                         │
│          └── Test with playground                                   │
│                                                                      │
│   2. STAGING                                                        │
│      └── Deploy to "staging" label                                 │
│          └── Test with 10% of traffic                              │
│              └── Monitor metrics (resolution rate, cost)           │
│                                                                      │
│   3. PRODUCTION                                                     │
│      └── Promote to "production" label                             │
│          └── Full rollout                                          │
│              └── Continue monitoring                               │
│                                                                      │
│   4. ROLLBACK (if needed)                                          │
│      └── Revert to previous version instantly                      │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Evaluations & Quality

### Automated Scoring

```python
# app/services/evaluation.py

class ConversationEvaluator:
    """
    Automatically score conversations for quality.
    """

    async def evaluate(self, trace_id: str) -> List[Score]:
        """Run all evaluations on a conversation trace."""

        scores = []

        # 1. Resolution score
        resolution = await self.evaluate_resolution(trace_id)
        scores.append(Score(name="resolution", value=resolution))

        # 2. Efficiency score (fewer messages = better)
        efficiency = await self.evaluate_efficiency(trace_id)
        scores.append(Score(name="efficiency", value=efficiency))

        # 3. Cost efficiency
        cost_efficiency = await self.evaluate_cost_efficiency(trace_id)
        scores.append(Score(name="cost_efficiency", value=cost_efficiency))

        # 4. Hallucination check (LLM-as-judge)
        hallucination = await self.check_hallucination(trace_id)
        scores.append(Score(name="no_hallucination", value=hallucination))

        # Push scores to Langfuse
        for score in scores:
            self.langfuse.score(
                trace_id=trace_id,
                name=score.name,
                value=score.value
            )

        return scores

    async def check_hallucination(self, trace_id: str) -> float:
        """
        Use LLM to check if agent hallucinated information.
        """

        trace = self.langfuse.get_trace(trace_id)

        # Extract agent responses and tool results
        agent_claims = extract_claims(trace)
        tool_data = extract_tool_results(trace)

        # Ask LLM to verify claims against tool data
        verification = await self.llm.complete(
            model="gpt-4o-mini",
            messages=[{
                "role": "user",
                "content": f"""
                Verify if the agent's claims are supported by the tool data.

                Agent claims:
                {agent_claims}

                Tool data (ground truth):
                {tool_data}

                Return a score from 0 to 1 where:
                - 1.0 = All claims supported by data
                - 0.5 = Some claims unsupported
                - 0.0 = Major hallucinations

                Return only the numeric score.
                """
            }]
        )

        return float(verification.content.strip())
```

### Quality Dashboards

| Dashboard | Metrics | Purpose |
|-----------|---------|---------|
| **Resolution Quality** | Resolution rate, escalation rate, repeat contacts | Effectiveness |
| **Response Quality** | Hallucination rate, policy compliance | Accuracy |
| **Efficiency** | Messages per resolution, cost per resolution | Optimization |
| **Customer Experience** | Sentiment trends, satisfaction scores | CX monitoring |

---

## Self-Hosting Langfuse

### Docker Deployment

```yaml
# docker-compose.langfuse.yml

version: '3.8'

services:
  langfuse:
    image: langfuse/langfuse:latest
    ports:
      - "3000:3000"
    environment:
      - DATABASE_URL=postgresql://user:pass@postgres:5432/langfuse
      - NEXTAUTH_SECRET=${LANGFUSE_AUTH_SECRET}
      - NEXTAUTH_URL=https://langfuse.yourdomain.com
      - SALT=${LANGFUSE_SALT}
    depends_on:
      - postgres

  postgres:
    image: postgres:16
    volumes:
      - langfuse_data:/var/lib/postgresql/data
    environment:
      - POSTGRES_USER=user
      - POSTGRES_PASSWORD=pass
      - POSTGRES_DB=langfuse

volumes:
  langfuse_data:
```

### Why Self-Host?

| Reason | Benefit |
|--------|---------|
| **Data Privacy** | Conversation data stays on your infrastructure |
| **Compliance** | Meet regulatory requirements (GDPR, SOC2) |
| **Cost Control** | No per-observation fees at scale |
| **Customization** | Extend with custom dashboards |
| **Latency** | Lower latency for high-volume tracing |

---

## Configuration

### Environment Variables

```bash
# .env

# Langfuse Configuration
LANGFUSE_PUBLIC_KEY=pk-lf-xxx
LANGFUSE_SECRET_KEY=sk-lf-xxx
LANGFUSE_HOST=https://cloud.langfuse.com  # Or self-hosted URL

# Cost Tracking
COST_ALERT_DAILY_BUDGET=100.00  # USD
COST_ALERT_PER_CONVERSATION=0.50  # USD

# Sampling (for high-volume)
LANGFUSE_SAMPLE_RATE=1.0  # 1.0 = trace everything, 0.1 = 10% sampling
```

### Tenant-Level Configuration

```python
@dataclass
class TenantObservabilityConfig:
    """Per-tenant observability settings."""

    # Cost limits
    daily_budget: float = 100.0
    cost_per_conversation_alert: float = 0.50

    # Tracing
    trace_enabled: bool = True
    sample_rate: float = 1.0  # Can reduce for high-volume tenants

    # Retention
    trace_retention_days: int = 90

    # Alerts
    alert_email: str = None
    alert_slack_webhook: str = None
```

---

## Summary

### Langfuse Provides

1. **Complete Visibility** - Every LLM call, tool execution, and agent decision is traced
2. **Cost Control** - Real-time cost tracking with alerts and budgets
3. **Quality Monitoring** - Automated evaluations catch hallucinations and policy violations
4. **Prompt Management** - Version, test, and deploy prompts without code changes
5. **Self-Hosting Option** - Full data control for compliance requirements

### Implementation Checklist

- [ ] Set up Langfuse (cloud or self-hosted)
- [ ] Integrate SDK into conversation service
- [ ] Configure model pricing for cost tracking
- [ ] Set up automated evaluations
- [ ] Create dashboards for key metrics
- [ ] Configure alerts for cost and quality thresholds
- [ ] Migrate prompts to Langfuse management
- [ ] Set up prompt A/B testing workflow
