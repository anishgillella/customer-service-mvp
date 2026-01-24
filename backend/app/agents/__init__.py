"""
AI Agents module.

Contains the 3 persona-based agents:
- Main Support Agent: Professional, efficient, handles 90% of conversations
- Complaints Agent: Empathetic, calm, handles frustrated customers
- VIP Concierge Agent: Sophisticated, personal, handles premium customers
"""

from app.agents.base import (
    BaseAgent,
    AgentResponse,
    AgentContext,
    AgentType,
    CustomerInfo,
    TenantInfo,
)
from app.agents.main_support import MainSupportAgent
from app.agents.complaints import ComplaintsAgent
from app.agents.vip_concierge import VIPConciergeAgent
from app.agents.orchestrator import AgentOrchestrator, get_orchestrator

__all__ = [
    "BaseAgent",
    "AgentResponse",
    "AgentContext",
    "AgentType",
    "CustomerInfo",
    "TenantInfo",
    "MainSupportAgent",
    "ComplaintsAgent",
    "VIPConciergeAgent",
    "AgentOrchestrator",
    "get_orchestrator",
]
