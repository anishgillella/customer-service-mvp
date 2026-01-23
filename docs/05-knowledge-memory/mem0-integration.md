# Mem0 Integration

## Overview

Mem0 provides long-term memory for AI agents, enabling personalized customer interactions across sessions. It remembers customer preferences, past issues, and interaction history.

---

## Why Mem0?

| Feature | Without Memory | With Mem0 |
|---------|---------------|-----------|
| Preferences | Ask every time | "I see you usually prefer window seats" |
| Past Issues | No context | "I notice you had a delayed flight last month" |
| Repeat Contacts | Start fresh | Continue where you left off |
| Personalization | Generic responses | Tailored to customer history |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            MEM0 INTEGRATION                                  │
│                                                                              │
│   ┌───────────────────────────────────────────────────────────────────┐    │
│   │                     MEMORY LIFECYCLE                               │    │
│   │                                                                    │    │
│   │   Conversation ──► Extract Facts ──► Store ──► Retrieve ──► Use  │    │
│   │                                                                    │    │
│   └───────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│   ┌───────────────────────────────────────────────────────────────────┐    │
│   │                     MEMORY TYPES                                   │    │
│   │                                                                    │    │
│   │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │    │
│   │   │ PREFERENCES │  │   ISSUES    │  │  CONTEXT    │              │    │
│   │   │             │  │             │  │             │              │    │
│   │   │ • Seat      │  │ • Past      │  │ • Recent    │              │    │
│   │   │ • Meal      │  │   complaints│  │   bookings  │              │    │
│   │   │ • Contact   │  │ • Lost bags │  │ • Last      │              │    │
│   │   │   method    │  │ • Delays    │  │   interaction│             │    │
│   │   └─────────────┘  └─────────────┘  └─────────────┘              │    │
│   │                                                                    │    │
│   └───────────────────────────────────────────────────────────────────┘    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Mem0 Client Setup

### Configuration

```python
from mem0 import MemoryClient

class Mem0Service:
    """
    Service for managing customer memories.
    """

    def __init__(
        self,
        api_key: str,
        org_id: str
    ):
        self.client = MemoryClient(api_key=api_key)
        self.org_id = org_id

    def _build_user_id(self, tenant_id: str, customer_id: str) -> str:
        """
        Build unique user ID combining tenant and customer.
        Ensures tenant isolation.
        """
        return f"{tenant_id}:{customer_id}"
```

### Adding Memories

```python
async def add_memory(
    self,
    tenant_id: str,
    customer_id: str,
    content: str,
    metadata: Optional[Dict[str, Any]] = None
) -> MemoryAddResult:
    """
    Add a new memory for a customer.

    Args:
        tenant_id: Tenant identifier
        customer_id: Customer identifier
        content: Natural language description of what to remember
        metadata: Additional structured data

    Returns:
        Memory addition result
    """

    user_id = self._build_user_id(tenant_id, customer_id)

    result = self.client.add(
        messages=[{"role": "user", "content": content}],
        user_id=user_id,
        metadata={
            "tenant_id": tenant_id,
            "customer_id": customer_id,
            **(metadata or {})
        }
    )

    return MemoryAddResult(
        success=True,
        memory_ids=[m.get("id") for m in result.get("results", [])]
    )
```

### Retrieving Memories

```python
async def get_memories(
    self,
    tenant_id: str,
    customer_id: str,
    query: Optional[str] = None,
    limit: int = 10
) -> List[Memory]:
    """
    Retrieve memories for a customer.

    Args:
        tenant_id: Tenant identifier
        customer_id: Customer identifier
        query: Optional search query to filter memories
        limit: Maximum memories to return

    Returns:
        List of relevant memories
    """

    user_id = self._build_user_id(tenant_id, customer_id)

    if query:
        # Semantic search for relevant memories
        result = self.client.search(
            query=query,
            user_id=user_id,
            limit=limit
        )
    else:
        # Get all memories
        result = self.client.get_all(
            user_id=user_id,
            limit=limit
        )

    return [
        Memory(
            id=m.get("id"),
            content=m.get("memory"),
            created_at=m.get("created_at"),
            metadata=m.get("metadata", {})
        )
        for m in result.get("results", [])
    ]
```

---

## Memory Extraction

### Automatic Extraction from Conversations

```python
class MemoryExtractor:
    """
    Extracts memorable facts from conversations.
    """

    def __init__(self, llm_client: OpenRouterClient):
        self.llm = llm_client

    async def extract_memories(
        self,
        conversation: Conversation,
        customer_id: str
    ) -> List[MemoryItem]:
        """
        Extract memorable information from a conversation.
        """

        # Build conversation text
        conversation_text = "\n".join([
            f"{msg.role}: {msg.content}"
            for msg in conversation.messages
        ])

        # Use LLM to extract memorable facts
        prompt = f"""Analyze this customer support conversation and extract any facts worth remembering about the customer for future interactions.

Conversation:
{conversation_text}

Extract:
1. Preferences (seat preference, meal preference, contact preference)
2. Important past experiences (delays, lost bags, complaints)
3. Personal context (traveling with family, business traveler, frequent flyer)
4. Any explicit requests for future ("please remember I prefer...", "next time...")

Return a JSON array of memories, each with:
- "type": "preference" | "issue" | "context" | "request"
- "content": Natural language description
- "importance": "high" | "medium" | "low"

Only extract genuinely useful information. Return empty array if nothing notable."""

        response = await self.llm.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )

        memories = json.loads(response.choices[0].message.content)

        return [
            MemoryItem(
                type=m["type"],
                content=m["content"],
                importance=m["importance"]
            )
            for m in memories.get("memories", [])
        ]
```

### Memory Types

```python
@dataclass
class MemoryItem:
    type: MemoryType
    content: str
    importance: str

class MemoryType(Enum):
    PREFERENCE = "preference"      # Customer preferences
    ISSUE = "issue"               # Past problems
    CONTEXT = "context"           # Personal context
    REQUEST = "request"           # Explicit requests
    BOOKING = "booking"           # Booking history
    LOYALTY = "loyalty"           # Loyalty info
```

---

## Using Memories in Conversations

### Loading Context

```python
async def load_customer_context(
    mem0: Mem0Service,
    tenant_id: str,
    customer_id: str,
    current_topic: Optional[str] = None
) -> CustomerContext:
    """
    Load customer memories and context for conversation.
    """

    # Get all memories
    all_memories = await mem0.get_memories(
        tenant_id=tenant_id,
        customer_id=customer_id,
        limit=20
    )

    # If there's a current topic, also search for relevant memories
    relevant_memories = []
    if current_topic:
        relevant_memories = await mem0.get_memories(
            tenant_id=tenant_id,
            customer_id=customer_id,
            query=current_topic,
            limit=5
        )

    # Organize memories by type
    preferences = [m for m in all_memories if "prefer" in m.content.lower()]
    past_issues = [m for m in all_memories if m.metadata.get("type") == "issue"]
    context = [m for m in all_memories if m.metadata.get("type") == "context"]

    return CustomerContext(
        preferences=preferences,
        past_issues=past_issues,
        context=context,
        relevant=relevant_memories
    )
```

### Injecting into Agent Context

```python
def build_memory_context(customer_context: CustomerContext) -> str:
    """
    Build memory context string for agent prompt.
    """

    sections = []

    if customer_context.preferences:
        pref_text = "\n".join([f"- {m.content}" for m in customer_context.preferences])
        sections.append(f"**Customer Preferences:**\n{pref_text}")

    if customer_context.past_issues:
        issue_text = "\n".join([f"- {m.content}" for m in customer_context.past_issues])
        sections.append(f"**Past Issues (handle sensitively):**\n{issue_text}")

    if customer_context.relevant:
        rel_text = "\n".join([f"- {m.content}" for m in customer_context.relevant])
        sections.append(f"**Relevant History:**\n{rel_text}")

    if not sections:
        return "No prior history with this customer."

    return "\n\n".join(sections)
```

### Example Agent Prompt Injection

```python
AGENT_SYSTEM_PROMPT = """You are a customer support agent for {airline}.

{memory_context}

Use the customer history above to:
- Reference their preferences when relevant
- Acknowledge past issues sensitively
- Provide personalized service
- Don't repeatedly mention things you've remembered - use naturally

Current conversation:
"""
```

---

## Storing Memories Post-Conversation

### End-of-Conversation Processing

```python
async def process_conversation_end(
    conversation: Conversation,
    mem0: Mem0Service,
    extractor: MemoryExtractor
):
    """
    Extract and store memories after conversation ends.
    """

    if not conversation.customer_id:
        # Anonymous conversation, can't store memories
        return

    # Extract memorable facts
    memories = await extractor.extract_memories(
        conversation=conversation,
        customer_id=conversation.customer_id
    )

    # Store each memory
    for memory in memories:
        if memory.importance in ["high", "medium"]:
            await mem0.add_memory(
                tenant_id=str(conversation.tenant_id),
                customer_id=str(conversation.customer_id),
                content=memory.content,
                metadata={
                    "type": memory.type.value,
                    "importance": memory.importance,
                    "source_conversation": str(conversation.id),
                    "extracted_at": datetime.utcnow().isoformat()
                }
            )

    # Also store conversation summary
    summary = await generate_conversation_summary(conversation)
    await mem0.add_memory(
        tenant_id=str(conversation.tenant_id),
        customer_id=str(conversation.customer_id),
        content=f"Conversation on {conversation.started_at.strftime('%B %d, %Y')}: {summary}",
        metadata={
            "type": "conversation_summary",
            "conversation_id": str(conversation.id)
        }
    )
```

---

## AI Agent Tool

### Remember Preference Tool

```python
@tool(name="remember_preference")
async def remember_preference(
    preference_type: str,
    preference_value: str
) -> Dict[str, Any]:
    """
    Remember a customer preference for future interactions.

    Use this when a customer explicitly states a preference or
    when you learn something important about them.

    Args:
        preference_type: Type of preference (seat, meal, contact, etc.)
        preference_value: The preference value

    Returns:
        Confirmation that preference was stored
    """

    customer_id = get_current_customer_id()
    if not customer_id:
        return {
            "success": False,
            "message": "Cannot store preference - customer not identified"
        }

    mem0 = get_mem0_service()
    content = f"Customer prefers {preference_type}: {preference_value}"

    await mem0.add_memory(
        tenant_id=get_current_tenant_id(),
        customer_id=customer_id,
        content=content,
        metadata={"type": "preference", "preference_type": preference_type}
    )

    return {
        "success": True,
        "message": f"I'll remember that you prefer {preference_value} for {preference_type}."
    }
```

### Recall Memories Tool

```python
@tool(name="recall_customer_history")
async def recall_customer_history(
    topic: Optional[str] = None
) -> Dict[str, Any]:
    """
    Recall what we know about the current customer.

    Use this at the start of conversations or when context would be helpful.

    Args:
        topic: Optional topic to focus memory search on

    Returns:
        Customer history and preferences
    """

    customer_id = get_current_customer_id()
    if not customer_id:
        return {
            "success": True,
            "found": False,
            "message": "Customer not identified - no history available"
        }

    mem0 = get_mem0_service()
    memories = await mem0.get_memories(
        tenant_id=get_current_tenant_id(),
        customer_id=customer_id,
        query=topic,
        limit=10
    )

    if not memories:
        return {
            "success": True,
            "found": False,
            "message": "No prior interaction history with this customer"
        }

    return {
        "success": True,
        "found": True,
        "memories": [
            {
                "content": m.content,
                "type": m.metadata.get("type", "general"),
                "date": m.created_at
            }
            for m in memories
        ],
        "message": f"Found {len(memories)} memories about this customer"
    }
```

---

## Privacy & Data Management

### Memory Deletion

```python
async def delete_customer_memories(
    mem0: Mem0Service,
    tenant_id: str,
    customer_id: str
):
    """
    Delete all memories for a customer (GDPR right to be forgotten).
    """

    user_id = mem0._build_user_id(tenant_id, customer_id)
    mem0.client.delete_all(user_id=user_id)
```

### Memory Retention Policy

```python
async def cleanup_old_memories(
    mem0: Mem0Service,
    tenant_id: str,
    retention_days: int = 365
):
    """
    Remove memories older than retention period.
    """

    cutoff = datetime.utcnow() - timedelta(days=retention_days)

    # Get all customers for tenant
    customers = await get_tenant_customers(tenant_id)

    for customer in customers:
        memories = await mem0.get_memories(
            tenant_id=tenant_id,
            customer_id=str(customer.id),
            limit=1000
        )

        for memory in memories:
            created = datetime.fromisoformat(memory.created_at)
            if created < cutoff:
                mem0.client.delete(memory_id=memory.id)
```

---

## Example Interaction

### Before Memory Integration

```
Customer: I need to change my flight
Agent: Sure, I can help with that. What's your booking reference?
Customer: ABC123
Agent: Found it. What would you like to change?
Customer: Move to tomorrow. Window seat please.
Agent: Done. Anything else?
Customer: No thanks.
```

### After Memory Integration

```
Customer: I need to change my flight
Agent: Hi John! I can help with that. I see you're on flight AA123 tomorrow.
       What would you like to change?
Customer: Move to Thursday please
Agent: Got it. I've found a Thursday flight and assigned you seat 14A -
       a window seat since I know you prefer those. The fare difference
       is $50. Would you like to proceed?
Customer: Perfect, yes please.
Agent: Done! I've also noted your window seat preference for future bookings.
       Have a great trip!
```
