"""
idx_stock_service.py — Dedicated Service Layer for Indonesian Equities (BEI/IDX Intelligence).
Encapsulates 955 official BEI emiten profiles, conglomerate mapping, fundamental valuation,
real-time quotes, and corporate action news feeds.
Follows Controller-Service pattern: controllers have zero business logic.
"""

from typing import Any, Dict, List, Optional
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
        sector: Optional[str] = None,
        view: Optional[str] = None,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """
        Multi-criteria search over 955 official BEI issuers, conglomerate mapping,
        sector filtering, or aggregate universe statistics.
        """
        from app.services.ihsg_service import IHSGDossierService
        emiten_svc = IHSGDossierService()

        if view == "stats":
            stats = await emiten_svc.get_stats()
            return {"status": "success", "view": "stats", "data": stats}

        if view == "conglomerates":
            conglos = await self.get_all_conglomerates()
            return conglos

        q_str = query or ""
        results = await emiten_svc.search_emitens(query=q_str, limit=limit * 2 if sector else limit)

        # Apply sector filter if provided
        if sector:
            sec_lower = sector.strip().lower()
            results = [r for r in results if sec_lower in (r.get("sector") or "").lower()]

        results = results[:limit]
        return {
            "status": "success",
            "query": q_str,
            "sector": sector,
            "total_results": len(results),
            "results": results,
        }

    async def get_all_conglomerates(self) -> Dict[str, Any]:
        """
        Returns structured Top 200 Indonesian Conglomerates with constituent tickers.
        Symmetrically mirrors the US Conglomerates structure.
        """
        from app.services.ihsg_service import IHSGDossierService
        emiten_svc = IHSGDossierService()

        conglos = await emiten_svc.get_all_conglomerates()
        groups: List[Dict[str, Any]] = []

        for grp_name, constituents in conglos.items():
            if not grp_name or grp_name in ("Independen / Non-Konglomerasi", "None"):
                continue
            grp_id = grp_name.lower().replace(" ", "-").replace("/", "-")
            groups.append({
                "group_id": grp_id,
                "group_name": grp_name,
                "lead_figure": grp_name.replace("Grup ", "").replace("Group ", ""),
                "country": "ID",
                "description": f"Konglomerasi pasar modal Indonesia dengan {len(constituents)} emiten tercatat di BEI.",
                "total_constituents": len(constituents),
                "primary_tickers": [c["ticker"] for c in constituents],
                "constituents": constituents,
            })

        # Sort by total constituents descending
        groups.sort(key=lambda g: g["total_constituents"], reverse=True)

        return {
            "status": "success",
            "market": "IDX",
            "title": "Top 200 Indonesian Conglomerates & Business Groups",
            "total_groups": len(groups),
            "groups": groups,
        }

    async def get_conglomerate_detail(self, group_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves deep dossier on a specific Indonesian conglomerate group.
        """
        all_data = await self.get_all_conglomerates()
        groups = all_data.get("groups", [])
        clean_id = group_id.strip().lower()

        for g in groups:
            if (
                g.get("group_id") == clean_id
                or clean_id in g.get("group_name", "").lower()
                or clean_id in g.get("lead_figure", "").lower()
                or any(clean_id == t.lower() for t in g.get("primary_tickers", []))
            ):
                return g
        return None

    async def get_quote(self, ticker: str) -> Dict[str, Any]:
        """
        Retrieves real-time quote, company profile, and basic metrics for an IDX stock.
        Symmetrically mirrors the US /quote/{ticker} endpoint.
        """
        from app.utils.db_session import async_session_factory
        from app.repositories.realtime_quote_repository import RealtimeQuoteRepository
        from app.services.fundamental_service import FundamentalAIService

        clean_sym = ticker.upper().replace("$", "").strip()

        quote_data = None
        try:
            async with async_session_factory() as session:
                repo = RealtimeQuoteRepository(session)
                quote_record = await repo.get_quote(clean_sym)
                if quote_record:
                    quote_data = quote_record.to_dict()
        except Exception as e:
            logger.debug(f"DB quote lookup fallback for {clean_sym}: {e}")

        fund_svc = FundamentalAIService()
        try:
            fund_data = await fund_svc.get_idx_fundamental(clean_sym)
            fund_dict = fund_data.model_dump(mode="json")
        except Exception:
            fund_dict = {}

        price = quote_data.get("current_price") if quote_data else fund_dict.get("current_price", 0)
        change_pct = quote_data.get("change_pct") if quote_data else fund_dict.get("change_pct", 0)

        return {
            "status": "success",
            "ticker": clean_sym,
            "market": "IDX",
            "currency": "IDR",
            "quote": {
                "c": price,
                "dp": change_pct,
                "currency": "IDR",
                "market": "IDX",
            },
            "profile": {
                "name": fund_dict.get("company_name", clean_sym),
                "ticker": clean_sym,
                "sector": fund_dict.get("sector", "IDX Equities"),
                "country": "Indonesia",
            },
            "metrics": {
                "pe_ratio": fund_dict.get("pe_ratio"),
                "pbv_ratio": fund_dict.get("pbv_ratio"),
                "roe": fund_dict.get("roe"),
                "market_cap": fund_dict.get("market_cap_formatted"),
            },
        }

    async def get_dossier_detail(self, ticker: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves official BEI constituent corporate identity, sector, and RAG prompt injection block.
        Symmetrically mirrors the US /dossier/{ticker} endpoint.
        """
        from app.services.ihsg_service import IHSGDossierService
        emiten_svc = IHSGDossierService()

        clean_ticker = ticker.upper().replace("$", "").strip()
        profile = await emiten_svc.get_emiten_profile(clean_ticker)
        if not profile:
            return None

        rag_prompt = emiten_svc.format_dossier_text(profile)
        return {
            "status": "success",
            "ticker": clean_ticker,
            "company_name": profile.get("company_name", clean_ticker),
            "sector": profile.get("sector", "IDX Equities"),
            "sub_industry": profile.get("sub_industry", "Indonesian Listed Company"),
            "konglomerat_group": profile.get("konglomerat_group") or "Independen",
            "beneficial_owners": profile.get("beneficial_owners", []),
            "rag_dossier": rag_prompt,
            "profile": profile,
        }

    async def get_insider_trades(self, ticker: str) -> Dict[str, Any]:
        """
        Returns beneficial owners, PSP (Pemegang Saham Pengendali), and insider stake disclosures.
        Symmetrically mirrors the US /stocks/{ticker}/insider endpoint.
        """
        from app.services.ihsg_service import IHSGDossierService
        emiten_svc = IHSGDossierService()

        clean_ticker = ticker.upper().replace("$", "").strip()
        profile = await emiten_svc.get_emiten_profile(clean_ticker)
        insider_holders = profile.get("beneficial_owners", []) if profile else []

        return {
            "status": "success",
            "ticker": clean_ticker,
            "market": "IDX",
            "total_insiders_identified": len(insider_holders),
            "controlling_group": (profile.get("konglomerat_group") or "Independen") if profile else "N/A",
            "beneficial_owners": insider_holders,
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
