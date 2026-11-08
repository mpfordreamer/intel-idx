from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query, status
from app.services.idx_stock_service import IDXStockService
from app.services.us_stock_service import USStockService
from app.services.crypto_service import CryptoService
from app.services.xau_service import XAUService
from app.services.macro_service import MacroService
from app.services.trading_council_service import TradingCouncilService
from app.schemas.council_schema import (
    EconomicCalendarResponse,
    CalendarSyncResponse,
    CouncilArgumentsResponse,
    WhatIfMatrixRequest,
    WhatIfMatrixResponse,
)
from app.utils.logger import get_logger

logger = get_logger("routers.news")

router = APIRouter(prefix="/api/v1/news", tags=["News Intelligence & AI Trading Council"])

idx_stock_service = IDXStockService()
us_stock_service = USStockService()
crypto_service = CryptoService()
xau_service = XAUService()
macro_service = MacroService()
council_service = TradingCouncilService()


def _extract_source_name(raw_text: str, default_src: str, title: str = "") -> str:
    if "Penerbit:" in raw_text:
        p = raw_text.split("Penerbit:")[-1].split("\n")[0].strip()
        if p:
            return p
    if " - " in title:
        parts = title.rsplit(" - ", 1)
        src_candidate = parts[1].strip()
        if 1 < len(src_candidate) < 30:
            return src_candidate
    return default_src


def _detect_category(title: str, text: str) -> str:
    s = f"{title} {text}".lower()
    if any(w in s for w in ["gold", "silver", "emas", "perak", "bullion", "xau"]):
        return "Logam Mulia"
    elif any(w in s for w in ["oil", "brent", "wti", "crude", "gas", "minyak", "energy", "energi"]):
        return "Minyak & Energi"
    elif any(w in s for w in ["cpo", "palm", "sawit", "wheat", "corn", "agri"]):
        return "Komoditas Fisik"
    elif any(w in s for w in ["fed", "rate", "yield", "inflation", "cpi", "dxy", "dollar", "suku bunga"]):
        return "Makro Global"
    return "Pasar Global"


def _format_rel_time(pub_date: Any) -> str:
    try:
        if isinstance(pub_date, str):
            dt = datetime.fromisoformat(pub_date.replace("Z", "+00:00"))
        elif isinstance(pub_date, datetime):
            dt = pub_date
        else:
            return "Baru saja"
        now = datetime.now(timezone.utc)
        diff = (now - dt).total_seconds()
        if diff < 3600:
            mins = max(1, int(diff / 60))
            return f"{mins} menit lalu"
        elif diff < 86400:
            hours = max(1, int(diff / 3600))
            return f"{hours} jam lalu"
        else:
            days = max(1, int(diff / 86400))
            return f"{days} hari lalu"
    except Exception:
        return "Baru saja"


def _get_macro_items_from_cache(limit: int = 30) -> List[Dict[str, Any]]:
    scraped_docs = council_service.tv_scraper.load_from_cache(category="us", limit=60)
    macro_items: List[Dict[str, Any]] = []
    seen_titles = set()

    for doc in scraped_docs:
        t = (doc.title or "").strip()
        if not t or t in seen_titles:
            continue
        seen_titles.add(t)

        src_name = _extract_source_name(doc.raw_text or "", getattr(doc, "source_name", "TradingView News"), title=t)
        cat = _detect_category(t, doc.raw_text or "")
        impact = "Tinggi" if any(w in t.lower() for w in ["cpi", "nfp", "fed", "rate", "surge", "record", "war", "tariff", "opec", "oil", "gold"]) else "Sedang"
        rel_time = _format_rel_time(doc.publication_date)

        macro_items.append({
            "title": t,
            "source": src_name,
            "source_name": src_name,
            "url": doc.source_url or "https://www.tradingview.com/news/",
            "source_url": doc.source_url or "https://www.tradingview.com/news/",
            "time": rel_time,
            "category": cat,
            "impact": impact,
        })

    gold_cache_path = Path(__file__).resolve().parent.parent.parent / "cache" / "macro" / "gold_news_history.jsonl"
    if len(macro_items) < limit and gold_cache_path.exists():
        try:
            with open(gold_cache_path, "r", encoding="utf-8") as f:
                lines = f.readlines()[-40:]
                for line in reversed(lines):
                    if not line.strip():
                        continue
                    g_data = json.loads(line)
                    gt = g_data.get("title", "").strip()
                    if gt and gt not in seen_titles:
                        seen_titles.add(gt)
                        g_src = _extract_source_name(g_data.get("raw_text", ""), "Kitco Gold & Bullion", title=gt)
                        cat = _detect_category(gt, g_data.get("raw_text", ""))
                        impact = "Tinggi" if any(w in gt.lower() for w in ["record", "high", "bank", "surge", "war", "fed", "rate"]) else "Sedang"
                        macro_items.append({
                            "title": gt,
                            "source": g_src,
                            "source_name": g_src,
                            "url": g_data.get("source_url") or "https://www.kitco.com/news",
                            "source_url": g_data.get("source_url") or "https://www.kitco.com/news",
                            "time": _format_rel_time(g_data.get("publication_date")),
                            "category": cat,
                            "impact": impact,
                        })
        except Exception as ge:
            logger.debug(f"Failed to read gold news history: {ge}")

    return macro_items[:limit]


@router.get(
    "/feed",
    summary="Get multi-asset news feed aggregated across bourses or filtered by market",
    status_code=status.HTTP_200_OK,
)
async def get_news_feed(
    market: str = Query(default="all", description="Market category: all, idx, us, btc, xau, macro, congress"),
    limit: int = Query(default=30, ge=1, le=100, description="Max news items to return"),
) -> Dict[str, Any]:
    """
    Standardized multi-asset news feed endpoint matching navbar tabs.
    Returns categorized breaking news headlines with timestamps, source, and sentiment.
    """
    try:
        clean_market = market.strip().lower()
        if clean_market == "idx":
            items = await idx_stock_service.get_news()
        elif clean_market == "us":
            items = await us_stock_service.get_news()
        elif clean_market in ("btc", "crypto"):
            items = await crypto_service.get_news()
        elif clean_market == "xau":
            items = await xau_service.get_news()
        elif clean_market == "macro":
            items = _get_macro_items_from_cache(limit=limit)
        elif clean_market == "congress":
            us_news = await us_stock_service.get_news()
            items = {"congress": us_news.get("congress", []) if isinstance(us_news, dict) else []}
        else:
            # Aggregated feed across markets
            idx_n = await idx_stock_service.get_news()
            us_n = await us_stock_service.get_news()
            btc_n = await crypto_service.get_news()
            macro_n = await macro_service.get_news()
            items = {
                "idx": idx_n,
                "us": us_n,
                "btc": btc_n,
                "macro": macro_n,
            }

        return {
            "status": "success",
            "market": clean_market,
            "data": items,
        }
    except Exception as e:
        logger.error(f"Error fetching news feed: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/calendar",
    response_model=EconomicCalendarResponse,
    summary="Institutional 2+ Years TradingView Economic Calendar",
    status_code=status.HTTP_200_OK,
)
async def get_economic_calendar(
    date_from: Optional[str] = Query(default=None, description="Start date YYYY-MM-DD"),
    date_to: Optional[str] = Query(default=None, description="End date YYYY-MM-DD"),
    date_exact: Optional[str] = Query(default=None, description="Specific date YYYY-MM-DD"),
    country: Optional[str] = Query(default=None, description="Country ISO USD, EUR, GBP, JPY, CNY, AUD, DEU"),
    impact: Optional[int] = Query(default=None, ge=1, le=3, description="Min impact: 1 Low, 2 Med, 3 High"),
    category: Optional[str] = Query(default=None, description="Category filter"),
    query: Optional[str] = Query(default=None, description="Keyword search query"),
    limit: int = Query(default=60, ge=1, le=300, description="Max calendar events to return"),
):
    """
    Standardized TradingView economic calendar gateway with weekly strip navigation.
    """
    try:
        res = await council_service.get_economic_calendar(
            date_from=date_from,
            date_to=date_to,
            date_exact=date_exact,
            country=country,
            impact_min=impact,
            category=category,
            query=query,
            limit=limit,
        )
        if hasattr(res, "events") and isinstance(res.events, list):
            res.events.sort(key=lambda ev: (getattr(ev, "date", "") or "", getattr(ev, "time", "") or ""), reverse=False)
        return res
    except Exception as e:
        logger.error(f"Error fetching news economic calendar: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/calendar/sync",
    response_model=CalendarSyncResponse,
    summary="Trigger dynamic synchronization of calendar events from TradingView breaking news",
    status_code=status.HTTP_200_OK,
)
async def sync_economic_calendar(
    force_live: bool = Query(default=False, description="Force live scrape directly"),
):
    """
    Synchronizes newest actual release data from breaking news into disk cache.
    """
    try:
        return await council_service.sync_calendar_events_with_live_data(force_live=force_live)
    except Exception as e:
        logger.error(f"Error executing calendar sync: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/ai-decision",
    summary="Automated AI Council Consensus and Ruling based on newest scraped news",
    status_code=status.HTTP_200_OK,
)
async def get_automated_ai_decision() -> Dict[str, Any]:
    """
    Pusat Keputusan Otomatis AI:
    Membaca rilis berita ekonomi hasil scraping terbaru, mengekstrak katalis utama,
    dan menghitung konsensus 15 dewan spesialis trading beserta putusan Grand Master Vance
    secara otomatis tanpa memerlukan input formulir manual dari pengguna.
    """
    try:
        # 1. Ambil rilis berita makro dan kalender ekonomi terbaru
        cal_res = await council_service.get_economic_calendar(limit=10)
        events = cal_res.events if hasattr(cal_res, "events") else []

        macro_news = _get_macro_items_from_cache(limit=5)
        top_news = macro_news[0] if macro_news else None

        catalyst = "US Non-Farm Payrolls and Fed Rate Decision"
        event_date = None
        news_source = "Global Macro News"
        scraped_ago = "Baru saja"

        if top_news:
            catalyst = top_news.get("title", catalyst)
            news_source = top_news.get("source", "Global Macro News")
            scraped_ago = top_news.get("time", "Baru saja")
        elif events and len(events) > 0:
            top_event = events[0]
            catalyst = getattr(top_event, "title", catalyst)
            event_date = getattr(top_event, "date", None)
            country = getattr(top_event, "country", "USD")
            news_source = f"{country} Economic Release"

        clean_catalyst = str(catalyst).replace("(", "").replace(")", "").strip()

        # 2. Dapatkan argumen 15 spesialis dan konsensus
        council_args = await council_service.get_council_arguments(catalyst=clean_catalyst, event_date=event_date)
        
        # 3. Hitung estimasi volatilitas dan rekomendasi taktis
        consensus = getattr(council_args, "consensus", None)
        bullish_cnt = getattr(consensus, "bullish_count", 9) if consensus else 9
        bearish_cnt = getattr(consensus, "bearish_count", 3) if consensus else 3
        neutral_cnt = getattr(consensus, "neutral_count", 3) if consensus else 3
        
        if bullish_cnt >= 10:
            rekomendasi = "STRONG BUY AKUMULASI"
            move = "+150 s/d +300 Pips"
            guidance = "Akumulasi bertahap pada batas likuiditas harga saat terjadi retest minor."
        elif bullish_cnt > bearish_cnt:
            rekomendasi = "BUY"
            move = "+80 s/d +180 Pips"
            guidance = "Ambil posisi beli moderat dengan rasio risiko imbal hasil terukur."
        elif bearish_cnt >= 10:
            rekomendasi = "AVOID"
            move = "-150 s/d -280 Pips"
            guidance = "Pertahankan posisi tunai dan hindari eksposur aset berisiko tinggi."
        else:
            rekomendasi = "HOLD WATCH"
            move = "Konsolidasi 40 s/d 90 Pips"
            guidance = "Pasar berada di fase kesetimbangan, tunggu konfirmasi penembusan struktur."

        summary_points_id = [
            f"Katalis utama pasar global berpusat pada {clean_catalyst} yang memandu transmisi likuiditas rilis berita ke pergerakan harga lintas aset.",
            f"Konsensus 15 dewan spesialis mencatat {bullish_cnt} sentimen Bullish berbanding {bearish_cnt} Bearish dengan putusan taktis {rekomendasi}.",
            f"Estimasi pergerakan harga terproyeksi {move} dengan panduan eksekusi: {guidance}"
        ]
        summary_points_en = [
            f"Primary global market catalyst currently centers on {clean_catalyst}, anchoring cross-asset liquidity transmission.",
            f"Institutional 15-desk council consensus records {bullish_cnt} Bullish vs {bearish_cnt} Bearish votes with a tactical ruling of {rekomendasi}.",
            f"Estimated price volatility projected at {move} with tactical execution playbook: {guidance}"
        ]

        return {
            "status": "success",
            "catalyst": clean_catalyst,
            "event_date": event_date,
            "news_source": news_source,
            "scraped_ago": scraped_ago,
            "recommendation": f"🎯 Rekomendasi : {rekomendasi}",
            "raw_recommendation": rekomendasi,
            "estimated_move": move,
            "tactical_guidance": guidance,
            "executive_summary_points": {
                "id": summary_points_id,
                "en": summary_points_en,
            },
            "consensus": {
                "bullish_count": bullish_cnt,
                "bearish_count": bearish_cnt,
                "neutral_count": neutral_cnt,
                "bullish_pct": round((bullish_cnt / 15) * 100, 1),
                "bearish_pct": round((bearish_cnt / 15) * 100, 1),
                "neutral_pct": round((neutral_cnt / 15) * 100, 1),
            },
            "council_arguments": council_args,
        }
    except Exception as e:
        logger.error(f"Error generating automated AI decision: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/what-if",
    response_model=WhatIfMatrixResponse,
    summary="Institutional 3-Tier What-If Scenario Matrix",
    status_code=status.HTTP_200_OK,
)
async def generate_what_if_matrix(request: WhatIfMatrixRequest):
    """
    3-Tier What-If Simulator: Hot Surprise, In-Line Consensus, Cool Miss.
    """
    try:
        return council_service.generate_what_if_matrix(request=request)
    except Exception as e:
        logger.error(f"Error generating what-if matrix in news router: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/specialists",
    response_model=CouncilArgumentsResponse,
    summary="Arguments from 15 Specialist Desks",
    status_code=status.HTTP_200_OK,
)
async def get_specialists_arguments(
    catalyst: str = Query(default="US Non-Farm Payrolls (NFP)", description="Catalyst title"),
    event_date: Optional[str] = Query(default=None, description="Event date YYYY-MM-DD"),
):
    """
    Detailed thesis, conviction %, and quantitative metrics from 15 AI Specialist Desks.
    """
    try:
        return await council_service.get_council_arguments(catalyst=catalyst, event_date=event_date)
    except Exception as e:
        logger.error(f"Error fetching specialists arguments in news router: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

