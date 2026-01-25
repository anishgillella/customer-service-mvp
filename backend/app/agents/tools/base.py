"""
Base tool infrastructure for AI agents.

Tools are self-documenting functions that agents can call.
Each tool provides its own JSON schema for the LLM.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar
from enum import Enum

logger = logging.getLogger(__name__)


class ToolErrorCode(str, Enum):
    """Standard tool error codes."""

    NOT_FOUND = "NOT_FOUND"
    INVALID_PARAMETERS = "INVALID_PARAMETERS"
    UNAUTHORIZED = "UNAUTHORIZED"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    RATE_LIMITED = "RATE_LIMITED"
    BUSINESS_RULE_VIOLATION = "BUSINESS_RULE_VIOLATION"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    EXTERNAL_SERVICE_ERROR = "EXTERNAL_SERVICE_ERROR"


@dataclass
class ToolResult:
    """
    Result from a tool execution.

    Provides a consistent interface for success and error cases.
    """

    success: bool
    data: dict[str, Any] = field(default_factory=dict)
    error: dict[str, Any] | None = None

    @classmethod
    def ok(cls, data: dict[str, Any]) -> "ToolResult":
        """Create a successful result."""
        return cls(success=True, data=data)

    @classmethod
    def fail(
        cls,
        code: ToolErrorCode | str,
        message: str,
        details: dict[str, Any] | None = None,
        suggestions: list[str] | None = None,
    ) -> "ToolResult":
        """Create a failed result with error details."""
        error = {
            "code": code if isinstance(code, str) else code.value,
            "message": message,
        }
        if details:
            error["details"] = details
        if suggestions:
            error["suggestions"] = suggestions

        return cls(success=False, error=error)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        if self.success:
            return {"success": True, **self.data}
        else:
            return {"success": False, "error": self.error}


@dataclass
class CustomerContext:
    """Customer information for tools."""

    name: str | None = None
    email: str | None = None
    phone: str | None = None


@dataclass
class TenantContext:
    """Tenant information for tools."""

    name: str = "SkyWay Airlines"
    support_email: str = "support@skyway.com"


@dataclass
class ToolContext:
    """
    Context provided to tools during execution.

    Contains tenant, customer, and conversation information.
    """

    tenant_id: str
    conversation_id: str | None = None
    customer_id: str | None = None
    booking_pnr: str | None = None  # Current booking being discussed
    channel: str = "chat"

    # Customer and tenant info for tools that need them (e.g., email)
    customer: CustomerContext | None = None
    tenant: TenantContext | None = None

    # Additional context that tools might need
    extra: dict[str, Any] = field(default_factory=dict)


class BaseTool(ABC):
    """
    Base class for all agent tools.

    Each tool must define:
    - name: Unique tool identifier
    - description: What the tool does (shown to LLM)
    - parameters: JSON schema for parameters
    - execute(): The actual implementation
    """

    # Class variables that subclasses must define
    name: ClassVar[str]
    description: ClassVar[str]

    @classmethod
    @abstractmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        """
        Return JSON schema for tool parameters.

        This schema is provided to the LLM for tool calling.
        """
        pass

    @abstractmethod
    async def execute(self, context: ToolContext, **kwargs: Any) -> ToolResult:
        """
        Execute the tool with given parameters.

        Args:
            context: Tool execution context (tenant, conversation, etc.)
            **kwargs: Tool-specific parameters

        Returns:
            ToolResult with success/failure and data
        """
        pass

    @classmethod
    def to_openai_function(cls) -> dict[str, Any]:
        """
        Convert tool to OpenAI function calling format.

        This format is used by OpenRouter and most LLM APIs.
        """
        return {
            "type": "function",
            "function": {
                "name": cls.name,
                "description": cls.description,
                "parameters": cls.get_parameters_schema(),
            },
        }


class ToolRegistry:
    """
    Registry of available tools.

    Manages tool instances and provides lookup by name.
    """

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool instance."""
        self._tools[tool.name] = tool
        logger.debug(f"Registered tool: {tool.name}")

    def get(self, name: str) -> BaseTool | None:
        """Get a tool by name."""
        return self._tools.get(name)

    def get_all(self) -> list[BaseTool]:
        """Get all registered tools."""
        return list(self._tools.values())

    def get_names(self) -> list[str]:
        """Get names of all registered tools."""
        return list(self._tools.keys())

    def to_openai_functions(self, tool_names: list[str] | None = None) -> list[dict[str, Any]]:
        """
        Convert tools to OpenAI function calling format.

        Args:
            tool_names: Optional list of specific tools to include.
                       If None, includes all tools.

        Returns:
            List of function definitions for the LLM.
        """
        tools_to_convert = (
            [self._tools[name] for name in tool_names if name in self._tools]
            if tool_names
            else self._tools.values()
        )

        return [tool.to_openai_function() for tool in tools_to_convert]

    async def execute(
        self,
        tool_name: str,
        context: ToolContext,
        arguments: dict[str, Any],
    ) -> ToolResult:
        """
        Execute a tool by name.

        Args:
            tool_name: Name of the tool to execute
            context: Execution context
            arguments: Tool arguments

        Returns:
            ToolResult from the tool execution
        """
        tool = self.get(tool_name)

        if tool is None:
            logger.error(f"Tool not found: {tool_name}")
            return ToolResult.fail(
                ToolErrorCode.NOT_FOUND,
                f"Tool '{tool_name}' not found",
                suggestions=["Check tool name spelling", f"Available tools: {self.get_names()}"],
            )

        try:
            logger.info(f"Executing tool: {tool_name} with args: {arguments}")
            result = await tool.execute(context, **arguments)
            logger.info(f"Tool {tool_name} completed: success={result.success}")
            return result

        except TypeError as e:
            logger.error(f"Invalid parameters for tool {tool_name}: {e}")
            return ToolResult.fail(
                ToolErrorCode.INVALID_PARAMETERS,
                f"Invalid parameters: {str(e)}",
                details={"provided": arguments},
            )

        except Exception as e:
            logger.exception(f"Tool {tool_name} failed with error")
            return ToolResult.fail(
                ToolErrorCode.INTERNAL_ERROR,
                f"Tool execution failed: {str(e)}",
            )


# Global tool registry
_registry: ToolRegistry | None = None


def get_tool_registry() -> ToolRegistry:
    """Get the global tool registry."""
    global _registry
    if _registry is None:
        _registry = ToolRegistry()
        _initialize_default_tools(_registry)
    return _registry


def _initialize_default_tools(registry: ToolRegistry) -> None:
    """Initialize the registry with default tools."""
    # Import here to avoid circular imports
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

    # Register all tools
    tools = [
        GetFlightStatusTool(),
        SearchFlightsTool(),
        LookupBookingTool(),
        ModifyBookingTool(),
        CancelBookingTool(),
        GetSeatMapTool(),
        SelectSeatTool(),
        SearchKnowledgeBaseTool(),
        EscalateToHumanTool(),
        TransferToComplaintsTool(),
        TransferToVIPTool(),
        SendNotificationTool(),
        SendEmailTool(),
        GetCustomerEmailTool(),
    ]

    for tool in tools:
        registry.register(tool)

    logger.info(f"Initialized {len(tools)} tools in registry")
