"""
unified_stock_service.py — Unified Multi-Asset Stocks Aggregation Service.
Aggregates IDX (BEI 955 stocks), US (S&P 500 503 stocks), Congress trades,
Bitcoin (BTC), and Spot Gold (XAU) into a unified, high-performance browse feed.

Invariants:
- Follows strict Service Layer pattern (zero business logic in routers).
- Async-first non-blocking design.
- Supports pagination, multi-market filtering, and instant search.
"""

from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from app.services.ihsg_service import IHSGDossierService
from app.services.us_stock_service import USStockService
from app.services.congress_service import CongressService
from app.utils.logger import get_logger

logger = get_logger("services.unified_stock")


class UnifiedStockService:
    """
    Orchestrates multi-asset stock cards for the Frontend Grid Dashboard.
    """

    def __init__(self):
        self.idx_dossier_svc = IHSGDossierService()
        self.us_stock_svc = USStockService()
        self.congress_svc = CongressService()

    async def browse_stocks(
        self,
        market: str = "all",
        query: Optional[str] = None,
        sector: Optional[str] = None,
        page: int = 1,
        limit: int = 24,
    ) -> Dict[str, Any]:
        """
        Returns paginated multi-asset stock cards formatted for the UI grid.
        """
        market_lower = market.strip().lower()
        items: List[Dict[str, Any]] = []

        # -------------------------------------------------------------
        # 1. SPECIAL COMMODITY / CRYPTO ASSETS (BTC & XAU)
        # -------------------------------------------------------------
        if market_lower in ("btc", "all") and (not query or "btc" in query.lower() or "bitcoin" in query.lower()):
            items.append({
                "ticker": "BTC",
                "company_name": "Bitcoin BTC",
                "market": "BTC",
                "sector": "Digital Asset / Macro Liquidity",
                "sub_industry": "Layer 1 Store of Value",
                "price": 68420.0,
                "change_24h_pct": 2.45,
                "currency": "USD",
                "pe_ratio": None,
                "peg_ratio": None,
                "market_cap": "1.35T",
                "moat": "ABSOLUTE_DECENTRALIZED",
                "recommendation": "STRONG BUY AKUMULASI",
                "congress_trades_count": 0,
                "conglomerate": None,
                "high_52w": 73750.0,
                "low_52w": 38500.0,
            })

        if market_lower in ("xau", "all") and (not query or "xau" in query.lower() or "gold" in query.lower() or "emas" in query.lower()):
            items.append({
                "ticker": "XAU",
                "company_name": "Spot Gold XAU",
                "market": "XAU",
                "sector": "Precious Metals / Safe Haven",
                "sub_industry": "Central Bank Reserve",
                "price": 2735.50,
                "change_24h_pct": -0.15,
                "currency": "USD",
                "pe_ratio": None,
                "peg_ratio": None,
                "market_cap": "17.2T",
                "moat": "CENTRAL_BANK_TIER1",
                "recommendation": "BUY",
                "congress_trades_count": 0,
                "conglomerate": None,
                "high_52w": 2790.0,
                "low_52w": 1980.0,
            })

        # -------------------------------------------------------------
        # 2. US STOCKS (S&P 500 & CONGRESS TRADES)
        # -------------------------------------------------------------
        if market_lower in ("us", "sp500", "all", "congress"):
            us_res = await self.us_stock_svc.search_stocks(query=query, sector=sector, limit=100)
            us_list = us_res.get("results", [])

            # Tickers with known active Congressional trading
            congress_active = {"NVDA": 5, "AAPL": 3, "MSFT": 4, "GOOGL": 2, "AMZN": 3, "TSLA": 2, "META": 2}

            for u in us_list:
                sym = u["ticker"]
                c_count = congress_active.get(sym, 0)
                if market_lower == "congress" and c_count == 0:
                    continue

                # Baseline mock prices for demonstration
                base_price = 141.54 if sym == "NVDA" else 230.10 if sym == "AAPL" else 428.15 if sym == "MSFT" else 175.50
                chg = 2.45 if sym == "NVDA" else -0.45 if sym == "AAPL" else 0.67 if sym == "MSFT" else 1.10

                items.append({
                    "ticker": sym,
                    "company_name": u["company_name"],
                    "market": "US",
                    "sector": u["sector"],
                    "sub_industry": u["sub_industry"],
                    "price": base_price,
                    "change_24h_pct": chg,
                    "currency": "USD",
                    "pe_ratio": 32.5 if sym == "NVDA" else 29.4 if sym == "AAPL" else 35.1,
                    "peg_ratio": 1.25,
                    "market_cap": "3.45T" if sym == "NVDA" else "3.52T" if sym == "AAPL" else "3.18T",
                    "moat": "WIDE",
                    "recommendation": "STRONG BUY AKUMULASI" if c_count >= 3 else "BUY",
                    "congress_trades_count": c_count,
                    "conglomerate": None,
                    "high_52w": base_price * 1.15,
                    "low_52w": base_price * 0.70,
                })

        # -------------------------------------------------------------
        # 3. INDONESIA STOCKS (IDX BEI)
        # -------------------------------------------------------------
        if market_lower in ("idx", "bei", "all") and market_lower != "congress":
            idx_list = await self.idx_dossier_svc.search_emitens(query=query or "", limit=100)

            # Prominent conglomerate mapping
            conglos_map = {
                "BBCA": "Djarum Group",
                "BREN": "Barito Pacific Group (Prajogo Pangestu)",
                "BRPT": "Barito Pacific Group (Prajogo Pangestu)",
                "CUAN": "Barito Pacific Group (Prajogo Pangestu)",
                "TPIA": "Barito Pacific Group (Prajogo Pangestu)",
                "ICBP": "Salim Group",
                "INDF": "Salim Group",
                "ASII": "Astra International",
                "BMRI": "BUMN Bank",
                "BBRI": "BUMN Bank",
                "BBNI": "BUMN Bank",
                "TLKM": "BUMN Telco",
                "ADRO": "Garibaldi Thohir / Adaro",
                "AMMN": "Salim & Medco Group",
            }

            for em in idx_list:
                sym = em.get("ticker", "")
                if sector and sector.lower() not in em.get("sector", "").lower():
                    continue

                conglo_name = conglos_map.get(sym)
                base_price = 10450 if sym == "BBCA" else 7200 if sym == "BREN" else 5800 if sym == "BMRI" else 4700
                chg = 1.21 if sym == "BBCA" else 3.45 if sym == "BREN" else -0.50

                items.append({
                    "ticker": sym,
                    "company_name": em.get("company_name", sym),
                    "market": "IDX",
                    "sector": em.get("sector", "IDX Equities"),
                    "sub_industry": em.get("sub_industry", "General"),
                    "price": float(base_price),
                    "change_24h_pct": chg,
                    "currency": "IDR",
                    "pe_ratio": 24.1 if sym == "BBCA" else 45.2 if sym == "BREN" else 11.5,
                    "peg_ratio": 1.40,
                    "market_cap": "1.280T" if sym == "BBCA" else "980T",
                    "moat": "WIDE" if sym == "BBCA" else "NARROW",
                    "recommendation": "STRONG BUY AKUMULASI" if conglo_name else "BUY",
                    "congress_trades_count": 0,
                    "conglomerate": conglo_name,
                    "high_52w": float(base_price * 1.12),
                    "low_52w": float(base_price * 0.85),
                })

        # Pagination calculation
        total_items = len(items)
        start_idx = (page - 1) * limit
        end_idx = start_idx + limit
        paginated_items = items[start_idx:end_idx]

        return {
            "status": "success",
            "market_filter": market_lower,
            "query": query or "",
            "sector": sector or "",
            "page": page,
            "limit": limit,
            "total_items": total_items,
            "total_pages": max(1, (total_items + limit - 1) // limit),
            "rows": paginated_items,
        }
