"""
Seed knowledge base with travel-related documents.

Run with: python -m scripts.seed_knowledge_data
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, func, delete

from app.core.database import async_session_maker
from app.models import KnowledgeDocument, Tenant
from app.models.knowledge_document import DocumentCategory


# Knowledge documents to seed
KNOWLEDGE_DOCUMENTS = [
    {
        "title": "Baggage Allowance Policy",
        "category": DocumentCategory.POLICY,
        "content": """Economy passengers are entitled to one carry-on bag (max 10kg, 55x40x23cm) and one personal item (purse, laptop bag).
Checked baggage must be purchased separately or is included for premium fare classes.

CHECKED BAGGAGE ALLOWANCES:
- Economy Basic: No free checked bag, can purchase for $35-50
- Economy Standard: One checked bag (23kg) included
- Premium Economy: Two checked bags (23kg each) included
- Business Class: Two checked bags (32kg each) included
- First Class: Three checked bags (32kg each) included

OVERSIZED/OVERWEIGHT FEES:
- 23-32kg: $50 extra
- 32-45kg: $100 extra (requires special handling)
- Over 45kg: Not accepted

Sports equipment and musical instruments are subject to special handling fees. Golf bags, skis, and surfboards may incur additional charges of $50-100 each way.

PROHIBITED ITEMS:
- Lithium batteries over 100Wh in checked baggage
- Flammable liquids
- Compressed gases
- Sharp objects in carry-on""",
        "metadata": {
            "keywords": ["baggage", "luggage", "carry-on", "checked bag", "weight", "allowance"],
            "last_reviewed": "2024-01-15",
            "version": "2.1",
        },
    },
    {
        "title": "Refund and Cancellation Policy",
        "category": DocumentCategory.POLICY,
        "content": """Refund eligibility depends on fare type and timing:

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
All bookings can be cancelled within 24 hours of purchase for a full refund, regardless of fare type. This applies to bookings made at least 7 days before departure.

REBOOKING OPTIONS:
- Same-day flight changes: May be available for $50 fee (subject to availability)
- Date changes: Fare difference plus change fee ($75-150)
- Name corrections: Minor corrections free, full name changes not permitted

REFUND METHODS:
- Original credit card: 5-7 business days
- Travel credit: Instant
- Bank transfer: 10-14 business days (fee may apply)""",
        "metadata": {
            "keywords": ["refund", "cancel", "cancellation", "money back", "policy", "rebooking"],
            "last_reviewed": "2024-02-01",
            "version": "3.0",
        },
    },
    {
        "title": "EU261 Passenger Rights",
        "category": DocumentCategory.POLICY,
        "content": """EU Regulation 261/2004 provides compensation for:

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
- Transport between airport and hotel

ELIGIBILITY:
- Flights departing from EU airports (any airline)
- Flights arriving in EU on EU-based airlines
- Must have confirmed reservation
- Must check in on time
- Does not apply to free tickets or discounted staff tickets

EXTRAORDINARY CIRCUMSTANCES:
The following are generally not compensable:
- Severe weather conditions
- Air traffic control restrictions
- Security risks
- Political instability
- Hidden manufacturing defects

CLAIM PERIOD: Up to 6 years depending on country.

HOW TO CLAIM:
1. Keep all documentation (boarding pass, receipts)
2. Request written confirmation of delay/cancellation from airline
3. Submit claim to airline with supporting evidence
4. If rejected, contact national enforcement body or ADR""",
        "metadata": {
            "keywords": ["eu261", "compensation", "delay", "cancelled", "rights", "europe", "regulation"],
            "last_reviewed": "2024-01-20",
            "version": "2.0",
        },
    },
    {
        "title": "Online Check-in Guide",
        "category": DocumentCategory.PROCEDURE,
        "content": """ONLINE CHECK-IN AVAILABILITY:
- Opens: 24 hours before departure (48 hours for some airlines)
- Closes: 2 hours before departure (domestic), 3 hours (international)

CHECK-IN PROCESS:
1. Visit airline website or mobile app
2. Enter PNR/booking reference and last name
3. Verify passport/travel documents (international flights)
4. Select or confirm seats
5. Add any extras (baggage, meals, priority boarding)
6. Download or print boarding pass

MOBILE BOARDING PASS:
- Add to Apple Wallet or Google Pay for easy access
- Screenshot acceptable at most airports
- Keep phone charged throughout journey
- Some countries still require printed pass

WHEN ONLINE CHECK-IN IS NOT AVAILABLE:
- Unaccompanied minors
- Passengers requiring wheelchair assistance
- Travel with live animals
- Group bookings (10+ passengers)
- Certain visa requirements

AIRPORT CHECK-IN REQUIREMENTS:
Even with online check-in, visit the counter if:
- Traveling with infants on lap
- Require wheelchair or special assistance
- Need to check oversized items
- First time using a new passport
- Visa verification required
- Dangerous goods to declare

BAGGAGE DROP:
After online check-in, use expedited bag drop counters. These are typically faster than full-service check-in desks.

RECOMMENDED ARRIVAL TIMES:
- Domestic: 90 minutes before departure
- International: 3 hours before departure
- During peak periods: Add 30-60 minutes""",
        "metadata": {
            "keywords": ["check-in", "checkin", "boarding pass", "online", "mobile", "airport"],
            "last_reviewed": "2024-01-10",
            "version": "1.5",
        },
    },
    {
        "title": "Seat Selection Information",
        "category": DocumentCategory.PROCEDURE,
        "content": """SEAT TYPES AND PRICING:
- Standard seats: Free or included with fare
- Extra legroom seats: $15-75 additional
- Exit row seats: $25-100 (restrictions apply)
- Premium positions (bulkhead, front rows): $20-50
- Window/aisle preference: Often free at check-in

EXIT ROW REQUIREMENTS:
Passengers must be:
- At least 15 years old
- Physically capable of operating emergency exit
- Able to understand crew instructions in English
- Willing to assist in an emergency
- Not traveling with infants or small children

SEAT SELECTION TIMING:
- At booking: Best selection, may include fee
- At online check-in (24h before): Limited availability
- At airport: Very limited, may be assigned

FAMILIES WITH CHILDREN:
Airlines make reasonable efforts to seat children (under 12) near parents at no extra charge. If seated separately:
- Inform crew at boarding
- They will assist with seating arrangements
- For children under 5, airline must seat with adult

SEAT CHANGE FEES:
- Changes before check-in: Usually free within same category
- Changes after check-in: May require fee
- Upgrades: Pay difference in seat price
- Downgrades: Refund of seat fee paid

SEAT MAPS:
Use the mobile app or website to view current seat availability. Seat maps show:
- Available seats in green
- Occupied seats in gray
- Extra legroom seats marked
- Exit rows highlighted

TIPS FOR BETTER SEATS:
- Book early for best selection
- Check back frequently for cancellations
- Elite status members get priority access
- Check in exactly when window opens""",
        "metadata": {
            "keywords": ["seat", "selection", "legroom", "exit row", "window", "aisle", "upgrade"],
            "last_reviewed": "2024-02-05",
            "version": "2.2",
        },
    },
    {
        "title": "Special Assistance & Accessibility",
        "category": DocumentCategory.PROCEDURE,
        "content": """MOBILITY ASSISTANCE:
- Wheelchair service available at all airports
- Request at least 48 hours before travel
- Meet & assist from curb to gate and onboard
- No additional charge for wheelchair service

TYPES OF WHEELCHAIR SERVICE:
- WCHR: Passenger can walk short distances, needs wheelchair for long distances
- WCHS: Passenger can walk to/from seat, needs assistance on stairs
- WCHC: Passenger completely immobile, needs to be carried

TRAVELING WITH MEDICAL EQUIPMENT:
- CPAP machines: Allowed as carry-on, free of charge
- Oxygen: Must be FAA-approved portable concentrator
- Medications: Carry in original packaging with prescription
- Syringes: Bring doctor's note for security
- Mobility aids (canes, crutches): Free in cabin

SERVICE ANIMALS:
- Trained service dogs permitted in cabin
- Documentation required for international flights
- Contact airline at least 48 hours before
- Emotional support animals: Policies vary by airline

HEARING/VISUAL IMPAIRMENTS:
- Priority boarding available
- In-flight safety briefing in accessible format
- Assistance with navigation through airport
- Braille safety cards on request

UNACCOMPANIED MINORS (UM):
- Available for children 5-14 years (some airlines 5-17)
- Fee: $100-150 each way
- Dedicated staff supervision throughout journey
- Parent/guardian must wait until takeoff
- Designated adult must meet at destination

TRAVELING WITH MEDICAL CONDITIONS:
- MEDIF form may be required
- Doctor's clearance for recent surgery (within 10 days)
- Supplemental oxygen bookings need 48h notice
- Pacemaker users: Inform security screening

ALLERGIES:
- Notify airline of severe allergies at booking
- Consider booking buffer seats
- Bring own food if necessary
- Carry emergency medication (EpiPen)""",
        "metadata": {
            "keywords": ["wheelchair", "disability", "assistance", "medical", "special needs", "accessibility"],
            "last_reviewed": "2024-01-25",
            "version": "2.0",
        },
    },
    {
        "title": "Flight Delay and Cancellation FAQs",
        "category": DocumentCategory.FAQ,
        "content": """Q: What should I do if my flight is delayed?
A: Check departure screens and airline app for updates. If delay exceeds 2 hours, ask about meal vouchers. For 4+ hours, inquire about rebooking options.

Q: Will I be automatically rebooked if my flight is cancelled?
A: Yes, airlines typically rebook you on the next available flight. You can request alternatives at the service desk or through the app.

Q: Can I get a refund instead of rebooking?
A: Yes, if your flight is cancelled, you're entitled to a full refund regardless of fare type. This applies even to non-refundable tickets.

Q: What if I miss my connection due to a delay?
A: If both flights are on the same ticket, the airline will rebook you. Keep receipts for any expenses incurred.

Q: Am I entitled to a hotel if I'm stranded overnight?
A: If the delay is within the airline's control, they should provide hotel accommodation. Weather delays may not include hotel coverage.

Q: How do I claim EU261 compensation?
A: Submit a claim through the airline's website with your booking reference and flight details. Keep all documentation.

Q: What counts as an "extraordinary circumstance"?
A: Severe weather, air traffic control strikes, security alerts, and political instability. Technical issues are generally NOT extraordinary circumstances.

Q: How long do I have to make a claim?
A: In the UK and EU, claims can be made up to 6 years after the incident, though some countries have shorter limits.

Q: What if the airline denies my compensation claim?
A: You can escalate to the national enforcement body or use Alternative Dispute Resolution (ADR) services.""",
        "metadata": {
            "keywords": ["delay", "cancelled", "refund", "compensation", "faq", "questions"],
            "last_reviewed": "2024-02-10",
            "version": "1.3",
        },
    },
    {
        "title": "Booking and Payment FAQs",
        "category": DocumentCategory.FAQ,
        "content": """Q: What payment methods are accepted?
A: Major credit cards (Visa, Mastercard, Amex), debit cards, PayPal, and Apple Pay. Some routes accept bank transfer.

Q: Is it safe to book online?
A: Yes, our website uses SSL encryption and is PCI DSS compliant. Look for the padlock icon in your browser.

Q: Can I pay in installments?
A: We offer Affirm/Klarna for bookings over $200. Split into 3-12 monthly payments with eligible cards.

Q: Why was my card declined?
A: Common reasons: insufficient funds, card not enabled for online/international purchases, bank fraud protection. Contact your bank.

Q: Can I book for someone else?
A: Yes, enter the traveler's details in the passenger section. The billing name can be different.

Q: How do I add a second passenger to my booking?
A: During booking, click "Add another passenger." After booking, you may need to create a new booking.

Q: When will I be charged?
A: Full payment is taken at time of booking. Hold options available for some fares (24-72 hours).

Q: What currency will I be charged in?
A: You can select your preferred currency during checkout. Exchange rates are determined by your bank.

Q: How do I get a receipt/invoice?
A: Download from "Manage Booking" or request from customer service. Invoices available within 24 hours of purchase.

Q: Can I change the name on my booking?
A: Minor spelling corrections are usually free. Full name changes are generally not permitted - you may need to cancel and rebook.""",
        "metadata": {
            "keywords": ["payment", "booking", "credit card", "declined", "invoice", "receipt"],
            "last_reviewed": "2024-01-30",
            "version": "1.4",
        },
    },
    {
        "title": "Loyalty Program Overview",
        "category": DocumentCategory.PRODUCT,
        "content": """MEMBERSHIP TIERS:
- Standard: Free to join, earn 1 mile per dollar spent
- Silver: 25,000 miles/year, earn 1.5x miles, priority check-in
- Gold: 50,000 miles/year, earn 2x miles, lounge access, priority boarding
- Platinum: 100,000 miles/year, earn 3x miles, upgrade priority, companion pass

EARNING MILES:
- Flights: Based on distance and fare class
- Partner airlines: Full earning on alliance flights
- Credit cards: 1-3 miles per dollar (co-branded cards)
- Hotels: 500-2000 miles per stay
- Car rentals: 500-1000 miles per rental
- Shopping portal: 1-20x miles at partner stores

REDEEMING MILES:
- Award flights: Starting at 10,000 miles one-way domestic
- Upgrades: Use miles to upgrade to premium cabin
- Partner rewards: Hotels, car rentals, experiences
- Merchandise: Redeem in online shop
- Charity donations: Support partner organizations

MILE EXPIRATION:
- Standard members: Miles expire after 24 months of inactivity
- Elite members: Miles never expire while maintaining status

STATUS QUALIFICATION:
- Based on calendar year (Jan 1 - Dec 31)
- Requires qualifying miles AND qualifying segments
- Status valid for remainder of current year plus full following year

BENEFITS BY TIER:
Standard:
- Free online seat selection
- Earn miles on flights

Silver:
- 25% bonus miles
- Priority check-in
- 1 free checked bag
- Priority standby

Gold:
- 50% bonus miles
- Lounge access (international)
- 2 free checked bags
- Priority boarding
- Preferred seating

Platinum:
- 100% bonus miles
- Global lounge access
- 3 free checked bags
- Complimentary upgrades (when available)
- Dedicated phone line""",
        "metadata": {
            "keywords": ["loyalty", "miles", "points", "rewards", "elite", "status", "frequent flyer"],
            "last_reviewed": "2024-02-15",
            "version": "2.1",
        },
    },
    {
        "title": "In-Flight Services",
        "category": DocumentCategory.PRODUCT,
        "content": """MEAL SERVICE:
Economy:
- Complimentary snacks and beverages on most flights
- Meal service on flights over 3 hours
- Special meals available (order 24h in advance)

Premium Economy:
- Enhanced meal service with choice
- Premium snacks and beverages
- Wine and beer included

Business Class:
- Multi-course dining
- Premium wines and spirits
- Dine on demand option

SPECIAL MEAL CODES:
- VGML: Vegetarian (no meat, fish, or poultry)
- VLML: Lacto-ovo vegetarian
- AVML: Asian vegetarian
- KSML: Kosher
- MOML: Muslim/Halal
- DBML: Diabetic
- GFML: Gluten-free
- LFML: Low-fat
- CHML: Child meal

ENTERTAINMENT:
- Personal screens on long-haul flights
- Streaming to personal devices (short-haul)
- Complimentary headphones provided
- Latest movies, TV shows, games
- Live TV and flight tracker

WI-FI:
- Available on most aircraft
- Free messaging (WhatsApp, iMessage)
- Browsing plans from $8/hour
- Streaming plans from $15/flight
- Business class: Often complimentary

DUTY-FREE SHOPPING:
- Available on international flights
- Tax-free prices on perfume, cosmetics, spirits
- Pre-order online for guaranteed availability
- Payment by card only

AMENITIES:
Economy:
- Blanket and pillow (long-haul)
- Amenity kit on overnight flights

Business Class:
- Premium amenity kit (skincare products)
- Pajamas on long-haul flights
- Noise-cancelling headphones
- Lie-flat seats with bedding""",
        "metadata": {
            "keywords": ["meal", "food", "entertainment", "wifi", "duty-free", "amenities", "inflight"],
            "last_reviewed": "2024-02-08",
            "version": "1.6",
        },
    },
]


async def seed_knowledge():
    """Seed knowledge documents."""
    print("=" * 60)
    print("Seeding Knowledge Base")
    print("=" * 60)

    async with async_session_maker() as session:
        # Get the first tenant
        tenant_result = await session.execute(select(Tenant).limit(1))
        tenant = tenant_result.scalar_one_or_none()

        if not tenant:
            print("ERROR: No tenant found. Please run seed_analytics_data.py first.")
            return

        print(f"\nUsing tenant: {tenant.name} ({tenant.id})")

        # Check existing documents
        existing_count = await session.scalar(
            select(func.count(KnowledgeDocument.id))
            .where(KnowledgeDocument.tenant_id == tenant.id)
        )

        if existing_count > 0:
            print(f"\nFound {existing_count} existing documents.")
            response = input("Do you want to delete existing documents and reseed? (y/N): ")
            if response.lower() != 'y':
                print("Keeping existing documents. Exiting.")
                return

            # Delete existing documents
            await session.execute(
                delete(KnowledgeDocument).where(KnowledgeDocument.tenant_id == tenant.id)
            )
            await session.commit()
            print("Deleted existing documents.")

        # Create new documents
        print(f"\nCreating {len(KNOWLEDGE_DOCUMENTS)} knowledge documents...")

        for doc_data in KNOWLEDGE_DOCUMENTS:
            document = KnowledgeDocument(
                tenant_id=tenant.id,
                title=doc_data["title"],
                category=doc_data["category"],
                content=doc_data["content"].strip(),
                published=True,
                document_metadata=doc_data.get("metadata", {}),
            )
            session.add(document)
            print(f"  + {doc_data['title']} ({doc_data['category'].value})")

        await session.commit()

        # Print summary
        print("\n" + "=" * 60)
        print("Knowledge Base Seeding Complete!")
        print("=" * 60)

        # Count by category
        category_counts = await session.execute(
            select(
                KnowledgeDocument.category,
                func.count(KnowledgeDocument.id)
            )
            .where(KnowledgeDocument.tenant_id == tenant.id)
            .group_by(KnowledgeDocument.category)
        )

        print("\nDocuments by category:")
        for category, count in category_counts.all():
            print(f"  {category}: {count}")


if __name__ == "__main__":
    asyncio.run(seed_knowledge())
