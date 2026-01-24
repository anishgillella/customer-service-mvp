"""
Knowledge base tools for AI agents.

Provides RAG-like search over tenant knowledge base.
Uses mock data for MVP, designed for pgvector integration.
"""

import logging
import random
from typing import Any, ClassVar

from app.agents.tools.base import BaseTool, ToolContext, ToolResult

logger = logging.getLogger(__name__)


# Mock knowledge base documents
MOCK_KNOWLEDGE_BASE = [
    {
        "id": "doc_baggage_policy",
        "title": "Baggage Allowance Policy",
        "category": "policy",
        "content": """
Economy passengers are entitled to one carry-on bag (max 10kg, 55x40x23cm) and one personal item (purse, laptop bag).
Checked baggage must be purchased separately or is included for premium fare classes.

Checked baggage allowances:
- Economy Basic: No free checked bag, can purchase for $35-50
- Economy Standard: One checked bag (23kg) included
- Premium Economy: Two checked bags (23kg each) included
- Business Class: Two checked bags (32kg each) included
- First Class: Three checked bags (32kg each) included

Oversized/overweight fees:
- 23-32kg: $50 extra
- 32-45kg: $100 extra (requires special handling)
- Over 45kg: Not accepted

Sports equipment and musical instruments are subject to special handling fees.
        """,
        "keywords": ["baggage", "luggage", "carry-on", "checked bag", "weight", "allowance"],
    },
    {
        "id": "doc_refund_policy",
        "title": "Refund and Cancellation Policy",
        "category": "policy",
        "content": """
Refund eligibility depends on fare type and timing:

REFUNDABLE FARES:
- Full refund available anytime before departure
- Processing time: 5-7 business days
- Refund to original payment method

NON-REFUNDABLE FARES:
- Cancellation fee applies (typically $75-200 depending on route)
- Remaining value may be issued as travel credit
- Travel credit valid for 12 months from original booking

CANCELLATION TIMING:
- More than 7 days before: Standard cancellation terms apply
- 24-72 hours before: Additional fee may apply
- Less than 24 hours / No-show: Fare typically forfeited

24-HOUR FLEXIBLE BOOKING:
All bookings can be cancelled within 24 hours of purchase for a full refund, regardless of fare type.
        """,
        "keywords": ["refund", "cancel", "cancellation", "money back", "policy"],
    },
    {
        "id": "doc_eu261",
        "title": "EU261 Passenger Rights",
        "category": "policy",
        "content": """
EU Regulation 261/2004 provides compensation for:

FLIGHT DELAYS (3+ hours at final destination):
- Under 1,500 km: €250
- 1,500-3,500 km: €400
- Over 3,500 km: €600

FLIGHT CANCELLATIONS:
Same compensation as delays, unless:
- Notified 14+ days in advance
- Offered alternative flight with similar timing
- Extraordinary circumstances (weather, strikes, security)

DENIED BOARDING (overbooking):
Same compensation as delays, plus:
- Right to choose refund or rebooking
- Meals and refreshments while waiting
- Hotel accommodation if overnight delay

ELIGIBILITY:
- Flights departing from EU airports (any airline)
- Flights arriving in EU on EU-based airlines
- Must have confirmed reservation
- Must check in on time

CLAIM PERIOD: Up to 6 years depending on country.
        """,
        "keywords": ["eu261", "compensation", "delay", "cancelled", "rights", "europe"],
    },
    {
        "id": "doc_checkin",
        "title": "Online Check-in Guide",
        "category": "procedure",
        "content": """
ONLINE CHECK-IN AVAILABILITY:
- Opens: 24 hours before departure
- Closes: 2 hours before departure (domestic), 3 hours (international)

CHECK-IN PROCESS:
1. Visit airline website or app
2. Enter PNR and last name
3. Verify passport/travel documents (international)
4. Select or confirm seats
5. Add any extras (baggage, meals)
6. Download or print boarding pass

MOBILE BOARDING PASS:
- Add to Apple Wallet or Google Pay
- Screenshot acceptable at most airports
- Keep phone charged!

AIRPORT CHECK-IN REQUIREMENTS:
Even with online check-in, visit the counter if:
- Traveling with infants
- Require wheelchair assistance
- Need to check oversized items
- First time using passport
- Visa check required

BAGGAGE DROP:
After online check-in, use expedited bag drop counters at the airport.
        """,
        "keywords": ["check-in", "checkin", "boarding pass", "online", "mobile"],
    },
    {
        "id": "doc_seat_selection",
        "title": "Seat Selection Information",
        "category": "procedure",
        "content": """
SEAT TYPES:
- Standard seats: Free or included with fare
- Extra legroom: Additional fee ($15-75)
- Exit row: Additional fee, restrictions apply (must be able to assist in emergency)
- Premium positions (front rows): Additional fee

SEAT SELECTION TIMING:
- At booking: Best selection, may include fee
- At online check-in: Limited availability
- At airport: Very limited, may be assigned

FAMILIES WITH CHILDREN:
Airlines make reasonable efforts to seat children near parents at no extra charge. If seated separately, inform crew at boarding.

SEAT CHANGE FEES:
- Changes before check-in: Usually free within same category
- Changes after check-in: May require fee
- Upgrades: Pay difference in seat price

SEAT MAP AVAILABILITY:
Use the mobile app or website to view current seat availability and make selections.
        """,
        "keywords": ["seat", "selection", "legroom", "exit row", "window", "aisle"],
    },
    {
        "id": "doc_special_assistance",
        "title": "Special Assistance & Accessibility",
        "category": "procedure",
        "content": """
MOBILITY ASSISTANCE:
- Wheelchair service available at all airports
- Request at least 48 hours before travel
- Meet & assist from curb to gate and onboard
- No additional charge

TRAVELING WITH MEDICAL EQUIPMENT:
- CPAP machines: Allowed as carry-on
- Oxygen: Must be FAA-approved portable concentrator
- Medications: Carry in original packaging with prescription
- Syringes: Bring doctor's note

SERVICE ANIMALS:
- Trained service dogs permitted in cabin
- Documentation required for international flights
- Contact airline at least 48 hours before

HEARING/VISUAL IMPAIRMENTS:
- Priority boarding available
- In-flight safety briefing in accessible format
- Assistance with navigation through airport

UNACCOMPANIED MINORS:
- Available for children 5-14 years
- Fee: $100-150 each way
- Dedicated staff supervision throughout journey
        """,
        "keywords": ["wheelchair", "disability", "assistance", "medical", "special needs"],
    },
]


def _calculate_relevance(query: str, doc: dict) -> float:
    """Calculate simple relevance score based on keyword matching."""
    query_lower = query.lower()
    score = 0.0

    # Check title match
    if any(word in doc["title"].lower() for word in query_lower.split()):
        score += 0.3

    # Check keyword match
    for keyword in doc["keywords"]:
        if keyword in query_lower:
            score += 0.2

    # Check content match
    content_lower = doc["content"].lower()
    for word in query_lower.split():
        if len(word) > 3 and word in content_lower:
            score += 0.05

    # Add some randomness for variety
    score += random.uniform(0, 0.1)

    return min(score, 1.0)


class SearchKnowledgeBaseTool(BaseTool):
    """
    Searches the tenant's knowledge base using semantic search.
    """

    name: ClassVar[str] = "search_knowledge_base"
    description: ClassVar[str] = (
        "Search the knowledge base for policies, procedures, and FAQs. "
        "Use this when you need to find information about company policies, "
        "procedures, or to answer questions about services. "
        "Returns relevant documents with content and relevance scores."
    )

    @classmethod
    def get_parameters_schema(cls) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query (natural language)",
                },
                "category": {
                    "type": "string",
                    "description": "Filter by category (optional)",
                    "enum": ["policy", "procedure", "faq"],
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results (default: 3)",
                    "default": 3,
                },
            },
            "required": ["query"],
        }

    async def execute(
        self,
        context: ToolContext,
        query: str,
        category: str | None = None,
        limit: int = 3,
    ) -> ToolResult:
        """Search knowledge base."""
        logger.info(f"Searching knowledge base: {query}")

        # Filter by category if specified
        docs = MOCK_KNOWLEDGE_BASE
        if category:
            docs = [d for d in docs if d["category"] == category]

        # Calculate relevance scores
        scored_docs = []
        for doc in docs:
            score = _calculate_relevance(query, doc)
            if score > 0.1:  # Minimum relevance threshold
                scored_docs.append({
                    "id": doc["id"],
                    "title": doc["title"],
                    "category": doc["category"],
                    "content": doc["content"].strip(),
                    "relevance_score": round(score, 2),
                })

        # Sort by relevance and limit
        scored_docs.sort(key=lambda x: x["relevance_score"], reverse=True)
        results = scored_docs[:limit]

        return ToolResult.ok({
            "results": results,
            "total_found": len(scored_docs),
            "query_understood_as": query,
        })
