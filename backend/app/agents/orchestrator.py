"""
Agent Orchestrator.

Handles:
- Initial agent selection based on customer/context
- Mid-conversation agent handoffs
- Sentiment-based routing
- Context preservation across handoffs
"""

import logging
from dataclasses import dataclass, field
from typing import Any

from app.agents.base import (
    AgentContext,
    AgentResponse,
    AgentType,
    BaseAgent,
    CustomerInfo,
    TenantInfo,
)
from app.agents.main_support import MainSupportAgent
from app.agents.complaints import ComplaintsAgent
from app.agents.vip_concierge import VIPConciergeAgent
from app.integrations.openrouter import get_openrouter_client, LLMMessage

logger = logging.getLogger(__name__)


@dataclass
class ConversationState:
    """
    Tracks the state of an ongoing conversation.
    """

    conversation_id: str
    tenant: TenantInfo
    customer: CustomerInfo | None = None

    # Current agent handling the conversation
    current_agent: AgentType = AgentType.MAIN_SUPPORT

    # Conversation history
    messages: list[dict[str, Any]] = field(default_factory=list)

    # Sentiment tracking
    frustration_history: list[float] = field(default_factory=list)
    current_frustration: float = 0.0

    # Agent switches
    agent_switches: list[dict[str, Any]] = field(default_factory=list)

    # Booking context
    booking_pnr: str | None = None

    # Channel
    channel: str = "chat"

    @property
    def frustration_trend(self) -> str:
        """Determine if frustration is increasing, stable, or decreasing."""
        if len(self.frustration_history) < 2:
            return "stable"

        recent = self.frustration_history[-3:]
        if len(recent) < 2:
            return "stable"

        diff = recent[-1] - recent[0]
        if diff > 0.15:
            return "increasing"
        elif diff < -0.15:
            return "decreasing"
        return "stable"


class AgentOrchestrator:
    """
    Orchestrates conversations across multiple agents.

    Responsibilities:
    - Select initial agent based on customer profile
    - Handle agent handoffs during conversation
    - Track sentiment and trigger escalations
    - Maintain conversation state
    """

    # Frustration thresholds
    FRUSTRATION_TRANSFER_THRESHOLD = 0.75
    FRUSTRATION_ESCALATION_THRESHOLD = 0.9

    # VIP detection criteria
    VIP_TIERS = {"gold", "platinum", "diamond"}

    def __init__(self):
        """Initialize the orchestrator with agent instances."""
        self._agents: dict[AgentType, BaseAgent] = {
            AgentType.MAIN_SUPPORT: MainSupportAgent(),
            AgentType.COMPLAINTS: ComplaintsAgent(),
            AgentType.VIP_CONCIERGE: VIPConciergeAgent(),
        }
        self._conversations: dict[str, ConversationState] = {}
        self._llm_client = get_openrouter_client()

    def get_agent(self, agent_type: AgentType) -> BaseAgent:
        """Get an agent instance by type."""
        return self._agents[agent_type]

    async def start_conversation(
        self,
        conversation_id: str,
        tenant: TenantInfo,
        customer: CustomerInfo | None = None,
        initial_message: str | None = None,
        channel: str = "chat",
    ) -> ConversationState:
        """
        Start a new conversation and select initial agent.

        Args:
            conversation_id: Unique conversation identifier
            tenant: Tenant information
            customer: Customer information (may be partial)
            initial_message: First message from customer (for analysis)
            channel: Communication channel

        Returns:
            ConversationState with selected agent
        """
        logger.info(f"Starting conversation {conversation_id}")

        # Create conversation state
        state = ConversationState(
            conversation_id=conversation_id,
            tenant=tenant,
            customer=customer,
            channel=channel,
        )

        # Select initial agent
        initial_agent = await self._select_initial_agent(
            customer=customer,
            initial_message=initial_message,
            tenant=tenant,
        )
        state.current_agent = initial_agent

        logger.info(f"Selected initial agent: {initial_agent.value}")

        # Store state
        self._conversations[conversation_id] = state

        return state

    async def process_message(
        self,
        conversation_id: str,
        message: str,
    ) -> AgentResponse:
        """
        Process a customer message through the appropriate agent.

        This is the main entry point for handling messages.

        Args:
            conversation_id: Conversation identifier
            message: Customer's message

        Returns:
            AgentResponse from the handling agent
        """
        # Get conversation state
        state = self._conversations.get(conversation_id)
        if state is None:
            raise ValueError(f"Conversation {conversation_id} not found")

        logger.info(
            f"Processing message in conversation {conversation_id} "
            f"with agent {state.current_agent.value}"
        )

        # Analyze sentiment
        frustration = await self._analyze_frustration(message, state)
        state.current_frustration = frustration
        state.frustration_history.append(frustration)

        # Check if we should switch agents before processing
        should_switch, target_agent = self._check_agent_switch(state, message)
        if should_switch and target_agent:
            logger.info(f"Switching agent from {state.current_agent.value} to {target_agent.value}")
            state.agent_switches.append({
                "from": state.current_agent.value,
                "to": target_agent.value,
                "reason": "orchestrator_decision",
                "frustration": frustration,
            })
            state.current_agent = target_agent

        # Build context for agent
        context = AgentContext(
            conversation_id=conversation_id,
            tenant=state.tenant,
            customer=state.customer,
            booking_pnr=state.booking_pnr,
            channel=state.channel,
            messages=state.messages,
            frustration_level=frustration,
            sentiment_trend=state.frustration_trend,
        )

        # Get current agent and process
        agent = self.get_agent(state.current_agent)
        response = await agent.process(message, context)

        # Store message in history
        state.messages.append({
            "role": "customer",
            "content": message,
        })
        state.messages.append({
            "role": "agent",
            "content": response.content,
            "agent_type": response.agent_type.value,
        })

        # Handle handoff if agent requested one
        if response.handoff_to:
            logger.info(
                f"Agent requested handoff to {response.handoff_to.value}: "
                f"{response.handoff_reason}"
            )
            state.agent_switches.append({
                "from": state.current_agent.value,
                "to": response.handoff_to.value,
                "reason": response.handoff_reason,
            })
            state.current_agent = response.handoff_to

        return response

    async def _select_initial_agent(
        self,
        customer: CustomerInfo | None,
        initial_message: str | None,
        tenant: TenantInfo,
    ) -> AgentType:
        """
        Select the initial agent for a conversation.

        Priority:
        1. VIP customer -> VIP Concierge
        2. Frustrated/complaining -> Complaints Agent
        3. Default -> Main Support
        """
        # Check for VIP
        if customer and self._is_vip_customer(customer):
            logger.info(f"Customer is VIP (tier: {customer.loyalty_tier})")
            return AgentType.VIP_CONCIERGE

        # Analyze initial message for frustration/complaints
        if initial_message:
            frustration = await self._analyze_frustration(initial_message, None)
            intent = await self._analyze_intent(initial_message)

            if frustration > self.FRUSTRATION_TRANSFER_THRESHOLD:
                logger.info(f"High frustration detected in initial message: {frustration}")
                return AgentType.COMPLAINTS

            if intent in ("complaint", "compensation", "demand"):
                logger.info(f"Complaint intent detected: {intent}")
                return AgentType.COMPLAINTS

        # Default to main support
        return AgentType.MAIN_SUPPORT

    def _is_vip_customer(self, customer: CustomerInfo) -> bool:
        """Check if customer qualifies for VIP treatment."""
        if customer.is_vip:
            return True

        if customer.loyalty_tier:
            return customer.loyalty_tier.lower() in self.VIP_TIERS

        return False

    def _check_agent_switch(
        self,
        state: ConversationState,
        message: str,
    ) -> tuple[bool, AgentType | None]:
        """
        Check if we should switch agents based on current state.

        Returns:
            Tuple of (should_switch, target_agent)
        """
        current = state.current_agent

        # Main Support -> Complaints
        if current == AgentType.MAIN_SUPPORT:
            # High frustration with increasing trend
            if (
                state.current_frustration > self.FRUSTRATION_TRANSFER_THRESHOLD
                and state.frustration_trend == "increasing"
            ):
                return True, AgentType.COMPLAINTS

            # Complaint keywords
            complaint_keywords = [
                "compensation", "refund", "ridiculous", "unacceptable",
                "terrible", "horrible", "sue", "lawyer", "complaint"
            ]
            message_lower = message.lower()
            if any(keyword in message_lower for keyword in complaint_keywords):
                return True, AgentType.COMPLAINTS

        # Any -> VIP (if VIP status discovered mid-conversation)
        if current != AgentType.VIP_CONCIERGE:
            if state.customer and self._is_vip_customer(state.customer):
                return True, AgentType.VIP_CONCIERGE

        return False, None

    async def _analyze_frustration(
        self,
        message: str,
        state: ConversationState | None,
    ) -> float:
        """
        Analyze frustration level in a message using LLM.

        Returns:
            Float from 0.0 (calm) to 1.0 (very frustrated)
        """
        try:
            # Build context
            context = ""
            if state and state.messages:
                recent = state.messages[-3:]
                context = "\n".join([
                    f"{m['role']}: {m['content'][:100]}..."
                    for m in recent
                ])

            response = await self._llm_client.chat(
                messages=[
                    LLMMessage(
                        role="system",
                        content=(
                            "You analyze customer sentiment in support conversations. "
                            "Rate frustration level from 0.0 (calm/happy) to 1.0 (very angry/upset). "
                            "Consider tone, word choice, punctuation (!!!, ???), caps, and context. "
                            "Respond with ONLY a number between 0.0 and 1.0, nothing else."
                        ),
                    ),
                    LLMMessage(
                        role="user",
                        content=f"Recent context:\n{context}\n\nNew message: {message}",
                    ),
                ],
                model="google/gemini-2.5-flash",  # Fast model for quick analysis
                temperature=0.0,
                max_tokens=10,
            )

            # Parse response
            try:
                score = float(response.content.strip())
                return max(0.0, min(1.0, score))
            except (ValueError, TypeError):
                return 0.3  # Default moderate score

        except Exception as e:
            logger.warning(f"Frustration analysis failed: {e}")
            return 0.3

    async def _analyze_intent(self, message: str) -> str:
        """
        Analyze customer intent using LLM.

        Returns:
            Intent category string
        """
        try:
            categories = [
                "question",
                "booking_request",
                "modification_request",
                "complaint",
                "compensation",
                "demand",
                "greeting",
                "other",
            ]

            result = await self._llm_client.quick_classify(message, categories)
            return result

        except Exception as e:
            logger.warning(f"Intent analysis failed: {e}")
            return "other"

    def update_customer(
        self,
        conversation_id: str,
        customer: CustomerInfo,
    ) -> None:
        """Update customer information for a conversation."""
        state = self._conversations.get(conversation_id)
        if state:
            state.customer = customer
            logger.info(f"Updated customer for conversation {conversation_id}")

    def update_booking(
        self,
        conversation_id: str,
        booking_pnr: str,
    ) -> None:
        """Update current booking for a conversation."""
        state = self._conversations.get(conversation_id)
        if state:
            state.booking_pnr = booking_pnr
            logger.info(f"Updated booking PNR for conversation {conversation_id}")

    def get_conversation_state(self, conversation_id: str) -> ConversationState | None:
        """Get the current state of a conversation."""
        return self._conversations.get(conversation_id)

    def end_conversation(self, conversation_id: str) -> None:
        """End and clean up a conversation."""
        if conversation_id in self._conversations:
            del self._conversations[conversation_id]
            logger.info(f"Ended conversation {conversation_id}")


# Singleton instance
_orchestrator: AgentOrchestrator | None = None


def get_orchestrator() -> AgentOrchestrator:
    """Get the singleton orchestrator instance."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AgentOrchestrator()
    return _orchestrator
