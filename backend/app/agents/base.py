"""
Base agent infrastructure.

Provides the core agentic loop that all agents use.
"""

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, ClassVar
from enum import Enum

from app.integrations.openrouter import (
    OpenRouterClient,
    LLMMessage,
    LLMResponse,
    ToolCall,
    get_openrouter_client,
)
from app.agents.tools.base import (
    ToolContext,
    ToolRegistry,
    ToolResult,
    get_tool_registry,
    CustomerContext,
    TenantContext,
)

logger = logging.getLogger(__name__)


class AgentType(str, Enum):
    """Types of agents available."""

    MAIN_SUPPORT = "main_support"
    COMPLAINTS = "complaints"
    VIP_CONCIERGE = "vip_concierge"


@dataclass
class CustomerInfo:
    """Information about the customer."""

    id: str | None = None
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    loyalty_tier: str | None = None  # e.g., "gold", "platinum"
    loyalty_number: str | None = None
    preferences: dict[str, Any] = field(default_factory=dict)
    is_vip: bool = False


@dataclass
class TenantInfo:
    """Information about the tenant (company)."""

    id: str
    name: str
    company_type: str = "airline"  # "airline", "ota", "tmc"
    support_email: str = "support@example.com"
    support_phone: str = "1-800-000-0000"
    max_compensation_amount: float = 500.0


@dataclass
class AgentContext:
    """
    Context provided to agents for processing.

    Contains all information needed to handle a conversation turn.
    """

    # Identifiers
    conversation_id: str
    tenant: TenantInfo

    # Customer info (may be partial or None)
    customer: CustomerInfo | None = None

    # Current booking being discussed
    booking_pnr: str | None = None

    # Channel
    channel: str = "chat"  # "voice", "chat", "email", "sms"

    # Conversation history (recent messages)
    messages: list[dict[str, Any]] = field(default_factory=list)

    # Sentiment tracking
    frustration_level: float = 0.0  # 0-1
    sentiment_trend: str = "stable"  # "improving", "stable", "declining"

    # Current date for the agent
    current_date: str = field(default_factory=lambda: datetime.now().strftime("%B %d, %Y"))

    # Extra context
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResponse:
    """
    Response from an agent.
    """

    # The text response to send to the customer
    content: str

    # Agent that generated this response
    agent_type: AgentType

    # Tools that were called during processing
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    # If a handoff to another agent is requested
    handoff_to: AgentType | None = None
    handoff_reason: str | None = None

    # If escalation to human is requested
    escalate_to_human: bool = False
    escalation_ticket_id: str | None = None

    # Sentiment analysis of the exchange
    detected_frustration: float = 0.0

    # Token usage for cost tracking
    total_input_tokens: int = 0
    total_output_tokens: int = 0

    # Processing metadata
    turns_used: int = 0
    processing_time_ms: int = 0


class BaseAgent(ABC):
    """
    Base class for all AI agents.

    Implements the core agentic loop:
    1. Receive message + context
    2. Build prompt with system message and history
    3. Call LLM with available tools
    4. If LLM calls tools, execute them and loop back
    5. When LLM responds with content, return to user

    Subclasses define:
    - System prompt (personality)
    - Available tools
    - Max turns
    """

    # Class variables that subclasses must define
    agent_type: ClassVar[AgentType]
    default_max_turns: ClassVar[int] = 10

    # Tools available to this agent
    available_tools: ClassVar[list[str]] = []

    def __init__(
        self,
        llm_client: OpenRouterClient | None = None,
        tool_registry: ToolRegistry | None = None,
    ):
        """
        Initialize the agent.

        Args:
            llm_client: OpenRouter client (uses singleton if not provided)
            tool_registry: Tool registry (uses global if not provided)
        """
        self.llm_client = llm_client or get_openrouter_client()
        self.tool_registry = tool_registry or get_tool_registry()

    @abstractmethod
    def get_system_prompt(self, context: AgentContext) -> str:
        """
        Build the system prompt for this agent.

        Should include personality, capabilities, and context.
        """
        pass

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        """Get OpenAI-format tool definitions for this agent."""
        return self.tool_registry.to_openai_functions(self.available_tools)

    async def process(
        self,
        user_message: str,
        context: AgentContext,
        max_turns: int | None = None,
    ) -> AgentResponse:
        """
        Process a user message through the agentic loop.

        This is the main entry point for handling user messages.

        Args:
            user_message: The user's message
            context: Full conversation context
            max_turns: Maximum LLM calls (prevents infinite loops)

        Returns:
            AgentResponse with the agent's response and metadata
        """
        import time

        start_time = time.time()
        max_turns = max_turns or self.default_max_turns

        logger.info(
            f"Agent {self.agent_type.value} processing message: {user_message[:100]}..."
        )

        # Build initial messages
        messages = self._build_messages(user_message, context)

        # Get tool definitions
        tools = self.get_tool_definitions()

        # Track state
        tool_calls_made: list[dict[str, Any]] = []
        total_input_tokens = 0
        total_output_tokens = 0
        turns = 0
        handoff_to: AgentType | None = None
        handoff_reason: str | None = None
        escalation_ticket_id: str | None = None

        # Agentic loop
        while turns < max_turns:
            turns += 1
            logger.debug(f"Agent turn {turns}/{max_turns}")

            # Call LLM
            response = await self.llm_client.chat(
                messages=messages,
                tools=tools if tools else None,
                temperature=0.7,
            )

            # Track tokens
            total_input_tokens += response.usage.get("prompt_tokens", 0)
            total_output_tokens += response.usage.get("completion_tokens", 0)

            # Check if LLM wants to use tools
            if response.has_tool_calls:
                logger.debug(f"LLM requested {len(response.tool_calls)} tool calls")

                # Add assistant message with tool calls
                messages.append(LLMMessage(
                    role="assistant",
                    content=response.content,
                    tool_calls=response.tool_calls,
                ))

                # Execute each tool call
                for tool_call in response.tool_calls:
                    tool_result = await self._execute_tool(tool_call, context)

                    # Track the call
                    tool_calls_made.append({
                        "tool": tool_call.name,
                        "arguments": tool_call.arguments,
                        "result": tool_result.to_dict(),
                    })

                    # Check for agent handoff
                    if tool_result.success and "_agent_handoff" in tool_result.data:
                        handoff_info = tool_result.data["_agent_handoff"]
                        target = handoff_info.get("target_agent")
                        if target:
                            handoff_to = AgentType(target)
                            handoff_reason = handoff_info.get("reason")
                            logger.info(f"Agent handoff requested: {target}")

                    # Check for escalation
                    if tool_call.name == "escalate_to_human" and tool_result.success:
                        escalation_ticket_id = tool_result.data.get("ticket_id")

                    # Add tool result message
                    messages.append(LLMMessage(
                        role="tool",
                        content=json.dumps(tool_result.to_dict()),
                        tool_call_id=tool_call.id,
                        name=tool_call.name,
                    ))

                # Continue loop to get final response
                continue

            # LLM provided a final response
            content = response.content or "I apologize, but I couldn't process that request."
            logger.info(f"Agent response: {content[:100]}...")

            processing_time_ms = int((time.time() - start_time) * 1000)

            return AgentResponse(
                content=content,
                agent_type=self.agent_type,
                tool_calls=tool_calls_made,
                handoff_to=handoff_to,
                handoff_reason=handoff_reason,
                escalate_to_human=escalation_ticket_id is not None,
                escalation_ticket_id=escalation_ticket_id,
                detected_frustration=context.frustration_level,
                total_input_tokens=total_input_tokens,
                total_output_tokens=total_output_tokens,
                turns_used=turns,
                processing_time_ms=processing_time_ms,
            )

        # Max turns reached
        logger.warning(f"Agent reached max turns ({max_turns})")
        return AgentResponse(
            content=(
                "I apologize, but I'm having trouble completing this request. "
                "Let me connect you with a specialist who can help."
            ),
            agent_type=self.agent_type,
            tool_calls=tool_calls_made,
            escalate_to_human=True,
            total_input_tokens=total_input_tokens,
            total_output_tokens=total_output_tokens,
            turns_used=turns,
            processing_time_ms=int((time.time() - start_time) * 1000),
        )

    def _build_messages(
        self,
        user_message: str,
        context: AgentContext,
    ) -> list[LLMMessage]:
        """Build the message list for the LLM."""
        messages = []

        # System prompt
        system_prompt = self.get_system_prompt(context)
        messages.append(LLMMessage(role="system", content=system_prompt))

        # Add conversation history
        for msg in context.messages[-10:]:  # Last 10 messages for context
            role = msg.get("role", "user")
            content = msg.get("content", "")

            # Map roles
            if role == "customer":
                role = "user"
            elif role == "agent":
                role = "assistant"

            messages.append(LLMMessage(role=role, content=content))

        # Add current message
        messages.append(LLMMessage(role="user", content=user_message))

        return messages

    async def _execute_tool(
        self,
        tool_call: ToolCall,
        context: AgentContext,
    ) -> ToolResult:
        """Execute a tool call."""
        # Build customer context for tools
        customer_ctx = None
        if context.customer:
            customer_ctx = CustomerContext(
                name=context.customer.name,
                email=context.customer.email,
                phone=context.customer.phone,
            )

        # Build tenant context for tools
        tenant_ctx = TenantContext(
            name=context.tenant.name,
            support_email=context.tenant.support_email,
        )

        # Build tool context
        tool_context = ToolContext(
            tenant_id=context.tenant.id,
            conversation_id=context.conversation_id,
            customer_id=context.customer.id if context.customer else None,
            booking_pnr=context.booking_pnr,
            channel=context.channel,
            customer=customer_ctx,
            tenant=tenant_ctx,
            extra={
                "current_agent": self.agent_type.value,
            },
        )

        # Execute via registry
        return await self.tool_registry.execute(
            tool_name=tool_call.name,
            context=tool_context,
            arguments=tool_call.arguments,
        )
