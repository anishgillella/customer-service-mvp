"""
Conversation schemas for API requests and responses.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CustomerInfoCreate(BaseModel):
    """Customer information for starting a conversation."""

    id: str | None = None
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    loyalty_tier: str | None = None
    loyalty_number: str | None = None
    preferences: dict[str, Any] = Field(default_factory=dict)
    is_vip: bool = False


class ConversationCreate(BaseModel):
    """Request to start a new conversation."""

    tenant_id: str
    customer: CustomerInfoCreate | None = None
    initial_message: str | None = None
    channel: str = "chat"
    booking_pnr: str | None = None


class ConversationResponse(BaseModel):
    """Response for conversation creation."""

    conversation_id: str
    current_agent: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MessageCreate(BaseModel):
    """Request to send a message."""

    content: str = Field(..., min_length=1, max_length=10000)


class ToolCallInfo(BaseModel):
    """Information about a tool call."""

    tool: str
    arguments: dict[str, Any]
    result: dict[str, Any]


class MessageResponse(BaseModel):
    """Response from processing a message."""

    content: str
    agent_type: str
    tool_calls: list[ToolCallInfo] = Field(default_factory=list)
    handoff_to: str | None = None
    escalated_to_human: bool = False
    escalation_ticket_id: str | None = None
    frustration_detected: float = 0.0
    processing_time_ms: int = 0
    tokens_used: dict[str, int] = Field(default_factory=dict)


class ConversationStateResponse(BaseModel):
    """Full conversation state response."""

    conversation_id: str
    current_agent: str
    message_count: int
    frustration_level: float
    frustration_trend: str
    agent_switches: list[dict[str, Any]]
    booking_pnr: str | None = None


class ConversationEndRequest(BaseModel):
    """Request to end a conversation."""

    resolution_summary: str | None = None
    satisfaction_score: int | None = Field(None, ge=1, le=5)
    feedback_text: str | None = None


class ConversationListItem(BaseModel):
    """Summary of a conversation for list view."""

    id: str
    status: str
    channel: str
    current_agent: str | None
    started_at: datetime
    ended_at: datetime | None = None
    message_count: int = 0
    last_message_preview: str | None = None
    customer_name: str | None = None

    class Config:
        from_attributes = True


class ConversationListResponse(BaseModel):
    """Response for listing conversations."""

    conversations: list[ConversationListItem]
    total: int


class MessageHistoryItem(BaseModel):
    """A message in conversation history."""

    id: str
    role: str
    content: str
    agent_type: str | None = None
    created_at: datetime
    tools_called: list[dict[str, Any]] | None = None
    frustration_score: float | None = None

    class Config:
        from_attributes = True


class CustomerDetails(BaseModel):
    """Full customer details for editing."""

    id: str | None = None
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    loyalty_tier: str | None = None
    loyalty_number: str | None = None
    is_vip: bool = False


class ConversationHistoryResponse(BaseModel):
    """Full conversation with message history."""

    conversation_id: str
    status: str
    channel: str
    current_agent: str | None
    started_at: datetime
    ended_at: datetime | None = None
    customer_name: str | None = None
    customer: CustomerDetails | None = None
    booking_pnr: str | None = None
    messages: list[MessageHistoryItem]
    metadata: dict[str, Any] = Field(default_factory=dict)


# Customer-grouped conversation schemas
class CustomerConversationItem(BaseModel):
    """A single conversation within a customer's history."""

    id: str
    channel: str
    status: str
    started_at: datetime
    ended_at: datetime | None = None
    message_count: int = 0
    summary: str | None = None
    current_agent: str | None = None

    class Config:
        from_attributes = True


class CustomerThreadItem(BaseModel):
    """A customer thread containing all their conversations."""

    customer_id: str
    customer_name: str | None = None
    customer_email: str | None = None
    customer_phone: str | None = None
    loyalty_tier: str | None = None
    is_vip: bool = False
    conversation_count: int = 0
    total_message_count: int = 0
    last_interaction: datetime | None = None
    conversations: list[CustomerConversationItem] = Field(default_factory=list)

    class Config:
        from_attributes = True


class CustomerThreadListResponse(BaseModel):
    """Response for listing customer threads."""

    threads: list[CustomerThreadItem]
    total: int


class CustomerThreadHistoryResponse(BaseModel):
    """Full customer thread with all messages from all conversations."""

    customer_id: str
    customer: CustomerDetails | None = None
    conversations: list[ConversationListItem] = Field(default_factory=list)
    messages: list[MessageHistoryItem] = Field(default_factory=list)
    total_conversations: int = 0
    total_messages: int = 0
