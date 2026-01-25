"""
Agent tools module.

Tools are functions that AI agents can invoke to retrieve information
or perform actions. Each tool is self-documenting with JSON schema.
"""

from typing import Any

from app.agents.tools.base import BaseTool, ToolResult, ToolRegistry, ToolContext, get_tool_registry
from app.agents.tools.flight_tools import GetFlightStatusTool, SearchFlightsTool
from app.agents.tools.booking_tools import (
    LookupBookingTool,
    ModifyBookingTool,
    CancelBookingTool,
    GetSeatMapTool,
    SelectSeatTool,
)
from app.agents.tools.knowledge_tools import SearchKnowledgeBaseTool
from app.agents.tools.escalation_tools import (
    EscalateToHumanTool,
    TransferToComplaintsTool,
    TransferToVIPTool,
)
from app.agents.tools.notification_tools import SendNotificationTool
from app.agents.tools.email_tools import SendEmailTool, GetCustomerEmailTool


# -----------------------------------------------------------------------------
# Function wrappers for tool classes (used by voice handler)
# -----------------------------------------------------------------------------

async def get_flight_status(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Get flight status."""
    tool = GetFlightStatusTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def search_flights(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Search for flights."""
    tool = SearchFlightsTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def lookup_booking(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Look up a booking."""
    tool = LookupBookingTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def modify_booking(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Modify a booking."""
    tool = ModifyBookingTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def cancel_booking(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Cancel a booking."""
    tool = CancelBookingTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def get_seat_map(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Get seat map for a flight."""
    tool = GetSeatMapTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def select_seat(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Select a seat."""
    tool = SelectSeatTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def search_knowledge_base(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Search the knowledge base."""
    tool = SearchKnowledgeBaseTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def escalate_to_human(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Escalate to a human agent."""
    tool = EscalateToHumanTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def send_email(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Send an email to a customer."""
    tool = SendEmailTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


async def get_customer_email(context: ToolContext, **kwargs: Any) -> dict[str, Any]:
    """Get customer email address."""
    tool = GetCustomerEmailTool()
    result = await tool.execute(context, **kwargs)
    return result.data if result.success else {"error": result.error_message}


__all__ = [
    "BaseTool",
    "ToolResult",
    "ToolRegistry",
    "ToolContext",
    "get_tool_registry",
    # Flight tools
    "GetFlightStatusTool",
    "SearchFlightsTool",
    # Booking tools
    "LookupBookingTool",
    "ModifyBookingTool",
    "CancelBookingTool",
    "GetSeatMapTool",
    "SelectSeatTool",
    # Knowledge tools
    "SearchKnowledgeBaseTool",
    # Escalation tools
    "EscalateToHumanTool",
    "TransferToComplaintsTool",
    "TransferToVIPTool",
    # Notification tools
    "SendNotificationTool",
    # Email tools
    "SendEmailTool",
    "GetCustomerEmailTool",
    # Function wrappers (for voice handler)
    "get_flight_status",
    "search_flights",
    "lookup_booking",
    "modify_booking",
    "cancel_booking",
    "get_seat_map",
    "select_seat",
    "search_knowledge_base",
    "escalate_to_human",
    "send_email",
    "get_customer_email",
]
