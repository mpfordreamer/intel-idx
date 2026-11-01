from typing import Any, List, Optional
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.snapshot_model import MarketIntelligenceSnapshot
from app.repositories.base_repository import BaseRepository
from app.utils.logger import get_logger

logger = get_logger("repositories.snapshot")


class SnapshotRepository(BaseRepository[MarketIntelligenceSnapshot]):
    """
    Asynchronous SQLAlchemy 2.0 Repository for MarketIntelligenceSnapshot.
    Provides ACID transaction-safe storage and retrieval of cross-domain investment intelligence.
    """

    def __init__(self, session: AsyncSession):
        super().__init__(session, MarketIntelligenceSnapshot)

    async def get_by_unique_key(self, **kwargs: Any) -> Optional[MarketIntelligenceSnapshot]:
        snapshot_id = kwargs.get("id")
        if not snapshot_id:
            return None
        return await self.get_by_id(snapshot_id)

    async def get_by_id(self, snapshot_id: str) -> Optional[MarketIntelligenceSnapshot]:
        """Fetches a single snapshot by its UUID."""
        stmt = select(MarketIntelligenceSnapshot).where(MarketIntelligenceSnapshot.id == snapshot_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_snapshot(
        self,
        snapshot: MarketIntelligenceSnapshot,
    ) -> MarketIntelligenceSnapshot:
        """
        Atomically persists a new market intelligence snapshot.
        """
        self.session.add(snapshot)
        await self.session.flush()
        return snapshot

    async def get_snapshots(
        self,
        category: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> List[MarketIntelligenceSnapshot]:
        """
        Retrieves ordered snapshots by publication timestamp (newest first).
        Supports optional filtering by market category (idx, us, macro, btc, xau).
        """
        stmt = select(MarketIntelligenceSnapshot).order_by(desc(MarketIntelligenceSnapshot.created_at))
        if category:
            cat_clean = category.lower().strip()
            stmt = stmt.where(MarketIntelligenceSnapshot.category == cat_clean)
        stmt = stmt.offset(offset).limit(limit)

        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_latest_by_category(
        self,
        category: str,
    ) -> Optional[MarketIntelligenceSnapshot]:
        """Retrieves the single latest snapshot for a given domain."""
        cat_clean = category.lower().strip()
        stmt = (
            select(MarketIntelligenceSnapshot)
            .where(MarketIntelligenceSnapshot.category == cat_clean)
            .order_by(desc(MarketIntelligenceSnapshot.created_at))
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def count_snapshots(
        self,
        category: Optional[str] = None,
    ) -> int:
        """Counts total persisted snapshots, optionally filtered by category."""
        stmt = select(func.count(MarketIntelligenceSnapshot.id))
        if category:
            cat_clean = category.lower().strip()
            stmt = stmt.where(MarketIntelligenceSnapshot.category == cat_clean)
        result = await self.session.execute(stmt)
        return result.scalar_one() or 0

