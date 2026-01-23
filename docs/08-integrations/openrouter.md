# OpenRouter Integration

## Overview

OpenRouter provides a unified API gateway to access multiple LLM providers (OpenAI, Anthropic, Google, etc.) through a single interface. This simplifies model management, enables fallbacks, and provides cost tracking.

---

## Why OpenRouter?

| Benefit | Description |
|---------|-------------|
| **Single API** | One integration for all LLM providers |
| **Model Switching** | Easy switching between models |
| **Fallback** | Automatic failover if a provider is down |
| **Cost Tracking** | Built-in usage and cost monitoring |
| **Rate Limiting** | Managed rate limits across providers |

---

## Configuration

### Environment Variables

```bash
# .env
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxx
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1

# Default models
DEFAULT_CHAT_MODEL=google/gemini-3-flash-preview
DEFAULT_FAST_MODEL=google/gemini-2.5-flash
DEFAULT_EMBEDDING_MODEL=openai/text-embedding-3-small
```

### Client Setup

```python
from openai import AsyncOpenAI

class OpenRouterClient:
    """
    OpenRouter API client.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://openrouter.ai/api/v1",
        default_model: str = "google/gemini-3-flash-preview"
    ):
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            default_headers={
                "HTTP-Referer": "https://humoniq.ai",
                "X-Title": "Humoniq AI Contact Center"
            }
        )
        self.default_model = default_model

    @property
    def chat(self):
        return self.client.chat

    @property
    def embeddings(self):
        return self.client.embeddings


# Initialize
openrouter = OpenRouterClient(
    api_key=settings.OPENROUTER_API_KEY
)
```

---

## Model Selection

### Models by Use Case

| Use Case | Model | Reasoning |
|----------|-------|-----------|
| **Agent Reasoning** | `google/gemini-3-flash-preview` | Fast inference, strong tool use, cost-effective |
| **Response Generation** | `google/gemini-3-flash-preview` | Natural, empathetic responses |
| **Quick Classification** | `google/gemini-2.5-flash` | Ultra-fast, very cost-effective |
| **Sentiment Analysis** | `google/gemini-2.5-flash` | Good accuracy, low latency |
| **Summarization** | `google/gemini-2.5-flash` | Efficient for summaries |
| **Embeddings** | `openai/text-embedding-3-small` | Good quality, low cost |

### Model Configuration

```python
@dataclass
class ModelConfig:
    """Configuration for different model uses."""

    # Primary models (Google Gemini via OpenRouter)
    agent_model: str = "google/gemini-3-flash-preview"
    agent_temperature: float = 0.7
    agent_max_tokens: int = 1000

    # Fast tasks
    fast_model: str = "google/gemini-2.5-flash"
    fast_temperature: float = 0.3
    fast_max_tokens: int = 500

    # Embeddings
    embedding_model: str = "openai/text-embedding-3-small"
    embedding_dimensions: int = 1536

    # Fallbacks
    fallback_models: List[str] = field(default_factory=lambda: [
        "google/gemini-2.5-flash",
        "anthropic/claude-3.5-sonnet"
    ])
```

---

## API Usage

### Chat Completions

```python
async def generate_response(
    self,
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.7,
    max_tokens: int = 1000,
    tools: Optional[List[Dict]] = None
) -> ChatCompletion:
    """Generate chat completion via OpenRouter."""

    try:
        response = await self.client.chat.completions.create(
            model=model or self.default_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            tools=tools
        )
        return response

    except Exception as e:
        # Try fallback
        return await self._try_fallback(messages, temperature, max_tokens, tools)

async def _try_fallback(
    self,
    messages: List[Dict[str, str]],
    temperature: float,
    max_tokens: int,
    tools: Optional[List[Dict]]
) -> ChatCompletion:
    """Try fallback models if primary fails."""

    for fallback_model in self.config.fallback_models:
        try:
            return await self.client.chat.completions.create(
                model=fallback_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                tools=tools
            )
        except Exception:
            continue

    raise LLMUnavailableError("All models failed")
```

### Tool Calling

```python
async def call_with_tools(
    self,
    messages: List[Dict[str, str]],
    tools: List[Tool],
    tool_executor: Callable
) -> AgentResponse:
    """Execute agent with tool calling loop."""

    tool_schemas = [tool.to_openai_schema() for tool in tools]

    while True:
        response = await self.client.chat.completions.create(
            model=self.config.agent_model,
            messages=messages,
            tools=tool_schemas,
            tool_choice="auto"
        )

        message = response.choices[0].message

        # Check if model wants to call tools
        if not message.tool_calls:
            # No more tools, return final response
            return AgentResponse(
                content=message.content,
                tool_calls=[]
            )

        # Execute tool calls
        messages.append(message.model_dump())

        for tool_call in message.tool_calls:
            result = await tool_executor(
                tool_call.function.name,
                json.loads(tool_call.function.arguments)
            )

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(result)
            })
```

### Embeddings

```python
async def generate_embeddings(
    self,
    texts: List[str],
    model: Optional[str] = None
) -> List[List[float]]:
    """Generate embeddings for texts."""

    response = await self.client.embeddings.create(
        model=model or self.config.embedding_model,
        input=texts
    )

    return [item.embedding for item in response.data]
```

---

## Error Handling

### Retry Logic

```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

class RetryableError(Exception):
    """Error that should be retried."""
    pass

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type(RetryableError)
)
async def call_with_retry(
    client: OpenRouterClient,
    **kwargs
) -> ChatCompletion:
    """Call OpenRouter with retry logic."""

    try:
        return await client.chat.completions.create(**kwargs)

    except RateLimitError:
        raise RetryableError("Rate limited, retrying...")

    except APIConnectionError:
        raise RetryableError("Connection error, retrying...")

    except APIError as e:
        if e.status_code >= 500:
            raise RetryableError("Server error, retrying...")
        raise  # Don't retry 4xx errors
```

### Error Types

| Error | Handling |
|-------|----------|
| `RateLimitError` | Wait and retry with backoff |
| `APIConnectionError` | Retry, then fallback |
| `InvalidRequestError` | Log and return graceful error |
| `AuthenticationError` | Alert admin, don't retry |
| `InternalServerError` | Retry with fallback model |

---

## Cost Management

### Tracking Usage

```python
class UsageTracker:
    """Tracks OpenRouter usage and costs."""

    async def track_request(
        self,
        tenant_id: UUID,
        model: str,
        input_tokens: int,
        output_tokens: int,
        conversation_id: Optional[UUID] = None
    ):
        """Track a single request."""

        cost = self._calculate_cost(model, input_tokens, output_tokens)

        await self.db.insert(LLMUsage(
            id=uuid4(),
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
            created_at=datetime.utcnow()
        ))

    def _calculate_cost(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int
    ) -> Decimal:
        """Calculate cost based on model pricing."""

        # Pricing per 1M tokens (via OpenRouter)
        # Note: Check OpenRouter for current pricing
        PRICING = {
            "google/gemini-3-flash-preview": {
                "input": 0.10,
                "output": 0.40
            },
            "google/gemini-2.5-flash": {
                "input": 0.075,
                "output": 0.30
            },
            "anthropic/claude-3.5-sonnet": {
                "input": 3.00,
                "output": 15.00
            }
        }

        pricing = PRICING.get(model, {"input": 1.00, "output": 3.00})

        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]

        return Decimal(str(input_cost + output_cost))

    async def get_usage_summary(
        self,
        tenant_id: UUID,
        start: datetime,
        end: datetime
    ) -> UsageSummary:
        """Get usage summary for tenant."""

        query = """
        SELECT
            model,
            SUM(input_tokens) as total_input,
            SUM(output_tokens) as total_output,
            SUM(cost_usd) as total_cost,
            COUNT(*) as request_count
        FROM llm_usage
        WHERE tenant_id = :tenant_id
          AND created_at BETWEEN :start AND :end
        GROUP BY model
        """

        results = await self.db.execute(query, {
            "tenant_id": tenant_id,
            "start": start,
            "end": end
        })

        return UsageSummary(
            by_model=results.fetchall(),
            total_cost=sum(r.total_cost for r in results)
        )
```

---

## Testing

### Mock Client for Tests

```python
class MockOpenRouterClient:
    """Mock client for testing."""

    def __init__(self, responses: Dict[str, str]):
        self.responses = responses
        self.call_log = []

    async def generate_response(
        self,
        messages: List[Dict],
        **kwargs
    ) -> ChatCompletion:
        """Return mock response."""

        self.call_log.append({
            "messages": messages,
            "kwargs": kwargs
        })

        # Find matching mock response
        last_message = messages[-1]["content"]
        response_text = self.responses.get(
            last_message,
            "Mock response"
        )

        return MockChatCompletion(
            content=response_text,
            model=kwargs.get("model", "mock-model"),
            usage=MockUsage(input_tokens=100, output_tokens=50)
        )


# In tests
@pytest.fixture
def mock_openrouter():
    return MockOpenRouterClient({
        "What's my flight status?": "Your flight AA123 is on time.",
        "Cancel my booking": "I've cancelled your booking. Refund processing."
    })
```
