# Mem0 Integration

## Overview

Mem0 provides persistent memory for AI agents, enabling personalized customer interactions across sessions. It stores and retrieves customer preferences, past interactions, and contextual information.

---

## Configuration

```python
# .env
MEM0_API_KEY=m0-xxxxxxxxxxxxxxxxxxxx
MEM0_ORG_ID=org_xxxxxxxxxxxx
```

---

## Client Setup

```python
from mem0 import MemoryClient

class Mem0Service:
    """
    Mem0 memory service for customer personalization.
    """

    def __init__(self, api_key: str, org_id: str):
        self.client = MemoryClient(api_key=api_key)
        self.org_id = org_id

    def _user_id(self, tenant_id: str, customer_id: str) -> str:
        """Build unique user ID for tenant isolation."""
        return f"{tenant_id}:{customer_id}"
```

---

## Core Operations

### Adding Memories

```python
async def add_memory(
    self,
    tenant_id: str,
    customer_id: str,
    content: str,
    metadata: Optional[Dict] = None
) -> MemoryResult:
    """
    Add a memory for a customer.

    Args:
        tenant_id: Tenant identifier
        customer_id: Customer identifier
        content: Natural language memory content
        metadata: Additional structured data

    Returns:
        Result with memory IDs
    """

    user_id = self._user_id(tenant_id, customer_id)

    result = self.client.add(
        messages=[
            {"role": "user", "content": content}
        ],
        user_id=user_id,
        metadata={
            "tenant_id": tenant_id,
            "customer_id": customer_id,
            "timestamp": datetime.utcnow().isoformat(),
            **(metadata or {})
        }
    )

    return MemoryResult(
        success=True,
        memory_ids=[m["id"] for m in result.get("results", [])]
    )
```

### Retrieving Memories

```python
async def get_all_memories(
    self,
    tenant_id: str,
    customer_id: str,
    limit: int = 20
) -> List[Memory]:
    """Get all memories for a customer."""

    user_id = self._user_id(tenant_id, customer_id)

    result = self.client.get_all(
        user_id=user_id,
        limit=limit
    )

    return [
        Memory(
            id=m["id"],
            content=m["memory"],
            created_at=m.get("created_at"),
            metadata=m.get("metadata", {})
        )
        for m in result.get("results", [])
    ]


async def search_memories(
    self,
    tenant_id: str,
    customer_id: str,
    query: str,
    limit: int = 5
) -> List[Memory]:
    """Search memories semantically."""

    user_id = self._user_id(tenant_id, customer_id)

    result = self.client.search(
        query=query,
        user_id=user_id,
        limit=limit
    )

    return [
        Memory(
            id=m["id"],
            content=m["memory"],
            score=m.get("score", 0),
            metadata=m.get("metadata", {})
        )
        for m in result.get("results", [])
    ]
```

### Deleting Memories

```python
async def delete_memory(self, memory_id: str):
    """Delete a specific memory."""
    self.client.delete(memory_id=memory_id)


async def delete_all_memories(
    self,
    tenant_id: str,
    customer_id: str
):
    """Delete all memories for a customer (GDPR)."""
    user_id = self._user_id(tenant_id, customer_id)
    self.client.delete_all(user_id=user_id)
```

---

## Memory Types

### What to Remember

| Type | Examples | Priority |
|------|----------|----------|
| **Preferences** | Seat (window), Meal (vegetarian), Contact (email) | High |
| **Past Issues** | Lost baggage, flight delays, complaints | High |
| **Travel Patterns** | Business traveler, family trips, frequent routes | Medium |
| **Personal Context** | Traveling with kids, anniversary trip | Medium |
| **Explicit Requests** | "Please remember I prefer...", "Next time..." | High |

### Memory Templates

```python
MEMORY_TEMPLATES = {
    "seat_preference": "Customer prefers {preference} seats",
    "meal_preference": "Customer requires {preference} meals",
    "contact_preference": "Customer prefers to be contacted via {channel}",
    "past_delay": "Customer experienced {delay} minute delay on flight {flight} on {date}",
    "past_complaint": "Customer had complaint about {issue} resolved with {resolution}",
    "loyalty_upgrade": "Customer was upgraded to {tier} tier on {date}"
}
```

---

## Integration with Agents

### Loading Context

```python
async def build_memory_context(
    mem0: Mem0Service,
    tenant_id: str,
    customer_id: str,
    current_topic: Optional[str] = None
) -> str:
    """Build memory context for agent prompt."""

    # Get all memories
    memories = await mem0.get_all_memories(
        tenant_id=tenant_id,
        customer_id=customer_id,
        limit=15
    )

    # Get topic-relevant memories
    relevant = []
    if current_topic:
        relevant = await mem0.search_memories(
            tenant_id=tenant_id,
            customer_id=customer_id,
            query=current_topic,
            limit=5
        )

    # Organize by type
    preferences = []
    issues = []
    context = []

    for m in memories:
        mem_type = m.metadata.get("type", "general")
        if mem_type == "preference":
            preferences.append(m.content)
        elif mem_type == "issue":
            issues.append(m.content)
        else:
            context.append(m.content)

    # Build context string
    sections = []

    if preferences:
        sections.append("Customer preferences:\n" + "\n".join(f"- {p}" for p in preferences))

    if issues:
        sections.append("Past issues (handle sensitively):\n" + "\n".join(f"- {i}" for i in issues))

    if relevant:
        sections.append("Relevant history:\n" + "\n".join(f"- {r.content}" for r in relevant))

    return "\n\n".join(sections) if sections else ""
```

### Post-Conversation Memory Extraction

```python
async def extract_memories_from_conversation(
    conversation: Conversation,
    llm: OpenRouterClient
) -> List[MemoryItem]:
    """Extract memorable facts from conversation."""

    transcript = "\n".join([
        f"{m.role}: {m.content}"
        for m in conversation.messages
    ])

    prompt = f"""Analyze this customer support conversation and extract facts worth remembering.

Conversation:
{transcript}

Extract:
1. Stated preferences (seats, meals, contact method)
2. Issues experienced (delays, problems)
3. Personal context (family, business traveler)
4. Explicit requests ("remember that I...", "next time...")

Return JSON array:
[
  {{"type": "preference|issue|context|request", "content": "...", "importance": "high|medium|low"}}
]

Only extract genuinely useful information. Return [] if nothing notable."""

    response = await llm.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"}
    )

    data = json.loads(response.choices[0].message.content)
    return [MemoryItem(**m) for m in data.get("memories", [])]
```

---

## AI Agent Tools

### Remember Preference Tool

```python
@tool(name="remember_preference")
async def remember_preference(
    preference_type: str,
    value: str
) -> Dict[str, Any]:
    """
    Remember a customer preference.

    Args:
        preference_type: Type (seat, meal, contact)
        value: The preference value

    Returns:
        Confirmation
    """

    customer_id = get_current_customer_id()
    if not customer_id:
        return {
            "success": False,
            "message": "Cannot store preference - customer not identified"
        }

    mem0 = get_mem0_service()
    await mem0.add_memory(
        tenant_id=get_current_tenant_id(),
        customer_id=customer_id,
        content=f"Customer prefers {preference_type}: {value}",
        metadata={"type": "preference", "preference_type": preference_type}
    )

    return {
        "success": True,
        "message": f"I'll remember your {preference_type} preference."
    }
```

### Recall History Tool

```python
@tool(name="recall_customer_history")
async def recall_customer_history(
    topic: Optional[str] = None
) -> Dict[str, Any]:
    """
    Recall customer history and preferences.

    Args:
        topic: Optional topic to focus search

    Returns:
        Customer memories
    """

    customer_id = get_current_customer_id()
    if not customer_id:
        return {"success": True, "found": False, "message": "No customer history"}

    mem0 = get_mem0_service()
    memories = await mem0.search_memories(
        tenant_id=get_current_tenant_id(),
        customer_id=customer_id,
        query=topic or "preferences and history",
        limit=10
    )

    return {
        "success": True,
        "found": len(memories) > 0,
        "memories": [{"content": m.content, "type": m.metadata.get("type")} for m in memories]
    }
```

---

## Privacy & Compliance

### GDPR Compliance

```python
async def handle_data_deletion_request(
    tenant_id: str,
    customer_id: str
):
    """Handle GDPR deletion request."""

    mem0 = get_mem0_service()

    # Delete all memories
    await mem0.delete_all_memories(tenant_id, customer_id)

    # Log deletion for compliance
    await log_data_deletion(
        tenant_id=tenant_id,
        customer_id=customer_id,
        deleted_at=datetime.utcnow()
    )
```

### Data Retention

```python
async def cleanup_old_memories(
    mem0: Mem0Service,
    retention_days: int = 365
):
    """Remove memories older than retention period."""

    cutoff = datetime.utcnow() - timedelta(days=retention_days)

    # Get all customers with memories
    for tenant in await get_all_tenants():
        for customer in await get_tenant_customers(tenant.id):
            memories = await mem0.get_all_memories(
                str(tenant.id),
                str(customer.id),
                limit=1000
            )

            for memory in memories:
                created = datetime.fromisoformat(memory.created_at)
                if created < cutoff:
                    await mem0.delete_memory(memory.id)
```
