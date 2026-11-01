from typing import Any
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.ihsg_model import EmitenProfile
from app.repositories.base_repository import BaseRepository
from app.utils.logger import get_logger

logger = get_logger("repositories.ihsg")


class IHSGRepository(BaseRepository[EmitenProfile]):
    """
    Encapsulates all PostgreSQL database access for EmitenProfile (IHSG).
    Follows SQLAlchemy 2.0 Async repository patterns with atomic transaction boundaries.
    """

    def __init__(self, session: AsyncSession):
        super().__init__(session, EmitenProfile)

    async def get_by_unique_key(self, **kwargs: Any) -> EmitenProfile | None:
        ticker = kwargs.get("ticker")
        if ticker:
            return await self.get_by_ticker(ticker)
        return None

    async def get_by_ticker(self, ticker: str) -> EmitenProfile | None:
        """Retrieves single emiten profile by 4-letter BEI ticker (case-insensitive)."""
        clean_ticker = ticker.upper().replace("$", "").strip()
        stmt = select(EmitenProfile).where(EmitenProfile.ticker == clean_ticker)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def upsert_profile(self, data: dict[str, Any]) -> EmitenProfile:
        """Atomically inserts or updates a single emiten profile."""
        clean_ticker = data["ticker"].upper().replace("$", "").strip()
        payload = {**data, "ticker": clean_ticker}

        stmt = insert(EmitenProfile).values(**payload)
        update_dict = {
            k: v for k, v in payload.items() if k not in ("ticker", "created_at")
        }
        stmt = stmt.on_conflict_do_update(
            index_elements=["ticker"],
            set_=update_dict,
        ).returning(EmitenProfile)

        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalars().one()

    async def bulk_upsert_profiles(self, profiles_data: list[dict[str, Any]], batch_size: int = 200) -> int:
        """
        High-performance batch upsert for seeding the complete 955 IDX issuers universe.
        Executes in batches using PostgreSQL native ON CONFLICT (ticker) DO UPDATE.
        """
        if not profiles_data:
            return 0

        total_upserted = 0
        for i in range(0, len(profiles_data), batch_size):
            batch = profiles_data[i : i + batch_size]
            clean_batch = []
            for item in batch:
                c_item = {**item}
                c_item["ticker"] = c_item["ticker"].upper().replace("$", "").strip()
                # Remove deprecated columns if present
                c_item.pop("der_ratio", None)
                c_item.pop("controlling_shareholder", None)
                c_item.pop("controlling_percentage", None)
                clean_batch.append(c_item)

            stmt = insert(EmitenProfile).values(clean_batch)
            update_cols = {
                "company_name": stmt.excluded.company_name,
                "konglomerat_group": stmt.excluded.konglomerat_group,
                "sector": stmt.excluded.sector,
                "sub_sector": stmt.excluded.sub_sector,
                "kbli_code": stmt.excluded.kbli_code,
                "market_cap_tier": stmt.excluded.market_cap_tier,
                "is_syariah": stmt.excluded.is_syariah,
                "last_corporate_action": stmt.excluded.last_corporate_action,
                "business_summary": stmt.excluded.business_summary,
            }
            stmt = stmt.on_conflict_do_update(
                index_elements=["ticker"],
                set_=update_cols,
            )
            await self.session.execute(stmt)
            total_upserted += len(clean_batch)

        await self.session.flush()
        logger.info(f"Bulk upserted {total_upserted} IHSG profiles successfully.")
        return total_upserted

    async def get_profiles_by_konglo(self, konglo_name: str) -> list[EmitenProfile]:
        """Finds all emitens belonging to a specific conglomerate group."""
        stmt = (
            select(EmitenProfile)
            .where(EmitenProfile.konglomerat_group.ilike(f"%{konglo_name}%"))
            .order_by(EmitenProfile.ticker)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_tickers(self) -> list[str]:
        """Returns list of all registered 4-letter tickers in the universe."""
        stmt = select(EmitenProfile.ticker).order_by(EmitenProfile.ticker)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def search_profiles(self, query: str, limit: int = 25) -> list[EmitenProfile]:
        """Multi-criteria search by ticker, company name, conglomerate, or sector."""
        pattern = f"%{query.strip()}%"
        stmt = (
            select(EmitenProfile)
            .where(
                or_(
                    EmitenProfile.ticker.ilike(pattern),
                    EmitenProfile.company_name.ilike(pattern),
                    EmitenProfile.konglomerat_group.ilike(pattern),
                    EmitenProfile.sector.ilike(pattern),
                    EmitenProfile.sub_sector.ilike(pattern),
                )
            )
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_stats(self) -> dict[str, Any]:
        """Returns aggregated statistical metrics across the universe."""
        total_stmt = select(func.count(EmitenProfile.ticker))
        total = (await self.session.execute(total_stmt)).scalar() or 0

        tier_stmt = (
            select(EmitenProfile.market_cap_tier, func.count(EmitenProfile.ticker))
            .group_by(EmitenProfile.market_cap_tier)
        )
        tiers = dict((await self.session.execute(tier_stmt)).all())

        konglo_stmt = (
            select(func.count(EmitenProfile.ticker))
            .where(EmitenProfile.konglomerat_group.isnot(None))
            .where(EmitenProfile.konglomerat_group != "Independen / Non-Konglomerasi")
        )
        konglo_count = (await self.session.execute(konglo_stmt)).scalar() or 0

        syariah_stmt = (
            select(func.count(EmitenProfile.ticker))
            .where(EmitenProfile.is_syariah.is_(True))
        )
        syariah_count = (await self.session.execute(syariah_stmt)).scalar() or 0

        return {
            "total_emitens": total,
            "konglomerat_emitens": konglo_count,
            "independent_emitens": total - konglo_count,
            "syariah_emitens": syariah_count,
            "tiers": tiers,
        }


# Backward-compatible alias
EmitenRepository = IHSGRepository
