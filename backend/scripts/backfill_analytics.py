#!/usr/bin/env python3
"""
Backfill Analytics Script

Extracts analytics from existing conversations using Gemini 2.5 Flash
in parallel batches for efficiency.

Usage:
    cd backend
    poetry run python scripts/backfill_analytics.py --batch-size 10 --limit 100

Options:
    --batch-size: Number of conversations to process in parallel (default: 10)
    --limit: Maximum total conversations to process (default: all)
    --tenant-id: Optional tenant ID to filter by
"""

import asyncio
import argparse
import logging
import sys
from pathlib import Path
from uuid import UUID

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_maker, init_db
from app.models import Conversation, ConversationAnalytics
from app.services.analytics_extraction import AnalyticsExtractionService
from app.integrations.openrouter import OpenRouterClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger(__name__)


class ParallelBackfillService:
    """Service for backfilling analytics in parallel batches."""

    def __init__(self, batch_size: int = 10):
        self.batch_size = batch_size
        self.client = OpenRouterClient()
        self.stats = {
            "total": 0,
            "success": 0,
            "failed": 0,
            "skipped": 0,
        }

    async def get_conversations_without_analytics(
        self,
        session: AsyncSession,
        tenant_id: UUID | None = None,
        limit: int | None = None,
    ) -> list[UUID]:
        """Get conversation IDs that don't have analytics yet."""
        # Subquery for conversations with analytics
        existing_ids = select(ConversationAnalytics.conversation_id)

        query = (
            select(Conversation.id)
            .where(Conversation.id.notin_(existing_ids))
            .order_by(Conversation.started_at.desc())
        )

        if tenant_id:
            query = query.where(Conversation.tenant_id == tenant_id)

        if limit:
            query = query.limit(limit)

        result = await session.execute(query)
        return [row[0] for row in result.fetchall()]

    async def extract_single(
        self,
        conversation_id: UUID,
        semaphore: asyncio.Semaphore,
    ) -> bool:
        """Extract analytics for a single conversation with rate limiting."""
        async with semaphore:
            try:
                # Create a new session for each task
                async with async_session_maker() as session:
                    service = AnalyticsExtractionService(self.client)
                    result = await service.extract_analytics(conversation_id, session)

                    if result:
                        logger.info(f"[SUCCESS] Extracted analytics for {conversation_id}")
                        return True
                    else:
                        logger.warning(f"[SKIPPED] No analytics extracted for {conversation_id}")
                        return False

            except Exception as e:
                logger.error(f"[FAILED] Error extracting analytics for {conversation_id}: {e}")
                return False

    async def process_batch(
        self,
        conversation_ids: list[UUID],
    ) -> dict:
        """Process a batch of conversations in parallel."""
        # Semaphore to limit concurrent API calls
        semaphore = asyncio.Semaphore(self.batch_size)

        # Create tasks for all conversations
        tasks = [
            self.extract_single(conv_id, semaphore)
            for conv_id in conversation_ids
        ]

        # Wait for all tasks to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Count results
        batch_stats = {"success": 0, "failed": 0, "skipped": 0}
        for result in results:
            if isinstance(result, Exception):
                batch_stats["failed"] += 1
            elif result is True:
                batch_stats["success"] += 1
            else:
                batch_stats["skipped"] += 1

        return batch_stats

    async def run_backfill(
        self,
        tenant_id: UUID | None = None,
        limit: int | None = None,
    ) -> dict:
        """Run the full backfill process."""
        logger.info("=" * 60)
        logger.info("Starting Analytics Backfill")
        logger.info(f"Batch size: {self.batch_size}")
        logger.info(f"Limit: {limit or 'all'}")
        logger.info(f"Tenant: {tenant_id or 'all'}")
        logger.info("=" * 60)

        async with async_session_maker() as session:
            # Get conversations to process
            conversation_ids = await self.get_conversations_without_analytics(
                session, tenant_id, limit
            )

            self.stats["total"] = len(conversation_ids)
            logger.info(f"Found {self.stats['total']} conversations to process")

            if not conversation_ids:
                logger.info("No conversations need processing")
                return self.stats

        # Process in batches
        total_batches = (len(conversation_ids) + self.batch_size - 1) // self.batch_size

        for batch_num in range(total_batches):
            start_idx = batch_num * self.batch_size
            end_idx = min(start_idx + self.batch_size, len(conversation_ids))
            batch = conversation_ids[start_idx:end_idx]

            logger.info(f"\n--- Processing batch {batch_num + 1}/{total_batches} ({len(batch)} conversations) ---")

            batch_stats = await self.process_batch(batch)

            self.stats["success"] += batch_stats["success"]
            self.stats["failed"] += batch_stats["failed"]
            self.stats["skipped"] += batch_stats["skipped"]

            logger.info(
                f"Batch complete: {batch_stats['success']} success, "
                f"{batch_stats['failed']} failed, {batch_stats['skipped']} skipped"
            )

            # Small delay between batches to avoid rate limiting
            if batch_num < total_batches - 1:
                await asyncio.sleep(1)

        return self.stats


async def get_coverage_stats() -> dict:
    """Get current analytics coverage statistics."""
    async with async_session_maker() as session:
        total = await session.scalar(
            select(func.count(Conversation.id))
        ) or 0

        with_analytics = await session.scalar(
            select(func.count(ConversationAnalytics.id))
        ) or 0

        return {
            "total_conversations": total,
            "with_analytics": with_analytics,
            "without_analytics": total - with_analytics,
            "coverage_percentage": round(with_analytics / total * 100, 1) if total > 0 else 0,
        }


async def main():
    parser = argparse.ArgumentParser(description="Backfill conversation analytics")
    parser.add_argument(
        "--batch-size",
        type=int,
        default=10,
        help="Number of conversations to process in parallel (default: 10)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum conversations to process (default: all)",
    )
    parser.add_argument(
        "--tenant-id",
        type=str,
        default=None,
        help="Optional tenant ID to filter by",
    )
    parser.add_argument(
        "--status-only",
        action="store_true",
        help="Only show coverage status, don't process",
    )

    args = parser.parse_args()

    # Initialize database
    await init_db()

    # Show current status
    logger.info("\n" + "=" * 60)
    logger.info("Current Analytics Coverage")
    logger.info("=" * 60)

    coverage = await get_coverage_stats()
    logger.info(f"Total conversations: {coverage['total_conversations']}")
    logger.info(f"With analytics: {coverage['with_analytics']}")
    logger.info(f"Without analytics: {coverage['without_analytics']}")
    logger.info(f"Coverage: {coverage['coverage_percentage']}%")

    if args.status_only:
        return

    if coverage["without_analytics"] == 0:
        logger.info("\nAll conversations already have analytics!")
        return

    # Run backfill
    tenant_id = UUID(args.tenant_id) if args.tenant_id else None

    service = ParallelBackfillService(batch_size=args.batch_size)
    stats = await service.run_backfill(tenant_id=tenant_id, limit=args.limit)

    # Print final summary
    logger.info("\n" + "=" * 60)
    logger.info("Backfill Complete!")
    logger.info("=" * 60)
    logger.info(f"Total processed: {stats['total']}")
    logger.info(f"Successful: {stats['success']}")
    logger.info(f"Failed: {stats['failed']}")
    logger.info(f"Skipped: {stats['skipped']}")

    # Show updated coverage
    coverage = await get_coverage_stats()
    logger.info(f"\nUpdated coverage: {coverage['coverage_percentage']}%")


if __name__ == "__main__":
    asyncio.run(main())
