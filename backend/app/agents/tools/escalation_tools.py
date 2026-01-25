"""
Escalation and transfer tools for AI agents.

Provides tools for agent handoffs and human escalation.
"""

import logging
import random
from datetime import datetime, timezone
from typing import Any, ClassVar

from app.agents.tools.base import BaseTool, ToolContext, ToolResult

logger = logging.getLogger(__name__)


class EscalateToHumanTool(BaseTool):
    """
    Creates a support ticket for human agent handling.
    """

    name: ClassVar[str] = "escalate_to_human"
    description: ClassVar[str] = (
        "Escalate the conversation to a human agent. Use this when: "
        "1) The customer explicitly requests to speak with a human, "
        "2) You cannot resolve the issue after multiple attempts, "
        "3) The issue involves legal matters, compensation disputes, or complex cases, "
        "4) The customer is extremely frustrated and needs human empathy. "
        "This creates a ticket and provides the customer with a reference number."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Why this is being escalated to a human",
                },
                "priority": {
                    "type": "string",
                    "enum": ["low", "medium", "high", "urgent"],
                    "description": "Priority level for the ticket",
                    "default": "medium",
                },
                "summary": {
                    "type": "string",
                    "description": "Brief summary of the conversation and issue for the human agent",
                },
                "suggested_resolution": {
                    "type": "string",
                    "description": "Your suggested approach for resolution (optional)",
                },
            },
            "required": ["reason", "summary"],
        }

    async def execute(
        self,
        context: ToolContext,
        reason: str,
        summary: str,
        priority: str = "medium",
        suggested_resolution: str | None = None,
    ) -> ToolResult:
        """Create escalation ticket."""
        logger.info(f"Escalating to human: {reason} (priority: {priority})")

        # Generate ticket ID
        ticket_id = f"TKT-{datetime.now().year}-{random.randint(100000, 999999)}"

        # Estimate response time based on priority
        response_times = {
            "urgent": "Within 30 minutes",
            "high": "Within 2 hours",
            "medium": "Within 4 hours",
            "low": "Within 24 hours",
        }

        queue_positions = {
            "urgent": random.randint(1, 3),
            "high": random.randint(2, 8),
            "medium": random.randint(5, 15),
            "low": random.randint(10, 30),
        }

        return ToolResult.ok({
            "ticket_id": ticket_id,
            "status": "created",
            "priority": priority,
            "queue_position": queue_positions.get(priority, 10),
            "estimated_response": response_times.get(priority, "Within 4 hours"),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "context": {
                "reason": reason,
                "summary": summary,
                "suggested_resolution": suggested_resolution,
                "conversation_id": context.conversation_id,
                "customer_id": context.customer_id,
            },
            "customer_message": (
                f"I've created a support ticket for you. A specialist will review your case "
                f"and reach out {response_times.get(priority, 'soon').lower()}. "
                f"Your reference number is {ticket_id}."
            ),
        })


class TransferToComplaintsTool(BaseTool):
    """
    Transfers the conversation to the Complaints Agent.
    """

    name: ClassVar[str] = "transfer_to_complaints"
    description: ClassVar[str] = (
        "Transfer this conversation to the Complaints specialist agent. "
        "IMPORTANT: Before calling this tool, you MUST first tell the customer that you'd like "
        "to connect them with a specialist who can better assist with their concern, and confirm "
        "they are okay with being transferred. Say something like: 'I'd like to connect you with "
        "our customer care specialist who can better assist you with this. Is that okay?' "
        "Only call this tool AFTER the customer agrees. "
        "Use this when: "
        "1) The customer is frustrated or upset, "
        "2) The customer mentions wanting compensation, "
        "3) The customer has a complaint about service."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Why the customer is being transferred",
                },
                "context_summary": {
                    "type": "string",
                    "description": "Summary of the conversation so far for the receiving agent",
                },
                "frustration_level": {
                    "type": "string",
                    "enum": ["moderate", "high", "very_high"],
                    "description": "Detected frustration level",
                },
            },
            "required": ["reason"],
        }

    async def execute(
        self,
        context: ToolContext,
        reason: str,
        context_summary: str | None = None,
        frustration_level: str = "high",
    ) -> ToolResult:
        """Transfer to complaints agent."""
        logger.info(f"Transferring to complaints agent: {reason}")

        return ToolResult.ok({
            "success": True,
            "transferred_to": "complaints",
            "reason": reason,
            "context_preserved": True,
            "customer_notified": False,  # Seamless transfer
            "handoff_context": {
                "summary": context_summary,
                "frustration_level": frustration_level,
                "previous_agent": "main_support",
                "conversation_id": context.conversation_id,
            },
            # Special flag for orchestrator
            "_agent_handoff": {
                "target_agent": "complaints",
                "reason": reason,
            },
        })


class TransferToVIPTool(BaseTool):
    """
    Transfers the conversation to the VIP Concierge Agent.
    """

    name: ClassVar[str] = "transfer_to_vip"
    description: ClassVar[str] = (
        "Transfer this conversation to the VIP Concierge agent. "
        "IMPORTANT: Before calling this tool, you MUST first inform the customer that as a valued "
        "member/premium customer, you'd like to connect them with their dedicated VIP concierge "
        "for personalized assistance. Say something like: 'As a valued [Gold/Platinum] member, "
        "I'd like to connect you with your dedicated VIP concierge who can provide you with "
        "premium personalized service. Would you like me to transfer you?' "
        "Only call this tool AFTER the customer agrees. "
        "Use this when the customer is a Gold/Platinum member, has Business/First class, "
        "or has a high-value booking."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Why the customer qualifies for VIP service",
                },
                "vip_tier": {
                    "type": "string",
                    "description": "Customer's VIP tier or status",
                },
                "context_summary": {
                    "type": "string",
                    "description": "Summary of the conversation so far",
                },
            },
            "required": ["reason"],
        }

    async def execute(
        self,
        context: ToolContext,
        reason: str,
        vip_tier: str | None = None,
        context_summary: str | None = None,
    ) -> ToolResult:
        """Transfer to VIP concierge agent."""
        logger.info(f"Transferring to VIP concierge: {reason}")

        return ToolResult.ok({
            "success": True,
            "transferred_to": "vip_concierge",
            "reason": reason,
            "context_preserved": True,
            "customer_notified": False,
            "handoff_context": {
                "summary": context_summary,
                "vip_tier": vip_tier,
                "previous_agent": "main_support",
                "conversation_id": context.conversation_id,
            },
            # Special flag for orchestrator
            "_agent_handoff": {
                "target_agent": "vip_concierge",
                "reason": reason,
            },
        })


class TransferToMainSupportTool(BaseTool):
    """
    Transfers back to Main Support agent.
    """

    name: ClassVar[str] = "transfer_to_main_support"
    description: ClassVar[str] = (
        "Transfer this conversation back to the Main Support agent. "
        "Use this when: "
        "1) The complaint has been resolved and customer wants other help, "
        "2) The issue was not actually a complaint but a regular request, "
        "3) Customer's mood has improved and they have new requests."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Why transferring back to main support",
                },
                "resolution_summary": {
                    "type": "string",
                    "description": "Summary of how the issue was resolved",
                },
            },
            "required": ["reason"],
        }

    async def execute(
        self,
        context: ToolContext,
        reason: str,
        resolution_summary: str | None = None,
    ) -> ToolResult:
        """Transfer back to main support."""
        logger.info(f"Transferring to main support: {reason}")

        return ToolResult.ok({
            "success": True,
            "transferred_to": "main_support",
            "reason": reason,
            "context_preserved": True,
            "customer_notified": False,
            "handoff_context": {
                "resolution_summary": resolution_summary,
                "previous_agent": context.extra.get("current_agent", "unknown"),
                "conversation_id": context.conversation_id,
            },
            "_agent_handoff": {
                "target_agent": "main_support",
                "reason": reason,
            },
        })
