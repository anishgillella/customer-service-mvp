"""
Agent tools module.

Tools are functions that AI agents can invoke to retrieve information
or perform actions. Each tool is self-documenting with JSON schema.
"""

from app.agents.tools.base import BaseTool, ToolResult, ToolRegistry, ToolContext, get_tool_registry
from app.agents.tools.flight_tools import GetFlightStatusTool, SearchFlightsTool
from app.agents.tools.booking_tools import LookupBookingTool, ModifyBookingTool, CancelBookingTool
from app.agents.tools.knowledge_tools import SearchKnowledgeBaseTool
from app.agents.tools.escalation_tools import (
    EscalateToHumanTool,
    TransferToComplaintsTool,
    TransferToVIPTool,
)
from app.agents.tools.notification_tools import SendNotificationTool

__all__ = [
    "BaseTool",
    "ToolResult",
    "ToolRegistry",
    "ToolContext",
    "get_tool_registry",
    "GetFlightStatusTool",
    "SearchFlightsTool",
    "LookupBookingTool",
    "ModifyBookingTool",
    "CancelBookingTool",
    "SearchKnowledgeBaseTool",
    "EscalateToHumanTool",
    "TransferToComplaintsTool",
    "TransferToVIPTool",
    "SendNotificationTool",
]
