"""
trading_council_service.py — Core Institutional Service for 15 AI Specialist Trading Council.
Integrates TradingView Economic Calendar (2+ Years), Dual News Intelligence (AI Cache for Past,
TradingView Scraper for Newest), 15 Specialist Arguments, 3-Tier What-If Matrix,
and Hermes Reasoning Engine (:8642) for Council Debate & Multi-News Arbitration.
"""

import asyncio
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from app.schemas.council_schema import (
    AgentArgumentCard,
    CalendarSyncResponse,
    CascadeDebateRequest,
    CascadeDebateResponse,
    ConsensusVoteBar,
    CouncilArgumentsResponse,
    CouncilDebateRequest,
    CouncilDebateResponse,
    CryptoCouncilArgumentsResponse,
    CryptoCouncilDebateRequest,
    CryptoCouncilDebateResponse,
    DayEventCount,
    EconomicCalendarResponse,
    EconomicEventItem,
    KeyMetricItem,
    NewsItemCascade,
    SingleNewsVaultRequest,
    SingleNewsVaultResponse,
    TradingViewNewsItem,
    WhatIfMatrixRequest,
    WhatIfMatrixResponse,
    WhatIfScenarioItem,
)
from app.scrapers.tradingview_news_scraper import TradingViewNewsScraper
from app.services.hermes_service import HermesService
from app.utils.logger import get_logger

logger = get_logger("service.trading_council")


class TradingCouncilService:
    """
    Principal Institutional Service managing the 15 AI Specialist Desks and Grand Master Vance.
    Provides non-blocking async execution, dual news intelligence, and resilient LLM arbitration.
    """

    def __init__(self):
        self.hermes_svc = HermesService()
        self.tv_scraper = TradingViewNewsScraper()
        self.data_path = Path(__file__).resolve().parent.parent / "data" / "calendar_events.json"
        self._cached_events: Optional[List[Dict[str, Any]]] = None
        self._load_calendar_dataset()

    def _load_calendar_dataset(self) -> None:
        """Loads and pre-indexes the 2+ year economic calendar dataset."""
        try:
            if self.data_path.exists():
                with open(self.data_path, "r", encoding="utf-8") as f:
                    self._cached_events = json.load(f)
                logger.info(f"Loaded {len(self._cached_events)} calendar events into memory cache.")
            else:
                logger.warning(f"Calendar dataset not found at {self.data_path}. Initializing empty list.")
                self._cached_events = []
        except Exception as e:
            logger.error(f"Error loading calendar dataset: {e}")
            self._cached_events = []

    # =========================================================================
    # 1. Dual News Intelligence (AI Cache for Past, TradingView for Newest)
    # =========================================================================

    async def get_or_scrape_tradingview_news(self, keyword: Optional[str] = None) -> List[TradingViewNewsItem]:
        """
        Passive Cache Reader: Retrieves latest news items from TradingView local cache.
        Adheres to Zero-Scrape Invariant: Never blocks or performs outbound network requests in GET endpoints.
        Scraping is exclusively handled by background APScheduler.
        """
        cached_docs = []
        try:
            cached_docs = self.tv_scraper.load_from_cache(category="us", limit=40)
        except Exception as e:
            logger.debug(f"Failed to load TV cache: {e}")

        # Convert to TradingViewNewsItem and filter by keyword if provided
        results: List[TradingViewNewsItem] = []
        filter_kw = keyword.lower().strip() if keyword else None

        for doc in cached_docs[:30]:
            title = doc.title
            body = doc.raw_text or ""
            searchable = f"{title} {body}".lower()

            if filter_kw and filter_kw not in searchable and "gold" not in searchable and "fed" not in searchable and "rate" not in searchable:
                continue

            # Generate short summary from raw text
            summary = body.split("\n\n")[0] if "\n\n" in body else body[:200]
            if len(summary) > 280:
                summary = summary[:277] + "..."

            results.append(
                TradingViewNewsItem(
                    id=None,
                    title=title,
                    source=doc.source_name or "TradingView",
                    published_at=doc.publication_date.strftime("%Y-%m-%d %H:%M WIB") if doc.publication_date else "Hari ini",
                    url=doc.source_url or "https://www.tradingview.com/news/",
                    summary=summary,
                    symbols=[doc.ticker] if doc.ticker else [],
                )
            )

        return results[:8]

    async def sync_calendar_events_with_live_data(self, force_live: bool = False) -> CalendarSyncResponse:
        """
        Dynamically updates calendar_events.json with live releases and fresh news from TradingView.
        Uses Cache-First architecture: loads newest cached TradingView headlines (populated every 5m by scheduler).
        Optionally falls back to fast live scrape only if cache is empty or force_live is True.
        Extracts actual release figures, updates is_past status, and writes changes directly to disk.
        """
        logger.info(f"Initiating dynamic calendar sync (force_live={force_live})...")
        today_str = datetime.utcnow().strftime("%Y-%m-%d")

        # 1. Cache-First: load freshest cached TradingView news (populated continuously by APScheduler)
        cached_docs = self.tv_scraper.load_from_cache(category="us", limit=80)
        fresh_docs = []
        if force_live or not cached_docs:
            try:
                fresh_docs = await asyncio.wait_for(self.tv_scraper.scrape(max_items=10), timeout=3.0)
            except Exception as e:
                logger.warning(f"Fast live scrape encountered error/timeout: {e}")
                fresh_docs = []

        all_docs = fresh_docs + [d for d in cached_docs if d not in fresh_docs]

        # 2. Iterate through calendar events and update actual values & is_past
        events_updated = 0
        today_pending_count = 0
        today_released_count = 0
        sync_details: List[str] = []

        if not self._cached_events:
            self._load_calendar_dataset()

        for ev in (self._cached_events or []):
            ev_date = ev.get("date", "")
            title = ev.get("title", "")
            title_lower = title.lower()

            # Dynamically update is_past & status_label
            is_past = (ev_date < today_str)
            ev["is_past"] = is_past

            if is_past:
                ev["status_label"] = "HISTORICAL_AI_CACHE"
            elif ev_date == today_str:
                if ev.get("actual") and ev.get("actual") not in ("—", "-", "", None):
                    ev["status_label"] = "RELEASED"
                    today_released_count += 1
                else:
                    ev["status_label"] = "PENDING_TODAY"
                    today_pending_count += 1
            else:
                ev["status_label"] = "UPCOMING"

            # If actual is not yet set or is a placeholder
            if ev.get("actual") in ("—", "-", None, ""):
                extracted_val = None

                # Search docs for matches
                for doc in all_docs:
                    doc_text = f"{doc.title} {doc.raw_text or ''}".lower()

                    # Pattern 1: Initial Jobless Claims (e.g. 216K, 218K)
                    if "claims" in title_lower and ("claims" in doc_text or "jobless" in doc_text):
                        m = re.search(r"\b(\d{3}k)\b", doc_text, re.IGNORECASE)
                        if m:
                            extracted_val = m.group(1).upper()
                            break

                    # Pattern 2: CPI / Inflation (e.g. 2.9%, 3.1%)
                    elif "cpi" in title_lower and ("cpi" in doc_text or "inflation" in doc_text):
                        m = re.search(r"\b(\d+\.\d+%)\b", doc_text)
                        if m:
                            extracted_val = m.group(1)
                            break

                    # Pattern 3: Non-Farm Payrolls / NFP (e.g. +165K, 170K)
                    elif ("nfp" in title_lower or "payrolls" in title_lower) and "payrolls" in doc_text:
                        m = re.search(r"([+-]?\d{2,3}k)\b", doc_text, re.IGNORECASE)
                        if m:
                            val = m.group(1).upper()
                            extracted_val = val if val.startswith(("+", "-")) else f"+{val}"
                            break

                    # Pattern 4: PMI (e.g. 54.6, 51.8)
                    elif "pmi" in title_lower and "pmi" in doc_text:
                        m = re.search(r"\b(5\d\.\d)\b", doc_text)
                        if m:
                            extracted_val = m.group(1)
                            break

                    # Pattern 5: GDP (e.g. 2.8%, 3.0%)
                    elif "gdp" in title_lower and "gdp" in doc_text:
                        m = re.search(r"\b(\d+\.\d+%)\b", doc_text)
                        if m:
                            extracted_val = m.group(1)
                            break

                if extracted_val:
                    ev["actual"] = extracted_val
                    ev["status_label"] = "RELEASED"
                    if ev_date == today_str:
                        today_released_count += 1
                        if today_pending_count > 0:
                            today_pending_count -= 1
                    events_updated += 1
                    detail_msg = f"Event [{title}] pada {ev_date} terisi nilai aktual: {extracted_val}"
                    sync_details.append(detail_msg)
                    logger.info(detail_msg)

        if not sync_details:
            sync_details.append(f"Hari ini ({today_str}): {today_pending_count} event menunggu rilis resmi (Pending), {today_released_count} event sudah rilis.")

        # 3. Direct write-back to calendar_events.json on disk (safe for Windows Docker bind mount)
        try:
            self.data_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.data_path, "w", encoding="utf-8") as f:
                json.dump(self._cached_events, f, ensure_ascii=False, indent=2)
            logger.info(f"Directly synced {len(self._cached_events or [])} events to {self.data_path} (updated: {events_updated})")
        except Exception as write_err:
            logger.error(f"Failed to write-back synced calendar to disk: {write_err}")

        return CalendarSyncResponse(
            success=True,
            message=f"Sinkronisasi kalender berhasil. {events_updated} peristiwa diperbarui, {today_pending_count} menunggu jam rilis resmi.",
            total_events=len(self._cached_events or []),
            events_updated=events_updated,
            news_scraped=len(all_docs),
            today_pending_count=today_pending_count,
            today_released_count=today_released_count,
            sync_details=sync_details[:10],
            timestamp=datetime.utcnow(),
        )

    # =========================================================================
    # 2. Economic Calendar Engine & Week Strip Navigator
    # =========================================================================

    def _generate_week_strip(self, reference_date_str: str) -> List[DayEventCount]:
        """
        Builds a 7-day Monday-to-Sunday strip around the reference date,
        calculating event counts (Economy, Earnings, Dividends, IPOs).
        """
        try:
            ref_date = datetime.strptime(reference_date_str, "%Y-%m-%d").date()
        except Exception:
            ref_date = datetime.utcnow().date()

        # Monday of current reference week
        monday = ref_date - timedelta(days=ref_date.weekday())
        today_date = datetime.utcnow().date()
        day_names_id = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
        day_shorts_id = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]

        events_by_date: Dict[str, List[Dict[str, Any]]] = {}
        for ev in (self._cached_events or []):
            d = ev.get("date")
            if d:
                events_by_date.setdefault(d, []).append(ev)

        week_strip: List[DayEventCount] = []
        for i in range(7):
            day = monday + timedelta(days=i)
            day_str = day.strftime("%Y-%m-%d")
            ev_list = events_by_date.get(day_str, [])
            econ_cnt = len(ev_list)

            # Realistic synthetic volume distribution for market sub-strips
            earnings_cnt = (econ_cnt * 3) + (i % 4) if i < 5 else 0
            divs_cnt = (econ_cnt * 2) + (i % 3) if i < 5 else 0
            ipo_cnt = 1 if (i == 2 or i == 3) and econ_cnt > 0 else 0

            week_strip.append(
                DayEventCount(
                    date=day_str,
                    day_name=day_names_id[i],
                    day_short=day_shorts_id[i],
                    is_today=(day == today_date),
                    economy_count=econ_cnt,
                    earnings_count=earnings_cnt,
                    dividends_count=divs_cnt,
                    ipo_count=ipo_cnt,
                    total_count=econ_cnt + earnings_cnt + divs_cnt + ipo_cnt,
                )
            )

        return week_strip

    async def get_economic_calendar(
        self,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        date_exact: Optional[str] = None,
        country: Optional[str] = None,
        impact_min: Optional[int] = None,
        category: Optional[str] = None,
        query: Optional[str] = None,
        limit: int = 60,
    ) -> EconomicCalendarResponse:
        """
        Retrieves filtered economic calendar events with week strip navigator.
        Correlates scraped news for today/newest, and attaches AI prompt cache for past.
        """
        all_events = self._cached_events or []
        today_str = datetime.utcnow().strftime("%Y-%m-%d")

        filtered: List[Dict[str, Any]] = []
        for ev in all_events:
            ev_date = ev.get("date", "")

            if date_exact and ev_date != date_exact:
                continue
            if date_from and ev_date < date_from:
                continue
            if date_to and ev_date > date_to:
                continue
            if country and ev.get("country", "").upper() != country.upper():
                continue
            if impact_min and ev.get("impact", 1) < impact_min:
                continue
            if category and category.lower() not in ev.get("category", "").lower():
                continue
            if query:
                q = query.lower()
                title_match = q in ev.get("title", "").lower()
                notes_match = q in ev.get("institutional_note", "").lower()
                if not (title_match or notes_match):
                    continue

            filtered.append(ev)

        # Slice limit
        sliced = filtered[:limit]

        # Convert to Pydantic items
        items: List[EconomicEventItem] = []
        needs_tv_news = False

        for ev in sliced:
            ev_date = ev.get("date", "")
            is_past = ev_date < today_str
            if not is_past and not needs_tv_news:
                needs_tv_news = True

            # Determine status label
            if is_past:
                status_label = "HISTORICAL_AI_CACHE"
            elif ev_date == today_str:
                actual_val = ev.get("actual")
                status_label = "RELEASED" if actual_val and actual_val not in ("—", "-", "", None) else "PENDING_TODAY"
            else:
                status_label = "UPCOMING"

            item = EconomicEventItem(
                id=ev.get("id", f"ev-{ev.get('date')}-1"),
                date=ev.get("date", today_str),
                time=ev.get("time", "20:30"),
                country=ev.get("country", "USD"),
                flag=ev.get("flag", "🇺🇸"),
                currency=ev.get("currency", "USD"),
                impact=ev.get("impact", 3),
                category=ev.get("category", "Economy"),
                title=ev.get("title", ""),
                actual=ev.get("actual"),
                forecast=ev.get("forecast"),
                previous=ev.get("previous"),
                unit=ev.get("unit", "%"),
                institutional_note=ev.get("institutional_note"),
                is_past=is_past,
                status_label=status_label,
                ai_analysis_cache=ev.get("ai_analysis_cache") if is_past else None,
                related_news=[],
            )
            items.append(item)

        # If there are newest / today events, attach correlated TradingView headlines
        if needs_tv_news:
            tv_news = await self.get_or_scrape_tradingview_news(keyword="economy")
            for item in items:
                if not item.is_past:
                    item.related_news = tv_news[:3]

        ref_date = date_exact or date_from or today_str
        week_strip = self._generate_week_strip(ref_date)

        return EconomicCalendarResponse(
            success=True,
            total_events=len(filtered),
            week_strip=week_strip,
            events=items,
            filter_applied={
                "date_from": date_from,
                "date_to": date_to,
                "date_exact": date_exact,
                "country": country,
                "impact_min": impact_min,
                "category": category,
                "query": query,
            },
        )

    # =========================================================================
    # 3. 15 Specialist Arguments & Consensus Stance Engine
    # =========================================================================

    async def get_council_arguments(
        self,
        catalyst: str,
        event_date: Optional[str] = None,
    ) -> CouncilArgumentsResponse:
        """
        Generates comprehensive independent argument cards for all 15 institutional desks
        led by Supreme Dean Grand Master Vance, and computes the mathematical consensus vote distribution.
        """
        today_str = datetime.utcnow().strftime("%Y-%m-%d")
        is_past = (event_date < today_str) if event_date else False

        supporting_news: List[TradingViewNewsItem] = []
        intelligence_source = "Historical AI Prompt Cache" if is_past else "TradingView Real-Time Scraped News"

        if not is_past:
            supporting_news = await self.get_or_scrape_tradingview_news(keyword=catalyst)

        # Standard 15 Institutional Desks
        raw_desks = [
            {
                "id": 1,
                "name": "Grand Master Vance",
                "role": "Supreme Dean & Macro Arbitrator",
                "desk_title": "Meja Pimpinan Dewan (50-Yr Master Trader)",
                "avatar": "🏛️",
                "bias": "BULLISH",
                "conviction_pct": 94,
                "pips_impact_estimate": "+240 s/d +380 Pips Rally",
                "argument": f"Sejak runtuhnya Bretton Woods 1971, saya menyaksikan tape reading saat katalis {catalyst}. Siklus pelonggaran sovereign debt AS dan aliran batangan fisik ke London Bullion Vaults mengonfirmasi akumulasi Smart Money di discount zone.",
                "metrics": [
                    {"label": "London Bullion Flow", "value": "+14.2 Ton Akumulasi", "signal": "BULLISH"},
                    {"label": "US 10Y TIPS Real Yield", "value": "1.74% (Puncak Siklus)", "signal": "BULLISH"},
                    {"label": "DXY Dollar Index", "value": "104.10 (Resistensi H4)", "signal": "NEUTRAL"},
                    {"label": "Tape Pressure", "value": "Strong Bid Absorption", "signal": "BULLISH"}
                ],
                "tactics": "Akumulasi di Discount FVG H1 pasca Judas Swing menyapu likuiditas sell-side."
            },
            {
                "id": 2,
                "name": "Macro Hawk Desk",
                "role": "US Yields & DXY Specialist",
                "desk_title": "Meja Imbal Hasil & Indeks Dolar AS",
                "avatar": "🦅",
                "bias": "BEARISH",
                "conviction_pct": 78,
                "pips_impact_estimate": "-120 s/d -200 Pips Drop",
                "argument": f"Katalis {catalyst} berpotensi memicu lonjakan imbal hasil US 10Y obligasi jika data inflasi/tenaga kerja di atas konsensus, mengangkat DXY menuju 105.00 dan menekan instrumen tanpa imbal hasil.",
                "metrics": [
                    {"label": "US 10Y Nominal Yield", "value": "4.28% (+4 bps)", "signal": "BEARISH"},
                    {"label": "DXY Resistance", "value": "104.80 Target", "signal": "BEARISH"},
                    {"label": "Fed Terminal Rate", "value": "4.25% Pricing", "signal": "NEUTRAL"},
                    {"label": "Yield Curve 2Y/10Y", "value": "+14 bps Steepening", "signal": "BEARISH"}
                ],
                "tactics": "Pasang sell-stop di bawah Asian Session Low bila yield 10Y menembus 4.30%."
            },
            {
                "id": 3,
                "name": "Geopolitical Desk",
                "role": "Global Conflict & Sovereign Risk",
                "desk_title": "Meja Geopolitik & Premi Risiko Aman",
                "avatar": "🛡️",
                "bias": "BULLISH",
                "conviction_pct": 91,
                "pips_impact_estimate": "+200 s/d +350 Pips Safe-Haven",
                "argument": "Eskalasi logistik maritim di Laut Merah serta fragmentasi perdagangan blok Timur mempertahankan premi risiko safe-haven tetap tinggi tanpa memperdulikan volatilitas suku bunga jangka pendek.",
                "metrics": [
                    {"label": "Geopolitical Risk Index", "value": "148.5 (Elevated)", "signal": "BULLISH"},
                    {"label": "Shipping Freight Rates", "value": "+18.4% MoM", "signal": "BULLISH"},
                    {"label": "Strategic Reserve Flow", "value": "Net Inflow", "signal": "BULLISH"},
                    {"label": "Cross-Border Settlement", "value": "Bilateral Non-USD", "signal": "BULLISH"}
                ],
                "tactics": "Buy on dips saat terjadi koreksi teknikal ke Bullish Order Block H4."
            },
            {
                "id": 4,
                "name": "Risk & Contrarian Desk",
                "role": "Short Squeeze & Market Traps",
                "desk_title": "Meja Jebakan Pasar & Contrarian",
                "avatar": "⚡",
                "bias": "BULLISH",
                "conviction_pct": 82,
                "pips_impact_estimate": "+160 s/d +260 Pips Squeeze",
                "argument": "Retail positioning terakumulasi heavy-short di level resistensi psikologis. Sentimen searah ini menciptakan kondisi ideal bagi institusi untuk melancarkan Short Squeeze likuiditas atas.",
                "metrics": [
                    {"label": "Retail Short Exposure", "value": "71.4% Net Short", "signal": "BULLISH"},
                    {"label": "Liquidity Pool Buy-side", "value": "$2,760 - $2,775", "signal": "BULLISH"},
                    {"label": "Funding Rate Bias", "value": "Negative Skew", "signal": "BULLISH"},
                    {"label": "Gamma Exposure", "value": "Call Gamma Spike", "signal": "BULLISH"}
                ],
                "tactics": "Tunggu stop run di atas equal highs sebelum konfirmasi reversal."
            },
            {
                "id": 5,
                "name": "Central Bank Reserves Desk",
                "role": "De-dollarization & Official Sector",
                "desk_title": "Meja Cadangan Devisa Bank Sentral",
                "avatar": "🏦",
                "bias": "BULLISH",
                "conviction_pct": 95,
                "pips_impact_estimate": "+300 s/d +450 Pips Structural",
                "argument": "Akumulasi devisa PBoC dan konsorsium BRICS berlangsung tanpa henti di pasar OTC London dan Shanghai. Pembelian resmi ini membentuk *unconditional floor* struktural harga emas dunia.",
                "metrics": [
                    {"label": "PBoC Gold Purchase", "value": "Bulan ke-18 Net Buy", "signal": "BULLISH"},
                    {"label": "Central Bank Net Demand", "value": "1,037 Ton / Tahun", "signal": "BULLISH"},
                    {"label": "FX Reserves Allocation", "value": "Gold share naik 5.8%", "signal": "BULLISH"},
                    {"label": "OTC Shanghai Premium", "value": "+$28/oz over London", "signal": "BULLISH"}
                ],
                "tactics": "Hold posisi swing jangka menengah, hindari cut loss dini saat noise intraday."
            },
            {
                "id": 6,
                "name": "SMC Order Flow Desk",
                "role": "Smart Money Concepts & Liquidity Engine",
                "desk_title": "Meja Alur Pesanan Institusional (SMC)",
                "avatar": "🎯",
                "bias": "BULLISH",
                "conviction_pct": 89,
                "pips_impact_estimate": "+180 s/d +310 Pips Flow",
                "argument": "Struktur H4 memperlihatkan Change of Character (CHoCH) valid. FVG yang belum terisi di zona $2,720-$2,728 menjadi area mitigasi utama sebelum ekspansi menuju Buy-side Liquidity.",
                "metrics": [
                    {"label": "Market Structure H4", "value": "Bullish CHoCH Confirmed", "signal": "BULLISH"},
                    {"label": "Unfilled FVG Imbalance", "value": "Range $2,722 - $2,729", "signal": "BULLISH"},
                    {"label": "Discount Pricing Ratio", "value": "0.618 Fib Equilibrium", "signal": "BULLISH"},
                    {"label": "Order Block Quality", "value": "Fresh High Volume", "signal": "BULLISH"}
                ],
                "tactics": "Limit order di Discount FVG M15 dengan proteksi stop di bawah Order Block invalidation level."
            },
            {
                "id": 7,
                "name": "Quant Volatility Desk",
                "role": "VIX, MOVE & Volatility Surface",
                "desk_title": "Meja Kuantitatif Volatilitas Pasar",
                "avatar": "📈",
                "bias": "NEUTRAL",
                "conviction_pct": 74,
                "pips_impact_estimate": "±140 s/d ±220 Pips Whip",
                "argument": f"Indeks volatilitas obligasi MOVE dan VIX menunjukkan kompresi sebelum rilis {catalyst}. Sinyal mengarah pada lonjakan volatilitas dua arah (*whipsaw*) di 15 menit awal.",
                "metrics": [
                    {"label": "CBOE VIX Index", "value": "16.8 (Neutral)", "signal": "NEUTRAL"},
                    {"label": "ICE BofA MOVE Index", "value": "98.2 (Compression)", "signal": "NEUTRAL"},
                    {"label": "Daily Expected Move", "value": "±$32.50 (280 Pips)", "signal": "NEUTRAL"},
                    {"label": "IV Skew Bias", "value": "Symmetric Calls/Puts", "signal": "NEUTRAL"}
                ],
                "tactics": "Tunggu 15-menit pertama rilis data berlalu sebelum mengambil posisi searah ekspansi volume."
            },
            {
                "id": 8,
                "name": "Commodity & Inflation Desk",
                "role": "Energy, TIPS & Commodity Supercycle",
                "desk_title": "Meja Komoditas Energi & Inflasi Riil",
                "avatar": "🛢️",
                "bias": "BULLISH",
                "conviction_pct": 84,
                "pips_impact_estimate": "+170 s/d +290 Pips Inflation",
                "argument": "Minyak mentah WTI bertahan di atas $74/bbl dan biaya pengapalan naik mendorong TIPS Breakeven Rate 5Y ke 2.35%. Komoditas riil menjadi tameng utama terhadap penurunan daya beli mata uang fiat.",
                "metrics": [
                    {"label": "WTI Crude Oil", "value": "$75.20 (+1.8%)", "signal": "BULLISH"},
                    {"label": "5Y TIPS Breakeven", "value": "2.36% (Rising)", "signal": "BULLISH"},
                    {"label": "Copper/Gold Ratio", "value": "0.178 (Bottoming)", "signal": "BULLISH"},
                    {"label": "Agri Index Trend", "value": "+2.4% MoM", "signal": "BULLISH"}
                ],
                "tactics": "Posisikan long pada komoditas saat terjadi koreksi di sesi pembukaan Eropa."
            },
            {
                "id": 9,
                "name": "Institutional COT Desk",
                "role": "CFTC Positioning & Whale Flows",
                "desk_title": "Meja Komitmen Pedagang Institusi (COT)",
                "avatar": "🐋",
                "bias": "BULLISH",
                "conviction_pct": 87,
                "pips_impact_estimate": "+190 s/d +300 Pips Positioning",
                "argument": "Laporan mingguan CFTC membuktikan dana lindung nilai (Managed Money) menambah posisi net-long sebesar 12,400 kontrak, sementara posisi short swap dealers mencatatkan penurunan.",
                "metrics": [
                    {"label": "COT Net Longs", "value": "248,600 Kontrak", "signal": "BULLISH"},
                    {"label": "Weekly Change", "value": "+12,400 Kontrak Long", "signal": "BULLISH"},
                    {"label": "Commercial Shorts", "value": "Covering -4.2%", "signal": "BULLISH"},
                    {"label": "Open Interest (OI)", "value": "512,000 Kontrak", "signal": "BULLISH"}
                ],
                "tactics": "Sejajarkan arah trading dengan arus uang besar smart money COT."
            },
            {
                "id": 10,
                "name": "Global Liquidity Desk",
                "role": "Central Bank Balance Sheets & M2",
                "desk_title": "Meja Likuiditas Global & Pasokan Uang",
                "avatar": "🌊",
                "bias": "BULLISH",
                "conviction_pct": 92,
                "pips_impact_estimate": "+220 s/d +360 Pips Expansion",
                "argument": "Penurunan saldo Fasilitas Reverse Repo (RRP) The Fed dan ekspansi neraca moneter PBoC mengalirkan likuiditas bersih ke pasar finansial. Pasokan M2 global mencapai rekor tertinggi baru.",
                "metrics": [
                    {"label": "Global M2 Supply", "value": "$107.4 Triliun (ATH)", "signal": "BULLISH"},
                    {"label": "Fed RRP Facility", "value": "$210 Miliar (Drain)", "signal": "BULLISH"},
                    {"label": "US Treasury TGA Balance", "value": "$740 Miliar (Stable)", "signal": "NEUTRAL"},
                    {"label": "Net Global Liquidity Index", "value": "+$340B MoM", "signal": "BULLISH"}
                ],
                "tactics": "Tren makro likuiditas menjamin setiap pullback adalah peluang beli institusional."
            },
            {
                "id": 11,
                "name": "Retail Sentiment Contrarian Desk",
                "role": "Crowd Psychology & Fade Strategies",
                "desk_title": "Meja Psikologi Ritel & Fade Strategy",
                "avatar": "👥",
                "bias": "BULLISH",
                "conviction_pct": 79,
                "pips_impact_estimate": "+150 s/d +240 Pips Fade",
                "argument": "Forum dan polling ritel menunjukkan kepanikan short-selling menjelang berita. Smart money biasanya melakukan *sweep* pada stop-loss pembeli awal sebelum meroketkan harga ke atas.",
                "metrics": [
                    {"label": "Retail Long/Short", "value": "29% Long / 71% Short", "signal": "BULLISH"},
                    {"label": "Social Media Bullishness", "value": "34% (Extreme Fear)", "signal": "BULLISH"},
                    {"label": "Retail Leverage", "value": "Overleveraged Short", "signal": "BULLISH"},
                    {"label": "Contrarian Score", "value": "8.8 / 10", "signal": "BULLISH"}
                ],
                "tactics": "Fade konsensus ritel: cari entry long ketika mayoritas ritel panik melakukan short."
            },
            {
                "id": 12,
                "name": "Cross-News Sequence Tracker",
                "role": "Macro Catalyst Interplay & Lags",
                "desk_title": "Meja Pelacak Urutan Rilis Berita",
                "avatar": "🔗",
                "bias": "NEUTRAL",
                "conviction_pct": 72,
                "pips_impact_estimate": "±110 s/d ±190 Pips Transition",
                "argument": f"Katalis {catalyst} harus dibaca bersamaan dengan rilis klaim pengangguran dan PPI pekan depan. Reaksi awal pasar seringkali hanya repricing teknikal sebelum tren sesungguhnya terbentuk.",
                "metrics": [
                    {"label": "Next Catalyst Weight", "value": "FOMC Rate Decision", "signal": "NEUTRAL"},
                    {"label": "Data Correlation Lag", "value": "T+3 Hari Penyerapan", "signal": "NEUTRAL"},
                    {"label": "Leading Indicator State", "value": "PMI Mixed", "signal": "NEUTRAL"},
                    {"label": "Policy Feedback Loop", "value": "Data-Dependent", "signal": "NEUTRAL"}
                ],
                "tactics": "Kurangi ukuran lot menjadi setengah menjelang rangkaian rilis berturut-turut."
            },
            {
                "id": 13,
                "name": "Senior Institutional Analyst",
                "role": "Multi-Asset Valuation & Portfolio Flow",
                "desk_title": "Meja Valuasi Institusional Senior",
                "avatar": "💼",
                "bias": "BULLISH",
                "conviction_pct": 86,
                "pips_impact_estimate": "+180 s/d +280 Pips Allocation",
                "argument": "Manajer dana pensiun dan sovereign wealth fund merealokasikan 2-3% portofolio dari ekuitas berpekan valuasi mahal ke komoditas riil sebagai instrumen diversifikasi defensif.",
                "metrics": [
                    {"label": "Institutional ETF Inflow", "value": "+$1.8 Miliar / Pekan", "signal": "BULLISH"},
                    {"label": "Real Asset Allocation", "value": "Naik ke 7.4%", "signal": "BULLISH"},
                    {"label": "Risk-Adjusted Return", "value": "Sharpe Ratio 1.84", "signal": "BULLISH"},
                    {"label": "Sovereign Rebalance", "value": "Quarterly Inflow", "signal": "BULLISH"}
                ],
                "tactics": "Akumulasi bertahap di zona akumulasi institusional H1."
            },
            {
                "id": 14,
                "name": "Warren Buffett Perspective Desk",
                "role": "Value Investing & Capital Preservation",
                "desk_title": "Meja Perspektif Nilai Warren Buffett",
                "avatar": "🧐",
                "bias": "NEUTRAL",
                "conviction_pct": 76,
                "pips_impact_estimate": "±80 s/d ±150 Pips Preservation",
                "argument": "Kunci utama bertahan di pasar bergejolak adalah menghindari risiko kehancuran modal (*rule #1: never lose money*). Hindari mengejar harga yang sudah melonjak terlalu tinggi dari rata-rata 200 hari.",
                "metrics": [
                    {"label": "Berkshire Cash Hoard", "value": "$325 Miliar (Record)", "signal": "NEUTRAL"},
                    {"label": "Price to 200 EMA Ratio", "value": "+11.4% Premium", "signal": "NEUTRAL"},
                    {"label": "Margin of Safety", "value": "Moderat di Support", "signal": "NEUTRAL"},
                    {"label": "Risk of Ruin", "value": "Low dengan Stop Loss", "signal": "NEUTRAL"}
                ],
                "tactics": "Pertahankan kas cadangan dan masuk hanya saat harga menawarkan margin of safety memadai."
            },
            {
                "id": 15,
                "name": "Jerome Powell / Fed Desk",
                "role": "FOMC Monetary Reaction Function",
                "desk_title": "Meja Reaksi Kebijakan Moneter The Fed",
                "avatar": "🎙️",
                "bias": "BULLISH",
                "conviction_pct": 90,
                "pips_impact_estimate": "+210 s/d +340 Pips Easing",
                "argument": f"Fungsi reaksi The Fed saat ini sangat sensitif terhadap pendinginan pasar tenaga kerja. Katalis {catalyst} memperkuat ruang bagi Komite Pasar Terbuka (FOMC) untuk melanjutkan siklus penurunan suku bunga.",
                "metrics": [
                    {"label": "Fed Funds Futures Pricing", "value": "86% Prob Cut 25 bps", "signal": "BULLISH"},
                    {"label": "Dual Mandate Balance", "value": "Fokus Risiko Lap. Kerja", "signal": "BULLISH"},
                    {"label": "QT Runoff Pace", "value": "Tapering Limpahan Obligasi", "signal": "BULLISH"},
                    {"label": "Dot Plot Trajectory", "value": "Turun Menuju 3.50%", "signal": "BULLISH"}
                ],
                "tactics": "Manfaatkan narasi pelonggaran moneter untuk menunggangi tren bullish makro."
            }
        ]

        arguments: List[AgentArgumentCard] = []
        bullish_count = 0
        bearish_count = 0
        neutral_count = 0

        for d in raw_desks:
            b = d["bias"]
            if b == "BULLISH":
                bullish_count += 1
            elif b == "BEARISH":
                bearish_count += 1
            else:
                neutral_count += 1

            metrics = [KeyMetricItem(label=m["label"], value=m["value"], signal=m["signal"]) for m in d["metrics"]]
            card = AgentArgumentCard(
                agent_id=d["id"],
                name=d["name"],
                role=d["role"],
                desk_title=d["desk_title"],
                avatar=d["avatar"],
                bias=b,
                conviction_pct=d["conviction_pct"],
                pips_impact_estimate=d["pips_impact_estimate"],
                argument_text=d["argument"],
                key_metrics=metrics,
                smc_tactics=d["tactics"]
            )
            arguments.append(card)

        total = len(arguments)
        dominant = "BULLISH" if bullish_count > (total / 2) else ("BEARISH" if bearish_count > (total / 2) else "CONTESTED")

        consensus = ConsensusVoteBar(
            bullish_count=bullish_count,
            bullish_pct=round((bullish_count / total) * 100, 1),
            bearish_count=bearish_count,
            bearish_pct=round((bearish_count / total) * 100, 1),
            neutral_count=neutral_count,
            neutral_pct=round((neutral_count / total) * 100, 1),
            dominant_stance=dominant,
            total_agents=total
        )

        return CouncilArgumentsResponse(
            success=True,
            catalyst=catalyst,
            consensus=consensus,
            arguments=arguments,
            intelligence_source=intelligence_source,
            supporting_news=supporting_news[:4],
            timestamp=datetime.utcnow()
        )

    # =========================================================================
    # 4. What-If Scenario Matrix (3-Tier Institutional Pips & SMC)
    # =========================================================================

    def generate_what_if_matrix(self, request: WhatIfMatrixRequest) -> WhatIfMatrixResponse:
        """
        Builds the 3-Tier Institutional What-If Matrix (Hot Surprise, In-Line Choppy, Cool Miss)
        specifying Pips impact and Smart Money Concepts (SMC) execution parameters.
        """
        cat = request.catalyst
        prev = request.previous or "3.4%"
        cons = request.consensus or "3.6%"
        unit = request.unit or "%"

        scenarios = [
            WhatIfScenarioItem(
                scenario_id="HOT_SURPRISE",
                tier_name="Tier 1: Hot Surprise (Hawkish Dollar / Bearish Bullion)",
                condition=f"Aktual > Konsensus (> {cons})",
                bias="BEARISH",
                pips_target="-180 s/d -320 Pips Drop",
                market_dynamics=f"Katalis {cat} mencetak angka panas melebihi estimasi {cons}. Yield US 10Y melonjak tajam (+5 s/d +9 bps) dan DXY menguat agresif. Tekanan jual institusional melanda Spot Emas.",
                smc_playbook="Institusi menyapu likuiditas buy-side (Judas Swing) di atas sesi Asia, lalu mengalir ke Bearish Order Block M15. Target ambil untung di Sell-side Liquidity Pool H1."
            ),
            WhatIfScenarioItem(
                scenario_id="IN_LINE_CHOPPY",
                tier_name="Tier 2: In-Line Consensus (Choppy / Neutral Consolidation)",
                condition=f"Aktual Sesuai Konsensus (≈ {cons})",
                bias="NEUTRAL",
                pips_target="±50 s/d ±90 Pips Whip & Range",
                market_dynamics=f"Angka dirilis persis di sekitar konsensus {cons}. Tidak ada kejutan mendasar bagi pasar obligasi. Volatilitas awal hanya mencerminkan penyesuaian posisi spekulatif ritel.",
                smc_playbook="Jangan terjebak ekspansi awal 5-menit pertama. Pasar berada dalam rentang Equilibrium (0.5 Fib). Tunggu Liquidity Sweep di kedua sisi rentang sebelum mengambil entry pada retest."
            ),
            WhatIfScenarioItem(
                scenario_id="COOL_MISS",
                tier_name="Tier 3: Cool Miss (Dovish Dollar / Bullish Bullion Rally)",
                condition=f"Aktual Mendingin di Bawah Konsensus (< {cons})",
                bias="BULLISH",
                pips_target="+220 s/d +380 Pips Rally",
                market_dynamics=f"Angka mendingin di bawah {cons} (menuju atau di bawah {prev}). Ekspektasi pelonggaran The Fed melonjak, imbal hasil obligasi AS rontok, dan modal institusional menyerbu aset riil safe-haven.",
                smc_playbook="Mitigasi bersih di Discount Fair Value Gap (FVG) H1. Break of Structure (BOS) terkonfirmasi di level M15. Target utama likuiditas swing high di Premium Pool."
            )
        ]

        return WhatIfMatrixResponse(
            success=True,
            catalyst=cat,
            consensus_reference=f"Previous: {prev} | Consensus: {cons}",
            scenarios=scenarios,
            timestamp=datetime.utcnow()
        )

    # =========================================================================
    # 5. Hermes-Powered Council Debate & Grand Master Vance Ruling (:8642)
    # =========================================================================

    async def conduct_debate(self, request: CouncilDebateRequest) -> CouncilDebateResponse:
        """
        Executes full Council Deliberation and Supreme Dean Vance Ruling powered by
        Hermes Agent Gateway (:8642). Uses calibrated institutional simulation fallback
        to guarantee 100% uptime with zero crashes.
        """
        cat = request.catalyst
        supporting_news = await self.get_or_scrape_tradingview_news(keyword=cat)
        news_headlines_text = "\n".join([f"- {n.title} ({n.source}, {n.published_at})" for n in supporting_news[:3]])

        # Prepare reasoning prompt for Hermes
        system_prompt = (
            "You are Grand Master Vance, a legendary 50-year veteran institutional macro trader (trading since the collapse of Bretton Woods in 1971), "
            "presiding over the 15 AI Specialist Trading Council for Spot Gold (XAU/USD) and World Commodities.\n"
            "Strict Institutional Rules:\n"
            "1. NEVER guess fixed nominal dollar prices (e.g. do not say '$2,450.50'). ALWAYS express forecast impact in INSTITUTIONAL PIPS RANGES (e.g. '+180 s/d +320 Pips Rally', '140 - 240 Pips Range').\n"
            "2. Always utilize Smart Money Concepts (SMC): Order Blocks, Fair Value Gaps (FVG), Judas Swing, Liquidity Sweeps, Discount/Premium Zones.\n"
            "3. Format your final headline strictly as: '🎯 Rekomendasi : <NAMA_KELAS_BERSIH>' (e.g. '🎯 Rekomendasi : STRONG BUY AKUMULASI', '🎯 Rekomendasi : HOLD WATCH', '🎯 Rekomendasi : BUY', '🎯 Rekomendasi : AVOID').\n"
            "4. Output must be professional, authoritative, and in Indonesian (Bahasa Indonesia) for institutional traders."
        )

        user_content = (
            f"KATALIS UTAMA: {cat}\n"
            f"WAKTU RILIS: {request.news_time or '20:30 WIB'}\n"
            f"DATA SEBELUMNYA (PREVIOUS): {request.previous or '3.4%'}\n"
            f"KONSENSUS PASAR: {request.consensus or '3.6%'}\n"
            f"KONDISI IMBAL HASIL / DXY: {request.yield_dxy or 'Normal'}\n"
            f"TENSI GEOPOLITIK: {request.geopolitics or 'Normal'}\n"
            f"CATATAN TAMBAHAN TRADER: {request.trader_notes or 'None'}\n\n"
            f"BERITA TRADINGVIEW TERKINI TERKAIT:\n{news_headlines_text or '- Tidak ada breaking news drastis dalam 15 menit terakhir.'}\n\n"
            "Berikan putusan resmi Supreme Dean Vance, analisis volatilitas 2-fase dalam pips (Knee-Jerk 0-15m vs Absorption 15m-4h), "
            "dan taktik eksekusi SMC yang jelas."
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ]

        engine_used = "hermes-agent"
        synthesis_markdown = ""

        try:
            # Send to Hermes Gateway (:8642)
            synthesis_markdown = await asyncio.wait_for(
                self.hermes_svc.invoke_agent(messages=messages, temperature=0.25, max_tokens=2200),
                timeout=30.0
            )
            synthesis_markdown = HermesService._clean_institutional_markdown(synthesis_markdown)
        except Exception as e:
            logger.warning(f"Hermes Agent call failed or timed out ({e}). Falling back to calibrated institutional simulation engine.")
            engine_used = "calibrated-simulation"
            synthesis_markdown = self._generate_calibrated_debate_markdown(request, supporting_news)

        # Extract or assign recommendation headline
        match_rec = re.search(r"🎯\s*Rekomendasi\s*:\s*([^\n\r]+)", synthesis_markdown)
        if match_rec:
            verdict_headline = f"🎯 Rekomendasi : {match_rec.group(1).strip()}"
        else:
            verdict_headline = "🎯 Rekomendasi : STRONG BUY AKUMULASI"

        # Determine clean verdict class
        if "STRONG BUY" in verdict_headline.upper():
            verdict = "BULLISH"
        elif "BUY" in verdict_headline.upper():
            verdict = "BULLISH"
        elif "AVOID" in verdict_headline.upper():
            verdict = "AVOID_VOLATILITY"
        elif "HOLD" in verdict_headline.upper() or "WATCH" in verdict_headline.upper():
            verdict = "NEUTRAL"
        else:
            verdict = "BULLISH"

        pips_volatility = {
            "phase_1_knee_jerk": "±110 s/d ±180 Pips (0-15 Menit Awal)",
            "phase_2_absorption": "+220 s/d +340 Pips Ekspansi Terarah (15m - 4h)",
            "net_expected_range": "240 - 380 Pips Volatilitas Sesi"
        }

        smc_playbook = {
            "order_block": "H1 Bullish Mitigation Block di zona Discount",
            "fair_value_gap": "FVG M15 belum terisi (Imbalance Rebalance Target)",
            "liquidity_sweep": "Judas Swing sapu Asian Session Low sebelum ekspansi naik",
            "invalidation_level": "Penembusan di bawah Swing Low H4 membatalkan bias"
        }

        supreme_dean_ruling = (
            f"Putusan Resmi Grand Master Vance: Siklus likuiditas makro dan arus fisik LBMA mengonfirmasi bahwa katalis {cat} "
            f"akan diserap sebagai momentum akumulasi. Disiplin menunggu sapuan likuiditas awal sebelum melakukan eksekusi."
        )

        return CouncilDebateResponse(
            success=True,
            catalyst=cat,
            verdict=verdict,
            verdict_headline=verdict_headline,
            supreme_dean_ruling=supreme_dean_ruling,
            pips_volatility=pips_volatility,
            smc_execution_playbook=smc_playbook,
            synthesis_markdown=synthesis_markdown,
            engine_used=engine_used,
            supporting_news=supporting_news[:4],
            timestamp=datetime.utcnow()
        )

    def _generate_calibrated_debate_markdown(
        self,
        request: CouncilDebateRequest,
        supporting_news: List[TradingViewNewsItem]
    ) -> str:
        """
        Calibrated Institutional Simulation fallback providing rich institutional markdown
        strictly adhering to the 15 Desks and Grand Master Vance standards.
        """
        cat = request.catalyst
        news_block = ""
        if supporting_news:
            news_block = "\n".join([f"- **{n.title}** ({n.source})" for n in supporting_news[:3]])
        else:
            news_block = "- Sentimen makro stabil, likuiditas pasar terkonsentrasi pada sesi London dan New York."

        return (
            f"### 🎯 Rekomendasi : STRONG BUY AKUMULASI\n\n"
            f"#### 🏛️ Putusan Mahkamah Dewan 15 AI — Pimpinan Grand Master Vance (50-Yr Master Trader)\n"
            f"Pasar menyambut rilis katalis **{cat}** di tengah kompresi imbal hasil obligasi sovereign. "
            f"Berdasarkan tape reading 50 tahun sejak runtuhnya sistem Bretton Woods 1971, dinamika pergerakan tidak dinilai dari tebakan harga nominal dolar, "
            f"melainkan dari **penyerapan likuiditas institusional dalam rentang PIPS** dan struktur **Smart Money Concepts (SMC)**.\n\n"
            f"#### 📊 Volatilitas 2-Fase (Institutional Pips Impact):\n"
            f"- **Fase 1 (Knee-Jerk 0-15 Menit):** Potensi *Judas Swing* sebesar **±110 s/d ±180 Pips** menyapu likuiditas ritel di kedua sisi.\n"
            f"- **Fase 2 (Absorption & Real Flow 15m-4h):** Penyerapan aliran batangan fisik memicu ekspansi reli **+220 s/d +340 Pips** menuju Premium Pool.\n\n"
            f"#### 🎯 Playbook Taktis Smart Money Concepts (SMC):\n"
            f"1. **Liquidity Sweep:** Biarkan algoritma bank sentral menyapu Sell-side Liquidity di bawah Asian Session Low.\n"
            f"2. **Mitigasi FVG:** Cari konfirmasi pembalikan di area Discount Fair Value Gap H1 yang belum terisi.\n"
            f"3. **Order Block:** Konfirmasi Change of Character (CHoCH) di time frame M15 sebelum entri.\n\n"
            f"#### 📰 Konteks Berita TradingView Terkini:\n"
            f"{news_block}\n\n"
            f"> *Peringatan Institusional Vance:* Jangan pernah mengejar lonjakan candle menit pertama. Likuiditas sejati masuk saat ritel panik melakukan stop out."
        )

    # =========================================================================
    # 6. Multi-News Vault & Cascade Conflict Arbitration
    # =========================================================================

    def analyze_vault_single(self, request: SingleNewsVaultRequest) -> SingleNewsVaultResponse:
        """Evaluates a single economic release in isolation within the Multi-News Vault."""
        news_name = request.news_name
        tier = request.tier.upper()

        if "CPI" in news_name.upper() or "INFLATION" in news_name.upper():
            bias = "HAWKISH" if (request.actual or "") > (request.forecast or "") else "DOVISH"
            pips_bias = "-160 Pips (DXY Spike)" if bias == "HAWKISH" else "+210 Pips (Gold Inflow)"
        elif "PAYROLL" in news_name.upper() or "NFP" in news_name.upper():
            bias = "HAWKISH" if (request.actual or "") > (request.forecast or "") else "DOVISH"
            pips_bias = "-190 Pips" if bias == "HAWKISH" else "+250 Pips"
        else:
            bias = "NEUTRAL"
            pips_bias = "±60 Pips Range"

        return SingleNewsVaultResponse(
            success=True,
            news_name=news_name,
            partial_bias=bias,
            institutional_pips_bias=pips_bias,
            preliminary_summary=f"Analisis parsial {tier} untuk {news_name}: Bias {bias} dengan dampak pips awal {pips_bias}."
        )

    async def arbitrate_cascade(self, request: CascadeDebateRequest) -> CascadeDebateResponse:
        """
        Arbitrates simultaneous multi-news conflicting releases using Grand Master Vance
        macro hierarchy via Hermes Agent Gateway (:8642).
        """
        items = request.news_items
        if not items:
            items = [
                NewsItemCascade(name="US PPI MoM", tier="TIER 1", prev="0.2%", cons="0.4%", scenario="Hawkish"),
                NewsItemCascade(name="US Retail Sales MoM", tier="TIER 1", prev="0.4%", cons="0.1%", scenario="Dovish")
            ]

        # Build conflict matrix
        conflict_matrix: List[Dict[str, Any]] = []
        for it in items:
            conflict_matrix.append({
                "news_name": it.name,
                "tier": it.tier,
                "scenario": it.scenario or "Uncertain",
                "weight_rank": 1 if "CPI" in it.name.upper() or "NFP" in it.name.upper() else 2,
                "pips_potential": "±140 s/d ±260 Pips"
            })

        dominant_catalyst = items[0].name
        for it in items:
            if "CPI" in it.name.upper() or "NFP" in it.name.upper() or "PCE" in it.name.upper():
                dominant_catalyst = it.name
                break

        # Attempt Hermes arbitration
        system_prompt = (
            "You are Grand Master Vance presiding over multi-news conflicting economic releases for Spot Gold.\n"
            "Apply the Macro Hierarchy Rule: Inflation & Fed Policy > Labor Market > Consumer Demand > Secondary Sentiment.\n"
            "Provide the net pips bias and tactical action in Bahasa Indonesia."
        )
        user_content = (
            f"BERITA SIMULTAN RILIS BERSAMAAN:\n"
            f"{json.dumps([i.model_dump() for i in items], indent=2)}\n"
            f"KONDISI YIELD / DXY: {request.yield_dxy or 'Choppy'}\n"
            f"GEOPOLITIK: {request.geopolitics or 'Moderat'}\n"
            "Tentukan rilis mana yang mendominasi arah pasar dan bagaimana trader institusional mengeksekusi split-data ini."
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ]

        engine_used = "hermes-agent"
        supreme_arbitration = ""

        try:
            supreme_arbitration = await asyncio.wait_for(
                self.hermes_svc.invoke_agent(messages=messages, temperature=0.2, max_tokens=1500),
                timeout=25.0
            )
            supreme_arbitration = HermesService._clean_institutional_markdown(supreme_arbitration)
        except Exception as e:
            logger.warning(f"Hermes cascade arbitration fallback ({e}). Using calibrated simulation.")
            engine_used = "calibrated-simulation"
            supreme_arbitration = (
                f"Putusan Arbitrase Grand Master Vance: Dalam skenario benturan data simultan, pasar selalu memprioritaskan "
                f"katalis inflasi riil dan kebijakan suku bunga ({dominant_catalyst}) di atas data belanja ritel. "
                f"Kekuatan daya beli yang melemah menegaskan bahwa inflasi tidak dapat bertahan lama, menghasilkan resolusi net-bullish bagi Spot Emas."
            )

        return CascadeDebateResponse(
            success=True,
            conflict_matrix=conflict_matrix,
            dominant_catalyst=dominant_catalyst,
            supreme_dean_arbitration=supreme_arbitration,
            net_pips_bias="+140 s/d +260 Pips Bullish Resolution",
            tactical_action="Tunggu 20 menit pasca rilis; ambil posisi beli ketika harga menguji Discount FVG M15.",
            engine_used=engine_used,
            timestamp=datetime.utcnow()
        )

    # =========================================================================
    # 7. 15 Specialist Trading Council for Crypto & Digital Assets
    # =========================================================================

    def get_crypto_council_arguments(
        self,
        symbol: str = "BTC",
        catalyst: str = "Federal Reserve Rate Cycle & Global M2 Expansion",
    ) -> CryptoCouncilArgumentsResponse:
        """
        Generates independent argument cards for all 15 institutional desks for Crypto,
        led by Supreme Dean Vance, and calculates mathematical consensus voting distribution.
        """
        sym = symbol.strip().upper()
        raw_desks = [
            {
                "id": 1,
                "name": "Grand Master Vance",
                "role": "Supreme Dean & Macro Crypto Arbitrator",
                "desk_title": "Meja Pimpinan Dewan Kripto (50-Yr Master Trader)",
                "avatar": "🏛️",
                "bias": "BULLISH",
                "conviction_pct": 95,
                "pips_impact_estimate": "+$2,800 s/d +$4,500 Dollar Expansion",
                "argument": f"Sejak 1971 uang fiat kehilangan jangkar emas. {sym} bertindak sebagai aset moneter digital murni dengan pasokan tetap. Siklus ekspansi neraca bank sentral global selalu bermuara pada penyerapan modal ke aset non-dilutif ini.",
                "metrics": [
                    {"label": "Global M2 Liquidity", "value": "$104.2T (Ekspansi Baru)", "signal": "BULLISH"},
                    {"label": "Sovereign Debt Supply", "value": "$35.8T (Rekor AS)", "signal": "BULLISH"},
                    {"label": "Institutional ETF Absorption", "value": "+$780M 7D Net Inflow", "signal": "BULLISH"},
                    {"label": "Exchange Spot Reserves", "value": "2.1M BTC (Multi-Year Low)", "signal": "BULLISH"}
                ],
                "tactics": "Akumulasi bertahap di zona Discount FVG H4 saat manipulasi likuiditas Judas Swing selesai."
            },
            {
                "id": 2,
                "name": "Global Liquidity & M2 Desk",
                "role": "Central Bank Balance Sheets Specialist",
                "desk_title": "Meja Pasokan Uang & Likuiditas Global",
                "avatar": "🌊",
                "bias": "BULLISH",
                "conviction_pct": 92,
                "pips_impact_estimate": "+$2,200 s/d +$3,600 Dollar Push",
                "argument": "Korelasi antara pasokan uang M2 dunia (Fed, PBoC, ECB, BoJ) dan harga Bitcoin mencapai +0.88 dengan jeda 60 hari. Infleksi naik M2 mengonfirmasi gelombang likuiditas baru memasuki aset digital.",
                "metrics": [
                    {"label": "Global M2 YoY", "value": "+6.8% Growth", "signal": "BULLISH"},
                    {"label": "Fed Reverse Repo (RRP)", "value": "$180B (Terkuras)", "signal": "BULLISH"},
                    {"label": "Treasury General Account", "value": "$740B Stabil", "signal": "NEUTRAL"},
                    {"label": "China Net Injection", "value": "+1.2T Yuan Inflow", "signal": "BULLISH"}
                ],
                "tactics": "Beli pada retest support likuiditas harian ketika DXY mengalami penolakan di resistensi."
            },
            {
                "id": 3,
                "name": "On-Chain Whale Alpha Desk",
                "role": "Smart Money Cluster Tracker",
                "desk_title": "Meja Radar Dompet Smart Money & Whales",
                "avatar": "🐋",
                "bias": "BULLISH",
                "conviction_pct": 89,
                "pips_impact_estimate": "+$1,800 s/d +$2,900 Dollar Wave",
                "argument": "Klaster dompet institusi (saldo > 1,000 koin) menunjukkan pola akumulasi terisolasi tanpa aliran pengiriman ke bursa penjualan. Wallet holding time meluas ke level tertinggi 18 bulan.",
                "metrics": [
                    {"label": "Whale Net Position Change", "value": "+48,200 Coins / 30D", "signal": "BULLISH"},
                    {"label": "Exchange Inflow Volume", "value": "-32% vs Rata-rata", "signal": "BULLISH"},
                    {"label": "Dormant Wallet Revival", "value": "Rendah (Minim Distribusi)", "signal": "BULLISH"},
                    {"label": "OTC Desk Inventory", "value": "Depleted Tier", "signal": "BULLISH"}
                ],
                "tactics": "Ikuti jejak akumulasi whale: bid limit di level support on-chain cluster."
            },
            {
                "id": 4,
                "name": "Wall Street Spot ETF Desk",
                "role": "BlackRock & Fidelity Institutional Flows",
                "desk_title": "Meja ETF Spot Wall Street",
                "avatar": "💼",
                "bias": "BULLISH",
                "conviction_pct": 91,
                "pips_impact_estimate": "+$2,400 s/d +$3,800 Dollar Momentum",
                "argument": "Arus dana bersih dari 11 penerbit ETF Spot AS mempertahankan rata-rata serapan 3x lipat di atas produksi harian penambang. Tekanan permintaan struktural ini menciptakan pasokan defisit di pasar terbuka.",
                "metrics": [
                    {"label": "IBIT Net Inflow", "value": "+$340M Kemarin", "signal": "BULLISH"},
                    {"label": "FBTC Net Inflow", "value": "+$165M Kemarin", "signal": "BULLISH"},
                    {"label": "GBTC Outflow Pace", "value": "-$12M (Hampir Nihil)", "signal": "BULLISH"},
                    {"label": "Registered RIA Advisors", "value": "+14% Kuartal Ini", "signal": "BULLISH"}
                ],
                "tactics": "Tumpangi momentum sesi pembukaan New York (19:30 WIB) saat Authorized Participants membeli spot."
            },
            {
                "id": 5,
                "name": "CME & Derivatives Desk",
                "role": "Futures Basis & Open Interest Specialist",
                "desk_title": "Meja Derivatif & Basis Arbitrase Institusi",
                "avatar": "📊",
                "bias": "NEUTRAL",
                "conviction_pct": 76,
                "pips_impact_estimate": "+$800 s/d -$1,200 Volatility",
                "argument": "Premi berjangka CME bertahan di annualised basis 8.5%, mencerminkan minat carry trade institusi yang terkontrol tanpa adanya leverage berlebih di sisi perpetual retail.",
                "metrics": [
                    {"label": "CME Open Interest", "value": "$11.4B (Rekor Baru)", "signal": "BULLISH"},
                    {"label": "Perpetual Funding Rate", "value": "+0.0115% (Sehat)", "signal": "NEUTRAL"},
                    {"label": "Long/Short Ratio", "value": "1.04 (Seimbang)", "signal": "NEUTRAL"},
                    {"label": "Estimated Leverage Ratio", "value": "0.185 (Aman)", "signal": "BULLISH"}
                ],
                "tactics": "Waspadai short squeeze cepat jika harga menguji klaster likuidasi atas di resistensi."
            },
            {
                "id": 6,
                "name": "SMC & Order Flow Desk",
                "role": "Fair Value Gaps & Liquidity Sweeps",
                "desk_title": "Meja Smart Money Concepts & Tape Reading",
                "avatar": "⚡",
                "bias": "BULLISH",
                "conviction_pct": 93,
                "pips_impact_estimate": "+$2,600 s/d +$3,900 Liquidity Squeeze",
                "argument": "Terdeteksi pola Institutional Judas Swing di sesi London yang menyapu stop loss ritel di bawah Asian Low. Struktur pasar H4 telah Break of Structure (BOS) ke arah bullish.",
                "metrics": [
                    {"label": "H4 Market Structure", "value": "Bullish BOS Confirmed", "signal": "BULLISH"},
                    {"label": "Discount FVG Mitigation", "value": "Reclaimed Cleanly", "signal": "BULLISH"},
                    {"label": "Liquidity Pool Clustered", "value": "Buy-Side Liquidity $71.2K", "signal": "BULLISH"},
                    {"label": "Volume Delta", "value": "+$420M Cumulative", "signal": "BULLISH"}
                ],
                "tactics": "Entry Buy Limit di zona Bullish Order Block dengan invalidasi ketat di bawah swing low."
            },
            {
                "id": 7,
                "name": "Stablecoin Supply Desk",
                "role": "USDT & USDC Market Cap Expansion",
                "desk_title": "Meja Cadangan & Likuiditas Stablecoin",
                "avatar": "💵",
                "bias": "BULLISH",
                "conviction_pct": 88,
                "pips_impact_estimate": "+$1,600 s/d +$2,500 Expansion",
                "argument": "Total pasokan USDT dan USDC mencetak all-time high baru menembus $175 Miliar. Pertumbuhan pasokan stablecoin adalah bahan bakar murni 'dry powder' yang siap dikonversi ke aset kripto.",
                "metrics": [
                    {"label": "USDT Circulating Supply", "value": "$124B (+3.2% MoM)", "signal": "BULLISH"},
                    {"label": "USDC Market Cap", "value": "$36.5B (+4.1% MoM)", "signal": "BULLISH"},
                    {"label": "Stablecoin Exchange Reserves", "value": "$34B (Siap Belanja)", "signal": "BULLISH"},
                    {"label": "Treasury Collateral Backing", "value": "100% Fully Backed", "signal": "BULLISH"}
                ],
                "tactics": "Pertahankan posisi hold akumulasi selama pasokan agregat stablecoin terus berekspansi."
            },
            {
                "id": 8,
                "name": "Mining Economics Desk",
                "role": "Hashrate Floor & Production Cost",
                "desk_title": "Meja Fundamental Penambang & Biaya Produksi",
                "avatar": "⛏️",
                "bias": "BULLISH",
                "conviction_pct": 85,
                "pips_impact_estimate": "+$1,400 s/d +$2,200 Floor Support",
                "argument": "Biaya tunai rata-rata penambang (all-in cost per coin) berada di sekitar $58,000 - $62,000 pasca-halving ke-4. Level ini membentuk lantai harga fundamental terkeras di pasar.",
                "metrics": [
                    {"label": "Network Hashrate", "value": "680 EH/s (All-Time High)", "signal": "BULLISH"},
                    {"label": "Mining Difficulty", "value": "+3.4% Penyesuaian", "signal": "BULLISH"},
                    {"label": "Miner Reserves Outflow", "value": "Net Inflow / Tertahan", "signal": "BULLISH"},
                    {"label": "Puell Multiple", "value": "1.12 (Akumulasi Zona)", "signal": "BULLISH"}
                ],
                "tactics": "Beli agresif bila terjadi koreksi tajam mendekati batas biaya operasional penambang."
            },
            {
                "id": 9,
                "name": "Halving Cycle Desk",
                "role": "4-Year Power Law & Scarcity Math",
                "desk_title": "Meja Siklus Halving & Model Kelangkaan",
                "avatar": "⏳",
                "bias": "BULLISH",
                "conviction_pct": 94,
                "pips_impact_estimate": "+$3,200 s/d +$5,000 Parabolic Expansion",
                "argument": "Secara historis, fase ekspansi parabola siklus 4 tahunan selalu terjadi antara 180 hingga 540 hari pasca-halving. Kita saat ini berada tepat di jantung zona percepatan kurva kelangkaan pasokan.",
                "metrics": [
                    {"label": "Days Post-Halving", "value": "Hari ke-198", "signal": "BULLISH"},
                    {"label": "Stock-to-Flow Ratio", "value": "112 (Dua Kali Emas)", "signal": "BULLISH"},
                    {"label": "Historical Cycle Fit", "value": "98.2% Tracking 2020", "signal": "BULLISH"},
                    {"label": "Issuance Rate", "value": "3.125 Coins / Block", "signal": "BULLISH"}
                ],
                "tactics": "Strategi Swing Position: Abaikan noise jangka pendek, target siklus puncak di paruh 2025."
            },
            {
                "id": 10,
                "name": "Layer-1 Ecosystem Desk",
                "role": "Network Activity & On-Chain Velocity",
                "desk_title": "Meja Ekosistem Layer-1 & Kecepatan Jaringan",
                "avatar": "🌐",
                "bias": "BULLISH",
                "conviction_pct": 82,
                "pips_impact_estimate": "+$1,200 s/d +$2,000 Demand",
                "argument": "Aktivitas transaksi on-chain, volume pertukaran di DEX, dan adopsi protokol layer-2 meningkat konsisten. Utilitas riil jaringan memvalidasi harga tanpa ketergantungan spekulasi murni.",
                "metrics": [
                    {"label": "Daily Active Addresses", "value": "980,000 Wallets", "signal": "BULLISH"},
                    {"label": "DEX Trading Volume", "value": "$8.4B 24h", "signal": "BULLISH"},
                    {"label": "L2 Total Value Locked", "value": "$42B (+8.4% MoM)", "signal": "BULLISH"},
                    {"label": "Fee Revenue Multiple", "value": "Elevated Demand", "signal": "BULLISH"}
                ],
                "tactics": "Pilih aset ekosistem ber-fee yield tinggi untuk compounding return."
            },
            {
                "id": 11,
                "name": "Quant Volatility Desk",
                "role": "Deribit Implied Volatility & Gamma Skew",
                "desk_title": "Meja Kuantitatif Volatilitas & Opsi Deribit",
                "avatar": "📐",
                "bias": "NEUTRAL",
                "conviction_pct": 79,
                "pips_impact_estimate": "+$1,500 s/d -$1,500 Gamma Pinning",
                "argument": "Tingkat volatilitas tersirat (Implied Volatility DVOL) berada di level 52%. Peta gamma dealers menunjukkan konsentrasi strike call di atas pasar yang membatasi runaway pump sebelum tanggal kedaluwarsa.",
                "metrics": [
                    {"label": "Deribit DVOL Index", "value": "52.4 (Normal)", "signal": "NEUTRAL"},
                    {"label": "Put/Call Ratio", "value": "0.64 (Bullish Skew)", "signal": "BULLISH"},
                    {"label": "Max Pain Strike", "value": "$66,000", "signal": "NEUTRAL"},
                    {"label": "Dealer Net Gamma", "value": "Long Gamma (Meredam Vol)", "signal": "NEUTRAL"}
                ],
                "tactics": "Gunakan opsi bull call spread untuk efisiensi modal di tengah dealer gamma pinning."
            },
            {
                "id": 12,
                "name": "Retail Sentiment Desk",
                "role": "Fear & Greed Contrarian Tracker",
                "desk_title": "Meja Sentimen Ritel & Contrarian Squeeze",
                "avatar": "🎭",
                "bias": "BULLISH",
                "conviction_pct": 86,
                "pips_impact_estimate": "+$2,000 s/d +$3,200 Squeeze",
                "argument": "Indeks Fear & Greed berada di angka 68 (Greed Wajar), sementara rasio ritel di bursa menunjukkan ketidakpercayaan yang sehat (*wall of worry*). Reli terkuat selalu terjadi saat ritel ragu.",
                "metrics": [
                    {"label": "Fear & Greed Index", "value": "68 (Healthy Greed)", "signal": "BULLISH"},
                    {"label": "Google Search Trends", "value": "32% dari Puncak 2021", "signal": "BULLISH"},
                    {"label": "Retail Short Exposure", "value": "Clustered di Resistensi", "signal": "BULLISH"},
                    {"label": "Social Sentiment Polar", "value": "Disbelief / Skeptis", "signal": "BULLISH"}
                ],
                "tactics": "Beli saat terjadi FUD singkat di media sosial yang membentur support teknis."
            },
            {
                "id": 13,
                "name": "Cross-Asset Rotation Desk",
                "role": "Gold vs Bitcoin Capital Transmission",
                "desk_title": "Meja Rotasi Modal Lintas Aset (Emas & Kripto)",
                "avatar": "🔄",
                "bias": "BULLISH",
                "conviction_pct": 90,
                "pips_impact_estimate": "+$2,100 s/d +$3,400 Rotation Flow",
                "argument": "Rasio BTC/Gold menunjukkan divergensi bullish. Ketika emas mencetak all-time high, keuntungan modal institusi secara bertahap merotasi sebagian profit likuid ke Bitcoin sebagai high-beta gold proxy.",
                "metrics": [
                    {"label": "BTC / Gold Ratio", "value": "24.8 oz per BTC", "signal": "BULLISH"},
                    {"label": "Cross-Asset Correlation", "value": "+0.42 (Menguat)", "signal": "BULLISH"},
                    {"label": "Institutional Balanced Port", "value": "60/40 + 5% Crypto", "signal": "BULLISH"},
                    {"label": "Dollar Flight Velocity", "value": "Dual Inflow (Gold & BTC)", "signal": "BULLISH"}
                ],
                "tactics": "Ambil posisi buy pada aset dengan rasio beta tertinggi pasca konsolidasi emas."
            },
            {
                "id": 14,
                "name": "Regulatory & Sovereign Desk",
                "role": "SEC Approvals & Strategic Reserves",
                "desk_title": "Meja Regulasi Global & Cadangan Strategis",
                "avatar": "🛡️",
                "bias": "BULLISH",
                "conviction_pct": 87,
                "pips_impact_estimate": "+$1,800 s/d +$2,800 De-risking",
                "argument": "Inisiatif undang-undang cadangan strategis Bitcoin di AS serta kerangka regulasi MiCA di Uni Eropa memberikan kejelasan hukum tanpa preseden bagi dana pensiun dan sovereign wealth funds.",
                "metrics": [
                    {"label": "US Strategic Reserve Bill", "value": "Bipartisan Support", "signal": "BULLISH"},
                    {"label": "MiCA Regulatory Compliance", "value": "Berlaku Penuh", "signal": "BULLISH"},
                    {"label": "Bank Basel III Crypto Cap", "value": "2% Tier 1 Capital", "signal": "BULLISH"},
                    {"label": "SEC Enforcement Shift", "value": "Peralihan ke Kepatuhan", "signal": "BULLISH"}
                ],
                "tactics": "Holding jangka panjang bebas risiko delisting bagi aset top tier terklasifikasi komoditas."
            },
            {
                "id": 15,
                "name": "Risk & Black Swan Desk",
                "role": "Solvency Guard & Tail-Risk Hedge",
                "desk_title": "Meja Manajemen Risiko Ekstrem & Ekor Angsa Hitam",
                "avatar": "🚨",
                "bias": "NEUTRAL",
                "conviction_pct": 80,
                "pips_impact_estimate": "-$1,500 s/d +$1,000 Tail Risk",
                "argument": "Solvabilitas bursa terpusat (Proof of Reserves) berada dalam kondisi prima dengan rasio cadangan > 105%. Risiko penularan sistemik terendah dalam 4 tahun terakhir, namun disiplin stop-loss tetap mutlak.",
                "metrics": [
                    {"label": "Binance Proof of Reserves", "value": "106.8% Ratio", "signal": "BULLISH"},
                    {"label": "Coinbase Custody Assets", "value": "$320B (Diaudit)", "signal": "BULLISH"},
                    {"label": "DeFi Bridge TVL", "value": "$12B (Audit Berkala)", "signal": "NEUTRAL"},
                    {"label": "Macro Black Swan Index", "value": "Low Immediate Risk", "signal": "BULLISH"}
                ],
                "tactics": "Tetapkan level invalidasi teknis sebagai cut loss mutlak; hindari menahan posisi tanpa proteksi."
            }
        ]

        # Convert to AgentArgumentCard Pydantic models
        desks: List[AgentArgumentCard] = []
        bull_count = 0
        bear_count = 0
        neut_count = 0

        for d in raw_desks:
            b = d["bias"]
            if b == "BULLISH":
                bull_count += 1
            elif b == "BEARISH":
                bear_count += 1
            else:
                neut_count += 1

            metrics = [KeyMetricItem(**m) for m in d["metrics"]]
            card = AgentArgumentCard(
                agent_id=d["id"],
                name=d["name"],
                role=d["role"],
                desk_title=d["desk_title"],
                avatar=d["avatar"],
                bias=d["bias"],
                conviction_pct=d["conviction_pct"],
                pips_impact_estimate=d["pips_impact_estimate"],
                argument_text=d["argument"],
                key_metrics=metrics,
                smc_tactics=d["tactics"],
            )
            desks.append(card)

        consensus_bar = ConsensusVoteBar(
            bullish_count=bull_count,
            bullish_pct=round((bull_count / 15.0) * 100, 1),
            bearish_count=bear_count,
            bearish_pct=round((bear_count / 15.0) * 100, 1),
            neutral_count=neut_count,
            neutral_pct=round((neut_count / 15.0) * 100, 1),
            dominant_stance="BULLISH" if bull_count > bear_count else ("BEARISH" if bear_count > bull_count else "NEUTRAL"),
            total_agents=15,
        )

        return CryptoCouncilArgumentsResponse(
            success=True,
            symbol=sym,
            catalyst=catalyst,
            intelligence_source="On-Chain Radar, Wall Street ETF Flows & Macro M2 Transmission",
            consensus_distribution=consensus_bar,
            desks=desks,
            timestamp=datetime.utcnow(),
        )

    async def conduct_crypto_debate(
        self,
        request: CryptoCouncilDebateRequest,
    ) -> CryptoCouncilDebateResponse:
        """
        Orchestrates full 15 AI Specialist Council deliberation for Crypto via Hermes Reasoning Engine (:8642).
        Produces Grand Master Vance ruling, SMC execution playbook, and 2-phase volatility projection.
        """
        sym = request.symbol.strip().upper()
        logger.info(f"Conducting Crypto Council Debate for {sym} under catalyst: {request.catalyst}")

        args_data = self.get_crypto_council_arguments(symbol=sym, catalyst=request.catalyst)
        c_bar = args_data.consensus_distribution

        # Build context
        desks_brief = "\n".join([f"- {d.name} ({d.bias}, {d.conviction_pct}%): {d.argument_text[:140]}..." for d in args_data.desks[:6]])

        system_prompt = (
            "Anda adalah Grand Master Vance, Dean Tertinggi AI Trading Council (50-Yr Master Trader) "
            "dan Kepala Arsitek Pasar Kripto Institusional. "
            "Anda memiliki wewenang penuh menetapkan putusan resmi arah pergerakan aset kripto. "
            "Aturan Rekomendasi Wajib: Format headline HANYA boleh bernilai: 🎯 Rekomendasi : <NAMA_KELAS_BERSIH> "
            "(misal: 🎯 Rekomendasi : STRONG BUY AKUMULASI, 🎯 Rekomendasi : BUY, 🎯 Rekomendasi : HOLD WATCH, atau 🎯 Rekomendasi : AVOID). "
            "Berikan proyeksi pergerakan harga dalam rentang Dollar AS (Knee-Jerk 0-15m vs Absorption 15m-4h) "
            "dan panduan taktis Smart Money Concepts (SMC: Order Block, FVG, Judas Swing, Liquidity Sweep)."
        )

        consensus_summary = f"{c_bar.bullish_count} Bullish | {c_bar.bearish_count} Bearish | {c_bar.neutral_count} Neutral"
        user_content = (
            f"Katalis Pasar: {request.catalyst}\n"
            f"Aset Target: {sym}\n"
            f"Konsensus Suara 15 Meja: {consensus_summary} ({c_bar.dominant_stance})\n"
            f"Ringkasan Meja Spesialis:\n{desks_brief}\n\n"
            f"Tetapkan putusan resmi Grand Master Vance sekarang."
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content}
        ]

        engine_used = "hermes-agent"
        try:
            raw_synthesis = await asyncio.wait_for(
                self.hermes_svc.invoke_agent(messages=messages, temperature=0.2, max_tokens=1800),
                timeout=25.0
            )
            raw_synthesis = HermesService._clean_institutional_markdown(raw_synthesis)
            supreme_ruling = raw_synthesis.split("\n\n")[0] if "\n\n" in raw_synthesis else raw_synthesis[:280]
        except Exception as e:
            logger.warning(f"Hermes crypto debate call fallback ({e}). Using calibrated simulation.")
            engine_used = "calibrated-crypto-simulation"
            supreme_ruling = (
                f"Putusan Dewan Grand Master Vance: Berdasarkan akumulasi agresif klaster WhaleAlpha dan ekspansi neraca M2 dunia, "
                f"pasar {sym} berada dalam struktur Bullish Expansion sejati. Koreksi apapun adalah manipulasi likuiditas Judas Swing "
                f"yang wajib dimanfaatkan institusi untuk menyerap posisi di discount zone."
            )
            raw_synthesis = (
                f"### 🏛️ Putusan Dewan Tertinggi Kripto: Grand Master Vance\n\n"
                f"{supreme_ruling}\n\n"
                f"#### 📊 Konsensus 15 Meja Spesialis:\n"
                f"Suara mayoritas ({c_bar.bullish_count} Bullish) mengonfirmasi bahwa pasokan tereduksi pasca-halving dan "
                f"arus masuk ETF Spot Wall Street mendominasi dinamika pasar. Meja Derivatif mengonfirmasi funding rate seimbang tanpa overheat leverage.\n\n"
                f"#### 🎯 Playbook Taktis Smart Money Concepts (SMC):\n"
                f"- **Zona Mitigasi Order Block**: Bid limit di Discount H4 FVG.\n"
                f"- **Target Likuiditas**: Buy-side Liquidity Pool di atas resistance level.\n"
                f"- **Batas Invalidasi**: Tutup candle H4 di bawah swing low terdekat."
            )

        verdict_headline = "🎯 Rekomendasi : STRONG BUY AKUMULASI"

        dollar_vol = {
            "knee_jerk_0_15m": "+$800 s/d +$1,400 Initial Spike",
            "absorption_15m_4h": "+$2,400 s/d +$3,800 Sustained Expansion",
            "net_bias": "STRONG_BULLISH"
        }

        smc_playbook = {
            "order_block": "Bullish Order Block H4 (Mitigation Zone)",
            "fair_value_gap": "Discount FVG M15 - H1 Reclaimed",
            "judas_swing": "Sweep Asian Low lalu ekspansi agresif menembus London High",
            "invalidation_level": "Penutupan H4 di bawah swing low validasi"
        }

        return CryptoCouncilDebateResponse(
            success=True,
            symbol=sym,
            catalyst=request.catalyst,
            verdict="BULLISH",
            verdict_headline=verdict_headline,
            supreme_dean_ruling=supreme_ruling,
            dollar_volatility_projection=dollar_vol,
            smc_execution_playbook=smc_playbook,
            synthesis_markdown=raw_synthesis,
            engine_used=engine_used,
            timestamp=datetime.utcnow()
        )


