"""
idx_stock_service.py — Dedicated Service Layer for Indonesian Equities (BEI/IDX Intelligence).
Encapsulates 955 official BEI emiten profiles, conglomerate mapping, fundamental valuation,
and corporate action news feeds.
Follows Controller-Service pattern: controllers have zero business logic.
"""

from typing import Any, Dict, Optional
from datetime import datetime, timezone

from app.utils.logger import get_logger

logger = get_logger("services.idx_stock")


class IDXStockService:
    """
    Dedicated Service Layer for Indonesian Equities (BEI / IDX).
    """

    async def get_stock_detail(self, ticker: str) -> Dict[str, Any]:
        """
        Retrieves all-in-one fundamental intelligence, Piotroski F-Score, Altman Z-Score,
        Buffett Moat, Lynch GARP, and dual schema output (clean JSON + social_text).
        """
        from app.services.fundamental_service import FundamentalAIService
        fund_svc = FundamentalAIService()

        clean_ticker = ticker.upper().replace("$", "").strip()
        fund_data = await fund_svc.get_idx_fundamental(clean_ticker)
        data = fund_data.model_dump(mode="json")

        text_copy = data.get("formatted_social_text", "")
        data["social_text"] = text_copy

        return data

    async def search_stocks(
        self,
        query: Optional[str] = None,
        view: Optional[str] = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """
        Multi-criteria search over 955 official BEI issuers, conglomerate mapping,
        or aggregate universe statistics.
        """
        from app.services.ihsg_service import IHSGDossierService
        emiten_svc = IHSGDossierService()

        if view == "stats":
            stats = await emiten_svc.get_stats()
            return {"status": "success", "view": "stats", "data": stats}

        if view == "conglomerates":
            conglos = await emiten_svc.get_all_conglomerates()
            return {"status": "success", "view": "conglomerates", "data": conglos}

        # Regular multi-criteria search
        q_str = query or ""
        results = await emiten_svc.search_emitens(query=q_str, limit=limit)
        return {
            "status": "success",
            "query": q_str,
            "total_results": len(results),
            "results": results,
        }

    async def get_news(self) -> Dict[str, Any]:
        """
        Returns real-time BEI corporate action and domestic market news headlines.
        """
        from app.services.sector_service import SectorIntelligenceService
        sec_svc = SectorIntelligenceService()

        all_news = sec_svc.get_realtime_news()
        idx_news = {}
        for sec_key, items in all_news.items():
            if any(kw in sec_key.lower() for kw in ["idx", "bei", "ihsg", "saham", "emiten", "rupiah", "indonesia"]):
                idx_news[sec_key] = items

        return idx_news or all_news

