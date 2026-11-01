"""
macro_service.py — Dedicated Service Layer for Global Macro & 12 Physical Commodities.
Encapsulates global macro overview, deep-dive commodity analysis, and macro news aggregation.
Follows Controller-Service pattern: controllers have zero business logic.
"""

from typing import Any, Dict, Optional
from datetime import datetime, timezone

from app.utils.logger import get_logger

logger = get_logger("services.macro")


class MacroService:
    """
    Dedicated Service Layer for Global Macroeconomics & 12 Physical Benchmark Commodities.
    """

    async def get_overview(self, session: str = "Morning Commodity Briefing") -> Dict[str, Any]:
        """
        Retrieves unified global macro overview (XAU/USD, Bitcoin, 12 physical commodities,
        top gainers/losers) with dual schema output (clean JSON + social_text).
        """
        from app.services.fundamental_service import FundamentalAIService
        fund_svc = FundamentalAIService()

        overview = await fund_svc.get_global_macro_fundamental(session_name=session)
        data = overview.model_dump(mode="json")

        text_copy = data.get("formatted_social_text", "")
        data["social_text"] = text_copy

        return data

    async def get_commodity_detail(self, commodity_key: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves deep-dive intelligence and underlying news articles for a single commodity.
        """
        from app.services.sector_service import SectorIntelligenceService
        sec_svc = SectorIntelligenceService()

        detail = sec_svc.get_sector_detail(category="commodity", sector_key=commodity_key)
        if not detail:
            return None

        data = detail.model_dump(mode="json")
        return data

    async def get_news(self) -> Dict[str, Any]:
        """
        Returns real-time global macroeconomic news (CPI, Fed, DXY, tariffs, energy).
        Pure Service logic: eliminates router filtering loop.
        """
        from app.services.sector_service import SectorIntelligenceService
        sec_svc = SectorIntelligenceService()

        all_news = sec_svc.get_realtime_news()
        macro_news = {}
        for sec_key, items in all_news.items():
            if any(kw in sec_key.lower() for kw in ["macro", "gold", "oil", "copper", "tin", "nickel", "coal", "cpo"]):
                macro_news[sec_key] = items

        return macro_news or all_news

