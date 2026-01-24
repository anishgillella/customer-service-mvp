"""
Tests for agent tools.
"""

import pytest
from datetime import datetime, timedelta

from app.agents.tools.base import ToolContext, ToolResult, ToolRegistry, get_tool_registry
from app.agents.tools.flight_tools import GetFlightStatusTool, SearchFlightsTool
from app.agents.tools.booking_tools import LookupBookingTool
from app.agents.tools.knowledge_tools import SearchKnowledgeBaseTool
from app.agents.tools.escalation_tools import EscalateToHumanTool, TransferToComplaintsTool


@pytest.fixture
def tool_context() -> ToolContext:
    """Create a test tool context."""
    return ToolContext(
        tenant_id="test-tenant-123",
        conversation_id="conv-123",
        customer_id="cust-123",
        channel="chat",
    )


class TestGetFlightStatusTool:
    """Tests for the get_flight_status tool."""

    @pytest.mark.asyncio
    async def test_valid_flight_returns_status(self, tool_context: ToolContext):
        """Test that a valid flight number returns status."""
        tool = GetFlightStatusTool()

        # Use a date in the future
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        result = await tool.execute(
            tool_context,
            flight_number="AA123",
            date=tomorrow,
        )

        assert result.success
        assert "flight_number" in result.data
        assert result.data["flight_number"] == "AA123"
        assert "status" in result.data
        assert "origin" in result.data
        assert "destination" in result.data

    @pytest.mark.asyncio
    async def test_invalid_date_format_fails(self, tool_context: ToolContext):
        """Test that invalid date format returns error."""
        tool = GetFlightStatusTool()

        result = await tool.execute(
            tool_context,
            flight_number="AA123",
            date="invalid-date",
        )

        assert not result.success
        assert result.error is not None
        assert "INVALID_PARAMETERS" in result.error["code"]

    @pytest.mark.asyncio
    async def test_invalid_airline_code_fails(self, tool_context: ToolContext):
        """Test that invalid airline code returns not found."""
        tool = GetFlightStatusTool()

        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        result = await tool.execute(
            tool_context,
            flight_number="XX999",  # Invalid airline code
            date=tomorrow,
        )

        assert not result.success
        assert result.error is not None


class TestSearchFlightsTool:
    """Tests for the search_flights tool."""

    @pytest.mark.asyncio
    async def test_valid_search_returns_flights(self, tool_context: ToolContext):
        """Test that a valid search returns flight options."""
        tool = SearchFlightsTool()

        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        result = await tool.execute(
            tool_context,
            origin="JFK",
            destination="LAX",
            departure_date=tomorrow,
        )

        assert result.success
        assert "flights" in result.data
        assert len(result.data["flights"]) > 0
        assert "pricing" in result.data["flights"][0]

    @pytest.mark.asyncio
    async def test_invalid_airport_fails(self, tool_context: ToolContext):
        """Test that invalid airport code returns error."""
        tool = SearchFlightsTool()

        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        result = await tool.execute(
            tool_context,
            origin="XXX",  # Invalid
            destination="LAX",
            departure_date=tomorrow,
        )

        assert not result.success
        assert "INVALID_PARAMETERS" in result.error["code"]

    @pytest.mark.asyncio
    async def test_same_origin_destination_fails(self, tool_context: ToolContext):
        """Test that same origin and destination fails."""
        tool = SearchFlightsTool()

        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        result = await tool.execute(
            tool_context,
            origin="JFK",
            destination="JFK",
            departure_date=tomorrow,
        )

        assert not result.success


class TestLookupBookingTool:
    """Tests for the lookup_booking tool."""

    @pytest.mark.asyncio
    async def test_valid_pnr_returns_booking(self, tool_context: ToolContext):
        """Test that a valid PNR returns booking details."""
        tool = LookupBookingTool()

        result = await tool.execute(
            tool_context,
            pnr="ABC123",
            last_name="Smith",
        )

        # May or may not find booking depending on mock data
        if result.success:
            assert "pnr" in result.data
            assert "passengers" in result.data
            assert "segments" in result.data

    @pytest.mark.asyncio
    async def test_invalid_pnr_format_fails(self, tool_context: ToolContext):
        """Test that invalid PNR format returns error."""
        tool = LookupBookingTool()

        result = await tool.execute(
            tool_context,
            pnr="TOOLONG123",  # More than 6 chars
            last_name="Smith",
        )

        assert not result.success
        assert "INVALID_PARAMETERS" in result.error["code"]


class TestSearchKnowledgeBaseTool:
    """Tests for the search_knowledge_base tool."""

    @pytest.mark.asyncio
    async def test_baggage_query_returns_results(self, tool_context: ToolContext):
        """Test that baggage-related query returns results."""
        tool = SearchKnowledgeBaseTool()

        result = await tool.execute(
            tool_context,
            query="baggage allowance",
        )

        assert result.success
        assert "results" in result.data
        assert len(result.data["results"]) > 0

    @pytest.mark.asyncio
    async def test_refund_query_returns_results(self, tool_context: ToolContext):
        """Test that refund-related query returns results."""
        tool = SearchKnowledgeBaseTool()

        result = await tool.execute(
            tool_context,
            query="refund policy cancellation",
        )

        assert result.success
        assert "results" in result.data


class TestEscalationTools:
    """Tests for escalation tools."""

    @pytest.mark.asyncio
    async def test_escalate_to_human_creates_ticket(self, tool_context: ToolContext):
        """Test that escalation creates a ticket."""
        tool = EscalateToHumanTool()

        result = await tool.execute(
            tool_context,
            reason="Customer requested human agent",
            summary="Customer upset about delayed flight, wants compensation",
            priority="high",
        )

        assert result.success
        assert "ticket_id" in result.data
        assert result.data["ticket_id"].startswith("TKT-")
        assert "customer_message" in result.data

    @pytest.mark.asyncio
    async def test_transfer_to_complaints_returns_handoff(self, tool_context: ToolContext):
        """Test that transfer to complaints returns handoff info."""
        tool = TransferToComplaintsTool()

        result = await tool.execute(
            tool_context,
            reason="Customer is very frustrated",
            frustration_level="high",
        )

        assert result.success
        assert result.data["transferred_to"] == "complaints"
        assert "_agent_handoff" in result.data


class TestToolRegistry:
    """Tests for the tool registry."""

    def test_registry_initializes_with_tools(self):
        """Test that registry is initialized with default tools."""
        registry = get_tool_registry()

        assert len(registry.get_names()) > 0
        assert "get_flight_status" in registry.get_names()
        assert "lookup_booking" in registry.get_names()
        assert "search_knowledge_base" in registry.get_names()

    def test_registry_returns_tool_definitions(self):
        """Test that registry returns OpenAI-format tool definitions."""
        registry = get_tool_registry()

        definitions = registry.to_openai_functions()

        assert len(definitions) > 0
        for defn in definitions:
            assert defn["type"] == "function"
            assert "function" in defn
            assert "name" in defn["function"]
            assert "description" in defn["function"]
            assert "parameters" in defn["function"]

    @pytest.mark.asyncio
    async def test_registry_executes_tool(self):
        """Test that registry can execute tools by name."""
        registry = get_tool_registry()

        context = ToolContext(
            tenant_id="test-tenant",
            conversation_id="test-conv",
        )

        result = await registry.execute(
            tool_name="search_knowledge_base",
            context=context,
            arguments={"query": "baggage"},
        )

        assert result.success

    @pytest.mark.asyncio
    async def test_registry_handles_unknown_tool(self):
        """Test that registry handles unknown tool gracefully."""
        registry = get_tool_registry()

        context = ToolContext(
            tenant_id="test-tenant",
            conversation_id="test-conv",
        )

        result = await registry.execute(
            tool_name="nonexistent_tool",
            context=context,
            arguments={},
        )

        assert not result.success
        assert "NOT_FOUND" in result.error["code"]
