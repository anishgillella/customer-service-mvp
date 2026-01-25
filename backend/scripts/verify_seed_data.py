"""
Verify the seeded analytics data quality.

Run with: python -m scripts.verify_seed_data
"""

import asyncio
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import func, select, extract

from app.core.database import async_session_maker
from app.models import (
    AnalyticsEvent,
    Booking,
    Conversation,
    ConversationStatus,
    Customer,
    Flight,
    LoyaltyTier,
    Message,
    Ticket,
    Channel,
    AgentType,
)


async def verify_data():
    """Verify seeded data quality."""
    print("=" * 60)
    print("Verifying Analytics Data Quality")
    print("=" * 60)

    async with async_session_maker() as session:
        # Count records
        customer_count = await session.scalar(select(func.count(Customer.id)))
        conversation_count = await session.scalar(select(func.count(Conversation.id)))
        message_count = await session.scalar(select(func.count(Message.id)))
        booking_count = await session.scalar(select(func.count(Booking.id)))
        flight_count = await session.scalar(select(func.count(Flight.id)))
        ticket_count = await session.scalar(select(func.count(Ticket.id)))
        event_count = await session.scalar(select(func.count(AnalyticsEvent.id)))

        print("\n📊 Record Counts:")
        print(f"  Customers:      {customer_count}")
        print(f"  Conversations:  {conversation_count}")
        print(f"  Messages:       {message_count}")
        print(f"  Bookings:       {booking_count}")
        print(f"  Flights:        {flight_count}")
        print(f"  Tickets:        {ticket_count}")
        print(f"  Analytics Events: {event_count}")

        # Customer loyalty tier distribution
        tier_query = select(Customer.loyalty_tier, func.count(Customer.id)).group_by(Customer.loyalty_tier)
        tier_result = await session.execute(tier_query)
        tier_counts = dict(tier_result.all())

        print("\n👥 Customer Loyalty Distribution:")
        for tier in [LoyaltyTier.STANDARD, LoyaltyTier.SILVER, LoyaltyTier.GOLD, LoyaltyTier.PLATINUM]:
            count = tier_counts.get(tier.value, 0)
            pct = (count / customer_count * 100) if customer_count else 0
            print(f"  {tier.value:12s}: {count:3d} ({pct:5.1f}%)")

        # Channel distribution
        channel_query = select(Conversation.channel, func.count(Conversation.id)).group_by(Conversation.channel)
        channel_result = await session.execute(channel_query)
        channel_counts = dict(channel_result.all())

        print("\n📞 Channel Distribution:")
        for channel in [Channel.VOICE, Channel.CHAT, Channel.EMAIL, Channel.SMS]:
            count = channel_counts.get(channel.value, 0)
            pct = (count / conversation_count * 100) if conversation_count else 0
            print(f"  {channel.value:10s}: {count:3d} ({pct:5.1f}%)")

        # Status distribution
        status_query = select(Conversation.status, func.count(Conversation.id)).group_by(Conversation.status)
        status_result = await session.execute(status_query)
        status_counts = dict(status_result.all())

        print("\n✅ Conversation Status Distribution:")
        for status in ConversationStatus:
            count = status_counts.get(status.value, 0)
            pct = (count / conversation_count * 100) if conversation_count else 0
            print(f"  {status.value:12s}: {count:3d} ({pct:5.1f}%)")

        # Agent distribution
        agent_query = select(Conversation.current_agent, func.count(Conversation.id)).group_by(Conversation.current_agent)
        agent_result = await session.execute(agent_query)
        agent_counts = dict(agent_result.all())

        print("\n🤖 Agent Type Distribution:")
        for agent in AgentType:
            count = agent_counts.get(agent.value, 0)
            pct = (count / conversation_count * 100) if conversation_count else 0
            print(f"  {agent.value:15s}: {count:3d} ({pct:5.1f}%)")

        # Monthly conversation distribution
        monthly_query = select(
            extract('month', Conversation.started_at).label('month'),
            func.count(Conversation.id)
        ).group_by('month').order_by('month')
        monthly_result = await session.execute(monthly_query)
        monthly_counts = dict(monthly_result.all())

        print("\n📅 Monthly Conversation Distribution:")
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        for month_num in range(1, 13):
            count = monthly_counts.get(month_num, 0)
            bar = "█" * (count // 2) if count else ""
            print(f"  {months[month_num-1]}: {count:3d} {bar}")

        # Hour distribution (business hours check)
        hour_query = select(
            extract('hour', Conversation.started_at).label('hour'),
            func.count(Conversation.id)
        ).group_by('hour').order_by('hour')
        hour_result = await session.execute(hour_query)
        hour_counts = dict(hour_result.all())

        print("\n⏰ Time Distribution (Business Hours Check):")
        business_hours = sum(hour_counts.get(h, 0) for h in range(9, 18))
        other_hours = sum(hour_counts.get(h, 0) for h in list(range(0, 9)) + list(range(18, 24)))
        print(f"  Business hours (9am-5pm): {business_hours} ({business_hours/conversation_count*100:.1f}%)")
        print(f"  Other hours:              {other_hours} ({other_hours/conversation_count*100:.1f}%)")

        # Satisfaction score distribution
        sat_query = select(
            Conversation.satisfaction_score,
            func.count(Conversation.id)
        ).where(Conversation.satisfaction_score.isnot(None)).group_by(Conversation.satisfaction_score)
        sat_result = await session.execute(sat_query)
        sat_counts = dict(sat_result.all())

        print("\n⭐ Satisfaction Score Distribution:")
        for score in range(1, 6):
            count = sat_counts.get(score, 0)
            stars = "⭐" * score
            print(f"  {stars:10s}: {count:3d}")

        # Escalation rate
        escalated = status_counts.get(ConversationStatus.ESCALATED.value, 0)
        print(f"\n🚨 Escalation Rate: {escalated/conversation_count*100:.1f}%")

        # Average messages per conversation
        avg_messages = message_count / conversation_count if conversation_count else 0
        print(f"\n💬 Average Messages per Conversation: {avg_messages:.1f}")

    print("\n" + "=" * 60)
    print("✅ Data verification complete!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(verify_data())
