"""
Tests for agent orchestrator.
"""

import pytest
from unittest.mock import AsyncMock, patch

from app.agents.orchestrator import AgentOrchestrator, ConversationState
from app.agents.base import AgentType, CustomerInfo, TenantInfo


@pytest.fixture
def tenant_info() -> TenantInfo:
    """Create test tenant info."""
    return TenantInfo(
        id="test-tenant-123",
        name="Test Airlines",
        company_type="airline",
        support_email="support@test.com",
        support_phone="1-800-TEST",
    )


@pytest.fixture
def regular_customer() -> CustomerInfo:
    """Create a regular (non-VIP) customer."""
    return CustomerInfo(
        id="cust-123",
        name="John Smith",
        email="john@example.com",
        loyalty_tier="standard",
        is_vip=False,
    )


@pytest.fixture
def vip_customer() -> CustomerInfo:
    """Create a VIP customer."""
    return CustomerInfo(
        id="cust-456",
        name="Jane VIP",
        email="jane@example.com",
        loyalty_tier="gold",
        is_vip=True,
    )


class TestAgentSelection:
    """Tests for initial agent selection."""

    @pytest.mark.asyncio
    async def test_regular_customer_gets_main_support(
        self,
        tenant_info: TenantInfo,
        regular_customer: CustomerInfo,
    ):
        """Test that regular customers are routed to main support."""
        orchestrator = AgentOrchestrator()

        state = await orchestrator.start_conversation(
            conversation_id="conv-1",
            tenant=tenant_info,
            customer=regular_customer,
            initial_message="Hi, I need help with my booking",
        )

        assert state.current_agent == AgentType.MAIN_SUPPORT

    @pytest.mark.asyncio
    async def test_vip_customer_gets_vip_concierge(
        self,
        tenant_info: TenantInfo,
        vip_customer: CustomerInfo,
    ):
        """Test that VIP customers are routed to VIP concierge."""
        orchestrator = AgentOrchestrator()

        state = await orchestrator.start_conversation(
            conversation_id="conv-2",
            tenant=tenant_info,
            customer=vip_customer,
            initial_message="Hello, I need assistance",
        )

        assert state.current_agent == AgentType.VIP_CONCIERGE

    @pytest.mark.asyncio
    async def test_no_customer_gets_main_support(self, tenant_info: TenantInfo):
        """Test that anonymous users are routed to main support."""
        orchestrator = AgentOrchestrator()

        state = await orchestrator.start_conversation(
            conversation_id="conv-3",
            tenant=tenant_info,
            customer=None,
            initial_message="Is my flight on time?",
        )

        assert state.current_agent == AgentType.MAIN_SUPPORT


class TestConversationState:
    """Tests for conversation state management."""

    @pytest.mark.asyncio
    async def test_conversation_state_is_stored(self, tenant_info: TenantInfo):
        """Test that conversation state is stored."""
        orchestrator = AgentOrchestrator()

        await orchestrator.start_conversation(
            conversation_id="conv-test",
            tenant=tenant_info,
        )

        state = orchestrator.get_conversation_state("conv-test")
        assert state is not None
        assert state.conversation_id == "conv-test"

    @pytest.mark.asyncio
    async def test_update_customer_updates_state(
        self,
        tenant_info: TenantInfo,
        vip_customer: CustomerInfo,
    ):
        """Test that customer updates are reflected in state."""
        orchestrator = AgentOrchestrator()

        await orchestrator.start_conversation(
            conversation_id="conv-update",
            tenant=tenant_info,
            customer=None,
        )

        orchestrator.update_customer("conv-update", vip_customer)

        state = orchestrator.get_conversation_state("conv-update")
        assert state.customer is not None
        assert state.customer.name == "Jane VIP"

    @pytest.mark.asyncio
    async def test_update_booking_updates_state(self, tenant_info: TenantInfo):
        """Test that booking updates are reflected in state."""
        orchestrator = AgentOrchestrator()

        await orchestrator.start_conversation(
            conversation_id="conv-booking",
            tenant=tenant_info,
        )

        orchestrator.update_booking("conv-booking", "ABC123")

        state = orchestrator.get_conversation_state("conv-booking")
        assert state.booking_pnr == "ABC123"

    @pytest.mark.asyncio
    async def test_end_conversation_removes_state(self, tenant_info: TenantInfo):
        """Test that ending conversation removes state."""
        orchestrator = AgentOrchestrator()

        await orchestrator.start_conversation(
            conversation_id="conv-end",
            tenant=tenant_info,
        )

        orchestrator.end_conversation("conv-end")

        state = orchestrator.get_conversation_state("conv-end")
        assert state is None


class TestFrustrationTracking:
    """Tests for frustration analysis and tracking."""

    def test_frustration_trend_stable_with_few_messages(self):
        """Test that frustration trend is stable with few data points."""
        state = ConversationState(
            conversation_id="test",
            tenant=TenantInfo(id="t", name="Test"),
        )
        state.frustration_history = [0.3]

        assert state.frustration_trend == "stable"

    def test_frustration_trend_increasing(self):
        """Test that increasing frustration is detected."""
        state = ConversationState(
            conversation_id="test",
            tenant=TenantInfo(id="t", name="Test"),
        )
        state.frustration_history = [0.2, 0.4, 0.6]

        assert state.frustration_trend == "increasing"

    def test_frustration_trend_decreasing(self):
        """Test that decreasing frustration is detected."""
        state = ConversationState(
            conversation_id="test",
            tenant=TenantInfo(id="t", name="Test"),
        )
        state.frustration_history = [0.8, 0.5, 0.3]

        assert state.frustration_trend == "decreasing"


class TestAgentHandoffs:
    """Tests for agent handoff logic."""

    def test_main_to_complaints_on_high_frustration(self, tenant_info: TenantInfo):
        """Test handoff from main support to complaints on high frustration."""
        orchestrator = AgentOrchestrator()

        state = ConversationState(
            conversation_id="test",
            tenant=tenant_info,
            current_agent=AgentType.MAIN_SUPPORT,
            current_frustration=0.85,
        )
        state.frustration_history = [0.5, 0.7, 0.85]  # Increasing

        should_switch, target = orchestrator._check_agent_switch(
            state,
            "This is unacceptable!"
        )

        assert should_switch
        assert target == AgentType.COMPLAINTS

    def test_main_to_complaints_on_complaint_keywords(self, tenant_info: TenantInfo):
        """Test handoff on complaint-related keywords."""
        orchestrator = AgentOrchestrator()

        state = ConversationState(
            conversation_id="test",
            tenant=tenant_info,
            current_agent=AgentType.MAIN_SUPPORT,
            current_frustration=0.5,
        )

        should_switch, target = orchestrator._check_agent_switch(
            state,
            "I want compensation for this ridiculous delay!"
        )

        assert should_switch
        assert target == AgentType.COMPLAINTS

    def test_any_to_vip_when_vip_discovered(
        self,
        tenant_info: TenantInfo,
        vip_customer: CustomerInfo,
    ):
        """Test handoff to VIP when VIP status is discovered."""
        orchestrator = AgentOrchestrator()

        state = ConversationState(
            conversation_id="test",
            tenant=tenant_info,
            current_agent=AgentType.MAIN_SUPPORT,
            customer=vip_customer,
        )

        should_switch, target = orchestrator._check_agent_switch(
            state,
            "Can you help me?"
        )

        assert should_switch
        assert target == AgentType.VIP_CONCIERGE

    def test_no_switch_for_calm_regular_customer(
        self,
        tenant_info: TenantInfo,
        regular_customer: CustomerInfo,
    ):
        """Test no handoff for calm regular customer."""
        orchestrator = AgentOrchestrator()

        state = ConversationState(
            conversation_id="test",
            tenant=tenant_info,
            current_agent=AgentType.MAIN_SUPPORT,
            customer=regular_customer,
            current_frustration=0.2,
        )

        should_switch, target = orchestrator._check_agent_switch(
            state,
            "What time does my flight leave?"
        )

        assert not should_switch
        assert target is None
