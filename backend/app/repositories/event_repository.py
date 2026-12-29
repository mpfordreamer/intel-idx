from datetime import datetime
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.event_model import CorporateEvent
from app.repositories.base_repository import BaseRepository
from app.utils.hash import normalize_title, clean_canonical_url, generate_event_hash



class EventRepository(BaseRepository[CorporateEvent]):
    """
    Repository for CorporateEvent queries with SHA-256 deduplication and canonical URL checks.
    """

    def __init__(self, session: AsyncSession):
        super().__init__(session, CorporateEvent)

    async def get_by_unique_key(self, **kwargs: Any) -> CorporateEvent | None:
        """Fetch CorporateEvent by SHA-256 event_hash."""
        event_hash = kwargs.get("event_hash")
        if not event_hash:
            return None
        return await self.get_by_hash(event_hash)

    async def get_by_hash(self, event_hash: str) -> CorporateEvent | None:
        """Fetch CorporateEvent by its unique SHA-256 hash."""
        stmt = select(CorporateEvent).where(CorporateEvent.event_hash == event_hash)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def url_exists_for_ticker(self, ticker: str, source_url: str | None) -> bool:
        """Checks if the same canonical URL has already been processed for this ticker."""
        if not source_url:
            return False
        clean_url = clean_canonical_url(source_url)
        if not clean_url:
            return False
        # Match either exact url or prefix without query params
        stmt = (
            select(CorporateEvent.id)
            .where(CorporateEvent.ticker == ticker.upper())
            .where(CorporateEvent.source_url.like(f"{clean_url}%"))
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def event_exists(self, event_hash: str) -> bool:
        """Returns True if event with given SHA-256 hash already exists in PostgreSQL."""
        event = await self.get_by_hash(event_hash)
        return event is not None

    async def is_duplicate_event(
        self,
        ticker: str,
        title: str,
        source_url: str | None = None,
        event_hash: str | None = None,
    ) -> bool:
        """
        Multi-layer duplicate verification:
        1. Checks SHA-256 content hash
        2. Checks canonical source URL for ticker
        """
        if event_hash and await self.event_exists(event_hash):
            return True
        if source_url and await self.url_exists_for_ticker(ticker, source_url):
            return True
        return False

    async def get_latest_by_ticker(self, ticker: str, limit: int = 5) -> list[CorporateEvent]:
        """Fetch latest corporate events for a given ticker symbol (for /cek <TICKER> command)."""
        stmt = (
            select(CorporateEvent)
            .where(CorporateEvent.ticker == ticker.upper())
            .order_by(CorporateEvent.publication_date.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_recent_events(
        self,
        limit: int = 20,
        categories: list[str] | None = None,
    ) -> list[CorporateEvent]:
        """Fetch latest corporate actions across all tickers."""
        stmt = select(CorporateEvent)
        if categories is not None:
            stmt = stmt.where(CorporateEvent.event_type.in_(categories))
        stmt = stmt.order_by(CorporateEvent.publication_date.desc().nullslast()).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_events_since(self, since: datetime, market: str) -> list[CorporateEvent]:
        """Fetch events saved since a time for one market ("idx" or "us"), newest first."""
        stmt = (
            select(CorporateEvent)
            .where(CorporateEvent.created_at >= since)
            .where(CorporateEvent.extracted_json["market"].astext == market)
            .order_by(CorporateEvent.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_recent_by_category(self, category: str, limit: int = 10) -> list[CorporateEvent]:
        """Fetch recent events by specific category (e.g. SMART_MONEY_MOVE)."""
        cat_filter = [category, "KONGLO_MOVE"] if category == "SMART_MONEY_MOVE" else [category]
        stmt = (
            select(CorporateEvent)
            .where(CorporateEvent.event_type.in_(cat_filter))
            .order_by(CorporateEvent.publication_date.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    def resolve_source_name(source_url: str | None) -> str:
        """Determines human-readable publication source name from canonical URL."""
        if not source_url:
            return "Berita Publik"
        url_lower = source_url.lower()
        if "idx.co.id" in url_lower:
            return "BEI OFFICIAL"
        elif "cnbcindonesia.com" in url_lower:
            return "CNBC MARKET RSS"
        elif "news.google.com" in url_lower:
            return "GOOGLE NEWS RSS"
        elif "idnfinancials.com" in url_lower:
            return "IDN FINANCIALS"
        elif "indopremier.com" in url_lower or "ipotnews" in url_lower:
            return "IPOT NEWS"
        elif "kontan.co.id" in url_lower:
            return "KONTAN INVESTASI RSS"
        return "Berita Publik"

    async def get_recent_by_tickers(self, tickers: list[str], limit: int = 10) -> list[CorporateEvent]:
        """Fetch recent events for a list of specific tickers (e.g. famous stocks)."""
        stmt = (
            select(CorporateEvent)
            .where(CorporateEvent.ticker.in_(tickers))
            .order_by(CorporateEvent.publication_date.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
