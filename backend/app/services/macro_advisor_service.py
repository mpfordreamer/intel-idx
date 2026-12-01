"""Multi-Asset Hermes AI Advisor orchestrating 6 Sector Sub-Agents, 3 Technical Engines, and 6-Category News."""

from __future__ import annotations

import asyncio
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.agents.chat import CAVEMAN_CORE_RULE
from app.schemas.council_schema import (
    AssetClassSubAgentReport,
    AssetClassType,
    CategorizedNewsItem,
    DecisionAction,
    HorizonDecision,
    MacroAssetAdvisorResponse,
    MacroForecastMetric,
    NewsCategoryDigest,
    NewsCategoryType,
    TechnicalSignalSummary,
)
from app.services.technical_indicator_service import TechnicalIndicatorService
from app.utils.async_file_cache import read_json_async, write_json_atomic_async
from app.utils.logger import get_logger

logger = get_logger("services.macro_advisor")

_ADVISOR_CACHE_KEY = "macro:advisor:latest:v1"
_ADVISOR_TTL_SECONDS = 1800
_ADVISOR_DISK_PATH = Path(__file__).resolve().parent.parent.parent / "cache" / "macro" / "macro_advisor_latest.json"

_IN_MEM_ADVISOR: Optional[Dict[str, Any]] = None
_IN_MEM_ADVISOR_TS: float = 0.0

_VALID_ACTIONS: Tuple[str, ...] = ("BUY", "ACCUMULATION", "WAIT_AND_SEE", "BE_CAREFUL", "SELL")
_VALID_ASSETS: Tuple[str, ...] = ("IDX_EQUITIES", "US_EQUITIES", "GOLD_BULLION", "COMMODITIES", "CRYPTO_BTC", "BONDS_CASH")
_VALID_NEWS_CATS: Tuple[str, ...] = ("INDONESIAN_MACRO", "US_MACRO", "GLOBAL_MACRO", "GOLD", "SILVER", "CRYPTO")

_NEWS_CAT_META: Dict[str, Tuple[str, str]] = {
    "INDONESIAN_MACRO": ("Makro Indonesia", "Indonesian Macro"),
    "US_MACRO": ("Makro AS", "US Macro"),
    "GLOBAL_MACRO": ("Makro Global", "Global Macro"),
    "GOLD": ("Emas (XAU)", "Gold"),
    "SILVER": ("Perak (XAG)", "Silver"),
    "CRYPTO": ("Kripto (BTC)", "Crypto"),
}

_PCT_ALLOC_PATTERN = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*%\s*(?:alokasi|portofolio|portfolio|allocation|bobot|weight)\b",
    re.IGNORECASE,
)


def _sanitize_text(text: str) -> str:
    """Remove disallowed portfolio allocation % phrases and markdown slop (Rule 9)."""
    cleaned = _PCT_ALLOC_PATTERN.sub("eksposur bertahap", str(text or ""))
    return cleaned.replace("**", "").strip()


def _extract_json_block(raw: str) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    cleaned = re.sub(r"```(?:json)?|```", "", raw).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        parsed = json.loads(cleaned[start : end + 1])
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _coerce_action(val: Any, fallback: DecisionAction = "WAIT_AND_SEE") -> DecisionAction:
    norm = str(val or "").strip().upper().replace(" ", "_").replace("-", "_")
    alias = {
        "BE_CAREFULL": "BE_CAREFUL",
        "ACUMMULATION": "ACCUMULATION",
        "ACUMULATION": "ACCUMULATION",
        "HOLD_WATCH": "WAIT_AND_SEE",
        "WAIT": "WAIT_AND_SEE",
        "STRONG_BUY_AKUMULASI": "BUY",
        "AVOID": "BE_CAREFUL",
    }
    norm = alias.get(norm, norm)
    return norm if norm in _VALID_ACTIONS else fallback  # type: ignore[return-value]


def _coerce_asset_list(raw_list: Any) -> List[AssetClassType]:
    if not isinstance(raw_list, list):
        return []
    out: List[AssetClassType] = []
    for item in raw_list:
        key = str(item or "").strip().upper()
        if key in _VALID_ASSETS and key not in out:
            out.append(key)  # type: ignore[arg-type]
    return out


class MacroAdvisorService:
    """Orchestrates live macro/market intelligence, technical indicators, Hermes reasoning, and 6 news categories."""

    async def get_advisor_recommendation(self, force_refresh: bool = False) -> MacroAssetAdvisorResponse:
        """Return multi-asset AI expert verdict, 6 sector sub-agents, and 6-category news summaries."""
        global _IN_MEM_ADVISOR, _IN_MEM_ADVISOR_TS
        now = time.time()

        if not force_refresh:
            if _IN_MEM_ADVISOR and (now - _IN_MEM_ADVISOR_TS) < _ADVISOR_TTL_SECONDS:
                return MacroAssetAdvisorResponse(**_IN_MEM_ADVISOR)

            try:
                from app.database import get_redis
                r = await get_redis()
                if r:
                    raw = await r.get(_ADVISOR_CACHE_KEY)
                    if raw:
                        data = json.loads(raw)
                        if isinstance(data, dict) and data.get("sub_agent_reports"):
                            _IN_MEM_ADVISOR = data
                            _IN_MEM_ADVISOR_TS = now
                            return MacroAssetAdvisorResponse(**data)
            except Exception as exc:
                logger.debug(f"[MacroAdvisorService] Redis read skipped: {exc}")

            if _ADVISOR_DISK_PATH.exists() and _ADVISOR_DISK_PATH.is_file():
                try:
                    disk_data = await read_json_async(_ADVISOR_DISK_PATH)
                    if isinstance(disk_data, dict) and disk_data.get("sub_agent_reports"):
                        _IN_MEM_ADVISOR = disk_data
                        _IN_MEM_ADVISOR_TS = now
                        return MacroAssetAdvisorResponse(**disk_data)
                except Exception as exc:
                    logger.debug(f"[MacroAdvisorService] Disk cache read skipped: {exc}")

        payload = await self._build_advisor_payload(force_refresh=force_refresh)
        serialized = payload.model_dump()
        _IN_MEM_ADVISOR = serialized
        _IN_MEM_ADVISOR_TS = time.time()

        try:
            from app.database import get_redis
            r = await get_redis()
            if r:
                await r.set(_ADVISOR_CACHE_KEY, json.dumps(serialized), ex=_ADVISOR_TTL_SECONDS)
        except Exception as exc:
            logger.debug(f"[MacroAdvisorService] Redis write skipped: {exc}")

        try:
            await write_json_atomic_async(_ADVISOR_DISK_PATH, serialized)
        except Exception as exc:
            logger.debug(f"[MacroAdvisorService] Disk cache write skipped: {exc}")

        return payload

    async def _build_advisor_payload(self, force_refresh: bool = False) -> MacroAssetAdvisorResponse:
        from app.services.crypto_service import CryptoIntelligenceService
        from app.services.hermes_service import HermesService
        from app.services.macro_service import MacroService
        from app.services.market_data_service import MarketDataService
        from app.services.trading_council_service import TradingCouncilService
        from app.services.xau_service import XAUService

        hermes_svc = HermesService()
        macro_svc = MacroService()
        xau_svc = XAUService()
        btc_svc = CryptoIntelligenceService()
        council_svc = TradingCouncilService()

        # Phase 1: Parallel reuse of existing intelligence services and daily 252+ OHLCV series
        results = await asyncio.gather(
            hermes_svc.get_indonesian_macro_subagent(force_refresh=force_refresh),
            hermes_svc.get_us_macro_subagent(force_refresh=force_refresh),
            xau_svc.get_gold_intelligence(),
            btc_svc.get_bitcoin_intelligence(),
            macro_svc.get_commodities_charts("1D"),
            council_svc.get_upcoming_high_impact_events(limit=10),
            MarketDataService.get_daily_candles_for_indicators("IHSG"),
            MarketDataService.get_daily_candles_for_indicators("SPX"),
            MarketDataService.get_daily_candles_for_indicators("XAU"),
            MarketDataService.get_daily_candles_for_indicators("BRENT"),
            MarketDataService.get_daily_candles_for_indicators("BTC"),
            MarketDataService.get_daily_candles_for_indicators("US10Y"),
            self._gather_categorized_news_buckets(),
            return_exceptions=True,
        )

        idx_macro = results[0] if isinstance(results[0], dict) else {}
        us_macro = results[1] if isinstance(results[1], dict) else {}
        gold_intel = results[2] if isinstance(results[2], dict) else {}
        btc_intel = results[3] if isinstance(results[3], dict) else {}
        comm_charts = results[4] if isinstance(results[4], dict) else {}
        cal_events = results[5] if isinstance(results[5], list) else []

        candle_map = {
            "IHSG": results[6] if isinstance(results[6], list) else [],
            "SPX": results[7] if isinstance(results[7], list) else [],
            "XAU": results[8] if isinstance(results[8], list) else [],
            "BRENT": results[9] if isinstance(results[9], list) else [],
            "BTC": results[10] if isinstance(results[10], list) else [],
            "US10Y": results[11] if isinstance(results[11], list) else [],
        }
        news_buckets = results[12] if isinstance(results[12], dict) else {cat: [] for cat in _VALID_NEWS_CATS}

        # Compute deterministic RSI(14), AlgoBuddy MA Reversals, and MindRisk SMC S&R
        tech_map: Dict[str, Dict[str, Any]] = {}
        bias_hints = {
            "IHSG": str(idx_macro.get("stance_badge") or "NEUTRAL"),
            "SPX": str(us_macro.get("stance_badge") or "NEUTRAL"),
            "XAU": str(gold_intel.get("recommendation") or "BULLISH"),
            "BRENT": "NEUTRAL",
            "BTC": str(btc_intel.get("recommendation") or "NEUTRAL"),
            "US10Y": "NEUTRAL",
        }
        for sym, bars in candle_map.items():
            tech_map[sym] = TechnicalIndicatorService.analyze_candles(bars, macro_bias=bias_hints[sym])

        current_vs_forecast = self._build_current_vs_forecast(idx_macro, us_macro, comm_charts, cal_events, gold_intel)
        baseline_reports = self._build_baseline_subagent_reports(idx_macro, us_macro, gold_intel, btc_intel, comm_charts, tech_map)
        baseline_digests = self._build_baseline_news_digests(news_buckets)
        baseline_st, baseline_lt = self._derive_baseline_horizons(baseline_reports, current_vs_forecast)

        # Phase 2: Hermes reasoning + CAVEMAN_CORE_RULE (news synthesis + technical verdict refinement)
        engine_used = "hermes-calibrated-fallback"
        macro_regime = "SELECTIVE_ROTATION"
        regime_id = "Rotasi Selektif Berbasis Data Makro & Teknikal"
        regime_en = "Selective Macro & Technical Rotation"
        news_syn_id = self._default_macro_news_synthesis(idx_macro, us_macro, baseline_digests, lang="id")
        news_syn_en = self._default_macro_news_synthesis(idx_macro, us_macro, baseline_digests, lang="en")

        hermes_news_res, hermes_verdict_res = await asyncio.gather(
            self._invoke_hermes_news_classifier(hermes_svc, news_buckets, current_vs_forecast),
            self._invoke_hermes_expert_decision(hermes_svc, idx_macro, us_macro, current_vs_forecast, baseline_reports, news_buckets),
            return_exceptions=True,
        )

        used_hermes = False
        if isinstance(hermes_news_res, dict) and hermes_news_res:
            used_hermes = True
            self._merge_hermes_news_digests(baseline_digests, hermes_news_res)
            if hermes_news_res.get("macro_news_synthesis_id"):
                news_syn_id = _sanitize_text(hermes_news_res["macro_news_synthesis_id"])
            if hermes_news_res.get("macro_news_synthesis_en"):
                news_syn_en = _sanitize_text(hermes_news_res["macro_news_synthesis_en"])

        if isinstance(hermes_verdict_res, dict) and hermes_verdict_res:
            used_hermes = True
            macro_regime = str(hermes_verdict_res.get("macro_regime") or macro_regime).upper()
            regime_id = _sanitize_text(hermes_verdict_res.get("macro_regime_label_id") or regime_id)
            regime_en = _sanitize_text(hermes_verdict_res.get("macro_regime_label_en") or regime_en)
            self._merge_hermes_subagent_updates(baseline_reports, hermes_verdict_res.get("sub_agents"))
            baseline_st = self._merge_horizon(baseline_st, hermes_verdict_res.get("short_term_decision"))
            baseline_lt = self._merge_horizon(baseline_lt, hermes_verdict_res.get("long_term_decision"))

        if used_hermes:
            engine_used = "hermes-caveman"

        return MacroAssetAdvisorResponse(
            status="ok",
            macro_regime=macro_regime,
            macro_regime_label_id=regime_id,
            macro_regime_label_en=regime_en,
            macro_news_synthesis_id=news_syn_id,
            macro_news_synthesis_en=news_syn_en,
            current_vs_forecast=current_vs_forecast,
            short_term_decision=baseline_st,
            long_term_decision=baseline_lt,
            sub_agent_reports=baseline_reports,
            categorized_news_digests=baseline_digests,
            engine_used=engine_used,
            generated_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        )

    async def _gather_categorized_news_buckets(self) -> Dict[str, List[CategorizedNewsItem]]:
        """Gather live news from existing scrapers/services cleanly into the 6 required categories."""
        from app.scrapers.cnbc_rss_scraper import CNBCRSSScraper
        from app.scrapers.crypto_news_scraper import CryptoNewsScraper
        from app.scrapers.gold_news_scraper import GoldNewsScraper
        from app.scrapers.kontan_rss_scraper import KontanRSSScraper
        from app.scrapers.marketwatch_rss_scraper import MarketWatchRSSScraper
        from app.services.sector_service import SectorIntelligenceService

        buckets: Dict[str, List[CategorizedNewsItem]] = {cat: [] for cat in _VALID_NEWS_CATS}
        seen_titles: set[str] = set()

        def _add(cat: str, title: str, source: str, url: str = "", pub: str = "", impact: str = "MEDIUM") -> None:
            clean_t = str(title or "").strip()
            if not clean_t or clean_t.lower() in seen_titles or len(buckets[cat]) >= 6:
                return
            seen_titles.add(clean_t.lower())
            buckets[cat].append(
                CategorizedNewsItem(
                    title=clean_t,
                    source=str(source or "Market Feed").strip(),
                    url=str(url or "").strip(),
                    published_at=str(pub or "").strip(),
                    sentiment="NEUTRAL",
                    impact=impact,
                )
            )

        def _route_by_text(title: str, source: str, url: str = "", pub: str = "", default_cat: str = "GLOBAL_MACRO") -> None:
            low = title.lower()
            if any(k in low for k in ("silver", "perak", "xag", "slv")):
                _add("SILVER", title, source, url, pub)
            elif any(k in low for k in ("gold", "emas", "xau", "bullion")):
                _add("GOLD", title, source, url, pub)
            elif any(k in low for k in ("bitcoin", "btc", "crypto", "kripto", "ethereum", "etf spot")):
                _add("CRYPTO", title, source, url, pub)
            elif any(k in low for k in ("ihsg", "bank indonesia", "bi-rate", "rupiah", "apbn", "bei", "indonesia", "ojk")):
                _add("INDONESIAN_MACRO", title, source, url, pub)
            elif any(k in low for k in ("fed", "fomc", "powell", "us ", "u.s.", "treasury", "wall street", "s&p 500", "nasdaq", "pce", "nonfarm")):
                _add("US_MACRO", title, source, url, pub)
            else:
                _add(default_cat, title, source, url, pub)

        # 1. Instant cached news from SectorIntelligenceService
        try:
            cached_news = SectorIntelligenceService().get_realtime_news() or {}
            for sec_key, items in cached_news.items():
                low_key = str(sec_key).lower()
                default_cat = "US_MACRO" if low_key.startswith("us_") else ("INDONESIAN_MACRO" if low_key.startswith("idx_") else "GLOBAL_MACRO")
                for item in (items or [])[:8]:
                    _route_by_text(
                        getattr(item, "title", "") if not isinstance(item, dict) else item.get("title", ""),
                        getattr(item, "source", "News") if not isinstance(item, dict) else item.get("source", "News"),
                        getattr(item, "url", "") if not isinstance(item, dict) else item.get("url", ""),
                        str(getattr(item, "published_at", "") if not isinstance(item, dict) else item.get("published_at", "")),
                        default_cat=default_cat,
                    )
        except Exception as exc:
            logger.debug(f"[MacroAdvisorService] Realtime cached news skip: {exc}")

        # 2. Targeted live RSS fetch for sparse buckets (Gold/Silver/Crypto/ID/US) bounded strictly at 5s
        scraper_specs = [
            ("INDONESIAN_MACRO", CNBCRSSScraper()),
            ("INDONESIAN_MACRO", KontanRSSScraper()),
            ("US_MACRO", MarketWatchRSSScraper()),
            ("GOLD", GoldNewsScraper()),
            ("CRYPTO", CryptoNewsScraper()),
        ]
        try:
            scraped_results = await asyncio.wait_for(
                asyncio.gather(*(s.scrape() for _, s in scraper_specs), return_exceptions=True),
                timeout=5.5,
            )
            for (def_cat, _), docs in zip(scraper_specs, scraped_results):
                if not isinstance(docs, list):
                    continue
                for doc in docs[:8]:
                    _route_by_text(
                        getattr(doc, "title", ""),
                        getattr(doc, "source_name", "MarketWire"),
                        getattr(doc, "url", ""),
                        str(getattr(doc, "publication_date", "") or ""),
                        default_cat=def_cat,
                    )
        except Exception as exc:
            logger.debug(f"[MacroAdvisorService] Bounded RSS scrape skip: {exc}")

        return buckets

    @staticmethod
    def _build_current_vs_forecast(
        idx_macro: Dict[str, Any],
        us_macro: Dict[str, Any],
        comm_charts: Dict[str, Any],
        cal_events: List[Dict[str, Any]],
        gold_intel: Dict[str, Any],
    ) -> List[MacroForecastMetric]:
        def _find_var(source_dict: Dict[str, Any], prefix: str) -> Dict[str, Any]:
            for item in source_dict.get("evaluated_variables") or []:
                name = str(item.get("variable_name") or item.get("variable_name_en") or "").lower()
                if prefix in name:
                    return item
            return {}

        def _cal_forecast(keyword: str, fallback: str) -> str:
            for ev in cal_events:
                title = str(ev.get("title") or ev.get("event") or "").lower()
                if keyword in title and ev.get("forecast"):
                    return f"{ev.get('forecast')} (Kalender)"
            return fallback

        fed_var = _find_var(us_macro, "fed")
        bi_var = _find_var(idx_macro, "bi-rate")
        fx_var = _find_var(idx_macro, "rupiah")

        comm_list = comm_charts.get("commodities") or []
        gold_price = next((c.get("price") for c in comm_list if str(c.get("symbol") or "").upper() in ("GC=F", "XAU") or "gold" in str(c.get("name") or "").lower()), None)
        gold_pct = next((c.get("change_pct") for c in comm_list if str(c.get("symbol") or "").upper() in ("GC=F", "XAU") or "gold" in str(c.get("name") or "").lower()), 0.0)
        brent_price = next((c.get("price") for c in comm_list if "brent" in str(c.get("name") or "").lower()), None)
        brent_pct = next((c.get("change_pct") for c in comm_list if "brent" in str(c.get("name") or "").lower()), 0.0)

        fed_cur = str(fed_var.get("raw_display") or us_macro.get("fed_rate_display") or "Data Live Sync")
        bi_cur = str(bi_var.get("raw_display") or "Data Live Sync")
        fx_cur = str(fx_var.get("raw_display") or "Data Live Sync")

        xau_px = gold_price or gold_intel.get("price_usd")
        xau_disp = f"${float(xau_px):,.2f}" if xau_px else "Menunggu Kutipan"
        brent_disp = f"${float(brent_price):,.2f}/bbl" if brent_price else "Menunggu Kutipan"

        return [
            MacroForecastMetric(
                indicator_key="FED_RATE",
                label_id="Suku Bunga The Fed",
                label_en="Fed Funds Rate",
                current_display=fed_cur,
                forecast_display=_cal_forecast("fed", str(fed_var.get("previous_display") or "Pantau Rilis FOMC/PCE")),
                direction="NEUTRAL_EASING",
                impact_note_id="Menentukan arah DXY, yield US10Y, dan arus modal ke pasar negara berkembang.",
                impact_note_en="Steers USD liquidity, US10Y yields, and emerging market capital flows.",
            ),
            MacroForecastMetric(
                indicator_key="BI_RATE",
                label_id="Suku Bunga BI-Rate",
                label_en="BI Policy Rate",
                current_display=bi_cur,
                forecast_display=_cal_forecast("bi rate", "Fokus Stabilitas Kurs Rupiah"),
                direction="STABLE",
                impact_note_id=str(bi_var.get("assessment") or "Menjaga daya tarik aset Rupiah dan ruang pertumbuhan kredit."),
                impact_note_en=str(bi_var.get("assessment_en") or "Anchors Rupiah stability and domestic credit conditions."),
            ),
            MacroForecastMetric(
                indicator_key="USD_IDR",
                label_id="Kurs USD/IDR",
                label_en="USD/IDR Exchange Rate",
                current_display=fx_cur,
                forecast_display=str(fx_var.get("delta_display") or "Sensitif terhadap DXY & Neraca"),
                direction="PRESSURED" if float(fx_var.get("individual_score") or 60) < 52 else "STABLE",
                impact_note_id=str(fx_var.get("assessment") or "Kurs stabil mendukung net buy investor institusi di IHSG."),
                impact_note_en=str(fx_var.get("assessment_en") or "Stable FX supports institutional inflows into IDX equities."),
            ),
            MacroForecastMetric(
                indicator_key="COMMODITIES_XAU_BRENT",
                label_id="Emas (XAU) & Brent Oil",
                label_en="Gold (XAU) & Brent Oil",
                current_display=f"{xau_disp} · {brent_disp}",
                forecast_display=f"XAU {float(gold_pct or 0):+.2f}% | Brent {float(brent_pct or 0):+.2f}%",
                direction="BULLISH" if float(gold_pct or 0) >= 0 else "STABLE",
                impact_note_id="Komoditas energi dan logam mulia menjadi penggerak utama ekspor & lindung nilai.",
                impact_note_en="Precious metals and energy drive commodity hedges and trade surpluses.",
            ),
        ]

    @staticmethod
    def _to_tech_summary(tech: Dict[str, Any]) -> TechnicalSignalSummary:
        ma = tech.get("ma_reversal") or {}
        smc = tech.get("smc") or {}
        sweep = str(smc.get("recent_liquidity_sweep") or "NONE")
        sup = smc.get("nearest_fresh_support")
        res = smc.get("nearest_fresh_resistance")
        note = (
            f"{smc.get('last_bos_bias', 'NEUTRAL_RANGE')} | "
            f"Sup: {sup if sup else '-'} | Res: {res if res else '-'} | {sweep}"
        )
        return TechnicalSignalSummary(
            ma_type=str(ma.get("ma_type") or "EMA"),
            ma_length=int(ma.get("ma_length") or 21),
            rsi_14=float(tech.get("rsi_14") or 50.0),
            ma_distance_pct=float(ma.get("distance_pct") or 0.0),
            extension_ma_10=float(ma.get("extension_ma_10") or 0.0),
            lowest_252d_pct=float(ma.get("lowest_252d_pct") or 0.0),
            highest_252d_pct=float(ma.get("highest_252d_pct") or 0.0),
            is_extreme_low=bool(ma.get("is_extreme_low")),
            is_extreme_high=bool(ma.get("is_extreme_high")),
            smc_bias=str(smc.get("last_bos_bias") or "NEUTRAL_RANGE"),
            nearest_fresh_support=sup,
            nearest_fresh_resistance=res,
            recent_liquidity_sweep=sweep,
            liquidity_note=note,
        )

    def _build_baseline_subagent_reports(
        self,
        idx_macro: Dict[str, Any],
        us_macro: Dict[str, Any],
        gold_intel: Dict[str, Any],
        btc_intel: Dict[str, Any],
        comm_charts: Dict[str, Any],
        tech_map: Dict[str, Dict[str, Any]],
    ) -> List[AssetClassSubAgentReport]:
        # 1. IDX_EQUITIES: strictly reuses /api/v1/idx/macro-subagent summary_conclusion
        idx_tech = self._to_tech_summary(tech_map["IHSG"])
        idx_act: DecisionAction = tech_map["IHSG"].get("baseline_action", "WAIT_AND_SEE")
        idx_score = idx_macro.get("composite_macro_score", 60)
        idx_stance = str(idx_macro.get("stance_badge") or "SIDEWAYS")
        idx_concl_id = str(idx_macro.get("summary_conclusion") or "IHSG berada pada fase konsolidasi selektif berbasis 7 variabel makro RI.")
        idx_concl_en = str(idx_macro.get("summary_conclusion_en") or "IHSG remains in selective consolidation driven by Indonesia's 7 core macro variables.")
        idx_lt: DecisionAction = "ACCUMULATION" if idx_stance != "BEARISH" or idx_act in ("BUY", "ACCUMULATION") else "WAIT_AND_SEE"

        # 2. US_EQUITIES
        us_tech = self._to_tech_summary(tech_map["SPX"])
        us_act: DecisionAction = tech_map["SPX"].get("baseline_action", "WAIT_AND_SEE")
        us_concl_id = str(us_macro.get("summary_conclusion") or "Pasar ekuitas AS dipengaruhi ekspektasi suku bunga The Fed dan tren imbal hasil obligasi.")
        us_concl_en = str(us_macro.get("summary_conclusion_en") or "US equities track Federal Reserve rate expectations and Treasury yield dynamics.")

        # 3. GOLD_BULLION
        xau_tech = self._to_tech_summary(tech_map["XAU"])
        xau_act: DecisionAction = tech_map["XAU"].get("baseline_action", "ACCUMULATION")
        gold_thesis = str(gold_intel.get("thesis") or "Emas fisik ditopang permintaan bank sentral dan peran lindung nilai terhadap volatilitas imbal hasil.")

        # 4. COMMODITIES
        comm_tech = self._to_tech_summary(tech_map["BRENT"])
        comm_act: DecisionAction = tech_map["BRENT"].get("baseline_action", "WAIT_AND_SEE")
        comm_count = len(comm_charts.get("commodities") or [])

        # 5. CRYPTO_BTC
        btc_tech = self._to_tech_summary(tech_map["BTC"])
        btc_act: DecisionAction = tech_map["BTC"].get("baseline_action", "WAIT_AND_SEE")
        btc_thesis = str(btc_intel.get("thesis") or "Pergerakan Bitcoin sensitif terhadap likuiditas dolar global dan arus dana ETF institusional.")

        # 6. BONDS_CASH
        bonds_tech = self._to_tech_summary(tech_map["US10Y"])
        bonds_act: DecisionAction = "BUY" if idx_act in ("BE_CAREFUL", "SELL") or btc_act == "BE_CAREFUL" else "ACCUMULATION"

        return [
            AssetClassSubAgentReport(
                asset_class="IDX_EQUITIES",
                display_name_id="Saham Indonesia (IDX)",
                display_name_en="Indonesian Equities (IDX)",
                benchmark_ticker="IHSG",
                source_conclusion_ref="/api/v1/idx/macro-subagent",
                index_decision=idx_act,
                short_term_decision=idx_act,
                long_term_decision=idx_lt,
                technical_summary=idx_tech,
                current_signal_id=f"Kesimpulan IHSG ({idx_stance} · Skor {idx_score}): {idx_concl_id}",
                current_signal_en=f"IHSG Subagent ({idx_stance} · Score {idx_score}): {idx_concl_en}",
                forecast_outlook_id="Pemulihan aliran dana asing bergantung stabilisasi kurs Rupiah dan arah RDG BI.",
                forecast_outlook_en="Foreign equity inflow recovery hinges on Rupiah stability and BI policy guidance.",
                reasoning_id=_sanitize_text(f"{idx_concl_id} Teknikal IHSG: RSI {idx_tech.rsi_14}, jarak EMA(21) {idx_tech.ma_distance_pct:+.2f}%, SMC {idx_tech.smc_bias}."),
                reasoning_en=_sanitize_text(f"{idx_concl_en} IHSG Technicals: RSI {idx_tech.rsi_14}, EMA(21) distance {idx_tech.ma_distance_pct:+.2f}%, SMC {idx_tech.smc_bias}."),
                example_instruments=["IHSG", "BBCA", "BMRI", "ADRO"],
            ),
            AssetClassSubAgentReport(
                asset_class="US_EQUITIES",
                display_name_id="Saham Global AS (S&P 500)",
                display_name_en="US Equities (S&P 500)",
                benchmark_ticker="SPX",
                source_conclusion_ref="hermes_us_macro_subagent",
                index_decision=us_act,
                short_term_decision=us_act,
                long_term_decision="BUY" if us_act != "SELL" else "ACCUMULATION",
                technical_summary=us_tech,
                current_signal_id=us_concl_id,
                current_signal_en=us_concl_en,
                forecast_outlook_id="Arah valuasi ekuitas AS mengikuti rilis inflasi PCE/CPI dan trajektori laba kuartalan.",
                forecast_outlook_en="US equity multiples track upcoming PCE/CPI releases and quarterly earnings resilience.",
                reasoning_id=f"S&P 500 berada pada RSI {us_tech.rsi_14} dengan jarak EMA(21) {us_tech.ma_distance_pct:+.2f}% dan struktur SMC {us_tech.smc_bias}.",
                reasoning_en=f"S&P 500 sits at RSI {us_tech.rsi_14} with EMA(21) distance {us_tech.ma_distance_pct:+.2f}% and SMC structure {us_tech.smc_bias}.",
                example_instruments=["SPX", "IXIC", "NVDA", "MSFT"],
            ),
            AssetClassSubAgentReport(
                asset_class="GOLD_BULLION",
                display_name_id="Emas & Logam Mulia (XAU)",
                display_name_en="Gold & Precious Metals (XAU)",
                benchmark_ticker="XAU",
                source_conclusion_ref="xau_market_service",
                index_decision=xau_act,
                short_term_decision=xau_act,
                long_term_decision="BUY",
                technical_summary=xau_tech,
                current_signal_id=gold_thesis,
                current_signal_en="Spot Gold remains underpinned by central bank reserve diversification and macro hedge demand.",
                forecast_outlook_id="Pelemahan imbal hasil riil AS atau ketegangan geopolitik memperkuat minat safe haven Emas & Perak.",
                forecast_outlook_en="Softening US real yields or geopolitical friction supports safe-haven Gold and Silver demand.",
                reasoning_id=f"RSI XAU {xau_tech.rsi_14}, jarak EMA(21) {xau_tech.ma_distance_pct:+.2f}%, SMC {xau_tech.smc_bias}; lindung nilai utama lintas siklus.",
                reasoning_en=f"Gold RSI {xau_tech.rsi_14}, EMA(21) distance {xau_tech.ma_distance_pct:+.2f}%, SMC {xau_tech.smc_bias}; core multi-cycle hedge.",
                example_instruments=["XAU", "ANTM", "MDKA", "BRMS"],
            ),
            AssetClassSubAgentReport(
                asset_class="COMMODITIES",
                display_name_id="Komoditas Energi & Tambang",
                display_name_en="Energy & Industrial Commodities",
                benchmark_ticker="BRENT",
                source_conclusion_ref="/api/v1/macro/commodities/charts",
                index_decision=comm_act,
                short_term_decision=comm_act,
                long_term_decision="ACCUMULATION" if comm_act != "SELL" else "WAIT_AND_SEE",
                technical_summary=comm_tech,
                current_signal_id=f"Pemantauan {comm_count} komoditas fisik dunia (Minyak Brent, Tembaga, Nikel, Batubara, CPO, Perak).",
                current_signal_en=f"Tracking {comm_count} physical commodity benchmarks (Brent, Copper, Nickel, Coal, CPO, Silver).",
                forecast_outlook_id="Permintaan transisi energi menopang tembaga & nikel; geopolitik menjaga volatilitas minyak.",
                forecast_outlook_en="Energy transition demand supports copper and nickel while geopolitics keeps crude reactive.",
                reasoning_id=f"Brent mencatat RSI {comm_tech.rsi_14} dengan jarak EMA(21) {comm_tech.ma_distance_pct:+.2f}% dan status SMC {comm_tech.smc_bias}.",
                reasoning_en=f"Brent prints RSI {comm_tech.rsi_14}, EMA(21) distance {comm_tech.ma_distance_pct:+.2f}%, and SMC state {comm_tech.smc_bias}.",
                example_instruments=["BRENT", "COPPER", "NICKEL", "CPO"],
            ),
            AssetClassSubAgentReport(
                asset_class="CRYPTO_BTC",
                display_name_id="Kripto Bitcoin (BTC)",
                display_name_en="Crypto Assets (Bitcoin)",
                benchmark_ticker="BTC",
                source_conclusion_ref="crypto_market_service",
                index_decision=btc_act,
                short_term_decision=btc_act,
                long_term_decision="ACCUMULATION" if btc_act != "SELL" else "WAIT_AND_SEE",
                technical_summary=btc_tech,
                current_signal_id=btc_thesis,
                current_signal_en="Bitcoin reflects institutional spot ETF liquidity and global risk appetite sensitivity.",
                forecast_outlook_id="Sangat sensitif terhadap kejutan suku bunga The Fed, DXY, dan arus ETF mingguan.",
                forecast_outlook_en="Highly reactive to Fed rate surprises, USD index swings, and weekly ETF flows.",
                reasoning_id=f"BTC mencatat RSI {btc_tech.rsi_14}, jarak EMA(21) {btc_tech.ma_distance_pct:+.2f}% ({'ekstrem tinggi' if btc_tech.is_extreme_high else 'terkendali'}), SMC {btc_tech.smc_bias}.",
                reasoning_en=f"BTC trades at RSI {btc_tech.rsi_14}, EMA(21) distance {btc_tech.ma_distance_pct:+.2f}%, and SMC bias {btc_tech.smc_bias}.",
                example_instruments=["BTC"],
            ),
            AssetClassSubAgentReport(
                asset_class="BONDS_CASH",
                display_name_id="Obligasi Pemerintah & Kas",
                display_name_en="Sovereign Bonds & Defensive Cash",
                benchmark_ticker="US10Y",
                source_conclusion_ref="us10y_bi_rate_spread",
                index_decision=bonds_act,
                short_term_decision=bonds_act,
                long_term_decision="WAIT_AND_SEE",
                technical_summary=bonds_tech,
                current_signal_id="Imbal hasil obligasi pemerintah memberi bantalan defensif saat aset berisiko bergejolak.",
                current_signal_en="Sovereign yields provide defensive carry when risk assets face macro volatility.",
                forecast_outlook_id="Potensi capital gain obligasi terbuka bila inflasi melambat menuju siklus pemangkasan bunga.",
                forecast_outlook_en="Duration upside emerges as disinflation confirms the global rate-cut path.",
                reasoning_id="Menjaga likuiditas fleksibel pada obligasi dan instrumen kas membantu meredam drawdown portofolio.",
                reasoning_en="Maintaining flexible liquidity in sovereign bonds and cash dampens cross-asset drawdowns.",
                example_instruments=["US10Y", "SBN", "ORI"],
            ),
        ]

    @staticmethod
    def _build_baseline_news_digests(buckets: Dict[str, List[CategorizedNewsItem]]) -> List[NewsCategoryDigest]:
        digests: List[NewsCategoryDigest] = []
        for cat in _VALID_NEWS_CATS:
            label_id, label_en = _NEWS_CAT_META[cat]
            items = buckets.get(cat) or []
            if items:
                top_titles = "; ".join(a.title for a in items[:2])
                sum_id = f"Sorotan terkini {label_id}: {top_titles}."
                sum_en = f"Latest {label_en} headlines: {top_titles}."
            else:
                sum_id = f"Belum ada berita terbaru untuk kategori {label_id} pada siklus sinkronisasi saat ini."
                sum_en = f"No fresh {label_en} headlines captured in the current sync window."
            digests.append(
                NewsCategoryDigest(
                    category=cat,  # type: ignore[arg-type]
                    label_id=label_id,
                    label_en=label_en,
                    sentiment_class="NEUTRAL",
                    summary_id=sum_id,
                    summary_en=sum_en,
                    articles=items,
                )
            )
        return digests

    @staticmethod
    def _derive_baseline_horizons(
        reports: List[AssetClassSubAgentReport],
        metrics: List[MacroForecastMetric],
    ) -> Tuple[HorizonDecision, HorizonDecision]:
        by_class = {r.asset_class: r for r in reports}
        st_primary = [r.asset_class for r in reports if r.short_term_decision in ("BUY", "ACCUMULATION")][:3]
        if not st_primary:
            st_primary = ["GOLD_BULLION", "BONDS_CASH"]
        st_accum = [r.asset_class for r in reports if r.short_term_decision == "ACCUMULATION" and r.asset_class not in st_primary]
        st_avoid = [r.asset_class for r in reports if r.short_term_decision in ("BE_CAREFUL", "SELL")]

        lt_primary = [r.asset_class for r in reports if r.long_term_decision == "BUY"][:3]
        if not lt_primary:
            lt_primary = [r.asset_class for r in reports if r.long_term_decision in ("BUY", "ACCUMULATION")][:3]
        lt_accum = [r.asset_class for r in reports if r.long_term_decision == "ACCUMULATION" and r.asset_class not in lt_primary]
        lt_avoid = [r.asset_class for r in reports if r.long_term_decision == "SELL"]

        st_headline: DecisionAction = "BUY" if by_class.get("IDX_EQUITIES") and by_class["IDX_EQUITIES"].short_term_decision == "BUY" else (
            "ACCUMULATION" if any(r.short_term_decision == "ACCUMULATION" for r in reports) else "WAIT_AND_SEE"
        )
        lt_headline: DecisionAction = "BUY" if lt_primary else "ACCUMULATION"
        catalysts = [m.forecast_display for m in metrics[:2]]

        st_decision = HorizonDecision(
            horizon="SHORT_TERM",
            horizon_label_id="Jangka Pendek (1-4 Minggu · Taktis)",
            horizon_label_en="Short-Term (1-4 Weeks · Tactical)",
            headline_action=st_headline,
            primary_asset_classes=st_primary,  # type: ignore[arg-type]
            accumulate_on_weakness_classes=st_accum,  # type: ignore[arg-type]
            cautious_or_avoid_classes=st_avoid,  # type: ignore[arg-type]
            tactical_guidance_id="Utamakan kelas aset bersinyal Buy/Accumulation dengan dukungan Fresh Support SMC serta hindari mengejar aset ber-RSI jenuh beli.",
            tactical_guidance_en="Focus on Buy/Accumulation assets holding SMC Fresh Support and avoid chasing overextended RSI readings.",
            key_catalysts=catalysts,
        )
        lt_decision = HorizonDecision(
            horizon="LONG_TERM",
            horizon_label_id="Jangka Panjang (6-24+ Bulan · Struktural)",
            horizon_label_en="Long-Term (6-24+ Months · Structural)",
            headline_action=lt_headline,
            primary_asset_classes=lt_primary,  # type: ignore[arg-type]
            accumulate_on_weakness_classes=lt_accum,  # type: ignore[arg-type]
            cautious_or_avoid_classes=lt_avoid,  # type: ignore[arg-type]
            tactical_guidance_id="Terapkan akumulasi bertahap pada kelas aset berfundamental struktural kuat saat jarak EMA(21) mengalami diskon.",
            tactical_guidance_en="Accumulate structurally strong asset classes gradually whenever EMA(21) distance enters discount territory.",
            key_catalysts=["Arah Suku Bunga Global", "Stabilitas Kurs & Hilirisasi Komoditas"],
        )
        return st_decision, lt_decision

    async def _invoke_hermes_news_classifier(
        self,
        hermes_svc: Any,
        buckets: Dict[str, List[CategorizedNewsItem]],
        metrics: List[MacroForecastMetric],
    ) -> Optional[Dict[str, Any]]:
        compact_news = {
            cat: [{"title": a.title[:110], "source": a.source} for a in (buckets.get(cat) or [])[:4]]
            for cat in _VALID_NEWS_CATS
        }
        compact_metrics = [{"key": m.indicator_key, "cur": m.current_display, "est": m.forecast_display} for m in metrics]
        sys_msg = (
            f"Role: Macro & Multi-Asset News Classifier. {CAVEMAN_CORE_RULE}\n"
            "Output STRICT JSON ONLY. Keys:\n"
            '{"macro_news_synthesis_id":"2 sentences ID","macro_news_synthesis_en":"2 sentences EN",'
            '"categories":{"INDONESIAN_MACRO":{"sentiment":"BULLISH|NEUTRAL|BEARISH","summary_id":"...","summary_en":"..."},'
            '"US_MACRO":{...},"GLOBAL_MACRO":{...},"GOLD":{...},"SILVER":{...},"CRYPTO":{...}}}'
        )
        usr_msg = f"Metrics:{json.dumps(compact_metrics)}\nNewsBuckets:{json.dumps(compact_news, ensure_ascii=False)}"
        try:
            raw = await asyncio.wait_for(
                hermes_svc.invoke_agent(
                    [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}],
                    temperature=0.1,
                    max_tokens=900,
                    timeout_seconds=20.0,
                    router_domain="macro_advisor",
                    router_mode="hermes",
                ),
                timeout=22.0,
            )
            return _extract_json_block(raw)
        except Exception as exc:
            logger.info(f"[MacroAdvisorService] Hermes news classifier fallback: {exc}")
            return None

    async def _invoke_hermes_expert_decision(
        self,
        hermes_svc: Any,
        idx_macro: Dict[str, Any],
        us_macro: Dict[str, Any],
        metrics: List[MacroForecastMetric],
        reports: List[AssetClassSubAgentReport],
        buckets: Dict[str, List[CategorizedNewsItem]],
    ) -> Optional[Dict[str, Any]]:
        dossiers = [
            {
                "asset": r.asset_class,
                "ticker": r.benchmark_ticker,
                "existing_conclusion": r.current_signal_id[:160],
                "rsi14": r.technical_summary.rsi_14,
                "ma_dist_pct": r.technical_summary.ma_distance_pct,
                "ext_ma10": r.technical_summary.extension_ma_10,
                "smc_bias": r.technical_summary.smc_bias,
                "fresh_sup": r.technical_summary.nearest_fresh_support,
                "fresh_res": r.technical_summary.nearest_fresh_resistance,
                "sweep": r.technical_summary.recent_liquidity_sweep,
                "baseline_action": r.index_decision,
            }
            for r in reports
        ]
        news_titles = {k: [a.title[:90] for a in (buckets.get(k) or [])[:2]] for k in _VALID_NEWS_CATS}
        sys_msg = (
            f"Role: Institutional Multi-Asset AI Expert. {CAVEMAN_CORE_RULE}\n"
            "Keep IDX_EQUITIES aligned with existing_conclusion. Allowed actions ONLY: BUY, ACCUMULATION, WAIT_AND_SEE, BE_CAREFUL, SELL.\n"
            "Output STRICT JSON ONLY:\n"
            '{"macro_regime":"CODE","macro_regime_label_id":"...","macro_regime_label_en":"...",'
            '"short_term_decision":{"headline_action":"ACTION","primary":["GOLD_BULLION"],"accumulate":["IDX_EQUITIES"],"avoid":["CRYPTO_BTC"],"guidance_id":"...","guidance_en":"..."},'
            '"long_term_decision":{"headline_action":"ACTION","primary":["US_EQUITIES","GOLD_BULLION"],"accumulate":["IDX_EQUITIES"],"avoid":[],"guidance_id":"...","guidance_en":"..."},'
            '"sub_agents":{"IDX_EQUITIES":{"index_decision":"ACTION","short_term":"ACTION","long_term":"ACTION","reasoning_id":"...","reasoning_en":"..."},'
            '"US_EQUITIES":{...},"GOLD_BULLION":{...},"COMMODITIES":{...},"CRYPTO_BTC":{...},"BONDS_CASH":{...}}}'
        )
        usr_msg = (
            f"IDX_Score:{idx_macro.get('composite_macro_score')} US_Score:{us_macro.get('composite_macro_score')}\n"
            f"CurrentVsForecast:{json.dumps([{'k':m.indicator_key,'c':m.current_display,'f':m.forecast_display} for m in metrics])}\n"
            f"SubAgents:{json.dumps(dossiers, ensure_ascii=False)}\nHeadlines:{json.dumps(news_titles, ensure_ascii=False)}"
        )
        try:
            raw = await asyncio.wait_for(
                hermes_svc.invoke_agent(
                    [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}],
                    temperature=0.1,
                    max_tokens=1300,
                    timeout_seconds=25.0,
                    router_domain="macro_advisor",
                    router_mode="hermes",
                ),
                timeout=27.0,
            )
            return _extract_json_block(raw)
        except Exception as exc:
            logger.info(f"[MacroAdvisorService] Hermes decision expert fallback: {exc}")
            return None

    @staticmethod
    def _merge_hermes_news_digests(digests: List[NewsCategoryDigest], parsed: Dict[str, Any]) -> None:
        cats = parsed.get("categories")
        if not isinstance(cats, dict):
            return
        for d in digests:
            upd = cats.get(d.category)
            if not isinstance(upd, dict):
                continue
            sent = str(upd.get("sentiment") or d.sentiment_class).upper()
            if sent in ("BULLISH", "NEUTRAL", "BEARISH"):
                d.sentiment_class = sent  # type: ignore[assignment]
            if upd.get("summary_id"):
                d.summary_id = _sanitize_text(upd["summary_id"])
            if upd.get("summary_en"):
                d.summary_en = _sanitize_text(upd["summary_en"])

    @staticmethod
    def _merge_hermes_subagent_updates(reports: List[AssetClassSubAgentReport], updates: Any) -> None:
        if not isinstance(updates, dict):
            return
        for rep in reports:
            upd = updates.get(rep.asset_class)
            if not isinstance(upd, dict):
                continue
            rep.index_decision = _coerce_action(upd.get("index_decision"), rep.index_decision)
            rep.short_term_decision = _coerce_action(upd.get("short_term"), rep.short_term_decision)
            rep.long_term_decision = _coerce_action(upd.get("long_term"), rep.long_term_decision)
            if upd.get("reasoning_id"):
                rep.reasoning_id = _sanitize_text(upd["reasoning_id"])
            if upd.get("reasoning_en"):
                rep.reasoning_en = _sanitize_text(upd["reasoning_en"])

    @staticmethod
    def _merge_horizon(base: HorizonDecision, upd: Any) -> HorizonDecision:
        if not isinstance(upd, dict):
            return base
        primary = _coerce_asset_list(upd.get("primary")) or base.primary_asset_classes
        accum = _coerce_asset_list(upd.get("accumulate")) or base.accumulate_on_weakness_classes
        avoid = _coerce_asset_list(upd.get("avoid")) if isinstance(upd.get("avoid"), list) else base.cautious_or_avoid_classes
        return HorizonDecision(
            horizon=base.horizon,
            horizon_label_id=base.horizon_label_id,
            horizon_label_en=base.horizon_label_en,
            headline_action=_coerce_action(upd.get("headline_action"), base.headline_action),
            primary_asset_classes=primary,
            accumulate_on_weakness_classes=accum,
            cautious_or_avoid_classes=avoid,
            tactical_guidance_id=_sanitize_text(upd.get("guidance_id") or base.tactical_guidance_id),
            tactical_guidance_en=_sanitize_text(upd.get("guidance_en") or base.tactical_guidance_en),
            key_catalysts=base.key_catalysts,
        )

    @staticmethod
    def _default_macro_news_synthesis(
        idx_macro: Dict[str, Any],
        us_macro: Dict[str, Any],
        digests: List[NewsCategoryDigest],
        lang: str = "id",
    ) -> str:
        idx_s = str(idx_macro.get("stance_badge") or "SIDEWAYS")
        us_s = str(us_macro.get("stance_badge") or "NEUTRAL")
        active_cats = sum(1 for d in digests if d.articles)
        if lang == "en":
            return f"Synthesizing {active_cats} live news categories: Indonesian Macro stance sits at {idx_s} while US Macro reads {us_s}, guiding tactical commodity hedging and selective equity accumulation."
        return f"Sintesis {active_cats} kategori berita terkini menunjukkan Makro Indonesia berstatus {idx_s} dan Makro AS berstatus {us_s}, mengarahkan strategi lindung nilai komoditas serta akumulasi saham selektif."
