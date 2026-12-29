"""Multi-Asset Objective Advisor orchestrating 2-stage Assets-vs-Fiat focus, 7 Sub-Agents, Thinking-mode synthesis, and shared news."""

from __future__ import annotations

import asyncio
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.agents.chat import CAVEMAN_CORE_RULE
from app.config import get_settings
from app.schemas.council_schema import (
    AssetClassSubAgentReport,
    AssetClassType,
    AssetGroupType,
    CategorizedNewsItem,
    DecisionAction,
    FiatAssetAlternative,
    FxSavingVerdict,
    GroupPriorityDecision,
    HorizonDecision,
    MacroAssetAdvisorResponse,
    MacroForecastMetric,
    NewsCategoryDigest,
    PrimaryFocusDecision,
    SubclassPrioritySelection,
    TechnicalSignalSummary,
)
from app.services.hermes import (
    TeamResult,
    clear_team_result,
    load_team_result,
    run_team,
    save_team_result,
    team_slot_key,
)
from app.services.technical_indicator_service import TechnicalIndicatorService
from app.utils.async_file_cache import read_json_async, write_json_atomic_async
from app.utils.logger import get_logger

logger = get_logger("services.macro_advisor")
settings = get_settings()

_SCHEMA_VERSION = 9
_HERMES_SCORE_WEIGHT = 0.50
_ADVISOR_CACHE_KEY = "macro:advisor:latest"
_ADVISOR_TTL_SECONDS = 1800
_ADVISOR_REDIS_TTL_SECONDS = 14400
_ADVISOR_TELEMETRY_STALE_SECONDS = 180
_ADVISOR_LLM_MAX_AGE_SECONDS = 14400
_ADVISOR_DISK_PATH = Path(__file__).resolve().parent.parent.parent / "cache" / "macro" / "macro_advisor_latest.json"

_IN_MEM_ADVISOR: Optional[Dict[str, Any]] = None
_IN_MEM_ADVISOR_TS: float = 0.0
_LAST_HERMES_SYNTHESIS_TS: float = 0.0
_ADVISOR_BG_TASK: Optional[asyncio.Task[Any]] = None
_ADVISOR_BUILD_LOCK: Optional[asyncio.Lock] = None


def _get_advisor_build_lock() -> asyncio.Lock:
    """Return a lazily bound asyncio.Lock on the active event loop."""
    global _ADVISOR_BUILD_LOCK
    if _ADVISOR_BUILD_LOCK is None:
        _ADVISOR_BUILD_LOCK = asyncio.Lock()
    return _ADVISOR_BUILD_LOCK

_VALID_ACTIONS: Tuple[str, ...] = ("BUY", "ACCUMULATION", "WAIT_AND_SEE", "BE_CAREFUL", "SELL", "HOLD", "INVEST")
_VALID_ASSETS: Tuple[str, ...] = (
    "IDX_EQUITIES",
    "US_EQUITIES",
    "GOLD_SILVER",
    # "BONDS",
    "BTC_CRYPTO",
    # "COMMODITIES",
    "CASH_USD",
    "CASH_IDR",
)

ADVISOR_SPECIALISTS: Tuple[str, ...] = (
    "Indonesian stocks (IDX_EQUITIES) and rupiah cash (CASH_IDR)",
    "US stocks (US_EQUITIES) and dollar cash (CASH_USD)",
    "Gold and silver (GOLD_SILVER)",
    "Bitcoin (BTC_CRYPTO)",
)


def is_complete_advisor_verdict(verdict: Dict[str, Any]) -> bool:
    """Require a focus decision and a numeric score for every asset, so no asset silently keeps an old view."""
    assets = verdict.get("sub_agents")
    return (
        isinstance(verdict.get("primary_focus_decision"), dict)
        and isinstance(assets, dict)
        and all(
            isinstance(assets.get(name), dict) and type(assets[name].get("hermes_score")) in (int, float)
            for name in _VALID_ASSETS
        )
    )


_ASSET_GROUP_MAP: Dict[str, AssetGroupType] = {
    "IDX_EQUITIES": "ASSETS",
    "US_EQUITIES": "ASSETS",
    "GOLD_SILVER": "ASSETS",
    # "BONDS": "ASSETS",
    "BTC_CRYPTO": "ASSETS",
    # "COMMODITIES": "ASSETS",
    "CASH_USD": "FIAT",
    "CASH_IDR": "FIAT",
}
_TARGET_ROUTE_MAP: Dict[str, str] = {
    "IDX_EQUITIES": "/terminal/idx",
    "US_EQUITIES": "/terminal/us",
    "GOLD_SILVER": "/terminal/gold",
    # "BONDS": "/terminal/macro",
    "BTC_CRYPTO": "/terminal/crypto",
    # "COMMODITIES": "/terminal/commodities",
    "CASH_USD": "/terminal/macro",
    "CASH_IDR": "/terminal/macro",
}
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
_SELF_REF_PATTERN = re.compile(r"\bhermes(?:\s+thinking|\s+ai)?\b", re.IGNORECASE)
_THINK_BLOCK_PATTERN = re.compile(r"<(?:think|reasoning)>[\s\S]*?</(?:think|reasoning)>", re.IGNORECASE)


def _clamp_delta_1d(val: float, limit: float = 6.0) -> float:
    """Cap 1-day spot move contribution so intraday noise never bypasses the EMA shock threshold."""
    return max(-limit, min(limit, float(val)))


def _clamp_score(val: float, low: float = 0.0, high: float = 100.0) -> int:
    return int(round(max(low, min(high, val))))


def _blend_quant_and_hermes(
    quant_score: int,
    hermes_score: Optional[int],
    weight: float = _HERMES_SCORE_WEIGHT,
) -> Tuple[int, int]:
    """Blend quantitative score with Hermes score (bounded +/-15 pts) and return (score, hermes_weight_pct)."""
    if hermes_score is None:
        return quant_score, 0
    lo = max(0, quant_score - 15)
    hi = min(100, quant_score + 15)
    clamped_hermes = max(lo, min(hi, int(round(hermes_score))))
    blended = _clamp_score(round((1.0 - weight) * quant_score + weight * clamped_hermes))
    return blended, int(round(weight * 100))


def _clean_label(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "").replace("_", " ")).strip()


def _sanitize_text(text: Any) -> str:
    """Remove portfolio %, markdown bold, self-referential AI labels, and stray underscores."""
    cleaned = _PCT_ALLOC_PATTERN.sub("eksposur bertahap", str(text or ""))
    cleaned = _SELF_REF_PATTERN.sub("analisis makro", cleaned)
    cleaned = cleaned.replace("**", "").replace("_", " ")
    return re.sub(r"\s+", " ", cleaned).strip()


def _score_to_health_and_action(score: int) -> Tuple[str, DecisionAction]:
    """Strict 3-class score-to-decision mapping for non-fiat ASSETS (<=50 Hold Cash, 51-61 Accumulate, >=62 Buy/Invest)."""
    if score >= 78:
        return "PRIMA", "BUY"
    if score >= 62:
        return "SEHAT", "BUY"
    if score > 50:
        return "MODERAT", "ACCUMULATION"
    if score >= 35:
        return "WASPADA", "WAIT_AND_SEE"
    return "KRITIS", "SELL"


def _cash_score_to_health_and_action(score: int) -> Tuple[str, DecisionAction]:
    """Strict binary liquidity mapping for FIAT currencies (HOLD vs INVEST)."""
    if score >= 68:
        return "KUAT", "HOLD"
    if score >= 52:
        return "SEHAT", "HOLD"
    if score >= 35:
        return "ALIHKAN", "INVEST"
    return "BELANJAKAN", "INVEST"


def _stabilize_action_with_hysteresis(
    asset_group: AssetGroupType,
    score: int,
    prev_action: Optional[str],
) -> Tuple[str, DecisionAction]:
    """Apply Schmitt-trigger hysteresis deadbands around cutoffs so minor noise never flips decisions."""
    mapper = _cash_score_to_health_and_action if asset_group == "FIAT" else _score_to_health_and_action
    raw_health, raw_action = mapper(score)
    if not prev_action:
        return raw_health, raw_action

    prev = str(prev_action).upper().strip()
    if asset_group == "FIAT":
        # Keep HOLD down to 49 and keep INVEST up to 55 (6-point deadband around 52).
        if prev == "HOLD" and score >= 49:
            return ("KUAT" if score >= 68 else "SEHAT"), "HOLD"
        if prev == "INVEST" and score < 55:
            return ("ALIHKAN" if score >= 35 else "BELANJAKAN"), "INVEST"
        return raw_health, raw_action

    # Non-fiat ASSETS: BUY stays until < 58, ACCUMULATION upgrades at >= 64 and downgrades < 47.
    if prev == "BUY":
        if score >= 58:
            return ("PRIMA" if score >= 78 else "SEHAT"), "BUY"
        return raw_health, raw_action
    if prev == "ACCUMULATION":
        if score >= 64:
            return ("PRIMA" if score >= 78 else "SEHAT"), "BUY"
        if score >= 47:
            return "MODERAT", "ACCUMULATION"
        return raw_health, raw_action
    if prev in ("WAIT_AND_SEE", "BE_CAREFUL", "SELL"):
        if score >= 64:
            return ("PRIMA" if score >= 78 else "SEHAT"), "BUY"
        if score >= 53:
            return "MODERAT", "ACCUMULATION"
        if prev == "SELL" and score < 39:
            return "KRITIS", "SELL"
    return raw_health, raw_action


def _extract_json_block(raw: str) -> Optional[Dict[str, Any]]:
    """Strip <think>/<reasoning> tags first, then extract JSON payload cleanly."""
    if not raw:
        return None
    stripped = _THINK_BLOCK_PATTERN.sub("", raw)
    cleaned = re.sub(r"```(?:json)?|```", "", stripped).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        parsed = json.loads(cleaned[start : end + 1])
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _coerce_asset_list(raw_list: Any) -> List[AssetClassType]:
    if not isinstance(raw_list, list):
        return []
    alias = {"GOLD_BULLION": "GOLD_SILVER"}  # "BONDS_CASH": "BONDS"
    out: List[AssetClassType] = []
    for item in raw_list:
        key = alias.get(str(item or "").strip().upper(), str(item or "").strip().upper())
        if key in _VALID_ASSETS and key not in out:
            out.append(key)  # type: ignore[arg-type]
    return out


class MacroAdvisorService:
    """Orchestrates live market scrapers, 2-stage Assets-vs-Fiat focus, 7 Sub-Agents, and existing page news."""

    @staticmethod
    def _is_valid_cached(data: Any) -> bool:
        if not isinstance(data, dict):
            return False
        if data.get("schema_version") != _SCHEMA_VERSION:
            return False
        reports = data.get("sub_agent_reports") or []
        focus = data.get("primary_focus_decision") or {}
        return (
            len(reports) >= 6
            and all(r.get("asset_class") in _VALID_ASSETS and "best_horizon" in r for r in reports)
            and any(r.get("asset_class") == "BTC_CRYPTO" for r in reports)
            and isinstance(focus.get("priority_1_group_decision"), dict)
            and isinstance(focus.get("priority_2_subclass_selection"), dict)
            and all("tier_1_score" in r and "upside_opportunity_score" in r for r in reports)
        )

    @staticmethod
    def _has_hermes_scores(data: Any) -> bool:
        """Verify at least one sub-agent carries non-zero Hermes weight and score."""
        if not isinstance(data, dict):
            return False
        return any(
            r.get("hermes_ai_score") is not None and int(r.get("hermes_weight_pct") or 0) > 0
            for r in (data.get("sub_agent_reports") or [])
            if isinstance(r, dict)
        )

    @staticmethod
    def _extract_age_seconds(data: Optional[Dict[str, Any]], now_ts: float) -> float:
        if not isinstance(data, dict):
            return float("inf")
        raw_ts = data.get("generated_at")
        if raw_ts:
            try:
                dt = datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds())
            except Exception:
                pass
        if _IN_MEM_ADVISOR is data and _IN_MEM_ADVISOR_TS > 0:
            return max(0.0, now_ts - _IN_MEM_ADVISOR_TS)
        return float("inf")

    async def _load_cached_advisor(self) -> Optional[Dict[str, Any]]:
        """Read valid advisor snapshot across L1 memory -> Redis -> persistent disk cache."""
        global _IN_MEM_ADVISOR, _IN_MEM_ADVISOR_TS, _LAST_HERMES_SYNTHESIS_TS
        now = time.time()

        if _IN_MEM_ADVISOR and self._is_valid_cached(_IN_MEM_ADVISOR):
            return _IN_MEM_ADVISOR

        try:
            from app.utils.redis import get_redis_client
            r = await get_redis_client()
            if r:
                raw = await r.get(_ADVISOR_CACHE_KEY)
                if raw:
                    data = json.loads(raw)
                    if self._is_valid_cached(data):
                        _IN_MEM_ADVISOR = data
                        age = self._extract_age_seconds(data, now)
                        _IN_MEM_ADVISOR_TS = now if age == float("inf") else max(0.0, now - age)
                        if data.get("engine_used") == "hermes-thinking-caveman":
                            _LAST_HERMES_SYNTHESIS_TS = max(_LAST_HERMES_SYNTHESIS_TS, _IN_MEM_ADVISOR_TS)
                        return data
        except Exception as exc:
            logger.debug(f"[MacroAdvisorService] Redis read skipped: {exc}")

        if _ADVISOR_DISK_PATH.exists() and _ADVISOR_DISK_PATH.is_file():
            try:
                disk_data = await read_json_async(_ADVISOR_DISK_PATH)
                if self._is_valid_cached(disk_data):
                    _IN_MEM_ADVISOR = disk_data
                    age = self._extract_age_seconds(disk_data, now)
                    _IN_MEM_ADVISOR_TS = now if age == float("inf") else max(0.0, now - age)
                    if disk_data.get("engine_used") == "hermes-thinking-caveman":
                        _LAST_HERMES_SYNTHESIS_TS = max(_LAST_HERMES_SYNTHESIS_TS, _IN_MEM_ADVISOR_TS)
                    return disk_data
            except Exception as exc:
                logger.debug(f"[MacroAdvisorService] Disk cache read error: {exc}")

        return None

    def _trigger_background_refresh(self, with_llm: bool, force_scrapers: bool = False) -> None:
        """Schedule deduplicated non-blocking SWR refresh so HTTP callers never stall."""
        global _ADVISOR_BG_TASK
        if _ADVISOR_BG_TASK is not None and not _ADVISOR_BG_TASK.done():
            return

        async def _run_bg_refresh() -> None:
            try:
                async with _get_advisor_build_lock():
                    payload = await self._build_advisor_payload(
                        force_refresh=force_scrapers,
                        skip_llm=not with_llm,
                    )
                    await self._persist_payload(payload)
                    logger.info(
                        f"[MacroAdvisorService] Background SWR refresh completed (engine={payload.engine_used}, force_scrapers={force_scrapers})"
                    )
            except Exception as exc:
                logger.warning(f"[MacroAdvisorService] Background SWR refresh failed: {exc}")

        try:
            _ADVISOR_BG_TASK = asyncio.create_task(_run_bg_refresh())
        except RuntimeError as exc:
            logger.debug(f"[MacroAdvisorService] Background task skipped (no running loop): {exc}")

    async def get_advisor_recommendation(
        self,
        force_refresh: bool = False,
        wait_for_llm: bool = False,
        use_team: bool = False,
    ) -> MacroAssetAdvisorResponse:
        """Return 2-stage primary focus verdict using instant SWR cache + non-blocking Hermes refresh.

        Only the scheduled job may pass `use_team`; one team run costs several AI sessions.
        """
        now = time.time()

        if not force_refresh:
            cached = await self._load_cached_advisor()
            if cached is not None:
                age = self._extract_age_seconds(cached, now)
                missing_hermes = not self._has_hermes_scores(cached)
                if age >= _ADVISOR_TELEMETRY_STALE_SECONDS or missing_hermes:
                    need_llm = (
                        age >= _ADVISOR_LLM_MAX_AGE_SECONDS
                        or missing_hermes
                        or (
                            cached.get("engine_used") != "hermes-thinking-caveman"
                            and (now - _LAST_HERMES_SYNTHESIS_TS) >= _ADVISOR_LLM_MAX_AGE_SECONDS
                        )
                    )
                    self._trigger_background_refresh(with_llm=need_llm, force_scrapers=True)
                return MacroAssetAdvisorResponse(**cached)

        async with _get_advisor_build_lock():
            skip_llm_now = not (force_refresh and wait_for_llm)
            payload = await self._build_advisor_payload(
                force_refresh=force_refresh,
                skip_llm=skip_llm_now,
                use_team=use_team,
            )
            await self._persist_payload(payload)

        if skip_llm_now and ((time.time() - _LAST_HERMES_SYNTHESIS_TS) >= 300 or not force_refresh):
            self._trigger_background_refresh(with_llm=True, force_scrapers=False)

        return payload

    async def refresh_telemetry_only(self) -> MacroAssetAdvisorResponse:
        """Fast 30-minute cron sync: updates live scrapers, technical scores, and news with zero LLM calls."""
        disk_valid = False
        if _ADVISOR_DISK_PATH.exists() and _ADVISOR_DISK_PATH.is_file():
            try:
                existing = await read_json_async(_ADVISOR_DISK_PATH)
                disk_valid = self._is_valid_cached(existing)
            except Exception:
                disk_valid = False

        if not disk_valid:
            return await self.get_advisor_recommendation(force_refresh=True, wait_for_llm=False)

        async with _get_advisor_build_lock():
            payload = await self._build_advisor_payload(force_refresh=False, skip_llm=True)
            await self._persist_payload(payload)
        return payload

    async def _persist_payload(self, payload: MacroAssetAdvisorResponse) -> None:
        global _IN_MEM_ADVISOR, _IN_MEM_ADVISOR_TS, _LAST_HERMES_SYNTHESIS_TS
        now = time.time()
        serialized = payload.model_dump()
        _IN_MEM_ADVISOR = serialized
        _IN_MEM_ADVISOR_TS = now
        if payload.engine_used == "hermes-thinking-caveman":
            _LAST_HERMES_SYNTHESIS_TS = now

        try:
            from app.utils.redis import get_redis_client
            r = await get_redis_client()
            if r:
                await r.set(_ADVISOR_CACHE_KEY, json.dumps(serialized), ex=_ADVISOR_REDIS_TTL_SECONDS)
        except Exception as exc:
            logger.debug(f"[MacroAdvisorService] Redis write skipped: {exc}")

        try:
            await write_json_atomic_async(_ADVISOR_DISK_PATH, serialized)
        except Exception as exc:
            logger.debug(f"[MacroAdvisorService] Disk cache write skipped: {exc}")

    async def _build_advisor_payload(
        self,
        force_refresh: bool = False,
        skip_llm: bool = False,
        use_team: bool = False,
    ) -> MacroAssetAdvisorResponse:
        from app.services.fundamental_service import FundamentalAIService
        from app.services.hermes_service import HermesService
        from app.services.macro_service import MacroService
        from app.services.market_data_service import MarketDataService
        from app.services.trading_council_service import TradingCouncilService
        from app.services.xau_service import XAUService

        fund_svc = FundamentalAIService()
        hermes_svc = HermesService()
        macro_svc = MacroService()
        xau_svc = XAUService()
        council_svc = TradingCouncilService()

        results = await asyncio.gather(
            hermes_svc.get_indonesian_macro_subagent(force_refresh=force_refresh),
            hermes_svc.get_us_macro_subagent(force_refresh=force_refresh),
            xau_svc.get_gold_intelligence(),
            macro_svc.get_commodities_charts("1D"),
            macro_svc.get_bonds_live_telemetry(),
            council_svc.get_upcoming_high_impact_events(limit=10),
            MarketDataService.get_daily_candles_for_indicators("IHSG"),
            MarketDataService.get_daily_candles_for_indicators("SPX"),
            MarketDataService.get_daily_candles_for_indicators("XAU"),
            MarketDataService.get_daily_candles_for_indicators("SILVER"),
            MarketDataService.get_daily_candles_for_indicators("BRENT"),
            MarketDataService.get_daily_candles_for_indicators("US10Y"),
            MarketDataService.get_daily_candles_for_indicators("USDIDR"),
            MarketDataService.get_daily_candles_for_indicators("DXY"),
            self._gather_categorized_news_buckets(),
            MarketDataService.get_daily_candles_for_indicators("BTC"),
            fund_svc.get_btc_fundamental(),
            return_exceptions=True,
        )

        idx_macro = results[0] if isinstance(results[0], dict) else {}
        us_macro = results[1] if isinstance(results[1], dict) else {}
        gold_intel = results[2] if isinstance(results[2], dict) else {}
        comm_charts = results[3] if isinstance(results[3], dict) else {}
        bonds_tel = results[4] if isinstance(results[4], dict) else {}
        cal_events = results[5] if isinstance(results[5], list) else []

        btc_bars = results[15] if isinstance(results[15], list) else []
        btc_intel = None if isinstance(results[16], Exception) else results[16]

        candle_map = {
            "IHSG": results[6] if isinstance(results[6], list) else [],
            "SPX": results[7] if isinstance(results[7], list) else [],
            "XAU": results[8] if isinstance(results[8], list) else [],
            "SILVER": results[9] if isinstance(results[9], list) else [],
            "BRENT": results[10] if isinstance(results[10], list) else [],
            "US10Y": results[11] if isinstance(results[11], list) else [],
            "USDIDR": results[12] if isinstance(results[12], list) else [],
            "DXY": results[13] if isinstance(results[13], list) else [],
            "BTC": btc_bars,
        }
        news_buckets = results[14] if isinstance(results[14], dict) else {cat: [] for cat in _VALID_NEWS_CATS}

        try:
            fx_cash_tel = await macro_svc.get_fx_cash_live_telemetry(bonds_telemetry=bonds_tel)
        except Exception as exc:
            logger.debug(f"[MacroAdvisorService] FX cash telemetry fallback: {exc}")
            fx_cash_tel = {}

        bias_hints = {
            "IHSG": str(idx_macro.get("stance_badge") or "NEUTRAL"),
            "SPX": str(us_macro.get("stance_badge") or "NEUTRAL"),
            "XAU": str(gold_intel.get("recommendation") or "NEUTRAL"),
            "SILVER": "NEUTRAL",
            "BRENT": "NEUTRAL",
            "US10Y": "NEUTRAL",
            "USDIDR": "NEUTRAL",
            "DXY": "NEUTRAL",
            "BTC": "NEUTRAL",
        }
        tech_map: Dict[str, Dict[str, Any]] = {
            sym: TechnicalIndicatorService.analyze_candles(bars, macro_bias=bias_hints[sym])
            for sym, bars in candle_map.items()
        }

        current_vs_forecast = self._build_current_vs_forecast(
            idx_macro, us_macro, comm_charts, cal_events, gold_intel, bonds_tel, fx_cash_tel
        )
        baseline_reports = self._build_baseline_subagent_reports(
            idx_macro,
            us_macro,
            gold_intel,
            comm_charts,
            bonds_tel,
            fx_cash_tel,
            tech_map,
            news_buckets,
            btc_intel=btc_intel,
            btc_bars=btc_bars,
        )
        baseline_fx_verdict = self._build_baseline_fx_verdict(fx_cash_tel, tech_map)
        baseline_focus = self._derive_primary_focus_decision(baseline_reports)
        baseline_digests = self._build_baseline_news_digests(news_buckets)
        baseline_st, baseline_lt = self._derive_baseline_horizons(baseline_reports, current_vs_forecast)

        engine_used = "objective-topdown-telemetry"
        macro_regime = self._derive_regime_code(baseline_reports)
        regime_id, regime_en = self._derive_regime_labels(baseline_reports)
        news_syn_id = self._default_macro_news_synthesis(idx_macro, us_macro, baseline_digests, lang="id")
        news_syn_en = self._default_macro_news_synthesis(idx_macro, us_macro, baseline_digests, lang="en")

        asset_cal_weights: Dict[str, float] = {}
        active_lessons: List[Dict[str, Any]] = []
        active_lesson_ids: List[int] = []
        try:
            from app.services.rl_calibration_service import RLCalibrationService
            rl_contexts = await asyncio.gather(
                *[
                    RLCalibrationService.get_calibration_context("MACRO_ADVISOR", r.asset_class, macro_regime)
                    for r in baseline_reports
                ],
                return_exceptions=True,
            )
            seen_lid: set[int] = set()
            for r, r_ctx in zip(baseline_reports, rl_contexts):
                if isinstance(r_ctx, dict):
                    asset_cal_weights[r.asset_class] = float((r_ctx.get("calibration") or {}).get("weight", _HERMES_SCORE_WEIGHT))
                    for l_item in (r_ctx.get("lessons") or [])[:3]:
                        lid = int(l_item.get("id") or 0)
                        if lid and lid not in seen_lid:
                            seen_lid.add(lid)
                            active_lesson_ids.append(lid)
                            active_lessons.append(l_item)
        except Exception as rl_err:
            logger.debug(f"[MacroAdvisorService] RL calibration context lookup skipped: {rl_err}")

        prev_snapshot = await self._load_cached_advisor()
        qdrant_recaps: List[str] = []
        try:
            from app.services.rag_knowledge_service import RAGKnowledgeService
            qdrant_recaps = await RAGKnowledgeService.query_sector_recap_context(
                "weekly monthly sector performance invest vs hold cash",
                top_k=8,
            )
        except Exception as rec_err:
            logger.debug(f"[MacroAdvisorService] Qdrant recap query skipped: {rec_err}")

        used_hermes_verdict = False
        carried_hermes = False
        hermes_verdict_res: Any = None
        expert_prompt = self._build_expert_prompt(
            idx_macro,
            us_macro,
            current_vs_forecast,
            baseline_reports,
            baseline_focus,
            baseline_fx_verdict,
            news_buckets,
            rl_lessons=active_lessons[:5],
            qdrant_recaps=qdrant_recaps,
        )
        team_result = await (self._run_advisor_team(expert_prompt) if use_team else load_team_result("advisor"))
        if team_result:
            hermes_verdict_res = team_result.data

        if not skip_llm:
            llm_calls = [self._invoke_hermes_news_classifier(hermes_svc, news_buckets, current_vs_forecast)]
            if not team_result:
                llm_calls.append(self._invoke_hermes_expert_decision(hermes_svc, expert_prompt))
            hermes_news_res, *single_verdict = await asyncio.gather(*llm_calls, return_exceptions=True)
            if single_verdict:
                hermes_verdict_res = single_verdict[0]

            if isinstance(hermes_news_res, dict) and hermes_news_res:
                self._merge_hermes_news_digests(baseline_digests, hermes_news_res)
                if hermes_news_res.get("macro_news_synthesis_id"):
                    news_syn_id = _sanitize_text(hermes_news_res["macro_news_synthesis_id"])
                if hermes_news_res.get("macro_news_synthesis_en"):
                    news_syn_en = _sanitize_text(hermes_news_res["macro_news_synthesis_en"])

        can_carry_previous = bool(
            skip_llm
            and prev_snapshot
            and self._has_hermes_scores(prev_snapshot)
            and self._extract_age_seconds(prev_snapshot, time.time()) < _ADVISOR_LLM_MAX_AGE_SECONDS
        )
        if can_carry_previous:
            if prev_snapshot.get("macro_news_synthesis_id"):
                news_syn_id = _sanitize_text(prev_snapshot["macro_news_synthesis_id"])
            if prev_snapshot.get("macro_news_synthesis_en"):
                news_syn_en = _sanitize_text(prev_snapshot["macro_news_synthesis_en"])

        if isinstance(hermes_verdict_res, dict) and hermes_verdict_res:
            used_hermes_verdict = True
            if hermes_verdict_res.get("macro_regime_label_id"):
                regime_id = _sanitize_text(hermes_verdict_res["macro_regime_label_id"])
            if hermes_verdict_res.get("macro_regime_label_en"):
                regime_en = _sanitize_text(hermes_verdict_res["macro_regime_label_en"])
            self._merge_hermes_subagent_updates(baseline_reports, hermes_verdict_res.get("sub_agents"))
            self._sync_decisions_with_scores(baseline_reports, calibrated_weights=asset_cal_weights)
            baseline_focus = self._derive_primary_focus_decision(
                baseline_reports, hermes_override=hermes_verdict_res.get("primary_focus_decision")
            )
            baseline_fx_verdict = self._merge_fx_verdict(baseline_fx_verdict, hermes_verdict_res.get("fx_saving_verdict"))
        elif can_carry_previous:
            # Carry forward recent Hermes scores & thesis on 30m telemetry runs so 50/50 weights never flip to 100/0.
            prev_by_cls = {
                str(r.get("asset_class")): r
                for r in (prev_snapshot.get("sub_agent_reports") or [])
                if isinstance(r, dict) and r.get("asset_class")
            }
            for rep in baseline_reports:
                pr = prev_by_cls.get(rep.asset_class)
                if pr and pr.get("hermes_ai_score") is not None:
                    rep.hermes_ai_score = _clamp_score(float(pr["hermes_ai_score"]))
                    if pr.get("forecast_outlook_id"):
                        rep.forecast_outlook_id = _sanitize_text(pr["forecast_outlook_id"])
                    if pr.get("forecast_outlook_en"):
                        rep.forecast_outlook_en = _sanitize_text(pr["forecast_outlook_en"])
            if isinstance(prev_snapshot.get("fx_saving_verdict"), dict):
                baseline_fx_verdict = self._merge_fx_verdict(baseline_fx_verdict, prev_snapshot["fx_saving_verdict"])
            carried_hermes = True

        self._sync_decisions_with_scores(baseline_reports, calibrated_weights=asset_cal_weights)
        hermes_focus_payload = (
            hermes_verdict_res.get("primary_focus_decision")
            if isinstance(hermes_verdict_res, dict)
            else (prev_snapshot.get("primary_focus_decision") if carried_hermes and isinstance(prev_snapshot, dict) else None)
        )
        if not used_hermes_verdict:
            baseline_focus = self._derive_primary_focus_decision(
                baseline_reports, hermes_override=hermes_focus_payload
            )

        baseline_focus, stability_state = self._apply_home_stability(
            baseline_reports,
            baseline_focus,
            prev_snapshot=prev_snapshot,
            calibrated_weights=asset_cal_weights,
            hermes_override=hermes_focus_payload,
        )

        # Recompute macro regime & horizons strictly from stabilized sub-agents so the full payload agrees.
        macro_regime = self._derive_regime_code(baseline_reports)
        if not used_hermes_verdict and not carried_hermes:
            regime_id, regime_en = self._derive_regime_labels(baseline_reports)
        elif carried_hermes and isinstance(prev_snapshot, dict):
            if prev_snapshot.get("macro_regime_label_id"):
                regime_id = _sanitize_text(prev_snapshot["macro_regime_label_id"])
            if prev_snapshot.get("macro_regime_label_en"):
                regime_en = _sanitize_text(prev_snapshot["macro_regime_label_en"])
        baseline_st, baseline_lt = self._derive_baseline_horizons(baseline_reports, current_vs_forecast)
        if isinstance(hermes_verdict_res, dict):
            baseline_st = self._merge_horizon(baseline_st, hermes_verdict_res.get("short_term_decision"))
            baseline_lt = self._merge_horizon(baseline_lt, hermes_verdict_res.get("long_term_decision"))

        # A saved team result was already recorded by the job that produced it.
        if used_hermes_verdict and (use_team or not team_result):
            try:
                from app.services.rl_calibration_service import RLCalibrationService
                sym_map = {
                    "IDX_EQUITIES": "IHSG",
                    "US_EQUITIES": "SPX",
                    "GOLD_SILVER": "XAU",
                    # "BONDS": "US10Y",
                    "BTC_CRYPTO": "BTC",
                    "CASH_USD": "USDIDR",
                    "CASH_IDR": "USDIDR",
                }
                for rep in baseline_reports:
                    bm = sym_map.get(rep.asset_class, rep.benchmark_ticker)
                    pts = (candle_map.get(bm) or [])
                    entry_px = float(pts[-1].get("close") or 0.0) if pts else 0.0
                    if entry_px > 0:
                        await RLCalibrationService.record_prediction_tickets(
                            scope="MACRO_ADVISOR",
                            asset_or_ticker=rep.asset_class,
                            benchmark_symbol=bm,
                            macro_regime=macro_regime,
                            action=rep.best_horizon_decision,
                            quant_score=rep.quant_score,
                            hermes_score=rep.hermes_ai_score,
                            blended_score=rep.best_horizon_score,
                            applied_weight=float(rep.hermes_weight_pct or 30) / 100.0,
                            entry_price=entry_px,
                            active_lesson_ids=active_lesson_ids[:5],
                            catalyst_summary=rep.newbie_action_en or rep.reasoning_en,
                        )
            except Exception as rl_rec_err:
                logger.debug(f"[MacroAdvisorService] RL outcome recording skipped: {rl_rec_err}")

        # Sort reports with chosen_group first, descending by highest-horizon score & upside
        chosen_grp = baseline_focus.priority_1_group_decision.chosen_group
        baseline_reports.sort(
            key=lambda r: (0 if r.asset_group == chosen_grp else 1, -r.best_horizon_score, -r.upside_opportunity_score, -r.top_down_score)
        )

        if used_hermes_verdict or (carried_hermes and self._has_hermes_scores({"sub_agent_reports": [r.model_dump() for r in baseline_reports]})):
            engine_used = "hermes-thinking-caveman"

        return MacroAssetAdvisorResponse(
            schema_version=_SCHEMA_VERSION,
            status="ok",
            primary_focus_decision=baseline_focus,
            macro_regime=macro_regime,
            macro_regime_label_id=regime_id,
            macro_regime_label_en=regime_en,
            macro_news_synthesis_id=news_syn_id,
            macro_news_synthesis_en=news_syn_en,
            current_vs_forecast=current_vs_forecast,
            fx_saving_verdict=baseline_fx_verdict,
            short_term_decision=baseline_st,
            long_term_decision=baseline_lt,
            sub_agent_reports=baseline_reports,
            categorized_news_digests=baseline_digests,
            stability_state=stability_state,
            agent_team=team_result.public_summary() if team_result else None,
            engine_used=engine_used,
            generated_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        )

    @staticmethod
    def _compute_upside_opportunity(
        asset_group: AssetGroupType,
        t1: int,
        t2: int,
        t3: int,
        tech: TechnicalSignalSummary,
    ) -> int:
        """Compute deterministic 0-100 upside opportunity score from macro + yield + risk/reward headroom."""
        base = 0.40 * t1 + 0.30 * t2 + 0.30 * t3

        # Measure fresh resistance upside headroom vs distance to support
        px = 0.0
        if tech.nearest_fresh_support and tech.nearest_fresh_resistance:
            sup = float(tech.nearest_fresh_support)
            res = float(tech.nearest_fresh_resistance)
            if res > sup > 0:
                mid_est = sup * (1.0 + max(0.0, (tech.rsi_14 - 30.0) / 45.0) * (res - sup) / sup)
                px = mid_est
                upside_room = (res - px) / max(px, 1e-6)
                downside_risk = max(0.005, (px - sup) / max(px, 1e-6))
                rr_ratio = upside_room / downside_risk
                if rr_ratio >= 1.8:
                    base += 10.0
                elif rr_ratio >= 1.1:
                    base += 4.0
                elif rr_ratio < 0.6:
                    base -= 10.0

        # Penalize stretched rallies (overbought limits near-term upside)
        if tech.is_extreme_high or tech.rsi_14 >= 72.0:
            base -= 14.0
        elif asset_group == "ASSETS" and 38.0 <= tech.rsi_14 <= 56.0 and "BEARISH" not in tech.smc_bias.upper():
            base += 7.0

        if "BULLISH" in tech.smc_bias.upper():
            base += 6.0
        elif "BEARISH" in tech.smc_bias.upper():
            base -= 9.0

        return _clamp_score(base)

    @staticmethod
    def _sync_decisions_with_scores(
        reports: List[AssetClassSubAgentReport],
        calibrated_weights: Optional[Dict[str, float]] = None,
        prev_actions: Optional[Dict[str, Dict[str, str]]] = None,
    ) -> None:
        """Enforce ASSETS vs FIAT decision rules across horizons, applying hysteresis when prior actions exist."""
        for rep in reports:
            rep.asset_group = _ASSET_GROUP_MAP.get(rep.asset_class, "ASSETS")
            rep.target_route = _TARGET_ROUTE_MAP.get(rep.asset_class, "/terminal/macro")
            if getattr(rep, "_correction_cap", False) and rep.tier_3_score >= 60:
                rep.tier_3_score = max(48, rep.tier_3_score - 6)
            raw_top_down = _clamp_score(
                round(0.40 * rep.tier_1_score + 0.30 * rep.tier_2_score + 0.30 * rep.tier_3_score)
            )
            rep.short_term_score = _clamp_score(
                round(0.15 * rep.tier_1_score + 0.30 * rep.tier_2_score + 0.55 * rep.tier_3_score)
            )
            raw_long_term = _clamp_score(
                round(0.50 * rep.tier_1_score + 0.35 * rep.tier_2_score + 0.15 * rep.tier_3_score)
            )
            rep.long_term_score = raw_long_term
            rep.upside_opportunity_score = MacroAdvisorService._compute_upside_opportunity(
                rep.asset_group,
                rep.tier_1_score,
                rep.tier_2_score,
                rep.tier_3_score,
                rep.technical_summary,
            )

            raw_best = rep.short_term_score if rep.short_term_score >= raw_long_term else raw_long_term
            rep.best_horizon = "SHORT_TERM" if rep.short_term_score >= raw_long_term else "LONG_TERM"
            rep.quant_score = raw_best

            eff_weight = float((calibrated_weights or {}).get(rep.asset_class, _HERMES_SCORE_WEIGHT))
            blended_best, weight_pct = _blend_quant_and_hermes(raw_best, rep.hermes_ai_score, weight=eff_weight)
            blended_top, _ = _blend_quant_and_hermes(raw_top_down, rep.hermes_ai_score, weight=eff_weight)
            rep.best_horizon_score = blended_best
            rep.top_down_score = blended_top
            rep.hermes_weight_pct = weight_pct

            p_acts = (prev_actions or {}).get(rep.asset_class) or {}
            _, idx_act = _stabilize_action_with_hysteresis(rep.asset_group, rep.top_down_score, p_acts.get("index"))
            _, st_act = _stabilize_action_with_hysteresis(rep.asset_group, rep.short_term_score, p_acts.get("short_term"))
            _, lt_act = _stabilize_action_with_hysteresis(rep.asset_group, rep.long_term_score, p_acts.get("long_term"))
            best_health, best_act = _stabilize_action_with_hysteresis(rep.asset_group, rep.best_horizon_score, p_acts.get("best"))
            if rep.asset_group == "ASSETS" and rep.tier_3_score < 48 and best_act == "BUY":
                best_act = "ACCUMULATION"
            if rep.asset_group == "ASSETS" and rep.tier_3_score < 48 and st_act == "BUY":
                st_act = "ACCUMULATION"

            rep.best_horizon_decision = best_act
            rep.health_label = _clean_label(best_health)
            rep.index_decision = idx_act
            rep.short_term_decision = st_act
            rep.long_term_decision = lt_act
            if rep.hermes_ai_score is not None and weight_pct > 0:
                rep.score_breakdown_note = (
                    f"Makro {rep.tier_1_score} · Sektor {rep.tier_2_score} · Teknikal {rep.tier_3_score} "
                    f"· Quant {raw_best} ({100 - weight_pct}%) + AI {rep.hermes_ai_score} ({weight_pct}%)"
                )
            else:
                rep.score_breakdown_note = (
                    f"Makro {rep.tier_1_score} · Sektor {rep.tier_2_score} · Teknikal {rep.tier_3_score} · Upside {rep.upside_opportunity_score}"
                )
            rep.leading_drivers = [_clean_label(x) for x in rep.leading_drivers]
            rep.risk_factors = [_clean_label(x) for x in rep.risk_factors]

    @staticmethod
    def _derive_primary_focus_decision(
        reports: List[AssetClassSubAgentReport],
        hermes_override: Optional[Dict[str, Any]] = None,
        forced_group: Optional[AssetGroupType] = None,
        forced_winner: Optional[str] = None,
    ) -> PrimaryFocusDecision:
        """Stage 1: Decide ASSETS vs FIAT first. Stage 2: Pick best sub-class by highest horizon score."""
        assets = [r for r in reports if r.asset_group == "ASSETS"]
        fiats = [r for r in reports if r.asset_group == "FIAT"]

        def _composite_rank(r: AssetClassSubAgentReport) -> float:
            return 0.45 * r.best_horizon_score + 0.35 * r.upside_opportunity_score + 0.20 * r.tier_1_score

        best_asset = max(assets, key=lambda r: (r.best_horizon_score, _composite_rank(r)))
        best_fiat = max(fiats, key=lambda r: (r.best_horizon_score, r.upside_opportunity_score))

        top3_assets = sorted(assets, key=lambda r: r.best_horizon_score, reverse=True)[:3]
        assets_avg = round(sum(r.upside_opportunity_score for r in top3_assets) / max(1, len(top3_assets)))
        assets_peak = round(0.55 * best_asset.best_horizon_score + 0.45 * best_asset.upside_opportunity_score)
        fiat_peak = round(0.65 * best_fiat.best_horizon_score + 0.35 * best_fiat.upside_opportunity_score)

        # Objective Priority-1 Gate: Choose ASSETS if top asset is actionable (>= 60) or beats FIAT safety; otherwise FIAT
        chosen_group: AssetGroupType = (
            "ASSETS"
            if (best_asset.best_horizon_score >= 60 and assets_peak >= fiat_peak - 3) or (assets_peak > fiat_peak + 4)
            else "FIAT"
        )

        # Allow Hermes group override up to 8 pts composite margin so Hermes leads close Invest-vs-Hold decisions.
        if forced_group in ("ASSETS", "FIAT"):
            chosen_group = forced_group
        elif isinstance(hermes_override, dict):
            p1 = hermes_override.get("priority_1_group_decision") or hermes_override
            cand_grp = str(p1.get("chosen_group") or "").upper().strip()
            if cand_grp in ("ASSETS", "FIAT") and abs(assets_peak - fiat_peak) <= 8:
                chosen_group = cand_grp  # type: ignore[assignment]

        # Priority-2 Selection: Pick winner strictly inside chosen_group
        group_pool = assets if chosen_group == "ASSETS" else fiats
        winner = max(group_pool, key=lambda r: (r.best_horizon_score, _composite_rank(r)))

        if forced_winner:
            forced_rep = next((r for r in group_pool if r.asset_class == forced_winner), None)
            if forced_rep:
                winner = forced_rep
        elif isinstance(hermes_override, dict):
            p2 = hermes_override.get("priority_2_subclass_selection") or hermes_override
            cand_cls = str(p2.get("chosen_asset_class") or "").upper().strip()
            match_rep = next((r for r in group_pool if r.asset_class == cand_cls), None)
            if match_rep and abs(_composite_rank(match_rep) - _composite_rank(winner)) <= 8.0:
                winner = match_rep

        macro_align = "SEHAT" if winner.tier_1_score >= 62 else ("MODERAT" if winner.tier_1_score >= 46 else "TERTEKAN")
        tech_align = _clean_label(winner.technical_summary.smc_bias)

        if chosen_group == "ASSETS":
            def_grp_id = f"Prioritaskan kelompok Assets di atas Fiat karena potensi imbal hasil dan dukungan kondisi ekonomi paling menonjol pada {winner.display_name_id}."
            def_grp_en = f"Prioritize Assets over Fiat as growth potential and macro alignment currently favor {winner.display_name_en}."
        else:
            def_grp_id = f"Prioritaskan kelompok Fiat di atas Assets: pasar berisiko masih tertekan sehingga menjaga dana di {winner.display_name_id} memberi perlindungan lebih baik."
            def_grp_en = f"Prioritize Fiat over Assets: holding liquidity in {winner.display_name_en} protects your money until market conditions improve."

        win_h_label = "Short-Term" if winner.best_horizon == "SHORT_TERM" else "Long-Term"
        def_sub_id = f"Fokus terbaik pada horizon {win_h_label}: {winner.display_name_id} dengan sinyal aksi {winner.best_horizon_decision.replace('_', ' ')}."
        def_sub_en = f"Strongest {win_h_label} outlook: {winner.display_name_en} with {winner.best_horizon_decision.replace('_', ' ')} signal."

        # Keep Hermes prose only when its selected group/class matches the final stabilized decision.
        if isinstance(hermes_override, dict):
            p1 = hermes_override.get("priority_1_group_decision") or {}
            p2 = hermes_override.get("priority_2_subclass_selection") or {}
            llm_grp = str(p1.get("chosen_group") or "").upper().strip()
            llm_cls = str(p2.get("chosen_asset_class") or "").upper().strip()
            if not llm_grp or llm_grp == chosen_group:
                if p1.get("group_rationale_id"):
                    def_grp_id = _sanitize_text(p1["group_rationale_id"])
                if p1.get("group_rationale_en"):
                    def_grp_en = _sanitize_text(p1["group_rationale_en"])
            if not llm_cls or llm_cls == winner.asset_class:
                if p2.get("subclass_rationale_id"):
                    def_sub_id = _sanitize_text(p2["subclass_rationale_id"])
                if p2.get("subclass_rationale_en"):
                    def_sub_en = _sanitize_text(p2["subclass_rationale_en"])

        fiat_win_alt: Optional[FiatAssetAlternative] = None
        if chosen_group == "FIAT" and assets:
            alt = best_asset
            alt_h_label = "Short-Term" if alt.best_horizon == "SHORT_TERM" else "Long-Term"
            fiat_win_alt = FiatAssetAlternative(
                asset_class=alt.asset_class,
                display_name_id=alt.display_name_id,
                display_name_en=alt.display_name_en,
                benchmark_ticker=alt.benchmark_ticker,
                best_horizon=alt.best_horizon,
                action=alt.best_horizon_decision,
                score=alt.best_horizon_score,
                target_route=alt.target_route,
                rationale_id=_sanitize_text(
                    f"Jika tetap ingin berinvestasi saat kas unggul, {alt.display_name_id} ({alt_h_label}) memiliki skor tertinggi di aset. {alt.forecast_outlook_id or alt.newbie_action_id}"
                ),
                rationale_en=_sanitize_text(
                    f"If you still want asset exposure while cash leads, {alt.display_name_en} ({alt_h_label}) holds the highest asset score. {alt.forecast_outlook_en or alt.newbie_action_en}"
                ),
            )

        hold_fiats = [f.asset_class for f in fiats if f.best_horizon_decision == "HOLD"]
        invest_fiats = [f.asset_class for f in fiats if f.best_horizon_decision == "INVEST"]

        return PrimaryFocusDecision(
            priority_1_group_decision=GroupPriorityDecision(
                chosen_group=chosen_group,
                assets_upside_opportunity_score=_clamp_score(assets_peak),
                fiat_safety_carry_score=_clamp_score(fiat_peak),
                macro_alignment=macro_align,
                technical_alignment=tech_align,
                group_rationale_id=def_grp_id,
                group_rationale_en=def_grp_en,
            ),
            priority_2_subclass_selection=SubclassPrioritySelection(
                chosen_asset_class=winner.asset_class,
                chosen_display_name_id=winner.display_name_id,
                chosen_display_name_en=winner.display_name_en,
                chosen_horizon=winner.best_horizon,
                chosen_action=winner.best_horizon_decision,
                chosen_score=winner.best_horizon_score,
                upside_opportunity_score=winner.upside_opportunity_score,
                macro_score=winner.tier_1_score,
                technical_score=winner.tier_3_score,
                target_route=winner.target_route,
                subclass_rationale_id=def_sub_id,
                subclass_rationale_en=def_sub_en,
            ),
            asset_alternative_when_fiat_wins=fiat_win_alt,
            fiat_liquidity_action={
                "preferred_currency": best_fiat.asset_class.replace("CASH_", ""),
                "hold_currencies": hold_fiats,
                "invest_currencies": invest_fiats,
                "assets_avg_upside": assets_avg,
            },
        )

    @staticmethod
    def _apply_home_stability(
        reports: List[AssetClassSubAgentReport],
        candidate_focus: PrimaryFocusDecision,
        *,
        prev_snapshot: Optional[Dict[str, Any]],
        calibrated_weights: Optional[Dict[str, float]] = None,
        hermes_override: Optional[Dict[str, Any]] = None,
    ) -> Tuple[PrimaryFocusDecision, Dict[str, Any]]:
        """Smooth sub-agent scores with adaptive EMA, apply hysteresis, and guard Priority 1/2 against flip-flops."""
        if not isinstance(prev_snapshot, dict) or not prev_snapshot.get("sub_agent_reports"):
            return candidate_focus, {
                "pending_group": None,
                "pending_group_streak": 0,
                "pending_winner": None,
                "pending_winner_streak": 0,
            }

        prev_reports: Dict[str, Dict[str, Any]] = {
            str(r.get("asset_class") or ""): r
            for r in prev_snapshot.get("sub_agent_reports", [])
            if isinstance(r, dict) and r.get("asset_class")
        }
        prev_actions: Dict[str, Dict[str, str]] = {}
        pre_sync_actions = {r.asset_class: r.best_horizon_decision for r in reports}

        for rep in reports:
            prev_r = prev_reports.get(rep.asset_class)
            if not prev_r:
                continue
            for field_name in ("tier_1_score", "tier_2_score", "tier_3_score"):
                curr_v = int(getattr(rep, field_name))
                prev_raw = prev_r.get(field_name)
                if prev_raw is not None:
                    prev_v = int(prev_raw)
                    # Dampen sub-10pt micro-noise while bypassing instantly on macro shocks (>= 10 pts).
                    if abs(curr_v - prev_v) < 10:
                        setattr(rep, field_name, _clamp_score(round(0.65 * curr_v + 0.35 * prev_v)))
            prev_actions[rep.asset_class] = {
                "best": str(prev_r.get("best_horizon_decision") or ""),
                "index": str(prev_r.get("index_decision") or ""),
                "short_term": str(prev_r.get("short_term_decision") or ""),
                "long_term": str(prev_r.get("long_term_decision") or ""),
            }

        MacroAdvisorService._sync_decisions_with_scores(
            reports,
            calibrated_weights=calibrated_weights,
            prev_actions=prev_actions,
        )
        for rep in reports:
            if rep.best_horizon_decision != pre_sync_actions.get(rep.asset_class):
                act_id, act_en = MacroAdvisorService._blunt_action_copy(
                    rep.display_name_id,
                    rep.display_name_en,
                    rep.best_horizon_decision,
                    rep.best_horizon_score,
                    rep.upside_opportunity_score,
                    rep.tier_3_instrument_id,
                )
                rep.newbie_action_id = _sanitize_text(act_id)
                rep.newbie_action_en = _sanitize_text(act_en)

        stabilized_cand = MacroAdvisorService._derive_primary_focus_decision(
            reports, hermes_override=hermes_override
        )
        prev_focus = prev_snapshot.get("primary_focus_decision") or {}
        prev_group = str((prev_focus.get("priority_1_group_decision") or {}).get("chosen_group") or "").upper()
        prev_winner = str((prev_focus.get("priority_2_subclass_selection") or {}).get("chosen_asset_class") or "").upper()
        prev_state = prev_snapshot.get("stability_state") or {}

        cand_group = stabilized_cand.priority_1_group_decision.chosen_group
        a_peak = stabilized_cand.priority_1_group_decision.assets_upside_opportunity_score
        f_peak = stabilized_cand.priority_1_group_decision.fiat_safety_carry_score

        final_group: AssetGroupType = cand_group
        next_pending_grp: Optional[str] = None
        next_pending_grp_streak = 0

        if prev_group in ("ASSETS", "FIAT") and cand_group != prev_group:
            assets_pool = [r for r in reports if r.asset_group == "ASSETS"]
            fiats_pool = [r for r in reports if r.asset_group == "FIAT"]
            inc_best = max(assets_pool if prev_group == "ASSETS" else fiats_pool, key=lambda r: r.best_horizon_score)
            grp_lead = (a_peak - f_peak) if cand_group == "ASSETS" else (f_peak - a_peak)

            if grp_lead >= 10 or inc_best.best_horizon_score < 52:
                final_group = cand_group
            elif grp_lead < 5:
                final_group = prev_group  # type: ignore[assignment]
            else:
                streak = int(prev_state.get("pending_group_streak") or 0) + 1 if prev_state.get("pending_group") == cand_group else 1
                if streak >= 2:
                    final_group = cand_group
                else:
                    final_group = prev_group  # type: ignore[assignment]
                    next_pending_grp = cand_group
                    next_pending_grp_streak = streak

        def _composite_rank(r: AssetClassSubAgentReport) -> float:
            return 0.45 * r.best_horizon_score + 0.35 * r.upside_opportunity_score + 0.20 * r.tier_1_score

        group_pool = [r for r in reports if r.asset_group == final_group]
        cand_winner_rep = max(group_pool, key=lambda r: (r.best_horizon_score, _composite_rank(r)))
        if final_group == stabilized_cand.priority_1_group_decision.chosen_group:
            cand_win_match = next(
                (r for r in group_pool if r.asset_class == stabilized_cand.priority_2_subclass_selection.chosen_asset_class),
                None,
            )
            if cand_win_match:
                cand_winner_rep = cand_win_match

        final_winner = cand_winner_rep.asset_class
        next_pending_win: Optional[str] = None
        next_pending_win_streak = 0

        inc_winner_rep = next((r for r in group_pool if r.asset_class == prev_winner), None)
        if inc_winner_rep and inc_winner_rep.asset_class != cand_winner_rep.asset_class:
            winner_lead = _composite_rank(cand_winner_rep) - _composite_rank(inc_winner_rep)
            if winner_lead >= 10.0 or inc_winner_rep.best_horizon_score < 52:
                final_winner = cand_winner_rep.asset_class
            elif winner_lead < 5.0:
                final_winner = inc_winner_rep.asset_class
            else:
                w_streak = int(prev_state.get("pending_winner_streak") or 0) + 1 if prev_state.get("pending_winner") == cand_winner_rep.asset_class else 1
                if w_streak >= 2:
                    final_winner = cand_winner_rep.asset_class
                else:
                    final_winner = inc_winner_rep.asset_class
                    next_pending_win = cand_winner_rep.asset_class
                    next_pending_win_streak = w_streak

        final_focus = MacroAdvisorService._derive_primary_focus_decision(
            reports,
            hermes_override=hermes_override,
            forced_group=final_group,
            forced_winner=final_winner,
        )
        return final_focus, {
            "pending_group": next_pending_grp,
            "pending_group_streak": next_pending_grp_streak,
            "pending_winner": next_pending_win,
            "pending_winner_streak": next_pending_win_streak,
        }

    @staticmethod
    def _derive_regime_code(reports: List[AssetClassSubAgentReport]) -> str:
        buys = sum(1 for r in reports if r.asset_group == "ASSETS" and r.index_decision in ("BUY", "ACCUMULATION"))
        warns = sum(1 for r in reports if r.asset_group == "ASSETS" and r.index_decision in ("WAIT_AND_SEE", "BE_CAREFUL", "SELL"))
        if warns >= 3:
            return "DEFENSIVE PRESERVATION"
        if buys >= 3:
            return "BROAD EXPANSION"
        return "SELECTIVE ALLOCATION"

    @staticmethod
    def _derive_regime_labels(reports: List[AssetClassSubAgentReport]) -> Tuple[str, str]:
        buys = sum(1 for r in reports if r.asset_group == "ASSETS" and r.index_decision in ("BUY", "ACCUMULATION"))
        warns = sum(1 for r in reports if r.asset_group == "ASSETS" and r.index_decision in ("WAIT_AND_SEE", "BE_CAREFUL", "SELL"))
        if warns >= 3:
            return "Seleksi Ketat & Proteksi Modal", "Strict Defense & Capital Preservation"
        if buys >= 3:
            return "Ekspansi Terdukung Data", "Data-Backed Expansion"
        return "Alokasi Selektif Lintas Kelas", "Selective Multi-Class Allocation"

    async def _gather_categorized_news_buckets(self) -> Dict[str, List[CategorizedNewsItem]]:
        """Pull directly from existing page feeds/caches and strip underscores from all source names."""
        from app.routers.news import _get_macro_items_from_cache
        from app.scrapers.gold_news_scraper import GoldNewsScraper
        from app.services.crypto_service import CryptoIntelligenceService
        from app.services.idx_stock_service import IDXStockService
        from app.services.sector_service import SectorIntelligenceService
        from app.services.us_stock_service import USStockService

        buckets: Dict[str, List[CategorizedNewsItem]] = {cat: [] for cat in _VALID_NEWS_CATS}
        seen_token_sets: Dict[str, List[tuple[set[str], int]]] = {cat: [] for cat in _VALID_NEWS_CATS}

        def _source_tier(source_str: str) -> int:
            low_s = str(source_str or "").lower()
            if any(k in low_s for k in ("fed", "bank indonesia", "bi", "bps", "ojk", "bei", "idx", "bls", "treasury")):
                return 1
            if any(k in low_s for k in ("reuters", "bloomberg", "wsj", "financial times", "kontan", "bisnis", "cnbc")):
                return 2
            if any(k in low_s for k in ("marketwatch", "kitco", "coindesk", "idn", "investor", "gold wire")):
                return 3
            return 4

        def _title_tokens(txt: str) -> set[str]:
            return {w for w in re.findall(r"[a-z0-9]{3,}", txt.lower()) if w not in ("the", "and", "for", "with", "dari", "yang", "dan", "ini")}

        def _add(cat: str, title: str, source: str, url: str = "", pub: str = "", impact: str = "MEDIUM") -> None:
            clean_t = str(title or "").strip()
            if not clean_t:
                return
            toks = _title_tokens(clean_t)
            tier = _source_tier(source)
            # Jaccard title deduplication (>= 0.60) prevents repeated syndicated headlines inflating conviction
            for idx_ex, (ex_toks, ex_tier) in enumerate(seen_token_sets[cat]):
                union_len = len(toks | ex_toks)
                if union_len > 0 and (len(toks & ex_toks) / union_len) >= 0.60:
                    if tier < ex_tier and idx_ex < len(buckets[cat]):
                        clean_src = _clean_label(source) or "Market Feed"
                        buckets[cat][idx_ex] = CategorizedNewsItem(
                            title=clean_t,
                            source=clean_src,
                            url=str(url or "").strip(),
                            published_at=str(pub or "").strip(),
                            sentiment="NEUTRAL",
                            impact="HIGH" if tier == 1 else impact,
                        )
                        seen_token_sets[cat][idx_ex] = (toks, tier)
                    return
            if len(buckets[cat]) >= 8:
                return
            seen_token_sets[cat].append((toks, tier))
            clean_src = _clean_label(source) or "Market Feed"
            buckets[cat].append(
                CategorizedNewsItem(
                    title=clean_t,
                    source=clean_src,
                    url=str(url or "").strip(),
                    published_at=str(pub or "").strip(),
                    sentiment="NEUTRAL",
                    impact="HIGH" if tier == 1 else impact,
                )
            )

        def _route_by_text(title: str, source: str, url: str = "", pub: str = "", default_cat: str = "GLOBAL_MACRO") -> None:
            low = title.lower()
            if any(k in low for k in ("silver", "perak", "xag", "slv", "industrial metal", "copper", "platinum", "palladium")):
                _add("SILVER", title, source, url, pub)
            elif any(k in low for k in ("gold", "emas", "xau", "bullion", "logam mulia")):
                _add("GOLD", title, source, url, pub)
            elif any(k in low for k in ("bitcoin", "btc", "crypto", "kripto", "ethereum", "solana", "etf spot", "coinbase")):
                _add("CRYPTO", title, source, url, pub)
            elif any(k in low for k in ("ihsg", "bank indonesia", "bi-rate", "bi rate", "rupiah", "apbn", "bei", "indonesia", "ojk", "sbn", "ori", "bbca", "bmri", "bbri")):
                _add("INDONESIAN_MACRO", title, source, url, pub)
            elif any(k in low for k in ("fed", "fomc", "powell", "us ", "u.s.", "treasury", "wall street", "s&p 500", "nasdaq", "pce", "nonfarm", "cpi", "tariff")):
                _add("US_MACRO", title, source, url, pub)
            else:
                _add(default_cat, title, source, url, pub)

        idx_svc = IDXStockService()
        us_svc = USStockService()
        btc_svc = CryptoIntelligenceService()
        gold_scraper = GoldNewsScraper()

        async def _gold_cached_or_live() -> List[Any]:
            docs = gold_scraper.load_from_cache()
            if not docs:
                docs = await gold_scraper.scrape()
            return docs

        feed_results = await asyncio.wait_for(
            asyncio.gather(
                _get_macro_items_from_cache(limit=40),
                idx_svc.get_news(limit=25, include_briefing=False),
                us_svc.get_news(),
                btc_svc.get_news(),
                _gold_cached_or_live(),
                return_exceptions=True,
            ),
            timeout=6.0,
        )

        macro_items = feed_results[0] if isinstance(feed_results[0], list) else []
        for item in macro_items:
            _route_by_text(
                item.get("title", ""),
                item.get("source") or item.get("source_name") or "Macro Wire",
                item.get("url") or item.get("source_url") or "",
                item.get("published_at") or item.get("time") or "",
                default_cat="GLOBAL_MACRO",
            )

        idx_res = feed_results[1] if isinstance(feed_results[1], dict) else {}
        for item in (idx_res.get("news") or [])[:20]:
            _route_by_text(
                item.get("title", ""),
                item.get("source") or "IDX Feed",
                item.get("url") or "",
                str(item.get("published_at") or item.get("time") or ""),
                default_cat="INDONESIAN_MACRO",
            )

        us_res = feed_results[2] if isinstance(feed_results[2], dict) else {}
        for _, arr in us_res.items():
            for item in (arr or [])[:12]:
                _route_by_text(
                    item.get("title", ""),
                    item.get("source_name") or "Wall Street Wire",
                    item.get("source_url") or "",
                    str(item.get("publication_date") or ""),
                    default_cat="US_MACRO",
                )

        btc_res = feed_results[3] if isinstance(feed_results[3], dict) else {}
        for _, arr in btc_res.items():
            for item in (arr or [])[:12]:
                _add(
                    "CRYPTO",
                    item.get("title", ""),
                    item.get("source_name") or "Crypto Wire",
                    item.get("source_url") or "",
                    str(item.get("publication_date") or ""),
                )

        gold_docs = feed_results[4] if isinstance(feed_results[4], list) else []
        for doc in gold_docs[:18]:
            title = getattr(doc, "title", "") if not isinstance(doc, dict) else doc.get("title", "")
            src = getattr(doc, "source_name", "Gold Wire") if not isinstance(doc, dict) else doc.get("source_name", "Gold Wire")
            url = getattr(doc, "source_url", "") if not isinstance(doc, dict) else doc.get("source_url", "")
            pub = str(getattr(doc, "publication_date", "") if not isinstance(doc, dict) else doc.get("publication_date", ""))
            _route_by_text(title, src, url, pub, default_cat="GOLD")

        try:
            cached_news = SectorIntelligenceService().get_realtime_news() or {}
            for sec_key, items in cached_news.items():
                low_key = str(sec_key).lower()
                def_c = "US_MACRO" if low_key.startswith("us_") else ("INDONESIAN_MACRO" if low_key.startswith("idx_") else "GLOBAL_MACRO")
                for item in (items or [])[:10]:
                    _route_by_text(
                        getattr(item, "title", "") if not isinstance(item, dict) else item.get("title", ""),
                        getattr(item, "source", "News") if not isinstance(item, dict) else item.get("source", "News"),
                        getattr(item, "url", "") if not isinstance(item, dict) else item.get("url", ""),
                        str(getattr(item, "published_at", "") if not isinstance(item, dict) else item.get("published_at", "")),
                        default_cat=def_c,
                    )
        except Exception as exc:
            logger.debug(f"[MacroAdvisorService] Sector cache read skip: {exc}")

        if not buckets["SILVER"] and buckets["GOLD"]:
            for g_item in buckets["GOLD"][:3]:
                buckets["SILVER"].append(g_item)

        if not buckets["GLOBAL_MACRO"] and buckets["US_MACRO"]:
            buckets["GLOBAL_MACRO"].extend(buckets["US_MACRO"][:3])

        for cat in _VALID_NEWS_CATS:
            buckets[cat].sort(key=lambda item: (0 if item.impact == "HIGH" else 1))

        return buckets

    @staticmethod
    def _build_current_vs_forecast(
        idx_macro: Dict[str, Any],
        us_macro: Dict[str, Any],
        comm_charts: Dict[str, Any],
        cal_events: List[Dict[str, Any]],
        gold_intel: Dict[str, Any],
        bonds_tel: Dict[str, Any],
        fx_cash_tel: Dict[str, Any],
    ) -> List[MacroForecastMetric]:
        def _find_var(source_dict: Dict[str, Any], prefix: str) -> Dict[str, Any]:
            items = (source_dict.get("evaluated_indicators") or source_dict.get("evaluated_variables") or [])
            for item in items:
                name = str(
                    item.get("indicator_name")
                    or item.get("indicator_name_en")
                    or item.get("variable_name")
                    or item.get("variable_name_en")
                    or ""
                ).lower()
                if prefix in name:
                    return item
            return {}

        def _cal_forecast(keyword: str, fallback: str) -> str:
            for ev in cal_events:
                title = str(ev.get("title") or ev.get("event") or "").lower()
                if keyword in title and ev.get("forecast"):
                    return f"Est. {ev.get('forecast')}"
            return fallback

        fed_var = _find_var(us_macro, "fed")
        bi_var = _find_var(idx_macro, "bi-rate")
        fx_var = _find_var(idx_macro, "rupiah")

        comm_list = comm_charts.get("commodities") or []
        gold_c = next((c for c in comm_list if str(c.get("symbol") or "").upper() in ("GC=F", "XAU") or "gold" in str(c.get("name") or "").lower()), {})
        silver_c = next((c for c in comm_list if str(c.get("symbol") or "").upper() == "SI=F" or "perak" in str(c.get("name") or "").lower() or "silver" in str(c.get("name") or "").lower()), {})

        fed_cur = str(fed_var.get("raw_display") or (f"{bonds_tel.get('fed_rate')}%" if bonds_tel.get("fed_rate") is not None else "Sinkronisasi Live"))
        bi_cur = str(bi_var.get("raw_display") or (f"{bonds_tel.get('bi_rate')}%" if bonds_tel.get("bi_rate") is not None else "Sinkronisasi Live"))
        fx_cur = str(fx_cash_tel.get("usd_idr_formatted") or fx_var.get("raw_display") or "Sinkronisasi Live")

        xau_px = gold_c.get("price") or gold_intel.get("price_usd")
        xag_px = silver_c.get("price")
        xau_disp = f"Gold ${float(xau_px):,.2f}" if xau_px else "Gold Sync"
        xag_disp = f"Silver ${float(xag_px):,.2f}" if xag_px else "Silver Sync"

        id_10y = bonds_tel.get("id_10y_yield")
        us_10y = bonds_tel.get("us_10y_yield")
        bond_cur = (
            f"SBN 10Y {id_10y:.2f}% | US 10Y {us_10y:.2f}%"
            if (id_10y is not None and us_10y is not None)
            else (f"US 10Y {us_10y:.2f}%" if us_10y is not None else "Sinkronisasi Yield")
        )
        spread_val = bonds_tel.get("sbn_ust_10y_spread")
        bond_est = f"Spread SBN-UST {spread_val:+.2f}%" if spread_val is not None else "Pantau kurva 10Y vs 3M"

        fed_val = bonds_tel.get("fed_rate")
        bi_val = bonds_tel.get("bi_rate") or fx_cash_tel.get("bi_rate")
        usdidr_px = fx_cash_tel.get("usd_idr_price")
        usdidr_chg_val = float(fx_cash_tel.get("usd_idr_change_pct") or 0.0)
        dxy_val = fx_cash_tel.get("dxy_price")
        gold_chg_val = float(gold_c.get("change_pct") or 0.0)
        silver_chg_val = float(silver_c.get("change_pct") or 0.0)

        fed_dir = "BEARISH" if ((fed_val is not None and float(fed_val) >= 4.25) or (us_10y is not None and float(us_10y) >= 4.50)) else "BULLISH"
        bi_dir = "BEARISH" if ((bi_val is not None and float(bi_val) >= 6.0 and usdidr_chg_val >= 0.0) or (us_10y is not None and float(us_10y) >= 4.75 and bi_val is not None and float(bi_val) >= 6.0)) else "BULLISH"
        fx_dir = "BEARISH" if (usdidr_chg_val > 0.05 or (usdidr_px is not None and float(usdidr_px) >= 16500.0) or (dxy_val is not None and float(dxy_val) >= 103.0)) else "BULLISH"
        bond_dir = "BEARISH" if ((us_10y is not None and float(us_10y) >= 4.40) or (spread_val is not None and float(spread_val) < 1.80)) else "BULLISH"
        metal_dir = "BEARISH" if (gold_chg_val < 0.0 or (gold_chg_val == 0.0 and silver_chg_val < 0.0)) else "BULLISH"

        return [
            MacroForecastMetric(
                indicator_key="FED RATE",
                label_id="Suku Bunga The Fed",
                label_en="Fed Funds Rate",
                current_display=fed_cur,
                forecast_display=_cal_forecast("fed", str(fed_var.get("previous_display") or "Pantau Rilis FOMC/PCE")),
                direction=fed_dir,
                impact_note_id="Suku bunga tinggi menahan valuasi saham dan mengangkat imbal hasil kas USD.",
                impact_note_en="Higher rates compress equity multiples and raise USD cash carry.",
            ),
            MacroForecastMetric(
                indicator_key="BI RATE",
                label_id="Suku Bunga BI-Rate",
                label_en="BI Policy Rate",
                current_display=bi_cur,
                forecast_display=_cal_forecast("bi rate", "Fokus Stabilitas Rupiah"),
                direction=bi_dir,
                impact_note_id="Menentukan kupon SBN/RDPU serta biaya kredit sektor riil domestik.",
                impact_note_en="Sets SBN/RDPU coupon levels and domestic borrowing cost.",
            ),
            MacroForecastMetric(
                indicator_key="USD IDR DXY",
                label_id="Kurs USD/IDR & DXY",
                label_en="USD/IDR & DXY Index",
                current_display=fx_cur,
                forecast_display=f"DXY {float(dxy_val):.2f}" if dxy_val else "Sensitif arus modal",
                direction=fx_dir,
                impact_note_id="Menentukan sinyal HOLD vs INVEST antara Cash USD dan Cash Rupiah.",
                impact_note_en="Determines HOLD vs INVEST signal across USD and Rupiah liquidity.",
            ),
            MacroForecastMetric(
                indicator_key="SOVEREIGN BONDS",
                label_id="Obligasi SBN & US Treasury",
                label_en="ID SBN & US Treasury Yields",
                current_display=bond_cur,
                forecast_display=bond_est,
                direction=bond_dir,
                impact_note_id="Selisih imbal hasil SBN terhadap Treasury menopang minat obligasi RI.",
                impact_note_en="Positive SBN over Treasury spread reinforces domestic bond carry.",
            ),
            MacroForecastMetric(
                indicator_key="GOLD SILVER",
                label_id="Logam Mulia Emas & Perak",
                label_en="Gold & Silver Benchmark",
                current_display=f"{xau_disp} · {xag_disp}",
                forecast_display=f"Silver {silver_chg_val:+.2f}% | Gold {gold_chg_val:+.2f}%",
                direction=metal_dir,
                impact_note_id="Pantau jarak EMA21 sebelum masuk agar tidak membeli di pucuk jangka pendek.",
                impact_note_en="Check EMA21 extension before entry to avoid short-term spikes.",
            ),
        ]

    @staticmethod
    def _to_tech_summary(tech: Dict[str, Any]) -> TechnicalSignalSummary:
        ma = tech.get("ma_reversal") or {}
        bb = tech.get("bb_sma") or {}
        pil = tech.get("pillars") or {}
        smc = tech.get("smc") or {}
        sweep = _clean_label(smc.get("recent_liquidity_sweep") or "NONE")
        bos_clean = _clean_label(smc.get("last_bos_bias") or "NEUTRAL RANGE")
        sup = smc.get("nearest_fresh_support")
        res = smc.get("nearest_fresh_resistance")
        note = f"{bos_clean} | Sup: {sup if sup else '-'} | Res: {res if res else '-'} | {sweep}"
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
            sma_50=bb.get("sma_50"),
            sma50_distance_pct=float(bb.get("sma50_distance_pct") or 0.0),
            ema21_above_sma50=bool(bb.get("ema21_above_sma50")),
            bb_percent_b=float(bb.get("bb_percent_b") if bb.get("bb_percent_b") is not None else 0.5),
            bb_width_pct=float(bb.get("bb_width_pct") or 0.0),
            bb_expanding=bool(bb.get("bb_expanding")),
            rsi_signal_ma=float(tech.get("rsi_signal_ma") or tech.get("rsi_14") or 50.0),
            rsi_signal_spread=float(tech.get("rsi_signal_spread") or 0.0),
            momentum_score=int(pil.get("momentum_score") or 50),
            trend_score=int(pil.get("trend_score") or 50),
            bb_score=int(pil.get("bb_score") or 50),
            smc_score=int(pil.get("smc_score") or 50),
            smc_bias=bos_clean,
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
        comm_charts: Dict[str, Any],
        bonds_tel: Dict[str, Any],
        fx_cash_tel: Dict[str, Any],
        tech_map: Dict[str, Dict[str, Any]],
        news_buckets: Optional[Dict[str, List[CategorizedNewsItem]]] = None,
        btc_intel: Any = None,
        btc_bars: Optional[List[Dict[str, Any]]] = None,
    ) -> List[AssetClassSubAgentReport]:
        buckets = news_buckets or {}

        def _lead_news(cats: Tuple[str, ...], fb_id: str, fb_en: str) -> Tuple[str, str]:
            for cat in cats:
                items = buckets.get(cat) or []
                if items:
                    t = re.sub(r"\s+", " ", str(items[0].title or "")).strip()
                    if len(t) > 95:
                        t = t[:92].rstrip(" ,;:-") + "..."
                    if t:
                        return f'Berita terbaru menyorot "{t}".', f'Recent news highlights "{t}".'
            return fb_id, fb_en

        usdidr_chg = float(fx_cash_tel.get("usd_idr_change_pct") or 0.0)
        dxy_px = fx_cash_tel.get("dxy_price")
        dxy_chg = float(fx_cash_tel.get("dxy_change_pct") or 0.0)
        bi_rate = fx_cash_tel.get("bi_rate") or bonds_tel.get("bi_rate")
        fed_rate = bonds_tel.get("fed_rate")
        id10 = bonds_tel.get("id_10y_yield")
        us10 = bonds_tel.get("us_10y_yield")
        us3m = bonds_tel.get("us_3m_tbill_yield")
        spread_sbn = bonds_tel.get("sbn_ust_10y_spread")
        curve_10_3m = bonds_tel.get("ust_10y_3m_spread")
        policy_spread = fx_cash_tel.get("policy_rate_spread")

        def _tech_score_with_dist(sym: str) -> int:
            raw = int(tech_map[sym].get("technical_score") or 50)
            posture = (tech_map[sym].get("distribution_profile") or {}).get("market_posture")
            if posture == "CORRECTION":
                return max(20, raw - 8)
            if posture == "PRESSURE":
                return max(20, raw - 4)
            return raw

        # 1. IDX_EQUITIES (ASSETS)
        idx_tech = self._to_tech_summary(tech_map["IHSG"])
        idx_macro_base = float(idx_macro.get("composite_macro_score") or 52.0)
        idx_t1 = _clamp_score(idx_macro_base - max(0.0, _clamp_delta_1d(usdidr_chg * 10.0)) + (4.0 if usdidr_chg < -0.2 else 0.0))
        idx_t2 = _clamp_score(idx_macro_base + (6.0 if (policy_spread or 0) >= 1.25 else -4.0) + (-5.0 if (bi_rate or 0) >= 6.0 else 4.0))
        idx_t3 = _tech_score_with_dist("IHSG")
        idx_stance = _clean_label(idx_macro.get("stance_badge") or "SIDEWAYS")
        idx_ojk = _sanitize_text(idx_macro.get("ojk_credit_growth_display") or "Kredit OJK dan rotasi perbankan besar menjadi penopang utama BEI.")
        idx_concl_id = _sanitize_text(idx_macro.get("summary_conclusion") or "IHSG menghadapi keseimbangan antara fundamental domestik dan tekanan kurs.")
        idx_concl_en = _sanitize_text(idx_macro.get("summary_conclusion_en") or "IHSG weighs domestic macro stability against FX pressures.")
        idx_drivers = [_clean_label(x) for x in (idx_macro.get("leading_sectors") or [])[:3]] or ["Perbankan Berdividen", "Energi & Hilirisasi"]
        idx_risks = [_clean_label(x) for x in (idx_macro.get("risk_factors") or [])[:3]] or ["Tekanan Kurs USD/IDR", "Arus Jual Asing"]

        # 2. US_EQUITIES (ASSETS)
        us_tech = self._to_tech_summary(tech_map["SPX"])
        us10_tech_score = int(tech_map["US10Y"].get("technical_score") or 50)
        us_macro_base = float(us_macro.get("composite_macro_score") or 54.0)
        us_t1 = _clamp_score(us_macro_base - (6.0 if (us10 or 0) >= 4.35 else 0.0) - (5.0 if (fed_rate or 0) >= 4.5 else 0.0))
        us_t2 = _clamp_score(us_macro_base + (6.0 if (curve_10_3m or 0) > 0 else -6.0) + (4.0 if dxy_chg < 0 else -4.0))
        us_t3 = _tech_score_with_dist("SPX")
        us_concl_id = _sanitize_text(us_macro.get("summary_conclusion") or "Ekuitas AS ditopang laba teknologi namun sensitif terhadap lonjakan yield US 10Y.")
        us_concl_en = _sanitize_text(us_macro.get("summary_conclusion_en") or "US stocks track AI earnings against elevated Treasury yields.")
        us_drivers = [_clean_label(x) for x in (us_macro.get("leading_sectors") or [])[:3]] or ["Teknologi & AI", "Keuangan"]
        us_risks = [_clean_label(x) for x in (us_macro.get("risk_factors") or [])[:3]] or ["Inflasi Lengket", "Yield US 10Y Tinggi"]

        # 3. GOLD_SILVER (ASSETS)
        xau_tech = self._to_tech_summary(tech_map["XAU"])
        ag_tech = self._to_tech_summary(tech_map["SILVER"])
        comm_list = comm_charts.get("commodities") or []
        gold_c = next((c for c in comm_list if str(c.get("symbol") or "").upper() in ("GC=F", "XAU") or "gold" in str(c.get("name") or "").lower()), {})
        silver_c = next((c for c in comm_list if str(c.get("symbol") or "").upper() == "SI=F" or "perak" in str(c.get("name") or "").lower() or "silver" in str(c.get("name") or "").lower()), {})
        gold_chg = float(gold_c.get("change_pct") or 0.0)
        silver_chg = float(silver_c.get("change_pct") or 0.0)
        silver_px = silver_c.get("price")
        gold_t1 = _clamp_score(58.0 + _clamp_delta_1d(-dxy_chg * 14.0) + (-5.0 if (us10 or 0) >= 4.4 else 5.0) + (5.0 if (gold_intel.get("recommendation") or "").upper() in ("BUY", "BULLISH") else 0.0))
        gold_t2 = _clamp_score(55.0 + _clamp_delta_1d(gold_chg * 10.0) + _clamp_delta_1d(silver_chg * 6.0))
        gold_t3 = _clamp_score(0.70 * int(tech_map["XAU"].get("technical_score") or 50) + 0.30 * int(tech_map["SILVER"].get("technical_score") or 50))
        gold_thesis = _sanitize_text(gold_intel.get("thesis") or "Permintaan bank sentral dan peran lindung nilai menjaga daya tarik Emas dan Perak.")
        silver_note_id = f"Perak (${float(silver_px):,.2f}, {silver_chg:+.2f}%, RSI {ag_tech.rsi_14:.1f})" if silver_px else f"Perak (RSI {ag_tech.rsi_14:.1f})"
        silver_note_en = f"Silver (${float(silver_px):,.2f}, {silver_chg:+.2f}%, RSI {ag_tech.rsi_14:.1f})" if silver_px else f"Silver (RSI {ag_tech.rsi_14:.1f})"

        # 4. BONDS (ASSETS)
        bonds_tech = self._to_tech_summary(tech_map["US10Y"])
        bonds_t1 = _clamp_score(52.0 + (8.0 if (bi_rate or 0) >= 5.5 else -4.0) + (6.0 if (curve_10_3m or 0) > -0.2 else -6.0))
        bonds_t2 = _clamp_score(50.0 + ((float(id10) - 6.0) * 14.0 if id10 is not None else 0.0) + ((float(spread_sbn) - 2.0) * 10.0 if spread_sbn is not None else 0.0))
        bonds_t3 = _clamp_score(100 - us10_tech_score)
        bonds_t2_id = (
            f"SBN 10Y {id10:.2f}% vs US 10Y {us10:.2f}% (selisih {spread_sbn:+.2f}%), US 3M {us3m if us3m is not None else '-'}%."
            if (id10 is not None and us10 is not None and spread_sbn is not None)
            else f"US 10Y Yield {us10:.2f}% (kurva {curve_10_3m if curve_10_3m is not None else '-'}%)." if us10 is not None else "Menunggu sinkronisasi kupon obligasi."
        )
        bonds_t2_en = (
            f"ID 10Y SBN {id10:.2f}% vs US 10Y {us10:.2f}% (spread {spread_sbn:+.2f}%), 3M T-Bill {us3m if us3m is not None else '-'}%."
            if (id10 is not None and us10 is not None and spread_sbn is not None)
            else f"US 10Y Yield {us10:.2f}% (slope {curve_10_3m if curve_10_3m is not None else '-'}%)." if us10 is not None else "Awaiting live bond yields."
        )

        # 5. COMMODITIES (ASSETS) — temporarily disabled in Assets list
        # comm_tech = self._to_tech_summary(tech_map["BRENT"])
        # pos_comm = sum(1 for c in comm_list if float(c.get("change_pct") or 0) > 0)
        # breadth_ratio = (pos_comm / len(comm_list)) if comm_list else 0.5
        # comm_t1 = _clamp_score(52.0 - dxy_chg * 14.0 + (us_macro_base - 55.0) * 0.4)
        # comm_t2 = _clamp_score(18.0 + breadth_ratio * 68.0)
        # comm_t3 = int(tech_map["BRENT"].get("technical_score") or 50)

        # 5. BTC_CRYPTO (ASSETS)
        from app.services.fundamental_calculator import FundamentalCalculator
        days_since_halving, phase_code, phase_label = FundamentalCalculator.evaluate_bitcoin_halving_cycle()
        btc_px: Optional[float] = (
            float(btc_intel.spot_price_usd)
            if (btc_intel is not None and getattr(btc_intel, "spot_price_usd", None))
            else (float(btc_bars[-1]["close"]) if (btc_bars and len(btc_bars) >= 1 and btc_bars[-1].get("close")) else None)
        )
        btc_chg: float = (
            float(btc_intel.change_24h_pct)
            if (btc_intel is not None and getattr(btc_intel, "change_24h_pct", None) is not None)
            else (
                round(((float(btc_bars[-1]["close"]) - float(btc_bars[-2]["close"])) / float(btc_bars[-2]["close"])) * 100.0, 2)
                if (btc_bars and len(btc_bars) >= 2 and float(btc_bars[-2].get("close") or 0) > 0)
                else 0.0
            )
        )
        if btc_intel is not None and getattr(btc_intel, "days_since_halving", None):
            days_since_halving = int(btc_intel.days_since_halving)
        if btc_intel is not None and getattr(btc_intel, "halving_phase_label", None):
            phase_label = str(btc_intel.halving_phase_label)
        btc_etf_inflow = getattr(btc_intel, "etf_net_inflow_7d_usd_million", None) if btc_intel is not None else None
        btc_tech = self._to_tech_summary(tech_map.get("BTC") or {})
        phase_bonus = 4.0 if ("BULL" in str(phase_code).upper() or "ACCUM" in str(phase_code).upper()) else 0.0
        etf_bonus = 5.0 if (btc_etf_inflow is not None and float(btc_etf_inflow) > 0) else (-4.0 if (btc_etf_inflow is not None and float(btc_etf_inflow) < 0) else 0.0)
        btc_t1 = _clamp_score(us_macro_base + _clamp_delta_1d(-dxy_chg * 14.0) + (5.0 if (fed_rate or 0) <= 4.25 else -4.0))
        btc_t2 = _clamp_score(52.0 + _clamp_delta_1d(btc_chg * 6.0) + phase_bonus + etf_bonus)
        btc_t3 = _tech_score_with_dist("BTC") if "BTC" in tech_map else 50
        btc_disp_clean = f"${float(btc_px):,.0f}" if btc_px else "level saat ini"
        btc_disp_clean_en = f"${float(btc_px):,.0f}" if btc_px else "current levels"
        btc_etf_id = (
            f"Arus dana ETF Spot 7H ${float(btc_etf_inflow):+,.1f}M"
            if btc_etf_inflow is not None
            else f"Siklus halving hari ke-{days_since_halving} ({phase_label})"
        )
        btc_etf_en = (
            f"7D Spot ETF net flow ${float(btc_etf_inflow):+,.1f}M"
            if btc_etf_inflow is not None
            else f"Halving cycle day {days_since_halving} ({phase_label})"
        )

        # 6. CASH_USD (FIAT -> HOLD or INVEST)
        dxy_tech_score = int(tech_map["DXY"].get("technical_score") or 50)
        fx_tech = self._to_tech_summary(tech_map["USDIDR"])
        cash_usd_t1 = _clamp_score(48.0 + _clamp_delta_1d(dxy_chg * 18.0) + ((float(fed_rate) - 3.5) * 6.0 if fed_rate is not None else 0.0))
        cash_usd_t2 = _clamp_score(48.0 + _clamp_delta_1d(usdidr_chg * 16.0) + ((float(us3m) - 3.5) * 7.0 if us3m is not None else 0.0))
        cash_usd_t3 = _clamp_score(0.55 * dxy_tech_score + 0.45 * int(tech_map["USDIDR"].get("technical_score") or 50))

        # 7. CASH_IDR (FIAT -> HOLD or INVEST)
        cash_idr_t1 = _clamp_score(54.0 - max(0.0, _clamp_delta_1d(usdidr_chg * 22.0)) + (6.0 if usdidr_chg < 0 else 0.0) + ((float(bi_rate) - 5.0) * 5.0 if bi_rate is not None else 0.0))
        cash_idr_t2 = _clamp_score(50.0 + (float(policy_spread) * 10.0 if policy_spread is not None else 0.0) + (8.0 if idx_tech.rsi_14 < 42 else (-5.0 if idx_tech.rsi_14 > 66 else 0.0)))
        cash_idr_t3 = _clamp_score(105 - int(tech_map["USDIDR"].get("technical_score") or 50))

        fx_disp_clean = str(fx_cash_tel.get("usd_idr_formatted") or "-")
        dxy_disp_clean = f"{float(dxy_px):.2f}" if dxy_px else "-"
        bi_disp_clean = f"{float(bi_rate):.2f}%" if bi_rate is not None else "-"
        fed_disp_clean = f"{float(fed_rate):.2f}%" if fed_rate is not None else "-"
        us10_disp_clean = f"{float(us10):.2f}%" if us10 is not None else "-"
        id10_disp_clean = f"{float(id10):.2f}%" if id10 is not None else "-"
        gold_px_val = gold_c.get("price") or gold_intel.get("price_usd")
        gold_disp_clean = f"${float(gold_px_val):,.0f}" if gold_px_val else "level saat ini"
        gold_disp_clean_en = f"${float(gold_px_val):,.0f}" if gold_px_val else "current levels"

        idx_n_id, idx_n_en = _lead_news(
            ("INDONESIAN_MACRO", "GLOBAL_MACRO"),
            "Berita ekonomi RI memantau stabilitas Rupiah dan kredit perbankan.",
            "Indonesian market news watches Rupiah stability and local bank lending.",
        )
        us_n_id, us_n_en = _lead_news(
            ("US_MACRO", "GLOBAL_MACRO"),
            "Berita Wall Street berfokus pada arah suku bunga The Fed dan kinerja perusahaan.",
            "Wall Street news focuses on Federal Reserve rates and corporate earnings.",
        )
        gold_n_id, gold_n_en = _lead_news(
            ("GOLD", "SILVER"),
            "Berita komoditas memantau permintaan bank sentral atas aset aman emas dan perak.",
            "Precious metals news tracks central bank buying and safe-haven demand.",
        )
        btc_n_id, btc_n_en = _lead_news(
            ("CRYPTO", "GLOBAL_MACRO"),
            "Berita aset digital menyoroti arus dana ETF Spot Bitcoin serta likuiditas global.",
            "Digital asset news watches Spot Bitcoin ETF flows and global dollar liquidity.",
        )
        bond_n_id, bond_n_en = _lead_news(
            ("INDONESIAN_MACRO", "US_MACRO"),
            "Berita obligasi mencermati pergerakan imbal hasil surat utang pemerintah.",
            "Bond market news follows shifts in government borrowing yields.",
        )
        usd_n_id, usd_n_en = _lead_news(
            ("US_MACRO", "GLOBAL_MACRO"),
            "Berita valas memantau kekuatan Dolar AS terhadap mata uang negara berkembang.",
            "Currency news tracks US Dollar strength against emerging market currencies.",
        )

        idx_out_id = f"{idx_n_id} Dengan bunga BI {bi_disp_clean} dan kurs di kisaran {fx_disp_clean}, sebaiknya masuk pelan di saham bank besar atau tunggu Rupiah tenang dulu daripada membeli terburu-buru."
        idx_out_en = f"{idx_n_en} With Indonesia's rate at {bi_disp_clean} and USD/IDR near {fx_disp_clean}, take your time and build slowly in solid dividend banks once currency pressure cools."
        us_out_id = f"{us_n_id} Saat bunga The Fed di {fed_disp_clean} dan obligasi AS di {us10_disp_clean}, saham AS tetap menarik untuk jangka panjang asal dibeli mencicil saat harga turun wajar."
        us_out_en = f"{us_n_en} With US policy rates at {fed_disp_clean} and 10Y yields at {us10_disp_clean}, focus on steady dollar-cost averaging on pullbacks rather than chasing spikes."
        gold_out_id = f"{gold_n_id} Dengan harga emas di {gold_disp_clean}, logam mulia berfungsi sebagai penjaga nilai kekayaan; cicil bertahap saat harga datar atau turun ringan."
        gold_out_en = f"{gold_n_en} With gold near {gold_disp_clean_en}, precious metals act as long-term insurance for your savings; add gradually on dips instead of buying sharp jumps."
        btc_out_id = f"{btc_n_id} Di kisaran {btc_disp_clean} ({btc_chg:+.2f}%), Bitcoin sangat sensitif pada likuiditas global; masuk bertahap saat terkoreksi wajar dan hindari mengejar lonjakan mendadak."
        btc_out_en = f"{btc_n_en} Trading near {btc_disp_clean_en} ({btc_chg:+.2f}%), Bitcoin tracks global dollar liquidity closely; build positions gradually on pullbacks rather than chasing sharp spikes."
        bond_out_id = f"{bond_n_id} Imbal hasil SBN sekitar {id10_disp_clean} vs AS {us10_disp_clean} memberi pemasukan bunga tetap; pilih obligasi negara tenor pendek agar lebih tenang."
        bond_out_en = f"{bond_n_en} Government yields near {id10_disp_clean} locally and {us10_disp_clean} in the US offer steady income; stick to shorter maturities while global yields swing."
        usd_out_id = f"{usd_n_id} Kurs {fx_disp_clean} dan indeks Dolar {dxy_disp_clean} membuat simpanan Dolar berguna menjaga daya beli; pindahkan bertahap ke investasi bila Dolar mulai turun."
        usd_out_en = f"{usd_n_en} With USD/IDR near {fx_disp_clean} and DXY at {dxy_disp_clean}, keeping USD protects spending power until US Dollar momentum softens."
        idr_out_id = f"{idx_n_id} Bunga BI {bi_disp_clean} menjaga imbal hasil reksa dana pasar uang tetap baik untuk dana darurat, namun jangan simpan semua dana diam saat kurs di {fx_disp_clean}."
        idr_out_en = f"{idx_n_en} BI-Rate at {bi_disp_clean} supports liquid money-market returns for emergency cash, though excess idle Rupiah faces pressure near {fx_disp_clean}."

        raw_specs = [
            ("IDX_EQUITIES", "Saham IDX", "IDX Equities", "IHSG", "/api/v1/idx/macro-subagent", idx_t1, idx_t2, idx_t3, idx_tech,
             f"7 Variabel Makro RI mencatat {idx_macro_base:.0f}/100 ({idx_stance}) dengan perubahan kurs USD/IDR {usdidr_chg:+.2f}%.",
             f"Indonesia 7 Macro score {idx_macro_base:.0f}/100 ({idx_stance}) with USD/IDR move {usdidr_chg:+.2f}%.",
             idx_ojk,
             "OJK domestic credit growth and BI-Rate spread steer IDX sectors.",
             f"IHSG RSI {idx_tech.rsi_14:.1f}, EMA21 {idx_tech.ma_distance_pct:+.2f}%, {idx_tech.smc_bias}.",
             f"IHSG RSI {idx_tech.rsi_14:.1f}, EMA21 {idx_tech.ma_distance_pct:+.2f}%, {idx_tech.smc_bias}.",
             idx_drivers, idx_risks, idx_concl_id, idx_concl_en,
             idx_out_id,
             idx_out_en,
             ["IHSG", "BBCA", "BMRI", "TLKM"]),
            ("US_EQUITIES", "Saham US", "US Equities", "SPX", "hermes_us_macro_subagent", us_t1, us_t2, us_t3, us_tech,
             f"Makro AS {us_macro_base:.0f}/100; Fed {fed_rate if fed_rate is not None else '-'}% dan yield US10Y {us10 if us10 is not None else '-'}%.",
             f"US macro {us_macro_base:.0f}/100 with Fed rate {fed_rate if fed_rate is not None else '-'}% and US10Y {us10 if us10 is not None else '-'}%.",
             f"Kurva yield 10Y-3M ({curve_10_3m if curve_10_3m is not None else '-'}%) serta pertumbuhan laba S&P 500.",
             f"Treasury curve (10Y-3M: {curve_10_3m if curve_10_3m is not None else '-'}%) and S&P 500 earnings.",
             f"S&P 500 RSI {us_tech.rsi_14:.1f}, EMA21 {us_tech.ma_distance_pct:+.2f}%, {us_tech.smc_bias}.",
             f"S&P 500 RSI {us_tech.rsi_14:.1f}, EMA21 {us_tech.ma_distance_pct:+.2f}%, {us_tech.smc_bias}.",
             us_drivers, us_risks, us_concl_id, us_concl_en,
             us_out_id,
             us_out_en,
             ["SPX", "QQQ", "MSFT", "NVDA"]),
            ("GOLD_SILVER", "Gold / Silver", "Gold / Silver", "XAU & XAG", "xau_silver_precious_metals", gold_t1, gold_t2, gold_t3, xau_tech,
             f"DXY ({dxy_chg:+.2f}%) & yield US10Y ({us10 if us10 is not None else '-'}%) menggerakkan permintaan aset aman.",
             f"DXY ({dxy_chg:+.2f}%) and US10Y ({us10 if us10 is not None else '-'}%) drive real-rate safe-haven flow.",
             f"Emas ({gold_chg:+.2f}%) dan {silver_note_id} mengukur permintaan lindung nilai vs industri.",
             f"Gold ({gold_chg:+.2f}%) and {silver_note_en} pair hedging with industrial demand.",
             f"Emas RSI {xau_tech.rsi_14:.1f} (EMA21 {xau_tech.ma_distance_pct:+.2f}%), {silver_note_id}.",
             f"Gold RSI {xau_tech.rsi_14:.1f} (EMA21 {xau_tech.ma_distance_pct:+.2f}%), {silver_note_en}.",
             ["Pembelian Bank Sentral", "Permintaan Industri Perak"], ["Reli DXY Mendadak", "Harga Jenuh Beli"],
             gold_thesis, "Precious metals track central bank demand against USD real yield swings.",
             gold_out_id,
             gold_out_en,
             ["XAU", "SILVER", "ANTM"]),
            # ("BONDS", "Bonds", "Bonds", "ID10Y & US10Y", "live_sovereign_yields", bonds_t1, bonds_t2, bonds_t3, bonds_tech,
            #  f"BI-Rate {bi_rate if bi_rate is not None else '-'}% vs Fed Rate {fed_rate if fed_rate is not None else '-'}%, kurva {curve_10_3m if curve_10_3m is not None else '-'}%.",
            #  f"BI-Rate {bi_rate if bi_rate is not None else '-'}% vs Fed Rate {fed_rate if fed_rate is not None else '-'}%, slope {curve_10_3m if curve_10_3m is not None else '-'}%.",
            #  bonds_t2_id, bonds_t2_en,
            #  f"US10Y RSI {bonds_tech.rsi_14:.1f} ({bonds_tech.smc_bias}): kenaikan yield menekan harga obligasi panjang.",
            #  f"US10Y RSI {bonds_tech.rsi_14:.1f} ({bonds_tech.smc_bias}): rising yields pressure long duration.",
            #  ["Kupon SBN di Atas Inflasi", "Spread SBN vs UST Positif"], ["Kenaikan Yield Global", "Tekanan Fiskal"],
            #  bonds_t2_id, bonds_t2_en,
            #  bond_out_id,
            #  bond_out_en,
            #  ["SBN Ritel", "ORI", "FR Tenor 3-10Y"]),
            ("BTC_CRYPTO", "Bitcoin (BTC)", "Bitcoin (BTC)", "BTC", "bitcoin_halving_etf_flows", btc_t1, btc_t2, btc_t3, btc_tech,
             f"DXY ({dxy_chg:+.2f}%) & arah bunga The Fed ({fed_rate if fed_rate is not None else '-'}%) mengarahkan likuiditas aset kripto.",
             f"DXY ({dxy_chg:+.2f}%) and Fed rate ({fed_rate if fed_rate is not None else '-'}%) steer global crypto liquidity.",
             f"Bitcoin {btc_disp_clean} ({btc_chg:+.2f}%) | {btc_etf_id}.",
             f"Bitcoin {btc_disp_clean_en} ({btc_chg:+.2f}%) | {btc_etf_en}.",
             f"BTC RSI {btc_tech.rsi_14:.1f} (EMA21 {btc_tech.ma_distance_pct:+.2f}%, {btc_tech.smc_bias}).",
             f"BTC RSI {btc_tech.rsi_14:.1f} (EMA21 {btc_tech.ma_distance_pct:+.2f}%, {btc_tech.smc_bias}).",
             ["Arus Masuk ETF Spot BTC", "Siklus Pasca Halving"], ["Penguatan DXY", "Volatilitas Leverage"],
             f"Bitcoin di {btc_disp_clean} ({btc_chg:+.2f}%), fase {phase_label}.",
             f"Bitcoin trades at {btc_disp_clean_en} ({btc_chg:+.2f}%) in {phase_label}.",
             btc_out_id,
             btc_out_en,
             ["BTC", "$IBIT", "$FBTC", "$MSTR"]),
            # ("COMMODITIES", "Commodities", "Commodities", "WTI, Copper & Agri", "/api/v1/macro/commodities/charts", comm_t1, comm_t2, comm_t3, comm_tech,
            #  f"Permintaan manufaktur global dan DXY ({dxy_chg:+.2f}%) menentukan arah bahan baku.",
            #  f"Global PMI and DXY ({dxy_chg:+.2f}%) dictate physical commodity trend.",
            #  f"{pos_comm} dari {len(comm_list)} komoditas (energi, logam, CPO) mencatat penguatan sesi terakhir.",
            #  f"{pos_comm} of {len(comm_list)} physical benchmarks gained in the latest session.",
            #  f"Brent RSI {comm_tech.rsi_14:.1f}, EMA21 {comm_tech.ma_distance_pct:+.2f}%, {comm_tech.smc_bias}.",
            #  f"Brent RSI {comm_tech.rsi_14:.1f}, EMA21 {comm_tech.ma_distance_pct:+.2f}%, {comm_tech.smc_bias}.",
            #  ["Permintaan Logam Transisi", "Disiplin Pasokan OPEC"], ["Perlambatan Ekspor", "Penguatan DXY"],
            #  f"{pos_comm} dari {len(comm_list)} komoditas fisik menguat hari ini.",
            #  f"{pos_comm} of {len(comm_list)} commodities trade higher today.",
            #  "Hindari mengejar lonjakan harga minyak sesaat yang dipicu berita geopolitik.",
            #  "Do not chase sudden geopolitical crude spikes.",
            #  ["BRENT", "COPPER", "CPO"]),
            ("CASH_USD", "Cash (USD)", "Cash (USD)", "DXY & USD/IDR", "live_fx_dxy_tbill", cash_usd_t1, cash_usd_t2, cash_usd_t3, fx_tech,
             f"Kebijakan The Fed ({fed_rate if fed_rate is not None else '-'}%) & DXY {f'{float(dxy_px):.2f}' if dxy_px else '-'} ({dxy_chg:+.2f}%).",
             f"Fed policy ({fed_rate if fed_rate is not None else '-'}%) and DXY {f'{float(dxy_px):.2f}' if dxy_px else '-'} ({dxy_chg:+.2f}%).",
             f"Yield pasar uang USD 3M {f'{float(us3m):.2f}%' if us3m is not None else '-'} vs tren USD/IDR ({usdidr_chg:+.2f}%).",
             f"USD 3M T-Bill {f'{float(us3m):.2f}%' if us3m is not None else '-'} vs USD/IDR ({usdidr_chg:+.2f}%).",
             f"USD/IDR RSI {fx_tech.rsi_14:.1f}, EMA21 {fx_tech.ma_distance_pct:+.2f}%.",
             f"USD/IDR RSI {fx_tech.rsi_14:.1f}, EMA21 {fx_tech.ma_distance_pct:+.2f}%.",
             ["Yield US T-Bill Likuid", "Pelindung Kurs Saat Rupiah Tertekan"], ["Penurunan Bunga Fed", "Selisih Kurs Jual-Beli"],
             f"USD/IDR {fx_cash_tel.get('usd_idr_formatted') or '-'} ({usdidr_chg:+.2f}%), DXY {f'{float(dxy_px):.2f}' if dxy_px else '-'}.",
             f"USD/IDR {fx_cash_tel.get('usd_idr_formatted') or '-'} ({usdidr_chg:+.2f}%), DXY {f'{float(dxy_px):.2f}' if dxy_px else '-'}.",
             usd_out_id,
             usd_out_en,
             ["Deposito USD", "Tabungan Valas", "US T-Bill Proxy"]),
            ("CASH_IDR", "Cash (Rupiah)", "Cash (Rupiah)", "BI-Rate & RDPU", "live_bi_rate_rdpu", cash_idr_t1, cash_idr_t2, cash_idr_t3, idx_tech,
             f"BI-Rate {f'{float(bi_rate):.2f}%' if bi_rate is not None else '-'} & arah kurs USD/IDR ({usdidr_chg:+.2f}%).",
             f"BI-Rate {f'{float(bi_rate):.2f}%' if bi_rate is not None else '-'} and USD/IDR stability ({usdidr_chg:+.2f}%).",
             f"Spread bunga RI-AS ({f'{float(policy_spread):+.2f}%' if policy_spread is not None else '-'}) & imbal hasil RDPU.",
             f"ID-US rate gap ({f'{float(policy_spread):+.2f}%' if policy_spread is not None else '-'}) and local RDPU yield.",
             f"USD/IDR RSI {fx_tech.rsi_14:.1f} & IHSG RSI {idx_tech.rsi_14:.1f}.",
             f"USD/IDR RSI {fx_tech.rsi_14:.1f} and IHSG RSI {idx_tech.rsi_14:.1f}.",
             ["Likuiditas Harian RDPU", "Dana Siap Masuk Saat Diskon"], ["Tekanan Depresiasi Rupiah"],
             f"BI-Rate {f'{float(bi_rate):.2f}%' if bi_rate is not None else '-'}, spread RI-AS {f'{float(policy_spread):+.2f}%' if policy_spread is not None else '-'}.",
             f"BI-Rate {f'{float(bi_rate):.2f}%' if bi_rate is not None else '-'}, spread {f'{float(policy_spread):+.2f}%' if policy_spread is not None else '-'}.",
             idr_out_id,
             idr_out_en,
             ["RDPU Likuid", "Deposito Harian", "SBN Pendek"]),
        ]

        reports: List[AssetClassSubAgentReport] = []
        for spec in raw_specs:
            (
                asset_cls, name_id, name_en, ticker, ref, t1, t2, t3, tech_sum,
                t1_id, t1_en, t2_id, t2_en, t3_id, t3_en,
                drivers, risks, sig_id, sig_en, out_id, out_en, insts,
            ) = spec
            grp = _ASSET_GROUP_MAP.get(asset_cls, "ASSETS")
            reports.append(
                AssetClassSubAgentReport(
                    asset_class=asset_cls,  # type: ignore[arg-type]
                    asset_group=grp,
                    display_name_id=name_id,
                    display_name_en=name_en,
                    benchmark_ticker=ticker,
                    target_route=_TARGET_ROUTE_MAP.get(asset_cls, "/terminal/macro"),
                    source_conclusion_ref=ref,
                    index_decision="HOLD" if grp == "FIAT" else "WAIT_AND_SEE",
                    short_term_decision="HOLD" if grp == "FIAT" else "WAIT_AND_SEE",
                    long_term_decision="HOLD" if grp == "FIAT" else "WAIT_AND_SEE",
                    tier_1_score=t1,
                    tier_2_score=t2,
                    tier_3_score=t3,
                    technical_summary=tech_sum,
                    tier_1_macro_id=_sanitize_text(t1_id),
                    tier_1_macro_en=_sanitize_text(t1_en),
                    tier_2_sector_id=_sanitize_text(t2_id),
                    tier_2_sector_en=_sanitize_text(t2_en),
                    tier_3_instrument_id=_sanitize_text(t3_id),
                    tier_3_instrument_en=_sanitize_text(t3_en),
                    leading_drivers=drivers,
                    risk_factors=risks,
                    current_signal_id=_sanitize_text(sig_id),
                    current_signal_en=_sanitize_text(sig_en),
                    forecast_outlook_id=_sanitize_text(out_id),
                    forecast_outlook_en=_sanitize_text(out_en),
                    reasoning_id=_sanitize_text(f"{sig_id} | {t3_id}"),
                    reasoning_en=_sanitize_text(f"{sig_en} | {t3_en}"),
                    example_instruments=insts,
                )
            )

        self._sync_decisions_with_scores(reports)
        for rep in reports:
            act_id, act_en = self._blunt_action_copy(
                rep.display_name_id,
                rep.display_name_en,
                rep.best_horizon_decision,
                rep.best_horizon_score,
                rep.upside_opportunity_score,
                rep.tier_3_instrument_id,
            )
            rep.newbie_action_id = _sanitize_text(act_id)
            rep.newbie_action_en = _sanitize_text(act_en)

        return reports

    @staticmethod
    def _blunt_action_copy(
        name_id: str,
        name_en: str,
        action: DecisionAction,
        score: int,
        upside: int,
        tech_note: str,
    ) -> Tuple[str, str]:
        if action == "HOLD":
            return (
                f"HOLD {name_id}: suku bunga dan arah kurs mendukung menyimpan likuiditas di mata uang ini.",
                f"HOLD {name_en}: policy rate and FX momentum justify keeping liquidity here.",
            )
        if action == "INVEST":
            return (
                f"INVEST {name_id}: jangan biarkan kas menganggur; alihkan bertahap ke aset produktif atau mata uang lebih kuat.",
                f"INVEST {name_en}: deploy idle cash into stronger assets or currency protection instead of sitting idle.",
            )
        if action == "BUY":
            return (
                f"Beli {name_id}: kondisi ekonomi, sektor, dan arah harga sedang sejalan menguat. {tech_note}",
                f"Buy {name_en}: macro, sector, and price momentum align cleanly. {tech_note}",
            )
        if action == "ACCUMULATION":
            return (
                f"Cicil bertahap {name_id} saat harga melemah wajar; hindari mengejar kenaikan sesaat.",
                f"Accumulate {name_en} gradually near support; do not chase sudden rallies.",
            )
        if action == "BE_CAREFUL":
            return (
                f"Tahan diri di {name_id}: tekanan pasar masih terasa; utamakan menjaga modal terlebih dahulu.",
                f"Be careful on {name_en}: headwinds dominate; prioritize capital defense.",
            )
        if action == "SELL":
            return (
                f"Hindari beli baru atau kurangi posisi di {name_id}: tren harga dan sentimen sedang menurun.",
                f"Avoid buying or trim {name_en}: trend and macro structure are weakening.",
            )
        return (
            f"Tunggu konfirmasi pada {name_id}: sinyal masih bervariasi dan belum memberi keunggulan jelas.",
            f"Wait and see on {name_en}: mixed signals lack clear edge.",
        )

    @staticmethod
    def _build_baseline_fx_verdict(
        fx_cash_tel: Dict[str, Any],
        tech_map: Dict[str, Dict[str, Any]],
    ) -> FxSavingVerdict:
        usdidr_chg = float(fx_cash_tel.get("usd_idr_change_pct") or 0.0)
        dxy_chg = float(fx_cash_tel.get("dxy_change_pct") or 0.0)
        spread = fx_cash_tel.get("policy_rate_spread")
        usd_rsi = float((tech_map.get("USDIDR") or {}).get("rsi_14") or 50.0)

        usd_disp = str(fx_cash_tel.get("usd_idr_formatted") or "Sinkronisasi Live")
        dxy_px = fx_cash_tel.get("dxy_price")
        dxy_disp = f"{float(dxy_px):.2f} ({dxy_chg:+.2f}%)" if dxy_px else "Sinkronisasi Live"
        spread_disp = f"{float(spread):+.2f}% (BI vs US 3M)" if spread is not None else "-"

        if usdidr_chg > 0.20 and dxy_chg >= 0 and usd_rsi < 72:
            pref = "USD"
            head_id = "HOLD Cash (USD) dan INVEST Cash (Rupiah)"
            head_en = "HOLD Cash (USD) and INVEST Cash (Rupiah)"
            sum_id = f"Dolar AS menguat ke {usd_disp} ({usdidr_chg:+.2f}%) dengan DXY {dxy_disp}. Pegang likuiditas USD untuk proteksi kurs dan salurkan kas Rupiah menganggur."
            sum_en = f"USD strengthens to {usd_disp} ({usdidr_chg:+.2f}%) with DXY at {dxy_disp}. Hold USD cash and deploy idle IDR."
        elif spread is not None and float(spread) >= 1.25 and usdidr_chg <= 0.1:
            pref = "IDR"
            head_id = "HOLD Cash (Rupiah) di RDPU dan INVEST Kelebihan Cash (USD)"
            head_en = "HOLD Cash (Rupiah) in RDPU and INVEST Excess Cash (USD)"
            sum_id = f"USD/IDR stabil di {usd_disp} dengan keunggulan bunga RI {spread_disp}. Simpan Rupiah di RDPU dan investasikan kas USD ke aset produktif AS/emas."
            sum_en = f"USD/IDR stays steady at {usd_disp} with {spread_disp} rate carry favoring IDR liquidity."
        else:
            pref = "BALANCED"
            head_id = "HOLD Kas Terbagi USD & Rupiah Sampai Arah Kurs Terbuka"
            head_en = "HOLD Split USD & IDR Liquidity Until FX Trend Breaks"
            sum_id = f"USD/IDR {usd_disp} (RSI {usd_rsi:.1f}) dan selisih bunga {spread_disp} berimbang. Tahan di masing-masing mata uang sesuai kebutuhan belanja aset."
            sum_en = f"USD/IDR {usd_disp} (RSI {usd_rsi:.1f}) and {spread_disp} spread sit balanced across both currencies."

        return FxSavingVerdict(
            preferred_currency=pref,  # type: ignore[arg-type]
            headline_id=_sanitize_text(head_id),
            headline_en=_sanitize_text(head_en),
            summary_id=_sanitize_text(sum_id),
            summary_en=_sanitize_text(sum_en),
            usd_idr_display=usd_disp,
            dxy_display=dxy_disp,
            rate_spread_display=spread_disp,
        )

    @staticmethod
    def _build_baseline_news_digests(buckets: Dict[str, List[CategorizedNewsItem]]) -> List[NewsCategoryDigest]:
        digests: List[NewsCategoryDigest] = []
        for cat in _VALID_NEWS_CATS:
            label_id, label_en = _NEWS_CAT_META[cat]
            items = buckets.get(cat) or []
            if items:
                top_titles = "; ".join(a.title for a in items[:2])
                sum_id = f"Sorotan {label_id}: {top_titles}."
                sum_en = f"{label_en} headlines: {top_titles}."
            else:
                sum_id = f"Menunggu berita terbaru kategori {label_id}."
                sum_en = f"Monitoring fresh {label_en} headlines."
            digests.append(
                NewsCategoryDigest(
                    category=cat,  # type: ignore[arg-type]
                    label_id=label_id,
                    label_en=label_en,
                    sentiment_class="NEUTRAL",
                    summary_id=_sanitize_text(sum_id),
                    summary_en=_sanitize_text(sum_en),
                    articles=items,
                )
            )
        return digests

    @staticmethod
    def _derive_baseline_horizons(
        reports: List[AssetClassSubAgentReport],
        metrics: List[MacroForecastMetric],
    ) -> Tuple[HorizonDecision, HorizonDecision]:
        assets_only = [r for r in reports if r.asset_group == "ASSETS"]
        st_primary = [r.asset_class for r in assets_only if r.short_term_decision == "BUY"][:3]
        st_accum = [r.asset_class for r in assets_only if r.short_term_decision == "ACCUMULATION"]
        st_avoid = [r.asset_class for r in assets_only if r.short_term_decision in ("WAIT_AND_SEE", "BE_CAREFUL", "SELL")]

        lt_primary = [r.asset_class for r in assets_only if r.long_term_decision == "BUY"][:3]
        lt_accum = [r.asset_class for r in assets_only if r.long_term_decision == "ACCUMULATION"]
        lt_avoid = [r.asset_class for r in assets_only if r.long_term_decision in ("WAIT_AND_SEE", "BE_CAREFUL", "SELL")]

        avg_st = round(sum(r.short_term_score for r in assets_only) / max(1, len(assets_only)))
        avg_lt = round(sum(r.long_term_score for r in assets_only) / max(1, len(assets_only)))
        _, st_headline = _score_to_health_and_action(avg_st)
        _, lt_headline = _score_to_health_and_action(avg_lt)

        catalysts = [m.forecast_display for m in metrics[:2]]
        return (
            HorizonDecision(
                horizon="SHORT_TERM",
                horizon_label_id="Short-Term",
                horizon_label_en="Short-Term",
                headline_action=st_headline,
                primary_asset_classes=st_primary,  # type: ignore[arg-type]
                accumulate_on_weakness_classes=st_accum,  # type: ignore[arg-type]
                cautious_or_avoid_classes=st_avoid,  # type: ignore[arg-type]
                tactical_guidance_id="Hold Cash / Sell (<=50), Accumulate (51-61), atau Buy / Invest (>=62) sesuai skor Sub AI.",
                tactical_guidance_en="Hold Cash / Sell (<=50), Accumulate (51-61), or Buy / Invest (>=62) by Sub AI score.",
                key_catalysts=catalysts,
            ),
            HorizonDecision(
                horizon="LONG_TERM",
                horizon_label_id="Long-Term",
                horizon_label_en="Long-Term",
                headline_action=lt_headline,
                primary_asset_classes=lt_primary,  # type: ignore[arg-type]
                accumulate_on_weakness_classes=lt_accum,  # type: ignore[arg-type]
                cautious_or_avoid_classes=lt_avoid,  # type: ignore[arg-type]
                tactical_guidance_id="Prioritaskan kelompok pemenang (Assets atau Fiat) berdasarkan fundamental.",
                tactical_guidance_en="Follow the winning group based on macro fundamentals.",
                key_catalysts=["Arah BI-Rate & The Fed", "Spread SBN & Kurs USD/IDR"],
            ),
        )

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
            f"Role: Direct Macro & Market News Analyst. {CAVEMAN_CORE_RULE}\n"
            "Think step by step internally inside <think>...</think>: weight HIGH/official Tier-1 sources over noisy portals, "
            "trace Order-1 direct asset impact -> Order-2 FX/yield transmission, and note if headlines conflict with actual market pricing.\n"
            "Rules: NEVER mention AI/model/Hermes Thinking in text. NEVER output % portfolio allocation. NEVER use underscores inside text.\n"
            "Output STRICT JSON ONLY. Keys:\n"
            '{"macro_news_synthesis_id":"2 crisp direct sentences ID","macro_news_synthesis_en":"2 crisp direct sentences EN",'
            '"categories":{"INDONESIAN_MACRO":{"sentiment":"BULLISH|NEUTRAL|BEARISH","summary_id":"...","summary_en":"..."},'
            '"US_MACRO":{...},"GLOBAL_MACRO":{...},"GOLD":{...},"SILVER":{...},"CRYPTO":{...}}}'
        )
        usr_msg = f"Metrics:{json.dumps(compact_metrics)}\nNewsBuckets:{json.dumps(compact_news, ensure_ascii=False)}"
        try:
            raw = await asyncio.wait_for(
                hermes_svc.invoke_agent(
                    [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}],
                    temperature=0.0,
                    max_tokens=1600,
                    timeout_seconds=28.0,
                    router_domain="macro_advisor",
                    router_mode="hermes",
                    thinking_mode=True,
                ),
                timeout=30.0,
            )
            return _extract_json_block(raw)
        except Exception as exc:
            logger.info(f"[MacroAdvisorService] News classifier fallback: {exc}")
            return None

    @staticmethod
    def _build_expert_prompt(
        idx_macro: Dict[str, Any],
        us_macro: Dict[str, Any],
        metrics: List[MacroForecastMetric],
        reports: List[AssetClassSubAgentReport],
        baseline_focus: PrimaryFocusDecision,
        fx_verdict: FxSavingVerdict,
        buckets: Dict[str, List[CategorizedNewsItem]],
        rl_lessons: Optional[List[Dict[str, Any]]] = None,
        qdrant_recaps: Optional[List[str]] = None,
    ) -> Tuple[str, str]:
        dossiers = [
            {
                "asset": r.asset_class,
                "group": r.asset_group,
                "ticker": r.benchmark_ticker,
                "t1_macro": r.tier_1_score,
                "t2_sector": r.tier_2_score,
                "t3_tech": r.tier_3_score,
                "quant_score": r.quant_score if r.quant_score is not None else r.best_horizon_score,
                "upside": r.upside_opportunity_score,
                "score": r.top_down_score,
                "action": r.index_decision,
                "p1_mom": r.technical_summary.momentum_score,
                "p2_trend": r.technical_summary.trend_score,
                "p3_bb": r.technical_summary.bb_score,
                "p4_smc": r.technical_summary.smc_score,
                "rsi14": r.technical_summary.rsi_14,
                "rsi_signal_spread": r.technical_summary.rsi_signal_spread,
                "ma_dist": r.technical_summary.ma_distance_pct,
                "sma50_dist": r.technical_summary.sma50_distance_pct,
                "ema21_above_sma50": r.technical_summary.ema21_above_sma50,
                "bb_percent_b": r.technical_summary.bb_percent_b,
                "bb_width_pct": r.technical_summary.bb_width_pct,
                "bb_expanding": r.technical_summary.bb_expanding,
                "smc": r.technical_summary.smc_bias,
            }
            for r in reports
        ]
        news_titles = {k: [a.title[:80] for a in (buckets.get(k) or [])[:2]] for k in _VALID_NEWS_CATS}
        sys_msg = (
            f"Role: Personal Financial Advisor using Top-Down & Quantitative Upside Thinking Mode. {CAVEMAN_CORE_RULE}\n"
            "Think deeply in <think>...</think> following this disciplined checklist:\n"
            "  (1) Evaluate Tier-1 Macro, Tier-2 Sector/Yields, Tier-3 Technicals, and Upside.\n"
            "  (2) ANTI-DOUBLE-COUNTING: Do not penalize or boost factors a second time via t1_delta/t2_delta/t3_delta if already reflected in quant scores.\n"
            "  (3) ORDER 1->2->3 & PRICED-IN CHECK: Trace direct vs FX/rate spillover; stay cautious if headlines sound bullish while RSI/SMA trend weakens.\n"
            "  (4) ADVERSARIAL SELF-CRITIQUE & INVALIDATION: Briefly check what could break your thesis and anchor a clear numeric invalidation trigger (price/yield/spread).\n"
            "DECISION PRIORITY ORDER:\n"
            "  STEP 1 (PRIORITY 1): Decide 'chosen_group' FIRST ('ASSETS' vs 'FIAT') based on upside opportunity, macro, and technical alignment.\n"
            "  STEP 2 (PRIORITY 2): Pick 'chosen_asset_class' STRICTLY INSIDE 'chosen_group'.\n"
            "STRICT OUTPUT RULES:\n"
            "  - NEVER mention 'Hermes Thinking' or any AI self-reference in any JSON string; state financial facts straight.\n"
            "  - NEVER print raw '/100' score numbers inside rationales, actions, or outlooks.\n"
            "  - NO diplomatic fluff ('tends to be', 'both sides'). Be clear and cite real economic numbers.\n"
            "  - NEVER output portfolio % allocation.\n"
            "  - FIAT cards (CASH_USD, CASH_IDR) MUST use HOLD or INVEST logic; ASSETS cards use BUY/ACCUMULATION/WAIT_AND_SEE/BE_CAREFUL/SELL.\n"
            "  - Keep newbie_action_id/en crisp (1 sentence), while writing outlook_id/en in warm, easy-to-read everyday Financial Advisor language for normal people: cite 1 simple relevant news from Headlines + 1-2 simple data points (rate, currency, yield, or price) + 1 clear trigger to watch if wrong + 1 practical everyday action advice (avoid technical jargon like BOS/SMC/EMA).\n"
            "  - Output 'hermes_score' (0-100 integer) per sub_agent representing 30% of the final blended decision (<=50 Hold Cash/Sell, 51-61 Accumulate, >=62 Buy/Invest), plus optional integer deltas (-6 to +6) via t1_delta/t2_delta/t3_delta.\n"
            "Output STRICT JSON ONLY after </think>:\n"
            '{"primary_focus_decision":{"priority_1_group_decision":{"chosen_group":"ASSETS|FIAT","group_rationale_id":"...","group_rationale_en":"..."},'
            '"priority_2_subclass_selection":{"chosen_asset_class":"ASSET_KEY","subclass_rationale_id":"...","subclass_rationale_en":"..."}},'
            '"fx_saving_verdict":{"preferred_currency":"USD|IDR|BALANCED","headline_id":"...","headline_en":"...","summary_id":"...","summary_en":"..."},'
            '"sub_agents":{"IDX_EQUITIES":{"hermes_score":60,"t1_delta":0,"t2_delta":0,"t3_delta":0,"newbie_action_id":"...","newbie_action_en":"...","outlook_id":"...","outlook_en":"..."},'
            '"US_EQUITIES":{...},"GOLD_SILVER":{...},"BTC_CRYPTO":{...},"CASH_USD":{...},"CASH_IDR":{...}}}'
        )
        lessons_txt = ""
        if rl_lessons:
            lessons_lines = [
                f"- [{l.get('asset_or_ticker', 'ALL')} | {l.get('trap_pattern', 'RULE')}] {l.get('distilled_rule', '')}"
                for l in rl_lessons[:5]
                if l.get("distilled_rule")
            ]
            if lessons_lines:
                lessons_txt = "\nFinMemVerifiedLessons:\n" + "\n".join(lessons_lines)
        recaps_txt = ""
        if qdrant_recaps:
            recaps_txt = "\nQdrantSectorRecaps1W1M:\n" + "\n".join(f"- {r[:220]}" for r in qdrant_recaps[:6])
        usr_msg = (
            f"BaselinePriority1:{baseline_focus.priority_1_group_decision.chosen_group} "
            f"Priority2:{baseline_focus.priority_2_subclass_selection.chosen_asset_class}\n"
            f"IDX:{idx_macro.get('composite_macro_score')} US:{us_macro.get('composite_macro_score')} "
            f"FX:{fx_verdict.usd_idr_display} Spread:{fx_verdict.rate_spread_display}\n"
            f"Metrics:{json.dumps([{'k':m.indicator_key,'c':m.current_display,'f':m.forecast_display} for m in metrics])}\n"
            f"SubAgents:{json.dumps(dossiers, ensure_ascii=False)}\nHeadlines:{json.dumps(news_titles, ensure_ascii=False)}{recaps_txt}{lessons_txt}"
        )
        return sys_msg, usr_msg

    async def _invoke_hermes_expert_decision(
        self, hermes_svc: Any, prompt: Tuple[str, str]
    ) -> Optional[Dict[str, Any]]:
        sys_msg, usr_msg = prompt
        try:
            raw = await asyncio.wait_for(
                hermes_svc.invoke_agent(
                    [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}],
                    temperature=0.0,
                    max_tokens=4000,
                    timeout_seconds=75.0,
                    router_domain="macro_advisor",
                    router_mode="hermes",
                    thinking_mode=True,
                ),
                timeout=78.0,
            )
            return _extract_json_block(raw)
        except Exception as exc:
            logger.info(f"[MacroAdvisorService] Decision thinking-mode fallback: {exc}")
            return None

    async def _run_advisor_team(self, prompt: Tuple[str, str]) -> Optional[TeamResult]:
        """Run the four asset specialists. None means the caller must use the single call instead."""
        if not settings.HERMES_TEAM_ENABLED:
            return None
        result = await run_team(
            "advisor", *prompt, ADVISOR_SPECIALISTS, team_slot_key("advisor"), is_complete_advisor_verdict
        )
        if not result.ok:
            await clear_team_result("advisor")
            return None
        await save_team_result("advisor", result)
        return result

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

        def _bounded_delta(raw_d: Any) -> int:
            try:
                val = int(round(float(raw_d)))
            except (TypeError, ValueError):
                return 0
            return max(-6, min(6, val))

        for rep in reports:
            upd = updates.get(rep.asset_class)
            if not isinstance(upd, dict):
                continue
            rep.tier_1_score = _clamp_score(rep.tier_1_score + _bounded_delta(upd.get("t1_delta")))
            rep.tier_2_score = _clamp_score(rep.tier_2_score + _bounded_delta(upd.get("t2_delta")))
            rep.tier_3_score = _clamp_score(rep.tier_3_score + _bounded_delta(upd.get("t3_delta")))
            raw_h = upd.get("hermes_score")
            if raw_h is not None:
                try:
                    rep.hermes_ai_score = _clamp_score(float(raw_h))
                except (TypeError, ValueError):
                    pass
            if upd.get("newbie_action_id"):
                rep.newbie_action_id = _sanitize_text(upd["newbie_action_id"])
            if upd.get("newbie_action_en"):
                rep.newbie_action_en = _sanitize_text(upd["newbie_action_en"])
            if upd.get("outlook_id"):
                rep.forecast_outlook_id = _sanitize_text(upd["outlook_id"])
            if upd.get("outlook_en"):
                rep.forecast_outlook_en = _sanitize_text(upd["outlook_en"])

    @staticmethod
    def _merge_fx_verdict(base: FxSavingVerdict, upd: Any) -> FxSavingVerdict:
        if not isinstance(upd, dict):
            return base
        pref = str(upd.get("preferred_currency") or base.preferred_currency).upper()
        if pref not in ("USD", "IDR", "BALANCED"):
            pref = base.preferred_currency
        return FxSavingVerdict(
            preferred_currency=pref,  # type: ignore[arg-type]
            headline_id=_sanitize_text(upd.get("headline_id") or base.headline_id),
            headline_en=_sanitize_text(upd.get("headline_en") or base.headline_en),
            summary_id=_sanitize_text(upd.get("summary_id") or base.summary_id),
            summary_en=_sanitize_text(upd.get("summary_en") or base.summary_en),
            usd_idr_display=base.usd_idr_display,
            dxy_display=base.dxy_display,
            rate_spread_display=base.rate_spread_display,
        )

    @staticmethod
    def _merge_horizon(base: HorizonDecision, upd: Any) -> HorizonDecision:
        if not isinstance(upd, dict):
            return base
        return HorizonDecision(
            horizon=base.horizon,
            horizon_label_id=base.horizon_label_id,
            horizon_label_en=base.horizon_label_en,
            headline_action=base.headline_action,
            primary_asset_classes=base.primary_asset_classes,
            accumulate_on_weakness_classes=base.accumulate_on_weakness_classes,
            cautious_or_avoid_classes=base.cautious_or_avoid_classes,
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
        idx_s = _clean_label(idx_macro.get("stance_badge") or "SIDEWAYS")
        us_s = _clean_label(us_macro.get("stance_badge") or "NEUTRAL")
        active_cats = sum(1 for d in digests if d.articles)
        if lang == "en":
            return f"{active_cats} news categories synced: Indonesian Macro at {idx_s} and US Macro at {us_s}; act strictly on numeric Top-Down scores."
        return f"{active_cats} kategori berita aktif: Makro Indonesia berada di {idx_s} dan Makro AS di {us_s}; fokus pada skor Top-Down objektif."
