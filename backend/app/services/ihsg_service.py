import json
from typing import Any
import redis.asyncio as aioredis
from app.config import get_settings
from app.models.ihsg_model import EmitenProfile, IHSGProfile
from app.repositories.ihsg_repository import IHSGRepository, EmitenRepository
from app.utils.activity_logger import log_rag_detection
from app.utils.db_session import async_session_factory
from app.utils.logger import get_logger

from app.utils.redis import get_redis_client

logger = get_logger("services.ihsg")
settings = get_settings()


class IHSGDossierService:
    """
    Orchestrates the Structured Entity Dossier RAG for IHSG:
    - Provides sub-millisecond retrieval via in-memory Redis caching (`dossier:{TICKER}`, TTL 7 days).
    - Falls back to PostgreSQL ACID storage on cache miss.
    - Formats zero-hallucination prompt blocks for LangGraph nodes without PSP & DER.
    """

    def __init__(self):
        pass

    async def _get_redis(self) -> aioredis.Redis | None:
        return await get_redis_client()


    @staticmethod
    def _profile_to_dict(p: EmitenProfile) -> dict[str, Any]:
        """Converts an EmitenProfile ORM instance to a JSON-serializable dictionary."""
        return {
            "ticker": p.ticker,
            "company_name": p.company_name,
            "konglomerat_group": p.konglomerat_group,
            "sector": p.sector,
            "sub_sector": p.sub_sector,
            "kbli_code": p.kbli_code,
            "market_cap_tier": p.market_cap_tier,
            "is_syariah": p.is_syariah,
            "last_corporate_action": p.last_corporate_action,
            "business_summary": p.business_summary,
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        }

    @staticmethod
    def format_dossier_text(data: dict[str, Any]) -> str:
        """Formats the official prompt block for LLM prompt injection without PSP & DER."""
        ticker = str(data.get("ticker", "")).upper()
        comp = data.get("company_name", "-")
        konglo = data.get("konglomerat_group") or "Independen / Non-Konglomerasi"
        sec = data.get("sector", "-")
        subsec = data.get("sub_sector", "-")
        tier_map = {
            "TIER_1_BIG_CAP": "Kapitalisasi Besar",
            "TIER_2_MID_CAP": "Kapitalisasi Menengah",
            "TIER_3_SMALL_CAP": "Kapitalisasi Kecil",
        }
        raw_tier = str(data.get("market_cap_tier", "TIER_3_SMALL_CAP")).upper().strip()
        tier = tier_map.get(raw_tier, raw_tier.replace("_", " ").title())
        biz = data.get("business_summary") or "Kegiatan operasional dan perdagangan umum di Bursa Efek Indonesia."
        action = data.get("last_corporate_action") or "Keterbukaan informasi dan operasional rutin emiten."

        return (
            f"[DOSSIER RESMI EMITEN BEI: ${ticker}]\n"
            f"- Perusahaan: {comp}\n"
            f"- Afiliasi Konglomerat / Tokoh: {konglo}\n"
            f"- Sektor & Sub-Sektor: {sec} — {subsec}\n"
            f"- Kategori Kapitalisasi: {tier}\n"
            f"- Lini Bisnis Inti: {biz}\n"
            f"- Rekam Jejak Terakhir: {action}\n"
            f"[GUNAKAN INFORMASI DI ATAS SEBAGAI FAKTA MUTLAK DALAM MENGANALISIS AKSI KORPORASI]"
        )

    async def get_emiten_profile(self, ticker: str) -> dict[str, Any] | None:
        """
        Retrieves emiten profile dictionary with sub-millisecond Redis caching.
        Returns None if ticker is not in BEI universe.
        """
        clean_ticker = ticker.upper().replace("$", "").strip()
        if not clean_ticker or len(clean_ticker) != 4:
            return None

        cache_key = f"dossier:{clean_ticker}"
        redis = await self._get_redis()

        # 1. Try Redis In-Memory Cache (< 1ms)
        if redis:
            try:
                cached = await redis.get(cache_key)
                if cached:
                    data = json.loads(cached)
                    log_rag_detection(
                        summary=f"IHSG Dossier RAG retrieved for '${clean_ticker}'",
                        details={
                            "ticker": clean_ticker,
                            "hit": "REDIS_CACHE",
                            "group": data.get("konglomerat_group") or "Independen",
                            "sector": data.get("sector") or "-",
                        },
                    )
                    return data
            except Exception as e:
                logger.debug(f"Redis get failed for {cache_key}: {e}")

        # 2. Try PostgreSQL Fallback
        try:
            async with async_session_factory() as session:
                repo = IHSGRepository(session)
                p = await repo.get_by_ticker(clean_ticker)
                if p:
                    data = self._profile_to_dict(p)
                    # Cache to Redis with 7-day TTL
                    if redis:
                        try:
                            await redis.set(cache_key, json.dumps(data), ex=604800)
                        except Exception:
                            pass
                    log_rag_detection(
                        summary=f"IHSG Dossier RAG retrieved for '${clean_ticker}'",
                        details={
                            "ticker": clean_ticker,
                            "hit": "POSTGRES_DB",
                            "group": data.get("konglomerat_group") or "Independen",
                            "sector": data.get("sector") or "-",
                        },
                    )
                    return data
        except Exception as e:
            logger.warning(f"Database query failed for emiten {clean_ticker}: {e}")

        return None

    async def get_ihsg_profile(self, ticker: str) -> dict[str, Any] | None:
        """Alias for get_emiten_profile adhering to ihsg domain naming."""
        return await self.get_emiten_profile(ticker)

    async def get_formatted_dossier_prompt(self, ticker: str) -> str | None:
        """Returns the pre-rendered string block for LLM prompt injection."""
        profile = await self.get_emiten_profile(ticker)
        if not profile:
            return None
        return self.format_dossier_text(profile)

    async def prewarm_cache(self, profiles: list[dict[str, Any]]) -> int:
        """Warms up the Redis cache with the given profiles in bulk."""
        redis = await self._get_redis()
        if not redis or not profiles:
            return 0

        pipe = redis.pipeline()
        for p in profiles:
            key = f"dossier:{p['ticker'].upper()}"
            pipe.set(key, json.dumps(p), ex=604800)

        results = await pipe.execute()
        return len(results)

    async def get_all_conglomerates(self) -> dict[str, list[dict[str, str]]]:
        """Returns map of all registered conglomerate groups and their constituent tickers."""
        async with async_session_factory() as session:
            repo = IHSGRepository(session)
            all_profiles = await repo.get_all(limit=1000)

        groups: dict[str, list[dict[str, str]]] = {}
        for p in all_profiles:
            group_name = p.konglomerat_group or "Independen / Non-Konglomerasi"
            if group_name not in groups:
                groups[group_name] = []
            groups[group_name].append({
                "ticker": p.ticker,
                "name": p.company_name,
                "sector": p.sector,
            })
        return groups

    async def search_emitens(self, query: str, limit: int = 25) -> list[dict[str, Any]]:
        """Multi-criteria search over emiten profiles."""
        async with async_session_factory() as session:
            repo = IHSGRepository(session)
            results = await repo.search_profiles(query=query, limit=limit)
            return [self._profile_to_dict(p) for p in results]

    async def get_stats(self) -> dict[str, Any]:
        """Returns universe statistics."""
        async with async_session_factory() as session:
            repo = IHSGRepository(session)
            return await repo.get_stats()

    async def invalidate_cache(self, ticker: str) -> bool:
        """
        Explicitly invalidates the Redis in-memory cached dossier for a ticker.
        Ensures immediate consistency when corporate profile or ownership changes.
        """
        clean_ticker = ticker.upper().replace("$", "").strip()
        cache_key = f"dossier:{clean_ticker}"
        redis = await self._get_redis()
        if redis:
            try:
                deleted = await redis.delete(cache_key)
                logger.info(f"Invalidated Redis cache key '{cache_key}' (deleted={deleted})")
                return bool(deleted)
            except Exception as e:
                logger.error(f"Failed to invalidate cache for '{cache_key}': {e}")
        return False

    async def invalidate_all_cache(self) -> int:
        """
        Flushes all emiten dossier cache keys from Redis.
        """
        redis = await self._get_redis()
        if not redis:
            return 0
        try:
            keys = await redis.keys("dossier:*")
            if keys:
                count = await redis.delete(*keys)
                logger.info(f"Flushed {count} emiten dossier cache keys from Redis")
                return count
        except Exception as e:
            logger.error(f"Failed to flush dossier cache: {e}")
        return 0


# Backwards compatibility alias
EmitenDossierService = IHSGDossierService

