import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import time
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

router = APIRouter(prefix="/api/v1/news", tags=["News and Trading Council"])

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


def _format_pub_date(pub_date: Any) -> str:
    try:
        if isinstance(pub_date, str):
            dt = datetime.fromisoformat(pub_date.replace("Z", "+00:00"))
        elif isinstance(pub_date, datetime):
            dt = pub_date
        else:
            return ""
        months = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
        return f"{dt.day:02d} {months[dt.month - 1]} {dt.year}"
    except Exception:
        return ""


async def _rank_top3_hottest_macro_news(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Ranks top 3 hottest macro news items within 72 hours using thinking AI.
    Caches output for 15 minutes to preserve fast non-blocking response times.
    """
    if len(candidates) <= 3:
        return candidates

    cand_subset = candidates[:12]
    cand_sig = hashlib.sha256("_".join([x["title"] for x in cand_subset]).encode()).hexdigest()
    cache_dir = Path("backend/cache/macro")
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"top3_hottest_{cand_sig}.json"

    selected_indices = []
    if cache_file.exists() and (time.time() - cache_file.stat().st_mtime < 900):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                selected_indices = json.load(f)
        except Exception:
            selected_indices = []

    if not selected_indices:
        try:
            prompt_messages = [
                {
                    "role": "system",
                    "content": (
                        "Anda adalah Chief Global Macro Strategist. Tugas Anda: Menganalisis daftar berita pasar makro 3 hari terakhir "
                        "dan memilih TEPAT 3 BERITA PALING PANAS DAN BERDAMPAK TINGGI terhadap kebijakan suku bunga, inflasi, "
                        "komoditas fisik, atau likuiditas pasar global.\n"
                        "Kembalikan HANYA JSON array berisi 3 bilangan bulat indeks berita terpilih berbasis 0 tanpa markdown:\n"
                        "[0, 2, 4]"
                    )
                },
                {
                    "role": "user",
                    "content": (
                        "Daftar Berita Makro 3 Hari Terakhir:\n" +
                        "\n".join([f"[{i}] {it['title']} - Sumber: {it['source']} - Waktu: {it['time']}" for i, it in enumerate(cand_subset)]) +
                        "\nPilih 3 indeks berita paling panas."
                    )
                }
            ]
            ai_resp = await asyncio.wait_for(
                council_service.hermes_svc.invoke_agent(
                    messages=prompt_messages,
                    temperature=0.1,
                    max_tokens=1000,
                    timeout_seconds=15.0,
                ),
                timeout=16.0,
            )
            match = re.search(r'\[\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\]', ai_resp)
            if match:
                selected_indices = json.loads(match.group(0))
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(selected_indices, f)
        except Exception as err:
            logger.debug(f"Thinking AI top 3 selection fallback: {err}")

    if selected_indices and isinstance(selected_indices, list) and len(selected_indices) >= 3:
        valid_indices = [idx for idx in selected_indices if isinstance(idx, int) and 0 <= idx < len(cand_subset)]
        if len(valid_indices) >= 3:
            top3 = [cand_subset[i] for i in valid_indices[:3]]
            remainder = [item for item in candidates if item not in top3]
            return top3 + remainder

    # Fallback heuristic: sort by impact label then recency
    sorted_items = sorted(candidates, key=lambda x: (1 if x.get("impact") == "Tinggi" else 2, x.get("time", "")))
    return sorted_items


async def _get_macro_items_from_cache(limit: int = 30) -> List[Dict[str, Any]]:
    scraped_docs = council_service.tv_scraper.load_from_cache(category="us", limit=60)
    macro_items: List[Dict[str, Any]] = []
    seen_titles = set()
    now_utc = datetime.now(timezone.utc)
    cutoff_72h = now_utc - timedelta(hours=72)

    # Iterasi dari dokumen paling mutakhir ke lama
    for doc in reversed(scraped_docs):
        t = (doc.title or "").strip()
        if not t or t in seen_titles:
            continue

        # Jendela waktu 72 jam
        if doc.publication_date:
            pub_dt = doc.publication_date
            if pub_dt.tzinfo is None:
                pub_dt = pub_dt.replace(tzinfo=timezone.utc)
            else:
                pub_dt = pub_dt.astimezone(timezone.utc)
            if pub_dt < cutoff_72h:
                continue

        seen_titles.add(t)

        src_name = _extract_source_name(doc.raw_text or "", getattr(doc, "source_name", "TradingView News"), title=t)
        cat = _detect_category(t, doc.raw_text or "")
        high_impact_keywords = ["cpi", "nfp", "fed", "rate", "surge", "record", "war", "tariff", "opec", "oil", "gold", "earnings", "stimulus", "deficit", "inflation"]
        impact = "Tinggi" if any(w in t.lower() for w in high_impact_keywords) else "Sedang"
        rel_time = _format_rel_time(doc.publication_date)
        pub_date_str = _format_pub_date(doc.publication_date)

        macro_items.append({
            "title": t,
            "source": src_name,
            "source_name": src_name,
            "url": doc.source_url or "https://www.tradingview.com/news/",
            "source_url": doc.source_url or "https://www.tradingview.com/news/",
            "date": pub_date_str,
            "published_at": str(doc.publication_date) if doc.publication_date else "",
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
                        g_pub = g_data.get("publication_date")
                        if g_pub:
                            try:
                                g_dt = datetime.fromisoformat(str(g_pub).replace("Z", "+00:00"))
                                if g_dt < cutoff_72h:
                                    continue
                            except Exception:
                                pass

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
                            "date": _format_pub_date(g_pub),
                            "published_at": str(g_pub) if g_pub else "",
                            "time": _format_rel_time(g_pub),
                            "category": cat,
                            "impact": impact,
                        })
        except Exception as ge:
            logger.debug(f"Failed to read gold news history: {ge}")

    # Inject verified Arbitrage High-Impact news (PPI, CPI, NFP, FOMC)
    macro_cache_dir = Path(__file__).resolve().parent.parent.parent / "cache" / "macro"
    for cat_id in ("ppi", "cpi", "nfp", "fomc"):
        arb_cache = macro_cache_dir / f"arbitrage_{cat_id}_news.jsonl"
        if arb_cache.exists():
            try:
                with open(arb_cache, "r", encoding="utf-8") as af:
                    for line in af:
                        if not line.strip():
                            continue
                        a_item = json.loads(line)
                        at = a_item.get("title", "").strip()
                        if at and at not in seen_titles:
                            seen_titles.add(at)
                            macro_items.append(a_item)
            except Exception:
                pass

    # Prioritaskan Top 3 berita paling panas menggunakan penalaran Thinking AI
    ranked_items = await _rank_top3_hottest_macro_news(macro_items)
    return ranked_items[:limit]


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
            items = await _get_macro_items_from_cache(limit=limit)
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
    limit: int = Query(default=300, ge=1, le=500, description="Max calendar events to return"),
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
async def get_automated_ai_decision(
    router_mode: Optional[str] = Query(default=None, alias="router", description="Optional AI router override: default | bifrost | 9router"),
) -> Dict[str, Any]:
    """
    Pusat Keputusan Otomatis AI:
    Mendelegasikan evaluasi katalis berita terbaru dan konsensus 15 dewan spesialis ke NewsIntelligenceService.
    """
    from app.services.news_intelligence_service import NewsIntelligenceService

    try:
        macro_news = await _get_macro_items_from_cache(limit=5)
        svc = NewsIntelligenceService()
        return await svc.build_automated_decision(
            council_service=council_service,
            macro_news=macro_news,
            router_mode=router_mode,
        )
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

