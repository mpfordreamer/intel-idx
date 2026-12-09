"""Async PostgreSQL repository for Sticky INVESTING picks (`sticky_investing_picks`)."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sticky_investing_model import StickyInvestingPick


class StickyInvestingRepository:
    """CRUD wrapper for retaining valid long-term INVESTING stock recommendations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_active_picks(self, limit: int = 12) -> List[StickyInvestingPick]:
        stmt = (
            select(StickyInvestingPick)
            .where(StickyInvestingPick.status == "ACTIVE")
            .order_by(StickyInvestingPick.created_at.asc())
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_by_ticker(self, ticker: str) -> Optional[StickyInvestingPick]:
        stmt = (
            select(StickyInvestingPick)
            .where(StickyInvestingPick.ticker == ticker.upper().strip())
            .limit(1)
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def upsert_pick(
        self,
        *,
        ticker: str,
        payload_json: Dict[str, Any],
        fundamental_hash: str,
        entry_price: float,
        quant_score: float,
        hermes_score: float,
        applied_weight: float,
    ) -> StickyInvestingPick:
        tk = ticker.upper().strip()
        existing = await self.get_by_ticker(tk)
        now_dt = datetime.now(timezone.utc)
        if existing is not None:
            existing.payload_json = payload_json
            existing.fundamental_hash = fundamental_hash
            if existing.status != "ACTIVE" and entry_price > 0:
                existing.entry_price = entry_price
            existing.quant_score = float(quant_score)
            existing.hermes_score = float(hermes_score)
            existing.applied_weight = float(applied_weight)
            existing.status = "ACTIVE"
            existing.invalidation_reason = None
            existing.retired_at = None
            existing.last_validated_at = now_dt
            return existing

        row = StickyInvestingPick(
            ticker=tk,
            payload_json=payload_json,
            fundamental_hash=fundamental_hash,
            entry_price=float(entry_price),
            quant_score=float(quant_score),
            hermes_score=float(hermes_score),
            applied_weight=float(applied_weight),
            status="ACTIVE",
            last_validated_at=now_dt,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def retire_pick(self, ticker: str, reason: str) -> None:
        now_dt = datetime.now(timezone.utc)
        await self.session.execute(
            update(StickyInvestingPick)
            .where(StickyInvestingPick.ticker == ticker.upper().strip())
            .values(
                status="RETIRED",
                invalidation_reason=reason[:500],
                retired_at=now_dt,
                last_validated_at=now_dt,
            )
        )
