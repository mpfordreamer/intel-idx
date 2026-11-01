from typing import Any
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.fundamental_model import FundamentalSnapshot
from app.repositories.base_repository import BaseRepository
from app.utils.logger import get_logger

logger = get_logger("repositories.fundamental")


class FundamentalRepository(BaseRepository[FundamentalSnapshot]):
    """
    Asynchronous Repository for FundamentalSnapshot entities.
    Enforces ACID guarantees and zero raw SQL leaks outside the repository layer.
    """

    def __init__(self, session: AsyncSession):
        super().__init__(session, FundamentalSnapshot)

    async def get_by_unique_key(self, **kwargs: Any) -> FundamentalSnapshot | None:
        """Fetch snapshot by ticker, market, and fundamental_hash."""
        ticker = kwargs.get("ticker", "").upper().strip()
        market = kwargs.get("market", "").upper().strip()
        f_hash = kwargs.get("fundamental_hash", "").strip()

        stmt = select(FundamentalSnapshot).where(
            FundamentalSnapshot.ticker == ticker,
            FundamentalSnapshot.market == market,
            FundamentalSnapshot.fundamental_hash == f_hash,
        ).order_by(desc(FundamentalSnapshot.created_at)).limit(1)

        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_latest_snapshot(self, ticker: str, market: str) -> FundamentalSnapshot | None:
        """
        Retrieves the most recent verified fundamental snapshot for a given ticker and market.
        Used for smart change detection and offline resilience fallback.
        """
        clean_ticker = ticker.upper().replace("$", "").replace(".JK", "").strip()
        clean_market = market.upper().strip()

        stmt = select(FundamentalSnapshot).where(
            FundamentalSnapshot.ticker == clean_ticker,
            FundamentalSnapshot.market == clean_market,
        ).order_by(desc(FundamentalSnapshot.created_at)).limit(1)

        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def save_snapshot(
        self,
        ticker: str,
        market: str,
        fundamental_hash: str,
        price: float,
        full_response_json: dict,
        formatted_social_text: str,
        data_source: str,
        eps: float | None = None,
        bvps: float | None = None,
        pe_ratio: float | None = None,
        forward_pe: float | None = None,
        pbv_ratio: float | None = None,
        peg_ratio: float | None = None,
        roe_pct: float | None = None,
        der_ratio: float | None = None,
        net_margin_pct: float | None = None,
        fcf: float | None = None,
        dividend_yield_pct: float | None = None,
        piotroski_f_score: int | None = None,
        altman_z_score: float | None = None,
        altman_zone: str | None = None,
        fair_value: float | None = None,
        margin_of_safety_pct: float | None = None,
        recommendation: str | None = None,
    ) -> FundamentalSnapshot:
        """
        Persists a new fundamental snapshot with atomic transaction control.
        """
        clean_ticker = ticker.upper().replace("$", "").replace(".JK", "").strip()
        clean_market = market.upper().strip()

        snapshot = FundamentalSnapshot(
            ticker=clean_ticker,
            market=clean_market,
            fundamental_hash=fundamental_hash,
            price=price,
            eps=eps,
            bvps=bvps,
            pe_ratio=pe_ratio,
            forward_pe=forward_pe,
            pbv_ratio=pbv_ratio,
            peg_ratio=peg_ratio,
            roe_pct=roe_pct,
            der_ratio=der_ratio,
            net_margin_pct=net_margin_pct,
            fcf=fcf,
            dividend_yield_pct=dividend_yield_pct,
            piotroski_f_score=piotroski_f_score,
            altman_z_score=altman_z_score,
            altman_zone=altman_zone,
            fair_value=fair_value,
            margin_of_safety_pct=margin_of_safety_pct,
            recommendation=recommendation,
            full_response_json=full_response_json,
            formatted_social_text=formatted_social_text,
            data_source=data_source,
        )

        self.session.add(snapshot)
        await self.session.flush()
        await self.session.refresh(snapshot)
        logger.info(f"Saved fundamental snapshot in DB for {clean_market}:{clean_ticker} (hash={fundamental_hash[:8]})")
        return snapshot
