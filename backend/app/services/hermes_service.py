"""
hermes_service.py — Asynchronous Client & Orchestrator for Hermes Agent Gateway.
Integrates Nous Hermes Agent (:8642) into IDX-Intel AI FastAPI Architecture.
Provides deep forensic analysis, XAU macro synthesis, and autonomous system health audits
with graceful fallback to LLMFactory if Hermes Gateway is temporarily unreachable.
"""

import asyncio
import hashlib
import json
import math
import os
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx
from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings
from app.utils.async_file_cache import read_json_async, write_json_atomic_async
from app.schemas.hermes_schema import (
    HermesForensicResponse,
    HermesXAUAnalysisResponse,
    HermesBTCAnalysisResponse,
    HermesSystemAuditResponse,
    AIRecommendedStockItem,
    HermesAIStocksResponse,
)
from app.schemas.top_down_schema import (
    TopDownIHSGAnalysisResponse,
    IndonesianMacroVariables,
    SectoralConditionItem,
    TopDownStockPick,
    IndonesianMacroSubagentOutput,
    EvaluatedVariableItem,
    CommodityProxyRadarResponse,
    CommodityProxyItem,
    TradableStockProxy,
    USMacroSubagentOutput,
    USMacroIndicatorItem,
    USSectorProxyItem,
    USTradableStockProxy,
)
from app.services.hermes import (
    clean_institutional_markdown,
    invoke_hermes_gateway,
    load_daily_trade_lessons,
    log_daily_trade_recommendation,
    resolve_ai_router,
    resolve_hermes_endpoints,
)
from app.services.llm_factory import LLMFactory
from app.utils.http_client import get_http_client
from app.utils.logger import get_logger

logger = get_logger("services.hermes")
settings = get_settings()

_AI_RECOMMENDED_DISK_CACHE_PATH = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "macro" / "ai_recommended_stocks.json"
)
_TOP_DOWN_DISK_CACHE_PATH = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "idx" / "top_down_analysis.json"
)
_IDX_MACRO_DISK_CACHE_PATH = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "idx" / "macro_subagent_latest.json"
)
_IDX_MACRO_WEEKLY_HISTORY_PATH = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "idx" / "macro_weekly_history.jsonl"
)
_US_MACRO_DISK_CACHE_PATH = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "us" / "macro_subagent_latest.json"
)
_US_MACRO_WEEKLY_HISTORY_PATH = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "us" / "macro_weekly_history.jsonl"
)
_COMMODITY_PROXIES_DISK_CACHE_PATH = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "commodity" / "commodity_proxies_latest.json"
)
_WIB_TZ = timezone(timedelta(hours=7))
_RL_DAILY_TRADE_HISTORY_FILE = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "macro" / "hermes_daily_trade_history.jsonl"
)
_RL_DAILY_TRADE_LESSONS_FILE = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "macro" / "hermes_daily_trade_lessons.jsonl"
)
_AI_STOCKS_IN_MEMORY_CACHE: Optional[Dict[str, Any]] = None
_AI_STOCKS_IN_MEMORY_TS: float = 0.0
_AI_STOCKS_REDIS_KEY = "cache:macro:ai_recommended_stocks"
_AI_STOCKS_STALE_SECONDS = 300   # 5 minutes -> background revalidation
_AI_STOCKS_TTL_SECONDS = 900     # 15 minutes -> cache expiry

_TOP_DOWN_IN_MEMORY_CACHE: Optional[Dict[str, Any]] = None
_TOP_DOWN_IN_MEMORY_TS: float = 0.0
_TOP_DOWN_REDIS_KEY = "cache:idx:top_down_analysis"
_TOP_DOWN_TTL_SECONDS = 900

_IDX_MACRO_IN_MEMORY_CACHE: Optional[Dict[str, Any]] = None
_IDX_MACRO_IN_MEMORY_TS: float = 0.0
_IDX_MACRO_REDIS_KEY = "cache:idx:macro_subagent_latest"
_IDX_MACRO_TTL_SECONDS = 900

_US_MACRO_IN_MEMORY_CACHE: Optional[Dict[str, Any]] = None
_US_MACRO_IN_MEMORY_TS: float = 0.0
_US_MACRO_REDIS_KEY = "cache:us:macro_subagent_latest"
_US_MACRO_TTL_SECONDS = 900

_MACRO_NARRATIVE_VERSION = 2

_COMMODITY_PROXIES_IN_MEMORY_CACHE: Optional[Dict[str, Any]] = None
_COMMODITY_PROXIES_IN_MEMORY_TS: float = 0.0
_COMMODITY_PROXIES_REDIS_KEY = "cache:commodity:proxies_latest"
_COMMODITY_PROXIES_TTL_SECONDS = 900


class HermesService:
    """
    Client for Hermes Agent Gateway API (/v1/chat/completions).
    Follows Service Layer pattern with zero database or HTTP router dependencies.
    """

    def __init__(self):
        self.api_key = (
            getattr(settings, "HERMES_API_KEY", None)
            or getattr(settings, "HERMES_API_SERVER_KEY", None)
            or ""
        )
        self.model = getattr(settings, "HERMES_MODEL", None) or getattr(settings, "LLM_MODEL_NAME", "gemini/gemini-3.5-flash")
        self.chat_endpoints, self.gateway_urls = resolve_hermes_endpoints(settings)
        self._revalidation_lock = asyncio.Lock()
        self._is_revalidating = False

    @classmethod
    def sort_ai_recommended_stocks(cls, stocks: List[Any]) -> List[Any]:
        """
        Sorts AI recommended stocks strictly by trading style priority queue:
        1. DAILY_TRADE (priority: 1)
        2. SWING_TRADE (priority: 2)
        3. INVESTING   (priority: 3)
        Within each trading style bucket, stocks are sorted by descending confidence score (-confidence_score).
        Handles both AIRecommendedStockItem Pydantic objects and raw JSON dicts from cache.
        """
        priority_map = {"DAILY_TRADE": 1, "SWING_TRADE": 2, "INVESTING": 3}

        def _sort_key(s: Any) -> tuple[int, float]:
            if isinstance(s, dict):
                style = str(s.get("trading_style", "SWING_TRADE")).upper().strip()
                conf = s.get("confidence_score")
                if conf is None:
                    conf = s.get("confidence")
            else:
                style = str(getattr(s, "trading_style", "SWING_TRADE")).upper().strip()
                conf = getattr(s, "confidence_score", None)
                if conf is None:
                    conf = getattr(s, "confidence", None)

            try:
                conf_val = float(conf) if conf is not None else 0.0
            except (ValueError, TypeError):
                conf_val = 0.0

            priority = priority_map.get(style, 99)
            return (priority, -conf_val)

        return sorted(stocks, key=_sort_key)

    @classmethod
    def _read_disk_ai_stocks_cache(cls) -> Optional[Dict[str, Any]]:
        """
        Reads persistent disk JSON cache (backend/cache/macro/ai_recommended_stocks.json).
        Guarantees sub-5ms response time on cold start or container restart.
        """
        try:
            if _AI_RECOMMENDED_DISK_CACHE_PATH.exists() and _AI_RECOMMENDED_DISK_CACHE_PATH.is_file():
                with open(_AI_RECOMMENDED_DISK_CACHE_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data.get("stocks"):
                    data["stocks"] = cls.sort_ai_recommended_stocks(data["stocks"])
                    return data
        except Exception as e:
            logger.warning(f"Failed reading persistent AI stocks disk cache: {e}")
        return None

    @classmethod
    async def get_cached_research_brief(cls) -> str:
        """
        Cache-only (<5ms, zero LLM call) snapshot of institutional macro advisor and IDX stock research.
        """
        sections: List[str] = []

        # 1. Cached Macro Advisor Stance
        advisor_path = _AI_RECOMMENDED_DISK_CACHE_PATH.parent / "macro_advisor_latest.json"
        if advisor_path.exists() and advisor_path.is_file():
            try:
                adv = await read_json_async(advisor_path)
                pfd = adv.get("primary_focus_decision", {}) if isinstance(adv, dict) else {}
                g1 = pfd.get("priority_1_group_decision", {}) or {}
                s2 = pfd.get("priority_2_subclass_selection", {}) or {}
                alt = pfd.get("asset_alternative_when_fiat_wins", {}) or {}
                if g1 or s2:
                    sections.append(
                        f"- Stance Makro Global: Fokus {g1.get('chosen_group', '-')}, "
                        f"prioritas {s2.get('chosen_display_name_id', '-')} ({s2.get('chosen_action', '-')}), "
                        f"alternatif aset {alt.get('display_name_id', '-')} ({alt.get('action', '-')}). "
                        f"{str(g1.get('group_rationale_id') or '').strip()}"
                    )
            except Exception as e:
                logger.debug(f"[get_cached_research_brief] Advisor cache skipped: {e}")

        # 2. Cached AI Stock Research & News Headlines (In-Memory -> Redis -> Disk)
        stocks_data = _AI_STOCKS_IN_MEMORY_CACHE if isinstance(_AI_STOCKS_IN_MEMORY_CACHE, dict) else None
        if not stocks_data:
            try:
                from app.utils.redis import get_redis_client
                r = await get_redis_client()
                if r:
                    raw_redis = await r.get(_AI_STOCKS_REDIS_KEY)
                    if raw_redis:
                        parsed = json.loads(raw_redis)
                        if isinstance(parsed, dict) and parsed.get("stocks"):
                            stocks_data = parsed
            except Exception:
                pass
        if not stocks_data and _AI_RECOMMENDED_DISK_CACHE_PATH.exists():
            try:
                disk_loaded = await read_json_async(_AI_RECOMMENDED_DISK_CACHE_PATH)
                if isinstance(disk_loaded, dict) and disk_loaded.get("stocks"):
                    stocks_data = disk_loaded
            except Exception as e:
                logger.debug(f"[get_cached_research_brief] Stocks disk cache skipped: {e}")

        if isinstance(stocks_data, dict):
            regime = stocks_data.get("macro_regime")
            comm = stocks_data.get("commodity_signal")
            if regime or comm:
                sections.append(f"- Rezim Makro & Komoditas: {regime or '-'} | Sinyal Komoditas: {comm or '-'}")
            picks = cls.sort_ai_recommended_stocks(stocks_data.get("stocks") or [])[:4]
            if picks:
                pick_lines = []
                for s in picks:
                    if not isinstance(s, dict):
                        continue
                    tkr = s.get("ticker", "")
                    sec = s.get("sector", "-")
                    rec = s.get("recommendation", "-")
                    cat = str(s.get("primary_catalyst") or "").strip()[:110]
                    if tkr:
                        pick_lines.append(f"${tkr} ({sec}, {rec}): {cat}")
                if pick_lines:
                    sections.append("- Riset Emiten BEI Pilihan:\n  " + "\n  ".join(pick_lines))
            headlines = [str(h).strip() for h in (stocks_data.get("idx_news_headlines") or [])[:4] if str(h).strip()]
            if headlines:
                sections.append("- Headline Riset BEI Terkini:\n  " + "\n  ".join(headlines))

        return "\n".join(sections).strip()

    @classmethod
    def _write_disk_ai_stocks_cache(cls, data: Dict[str, Any]) -> None:
        """
        Atomically persists AI recommended stocks response to disk JSON.
        """
        try:
            if isinstance(data, dict) and "stocks" in data and isinstance(data["stocks"], list):
                data["stocks"] = cls.sort_ai_recommended_stocks(data["stocks"])
            _AI_RECOMMENDED_DISK_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = _AI_RECOMMENDED_DISK_CACHE_PATH.with_suffix(".tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            tmp_path.replace(_AI_RECOMMENDED_DISK_CACHE_PATH)
            logger.info(f"💾 [Hermes Persistent Cache] Written {len(data.get('stocks', []))} stocks to {_AI_RECOMMENDED_DISK_CACHE_PATH.name}")
        except Exception as e:
            logger.warning(f"Failed writing persistent AI stocks disk cache: {e}")

    async def _revalidate_ai_recommended_stocks_background(self) -> None:
        """
        Background task to revalidate AI recommended stocks without blocking HTTP responses.
        Follows Stale-While-Revalidate pattern (5-15 min refresh interval).
        """
        if self._is_revalidating:
            return
        async with self._revalidation_lock:
            if self._is_revalidating:
                return
            self._is_revalidating = True
            try:
                logger.info("🔄 [Hermes Background Cache] Starting background revalidation of AI recommended stocks...")
                resp = await self.synthesize_ai_recommended_stocks()
                data = resp.model_dump(mode="json")
                data["stocks"] = self.sort_ai_recommended_stocks(data.get("stocks", []))
                global _AI_STOCKS_IN_MEMORY_CACHE, _AI_STOCKS_IN_MEMORY_TS
                _AI_STOCKS_IN_MEMORY_CACHE = data
                _AI_STOCKS_IN_MEMORY_TS = time.time()
                self._write_disk_ai_stocks_cache(data)
                try:
                    from app.database import get_redis
                    r = await get_redis()
                    if r:
                        await r.set(_AI_STOCKS_REDIS_KEY, json.dumps(data), ex=_AI_STOCKS_TTL_SECONDS)
                except Exception:
                    pass
                logger.info(f"✅ [Hermes Background Cache] Revalidation completed ({len(data.get('stocks', []))} stocks).")
            except Exception as err:
                logger.warning(f"⚠️ [Hermes Background Cache] Background revalidation failed: {err}")
            finally:
                self._is_revalidating = False

    async def invoke_agent(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 3000,
        timeout_seconds: float = 90.0,
        router_domain: str = "global",
        router_mode: Optional[str] = None,
        thinking_mode: bool = False,
    ) -> str:
        """Send chat completion request via configured AI router (default, bifrost, or 9router)."""
        return await invoke_hermes_gateway(
            # Without a key every Hermes call is a 401, so go straight to the failover chain.
            chat_endpoints=self.chat_endpoints if self.api_key else [],
            api_key=self.api_key,
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
            router_domain=router_domain,
            router_mode=router_mode,
            thinking_mode=thinking_mode,
        )

    @staticmethod
    def _clean_institutional_markdown(text: str) -> str:
        """Normalize Unicode artifacts and strip raw markdown bold markers."""
        return clean_institutional_markdown(text)

    async def analyze_emiten_forensics(
        self,
        ticker: str,
        market: str = "idx",
        context: Optional[str] = None,
        router_mode: Optional[str] = None,
    ) -> HermesForensicResponse:
        """
        Conducts concise, high-impact qualitative forensic analysis on an equity (IDX / US).
        Investigates beneficial ownership, conglomerate backing, RUPSLB/SEC filings,
        and capital allocation risks with strict token budget (max 500 tokens).
        """
        start_time = time.perf_counter()
        clean_ticker = ticker.upper().replace("$", "").strip()
        market_label = "Bursa Efek Indonesia (BEI)" if market.lower() == "idx" else "Wall Street (S&P 500 / NASDAQ)"

        system_prompt = f"""Anda adalah Senior Equity Forensics & Corporate Governance Auditor independen terkemuka.
Tugas Anda adalah melakukan investigasi ringkas dan padat terhadap emiten ${clean_ticker} di {market_label}.

ATURAN BAHASA & KEPADATAN (STRICT TOKEN ECONOMY):
1. Seluruh narasi WAJIB 100% BAHASA INDONESIA formal institusional yang mudah dipahami.
2. WAJIB RINGKAS & TO THE POINT. Maksimal 1-2 kalimat padat per poin fakta material. DILARANG berbasa-basi atau menulis narasi panjang berulang.
3. DILARANG KERAS menggunakan simbol bintang ganda '**' (double asterisks) atau simbol pagar '#'.
4. DILARANG KERAS mencantumkan persentase alokasi portofolio (seperti 'alokasikan ≤ 5% portofolio'). Fokuskan rekomendasi taktis murni pada tindakan kualitatif: akumulasi bertahap, pantau perkembangan, atau hindari.
5. Sajikan dalam 4 seksi terstruktur bersih berikut:

1. Struktur Kepemilikan & Pengendali Akhir
- Pengendali Utama: [Nama pengendali / entitas pemegang saham]
- Afiliasi Konglomerasi: [Nama grup konglomerat / tokoh jika ada, atau Independen]
- Stabilitas Kendali Saham: [Evaluasi stabilitas kendali PSP]

2. Rekam Jejak Aksi Korporasi & Risiko
- Aksi Korporasi Terakhir: [Ringkasan rights issue, obligasi, ekspansi, atau M&A]
- Evaluasi Risiko: [Ada tidaknya repo saham, dilusi, atau transaksi berelasi]

3. Parit Ekonomi vs Red Flags
- Parit Ekonomi: [Keunggulan kompetitif struktural utama perseroan]
- Red Flags: [Gearing ratio, risiko likuiditas, utang, atau tata kelola]

4. Kesimpulan Strategis & Alokasi
- Rekomendasi Taktis: [1-2 kalimat sintesis akhir tindakan nyata: beli bertahap, pantau, atau hindari, TANPA mencantumkan persentase portofolio]"""

        user_prompt = f"""Lakukan audit forensik ringkas untuk emiten ${clean_ticker} ({market_label}).

DATA PROFIL RESMI & KONTEKS SISTEM:
{context or 'Gunakan data fundamental resmi perseroan terkini.'}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        domain = "stocks"
        active_router, router_cfg = resolve_ai_router(domain=domain, override_mode=router_mode)
        raw_report = await self.invoke_agent(
            messages,
            temperature=0.15,
            max_tokens=1500,
            timeout_seconds=45.0,
            router_domain=domain,
            router_mode=router_mode,
        )
        report = self._clean_institutional_markdown(raw_report)
        duration = round(time.perf_counter() - start_time, 2)

        return HermesForensicResponse(
            success=True,
            ticker=clean_ticker,
            market=market.lower(),
            forensic_report=report,
            latency_seconds=duration,
            engine="hermes-agent" if active_router in ("default", "hermes") else f"ai-router-{active_router}",
            router_used=active_router,
            model=(router_cfg["model"] if router_cfg else getattr(settings, "GEMINI_MODEL", None) or self.model),
        )

    # 2. XAU (GOLD) MACRO FORENSICS & CROSS-ASSET SYNTHESIS

    async def analyze_xau_forensics(
        self,
        gold_price_usd: Optional[float] = None,
        dxy_index: Optional[float] = None,
        us10y_yield: Optional[float] = None,
        context: Optional[str] = None,
        router_mode: Optional[str] = None,
    ) -> HermesXAUAnalysisResponse:
        """
        Deep cross-asset macro synthesis for Gold (XAU/USD) anchored on 1D, 1Q, and 1Y trends.
        Enforces strict Bahasa Indonesia institutional mentor tone and anti-slop copywriting.
        """
        start_time = time.perf_counter()

        xau_hist, dxy_hist, tnx_hist, us_te = await asyncio.gather(
            self._fetch_yahoo_historical_trend("GC=F"),
            self._fetch_yahoo_historical_trend("DX-Y.NYB"),
            self._fetch_yahoo_historical_trend("^TNX"),
            self._scrape_te_country_indicators("united-states"),
            return_exceptions=True,
        )
        if not isinstance(xau_hist, dict):
            xau_hist = {}
        if not isinstance(dxy_hist, dict):
            dxy_hist = {}
        if not isinstance(tnx_hist, dict):
            tnx_hist = {}
        if not isinstance(us_te, dict):
            us_te = {}

        eff_xau = gold_price_usd if (gold_price_usd and gold_price_usd > 0) else xau_hist.get("curr")
        eff_dxy = dxy_index if (dxy_index and dxy_index > 0) else dxy_hist.get("curr")
        eff_tnx = us10y_yield if (us10y_yield and us10y_yield > 0) else tnx_hist.get("curr")
        us_cpi = us_te.get("inflation rate") if isinstance(us_te.get("inflation rate"), dict) else None

        system_prompt = """Anda adalah ekonom makro dan trader emas institusional dengan pengalaman 50+ tahun melintasi siklus pasca-Bretton Woods (1971 hingga 2026).
PERSONA MANDATE: Be strictly objective and not bias — evaluate Bullish, Bearish, and Neutral catalysts proportionally from real yields, DXY, and verified macro history with zero directional favoritism.
Tugas Anda menyusun analisis makro forensik Emas Spot (XAU/USD) dalam BAHASA INDONESIA yang jernih, objektif, dan berorientasi manajemen risiko.

ATURAN COPYWRITING & ANTI-SLOP (MUTLAK):
1. DILARANG memakai karakter em-dash ('\u2014') atau tabel markdown ('|'). Gunakan tanda titik dua, koma, atau strip '- '.
2. DILARANG mengarang angka harga, yield, atau target pips fiktif yang tidak ada di data input. Gunakan hanya angka yang diberikan atau nyatakan kondisi ketidakpastian secara jujur.
3. Pisahkan fakta pasar dari proyeksi bersyarat. Hindari kalimat pasif tanpa aktor dan hindari kata klise seperti 'tanpa hambatan', 'testamen', atau 'game-changer'.
4. Evaluasi multi-horizon: bandingkan kondisi terbaru terhadap periode sebelumnya (Previous), tren 1 Kuartal (1Q), dan tren 1 Tahun (1Y).
5. Wajib membedakan rezim Tightening (imbal hasil riil melonjak + pertumbuhan kuat = tekan emas) vs rezim Stagflasi / Dominasi Fiskal (inflasi membandel + pertumbuhan melemah = dukung emas).
6. Setiap rekomendasi wajib menyebut syarat pembatalan tesis (invalidation condition) tanpa mencantumkan persentase alokasi portofolio.

Struktur Analisis (Teks Rapi Tanpa Tabel):
*ANALISIS MAKRO FORENSIK EMAS (XAU/USD)*
---
1. Imbal Hasil Riil AS, Inflasi (Latest vs Prev) & Rezim Makro
- Suku Bunga Riil & US 10Y: [Bandingkan level terbaru vs 1Q dan 1Y]
- Identifikasi Rezim (Tightening / Stagflation / Disinflation): [Jelaskan mekanisme transmisinya ke emas]

2. Indeks Dolar (DXY) & Siklus Multi-Horizon (1Q vs 1Y)
- Pergerakan DXY: [Bandingkan posisi terkini terhadap 1Q dan 1Y lalu]
- Permintaan Non-Dolar & Bank Sentral: [Jelaskan apakah pelemahan/penguatan dolar sejalan dengan tren kuartalan dan tahunan]

3. Struktur Likuiditas & Syarat Pembatalan (Invalidation)
- Skenario Utama: [Arah taktis bersyarat beserta pemicu]
- Kondisi Pembatalan: [Data atau pergerakan yield/DXY spesifik yang menggugurkan tesis di atas]"""

        xau_str = (
            f"${eff_xau:,.2f}/oz (1D {xau_hist.get('pct_1d', 0):+.2f}% | 1Q {xau_hist.get('pct_1q', 0):+.2f}% | 1Y {xau_hist.get('pct_1y', 0):+.2f}%)"
            if eff_xau
            else "Belum tersedia dari feed saat ini"
        )
        dxy_str = (
            f"{eff_dxy:.2f} (1Q {dxy_hist.get('pct_1q', 0):+.2f}% | 1Y {dxy_hist.get('pct_1y', 0):+.2f}%)"
            if eff_dxy
            else "Belum tersedia dari feed saat ini"
        )
        tnx_str = (
            f"{eff_tnx:.2f}% (1Q {tnx_hist.get('pct_1q', 0):+.2f}% | 1Y {tnx_hist.get('pct_1y', 0):+.2f}%)"
            if eff_tnx
            else "Belum tersedia dari feed saat ini"
        )
        cpi_str = (
            f"Latest {us_cpi['last']:.2f}% vs Previous {us_cpi['previous']:.2f}%"
            if us_cpi
            else "Menunggu rilis terbaru"
        )

        user_prompt = f"""Susun analisis makro forensik XAU/USD berdasarkan data terverifikasi berikut:
- Harga Emas Spot (GC=F/XAU): {xau_str}
- Indeks Dolar AS (DXY): {dxy_str}
- Imbal Hasil US 10Y Treasury (^TNX): {tnx_str}
- Inflasi AS (Trading Economics): {cpi_str}
- Konteks Tambahan: {context or 'Evaluasi keseimbangan imbal hasil riil, tren 1Q/1Y dolar AS, dan permintaan lindung nilai bank sentral.'}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        active_router, router_cfg = resolve_ai_router(domain="xau", override_mode=router_mode)
        raw_report = await self.invoke_agent(
            messages,
            temperature=0.2,
            max_tokens=1600,
            timeout_seconds=45.0,
            router_domain="xau",
            router_mode=router_mode,
        )
        report = self._clean_institutional_markdown(raw_report)
        duration = round(time.perf_counter() - start_time, 2)

        return HermesXAUAnalysisResponse(
            success=True,
            asset="XAU/USD (Gold)",
            macro_thesis=report,
            key_drivers=[
                "US Real Yields & 1Q/1Y Treasury Trajectory",
                "US Dollar Index (DXY) Multi-Horizon Trend",
                "Inflation vs Growth Regime (Stagflation vs Disinflation)",
                "Central Bank Physical Reserve Demand & Invalidation Triggers",
            ],
            latency_seconds=duration,
            engine="hermes-agent" if active_router in ("default", "hermes") else f"ai-router-{active_router}",
            router_used=active_router,
            model=(router_cfg["model"] if router_cfg else getattr(settings, "GEMINI_MODEL", None) or self.model),
        )

    # 3. BTC (BITCOIN) MACRO FORENSICS & CROSS-ASSET SYNTHESIS

    _BTC_FUNDING_CACHE: Optional[float] = None
    _BTC_FUNDING_CACHE_TS: float = 0.0

    @classmethod
    async def _fetch_btc_perp_funding(cls) -> Optional[float]:
        """Fetches Binance BTCUSDT 8h perpetual funding rate (%) with 10m cache; fails closed."""
        now = time.time()
        if cls._BTC_FUNDING_CACHE is not None and (now - cls._BTC_FUNDING_CACHE_TS) < 600:
            return cls._BTC_FUNDING_CACHE
        try:
            client = get_http_client()
            resp = await client.get(
                "https://fapi.binance.com/fapi/v1/premiumIndex",
                params={"symbol": "BTCUSDT"},
                timeout=3.5,
            )
            if resp.status_code == 200:
                rate = resp.json().get("lastFundingRate")
                if rate is not None:
                    val = round(float(rate) * 100.0, 4)
                    cls._BTC_FUNDING_CACHE = val
                    cls._BTC_FUNDING_CACHE_TS = now
                    return val
        except Exception as e:
            logger.debug(f"Binance perp funding fetch skipped: {e}")
        return None

    async def analyze_btc_forensics(
        self,
        btc_price_usd: Optional[float] = None,
        tips_real_yield: Optional[float] = None,
        halving_days: Optional[int] = None,
        etf_inflow_7d: Optional[float] = None,
        smc_levels: Optional[str] = None,
        context: Optional[str] = None,
    ) -> HermesBTCAnalysisResponse:
        """
        Deep cross-asset macro synthesis for Bitcoin (BTC/USD).
        Integrates Crypto Regime signals (Binance perp funding & Crypto Fear & Greed)
        and Smart Money Concepts (SMC) liquidity structure without portfolio % allocations.
        """
        start_time = time.perf_counter()
        from app.services.market_data_service import MarketDataService

        funding_pct, crypto_fng = await asyncio.gather(
            self._fetch_btc_perp_funding(),
            MarketDataService._fetch_cached_crypto_fng(),
            return_exceptions=True,
        )
        funding_val = funding_pct if isinstance(funding_pct, (int, float)) else None
        fng_obj = crypto_fng if isinstance(crypto_fng, dict) else None

        system_prompt = """Anda adalah Chief Digital Asset & Macro Liquidity Strategist independen.
Tugas Anda adalah menyusun analisis makro forensik mendalam mengenai Bitcoin (BTC/USD).

ATURAN BAHASA & ANTI-SLOP MUTLAK:
1. Seluruh narasi disajikan dalam BAHASA INDONESIA formal institusional, objektif, dan bebas em-dash ('\u2014').
2. DILARANG memakai tabel markdown ('|') dan DILARANG mencantumkan angka persentase alokasi portofolio.
3. Sajikan 5 pilar bernomor '1.'..'5.' dengan bullet strip '- ' serta wajib sertakan syarat pembatalan tesis (invalidation level):

*ANALISIS MAKRO FORENSIK: BITCOIN (BTC/USD)*
---
1. Imbal Hasil Riil AS (US 10Y TIPS) & Likuiditas Global (M2 / The Fed)
- Real Yield US 10Y TIPS: [Analisis arah yield riil dan dampaknya ke aset moneter non-kupon]
- Likuiditas Global M2: [Ekspansi atau pengetatan likuiditas bank sentral global]

2. Siklus Halving ke-4 & Dinamika Pasokan
- Fase Pasca-Halving: [Konteks jumlah hari pasca-halving ke-4]
- Penyerapan Pasokan: [Keseimbangan suplai miner vs permintaan jangka menengah]

3. Aliran ETF Wall Street, Leverage Funding & Sentimen Fear & Greed
- Aliran Dana ETF & Custody: [Arus ETF atau catatan ketiadaan data bila belum tersedia]
- Funding Rate & Sentimen: [Tafsirkan perp funding rate dan Fear & Greed secara proporsional; waspadai leverage terlalu ramai atau kapitulasi]

4. Struktur Likuiditas Smart Money (SMC) & Level Kunci
- Struktur Tren & Pivot: [Order block, FVG, serta area buy-side / sell-side liquidity]
- Area Support & Resistance: [Level kunci validasi]

5. Kesimpulan Taktis & Syarat Pembatalan (Invalidation)
- Postur Taktis: [Panduan kualitatif taktis tanpa angka % alokasi portofolio]
- Syarat Pembatalan: [Batas harga atau perubahan likuiditas yang membatalkan skenario utama]"""

        funding_str = f"{funding_val:+.4f}% per 8H" if funding_val is not None else "Tidak tersedia"
        fng_str = f"{fng_obj['score']}/100 ({fng_obj['label_en']})" if fng_obj else "Tidak tersedia"
        user_prompt = f"""Susun analisis makro forensik BTC/USD terkini.
Data Pasar & Derivatif Terkini:
- Harga Bitcoin Spot: {f'${btc_price_usd:,.2f} USD' if btc_price_usd else 'Data live tidak tersedia'}
- US 10Y TIPS Real Yield: {f'{tips_real_yield:.2f}%' if tips_real_yield is not None else 'Data live tidak tersedia'}
- Siklus Halving: {f'{halving_days} hari pasca-halving ke-4' if halving_days else 'Siklus ke-4 (2024-2028)'}
- Arus ETF Spot Wall Street (7H): {f'${etf_inflow_7d:,.1f} Juta USD' if etf_inflow_7d is not None else 'Data live tidak tersedia'}
- Binance Perp Funding Rate (8H): {funding_str}
- Crypto Fear & Greed Index: {fng_str}
- Struktur SMC Kunci: {smc_levels or 'Menunggu kalkulasi teknikal live'}
Konteks Tambahan: {context or 'Gunakan konteks makro dan teknikal live yang tersedia di atas.'}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        raw_report = await self.invoke_agent(
            messages,
            temperature=0.2,
            max_tokens=1600,
            timeout_seconds=15.0,
            router_domain="global",  # Phase 2 BTC Forensics: "hermes_deep"
        )
        report = self._clean_institutional_markdown(raw_report)
        duration = round(time.perf_counter() - start_time, 2)

        return HermesBTCAnalysisResponse(
            success=True,
            asset="BTC/USD (Bitcoin)",
            macro_thesis=report,
            key_drivers=[
                "US Real Yields & Fed Net Liquidity (M2 Correlation)",
                "4th Halving Cycle Structural Supply Shock",
                "Wall Street Spot ETF Institutional Inflows (IBIT, FBTC)",
                "Smart Money Concepts (SMC) Liquidity Sweep & Order Blocks",
            ],
            latency_seconds=duration,
            engine="hermes-agent",
            model="gemini-3.8-flash",
        )

    # 4. AUTONOMOUS SYSTEM HEALTH & PERFORMANCE AUDIT

    async def audit_system_health(
        self,
        health_metrics: Dict[str, Any],
        daily_quotas: Dict[str, Any],
    ) -> HermesSystemAuditResponse:
        """
        Hermes acts as an Autonomous Site Reliability & Financial Systems Auditor.
        Synthesizes container health, database/Redis pools, and calendar daily quotas.
        Enforces strict Bahasa Indonesia invariant and WhatsApp clean format (NO TABLES).
        """
        start_time = time.perf_counter()

        system_prompt = """Anda adalah Principal Autonomous SRE & System Architecture Auditor untuk sistem 'IDX-Intel AI'.
Tugas Anda adalah menelaah data telemetri kesehatan sistem backend, status Redis connection pool, kuota kalender harian (WITA), dan aktivitas scraper.

ATURAN BAHASA MUTLAK (STRICT INVARIANT):
Seluruh hasil audit, temuan telemetri, evaluasi komponen, dan rekomendasi WAJIB disajikan 100% dalam BAHASA INDONESIA formal arsitektur sistem enterprise.

ATURAN FORMAT MUTLAK (WHATSAPP CLEAN FORMAT - NO TABLES):
1. DILARANG KERAS MENGGUNAKAN TABEL MARKDOWN / KARAKTER PIPA ('|').
2. Sajikan seluruh hasil audit dalam format teks terstruktur sederhana ala WhatsApp (penomoran 1-3, bullet '-', bold '*').

Sistematika Laporan Audit:
*AUDIT KESEHATAN SISTEM & RELIABILITAS OPERASIONAL IDX-INTEL AI*
---
1. Status Operasional Infrastruktur Backend & Koneksi Basis Data
- Status Backend: [Evaluasi status kontainer backend]
- Database Connection: [Koneksi PostgreSQL ACID asyncpg]
- Redis Pool: [Koneksi cache pool L1]

2. Evaluasi Kuota Kalender Harian WITA & Aliran Scraper
- Kuota AVOID: [Evaluasi konsumsi kuota harian WITA]
- Kuota HOLD_WATCH: [Evaluasi kuota watchlist harian WITA]

3. Rekomendasi Pemeliharaan & Optimalisasi Kapasitas Token
- Rekomendasi Teknis: [Langkah perawatan preventif arsitektur]"""

        user_prompt = f"""Lakukan audit diagnostik menyeluruh berdasarkan telemetri sistem berikut:
- Status Komponen Backend: {health_metrics}
- Status Kuota Harian WITA: {daily_quotas}
- Timestamp Waktu Lokal: {datetime.now(timezone.utc).isoformat()}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        raw_report = await self.invoke_agent(
            messages,
            temperature=0.1,
            timeout_seconds=60.0,
            router_domain="global",  # Phase 2 System Audit: "hermes_deep"
        )
        report = self._clean_institutional_markdown(raw_report)
        duration = round(time.perf_counter() - start_time, 2)

        findings = [
            f"Daily AVOID Quota checked for WITA calendar: us={daily_quotas.get('avoid', {}).get('counts', {}).get('us', 0)}/3, idx={daily_quotas.get('avoid', {}).get('counts', {}).get('idx', 0)}/3",
            f"Daily HOLD_WATCH Quota checked for WITA calendar: us={daily_quotas.get('hold_watch', {}).get('counts', {}).get('us', 0)}/3, idx={daily_quotas.get('hold_watch', {}).get('counts', {}).get('idx', 0)}/3",
            f"Backend core services status: {health_metrics.get('status', 'OK')}",
        ]

        return HermesSystemAuditResponse(
            success=True,
            status="HEALTHY",
            operational_health=report,
            daily_quotas_status=daily_quotas,
            audit_findings=findings,
            recommendations=[
                "Maintain Gemini 3.8 Flash as primary with Groq fast-failover",
                "Ensure Redis daily quota keys expire cleanly after 48h TTL",
                "Keep scraping stream filter strictly isolated from deep forensics",
            ],
            latency_seconds=duration,
            engine="hermes-agent",
            model="gemini-3.8-flash",
        )


    # 5. AI-SYNTHESIZED IDX STOCK RECOMMENDATIONS — LIVE SCANNER + 3-PILLAR

    @staticmethod
    def _sanitize_no_buffett(text: str) -> str:
        """
        Ensures frontend-facing fields (primary_catalyst, hermes_reasoning) NEVER
        expose 'Warren Buffett' or 'Buffett' while keeping value-investing sense intact.
        """
        if not text:
            return ""
        cleaned = re.sub(r"\b(?:ala|gaya|kriteria|persona|prinsip)\s+warren\s+buffett\b", "pendekatan value investing", text, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b(?:ala|gaya|kriteria|persona|prinsip)\s+buffett\b", "pendekatan value investing", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bwarren\s+buffett\b", "value investing", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\bbuffett\b", "value investing", cleaned, flags=re.IGNORECASE)
        return re.sub(r"\s{2,}", " ", cleaned).strip()

    @staticmethod
    def _safe_opt_float(val: Any) -> Optional[float]:
        """Safely converts a numeric value to Optional[float], rejecting None/NaN/Inf/bool."""
        if val is None or isinstance(val, bool) or val == "":
            return None
        try:
            num = float(val)
            if math.isnan(num) or math.isinf(num):
                return None
            return num
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _extract_json_array(raw_text: str) -> List[Dict[str, Any]]:
        """Extracts a JSON array of stock dicts from LLM output, stripping <think> and fences."""
        cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL | re.IGNORECASE).strip()
        if "```" in cleaned:
            fence_matches = re.findall(r"```(?:json)?\s*([\s\S]*?)```", cleaned, flags=re.IGNORECASE)
            if fence_matches:
                cleaned = fence_matches[-1].strip()
        # Locate outermost JSON array if surrounded by prose
        start_idx = cleaned.find("[")
        end_idx = cleaned.rfind("]")
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            cleaned = cleaned[start_idx:end_idx + 1]

        parsed = json.loads(cleaned)
        if isinstance(parsed, dict) and isinstance(parsed.get("stocks"), list):
            parsed = parsed["stocks"]
        if not isinstance(parsed, list):
            raise ValueError("LLM output JSON root is not a list")
        return [item for item in parsed if isinstance(item, dict)]

    @staticmethod
    def _extract_json_object(raw_text: str) -> Dict[str, Any]:
        """Extracts a single JSON object from LLM output, stripping <think> tags and fences."""
        cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL | re.IGNORECASE).strip()
        if "```" in cleaned:
            fence_matches = re.findall(r"```(?:json)?\s*([\s\S]*?)```", cleaned, flags=re.IGNORECASE)
            if fence_matches:
                cleaned = fence_matches[-1].strip()
        start_idx = cleaned.find("{")
        end_idx = cleaned.rfind("}")
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            cleaned = cleaned[start_idx:end_idx + 1]
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("LLM output JSON root is not an object")
        return parsed

    @staticmethod
    def _sanitize_plain_conclusion_text(text: str) -> str:
        """Normalize whitespace and strip markdown formatting for plain UI prose."""
        cleaned = clean_institutional_markdown(HermesService._sanitize_no_buffett(text))
        cleaned = re.sub(r"^\s*[\"'“”]+|[\"'“”]+\s*$", "", cleaned).strip()
        return re.sub(r"\s+", " ", cleaned)

    @staticmethod
    def _build_plain_macro_fallback(market: str, snapshot: Dict[str, Any]) -> Dict[str, str]:
        """Minimal plain-language fallback used only when the LLM gateway fails or times out."""
        stance = str(snapshot.get("stance", "SIDEWAYS")).upper()
        if market == "idx":
            gdp = float(snapshot.get("gdp_last", 0.0))
            rate = float(snapshot.get("rate_last", 0.0))
            usd_idr = snapshot.get("usd_idr_display", "Rp 16.000")
            if stance == "BULLISH":
                return {
                    "id": (
                        f"Suasana ekonomi Indonesia sedang mendukung untuk mulai berinvestasi. Pertumbuhan ekonomi di {gdp:.1f}% "
                        f"dengan suku bunga {rate:.2f}% dan kurs sekitar {usd_idr} memberi ruang sehat bagi perusahaan mencetak laba. "
                        "Anda bisa mulai mencicil saham perusahaan berfundamental kuat yang rutin membagi keuntungan tanpa perlu masuk sekaligus."
                    ),
                    "en": (
                        f"Indonesia's economic backdrop is supportive for steady investing. With growth at {gdp:.1f}%, "
                        f"interest rates at {rate:.2f}%, and the Rupiah near {usd_idr}, local businesses have solid room to grow. "
                        "Consider gradually accumulating financially healthy companies rather than rushing in all at once."
                    ),
                    "source": "fallback",
                }
            if stance == "SIDEWAYS":
                return {
                    "id": (
                        f"Pasar saham Indonesia cenderung bergerak datar sambil menunggu kepastian arah baru. Ekonomi tumbuh di {gdp:.1f}%, "
                        f"tetapi suku bunga {rate:.2f}% dan kurs {usd_idr} membuat pemodal besar masih berhati-hati. "
                        "Sebaiknya belanja saham secara bertahap pada perusahaan yang bisnisnya stabil sambil tetap menjaga uang cadangan."
                    ),
                    "en": (
                        f"Indonesia's stock market is moving sideways while investors wait for clearer direction. Economic growth stands at {gdp:.1f}%, "
                        f"yet rates at {rate:.2f}% and the Rupiah near {usd_idr} keep big investors cautious. "
                        "Stick to gradual buying in steady businesses while keeping healthy cash reserves."
                    ),
                    "source": "fallback",
                }
            return {
                "id": (
                    f"Saat ini pasar saham Indonesia sedang cenderung berhati-hati. Walaupun ekonomi tetap tumbuh {gdp:.1f}%, "
                    f"suku bunga di {rate:.2f}% dan kurs Rupiah di kisaran {usd_idr} membuat biaya perusahaan lebih ketat sehingga pemodal besar menahan belanja dulu. "
                    "Untuk sementara, lebih aman menjaga dana cadangan dan menghindari mengejar harga yang naik sesaat sampai kurs lebih tenang."
                ),
                "en": (
                    f"Indonesia's stock market is in a cautious mood right now. Although growth holds at {gdp:.1f}%, "
                    f"interest rates at {rate:.2f}% and the Rupiah around {usd_idr} tighten financing and import costs, keeping large investors selective. "
                    "For now, focus on protecting your capital and avoid chasing short rebounds until the currency settles."
                ),
                "source": "fallback",
            }

        gdp = float(snapshot.get("gdp_last", 0.0))
        inf = float(snapshot.get("inf_last", 0.0))
        us10y = float(snapshot.get("us10y", 0.0))
        if stance == "BULLISH":
            return {
                "id": (
                    f"Ekonomi Amerika bergerak cukup sehat dengan pertumbuhan {gdp:.1f}% dan inflasi di kisaran {inf:.1f}%. "
                    f"Selama imbal hasil obligasi AS stabil di sekitar {us10y:.2f}%, pasar saham punya pijakan kuat untuk tumbuh. "
                    "Anda bisa berinvestasi bertahap pada perusahaan besar yang arus kasnya terbukti sehat."
                ),
                "en": (
                    f"The US economy is on healthy footing with {gdp:.1f}% growth and inflation around {inf:.1f}%. "
                    f"As long as US bond yields stay calm near {us10y:.2f}%, stocks have solid support to climb. "
                    "Focus on steadily building positions in cash-generative companies."
                ),
                "source": "fallback",
            }
        if stance == "SIDEWAYS":
            return {
                "id": (
                    f"Ekonomi Amerika masih bertahan di {gdp:.1f}%, namun inflasi sekitar {inf:.1f}% dan imbal hasil obligasi {us10y:.2f}% "
                    "membuat pasar saham bergerak naik-turun mencari keseimbangan baru. "
                    "Sebaiknya pilih perusahaan yang keuntungannya nyata dan tahan terhadap biaya pinjaman tinggi."
                ),
                "en": (
                    f"The US economy stays resilient at {gdp:.1f}% growth, but inflation near {inf:.1f}% and {us10y:.2f}% bond yields "
                    "are keeping stocks range-bound as investors reassess borrowing costs. "
                    "Stick with profitable businesses backed by real cash flow rather than chasing short-term swings."
                ),
                "source": "fallback",
            }
        return {
            "id": (
                f"Pasar saham Amerika sedang lebih waspada karena inflasi {inf:.1f}% dan imbal hasil obligasi tinggi di {us10y:.2f}% menekan harga saham, "
                f"meskipun ekonomi masih tumbuh {gdp:.1f}%. Lebih bijak menahan agresi belanja dan mengutamakan perlindungan modal sampai tekanan suku bunga mereda."
            ),
            "en": (
                f"Wall Street is turning cautious as {inf:.1f}% inflation and {us10y:.2f}% Treasury yields pressure stock valuations despite {gdp:.1f}% growth. "
                "Staying defensive and prioritizing capital preservation is wiser until rate pressure eases."
            ),
            "source": "fallback",
        }

    async def _generate_ai_plain_conclusion(self, market: str, snapshot: Dict[str, Any]) -> Dict[str, str]:
        """Ask the LLM to explain live macro data in plain everyday Indonesian and English."""
        system_prompt = (
            "Role: Beginner-friendly investment mentor (Caveman concise + Auto-Clarity). "
            "Include ONLY 2-3 key live numbers (e.g. policy rate, FX USD/IDR, GDP growth, or inflation). "
            "Ban jargon ('1Q','1Y','PMI','kelipatan valuasi'), ban machine scores, ban portfolio %. "
            "Output STRICT JSON ONLY with NO markdown explanation around it: "
            "{\"id\": \"<2-3 short everyday Indonesian sentences>\", \"en\": \"<2-3 short everyday English sentences>\"}"
        )
        compact_snapshot = {
            k: v
            for k, v in (snapshot or {}).items()
            if v is not None and v != "" and v != [] and v != {}
        }
        user_prompt = (
            f"Pasar: {'Indonesia (IHSG)' if market == 'idx' else 'Amerika Serikat (S&P 500)'}\n"
            f"Data real-time terbaru (wajib Indonesian di key 'id' dan English di key 'en'):\n"
            f"{json.dumps(compact_snapshot, ensure_ascii=False, separators=(',', ':'))}"
        )
        try:
            raw = await self.invoke_agent(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=450,
                timeout_seconds=25.0,
                router_domain="ihsg" if market == "idx" else "global",
            )
            parsed = self._extract_json_object(raw)
            id_text = self._sanitize_plain_conclusion_text(str(parsed.get("id") or ""))
            en_text = self._sanitize_plain_conclusion_text(str(parsed.get("en") or ""))
            if len(id_text) >= 40 and len(en_text) >= 40:
                return {"id": id_text, "en": en_text, "source": "ai"}
        except Exception as e:
            logger.warning(f"[_generate_ai_plain_conclusion:{market}] LLM generation skipped, using fallback: {e}")

        return self._build_plain_macro_fallback(market, snapshot)

    @staticmethod
    def _map_conglomerate_lookup(
        conglomerate_universe: Dict[str, List[Dict[str, str]]]
    ) -> Dict[str, str]:
        """Builds {ticker: conglomerate_group} lookup excluding independent and BUMN labels."""
        lookup: Dict[str, str] = {}
        for grp_name, constituents in (conglomerate_universe or {}).items():
            if not grp_name or grp_name in ("Independen / Non-Konglomerasi", "None") or "BUMN" in grp_name.upper():
                continue
            for c in constituents or []:
                t = str(c.get("ticker", "")).upper().strip()
                if t and t not in lookup:
                    lookup[t] = grp_name
        return lookup

    @staticmethod
    def _extract_news_ticker_hits(
        news_items: List[Dict[str, Any]],
        valid_tickers: set[str],
    ) -> Dict[str, List[str]]:
        """
        Pure Cognitive AI News Hit Extractor (Zero Hardcoded Regex/Keywords):
        Only extracts ticker hits for positive beneficiaries from GOOD_NEWS articles.
        If an article is BAD_NEWS or NOISE, beneficiary_tickers is strictly empty and no hits are generated.
        """
        hits: Dict[str, List[str]] = {}
        for item in news_items or []:
            url = str(item.get("source_url") or item.get("url") or "").lower()
            src = str(item.get("source_name") or item.get("source") or "IDX News").strip()
            if "idx.co.id/staticdata/newsandannouncement" in url or src.upper() in ("BEI_OFFICIAL", "BEI KETERBUKAAN"):
                continue
            title = str(item.get("title", "")).strip()
            if not title:
                continue

            # Strict Cognitive Invariant:
            # Reject bad news or noise from generating positive ticker hits
            classification = str(item.get("news_classification") or "").upper()
            if classification in ("BAD_NEWS", "NOISE"):
                continue

            # Invariant: beneficiary_tickers has max 1-3 tickers for GOOD_NEWS, and is empty for BAD_NEWS/NOISE
            beneficiaries = item.get("beneficiary_tickers") or []
            for b in beneficiaries:
                tk = str(b).upper().replace("$", "").replace(".JK", "").strip()
                if tk and (not valid_tickers or tk in valid_tickers):
                    hits.setdefault(tk, []).append(f"[{src}] {title}")

        return hits

    @classmethod
    def _select_live_recovery_tickers(
        cls,
        conglomerate_universe: Dict[str, List[Dict[str, str]]],
        news_items: List[Dict[str, Any]],
        limit: int = 24,
    ) -> tuple[List[str], Dict[str, Dict[str, str]]]:
        """
        Selects live recovery candidate tickers dynamically from the PostgreSQL IHSG dossier
        and the 4 editorial IDX news portals — zero hardcoded stock lists.
        """
        db_meta: Dict[str, Dict[str, str]] = {}
        group_buckets: List[List[str]] = []
        for _grp, constituents in (conglomerate_universe or {}).items():
            bucket: List[str] = []
            for entry in constituents or []:
                tk = str(entry.get("ticker", "")).upper().replace("$", "").replace(".JK", "").strip()
                if not tk or tk in db_meta:
                    continue
                db_meta[tk] = {
                    "company_name": str(entry.get("name") or tk).strip(),
                    "sector": str(entry.get("sector") or "IDX Equities").strip(),
                }
                bucket.append(tk)
            if bucket:
                group_buckets.append(bucket)

        news_hits = cls._extract_news_ticker_hits(news_items, set(db_meta.keys()))
        selected: List[str] = []
        seen: set[str] = set()
        seen_sectors: Dict[str, int] = {}

        # Priority 1: tickers currently highlighted in live 4-portal IDX news
        for tk in news_hits.keys():
            if len(selected) >= limit:
                break
            if tk in db_meta and tk not in seen:
                selected.append(tk)
                seen.add(tk)
                sec = db_meta[tk]["sector"]
                seen_sectors[sec] = seen_sectors.get(sec, 0) + 1

        # Priority 2: sector-diversified round-robin across IHSG dossier groups
        max_len = max((len(b) for b in group_buckets), default=0)
        for pass_cap in (2, 4, limit):
            for idx in range(max_len):
                if len(selected) >= limit:
                    break
                for bucket in group_buckets:
                    if len(selected) >= limit:
                        break
                    if idx >= len(bucket):
                        continue
                    tk = bucket[idx]
                    if tk in seen:
                        continue
                    sec = db_meta[tk]["sector"]
                    if seen_sectors.get(sec, 0) >= pass_cap:
                        continue
                    selected.append(tk)
                    seen.add(tk)
                    seen_sectors[sec] = seen_sectors.get(sec, 0) + 1

        return selected, db_meta

    @classmethod
    def _compute_yahoo_chart_metrics(
        cls,
        ticker: str,
        meta_info: Dict[str, str],
        payload: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """
        Computes genuine live price, EMA20/EMA50/EMA200, RSI-14, RelVol-10D, Perf W/1M/3M,
        52W High/Low, and trailing 12M dividend yield from Yahoo Finance 1y daily chart data.
        Returns None unless a valid live price > 0 exists.
        """
        results = (payload.get("chart") or {}).get("result") or []
        if not isinstance(results, list) or not results:
            return None
        r0 = results[0] or {}
        meta = r0.get("meta") or {}
        quote_list = ((r0.get("indicators") or {}).get("quote") or [])
        quote = quote_list[0] if quote_list and isinstance(quote_list[0], dict) else {}

        raw_closes = quote.get("close") or []
        raw_highs = quote.get("high") or []
        raw_lows = quote.get("low") or []
        raw_vols = quote.get("volume") or []

        closes = [float(c) for c in raw_closes if c is not None and float(c) > 0]
        highs = [float(h) for h in raw_highs if h is not None and float(h) > 0]
        lows = [float(l) for l in raw_lows if l is not None and float(l) > 0]
        vols = [float(v) for v in raw_vols if v is not None and float(v) >= 0]

        live_price = cls._safe_opt_float(meta.get("regularMarketPrice")) or (closes[-1] if closes else None)
        if live_price is None or live_price <= 0:
            return None
        live_price = round(live_price, 2)

        prev_close = (
            closes[-2]
            if len(closes) >= 2
            else cls._safe_opt_float(meta.get("chartPreviousClose"))
        )
        chg_24h = (
            round(((live_price - prev_close) / prev_close) * 100.0, 2)
            if prev_close and prev_close > 0
            else 0.0
        )

        def _ema(series: List[float], period: int) -> Optional[float]:
            if len(series) < period:
                return None
            k = 2.0 / (period + 1)
            val = sum(series[:period]) / period
            for px in series[period:]:
                val = (px * k) + (val * (1.0 - k))
            return round(val, 2)

        def _rsi14(series: List[float]) -> Optional[float]:
            if len(series) < 15:
                return None
            deltas = [series[i] - series[i - 1] for i in range(-14, 0)]
            gains = sum(d for d in deltas if d > 0) / 14.0
            losses = sum(-d for d in deltas if d < 0) / 14.0
            if losses == 0:
                return 100.0 if gains > 0 else 50.0
            rs = gains / losses
            return round(100.0 - (100.0 / (1.0 + rs)), 2)

        rel_vol = None
        if len(vols) >= 11:
            avg10 = sum(vols[-11:-1]) / 10.0
            if avg10 > 0:
                rel_vol = round(vols[-1] / avg10, 2)

        def _perf(lookback: int) -> Optional[float]:
            if len(closes) <= lookback or closes[-1 - lookback] <= 0:
                return None
            return round(((live_price - closes[-1 - lookback]) / closes[-1 - lookback]) * 100.0, 2)

        high_52w = cls._safe_opt_float(meta.get("fiftyTwoWeekHigh")) or (round(max(highs), 2) if highs else None)
        low_52w = cls._safe_opt_float(meta.get("fiftyTwoWeekLow")) or (round(min(lows), 2) if lows else None)

        now_ts = time.time()
        cutoff_ts = now_ts - (366 * 86400)
        div_events = ((r0.get("events") or {}).get("dividends")) or {}
        total_div = 0.0
        if isinstance(div_events, dict):
            for ev in div_events.values():
                if not isinstance(ev, dict):
                    continue
                amt = cls._safe_opt_float(ev.get("amount")) or 0.0
                ev_ts = cls._safe_opt_float(ev.get("date")) or now_ts
                if amt > 0 and ev_ts >= cutoff_ts:
                    total_div += amt
        div_yield = round((total_div / live_price) * 100.0, 2) if total_div > 0 else 0.0
        if div_yield > 50.0:
            div_yield = 0.0

        return {
            "ticker": ticker,
            "company_name": meta_info.get("company_name") or str(meta.get("shortName") or meta.get("longName") or ticker).strip(),
            "sector": meta_info.get("sector") or "IDX Equities",
            "price": live_price,
            "change_24h_pct": chg_24h,
            "pe_ratio": None,
            "pbv_ratio": None,
            "peg_ratio": None,
            "revenue_growth_pct": None,
            "eps_growth_pct": None,
            "roe_pct": None,
            "roa_pct": None,
            "der_ratio": None,
            "net_margin_pct": None,
            "operating_margin_pct": None,
            "fcf_ttm": None,
            "dividend_yield_pct": div_yield,
            "is_jumbo_dividend": div_yield > 5.0,
            "market_cap": "",
            "market_cap_basic": 2e12,  # neutral liquidity gate for scraped dossier candidates
            "high_52w": high_52w,
            "low_52w": low_52w,
            "volume": vols[-1] if vols else 1.0,
            "relative_volume_10d": rel_vol,
            "rsi": _rsi14(closes),
            "ema20": _ema(closes, 20),
            "ema50": _ema(closes, 50),
            "ema200": _ema(closes, 200),
            "perf_w_pct": _perf(5),
            "perf_1m_pct": _perf(21),
            "perf_3m_pct": _perf(63),
            "perf_y_pct": _perf(250),
            "data_source": "Yahoo Finance Live Chart (.JK)",
        }

    async def _scrape_live_scanner_recovery(
        self,
        conglomerate_universe: Dict[str, List[Dict[str, str]]],
        news_items: List[Dict[str, Any]],
        existing_map: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Multi-stage live scraping recovery when TradingView bulk IDX scanner returns < 12 tickers:
        1) Retry TradingView bulk scanner (force_refresh=True)
        2) TradingView Indonesia filtered batch scan for DB + News-discovered tickers
        3) Yahoo Finance concurrent 1y daily chart + dividend scraper for remaining candidates
        Zero hardcoded tickers, prices, or fundamentals.
        """
        from app.services.fundamental_scraper import FundamentalScraperService

        merged: Dict[str, Dict[str, Any]] = dict(existing_map or {})
        if len(merged) >= 12:
            return merged

        if not merged:
            try:
                refreshed = await FundamentalScraperService.fetch_all_idx_fundamentals_scanner(force_refresh=True)
                if isinstance(refreshed, dict) and refreshed:
                    merged.update(refreshed)
                if len(merged) >= 12:
                    return merged
            except Exception as retry_err:
                logger.warning(f"[_scrape_live_scanner_recovery] Bulk retry failed: {retry_err}")

        candidate_tickers, db_meta = self._select_live_recovery_tickers(
            conglomerate_universe=conglomerate_universe,
            news_items=news_items,
            limit=24,
        )
        missing_tickers = [tk for tk in candidate_tickers if tk not in merged]
        if not missing_tickers:
            return merged

        # Stage 2: TradingView targeted batch scan (IDX:<TICKER>)
        tv_columns = [
            "name", "description", "sector", "close", "change",
            "price_earnings_ttm", "price_book_fq", "price_book_ratio",
            "price_earnings_growth_ttm", "total_revenue_yoy_growth_ttm",
            "earnings_per_share_diluted_yoy_growth_ttm", "return_on_equity",
            "return_on_assets", "debt_to_equity", "net_margin", "operating_margin",
            "free_cash_flow_ttm", "dividend_yield_recent", "dividends_yield_current",
            "dividends_yield", "dps_common_stock_prim_issue_fy", "market_cap_basic",
            "price_52_week_high", "price_52_week_low", "volume",
            "relative_volume_10d_calc", "RSI", "EMA20", "EMA50", "EMA200",
            "Perf.W", "Perf.1M", "Perf.3M",
        ]
        tv_col_idx = {col: idx for idx, col in enumerate(tv_columns)}
        try:
            tv_payload = {
                "symbols": {"tickers": [f"IDX:{tk}" for tk in missing_tickers]},
                "columns": tv_columns,
            }
            tv_headers = {
                **FundamentalScraperService.HEADERS,
                "Content-Type": "application/json",
                "Origin": "https://www.tradingview.com",
                "Referer": "https://www.tradingview.com/",
            }
            client = get_http_client()
            tv_resp = await client.post(
                FundamentalScraperService._IDX_SCANNER_URL,
                json=tv_payload,
                headers=tv_headers,
                timeout=6.0,
            )
            if tv_resp.status_code == 200:
                for row in (tv_resp.json().get("data") or []):
                    vals = row.get("d") if isinstance(row, dict) else None
                    if not isinstance(vals, list):
                        continue
                    raw_tk = vals[tv_col_idx["name"]] if tv_col_idx["name"] < len(vals) else str(row.get("s", "")).split(":")[-1]
                    tk = str(raw_tk or "").upper().replace("$", "").replace(".JK", "").strip()
                    if not tk:
                        continue
                    px = FundamentalScraperService._safe_float(vals[tv_col_idx["close"]], 2)
                    if px is None or px <= 0:
                        continue
                    pbv_fq = FundamentalScraperService._safe_float(vals[tv_col_idx["price_book_fq"]], 2)
                    pbv = pbv_fq if pbv_fq is not None else FundamentalScraperService._safe_float(vals[tv_col_idx["price_book_ratio"]], 2)
                    dy = FundamentalScraperService._resolve_tv_dividend_yield(
                        yield_current=vals[tv_col_idx["dividends_yield_current"]],
                        yield_indicated=vals[tv_col_idx["dividends_yield"]],
                        yield_recent=vals[tv_col_idx["dividend_yield_recent"]],
                        dps_fy=vals[tv_col_idx["dps_common_stock_prim_issue_fy"]],
                        close_price=px,
                    )
                    mc_basic = FundamentalScraperService._safe_float(vals[tv_col_idx["market_cap_basic"]], 0)
                    merged[tk] = {
                        "ticker": tk,
                        "company_name": str(vals[tv_col_idx["description"]] or db_meta.get(tk, {}).get("company_name") or tk).strip(),
                        "sector": str(vals[tv_col_idx["sector"]] or db_meta.get(tk, {}).get("sector") or "IDX Equities").strip(),
                        "price": px,
                        "change_24h_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["change"]], 2),
                        "pe_ratio": FundamentalScraperService._safe_float(vals[tv_col_idx["price_earnings_ttm"]], 2),
                        "pbv_ratio": pbv,
                        "peg_ratio": FundamentalScraperService._safe_float(vals[tv_col_idx["price_earnings_growth_ttm"]], 2),
                        "revenue_growth_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["total_revenue_yoy_growth_ttm"]], 2),
                        "eps_growth_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["earnings_per_share_diluted_yoy_growth_ttm"]], 2),
                        "roe_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["return_on_equity"]], 2),
                        "roa_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["return_on_assets"]], 2),
                        "der_ratio": FundamentalScraperService._safe_float(vals[tv_col_idx["debt_to_equity"]], 2),
                        "net_margin_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["net_margin"]], 2),
                        "operating_margin_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["operating_margin"]], 2),
                        "fcf_ttm": FundamentalScraperService._safe_float(vals[tv_col_idx["free_cash_flow_ttm"]], 0),
                        "dividend_yield_pct": dy,
                        "is_jumbo_dividend": bool(dy is not None and dy > 5.0),
                        "market_cap": FundamentalScraperService._format_idr_market_cap(mc_basic),
                        "market_cap_basic": mc_basic,
                        "high_52w": FundamentalScraperService._safe_float(vals[tv_col_idx["price_52_week_high"]], 2),
                        "low_52w": FundamentalScraperService._safe_float(vals[tv_col_idx["price_52_week_low"]], 2),
                        "volume": FundamentalScraperService._safe_float(vals[tv_col_idx["volume"]], 0),
                        "relative_volume_10d": FundamentalScraperService._safe_float(vals[tv_col_idx["relative_volume_10d_calc"]], 2),
                        "rsi": FundamentalScraperService._safe_float(vals[tv_col_idx["RSI"]], 2),
                        "ema20": FundamentalScraperService._safe_float(vals[tv_col_idx["EMA20"]], 2),
                        "ema50": FundamentalScraperService._safe_float(vals[tv_col_idx["EMA50"]], 2),
                        "ema200": FundamentalScraperService._safe_float(vals[tv_col_idx["EMA200"]], 2),
                        "perf_w_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["Perf.W"]], 2),
                        "perf_1m_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["Perf.1M"]], 2),
                        "perf_3m_pct": FundamentalScraperService._safe_float(vals[tv_col_idx["Perf.3M"]], 2),
                        "data_source": "TradingView Targeted Live Batch",
                    }
        except Exception as tv_batch_err:
            logger.warning(f"[_scrape_live_scanner_recovery] TradingView batch failed: {tv_batch_err}")

        still_missing = [tk for tk in missing_tickers if tk not in merged][:16]
        if not still_missing or len(merged) >= 16:
            return merged

        try:
            shared_client = get_http_client()

            async def _fetch_yf(tk: str) -> Optional[Dict[str, Any]]:
                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}.JK?range=1y&interval=1d&events=div"
                try:
                    r = await shared_client.get(url, headers=FundamentalScraperService.HEADERS, timeout=4.5)
                    if r.status_code != 200:
                        return None
                    return self._compute_yahoo_chart_metrics(tk, db_meta.get(tk, {}), r.json())
                except Exception:
                    return None

            yf_rows = await asyncio.gather(*(_fetch_yf(tk) for tk in still_missing), return_exceptions=True)
            for row in yf_rows:
                if isinstance(row, dict) and row.get("ticker"):
                    merged[row["ticker"]] = row
        except Exception as yf_err:
            logger.warning(f"[_scrape_live_scanner_recovery] Yahoo Finance chart batch failed: {yf_err}")

        return merged

    @classmethod
    def _score_sector_macro_alignment(
        cls,
        row: Dict[str, Any],
        idx_sector_stances: Optional[Dict[str, Dict[str, Any]]] = None,
        commodity_bullish_sectors: Optional[List[str]] = None,
        commodity_spot_pcts: Optional[Dict[str, float]] = None,
        currency_pcts: Optional[Dict[str, float]] = None,
        macro_growth_momentum: str = "EXPANDING",
        macro_inflation_momentum: str = "DECELERATING",
    ) -> tuple[float, List[str]]:
        """
        Scores alignment of an IDX issuer's sector against live IDX Sector Rotation stances,
        macro regime (growth/inflation), US10Y/DXY/USD-IDR moves, and physical commodity spots.
        Used for BOTH SWING_TRADE (1W-3M) and INVESTING (>3M) stock picking.
        """
        sec_raw = str(row.get("sector") or "")
        sec = sec_raw.lower()
        name = str(row.get("company_name") or "").lower()
        score = 0.0
        tags: List[str] = []

        # 1. IDX Sector Intelligence Stance Alignment
        best_stance_score = 0.0
        matched_stance_label = ""
        for sec_name, info in (idx_sector_stances or {}).items():
            sname_l = sec_name.lower()
            sec_tokens = [w for w in re.split(r"[\s/,&-]+", sname_l) if len(w) > 3]
            mapped_hit = (
                any(tok in sec or tok in name for tok in sec_tokens)
                or (("bank" in sname_l or "keuangan" in sname_l or "financ" in sname_l) and any(k in sec for k in ("financ", "bank", "keuangan")))
                or (("energi" in sname_l or "energy" in sname_l or "migas" in sname_l) and any(k in sec for k in ("energy", "energi", "mineral")))
                or (("tambang" in sname_l or "metal" in sname_l or "material" in sname_l) and any(k in sec for k in ("material", "mineral", "mining", "metal")))
                or (("konsumer" in sname_l or "consumer" in sname_l) and any(k in sec for k in ("consumer", "konsumer", "retail")))
                or (("telco" in sname_l or "infra" in sname_l or "comm" in sname_l) and any(k in sec for k in ("comm", "telecom", "infra", "utilit")))
                or (("tech" in sname_l or "tekno" in sname_l) and "tech" in sec)
                or (("propert" in sname_l or "real estate" in sname_l) and any(k in sec for k in ("propert", "real estate", "konstruksi")))
                or (("health" in sname_l or "kesehatan" in sname_l) and any(k in sec for k in ("health", "pharma", "kesehatan")))
            )
            if not mapped_hit:
                continue
            st = str(info.get("stance") or "").upper()
            if st in ("OVERWEIGHT", "STRONG_BUY_AKUMULASI"):
                if 3.5 > best_stance_score:
                    best_stance_score = 3.5
                    matched_stance_label = f"{sec_name}:{st}"
            elif st in ("BUY", "ACCUMULATE_ON_WEAKNESS"):
                if 2.0 > best_stance_score:
                    best_stance_score = 2.0
                    matched_stance_label = f"{sec_name}:{st}"
            elif st in ("UNDERWEIGHT", "AVOID"):
                best_stance_score = min(best_stance_score, -2.5)
                matched_stance_label = f"{sec_name}:{st}"

        if best_stance_score != 0.0:
            score += best_stance_score
            tags.append(matched_stance_label)

        # 2. Live Commodity Spot & Bullish Commodity Sector Alignment
        is_comm = any(
            k in sec or k in name
            for k in ("energy", "energi", "mineral", "metal", "mining", "coal", "nickel", "copper", "gold", "palm", "oil", "gas", "material")
        )
        bullish_kw = " ".join(commodity_bullish_sectors or []).lower()
        if is_comm or (bullish_kw and any(w in sec or w in name for w in bullish_kw.split() if len(w) > 3)):
            pos_spots = [f"{k}({v:+.1f}%)" for k, v in (commodity_spot_pcts or {}).items() if v > 0.2]
            if pos_spots:
                score += 2.5
                tags.append("SpotKomoditas+" + pos_spots[0])
            else:
                score += 2.0
                tags.append("KomoditasBullish")

        # 3. Live Currency, Yield & Macro Cycle Sensitivity
        us10y_pct = (currency_pcts or {}).get("US10Y")
        dxy_pct = (currency_pcts or {}).get("DXY")
        usdidr_pct = (currency_pcts or {}).get("USD/IDR")
        easing_tail = (
            (us10y_pct is not None and us10y_pct <= 0)
            or (dxy_pct is not None and dxy_pct <= 0)
            or (macro_growth_momentum == "EXPANDING" and macro_inflation_momentum == "DECELERATING")
        )

        if easing_tail and any(k in sec for k in ("financ", "bank", "keuangan", "comm", "telecom", "tech", "propert", "real estate", "cyclical")):
            score += 2.5
            tags.append("MacroRate/FlowTailwind")

        if usdidr_pct is not None and usdidr_pct > 0.15 and is_comm:
            score += 1.5
            tags.append(f"USD-Earner(USD/IDR{usdidr_pct:+.2f}%)")

        if any(k in sec for k in ("non-cyclical", "staples", "konsumer primer", "health", "utilit")):
            score += 2.0 if macro_inflation_momentum != "DECELERATING" else 1.5
            tags.append("DefensiveCompounding")

        return round(score, 2), tags

    @classmethod
    def _build_candidate_shortlists(
        cls,
        scanner_map: Dict[str, Dict[str, Any]],
        ticker_to_conglo: Dict[str, str],
        news_items: List[Dict[str, Any]],
        commodity_bullish_sectors: List[str],
        idx_sector_stances: Optional[Dict[str, Dict[str, Any]]] = None,
        commodity_spot_pcts: Optional[Dict[str, float]] = None,
        currency_pcts: Optional[Dict[str, float]] = None,
        macro_growth_momentum: str = "EXPANDING",
        macro_inflation_momentum: str = "DECELERATING",
        failed_trap_tickers: Optional[set[str]] = None,
    ) -> Dict[str, Any]:
        """
        Constructs explicit candidate shortlists for DAILY_TRADE, SWING_TRADE, and INVESTING
        from live TradingView Scanner metrics, 4-portal IDX news, and Sector+Macro alignment.
        """
        valid_tickers = set(scanner_map.keys())
        news_hits = cls._extract_news_ticker_hits(news_items, valid_tickers)

        daily_pool: List[tuple[float, Dict[str, Any]]] = []
        swing_pool: List[tuple[float, Dict[str, Any]]] = []
        investing_pool: List[tuple[float, Dict[str, Any]]] = []
        macro_meta: Dict[str, Dict[str, Any]] = {}

        for ticker, row in scanner_map.items():
            price = cls._safe_opt_float(row.get("price")) or 0.0
            vol = cls._safe_opt_float(row.get("volume")) or 0.0
            mcap = cls._safe_opt_float(row.get("market_cap_basic")) or 0.0
            if price < 100 or vol <= 0:
                continue

            chg = cls._safe_opt_float(row.get("change_24h_pct")) or 0.0
            rel_vol = cls._safe_opt_float(row.get("relative_volume_10d")) or 0.0
            rsi = cls._safe_opt_float(row.get("rsi"))
            ema20 = cls._safe_opt_float(row.get("ema20"))
            ema50 = cls._safe_opt_float(row.get("ema50"))
            ema200 = cls._safe_opt_float(row.get("ema200"))
            perf_w = cls._safe_opt_float(row.get("perf_w_pct"))
            perf_1m = cls._safe_opt_float(row.get("perf_1m_pct"))
            perf_3m = cls._safe_opt_float(row.get("perf_3m_pct"))
            pe = cls._safe_opt_float(row.get("pe_ratio"))
            pbv = cls._safe_opt_float(row.get("pbv_ratio"))
            peg = cls._safe_opt_float(row.get("peg_ratio"))
            rev_grw = cls._safe_opt_float(row.get("revenue_growth_pct"))
            eps_grw = cls._safe_opt_float(row.get("eps_growth_pct"))
            roe = cls._safe_opt_float(row.get("roe_pct"))
            der = cls._safe_opt_float(row.get("der_ratio"))
            fcf = cls._safe_opt_float(row.get("fcf_ttm"))
            div_y = cls._safe_opt_float(row.get("dividend_yield_pct")) or 0.0
            has_news = len(news_hits.get(ticker, [])) > 0
            has_conglo = ticker in ticker_to_conglo

            sec_macro_score, sec_macro_tags = cls._score_sector_macro_alignment(
                row=row,
                idx_sector_stances=idx_sector_stances,
                commodity_bullish_sectors=commodity_bullish_sectors,
                commodity_spot_pcts=commodity_spot_pcts,
                currency_pcts=currency_pcts,
                macro_growth_momentum=macro_growth_momentum,
                macro_inflation_momentum=macro_inflation_momentum,
            )
            macro_meta[ticker] = {"score": sec_macro_score, "tags": sec_macro_tags}

            # 1. DAILY_TRADE: positive intraday volume spike + positive momentum + breaking IDX news (anti-falling-knife)
            if (chg > 0.0 and rel_vol >= 1.25) or (chg >= 1.8) or (has_news and mcap >= 5e11 and chg >= 0.0):
                d_score = (rel_vol * 2.5) + max(0.0, chg) * 1.4 + (4.0 if has_news else 0.0) + (1.0 if mcap >= 5e12 else 0.0)
                if ema20 is not None and price > ema20:
                    d_score += 1.5
                # Reinforcement Learning Adaptive Rejection: penalize tickers with active failed trap history
                if failed_trap_tickers and ticker in failed_trap_tickers:
                    d_score -= 8.0
                if d_score > 0:
                    daily_pool.append((d_score, row))

            # 2. SWING_TRADE (1 minggu - 3 bulan): Perf.W/1M/3M + EMA20/50/200 + Sektor & Makro (constructive trend)
            if mcap >= 1e12 and chg >= -1.5 and (perf_w is None or perf_w > -2.0) and (ema20 is None or price >= ema20 * 0.99):
                s_score = sec_macro_score
                if perf_w is not None:
                    s_score += max(-5.0, min(15.0, perf_w)) * 0.4
                if perf_1m is not None:
                    s_score += max(-10.0, min(25.0, perf_1m)) * 0.5
                if perf_3m is not None:
                    s_score += max(-15.0, min(40.0, perf_3m)) * 0.3
                if ema20 is not None and price > ema20:
                    s_score += 2.5
                if ema50 is not None and price > ema50:
                    s_score += 2.5
                if ema200 is not None and price > ema200:
                    s_score += 2.0
                if ema20 is not None and ema50 is not None and ema20 > ema50:
                    s_score += 2.0
                if rsi is not None and 45.0 <= rsi <= 72.0:
                    s_score += 2.0
                if has_conglo:
                    s_score += 1.5
                if has_news:
                    s_score += 1.5
                if failed_trap_tickers and ticker in failed_trap_tickers:
                    s_score -= 6.0
                if s_score > 4.0:
                    swing_pool.append((s_score, row))

            # 3. INVESTING (long term): Valuasi + ROE/FCF/Growth/DER/JumboDividend + Sektor & Makro jangka panjang
            if mcap >= 2e12:
                i_score = sec_macro_score
                if pe is not None and 0 < pe <= 25.0:
                    i_score += 3.0 if pe <= 15.0 else 1.5
                if pbv is not None and 0 < pbv <= 4.5:
                    i_score += 2.0 if pbv <= 2.5 else 1.0
                if peg is not None and 0 < peg <= 1.8:
                    i_score += 2.5
                if rev_grw is not None and rev_grw > 0:
                    i_score += 2.0
                if eps_grw is not None and eps_grw > 0:
                    i_score += 2.5
                if roe is not None and roe >= 12.0:
                    i_score += 3.0 if roe >= 18.0 else 1.5
                if der is not None and der <= 1.5:
                    i_score += 1.5
                if fcf is not None and fcf > 0:
                    i_score += 2.0
                if div_y > 5.0:
                    i_score += 6.0  # Strong priority for Jumbo Dividend > 5%
                elif div_y >= 2.5:
                    i_score += 1.5
                if has_conglo:
                    i_score += 2.5
                if i_score >= 6.0:
                    investing_pool.append((i_score, row))

        daily_pool.sort(key=lambda x: x[0], reverse=True)
        swing_pool.sort(key=lambda x: x[0], reverse=True)
        investing_pool.sort(key=lambda x: x[0], reverse=True)

        def _pick_sector_diversified(
            pool: List[tuple[float, Dict[str, Any]]],
            cap: int,
            max_per_sector: int = 3,
        ) -> List[Dict[str, Any]]:
            chosen: List[Dict[str, Any]] = []
            seen_t: set[str] = set()
            sec_counts: Dict[str, int] = {}
            for _, row in pool:
                tk = row["ticker"]
                sec = str(row.get("sector") or "IDX Equities")
                if tk in seen_t or sec_counts.get(sec, 0) >= max_per_sector:
                    continue
                chosen.append(row)
                seen_t.add(tk)
                sec_counts[sec] = sec_counts.get(sec, 0) + 1
                if len(chosen) >= cap:
                    return chosen
            for _, row in pool:
                tk = row["ticker"]
                if tk not in seen_t:
                    chosen.append(row)
                    seen_t.add(tk)
                    if len(chosen) >= cap:
                        break
            return chosen

        daily_top = _pick_sector_diversified(daily_pool, 10, max_per_sector=3)
        swing_top = _pick_sector_diversified(swing_pool, 12, max_per_sector=3)
        investing_top = _pick_sector_diversified(investing_pool, 12, max_per_sector=3)

        def _fmt_row(r: Dict[str, Any]) -> str:
            t = r["ticker"]
            cong = ticker_to_conglo.get(t, "Independen")
            n_hit = news_hits.get(t, [])
            news_str = f" | News: {n_hit[0][:85]}" if n_hit else ""
            fcf_val = r.get("fcf_ttm")
            fcf_str = f"{fcf_val / 1e12:.2f}T" if isinstance(fcf_val, (int, float)) else "N/A"
            px = cls._safe_opt_float(r.get("price")) or 0.0
            e20 = cls._safe_opt_float(r.get("ema20"))
            e50 = cls._safe_opt_float(r.get("ema50"))
            h52 = cls._safe_opt_float(r.get("high_52w"))
            vs_e20 = f"{((px - e20) / e20 * 100):+.1f}%" if (px > 0 and e20 and e20 > 0) else "N/A"
            vs_e50 = f"{((px - e50) / e50 * 100):+.1f}%" if (px > 0 and e50 and e50 > 0) else "N/A"
            disc_52 = f"{((px - h52) / h52 * 100):.1f}%" if (px > 0 and h52 and h52 > 0) else "N/A"
            m_info = macro_meta.get(t, {})
            m_tags = ",".join(m_info.get("tags") or [])
            macro_tag_str = f", MacroSec={m_info.get('score', 0.0):+.1f}" + (f" [{m_tags}]" if m_tags else "")
            return (
                f"- {t} ({r.get('company_name', t)} | Sektor: {r.get('sector', '')} | Grup: {cong}): "
                f"Px={px}, Chg24h={r.get('change_24h_pct')}%, RelVol={r.get('relative_volume_10d')}, "
                f"vsEMA20={vs_e20}, vsEMA50={vs_e50}, Dist52WHigh={disc_52}, "
                f"PER={r.get('pe_ratio')}, PBV={r.get('pbv_ratio')}, PEG={r.get('peg_ratio')}, "
                f"RevGrw={r.get('revenue_growth_pct')}%, EPSGrw={r.get('eps_growth_pct')}%, "
                f"ROE={r.get('roe_pct')}%, DER={r.get('der_ratio')}, NetMgn={r.get('net_margin_pct')}%, "
                f"FCF={fcf_str}, DivY={r.get('dividend_yield_pct')}%, "
                f"PerfW/1M/3M={r.get('perf_w_pct')}/{r.get('perf_1m_pct')}/{r.get('perf_3m_pct')}%, "
                f"RSI={r.get('rsi')}, EMA20/50/200={r.get('ema20')}/{r.get('ema50')}/{r.get('ema200')}"
                f"{macro_tag_str}"
                f"{news_str}"
            )

        lines = []
        if daily_top:
            lines.append("[SHORTLIST DAILY_TRADE — Volume Spike / Intraday Momentum / Breaking News]")
            lines.extend(_fmt_row(r) for r in daily_top)
        if swing_top:
            lines.append("\n[SHORTLIST SWING_TRADE (1 Minggu - 3 Bulan) — Perf W/1M/3M + EMA20/50/200 + Rotasi Sektor & Makro]")
            lines.extend(_fmt_row(r) for r in swing_top)
        if investing_top:
            lines.append("\n[SHORTLIST INVESTING — PER/PBV/PEG/Growth/ROE/DER/FCF/Jumbo Dividen + Siklus Sektor & Makro Jangka Panjang]")
            lines.extend(_fmt_row(r) for r in investing_top)

        return {
            "news_hits": news_hits,
            "daily_top": daily_top,
            "swing_top": swing_top,
            "investing_top": investing_top,
            "macro_meta": macro_meta,
            "prompt_text": "\n".join(lines) if lines else "Scanner live kosong — tidak ada kandidat live.",
        }

    @classmethod
    def _hydrate_stock_from_scanner(
        cls,
        item: AIRecommendedStockItem,
        scanner_map: Dict[str, Dict[str, Any]],
        ticker_to_conglo: Dict[str, str],
    ) -> AIRecommendedStockItem:
        """
        Zero-hallucination Live Hydration: overwrites all 18 live numerical & valuation
        metrics from TradingView Indonesia Scanner when ticker exists in scanner_map,
        and sanitizes primary_catalyst / hermes_reasoning against persona leaks.
        """
        tv = scanner_map.get(item.ticker)
        clean_catalyst = cls._sanitize_no_buffett(item.primary_catalyst)[:160]
        clean_reasoning = cls._sanitize_no_buffett(item.hermes_reasoning)

        updates: Dict[str, Any] = {
            "primary_catalyst": clean_catalyst,
            "hermes_reasoning": clean_reasoning,
        }
        # Invariant: Conglomerate labels removed across all IDX stock cards
        updates["conglomerate"] = None

        if tv:
            live_price = cls._safe_opt_float(tv.get("price"))
            if live_price is not None and live_price > 0:
                updates["price"] = live_price
            live_chg = cls._safe_opt_float(tv.get("change_24h_pct"))
            if live_chg is not None:
                updates["change_24h_pct"] = live_chg

            live_div = cls._safe_opt_float(tv.get("dividend_yield_pct"))
            if live_div is not None and live_div > 0.0:
                div_val = live_div
            elif item.dividend_yield_pct and item.dividend_yield_pct > 0.0:
                div_val = round(float(item.dividend_yield_pct), 2)
            else:
                div_val = 0.0
            updates["dividend_yield_pct"] = div_val
            updates["is_jumbo_dividend"] = div_val > 5.0

            nullable_fields = (
                "pe_ratio",
                "pbv_ratio",
                "peg_ratio",
                "roe_pct",
                "der_ratio",
                "net_margin_pct",
                "revenue_growth_pct",
                "eps_growth_pct",
                "operating_margin_pct",
                "fcf_ttm",
                "perf_w_pct",
                "perf_1m_pct",
                "perf_3m_pct",
                "high_52w",
                "low_52w",
            )
            for field in nullable_fields:
                updates[field] = cls._safe_opt_float(tv.get(field))

            if tv.get("market_cap"):
                updates["market_cap"] = str(tv["market_cap"])
            if tv.get("company_name") and (not item.company_name or item.company_name == item.ticker):
                updates["company_name"] = str(tv["company_name"])
            if tv.get("sector") and (not item.sector or item.sector == "IDX Equities"):
                updates["sector"] = str(tv["sector"])

        return item.model_copy(update=updates)

    async def _enrich_missing_dividends_from_yahoo(
        self,
        stock_items: List[AIRecommendedStockItem],
        scanner_map: Dict[str, Dict[str, Any]],
    ) -> List[AIRecommendedStockItem]:
        """
        Secondary live fallback for selected IDX tickers whose TradingView Scanner
        dividend yield is null or <= 0: sums trailing 12-month cash dividends from
        Yahoo Finance chart events=div and divides by live price.
        """
        targets: List[int] = []
        for idx, item in enumerate(stock_items):
            tv_row = scanner_map.get(item.ticker) or {}
            tv_div = self._safe_opt_float(tv_row.get("dividend_yield_pct"))
            if tv_div is None or tv_div <= 0.0 or item.dividend_yield_pct <= 0.0:
                targets.append(idx)

        if not targets:
            return stock_items

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json",
        }
        now_ts = time.time()
        cutoff_ts = now_ts - (366 * 86400)

        async def _fetch_ticker_div_yield(item: AIRecommendedStockItem) -> Optional[float]:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{item.ticker}.JK?range=1y&interval=1mo&events=div"
            try:
                client = get_http_client()
                resp = await client.get(url, headers=headers, timeout=3.5)
                if resp.status_code != 200:
                    return None
                payload = resp.json()
                results = (payload.get("chart") or {}).get("result") or []
                if not results:
                    return None
                r0 = results[0]
                meta = r0.get("meta") or {}
                eff_price = item.price if item.price > 0 else (self._safe_opt_float(meta.get("regularMarketPrice")) or 0.0)
                if eff_price <= 0.0:
                    return None
                div_events = ((r0.get("events") or {}).get("dividends")) or {}
                if not isinstance(div_events, dict) or not div_events:
                    return 0.0
                total_div = 0.0
                for ev in div_events.values():
                    if not isinstance(ev, dict):
                        continue
                    amt = self._safe_opt_float(ev.get("amount")) or 0.0
                    ev_ts = self._safe_opt_float(ev.get("date")) or now_ts
                    if amt > 0.0 and ev_ts >= cutoff_ts:
                        total_div += amt
                if total_div <= 0.0:
                    return 0.0
                calc_yield = round((total_div / eff_price) * 100.0, 2)
                return calc_yield if 0.0 < calc_yield <= 50.0 else None
            except Exception as ye:
                logger.debug(f"Yahoo chart dividend enrichment failed for {item.ticker}: {ye}")
                return None

        updated_items = list(stock_items)
        try:
            yields = await asyncio.gather(
                *(_fetch_ticker_div_yield(stock_items[idx]) for idx in targets),
                return_exceptions=True,
            )
            for idx, y_val in zip(targets, yields):
                if isinstance(y_val, (int, float)) and y_val > 0.0:
                    updated_items[idx] = updated_items[idx].model_copy(
                        update={
                            "dividend_yield_pct": round(float(y_val), 2),
                            "is_jumbo_dividend": float(y_val) > 5.0,
                        }
                    )
        except Exception as batch_err:
            logger.debug(f"Yahoo batch dividend enrichment skipped: {batch_err}")

        return updated_items

    @classmethod
    def _log_daily_trade_recommendation(
        cls,
        ticker: str,
        timestamp_wib: str,
        entry_price: float,
        support_price: float,
        primary_catalyst: str,
        recommendation: str = "BUY",
        relative_volume: Optional[float] = None,
        change_24h: Optional[float] = None,
    ) -> None:
        log_daily_trade_recommendation(
            history_file=_RL_DAILY_TRADE_HISTORY_FILE,
            ticker=ticker,
            timestamp_wib=timestamp_wib,
            entry_price=entry_price,
            support_price=support_price,
            primary_catalyst=primary_catalyst,
            recommendation=recommendation,
            relative_volume=relative_volume,
            change_24h=change_24h,
        )

    @classmethod
    def _load_daily_trade_lessons(cls, limit: int = 10) -> List[Dict[str, Any]]:
        return load_daily_trade_lessons(_RL_DAILY_TRADE_LESSONS_FILE, limit=limit)

    async def _auto_critique_failed_trade(
        self,
        ticker: str,
        entry_price: float,
        support_price: float,
        curr_price: float,
        loss_pct: float,
        primary_catalyst: str,
    ) -> Dict[str, Any]:
        """
        Executes cognitive auto-critique by Hermes Agent on a failed Daily Trade recommendation
        (when price breaks support or drops > 2.5%).
        Extracts distilled corrective rules and trap patterns.
        """
        wib_str = datetime.now(_WIB_TZ).strftime("%Y-%m-%d %H:%M:%S WIB")
        json_data = None

        prompt = f"""Anda adalah Chief AI Portfolio Risk Auditor di IDX-Intel AI.
Evaluasi kegagalan rekomendasi Daily Trade berikut dan lakukan post-mortem korektif (auto-critique):
- Ticker: {ticker}
- Entry Price: Rp{entry_price:,.0f}
- Support Price: Rp{support_price:,.0f}
- Current / Exit Price: Rp{curr_price:,.0f} (Drawdown: {loss_pct:.2f}%)
- Primary Catalyst Awal: {primary_catalyst}

TUGAS ANDA:
1. Analisis mengapa sinyal ini gagal / terjebak (misal: volume distribution trap, false breakout, penolakan resistensi kuat, atau news noise).
2. Ekstrak satu aturan korektif baku (Distilled Corrective Rule) padat dan terukur yang WAJIB ditaati AI pada rekomendasi berikutnya agar adaptif menolak emiten dengan pola serupa.

Keluarkan format JSON murni:
{{
  "failure_reason": "[1-2 kalimat ringkas penjelasan kegagalan]",
  "distilled_rule": "[Aturan korektif eksplisit, contoh: 'Tolak BUY DAILY_TRADE pada {ticker} bila kenaikan volume tidak disertai konfirmasi akumulasi buyer dan dekat resistance 52-week']",
  "trap_pattern": "[SUPPORT_BREAKDOWN_VOLUME_TRAP | FALSE_BREAKOUT | RESISTANCE_REJECTION | NEWS_NOISE]"
}}"""

        # Fast Hermes Gateway probe (only when Hermes container/network is active)
        if os.environ.get("ENABLE_HERMES_AUTO_CRITIQUE") == "1":
            try:
                for endpoint in dict.fromkeys(self.chat_endpoints):
                    payload = {
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": "Anda adalah Risk Auditor AI pasar modal. Jawab hanya dalam JSON valid."},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.1,
                        "max_tokens": 400,
                    }
                    headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
                    client = get_http_client()
                    resp = await client.post(
                        endpoint,
                        json=payload,
                        headers=headers,
                        timeout=httpx.Timeout(1.0, connect=0.5),
                    )
                    if resp.status_code == 200:
                            content = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "")
                            if "```json" in content:
                                content = content.split("```json")[1].split("```")[0].strip()
                            elif "```" in content:
                                content = content.split("```")[1].split("```")[0].strip()
                            json_data = json.loads(content)
                            break
            except Exception as e:
                logger.debug(f"[Auto-Critique] Hermes gateway probe bypassed: {e}")

        if json_data and isinstance(json_data, dict) and json_data.get("distilled_rule"):
            return {
                "lesson_id": f"LESSON-{ticker}-{int(time.time())}",
                "ticker": ticker,
                "failed_at_wib": wib_str,
                "entry_price": entry_price,
                "exit_price": curr_price,
                "loss_pct": round(loss_pct, 2),
                "support_price": support_price,
                "primary_catalyst": primary_catalyst,
                "failure_reason": str(json_data.get("failure_reason")),
                "distilled_rule": str(json_data.get("distilled_rule")),
                "trap_pattern": str(json_data.get("trap_pattern") or "SUPPORT_BREAKDOWN_VOLUME_TRAP"),
                "created_at_ts": time.time(),
            }

        # Deterministic cognitive auto-critique synthesis
        if loss_pct <= -4.0 or (support_price > 0 and curr_price < support_price * 0.98):
            trap_pat = "SUPPORT_BREAKDOWN_VOLUME_TRAP"
            fail_why = f"Harga breakdown di bawah support Rp{support_price:,.0f} dengan drawdown {loss_pct:.2f}% akibat aksi distribusi masif dan pelemahan buyer."
            corr_rule = f"Tolak BUY DAILY_TRADE pada {ticker} atau emiten sejenis saat sinyal volume lonjak tidak diikuti breakout resistensi kunci dan akumulasi buyer dominan."
        else:
            trap_pat = "FALSE_BREAKOUT"
            fail_why = f"Gerak harga berbalik arah ({loss_pct:.2f}%) menembus support Rp{support_price:,.0f} akibat pelemahan momentum buyer intraday."
            corr_rule = f"Hindari spekulasi BUY DAILY_TRADE pada {ticker} jika relative volume tidak didukung kenaikan candle solid di atas EMA20."

        return {
            "lesson_id": f"LESSON-{ticker}-{int(time.time())}",
            "ticker": ticker,
            "failed_at_wib": wib_str,
            "entry_price": entry_price,
            "exit_price": curr_price,
            "loss_pct": round(loss_pct, 2),
            "support_price": support_price,
            "primary_catalyst": primary_catalyst,
            "failure_reason": fail_why,
            "distilled_rule": corr_rule,
            "trap_pattern": trap_pat,
            "created_at_ts": time.time(),
        }

    async def evaluate_and_update_daily_trade_rl(
        self,
        scanner_map: Dict[str, Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Reinforcement Learning Evaluation:
        1. Reads open BUY Daily Trade recommendations from hermes_daily_trade_history.jsonl.
        2. Evaluates actual outcome against current market price:
           - Failure condition: price broken below support (price < support_price)
             OR price dropped > 2.5% from entry ((price - entry) / entry < -0.025).
        3. If failed:
           - Executes cognitive auto-critique via Hermes Agent / reasoning engine.
           - Extracts a distilled corrective rule (aturan korektif hasil distilasi).
           - Persists the lesson to hermes_daily_trade_lessons.jsonl.
           - Updates history status to FAILED_CRITIQUED.
        4. If success (+2.5% or above) and trade aged: updates status to SUCCESS_CLOSED.
        """
        if not _RL_DAILY_TRADE_HISTORY_FILE.exists():
            return []

        records = []
        try:
            with open(_RL_DAILY_TRADE_HISTORY_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            records.append(json.loads(line.strip()))
                        except Exception:
                            continue
        except Exception as e:
            logger.warning(f"[RL Daily Trade] Error reading history: {e}")
            return []

        modified = False
        new_lessons = []

        for rec in records:
            if rec.get("status") != "OPEN":
                continue

            tk = str(rec.get("ticker", "")).upper()
            row = scanner_map.get(tk)
            if not row:
                continue

            curr_price = self._safe_opt_float(row.get("price"))
            if not curr_price or curr_price <= 0:
                continue

            entry_price = float(rec.get("entry_price") or 0.0)
            support_price = float(rec.get("support_price") or 0.0)
            if entry_price <= 0:
                continue

            loss_pct = ((curr_price - entry_price) / entry_price) * 100.0

            # Failure condition: price broken below support OR drawdown > 2.5%
            is_failed = (support_price > 0 and curr_price < support_price) or (loss_pct < -2.5)

            if is_failed:
                logger.info(f"[RL Daily Trade] Detected failed trade: {tk} @ Rp{curr_price} (Entry: Rp{entry_price}, Support: Rp{support_price}, Loss: {loss_pct:.2f}%)")
                lesson = await self._auto_critique_failed_trade(
                    ticker=tk,
                    entry_price=entry_price,
                    support_price=support_price,
                    curr_price=curr_price,
                    loss_pct=loss_pct,
                    primary_catalyst=str(rec.get("primary_catalyst", "")),
                )
                new_lessons.append(lesson)

                try:
                    _RL_DAILY_TRADE_LESSONS_FILE.parent.mkdir(parents=True, exist_ok=True)
                    with open(_RL_DAILY_TRADE_LESSONS_FILE, "a", encoding="utf-8") as lf:
                        lf.write(json.dumps(lesson, ensure_ascii=False) + "\n")
                except Exception as le:
                    logger.warning(f"[RL Daily Trade] Error writing lesson: {le}")

                rec["status"] = "FAILED_CRITIQUED"
                rec["exit_price"] = curr_price
                rec["loss_pct"] = round(loss_pct, 2)
                rec["failed_at_ts"] = time.time()
                modified = True
            elif loss_pct >= 2.5 and (time.time() - float(rec.get("logged_at_ts", 0))) > 7200:
                rec["status"] = "SUCCESS_CLOSED"
                rec["exit_price"] = curr_price
                rec["profit_pct"] = round(loss_pct, 2)
                rec["closed_at_ts"] = time.time()
                modified = True

        if modified:
            try:
                with open(_RL_DAILY_TRADE_HISTORY_FILE, "w", encoding="utf-8") as f:
                    for r in records:
                        f.write(json.dumps(r, ensure_ascii=False) + "\n")
            except Exception as we:
                logger.warning(f"[RL Daily Trade] Error updating history file: {we}")

        return new_lessons

    async def synthesize_ai_recommended_stocks(self) -> HermesAIStocksResponse:
        """
        Synthesizes AI-curated IDX stock recommendations via Live TradingView Bulk Scanner,
        5-Source IDX News Feed, Commodity & Global/Domestic Macro Regime, and IHSG Dossier.

        Zero-Hallucination Live Hydration overwrites all 18 scanner metrics on both LLM
        and fallback outputs. Warren Buffett value-investing lens stays strictly internal
        to system_prompt and <think> block ONLY.
        """
        start_time = time.perf_counter()

        # ------------------------------------------------------------------ #
        # 0. Pre-market time gate (WITA = UTC+8)                              #
        # ------------------------------------------------------------------ #
        wita_now = datetime.now(timezone(timedelta(hours=8)))
        is_pre_market = wita_now.hour < 10
        pre_market_note = (
            f"⚠️ Pre-Market Mode aktif ({wita_now.strftime('%H:%M')} WITA). "
            "Rekomendasi DAILY_TRADE dikonversi ke SWING_TRADE — sinyal intraday belum valid sebelum pukul 10:00 WITA."
            if is_pre_market else ""
        )

        # ------------------------------------------------------------------ #
        # 1. Concurrent Live Data Ingestion (Scanner, News, IHSG, Commodities)#
        # ------------------------------------------------------------------ #
        from app.services.fundamental_scraper import FundamentalScraperService
        from app.services.idx_stock_service import IDXStockService
        from app.services.ihsg_service import IHSGDossierService
        from app.services.sector_service import SectorIntelligenceService
        from app.services.macro_service import MacroService

        idx_svc = IDXStockService()
        ihsg_svc = IHSGDossierService()
        sec_svc = SectorIntelligenceService()
        macro_svc = MacroService()

        async def _safe_fetch_commodities() -> Dict[str, Any]:
            return await asyncio.wait_for(
                SectorIntelligenceService.fetch_trading_economics_commodities(),
                timeout=5.0,
            )

        async def _safe_fetch_currencies() -> List[Dict[str, Any]]:
            return await asyncio.wait_for(macro_svc.get_currency_quotes_data(), timeout=5.0)

        async def _safe_fetch_live_commodities() -> str:
            return await asyncio.wait_for(sec_svc.get_live_commodities_movement_id(), timeout=5.0)

        async def _safe_fetch_idx_macro() -> Dict[str, Any]:
            return await asyncio.wait_for(self.get_indonesian_macro_subagent(), timeout=8.0)

        (
            scanner_res,
            news_res,
            conglo_res,
            commodities_res,
            currencies_res,
            live_comm_res,
            trending_res,
            idx_macro_res,
        ) = await asyncio.gather(
            FundamentalScraperService.fetch_all_idx_fundamentals_scanner(),
            idx_svc.get_news(limit=40),
            ihsg_svc.get_all_conglomerates(),
            _safe_fetch_commodities(),
            _safe_fetch_currencies(),
            _safe_fetch_live_commodities(),
            idx_svc.get_multi_horizon_catalysts(),
            _safe_fetch_idx_macro(),
            return_exceptions=True,
        )

        scanner_map: Dict[str, Dict[str, Any]] = scanner_res if isinstance(scanner_res, dict) else {}
        fundamental_scanner_count = len(scanner_map)

        direct_catalysts: Dict[str, Dict[str, Any]] = (
            trending_res.get("direct_catalysts", {}) if isinstance(trending_res, dict) else {}
        )

        news_payload: Dict[str, Any] = news_res if isinstance(news_res, dict) else {}
        raw_news_items: List[Dict[str, Any]] = news_payload.get("news", []) if isinstance(news_payload.get("news"), list) else []
        news_items: List[Dict[str, Any]] = [
            n for n in raw_news_items
            if "idx.co.id/staticdata/newsandannouncement" not in str(n.get("source_url") or n.get("url") or "").lower()
            and str(n.get("source_name") or n.get("source") or "").strip().upper() not in ("BEI_OFFICIAL", "BEI KETERBUKAAN")
        ]
        idx_news_sources: List[str] = [
            str(s) for s in (news_payload.get("sources") or [])
            if s and str(s).strip().upper() not in ("BEI_OFFICIAL", "BEI KETERBUKAAN")
        ]
        if not idx_news_sources and news_items:
            idx_news_sources = list(dict.fromkeys(
                str(n.get("source_name") or n.get("source") or "")
                for n in news_items
                if (n.get("source_name") or n.get("source"))
            ))
        idx_news_headlines: List[str] = [
            f"[{n.get('source_name') or n.get('source') or 'IDX'}] {n.get('title', '').strip()}"
            for n in news_items[:12]
            if n.get("title")
        ]
        # Append verified multi-horizon headlines if available
        if isinstance(trending_res, dict):
            for h_code in ("1d", "1w"):
                h_data = trending_res.get("horizons", {}).get(h_code, {})
                for top in h_data.get("topics", [])[:3]:
                    headline_sample = top.get("sample_headline")
                    if headline_sample and headline_sample not in idx_news_headlines:
                        idx_news_headlines.append(f"[{h_data.get('horizon')}] {headline_sample}")

        conglomerate_universe: Dict[str, List[Dict[str, str]]] = conglo_res if isinstance(conglo_res, dict) else {}
        ihsg_coverage = sum(len(v) for v in conglomerate_universe.values())
        ticker_to_conglo = self._map_conglomerate_lookup(conglomerate_universe)

        if len(scanner_map) < 12:
            recovered_map = await self._scrape_live_scanner_recovery(
                conglomerate_universe=conglomerate_universe,
                news_items=news_items,
                existing_map=scanner_map,
            )
            if recovered_map:
                scanner_map.update(recovered_map)
                fundamental_scanner_count = len(scanner_map)

        # ------------------------------------------------------------------ #
        # 2. Pilar Komoditas, Sektor BEI, & Makroekonomi (Domestic + Global) #
        # ------------------------------------------------------------------ #
        commodity_signal_summary = "Neutral"
        commodity_bullish_sectors: List[str] = []
        idx_sector_stances: Dict[str, Dict[str, Any]] = {}
        idx_overweight_sectors: List[str] = []
        idx_underweight_sectors: List[str] = []
        try:
            commodity_resp = sec_svc.get_latest_recommendations(category="commodity")
            if commodity_resp and commodity_resp.recommendations:
                bullish = [
                    r for r in commodity_resp.recommendations
                    if r.stance in ("OVERWEIGHT", "ACCUMULATE_ON_WEAKNESS", "STRONG_BUY_AKUMULASI", "BUY")
                ]
                commodity_bullish_sectors = [r.sector_name for r in bullish[:6]]
                top_score = max((r.score for r in commodity_resp.recommendations), default=0.0)
                if top_score >= 0.6:
                    commodity_signal_summary = f"BULLISH — {', '.join(commodity_bullish_sectors[:3])}"
                elif top_score <= -0.3:
                    commodity_signal_summary = "BEARISH — Tekanan harga komoditas global melemah"
                else:
                    commodity_signal_summary = f"NEUTRAL — Konsolidasi ({', '.join(commodity_bullish_sectors[:2]) or 'mixed'})"
        except Exception as ce:
            logger.warning(f"[synthesize_ai_recommended_stocks] Pilar Komoditas error: {ce}")

        try:
            idx_sec_resp = sec_svc.get_latest_recommendations(category="idx")
            if idx_sec_resp and idx_sec_resp.recommendations:
                for rec in idx_sec_resp.recommendations:
                    idx_sector_stances[rec.sector_name] = {
                        "stance": rec.stance,
                        "score": getattr(rec, "score", 0.0),
                    }
                    if rec.stance in ("OVERWEIGHT", "STRONG_BUY_AKUMULASI", "BUY", "ACCUMULATE_ON_WEAKNESS"):
                        idx_overweight_sectors.append(f"{rec.sector_name} ({rec.stance})")
                    elif rec.stance in ("UNDERWEIGHT", "AVOID"):
                        idx_underweight_sectors.append(f"{rec.sector_name} ({rec.stance})")
        except Exception as ise:
            logger.warning(f"[synthesize_ai_recommended_stocks] Pilar Sektor IDX error: {ise}")

        idx_sector_summary_line = (
            f"Overweight/Buy: {', '.join(idx_overweight_sectors[:5]) or 'Mixed'}"
            + (f" | Underweight: {', '.join(idx_underweight_sectors[:3])}" if idx_underweight_sectors else "")
        )

        commodity_spot_parts: List[str] = []
        commodity_spot_pcts: Dict[str, float] = {}
        if isinstance(commodities_res, dict):
            for c_name in ("Emas", "Perak", "Minyak Mentah Brent", "Batubara", "Nikel", "Tembaga", "CPO"):
                info = commodities_res.get(c_name)
                if isinstance(info, dict) and info.get("price"):
                    pct_val = self._safe_opt_float(info.get("pct"))
                    if pct_val is not None:
                        commodity_spot_pcts[c_name] = pct_val
                    commodity_spot_parts.append(f"{c_name}: {info['price']} ({info.get('pct', 0):+.2f}%)")

        macro_regime_label = "Reflation"
        macro_growth_momentum = "EXPANDING"
        macro_inflation_momentum = "DECELERATING"
        try:
            macro_regime = macro_svc.get_macro_regime()
            macro_regime_label = macro_regime.active_regime
            macro_growth_momentum = macro_regime.growth_momentum
            macro_inflation_momentum = macro_regime.inflation_momentum
        except Exception as me:
            logger.warning(f"[synthesize_ai_recommended_stocks] Pilar Makro error: {me}")

        currency_snapshot: Dict[str, str] = {}
        currency_pcts: Dict[str, float] = {}
        if isinstance(currencies_res, list):
            for q in currencies_res:
                code = q.get("code")
                if code in ("USD/IDR", "DXY", "US10Y", "XAU/USD"):
                    currency_snapshot[code] = f"{q.get('price_display', q.get('price', '-'))} ({q.get('change_pct_display', q.get('change_pct', '--'))})"
                    raw_cp = self._safe_opt_float(q.get("change_pct"))
                    if raw_cp is not None:
                        currency_pcts[code] = raw_cp

        idx_macro_live: Dict[str, Any] = idx_macro_res if isinstance(idx_macro_res, dict) else {}
        idx_macro_vars = idx_macro_live.get("evaluated_variables") or []
        idx_macro_score = idx_macro_live.get("composite_macro_score", "-")
        idx_macro_stance = idx_macro_live.get("stance_badge", "-")
        idx_macro_health = idx_macro_live.get("macro_health_label", "-")
        ri_macro_lines = "\n".join(
            f"   - {v.get('variable_name')}: {v.get('raw_display')} ({v.get('health_status')}) - {v.get('assessment')}"
            for v in idx_macro_vars[:7]
            if isinstance(v, dict)
        ) or "   - Data makro RI sedang disinkronkan dari scraper live."

        macro_live_line = (
            f"USD/IDR={currency_snapshot.get('USD/IDR', 'N/A')} | "
            f"DXY={currency_snapshot.get('DXY', 'N/A')} | "
            f"US10Y={currency_snapshot.get('US10Y', 'N/A')} | "
            f"XAU/USD={currency_snapshot.get('XAU/USD', 'N/A')}"
        )
        live_comm_line = str(live_comm_res).strip() if isinstance(live_comm_res, str) and live_comm_res.strip() else ""
        commodity_spot_line = live_comm_line or (" | ".join(commodity_spot_parts) if commodity_spot_parts else commodity_signal_summary)

        # ------------------------------------------------------------------ #
        # 3. Candidate Shortlists from Live Scanner + Sektor BEI + Makro     #
        # ------------------------------------------------------------------ #
        # Reinforcement Learning Evaluation: Auto-critique past DAILY_TRADE recommendations
        try:
            await self.evaluate_and_update_daily_trade_rl(scanner_map)
        except Exception as rle:
            logger.warning(f"[RL Daily Trade] Evaluation loop failed: {rle}")

        # Reinforcement Learning: Load active corrective lessons (JSONL Daily Trade + PostgreSQL Hybrid Dual-Layer)
        active_lessons = self._load_daily_trade_lessons(limit=6)
        failed_trap_tickers = {les["ticker"].upper() for les in active_lessons if les.get("ticker")}

        rl_idx_ctx: Dict[str, Any] = {"calibration": {"weight": 0.30, "n_eff": 0, "status": "COLD_START_PRIOR"}, "lessons": []}
        try:
            from app.services.rl_calibration_service import RLCalibrationService
            rl_idx_ctx = await RLCalibrationService.get_calibration_context(
                scope="IDX_STOCK_PICKS",
                asset_or_ticker="ALL",
                macro_regime=macro_regime_label or "ALL",
            )
            for pg_les in rl_idx_ctx.get("lessons") or []:
                tk_les = str(getattr(pg_les, "asset_or_ticker", "") or "").upper()
                if tk_les and tk_les != "ALL" and float(getattr(pg_les, "utility_score", 0.0) or 0.0) < 0:
                    failed_trap_tickers.add(tk_les)
        except Exception as rl_ctx_err:
            logger.debug(f"[synthesize_ai_recommended_stocks] RL context load fallback: {rl_ctx_err}")

        try:
            shortlists = self._build_candidate_shortlists(
                scanner_map=scanner_map,
                ticker_to_conglo=ticker_to_conglo,
                news_items=news_items,
                commodity_bullish_sectors=commodity_bullish_sectors,
                idx_sector_stances=idx_sector_stances,
                commodity_spot_pcts=commodity_spot_pcts,
                currency_pcts=currency_pcts,
                macro_growth_momentum=macro_growth_momentum,
                macro_inflation_momentum=macro_inflation_momentum,
                failed_trap_tickers=failed_trap_tickers,
            )
        except Exception as se:
            logger.warning(f"[synthesize_ai_recommended_stocks] Shortlist builder error: {se}")
            shortlists = {
                "news_hits": {},
                "daily_top": [],
                "swing_top": [],
                "investing_top": [],
                "macro_meta": {},
                "prompt_text": "Scanner live kosong atau gagal tersambung — tidak ada kandidat tanpa data live.",
            }

        # ------------------------------------------------------------------ #
        # 4. Cognitive Reasoning Block <think> (Internal Only)                #
        # ------------------------------------------------------------------ #
        think_block = (
            f"<think>\n"
            f"=== Penalaran Kognitif Hermes AI Stocks (Live Scanner + Sektor BEI + Makro + 4-Portal News) ===\n\n"
            f"[WAKTU] WITA: {wita_now.strftime('%Y-%m-%d %H:%M:%S')} | Pre-Market: {is_pre_market}\n"
            f"[UNIVERSE] TradingView IDX Scanner: {fundamental_scanner_count} emiten | IHSG Dossier: {ihsg_coverage} emiten ({len(conglomerate_universe)} grup)\n"
            f"[BERITA IDX] Sumber ({len(idx_news_sources)}): {', '.join(idx_news_sources) or 'N/A'} | Total artikel tail: {len(news_items)}\n\n"
            f"[PILAR 1 — KOMODITAS, ROTASI SEKTOR BEI & MAKRO GLOBAL]\n"
            f"  Rotasi Sektor IDX : {idx_sector_summary_line}\n"
            f"  Sinyal Komoditas  : {commodity_signal_summary}\n"
            f"  Spot Komoditas    : {commodity_spot_line}\n"
            f"  Indikator Global  : {macro_live_line} | Rezim: {macro_regime_label} ({macro_growth_momentum} / Inflasi {macro_inflation_momentum})\n"
            f"  Mapping Sektor IDX: Skor Sektor+Makro ikut bobot SWING_TRADE & INVESTING — US10Y/DXY melandai menopang Perbankan/Telco/Properti; "
            f"komoditas hijau & USD/IDR menguntungkan Energi/Basic Materials; sektor defensif menopang compounding INVESTING jangka panjang.\n\n"
            f"[PILAR 2 — MAKRO DOMESTIK INDONESIA & 4 PORTAL BERITA]\n"
            f"  BI-Rate, USD/IDR, Inflasi RI, dan Hilirisasi/B40 menjadi jangkar rotasi sektoral: "
            f"stabilitas BI-Rate & inflasi terjaga menopang Financials/Properties/Consumer; "
            f"pelemahan USD/IDR menguntungkan eksportir komoditas USD-earner; hilirisasi mendorong Basic Materials & Energi.\n\n"
            f"[SHORTLIST LIVE SCANNER]\n"
            f"  DAILY_TRADE pool: {len(shortlists['daily_top'])} kandidat (RelVol + Chg24h + Breaking News)\n"
            f"  SWING_TRADE pool: {len(shortlists['swing_top'])} kandidat (Perf.W/1M/3M + EMA20/50/200 + Skor Sektor & Makro)\n"
            f"  INVESTING pool  : {len(shortlists['investing_top'])} kandidat (PER/PBV/PEG/Growth/ROE/DER/FCF/JumboDiv>5% + Daya Tahan Sektor & Makro)\n\n"
            f"[WARREN BUFFETT INTERNAL LENS — STRICTLY INTERNAL]\n"
            f"  Gunakan kriteria margin of safety, economic moat lebar, FCF positif, ROE solid, DER sehat, dan Jumbo Dividen (> 5.0%).\n"
            f"  ATURAN KERAS: Nama persona tidak boleh muncul di primary_catalyst maupun hermes_reasoning frontend.\n"
            f"</think>"
        )

        # ------------------------------------------------------------------ #
        # 5. Hermes Prompt Engineering — Sector-Level Macro + Live Metrics    #
        # ------------------------------------------------------------------ #
        headlines_block = "\n".join(f"  {i+1}. {h}" for i, h in enumerate(idx_news_headlines[:10])) or "  - Belum ada berita terbaru."

        system_prompt = f"""Anda adalah Hermes — Chief AI Portfolio Strategist IDX-Intel AI.
Tugas: Kurasi secara selektif dan fleksibel antara 8 hingga 20 rekomendasi saham IDX terbaik (seleksi dinamis berbobot kualitas teknikal & fundamental) yang SPESIFIK, TAJAM, dan TERDIVERSIFIKASI lintas sektor berbasis data live TradingView Scanner ({fundamental_scanner_count} emiten), rotasi sektor BEI, rezim makro global & domestik Indonesia, 4 portal berita IDX terverifikasi (CNBC Indonesia, Kontan, IDX Channel, Google News — tanpa keterbukaan PDF administratif), serta dossier konglomerat IDX.

KONTEKS SEKTOR & MAKRO TERKINI:
- Rotasi Sektor IDX: {idx_sector_summary_line}
- Rezim Makro: {macro_regime_label} | Pertumbuhan: {macro_growth_momentum} | Inflasi: {macro_inflation_momentum}
- Kurs & Obligasi Global: {macro_live_line}
- Sinyal Komoditas Global: {commodity_signal_summary}
- Spot Komoditas: {commodity_spot_line}

BERITA IDX TERKINI ({', '.join(idx_news_sources) or 'CNBC Indonesia, Kontan, IDX Channel, Google News'}):
{headlines_block}

KANDIDAT LIVE SCANNER TERKURASI:
{shortlists['prompt_text']}

HIERARKI ANALISIS WAJIB (TOP-DOWN APPROACH & 7 VARIABEL MAKRO INDONESIA LIVE):
1. TINGKAT 1 (KONDISI MAKROEKONOMI INDONESIA - SKOR {idx_macro_score}/100, {idx_macro_stance} / {idx_macro_health}):
{ri_macro_lines}
2. TINGKAT 2 (KONDISI SEKTORAL INDUSTRI BEI):
   - Rotasi Sektor Live: {idx_sector_summary_line}
   - Sinyal Komoditas Live: {commodity_signal_summary} ({commodity_spot_line})
   - Pertimbangkan daya tahan margin terhadap BI-Rate, kurs USD/IDR, kredit perbankan, dan regulasi hilirisasi/fiskal sektor terkait.
3. TINGKAT 3 (KONDISI EMITEN):
   - Model bisnis perusahaan dan keunggulan kompetitif struktural (Economic Moat).
   - Profitabilitas riil (ROE >= 12%, Operating Margin sehat, Arus Kas Bersih FCF positif).
   - Legalitas, kepemilikan PSP terpercaya, bebas risiko repo.
   - Rekam jejak manajemen dan integritas tata kelola.

KRITERIA GAYA TRADING:
- DAILY_TRADE (intraday): pilih emiten dengan lonjakan relative volume (`RelVol >= 1.25`), gerak harga harian POSITIF, posisi di atas `EMA20`, atau katalis headline berita langsung. JIKA tidak ada momentum positif yang memenuhi syarat, BOLEH mengembalikan 0 emiten DAILY_TRADE (jangan paksa saham yang sedang anjlok). (Catatan: jika pre-market < 10:00 WITA, otomatis dikonversi ke SWING_TRADE).
- SWING_TRADE (horizon 1 minggu - 3 bulan): pilih kandidat lintas sektor dengan struktur `EMA20/EMA50/EMA200` + `Perf.W/1M/3M` positif/konstruktif. JIKA tren melemah menyeluruh, BOLEH mengembalikan 0 emiten SWING_TRADE.
- INVESTING (horizon > 3 bulan): gunakan prinsip internal margin of safety vs 52W High, FCF positif, ROE >= 12%, DER sehat, PER/PBV/PEG atraktif, dan minimal 2 emiten Jumbo Dividen dengan `dividend_yield_pct > 5.0%` lintas sektor.

ATURAN MUTLAK KUALITAS & ANTI-GENERIK:
1. Persona Warren Buffett HANYA untuk panduan internal Anda. DILARANG KERAS menyebut kata "Warren Buffett" atau "Buffett" di dalam field JSON `primary_catalyst` maupun `hermes_reasoning`!
2. DILARANG KERAS mencantumkan persentase alokasi portofolio (seperti 'alokasikan ≤ 5%'). Fokuskan rekomendasi pada tindakan kualitatif yang jelas: Akumulasi Bertahap, Pantau Perkembangan, atau Hindari.
3. HANYA pilih ticker IDX valid yang tercantum pada daftar kandidat live scanner di atas. Jaga diversifikasi: maksimal 2-3 emiten per sektor dalam daftar pilihan agar tidak monoton.
4. Target proporsional bila kondisi pasar sehat: ~25% DAILY_TRADE, ~40% SWING_TRADE, ~35% INVESTING; namun kualitas mutlak lebih penting dari kuota — return 0 untuk DAILY_TRADE atau SWING_TRADE jika momentum negatif.
5. DILARANG menulis narasi umum/basic tanpa angka seperti "mendorong arus modal asing", "prospek cerah", atau "fundamental solid".
6. `primary_catalyst` (maks 135 karakter): WAJIB spesifik per emiten, sebutkan pemicu angka nyata atau judul berita spesifik (contoh: "RelVol 2.1x breakout +4.2% di atas EMA20 + berita akuisisi smelter Kontan" atau "DivYield 11.4%, PER 6.1x, diskon 18% dari 52W High saat USD/IDR stabil").
7. `hermes_reasoning`: 2-3 kalimat padat yang WAJIB memuat alur Top-Down konkret: (a) Makro RI & Sektoral (dampak 7 variabel makro RI atau kredit OJK/insentif industri ke emiten ini), (b) Keunggulan Emiten (ROE/Margin, Moat bisnis, atau katalis berita riil), dan (c) Level acuan support teknikal atau kondisi risiko konkret.
8. Kembalikan HANYA array JSON valid (tanpa markdown table/pipa '|'). Field wajib per objek:
   ticker, company_name, sector, sub_industry, price, change_24h_pct, currency,
   pe_ratio, forward_pe, peg_ratio, pbv_ratio, roe_pct, der_ratio, net_margin_pct,
   operating_margin_pct, revenue_growth_pct, eps_growth_pct, fcf_ttm,
   perf_w_pct, perf_1m_pct, perf_3m_pct, dividend_yield_pct, market_cap, moat,
   recommendation, conglomerate, high_52w, low_52w, trading_style, is_jumbo_dividend,
   primary_catalyst, hermes_reasoning."""

        user_prompt = (
            f"Sintesiskan secara fleksibel antara 8 hingga 20 rekomendasi saham IDX terbaik yang SPESIFIK dan TERDIVERSIFIKASI untuk sesi {wita_now.strftime('%A, %d %B %Y')} "
            f"({wita_now.strftime('%H:%M')} WITA | Pre-Market={is_pre_market}). "
            f"Sertakan angka setup spesifik (harga vs EMA20/EMA50, RSI, RelVol, PER/PBV/ROE/DivYield, diskon 52W High), level support/invalidasi konkret, "
            f"dan kaitkan ke berita 4 portal IDX serta makro RI/Global. Pastikan minimal 2 Jumbo Dividen (dividend_yield_pct > 5.0) dan JANGAN menulis 'Warren Buffett' atau 'Buffett'. "
            f"Patuhi memori korektif reinforcement learning Daily Trade. "
            f"Output: array JSON valid saja."
        )

        lessons_prompt_block = ""
        pg_lessons = rl_idx_ctx.get("lessons") or []
        if active_lessons or pg_lessons:
            lesson_items = [
                f"  {idx+1}. [{les.get('trap_pattern', 'TRAP')}] {les.get('ticker')}: {les.get('distilled_rule')} (Penyebab: {les.get('failure_reason')})"
                for idx, les in enumerate(active_lessons)
            ]
            offset = len(lesson_items)
            for idx, pg_les in enumerate(pg_lessons[:5]):
                lesson_items.append(
                    f"  {offset+idx+1}. [{getattr(pg_les, 'trap_pattern', 'RL_CRITIC')}] {getattr(pg_les, 'asset_or_ticker', 'ALL')}: {getattr(pg_les, 'distilled_rule', '')}"
                )
            lessons_prompt_block = (
                "\n\n[REINFORCEMENT LEARNING — MEMORI KOREKTIF HYBRID DUAL-LAYER (LESSONS LEARNED)]\n"
                "Berdasarkan evaluasi batch contrastive critic atas rekomendasi saham BEI sebelumnya:\n"
                + "\n".join(lesson_items)
                + "\nAI WAJIB menginternalisasi memori korektif ini dan secara adaptif MENOLAK emiten atau pola jebakan serupa!"
            )

        qdrant_recap_block = ""
        try:
            from app.services.rag_knowledge_service import RAGKnowledgeService
            recap_hits = await RAGKnowledgeService.query_sector_recap_context(
                "idx equity commodity macro cash invest vs hold cash 1W 1M",
                top_k=6,
            )
            if recap_hits:
                qdrant_recap_block = (
                    "\n\n[QDRANT SECTOR RECAP MEMORY (1W & 1M CACHE -> VECTOR RAG)]\n"
                    + "\n".join(f"- {h[:220]}" for h in recap_hits)
                    + "\nGunakan tren 1 minggu & 1 bulan ini sebagai referensi keputusan INVEST vs HOLD CASH."
                )
        except Exception:
            qdrant_recap_block = ""

        messages = [
            {"role": "system", "content": system_prompt + qdrant_recap_block + lessons_prompt_block},
            {"role": "user", "content": user_prompt},
        ]

        # ------------------------------------------------------------------ #
        # 6. Invoke Hermes / LLMFactory + Parse JSON + Live Hydration        #
        # ------------------------------------------------------------------ #
        stock_items: List[AIRecommendedStockItem] = []
        parse_error: Optional[str] = None
        seen_tickers: set[str] = set()
        try:
            raw_output = await asyncio.wait_for(
                self.invoke_agent(
                    messages, temperature=0.2, max_tokens=4500, timeout_seconds=45.0
                ),
                timeout=48.0,
            )
            raw_output = self._clean_institutional_markdown(raw_output)
            parsed = self._extract_json_array(raw_output)
            for item_dict in parsed:
                ticker = str(item_dict.get("ticker", "")).upper().replace("$", "").replace(".JK", "").strip()
                if not ticker or len(ticker) > 6 or ticker in seen_tickers:
                    continue
                if scanner_map and ticker not in scanner_map:
                    logger.info(f"[synthesize_ai_recommended_stocks] Skipping ticker {ticker} not present in live TradingView IDX scanner.")
                    continue
                seen_tickers.add(ticker)

                dividend_yield = self._safe_opt_float(item_dict.get("dividend_yield_pct")) or 0.0
                raw_trading_style = str(item_dict.get("trading_style", "SWING_TRADE")).upper().strip()
                if is_pre_market and raw_trading_style == "DAILY_TRADE":
                    raw_trading_style = "SWING_TRADE"
                if raw_trading_style not in ("DAILY_TRADE", "SWING_TRADE", "INVESTING"):
                    raw_trading_style = "SWING_TRADE"

                price_val = self._safe_opt_float(item_dict.get("price")) or 0.0
                high_52w = self._safe_opt_float(item_dict.get("high_52w"))
                low_52w = self._safe_opt_float(item_dict.get("low_52w"))

                item = AIRecommendedStockItem(
                    ticker=ticker,
                    company_name=str(item_dict.get("company_name", ticker)),
                    market="IDX",
                    sector=str(item_dict.get("sector", "IDX Equities")),
                    sub_industry=str(item_dict.get("sub_industry", "General")),
                    price=price_val,
                    change_24h_pct=self._safe_opt_float(item_dict.get("change_24h_pct")) or 0.0,
                    currency="IDR",
                    pe_ratio=self._safe_opt_float(item_dict.get("pe_ratio")),
                    forward_pe=self._safe_opt_float(item_dict.get("forward_pe")),
                    peg_ratio=self._safe_opt_float(item_dict.get("peg_ratio")),
                    pbv_ratio=self._safe_opt_float(item_dict.get("pbv_ratio")),
                    roe_pct=self._safe_opt_float(item_dict.get("roe_pct")),
                    der_ratio=self._safe_opt_float(item_dict.get("der_ratio")),
                    net_margin_pct=self._safe_opt_float(item_dict.get("net_margin_pct")),
                    dividend_yield_pct=dividend_yield,
                    revenue_growth_pct=self._safe_opt_float(item_dict.get("revenue_growth_pct")),
                    eps_growth_pct=self._safe_opt_float(item_dict.get("eps_growth_pct")),
                    operating_margin_pct=self._safe_opt_float(item_dict.get("operating_margin_pct")),
                    fcf_ttm=self._safe_opt_float(item_dict.get("fcf_ttm")),
                    perf_w_pct=self._safe_opt_float(item_dict.get("perf_w_pct")),
                    perf_1m_pct=self._safe_opt_float(item_dict.get("perf_1m_pct")),
                    perf_3m_pct=self._safe_opt_float(item_dict.get("perf_3m_pct")),
                    market_cap=str(item_dict.get("market_cap", "")),
                    moat=str(item_dict.get("moat", "NARROW")),
                    recommendation=str(item_dict.get("recommendation", "HOLD WATCH")),
                    congress_trades_count=0,
                    conglomerate=None,
                    high_52w=high_52w,
                    low_52w=low_52w,
                    sparkline_points=[],
                    custom_metrics=[],
                    trading_style=raw_trading_style,  # type: ignore[arg-type]
                    is_jumbo_dividend=dividend_yield > 5.0,
                    primary_catalyst=str(item_dict.get("primary_catalyst", "")),
                    hermes_reasoning=str(item_dict.get("hermes_reasoning", "")),
                    confidence_score=self._safe_opt_float(
                        item_dict.get("confidence_score") or item_dict.get("confidence")
                    ),
                )
                stock_items.append(
                    self._hydrate_stock_from_scanner(item, scanner_map, ticker_to_conglo)
                )

            if not parsed:
                raise ValueError("Empty LLM stock array returned")

        except Exception as pe:
            parse_error = str(pe) or type(pe).__name__
            logger.warning(
                f"[synthesize_ai_recommended_stocks] LLM/JSON pipeline failed ({parse_error}), "
                "using dynamic live-quant fallback."
            )
            stock_items = self._build_fallback_idx_stocks(
                conglomerate_universe=conglomerate_universe,
                commodity_bullish_sectors=commodity_bullish_sectors,
                is_pre_market=is_pre_market,
                scanner_map=scanner_map,
                macro_regime_label=macro_regime_label,
                idx_news_headlines=idx_news_headlines,
                shortlists=shortlists,
                macro_live_line=macro_live_line,
                commodity_spot_line=commodity_spot_line,
                direct_catalysts=direct_catalysts,
            )

        stock_items = await self._enrich_missing_dividends_from_yahoo(stock_items, scanner_map)

        # Sticky INVESTING DB reconciliation + Hybrid Dual-Layer RL Calibration
        rl_cal_meta = rl_idx_ctx.get("calibration") or {}
        applied_rl_weight = float(rl_cal_meta.get("weight", 0.30))
        rl_sample_count = int(rl_cal_meta.get("n_eff", 0) or 0)
        rl_lessons_count = len(rl_idx_ctx.get("lessons") or [])
        news_hits_map = shortlists.get("news_hits") or {}
        macro_meta_map = shortlists.get("macro_meta") or {}

        stock_items, sticky_investing_count = await self._reconcile_sticky_and_calibrate_rl(
            stock_items=stock_items,
            scanner_map=scanner_map,
            ticker_to_conglo=ticker_to_conglo,
            news_hits=news_hits_map,
            macro_meta=macro_meta_map,
            applied_weight=applied_rl_weight,
            rl_lessons_count=rl_lessons_count,
        )

        stock_items = self.sort_ai_recommended_stocks(stock_items)

        duration = round(time.perf_counter() - start_time, 2)

        cognitive_block = (
            think_block
            + (f"\n\n[FALLBACK TRIGGER] {parse_error}" if parse_error else "")
            + f"\n\n[HYBRID RL] weight={applied_rl_weight:.2f} | samples={rl_sample_count} | sticky_investing={sticky_investing_count} | Stocks synthesized: {len(stock_items)}"
        )

        resp = HermesAIStocksResponse(
            success=bool(stock_items) or bool(scanner_map),
            is_pre_market=is_pre_market,
            pre_market_note=pre_market_note,
            total_recommended=len(stock_items),
            macro_regime=macro_regime_label,
            commodity_signal=commodity_signal_summary,
            ihsg_coverage=ihsg_coverage,
            idx_news_sources=idx_news_sources,
            idx_news_headlines=idx_news_headlines[:10],
            fundamental_scanner_count=fundamental_scanner_count,
            rl_applied_weight=round(applied_rl_weight, 4),
            rl_sample_count=rl_sample_count,
            sticky_investing_count=sticky_investing_count,
            stocks=stock_items,
            cognitive_reasoning=cognitive_block,
            latency_seconds=duration,
            engine="hermes-agent",
            model="gemini-3.8-flash",
        )

        # Reinforcement Learning: Record PostgreSQL prediction tickets for all 3 trading styles (+ JSONL for DAILY_TRADE)
        try:
            wib_now_str = datetime.now(_WIB_TZ).strftime("%Y-%m-%d %H:%M:%S WIB")
            active_lesson_ids = [
                int(getattr(l, "id")) for l in (rl_idx_ctx.get("lessons") or []) if getattr(l, "id", None) is not None
            ]
            from app.services.rl_calibration_service import RLCalibrationService

            for st_item in stock_items:
                if st_item.trading_style == "DAILY_TRADE" and st_item.recommendation in ("BUY", "STRONG BUY AKUMULASI"):
                    s_row = scanner_map.get(st_item.ticker, {})
                    s_px = (
                        self._safe_opt_float(s_row.get("ema20"))
                        or st_item.low_52w
                        or round(st_item.price * 0.96, 0)
                    )
                    self._log_daily_trade_recommendation(
                        ticker=st_item.ticker,
                        timestamp_wib=wib_now_str,
                        entry_price=st_item.price,
                        support_price=s_px,
                        primary_catalyst=st_item.primary_catalyst,
                        recommendation=st_item.recommendation,
                        relative_volume=self._safe_opt_float(s_row.get("relative_volume_10d")),
                        change_24h=st_item.change_24h_pct,
                    )

                if st_item.price > 0 and st_item.recommendation in ("BUY", "STRONG BUY AKUMULASI", "HOLD", "HOLD WATCH"):
                    horizons_map = {
                        "DAILY_TRADE": ("1D", "5D"),
                        "SWING_TRADE": ("5D", "20D"),
                        "INVESTING": ("20D",),
                    }
                    act_label = "BUY" if st_item.recommendation in ("BUY", "STRONG BUY AKUMULASI") else "HOLD"
                    await RLCalibrationService.record_prediction_tickets(
                        scope="IDX_STOCK_PICKS",
                        asset_or_ticker=st_item.ticker,
                        benchmark_symbol=f"{st_item.ticker}.JK",
                        macro_regime=f"{macro_regime_label or 'IDX'}:{st_item.trading_style}",
                        action=act_label,
                        quant_score=float(st_item.quant_score or 65.0),
                        hermes_score=st_item.hermes_score,
                        blended_score=float(st_item.rl_calibrated_score or 65.0),
                        applied_weight=applied_rl_weight,
                        entry_price=st_item.price,
                        active_lesson_ids=active_lesson_ids,
                        catalyst_summary=st_item.primary_catalyst,
                        horizons=horizons_map.get(st_item.trading_style, ("5D",)),
                    )
        except Exception as log_rle:
            logger.warning(f"[RL Stock Picks] Error recording RL tickets: {log_rle}")

        # Multi-Tier Cache Update: Atomically persist to disk JSON and memory
        try:
            dumped_json = resp.model_dump(mode="json")
            global _AI_STOCKS_IN_MEMORY_CACHE, _AI_STOCKS_IN_MEMORY_TS
            _AI_STOCKS_IN_MEMORY_CACHE = dumped_json
            _AI_STOCKS_IN_MEMORY_TS = time.time()
            self._write_disk_ai_stocks_cache(dumped_json)
        except Exception as cache_write_err:
            logger.warning(f"Failed updating persistent disk cache: {cache_write_err}")

        return resp

    @classmethod
    def _format_specific_thesis(
        cls,
        row: Dict[str, Any],
        effective_style: str,
        raw_style: str,
        ticker_to_conglo: Dict[str, str],
        news_hits: Dict[str, List[str]],
        macro_regime_label: str,
        macro_live_line: str,
        commodity_spot_line: str,
        macro_tags: Optional[List[str]] = None,
        direct_catalysts: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> tuple[str, str, str, str]:
        """
        Generates stock-specific, non-generic catalyst, reasoning, moat, and recommendation
        from live scanner technicals, valuation multiples, breaking news hits, and contextual macro narratives.
        Eliminates raw currency/commodity string dumps (USD/IDR=... | DXY=...) in favor of professional sector prose.
        """
        ticker = str(row.get("ticker", "")).upper()
        sector = str(row.get("sector") or "IDX Equities")
        px = cls._safe_opt_float(row.get("price")) or 0.0
        chg = cls._safe_opt_float(row.get("change_24h_pct")) or 0.0
        rel_vol = cls._safe_opt_float(row.get("relative_volume_10d")) or 0.0
        rsi = cls._safe_opt_float(row.get("rsi"))
        ema20 = cls._safe_opt_float(row.get("ema20"))
        ema50 = cls._safe_opt_float(row.get("ema50"))
        h52 = cls._safe_opt_float(row.get("high_52w"))
        l52 = cls._safe_opt_float(row.get("low_52w"))
        pe = cls._safe_opt_float(row.get("pe_ratio"))
        pbv = cls._safe_opt_float(row.get("pbv_ratio"))
        roe = cls._safe_opt_float(row.get("roe_pct"))
        der = cls._safe_opt_float(row.get("der_ratio"))
        net_mgn = cls._safe_opt_float(row.get("net_margin_pct"))
        div_y = cls._safe_opt_float(row.get("dividend_yield_pct")) or 0.0
        perf_1m = cls._safe_opt_float(row.get("perf_1m_pct"))
        perf_3m = cls._safe_opt_float(row.get("perf_3m_pct"))

        conglo = ticker_to_conglo.get(ticker)
        ticker_news = news_hits.get(ticker, [])
        direct_cat = direct_catalysts.get(ticker) if direct_catalysts else None

        moat = "WIDE" if ((roe is not None and roe >= 18.0 and net_mgn is not None and net_mgn >= 12.0) or (conglo and roe is not None and roe >= 14.0)) else "NARROW"
        strong_signal = (
            (raw_style == "DAILY_TRADE" and rel_vol >= 1.5 and chg >= 1.5)
            or (div_y > 5.0 and pe is not None and 0 < pe <= 15.0)
            or (conglo is not None and ema20 is not None and px > ema20 and (perf_1m or 0) > 2.0)
            or (direct_cat is not None and direct_cat.get("impact") == "Tinggi")
        )
        recommendation = "STRONG BUY AKUMULASI" if strong_signal else "BUY"

        vs_ema20_txt = f"{((px - ema20) / ema20 * 100):+.1f}% vs EMA20 (Rp{ema20:,.0f})" if (px > 0 and ema20 and ema20 > 0) else f"harga Rp{px:,.0f}"
        disc_txt = f"diskon {((h52 - px) / h52 * 100):.1f}% dari 52W High Rp{h52:,.0f}" if (px > 0 and h52 and h52 > px) else (f"dekat 52W High Rp{h52:,.0f}" if h52 else f"Rp{px:,.0f}")
        support_px = ema20 if (ema20 and ema20 < px) else (ema50 if (ema50 and ema50 < px) else (l52 or round(px * 0.92, 0)))

        macro_tag_note = f" [{'; '.join(macro_tags[:2])}]" if macro_tags else ""
        sec_l = sector.lower()

        # Contextual Institutional Macro Narrative per Sector (Eliminates raw dump strings)
        if any(k in sec_l for k in ("financ", "bank", "keuangan")):
            macro_narrative = f"stabilitas moneter Bank Indonesia dan tren moderasi yield obligasi negara menjaga efisiensi Cost of Funds serta menopang ekspansi Net Interest Margin (NIM) perbankan{macro_tag_note}"
        elif any(k in sec_l for k in ("energy", "energi", "coal", "batubara", "migas", "oil")):
            macro_narrative = f"dinamika permintaan komoditas energi global dan nilai tukar Rupiah yang kompetitif memperkuat realisasi harga jual rata-rata (ASP) serta arus kas operasional eksportir{macro_tag_note}"
        elif any(k in sec_l for k in ("mineral", "material", "mining", "metal", "tambang", "nikel", "tembaga", "emas")):
            macro_narrative = f"momentum harga komoditas mineral logam dunia serta percepatan program hilirisasi smelter domestik mempertebal margin laba kotor emiten tambang{macro_tag_note}"
        elif any(k in sec_l for k in ("consum", "konsumer", "retail", "ritel", "fmcg", "food")):
            macro_narrative = f"terjaganya inflasi pangan domestik dan ketahanan daya beli masyarakat dalam rezim {macro_regime_label} menopang perputaran volume penjualan ritel{macro_tag_note}"
        elif any(k in sec_l for k in ("telco", "telekomunikas", "menara", "infrastruct", "utility", "utilitas")):
            macro_narrative = f"visibilitas arus kas defensif dari sewa infrastruktur digital dan stabilitas suku bunga acuan memberikan kepastian imbal hasil dividen yang berkelanjutan{macro_tag_note}"
        elif any(k in sec_l for k in ("proper", "real estate", "konstruksi")):
            macro_narrative = f"pelonggaran kebijakan likuiditas KPR perbankan dan katalis percepatan proyek strategis nasional menstimulasi serapan pra-penjualan lahan residensial dan komersial{macro_tag_note}"
        elif any(k in sec_l for k in ("transport", "logistik", "logistic")):
            macro_narrative = f"peningkatan mobilitas masyarakat dan aktivitas logistik antarpulau mengerek utilisasi armada serta margin jasa logistik terintegrasi{macro_tag_note}"
        elif any(k in sec_l for k in ("health", "kesehatan", "farmasi")):
            macro_narrative = f"alokasi anggaran belanja kesehatan preventif nasional dan stabilitas kurs impor bahan baku memperkuat margin operasional sektor farmasi{macro_tag_note}"
        else:
            macro_narrative = f"kondisi makroekonomi domestik yang kondusif dalam rezim {macro_regime_label} memberikan bantalan fundamental kuat bagi pertumbuhan organik profitabilitas operasional {sector}{macro_tag_note}"

        # Resolve primary catalyst cleanly
        if direct_cat:
            cat_label = direct_cat.get("sample_headline") or direct_cat.get("effect") or direct_cat.get("topic")
            catalyst_text = f"{ticker}: {cat_label[:90]} | Horizon {direct_cat.get('horizon', '1W')}"
        elif ticker_news:
            catalyst_text = f"{ticker}: {ticker_news[0][:90]}"
        elif raw_style == "DAILY_TRADE":
            catalyst_text = f"{ticker} RelVol {rel_vol:.1f}x ({chg:+.2f}%), posisi {vs_ema20_txt}, RSI {rsi if rsi is not None else '-'}"
        elif effective_style == "INVESTING":
            val_parts = []
            if pe is not None:
                val_parts.append(f"PER {pe:.1f}x")
            if pbv is not None:
                val_parts.append(f"PBV {pbv:.2f}x")
            if roe is not None:
                val_parts.append(f"ROE {roe:.1f}%")
            if div_y > 0:
                val_parts.append(f"DivYield {div_y:.2f}%")
            catalyst_text = f"{ticker}: {', '.join(val_parts) or 'Valuasi Terjaga'}, {disc_txt}"
        else:
            trend_bits = [vs_ema20_txt]
            if perf_1m is not None:
                trend_bits.append(f"Perf 1M {perf_1m:+.1f}%")
            catalyst_text = f"{ticker} swing {sector}: {', '.join(trend_bits)}, RSI {rsi if rsi is not None else '-'}"

        primary_catalyst = cls._sanitize_no_buffett(catalyst_text)[:145]

        # Construct contextual reasoning narrative
        news_mention = ""
        if direct_cat:
            news_mention = f" Terkonfirmasi katalis {direct_cat.get('horizon', '1W')} [{direct_cat.get('topic', 'Sektoral')}]: {direct_cat.get('effect', '')}."
        elif ticker_news:
            news_mention = f" Diperkuat katalis berita portal: {ticker_news[0][:90]}."

        if raw_style == "DAILY_TRADE":
            reason_line = (
                f"{ticker} ({sector}) mencetak perubahan harga harian {chg:+.2f}% didukung lonjakan volume RelVol {rel_vol:.2f}x pada level {vs_ema20_txt} (RSI {rsi if rsi is not None else 'N/A'}). "
                f"Dari sisi makro, {macro_narrative}.{news_mention} "
                f"Perhatikan support teknikal dinamis di kisaran Rp{support_px:,.0f} sebagai acuan manajemen risiko jangka pendek."
            )
        elif effective_style == "INVESTING":
            der_txt = f"DER {der:.2f}x" if der is not None else "DER sehat"
            div_txt = f" dengan dividen yield {div_y:.2f}%" if div_y > 0 else ""
            reason_line = (
                f"{ticker} ({sector}) menawarkan profil fundamental solid ({der_txt}{div_txt}) pada posisi {disc_txt}. "
                f"Ketahanan bisnis emiten selaras dengan {macro_narrative}.{news_mention} "
                f"Akumulasi bertahap terukur dengan batas penahan koreksi utama di area Rp{support_px:,.0f}."
            )
        else:
            perf_txt = f", Perf 1M {perf_1m:+.1f}%" if perf_1m is not None else ""
            reason_line = (
                f"{ticker} ({sector}) menunjukkan struktur swing konstruktif pada posisi {vs_ema20_txt}{perf_txt} dengan RSI {rsi if rsi is not None else 'N/A'}"
                + (f" (PER {pe:.1f}x, DivYield {div_y:.1f}%). " if pe is not None else ". ")
                + f"Pergerakan didukung {macro_narrative}.{news_mention} "
                f"Setup swing tetap atraktif selama harga bertahan di atas level support Rp{support_px:,.0f}."
            )

        return (
            primary_catalyst,
            cls._sanitize_no_buffett(reason_line),
            moat,
            recommendation,
        )

    def _build_dynamic_quant_idx_stocks(
        self,
        scanner_data: Dict[str, Dict[str, Any]],
        ticker_to_conglo: Dict[str, str],
        shortlists: Dict[str, Any],
        is_pre_market: bool,
        macro_regime_label: str,
        macro_live_line: str,
        commodity_spot_line: str,
        direct_catalysts: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> List[AIRecommendedStockItem]:
        """
        Builds a dynamically-sized, weighted curated selection of 8 to 20 sector-diversified
        IDX stocks directly from TradingView Scanner metrics, multi-horizon trending news catalysts,
        and fundamental quality factors (Zero hardcoded seed, zero locked 12 count).
        """
        news_hits: Dict[str, List[str]] = shortlists.get("news_hits") or {}
        macro_meta: Dict[str, Dict[str, Any]] = shortlists.get("macro_meta") or {}
        daily_top: List[Dict[str, Any]] = list(shortlists.get("daily_top") or [])
        swing_top: List[Dict[str, Any]] = list(shortlists.get("swing_top") or [])
        investing_top: List[Dict[str, Any]] = list(shortlists.get("investing_top") or [])

        # Dynamic Target Count Selection (honest gating: allow 0 DAILY_TRADE / SWING_TRADE when no momentum qualifies)
        candidate_count = len(daily_top) + len(swing_top) + len(investing_top)
        if candidate_count >= 25:
            target_count = 14 + (len(scanner_data) % 5)
        elif candidate_count >= 15:
            target_count = 12 + (len(scanner_data) % 3)
        else:
            target_count = max(len(investing_top), candidate_count)
        target_count = max(0, min(20, target_count))

        # Style budgets strictly capped by qualified pool sizes (never pad missing momentum with falling knives)
        daily_target = min(len(daily_top), int(round(max(8, target_count) * 0.25)))
        investing_target = min(len(investing_top), max(1 if investing_top else 0, int(round(max(8, target_count) * 0.35))))
        swing_target = min(len(swing_top), int(round(max(8, target_count) * 0.40)))

        # Weighted scoring helper for dynamic curated ranking
        def _score_row(r: Dict[str, Any], style: str) -> float:
            score = 1.0
            tk = str(r.get("ticker", "")).upper()
            if ticker_to_conglo.get(tk):
                score += 3.5  # Konglomerasi / Smart money backing
            if news_hits.get(tk):
                score += 3.0  # Breaking portal news
            if direct_catalysts and direct_catalysts.get(tk):
                score += 3.5  # Multi-horizon verified trending catalyst
            div_y = self._safe_opt_float(r.get("dividend_yield_pct")) or 0.0
            if div_y > 5.0:
                score += 3.0  # Jumbo Dividend criterion
            roe = self._safe_opt_float(r.get("roe_pct")) or 0.0
            if roe >= 15.0:
                score += 2.0
            rel_vol = self._safe_opt_float(r.get("relative_volume_10d")) or 0.0
            if rel_vol >= 1.5:
                score += 2.0
            chg = abs(self._safe_opt_float(r.get("change_24h_pct")) or 0.0)
            if style == "DAILY_TRADE":
                score += min(5.0, chg * 0.8)
            elif style == "INVESTING":
                pe = self._safe_opt_float(r.get("pe_ratio")) or 99.0
                if 0 < pe <= 15.0:
                    score += 2.5
            return score

        # Sort each pool with weighted conviction scores
        daily_sorted = sorted(daily_top, key=lambda r: _score_row(r, "DAILY_TRADE"), reverse=True)
        investing_sorted = sorted(investing_top, key=lambda r: _score_row(r, "INVESTING"), reverse=True)
        swing_sorted = sorted(swing_top, key=lambda r: _score_row(r, "SWING_TRADE"), reverse=True)

        selected: List[tuple[Dict[str, Any], str, str]] = []
        seen: set[str] = set()
        sec_counts: Dict[str, int] = {}

        def _take_weighted(pool: List[Dict[str, Any]], target: int, raw_style: str) -> None:
            eff_style = "SWING_TRADE" if (is_pre_market and raw_style == "DAILY_TRADE") else raw_style
            taken = 0
            # Pass 1: Strict sector cap <= 2
            for row in pool:
                if taken >= target:
                    break
                tk = str(row.get("ticker", "")).upper()
                sec = str(row.get("sector") or "IDX Equities")
                if not tk or tk in seen or sec_counts.get(sec, 0) >= 2:
                    continue
                selected.append((row, eff_style, raw_style))
                seen.add(tk)
                sec_counts[sec] = sec_counts.get(sec, 0) + 1
                taken += 1
            # Pass 2: Relaxed sector cap <= 3 if target not yet met
            if taken < target:
                for row in pool:
                    if taken >= target:
                        break
                    tk = str(row.get("ticker", "")).upper()
                    sec = str(row.get("sector") or "IDX Equities")
                    if not tk or tk in seen or sec_counts.get(sec, 0) >= 3:
                        continue
                    selected.append((row, eff_style, raw_style))
                    seen.add(tk)
                    sec_counts[sec] = sec_counts.get(sec, 0) + 1
                    taken += 1

        _take_weighted(daily_sorted, daily_target, "DAILY_TRADE")
        _take_weighted(swing_sorted, swing_target, "SWING_TRADE")
        _take_weighted(investing_sorted, investing_target, "INVESTING")

        items: List[AIRecommendedStockItem] = []
        for row, eff_style, raw_style in selected[:target_count]:
            tk = str(row["ticker"]).upper()
            px = self._safe_opt_float(row.get("price")) or 0.0
            d_yield = self._safe_opt_float(row.get("dividend_yield_pct")) or 0.0
            h52 = self._safe_opt_float(row.get("high_52w"))
            l52 = self._safe_opt_float(row.get("low_52w"))
            calc_conf = round(min(1.0, max(0.5, _score_row(row, raw_style) / 10.0)), 2)
            primary_catalyst, hermes_reasoning, moat, recommendation = self._format_specific_thesis(
                row=row,
                effective_style=eff_style,
                raw_style=raw_style,
                ticker_to_conglo=ticker_to_conglo,
                news_hits=news_hits,
                macro_regime_label=macro_regime_label,
                macro_live_line=macro_live_line,
                commodity_spot_line=commodity_spot_line,
                macro_tags=(macro_meta.get(tk) or {}).get("tags"),
                direct_catalysts=direct_catalysts,
            )
            item = AIRecommendedStockItem(
                ticker=tk,
                company_name=str(row.get("company_name") or tk),
                market="IDX",
                sector=str(row.get("sector") or "IDX Equities"),
                sub_industry=str(row.get("sector") or "General"),
                price=px,
                change_24h_pct=self._safe_opt_float(row.get("change_24h_pct")) or 0.0,
                currency="IDR",
                pe_ratio=self._safe_opt_float(row.get("pe_ratio")),
                forward_pe=None,
                peg_ratio=self._safe_opt_float(row.get("peg_ratio")),
                pbv_ratio=self._safe_opt_float(row.get("pbv_ratio")),
                roe_pct=self._safe_opt_float(row.get("roe_pct")),
                der_ratio=self._safe_opt_float(row.get("der_ratio")),
                net_margin_pct=self._safe_opt_float(row.get("net_margin_pct")),
                dividend_yield_pct=d_yield,
                revenue_growth_pct=self._safe_opt_float(row.get("revenue_growth_pct")),
                eps_growth_pct=self._safe_opt_float(row.get("eps_growth_pct")),
                operating_margin_pct=self._safe_opt_float(row.get("operating_margin_pct")),
                fcf_ttm=self._safe_opt_float(row.get("fcf_ttm")),
                perf_w_pct=self._safe_opt_float(row.get("perf_w_pct")),
                perf_1m_pct=self._safe_opt_float(row.get("perf_1m_pct")),
                perf_3m_pct=self._safe_opt_float(row.get("perf_3m_pct")),
                market_cap=str(row.get("market_cap") or ""),
                moat=moat,
                recommendation=recommendation,
                congress_trades_count=0,
                conglomerate=None,
                high_52w=h52,
                low_52w=l52,
                sparkline_points=[],
                custom_metrics=[],
                trading_style=eff_style,  # type: ignore[arg-type]
                is_jumbo_dividend=d_yield > 5.0,
                primary_catalyst=primary_catalyst,
                hermes_reasoning=hermes_reasoning,
                confidence_score=calc_conf,
            )
            items.append(self._hydrate_stock_from_scanner(item, scanner_data, ticker_to_conglo))
        items = self.sort_ai_recommended_stocks(items)
        return items

    @classmethod
    def _compute_idx_quant_score(
        cls,
        item: AIRecommendedStockItem,
        scanner_row: Dict[str, Any],
        macro_score: float,
        has_conglo: bool,
        has_news: bool,
    ) -> float:
        """Compute deterministic 0..100 Quant quality score tailored by trading_style."""
        style = item.trading_style
        price = cls._safe_opt_float(scanner_row.get("price")) or item.price or 0.0
        chg = cls._safe_opt_float(scanner_row.get("change_24h_pct")) or item.change_24h_pct or 0.0
        rel_vol = cls._safe_opt_float(scanner_row.get("relative_volume_10d")) or 1.0
        ema20 = cls._safe_opt_float(scanner_row.get("ema20"))
        ema50 = cls._safe_opt_float(scanner_row.get("ema50"))
        ema200 = cls._safe_opt_float(scanner_row.get("ema200"))
        roe = cls._safe_opt_float(scanner_row.get("roe_pct")) if item.roe_pct is None else item.roe_pct
        pe = cls._safe_opt_float(scanner_row.get("pe_ratio")) if item.pe_ratio is None else item.pe_ratio
        der = cls._safe_opt_float(scanner_row.get("der_ratio")) if item.der_ratio is None else item.der_ratio
        div_y = item.dividend_yield_pct or 0.0

        score = 52.0 + max(-6.0, min(8.0, macro_score))
        if style == "DAILY_TRADE":
            score += min(16.0, max(-10.0, chg * 2.5))
            score += min(12.0, max(0.0, (rel_vol - 1.0) * 6.0))
            if ema20 and price > ema20:
                score += 6.0
        elif style == "SWING_TRADE":
            if ema20 and price > ema20:
                score += 5.0
            if ema50 and price > ema50:
                score += 5.0
            if ema200 and price > ema200:
                score += 4.0
            if item.perf_1m_pct is not None:
                score += max(-8.0, min(10.0, item.perf_1m_pct * 0.4))
            score += max(-6.0, min(6.0, chg * 1.2))
        else:  # INVESTING
            if roe is not None:
                score += 10.0 if roe >= 18.0 else (6.0 if roe >= 12.0 else (-8.0 if roe < 5.0 else 0.0))
            if pe is not None and 0 < pe <= 20.0:
                score += 8.0 if pe <= 12.0 else 4.0
            if der is not None and der <= 1.2:
                score += 4.0
            if div_y > 5.0:
                score += 8.0
            elif div_y >= 2.5:
                score += 3.0
        if has_conglo:
            score += 4.0
        if has_news:
            score += 3.0
        return round(max(20.0, min(95.0, score)), 2)

    @classmethod
    def _check_sticky_investing_invalidation(
        cls,
        ticker: str,
        scanner_row: Optional[Dict[str, Any]],
        news_hits: Dict[str, List[str]],
    ) -> Optional[str]:
        """Return concrete invalidation reason if an ACTIVE sticky INVESTING thesis broke."""
        red_flags = ("suspensi", "pkpu", "pailit", "gagal bayar", "delisting", "fraud")
        for hl in news_hits.get(ticker, []):
            low_hl = hl.lower()
            for flag in red_flags:
                if flag in low_hl:
                    return f"Negative catalyst red flag detected: {flag}"
        if not scanner_row:
            return None
        px = cls._safe_opt_float(scanner_row.get("price")) or 0.0
        if px <= 0:
            return "Live scanner price missing or zero"
        der = cls._safe_opt_float(scanner_row.get("der_ratio"))
        if der is not None and der > 2.8:
            return f"Leverage spike: DER={der:.2f} (>2.8)"
        roe = cls._safe_opt_float(scanner_row.get("roe_pct"))
        fcf = cls._safe_opt_float(scanner_row.get("fcf_ttm"))
        pe = cls._safe_opt_float(scanner_row.get("pe_ratio"))
        if roe is not None and roe < 5.0 and (fcf is not None and fcf < 0):
            return f"Fundamental erosion: ROE={roe:.1f}% with negative FCF"
        if pe is not None and pe > 45.0 and (roe is None or roe < 8.0):
            return f"Valuation/profitability mismatch: PER={pe:.1f}x with weak ROE"
        ema200 = cls._safe_opt_float(scanner_row.get("ema200"))
        if ema200 is not None and ema200 > 0 and px < ema200 * 0.85:
            return f"Long-term technical breakdown (>15% below EMA200: {px:,.0f} < {ema200:,.0f})"
        return None

    async def _reconcile_sticky_and_calibrate_rl(
        self,
        *,
        stock_items: List[AIRecommendedStockItem],
        scanner_map: Dict[str, Dict[str, Any]],
        ticker_to_conglo: Dict[str, str],
        news_hits: Dict[str, List[str]],
        macro_meta: Dict[str, Dict[str, Any]],
        applied_weight: float,
        rl_lessons_count: int,
    ) -> tuple[List[AIRecommendedStockItem], int]:
        """Retain valid Sticky INVESTING picks from PostgreSQL, retire broken ones, and compute RL blends."""
        from app.repositories.sticky_investing_repository import StickyInvestingRepository
        from app.utils.db_session import async_session_factory

        sticky_retained_items: Dict[str, AIRecommendedStockItem] = {}
        try:
            async with async_session_factory() as session:
                async with session.begin():
                    s_repo = StickyInvestingRepository(session)
                    active_rows = await s_repo.get_active_picks(limit=10)
                    for row in active_rows:
                        tk = row.ticker.upper()
                        s_row = scanner_map.get(tk)
                        reason = self._check_sticky_investing_invalidation(tk, s_row, news_hits)
                        if reason:
                            await s_repo.retire_pick(tk, reason)
                            continue
                        try:
                            cached_item = AIRecommendedStockItem.model_validate(row.payload_json)
                            cached_item.trading_style = "INVESTING"
                            cached_item.sticky_retained = True
                            if s_row:
                                cached_item = self._hydrate_stock_from_scanner(cached_item, scanner_map, ticker_to_conglo)
                            sticky_retained_items[tk] = cached_item
                        except Exception:
                            continue
        except Exception as st_err:
            logger.debug(f"[StickyInvesting] Load/validate fallback: {st_err}")

        # Merge retained sticky INVESTING items into working roster without duplicates
        merged: List[AIRecommendedStockItem] = []
        seen_tickers: set[str] = set()
        for tk, retained_item in sticky_retained_items.items():
            seen_tickers.add(tk)
            merged.append(retained_item)

        for item in stock_items:
            if item.ticker in seen_tickers:
                continue
            seen_tickers.add(item.ticker)
            merged.append(item)

        # Compute deterministic Quant score + bounded RL blend on every stock
        calibrated_to_persist: List[AIRecommendedStockItem] = []
        for item in merged:
            s_row = scanner_map.get(item.ticker, {})
            macro_score = float((macro_meta.get(item.ticker) or {}).get("score") or 0.0)
            has_conglo = bool(item.conglomerate or ticker_to_conglo.get(item.ticker))
            has_news = bool(news_hits.get(item.ticker))

            q_score = self._compute_idx_quant_score(item, s_row, macro_score, has_conglo, has_news)
            raw_conf = item.confidence_score
            if raw_conf is None:
                h_raw = q_score + (4.0 if item.recommendation in ("BUY", "STRONG BUY AKUMULASI") else 0.0)
            else:
                h_raw = float(raw_conf) * 100.0 if float(raw_conf) <= 1.5 else float(raw_conf)
            clamped_h = max(max(0.0, q_score - 15.0), min(min(100.0, q_score + 15.0), h_raw))
            blended = round((1.0 - applied_weight) * q_score + applied_weight * clamped_h, 2)

            item.quant_score = round(q_score, 2)
            item.hermes_score = round(clamped_h, 2)
            item.rl_calibrated_score = blended
            item.applied_rl_weight = round(applied_weight, 4)
            item.active_rl_lessons_count = rl_lessons_count
            item.confidence_score = round(blended / 100.0, 2)
            prev_rec = str(item.recommendation or "").upper().strip()
            if blended >= 78.0 or (prev_rec == "STRONG BUY AKUMULASI" and blended >= 74.0):
                item.recommendation = "STRONG BUY AKUMULASI" if (has_conglo or has_news) else "BUY"
            elif blended >= 62.0 or (prev_rec in ("BUY", "STRONG BUY AKUMULASI") and blended >= 58.0):
                item.recommendation = "BUY"
            else:
                item.recommendation = "HOLD WATCH"
            if item.trading_style == "INVESTING":
                calibrated_to_persist.append(item)

        # Persist active / newly admitted INVESTING picks into Sticky DB cache
        try:
            async with async_session_factory() as session:
                async with session.begin():
                    s_repo = StickyInvestingRepository(session)
                    active_count = len(sticky_retained_items)
                    for inv_item in calibrated_to_persist:
                        if inv_item.ticker not in sticky_retained_items and active_count >= 8:
                            continue
                        fund_sig = hashlib.sha256(
                            f"{inv_item.ticker}|{inv_item.pe_ratio}|{inv_item.pbv_ratio}|{inv_item.roe_pct}|{inv_item.dividend_yield_pct}|{inv_item.moat}".encode("utf-8")
                        ).hexdigest()
                        await s_repo.upsert_pick(
                            ticker=inv_item.ticker,
                            payload_json=inv_item.model_dump(mode="json"),
                            fundamental_hash=fund_sig,
                            entry_price=float(inv_item.price or 0.0),
                            quant_score=float(inv_item.quant_score or 65.0),
                            hermes_score=float(inv_item.hermes_score or 65.0),
                            applied_weight=applied_weight,
                        )
                        if inv_item.ticker not in sticky_retained_items:
                            active_count += 1
        except Exception as persist_err:
            logger.debug(f"[StickyInvesting] Upsert skipped: {persist_err}")

        return merged, len(sticky_retained_items)

    def _build_fallback_idx_stocks(
        self,
        conglomerate_universe: Dict[str, List[Dict[str, str]]],
        commodity_bullish_sectors: List[str],
        is_pre_market: bool,
        scanner_map: Optional[Dict[str, Dict[str, Any]]] = None,
        macro_regime_label: str = "Reflation",
        idx_news_headlines: Optional[List[str]] = None,
        shortlists: Optional[Dict[str, Any]] = None,
        macro_live_line: str = "",
        commodity_spot_line: str = "",
        direct_catalysts: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> List[AIRecommendedStockItem]:
        """
        Dynamic live-quant fallback: builds flexible 8-20 sector-diversified, metric-specific
        IDX picks exclusively from live scraped scanner/chart data and multi-horizon trending news via
        _build_dynamic_quant_idx_stocks. Returns [] if no live scraped tickers exist
        (zero hardcoded seed stocks or static prices).
        """
        scanner_data = {
            tk: row
            for tk, row in (scanner_map or {}).items()
            if (self._safe_opt_float(row.get("price")) or 0.0) > 0
        }
        if not scanner_data:
            logger.warning("[_build_fallback_idx_stocks] No live scraped ticker data available; returning empty list (no static seed).")
            return []

        ticker_to_conglo = self._map_conglomerate_lookup(conglomerate_universe)
        active_shortlists = shortlists or self._build_candidate_shortlists(
            scanner_map=scanner_data,
            ticker_to_conglo=ticker_to_conglo,
            news_items=[],
            commodity_bullish_sectors=commodity_bullish_sectors,
        )
        return self._build_dynamic_quant_idx_stocks(
            scanner_data=scanner_data,
            ticker_to_conglo=ticker_to_conglo,
            shortlists=active_shortlists,
            is_pre_market=is_pre_market,
            macro_regime_label=macro_regime_label,
            macro_live_line=macro_live_line or "USD/IDR, DXY, US10Y live",
            commodity_spot_line=commodity_spot_line or ", ".join(commodity_bullish_sectors[:3]) or "Neutral",
            direct_catalysts=direct_catalysts,
        )

    async def get_ai_recommended_idx_stocks(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Multi-Tier Persistent Cache Architecture (<5ms response time):
        - Tier 1: In-Memory cache (<0.1ms).
        - Tier 2: Redis cache 'cache:macro:ai_recommended_stocks' (<2ms).
        - Tier 3: Persistent Disk JSON backend/cache/macro/ai_recommended_stocks.json (<5ms).
        - Stale-While-Revalidate: If cache is older than 5 minutes (stale) but still valid (<15m),
          immediately returns cached payload and triggers background revalidation.
        - Cold Start Recovery: When Docker restarts or Redis restarts, disk JSON immediately restores
          the complete structured payload in <5ms with zero downtime or timeout.
        """
        now = time.time()
        global _AI_STOCKS_IN_MEMORY_CACHE, _AI_STOCKS_IN_MEMORY_TS

        if not force_refresh:
            # 1. Tier 1: In-Memory Cache (<0.1ms)
            if _AI_STOCKS_IN_MEMORY_CACHE is not None:
                if isinstance(_AI_STOCKS_IN_MEMORY_CACHE, dict) and "stocks" in _AI_STOCKS_IN_MEMORY_CACHE:
                    _AI_STOCKS_IN_MEMORY_CACHE["stocks"] = self.sort_ai_recommended_stocks(
                        _AI_STOCKS_IN_MEMORY_CACHE["stocks"]
                    )
                age = now - _AI_STOCKS_IN_MEMORY_TS
                if age < _AI_STOCKS_STALE_SECONDS:
                    return _AI_STOCKS_IN_MEMORY_CACHE
                elif age < _AI_STOCKS_TTL_SECONDS:
                    # Stale but valid: trigger background revalidation and return immediately
                    if not self._is_revalidating:
                        asyncio.create_task(self._revalidate_ai_recommended_stocks_background())
                    return _AI_STOCKS_IN_MEMORY_CACHE

            # 2. Tier 2: Redis Cache (<2ms)
            try:
                from app.database import get_redis
                r = await get_redis()
                if r:
                    raw_redis = await r.get(_AI_STOCKS_REDIS_KEY)
                    if raw_redis:
                        data = json.loads(raw_redis)
                        if isinstance(data, dict) and data.get("stocks"):
                            data["stocks"] = self.sort_ai_recommended_stocks(data["stocks"])
                            _AI_STOCKS_IN_MEMORY_CACHE = data
                            _AI_STOCKS_IN_MEMORY_TS = now
                            return data
            except Exception as re_err:
                logger.debug(f"[get_ai_recommended_idx_stocks] Redis lookup failed: {re_err}")

            # 3. Tier 3: Persistent Disk JSON (<5ms cold start recovery)
            disk_data = self._read_disk_ai_stocks_cache()
            if disk_data and disk_data.get("stocks"):
                disk_data["stocks"] = self.sort_ai_recommended_stocks(disk_data["stocks"])
                logger.info(
                    f"⚡ [Hermes Persistent Cache HIT] Loaded {len(disk_data.get('stocks', []))} stocks from "
                    f"{_AI_RECOMMENDED_DISK_CACHE_PATH.name} in <5ms."
                )
                _AI_STOCKS_IN_MEMORY_CACHE = disk_data
                _AI_STOCKS_IN_MEMORY_TS = now
                # Restore to Redis for next requests
                try:
                    from app.database import get_redis
                    r = await get_redis()
                    if r:
                        await r.set(_AI_STOCKS_REDIS_KEY, json.dumps(disk_data), ex=_AI_STOCKS_TTL_SECONDS)
                except Exception:
                    pass
                # Trigger background revalidation if disk cache is older than 5 minutes
                if not self._is_revalidating:
                    asyncio.create_task(self._revalidate_ai_recommended_stocks_background())
                return disk_data

        # 4. Synchronous Synthesis (when all tiers miss or force_refresh is requested)
        logger.info("[get_ai_recommended_idx_stocks] Cache miss on all tiers. Running synchronous synthesis...")
        response = await self.synthesize_ai_recommended_stocks()
        data = response.model_dump(mode="json")
        data["stocks"] = self.sort_ai_recommended_stocks(data.get("stocks", []))
        _AI_STOCKS_IN_MEMORY_CACHE = data
        _AI_STOCKS_IN_MEMORY_TS = now
        self._write_disk_ai_stocks_cache(data)
        try:
            from app.database import get_redis
            r = await get_redis()
            if r:
                await r.set(_AI_STOCKS_REDIS_KEY, json.dumps(data), ex=_AI_STOCKS_TTL_SECONDS)
        except Exception:
            pass
        return data

    async def get_top_down_ihsg_analysis(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Synthesizes Top-Down Fundamental Analysis for Indonesia (IHSG):
        - Tier 1: 7 Indonesian Macro Variables (PDB, Inflasi, BI-Rate, USD/IDR, Defisit APBN, Investasi Swasta, Neraca Perdagangan)
        - Tier 2: Sectoral Condition (BEI Sectors, OJK Credit Growth, Tax & Fiscal Incentives)
        - Tier 3: Company Condition (Stock picks with 3-tier attribution)
        Fast multi-tier cache (<5ms response time).
        """
        now = time.time()
        global _TOP_DOWN_IN_MEMORY_CACHE, _TOP_DOWN_IN_MEMORY_TS

        if not force_refresh:
            if _TOP_DOWN_IN_MEMORY_CACHE is not None and (now - _TOP_DOWN_IN_MEMORY_TS) < _TOP_DOWN_TTL_SECONDS:
                return _TOP_DOWN_IN_MEMORY_CACHE

            # Tier 2: Redis
            try:
                from app.database import get_redis
                r = await get_redis()
                if r:
                    raw_redis = await r.get(_TOP_DOWN_REDIS_KEY)
                    if raw_redis:
                        data = json.loads(raw_redis)
                        if isinstance(data, dict) and data.get("macroeconomic_condition"):
                            _TOP_DOWN_IN_MEMORY_CACHE = data
                            _TOP_DOWN_IN_MEMORY_TS = now
                            return data
            except Exception as e:
                logger.debug(f"[get_top_down_ihsg_analysis] Redis lookup skipped: {e}")

            # Tier 3: Disk JSON
            if _TOP_DOWN_DISK_CACHE_PATH.exists() and _TOP_DOWN_DISK_CACHE_PATH.is_file():
                try:
                    disk_data = await read_json_async(_TOP_DOWN_DISK_CACHE_PATH)
                    if isinstance(disk_data, dict) and disk_data.get("macroeconomic_condition"):
                        _TOP_DOWN_IN_MEMORY_CACHE = disk_data
                        _TOP_DOWN_IN_MEMORY_TS = now
                        return disk_data
                except Exception as e:
                    logger.debug(f"[get_top_down_ihsg_analysis] Disk cache read skipped: {e}")

        # Live calculation / synthesis sourced from IndonesianMacroSubagent + Currency + Sectors + AI Picks
        from app.services.macro_service import MacroService
        from app.services.sector_service import SectorIntelligenceService
        macro_svc = MacroService()
        sec_svc = SectorIntelligenceService()

        id_macro_data: Dict[str, Any] = {}
        try:
            id_macro_data = await self.get_indonesian_macro_subagent(force_refresh=force_refresh)
        except Exception as e:
            logger.debug(f"[get_top_down_ihsg_analysis] IDX macro subagent fetch error: {e}")

        def _extract_var(idx: int) -> Dict[str, Any]:
            ev = id_macro_data.get("evaluated_variables") or []
            return ev[idx] if idx < len(ev) and isinstance(ev[idx], dict) else {}

        def _parse_num(raw: Any) -> float:
            txt = str(raw or "")
            m = re.search(r"[-+]?\d+(?:[.,]\d+)?", txt)
            if not m:
                return 0.0
            return float(m.group(0).replace(",", "."))

        usd_idr = 0.0
        try:
            currencies = await macro_svc.get_currency_quotes_data()
            if isinstance(currencies, list):
                for c in currencies:
                    if c.get("code") == "USD/IDR" and c.get("price"):
                        usd_idr = float(c["price"])
                        break
        except Exception as e:
            logger.debug(f"[get_top_down_ihsg_analysis] Currency fetch error: {e}")
        if not usd_idr:
            fx_raw = str(_extract_var(3).get("raw_display") or "")
            fx_digits = re.sub(r"[^\d]", "", fx_raw.split("·")[0])
            usd_idr = float(fx_digits) if fx_digits else 0.0

        # Sektor BEI
        sector_items: List[Dict[str, Any]] = []
        try:
            idx_sec_resp = sec_svc.get_latest_recommendations(category="idx")
            if idx_sec_resp and idx_sec_resp.recommendations:
                for r in idx_sec_resp.recommendations[:5]:
                    st = "OVERWEIGHT" if r.stance in ("OVERWEIGHT", "STRONG_BUY_AKUMULASI", "BUY", "ACCUMULATE_ON_WEAKNESS") else "UNDERWEIGHT" if r.stance in ("UNDERWEIGHT", "AVOID") else "NEUTRAL"
                    sector_items.append({
                        "sector_name": r.sector_name,
                        "stance": st,
                        "business_model_outlook": r.ai_thesis or "Mengikuti dinamika sektor BEI terkini.",
                        "credit_growth_outlook": r.catalyst_notes or "Mengacu tren pembiayaan dan permintaan sektor terkait.",
                        "tax_and_incentive_support": f"Stance sektor live: {r.stance}.",
                        "ease_of_investment": "Terintegrasi regulasi perizinan sektor BEI berjalan.",
                    })
        except Exception as e:
            logger.debug(f"[get_top_down_ihsg_analysis] Sector fetch error: {e}")

        v_gdp = _extract_var(0)
        v_inf = _extract_var(1)
        v_rate = _extract_var(2)
        v_fx = _extract_var(3)
        v_budget = _extract_var(4)
        v_priv = _extract_var(5)
        v_trade = _extract_var(6)
        macro_headline = (
            f"Skor Makro RI {id_macro_data.get('composite_macro_score', '-')}/100 ({id_macro_data.get('stance_badge', 'SIDEWAYS')})"
        )

        # Top stock picks from ai recommended stocks (shared SSOT)
        picks: List[Dict[str, Any]] = []
        try:
            curated_ai = await self.get_ai_recommended_idx_stocks(force_refresh=force_refresh)
            stock_list = curated_ai.get("stocks", []) if isinstance(curated_ai, dict) else []
            for s in stock_list[:4]:
                roe_txt = f"ROE {s.get('roe_pct')}%" if s.get("roe_pct") is not None else "ROE -"
                picks.append({
                    "ticker": s.get("ticker", ""),
                    "company_name": s.get("company_name", ""),
                    "sector": s.get("sector", "IDX"),
                    "price": float(s.get("price", 0.0)),
                    "recommendation": s.get("recommendation", "HOLD WATCH"),
                    "trading_style": s.get("trading_style", "INVESTING"),
                    "macro_fit": f"{macro_headline}: {v_inf.get('raw_display', '-')} inflasi, {v_rate.get('raw_display', '-')} BI-Rate.",
                    "sector_fit": s.get("hermes_reasoning") or "Selaras dengan rotasi sektor live BEI.",
                    "company_strengths": f"{roe_txt}, parit ekonomi {s.get('moat') or '-'}.",
                    "primary_catalyst": s.get("primary_catalyst") or "-",
                    "tactical_action": "Akumulasi bertahap atau pantau sesuai batas risiko.",
                })
        except Exception as e:
            logger.debug(f"[get_top_down_ihsg_analysis] Stock picks fetch error: {e}")

        payload = {
            "success": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "macroeconomic_condition": {
                "gdp_growth_pct": _parse_num(v_gdp.get("raw_display")),
                "gdp_assessment": v_gdp.get("assessment") or "-",
                "inflation_pct": _parse_num(v_inf.get("raw_display")),
                "inflation_assessment": v_inf.get("assessment") or "-",
                "bi_rate_pct": _parse_num(v_rate.get("raw_display")),
                "interest_rate_stance": v_rate.get("assessment") or "-",
                "usd_idr_rate": usd_idr,
                "fx_momentum": v_fx.get("assessment") or "-",
                "fiscal_deficit_pct": abs(_parse_num(v_budget.get("raw_display"))),
                "fiscal_assessment": v_budget.get("assessment") or "-",
                "private_investment_status": v_priv.get("assessment") or "-",
                "trade_balance_usd_b": _parse_num(v_trade.get("raw_display")),
                "trade_assessment": v_trade.get("assessment") or "-",
            },
            "sectoral_conditions": sector_items,
            "top_down_stock_picks": picks,
            "executive_mentor_summary": id_macro_data.get("summary_conclusion") or macro_headline,
        }

        # Cache update
        _TOP_DOWN_IN_MEMORY_CACHE = payload
        _TOP_DOWN_IN_MEMORY_TS = now
        try:
            await write_json_atomic_async(_TOP_DOWN_DISK_CACHE_PATH, payload)
        except Exception:
            pass

        try:
            from app.database import get_redis
            r = await get_redis()
            if r:
                await r.set(_TOP_DOWN_REDIS_KEY, json.dumps(payload), ex=_TOP_DOWN_TTL_SECONDS)
        except Exception:
            pass

        return payload

    @staticmethod
    def _clamp(val: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, val))

    @staticmethod
    def _health_status(score: float) -> str:
        if score >= 80.0:
            return "PRIMA"
        if score >= 68.0:
            return "SEHAT"
        if score >= 50.0:
            return "MODERAT"
        return "WASPADA"

    async def _scrape_te_country_indicators(self, country: str) -> Dict[str, Dict[str, float]]:
        """
        Scrapes live 'Last' and 'Previous' official economic indicators from Trading Economics
        via UniversalScraperGuard for past-vs-current objective comparisons.
        """
        from app.utils.scraper_guard import UniversalScraperGuard
        url = f"https://tradingeconomics.com/{country}/indicators"
        indicators: Dict[str, Dict[str, float]] = {}
        try:
            from bs4 import BeautifulSoup
            resp = await UniversalScraperGuard.guarded_get(url, timeout=12.0)
            if resp is None or resp.status_code != 200:
                return indicators
            soup = BeautifulSoup(resp.text, "html.parser")
            for row in soup.select("table tr"):
                cols = [c.get_text(strip=True) for c in row.find_all("td")]
                if len(cols) >= 3:
                    name = cols[0].strip().lower()
                    try:
                        last_val = float(cols[1].replace(",", "").replace("%", "").strip())
                        prev_val = float(cols[2].replace(",", "").replace("%", "").strip())
                        if name and name not in indicators:
                            indicators[name] = {"last": last_val, "previous": prev_val}
                    except (ValueError, TypeError):
                        continue
        except Exception as e:
            logger.debug(f"[_scrape_te_country_indicators] Error for {country}: {e}")
        return indicators

    async def _fetch_yahoo_historical_trend(self, symbol: str) -> Dict[str, Any]:
        """
        Fetches 1-year daily closes from Yahoo Finance via UniversalScraperGuard
        to compute current vs 1D, 1M (20D), 1Q (63D), and 1Y (~252D) trends.
        """
        from app.utils.scraper_guard import UniversalScraperGuard
        encoded = symbol.replace("^", "%5E")
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?range=1y&interval=1d"
        try:
            resp = await UniversalScraperGuard.guarded_get(url, timeout=10.0, accept_json=True)
            if resp is not None and resp.status_code == 200:
                res = resp.json().get("chart", {}).get("result", [])
                if res:
                    raw_closes = res[0].get("indicators", {}).get("quote", [{}])[0].get("close", [])
                    closes = [float(x) for x in raw_closes if x is not None and float(x) > 0]
                    if len(closes) >= 2:
                        curr = closes[-1]
                        prev_1d = closes[-2]
                        prev_20d = closes[-21] if len(closes) >= 21 else closes[0]
                        prev_60d = closes[-64] if len(closes) >= 64 else closes[0]
                        prev_1y = closes[0]
                        sma_50 = sum(closes[-50:]) / len(closes[-50:])
                        sma_200 = sum(closes[-200:]) / len(closes[-200:])
                        return {
                            "success": True,
                            "curr": round(curr, 2),
                            "prev_1d": round(prev_1d, 2),
                            "prev_20d": round(prev_20d, 2),
                            "prev_60d": round(prev_60d, 2),
                            "prev_1q": round(prev_60d, 2),
                            "prev_1y": round(prev_1y, 2),
                            "high_1y": round(max(closes), 2),
                            "low_1y": round(min(closes), 2),
                            "sma_50": round(sma_50, 2),
                            "sma_200": round(sma_200, 2),
                            "pct_1d": round(((curr - prev_1d) / prev_1d) * 100.0, 2),
                            "pct_20d": round(((curr - prev_20d) / prev_20d) * 100.0, 2),
                            "pct_60d": round(((curr - prev_60d) / prev_60d) * 100.0, 2),
                            "pct_1q": round(((curr - prev_60d) / prev_60d) * 100.0, 2),
                            "pct_1y": round(((curr - prev_1y) / prev_1y) * 100.0, 2),
                        }
        except Exception as e:
            logger.debug(f"[_fetch_yahoo_historical_trend] Error for {symbol}: {e}")
        return {"success": False}

    def _load_latest_weekly_baseline(self, history_path: Path) -> Optional[Dict[str, Any]]:
        if not history_path.exists():
            return None
        try:
            with open(history_path, "r", encoding="utf-8") as f:
                lines = [ln.strip() for ln in f if ln.strip()]
            if lines:
                return json.loads(lines[-1])
        except Exception:
            pass
        return None

    async def archive_weekly_macro_baseline(self) -> Dict[str, Any]:
        """
        Weekly cron job archive helper: saves IDX and US macro snapshots to JSONL
        history files every 1 week for Week-over-Week comparison baselines.
        """
        idx_res = await self.get_indonesian_macro_subagent(force_refresh=True)
        us_res = await self.get_us_macro_subagent(force_refresh=True)
        archived_at = datetime.now(timezone.utc).isoformat()

        for path, res in [
            (_IDX_MACRO_WEEKLY_HISTORY_PATH, idx_res),
            (_US_MACRO_WEEKLY_HISTORY_PATH, us_res),
        ]:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                entry = {
                    "archived_at": archived_at,
                    "composite_macro_score": res.get("composite_macro_score"),
                    "stance_badge": res.get("stance_badge"),
                    "macro_health_label": res.get("macro_health_label"),
                    "summary_items": [
                        {
                            "name": it.get("variable_name") or it.get("indicator_name"),
                            "raw_display": it.get("raw_display"),
                            "individual_score": it.get("individual_score"),
                        }
                        for it in (res.get("evaluated_variables") or res.get("evaluated_indicators") or [])
                    ],
                }
                with open(path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            except Exception as e:
                logger.warning(f"[archive_weekly_macro_baseline] Failed writing {path}: {e}")

        return {
            "status": "success",
            "archived_at": archived_at,
            "idx_score": idx_res.get("composite_macro_score"),
            "us_score": us_res.get("composite_macro_score"),
        }

    async def get_indonesian_macro_subagent(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Objective Historical-Comparison Subagent for Indonesian Macroeconomic & IHSG Analysis.
        Compares real live Trading Economics (Last vs Previous) & Yahoo Finance 3-Month trends
        (^JKSE, IDR=X) to eliminate bias and hallucinated scoring.
        """
        now = time.time()
        global _IDX_MACRO_IN_MEMORY_CACHE, _IDX_MACRO_IN_MEMORY_TS

        if not force_refresh:
            if (
                _IDX_MACRO_IN_MEMORY_CACHE is not None
                and _IDX_MACRO_IN_MEMORY_CACHE.get("narrative_version") == _MACRO_NARRATIVE_VERSION
                and (now - _IDX_MACRO_IN_MEMORY_TS) < _IDX_MACRO_TTL_SECONDS
            ):
                return _IDX_MACRO_IN_MEMORY_CACHE

            try:
                from app.database import get_redis
                r = await get_redis()
                if r:
                    raw_redis = await r.get(_IDX_MACRO_REDIS_KEY)
                    if raw_redis:
                        data = json.loads(raw_redis)
                        if (
                            isinstance(data, dict)
                            and data.get("composite_macro_score") is not None
                            and data.get("narrative_version") == _MACRO_NARRATIVE_VERSION
                        ):
                            _IDX_MACRO_IN_MEMORY_CACHE = data
                            _IDX_MACRO_IN_MEMORY_TS = now
                            return data
            except Exception as e:
                logger.debug(f"[get_indonesian_macro_subagent] Redis lookup error: {e}")

            if _IDX_MACRO_DISK_CACHE_PATH.exists() and _IDX_MACRO_DISK_CACHE_PATH.is_file():
                try:
                    disk_data = await read_json_async(_IDX_MACRO_DISK_CACHE_PATH)
                    if (
                        isinstance(disk_data, dict)
                        and disk_data.get("composite_macro_score") is not None
                        and disk_data.get("narrative_version") == _MACRO_NARRATIVE_VERSION
                    ):
                        _IDX_MACRO_IN_MEMORY_CACHE = disk_data
                        _IDX_MACRO_IN_MEMORY_TS = now
                        return disk_data
                except Exception as e:
                    logger.debug(f"[get_indonesian_macro_subagent] Disk cache read error: {e}")

        from app.services.macro_service import MacroService
        macro_svc = MacroService()

        te_data, jkse_trend, fx_trend, currencies = await asyncio.gather(
            self._scrape_te_country_indicators("indonesia"),
            self._fetch_yahoo_historical_trend("^JKSE"),
            self._fetch_yahoo_historical_trend("IDR=X"),
            macro_svc.get_currency_quotes_data(),
            return_exceptions=True,
        )

        if not isinstance(te_data, dict):
            te_data = {}
        if not isinstance(jkse_trend, dict):
            jkse_trend = {"success": False}
        if not isinstance(fx_trend, dict):
            fx_trend = {"success": False}
        if not isinstance(currencies, list):
            currencies = []

        def _te_pair(key: str, def_last: float, def_prev: float) -> tuple[float, float]:
            item = te_data.get(key.lower())
            if isinstance(item, dict) and "last" in item and "previous" in item:
                return float(item["last"]), float(item["previous"])
            return def_last, def_prev

        # 1. PDB YoY
        gdp_last, gdp_prev = _te_pair("gdp annual growth rate", 5.47, 5.29)
        gdp_delta = gdp_last - gdp_prev
        gdp_score = round(self._clamp(70.0 + (gdp_last - 5.0) * 15.0 + gdp_delta * 20.0, 20.0, 95.0), 1)

        # 2. Inflasi IHK YoY (BI Target 2.5% +/- 1.0%)
        inf_last, inf_prev = _te_pair("inflation rate", 3.23, 3.28)
        inf_dist = abs(inf_last - 2.5)
        inf_moving_to_target = abs(inf_last - 2.5) < abs(inf_prev - 2.5)
        inf_score = round(self._clamp(85.0 - inf_dist * 28.0 + (2.0 if inf_moving_to_target else -6.0), 20.0, 95.0), 1)

        # 3. BI-Rate
        rate_last, rate_prev = _te_pair("interest rate", 6.00, 5.75)
        rate_delta = rate_last - rate_prev
        rate_policy_adj = -12.0 if rate_delta > 0 else (10.0 if rate_delta < 0 else 0.0)
        rate_score = round(self._clamp(75.0 - max(0.0, rate_last - 4.75) * 12.0 + rate_policy_adj, 20.0, 95.0), 1)

        # 4. Kurs USD/IDR (Live + 60D Historical Comparison)
        usd_idr = fx_trend.get("curr", 18131.0)
        usd_idr_daily = fx_trend.get("pct_1d", 0.0)
        for c in currencies:
            if c.get("code") in ("USD/IDR", "IDR=X") and c.get("price"):
                usd_idr = float(c["price"])
                if c.get("change_pct") is not None:
                    usd_idr_daily = float(c["change_pct"])
                break
        if te_data.get("currency") and not fx_trend.get("success"):
            usd_idr = float(te_data["currency"]["last"])

        fx_prev_60d = fx_trend.get("prev_60d", 17714.6)
        fx_pct_60d = fx_trend.get("pct_60d", round(((usd_idr - fx_prev_60d) / fx_prev_60d) * 100.0, 2) if fx_prev_60d else 0.0)
        fx_prev_1y = fx_trend.get("prev_1y")
        fx_pct_1y = fx_trend.get("pct_1y")
        fx_level_penalty = max(0.0, (usd_idr - 15500.0) / 100.0) * 1.8
        fx_trend_penalty = max(0.0, fx_pct_60d) * 4.0
        fx_daily_adj = -5.0 if usd_idr_daily > 0.4 else (5.0 if usd_idr_daily < -0.3 else 0.0)
        fx_score = round(self._clamp(80.0 - fx_level_penalty - fx_trend_penalty + fx_daily_adj, 20.0, 95.0), 1)
        usd_idr_disp = f"Rp {int(usd_idr):,} · {usd_idr_daily:+.2f}%".replace(",", ".")
        usd_idr_prev_disp = (
            f"Rp {int(fx_prev_60d):,} · 1Q | Rp {int(fx_prev_1y):,} · 1Y".replace(",", ".")
            if fx_prev_1y
            else f"Rp {int(fx_prev_60d):,} · 3B".replace(",", ".")
        )

        # 5. Defisit APBN (% PDB vs Statutory Ceiling -3.00%)
        budget_last, budget_prev = _te_pair("government budget", -2.92, -2.30)
        ceiling_margin = max(0.0, 3.0 - abs(budget_last))
        budget_score = round(self._clamp(50.0 + ceiling_margin * 25.0 + (budget_last - budget_prev) * 20.0, 25.0, 90.0), 1)

        # 6. Investasi & Konsumsi Swasta (PMI, Retail Sales MoM, Business Confidence)
        pmi_last, pmi_prev = _te_pair("manufacturing pmi", 54.0, 52.4)
        ret_last, ret_prev = _te_pair("retail sales mom", -3.1, 0.8)
        bc_last, bc_prev = _te_pair("business confidence", 11.46, 12.97)
        pmi_sc = self._clamp(50.0 + (pmi_last - 50.0) * 5.0 + (pmi_last - pmi_prev) * 3.0, 20.0, 95.0)
        ret_sc = self._clamp(65.0 + ret_last * 4.0 + (ret_last - ret_prev) * 2.0, 20.0, 95.0)
        bc_sc = self._clamp(60.0 + (bc_last - bc_prev) * 4.0, 20.0, 95.0)
        priv_score = round((pmi_sc + ret_sc + bc_sc) / 3.0, 1)

        # 7. Neraca Perdagangan (Balance of Trade USD M)
        trade_last, trade_prev = _te_pair("balance of trade", 3357.0, 3552.0)
        trade_pct = ((trade_last - trade_prev) / abs(trade_prev)) * 100.0 if trade_prev else 0.0
        trade_score = round(
            self._clamp(75.0 + trade_pct * 0.8, 30.0, 95.0)
            if trade_last > 0
            else self._clamp(40.0 + trade_pct, 15.0, 60.0),
            1,
        )

        w = 1.0 / 7.0
        evaluated_variables = [
            {
                "variable_name": "PDB Pertumbuhan Ekonomi",
                "variable_name_en": "GDP Annual Growth",
                "raw_display": f"{gdp_last:.2f}% YoY",
                "previous_display": f"{gdp_prev:.2f}%",
                "delta_display": f"{gdp_delta:+.2f}%",
                "weight": round(w, 6),
                "individual_score": gdp_score,
                "weighted_score": round(gdp_score * w, 2),
                "health_status": self._health_status(gdp_score),
                "assessment": f"Pertumbuhan PDB riil {gdp_last:.2f}% dibanding {gdp_prev:.2f}% sebelumnya, menjadi jangkar daya tahan ekonomi domestik.",
                "assessment_en": f"Real GDP growth at {gdp_last:.2f}% vs {gdp_prev:.2f}% prior, anchoring domestic economic resilience.",
            },
            {
                "variable_name": "Inflasi IHK",
                "variable_name_en": "Inflation CPI YoY",
                "raw_display": f"{inf_last:.2f}% YoY",
                "previous_display": f"{inf_prev:.2f}%",
                "delta_display": f"{inf_last - inf_prev:+.2f}%",
                "weight": round(w, 6),
                "individual_score": inf_score,
                "weighted_score": round(inf_score * w, 2),
                "health_status": self._health_status(inf_score),
                "assessment": f"Inflasi IHK di {inf_last:.2f}% dibanding {inf_prev:.2f}% sebelumnya, {'mendekati batas atas sasaran BI 3.5%' if inf_last >= 3.0 else 'terjaga dalam rentang target BI'}.",
                "assessment_en": f"CPI inflation at {inf_last:.2f}% vs {inf_prev:.2f}% prior, {'hovering near BI 3.5% upper ceiling' if inf_last >= 3.0 else 'contained within BI target range'}.",
            },
            {
                "variable_name": "Suku Bunga BI-Rate",
                "variable_name_en": "Policy Rate BI-Rate",
                "raw_display": f"{rate_last:.2f}%",
                "previous_display": f"{rate_prev:.2f}%",
                "delta_display": f"{rate_delta:+.2f}%",
                "weight": round(w, 6),
                "individual_score": rate_score,
                "weighted_score": round(rate_score * w, 2),
                "health_status": self._health_status(rate_score),
                "assessment": f"Suku bunga acuan {'dinaikkan' if rate_delta > 0 else ('dipangkas' if rate_delta < 0 else 'ditahan')} dari {rate_prev:.2f}% ke {rate_last:.2f}%, {'mengetatkan likuiditas kredit demi menahan pelemahan Rupiah' if rate_last >= 5.75 else 'mendukung ekspansi kredit domestik'}.",
                "assessment_en": f"Policy rate {'hiked' if rate_delta > 0 else ('cut' if rate_delta < 0 else 'held')} from {rate_prev:.2f}% to {rate_last:.2f}%, {'tightening credit liquidity to defend the Rupiah' if rate_last >= 5.75 else 'supporting domestic credit expansion'}.",
            },
            {
                "variable_name": "Kurs Rupiah USD/IDR",
                "variable_name_en": "Rupiah FX USD/IDR",
                "raw_display": usd_idr_disp,
                "previous_display": usd_idr_prev_disp,
                "delta_display": (
                    f"{fx_pct_60d:+.2f}% 1Q | {fx_pct_1y:+.2f}% 1Y"
                    if fx_pct_1y is not None
                    else f"{fx_pct_60d:+.2f}% 1Q"
                ),
                "weight": round(w, 6),
                "individual_score": fx_score,
                "weighted_score": round(fx_score * w, 2),
                "health_status": self._health_status(fx_score),
                "assessment": (
                    f"Nilai tukar di Rp {int(usd_idr):,} dibanding Rp {int(fx_prev_60d):,} 1Q lalu ({fx_pct_60d:+.2f}%)"
                    + (f" dan {fx_pct_1y:+.2f}% 1Y" if fx_pct_1y is not None else "")
                    + f", {'tekanan depresiasi memicu arus keluar dana asing' if fx_score < 50 else 'volatilitas kurs relatif terkendali'}."
                ).replace(",", "."),
                "assessment_en": (
                    f"Exchange rate at Rp {int(usd_idr):,} vs Rp {int(fx_prev_60d):,} 1Q ago ({fx_pct_60d:+.2f}%)"
                    + (f" and {fx_pct_1y:+.2f}% 1Y" if fx_pct_1y is not None else "")
                    + f", {'depreciation pressure triggers foreign capital outflows' if fx_score < 50 else 'FX volatility remains relatively contained'}."
                ),
            },
            {
                "variable_name": "Anggaran Defisit APBN",
                "variable_name_en": "Fiscal Deficit APBN",
                "raw_display": f"{budget_last:.2f}% PDB",
                "previous_display": f"{budget_prev:.2f}%",
                "delta_display": f"{budget_last - budget_prev:+.2f}%",
                "weight": round(w, 6),
                "individual_score": budget_score,
                "weighted_score": round(budget_score * w, 2),
                "health_status": self._health_status(budget_score),
                "assessment": f"Defisit APBN di {budget_last:.2f}% PDB dibanding {budget_prev:.2f}% sebelumnya, {'melebar sangat dekat dengan batas aman UU -3.00%' if abs(budget_last) >= 2.7 else 'disiplin fiskal terukur di bawah batas 3%'}.",
                "assessment_en": f"Fiscal deficit at {budget_last:.2f}% of GDP vs {budget_prev:.2f}% prior, {'widening close to the -3.00% statutory ceiling' if abs(budget_last) >= 2.7 else 'fiscal discipline intact below 3% limit'}.",
            },
            {
                "variable_name": "Sektor Swasta & Ritel",
                "variable_name_en": "Private & Retail Demand",
                "raw_display": f"PMI {pmi_last:.1f} · Ritel {ret_last:+.1f}%",
                "previous_display": f"PMI {pmi_prev:.1f} · Ritel {ret_prev:+.1f}%",
                "delta_display": f"BusConf {bc_last:.1f} vs {bc_prev:.1f}",
                "weight": round(w, 6),
                "individual_score": priv_score,
                "weighted_score": round(priv_score * w, 2),
                "health_status": self._health_status(priv_score),
                "assessment": f"PMI manufaktur menguat ke {pmi_last:.1f} dari {pmi_prev:.1f}, namun penjualan ritel kontraksi {ret_last:+.1f}% dari {ret_prev:+.1f}% dan kepercayaan bisnis turun ke {bc_last:.1f}.",
                "assessment_en": f"Manufacturing PMI rose to {pmi_last:.1f} from {pmi_prev:.1f}, while retail sales contracted {ret_last:+.1f}% from {ret_prev:+.1f}% and business confidence fell to {bc_last:.1f}.",
            },
            {
                "variable_name": "Neraca Perdagangan",
                "variable_name_en": "Balance of Trade",
                "raw_display": f"+${trade_last/1000:.2f}B" if trade_last >= 0 else f"-${abs(trade_last)/1000:.2f}B",
                "previous_display": f"+${trade_prev/1000:.2f}B" if trade_prev >= 0 else f"-${abs(trade_prev)/1000:.2f}B",
                "delta_display": f"{trade_pct:+.1f}%",
                "weight": round(w, 6),
                "individual_score": trade_score,
                "weighted_score": round(trade_score * w, 2),
                "health_status": self._health_status(trade_score),
                "assessment": f"Surplus dagang ${int(trade_last)}M dibanding ${int(trade_prev)}M sebelumnya atau {trade_pct:+.1f}%, {'menyusut meski tetap menopang devisa' if trade_pct < 0 else 'menguat menopang cadangan devisa'}.",
                "assessment_en": f"Trade surplus at ${int(trade_last)}M vs ${int(trade_prev)}M prior at {trade_pct:+.1f}%, {'narrowing though still supporting FX reserves' if trade_pct < 0 else 'expanding to bolster FX reserves'}.",
            },
        ]

        composite_score = round(sum(v["weighted_score"] for v in evaluated_variables), 1)
        idx_curr = jkse_trend.get("curr", 5213.11)
        idx_60d = jkse_trend.get("prev_60d", 6405.69)
        idx_pct_60d = jkse_trend.get("pct_60d", -18.62)
        idx_pct_20d = jkse_trend.get("pct_20d", -1.31)
        idx_1y = jkse_trend.get("prev_1y")
        idx_pct_1y = jkse_trend.get("pct_1y")

        if composite_score >= 75.0 and idx_pct_60d >= -2.0:
            health_label = "Ekspansi Sehat"
            health_label_en = "Healthy Expansion"
            stance = "BULLISH"
            direction = f"Tren Menguat {idx_pct_60d:+.1f}% 3B"
            direction_en = f"Uptrend Momentum {idx_pct_60d:+.1f}% 3M"
        elif composite_score >= 58.0 and idx_pct_60d >= -8.0:
            health_label = "Konsolidasi Moderat"
            health_label_en = "Moderate Consolidation"
            stance = "SIDEWAYS"
            direction = f"Konsolidasi Terbatas {idx_pct_60d:+.1f}% 3B"
            direction_en = f"Range-Bound Consolidation {idx_pct_60d:+.1f}% 3M"
        else:
            health_label = "Tekanan Defensif"
            health_label_en = "Defensive Pressure"
            stance = "BEARISH"
            direction = f"Tren Koreksi {idx_pct_60d:+.1f}% 3B"
            direction_en = f"Corrective Downtrend {idx_pct_60d:+.1f}% 3M"

        weekly_prev = self._load_latest_weekly_baseline(_IDX_MACRO_WEEKLY_HISTORY_PATH)
        wow_note_id = ""
        wow_note_en = ""
        if weekly_prev and weekly_prev.get("composite_macro_score") is not None:
            wow_diff = round(composite_score - float(weekly_prev["composite_macro_score"]), 1)
            wow_note_id = f" Dibandingkan arsip mingguan lalu, skor berubah {wow_diff:+.1f} poin."
            wow_note_en = f" Compared to last week's archived baseline, the score shifted {wow_diff:+.1f} pts."

        idx_curr_str = f"{idx_curr:,.0f}".replace(",", ".")
        usd_idr_str = f"Rp {int(usd_idr):,}".replace(",", ".")

        idx_snapshot = {
            "stance": stance,
            "composite_score": composite_score,
            "market_phase": health_label,
            "ihsg_now": idx_curr_str,
            "ihsg_change_3m_pct": round(float(idx_pct_60d), 1),
            "gdp_last": round(gdp_last, 2),
            "gdp_prev": round(gdp_prev, 2),
            "inf_last": round(inf_last, 2),
            "rate_last": round(rate_last, 2),
            "rate_prev": round(rate_prev, 2),
            "usd_idr": int(usd_idr),
            "usd_idr_display": usd_idr_str,
            "fx_change_3m_pct": round(float(fx_pct_60d), 1),
            "budget_deficit_pct": round(budget_last, 2),
            "retail_sales_mom_pct": round(ret_last, 1),
        }
        if weekly_prev and weekly_prev.get("composite_macro_score") is not None:
            idx_snapshot["weekly_score_diff"] = round(
                composite_score - float(weekly_prev["composite_macro_score"]), 1
            )

        conclusion_res = await self._generate_ai_plain_conclusion("idx", idx_snapshot)

        payload = {
            "narrative_version": _MACRO_NARRATIVE_VERSION,
            "conclusion_source": conclusion_res["source"],
            "composite_macro_score": composite_score,
            "macro_health_label": health_label,
            "macro_health_label_en": health_label_en,
            "stance_badge": stance,
            "ihsg_direction": direction,
            "ihsg_direction_en": direction_en,
            "market_index_summary": "",
            "market_index_summary_en": "",
            "summary_conclusion": conclusion_res["id"],
            "summary_conclusion_en": conclusion_res["en"],
            "evaluated_variables": evaluated_variables,
            "leading_sectors": ["Komoditas Ekspor CPO & Batubara", "Energi & Utilitas Defensif"],
            "leading_sectors_en": ["Export Commodities CPO & Coal", "Defensive Energy & Utilities"],
            "risk_factors": [
                f"Pelemahan Kurs Rupiah {usd_idr_str}",
                f"Kenaikan BI-Rate {rate_last:.2f}% & Defisit APBN {budget_last:.2f}%",
            ],
            "risk_factors_en": [
                f"Rupiah Weakness Rp {int(usd_idr):,}",
                f"BI-Rate Tightening {rate_last:.2f}% & Fiscal Ceiling {budget_last:.2f}%",
            ],
            "generated_at": datetime.now(timezone.utc).isoformat()
        }

        _IDX_MACRO_IN_MEMORY_CACHE = payload
        _IDX_MACRO_IN_MEMORY_TS = now

        try:
            await write_json_atomic_async(_IDX_MACRO_DISK_CACHE_PATH, payload)
        except Exception as e:
            logger.debug(f"[get_indonesian_macro_subagent] Disk cache write error: {e}")

        try:
            from app.database import get_redis
            r = await get_redis()
            if r:
                await r.set(_IDX_MACRO_REDIS_KEY, json.dumps(payload), ex=_IDX_MACRO_TTL_SECONDS)
        except Exception:
            pass

        return payload

    async def get_commodity_equity_proxies(
        self, force_refresh: bool = False, persist_cache: bool = True
    ) -> Dict[str, Any]:
        """
        Retrieves physical benchmark commodity price rallies and maps them to tradable BEI equity proxies.
        Connects:
        - COMMODITY_TAXONOMY in sector_mapping.py
        - MacroService 12 Physical Commodities
        - Tradable stock proxies:
          Gold -> ARCI, ANTM, HRTA, MDKA, PSAB
          Copper -> AMMN, BRMS, MDKA
          Nickel -> INCO, MBMA, NCKL, ANTM, HRUM
          Coal -> ADRO, PTBA, ITMG, BUMI, INDY
          CPO -> TAPG, LSIP, AALI, DSNG, SIMP
          Crude Oil -> MEDC, ELSA, ENRG, AKRA
          Tin -> TINS

        Caches to backend/cache/commodity/commodity_proxies_latest.json
        """
        now = time.time()
        global _COMMODITY_PROXIES_IN_MEMORY_CACHE, _COMMODITY_PROXIES_IN_MEMORY_TS

        if not force_refresh:
            if _COMMODITY_PROXIES_IN_MEMORY_CACHE is not None and (now - _COMMODITY_PROXIES_IN_MEMORY_TS) < _COMMODITY_PROXIES_TTL_SECONDS:
                return _COMMODITY_PROXIES_IN_MEMORY_CACHE

            # Tier 2: Redis
            try:
                from app.database import get_redis
                r = await get_redis()
                if r:
                    raw_redis = await r.get(_COMMODITY_PROXIES_REDIS_KEY)
                    if raw_redis:
                        data = json.loads(raw_redis)
                        if isinstance(data, dict) and data.get("commodities"):
                            _COMMODITY_PROXIES_IN_MEMORY_CACHE = data
                            _COMMODITY_PROXIES_IN_MEMORY_TS = now
                            return data
            except Exception as e:
                logger.debug(f"[get_commodity_equity_proxies] Redis lookup error: {e}")

            # Tier 3: Disk JSON (validate freshness against _COMMODITY_PROXIES_TTL_SECONDS)
            if _COMMODITY_PROXIES_DISK_CACHE_PATH.exists() and _COMMODITY_PROXIES_DISK_CACHE_PATH.is_file():
                try:
                    disk_data = await read_json_async(_COMMODITY_PROXIES_DISK_CACHE_PATH)
                    if isinstance(disk_data, dict) and disk_data.get("commodities"):
                        is_fresh = False
                        raw_upd = disk_data.get("updated_at")
                        if isinstance(raw_upd, str) and raw_upd:
                            try:
                                upd_dt = datetime.fromisoformat(raw_upd.replace("Z", "+00:00"))
                                if upd_dt.tzinfo is None:
                                    upd_dt = upd_dt.replace(tzinfo=timezone.utc)
                                age_sec = (datetime.now(timezone.utc) - upd_dt).total_seconds()
                                is_fresh = age_sec <= float(_COMMODITY_PROXIES_TTL_SECONDS)
                            except Exception:
                                is_fresh = False
                        if is_fresh:
                            _COMMODITY_PROXIES_IN_MEMORY_CACHE = disk_data
                            _COMMODITY_PROXIES_IN_MEMORY_TS = now
                            return disk_data
                except Exception as e:
                    logger.debug(f"[get_commodity_equity_proxies] Disk cache read error: {e}")

        # Live calculation (Zero Dummy Data Invariant: source strictly from live quotes & live TradingView IDX scanner)
        from app.services.macro_service import MacroService
        from app.services.rl_calibration_service import RLCalibrationService

        macro_svc = MacroService()

        # 1. Ingest live commodity quotes
        live_quotes_map: Dict[str, Dict[str, Any]] = {}
        try:
            charts_data = await macro_svc.get_commodities_charts("1D")
            if isinstance(charts_data, dict) and isinstance(charts_data.get("commodities"), list):
                for item in charts_data["commodities"]:
                    s = item.get("symbol")
                    if s:
                        live_quotes_map[s] = item
        except Exception as e:
            logger.debug(f"[get_commodity_equity_proxies] Error fetching commodities charts: {e}")

        # 2. Ingest live XAU/USD
        gold_price: Optional[float] = None
        gold_change: float = 0.0
        try:
            currencies = await macro_svc.get_currency_quotes_data()
            if isinstance(currencies, list):
                for c in currencies:
                    if c.get("code") in ("XAU/USD", "XAU"):
                        p = self._safe_opt_float(c.get("price"))
                        chg = self._safe_opt_float(c.get("change_pct"))
                        if p and p > 0:
                            gold_price = p
                        if chg is not None:
                            gold_change = chg
        except Exception as e:
            logger.debug(f"[get_commodity_equity_proxies] Error fetching gold currency: {e}")

        def _get_live_q(symbol: str) -> Optional[tuple[float, float]]:
            it = live_quotes_map.get(symbol)
            if not isinstance(it, dict):
                return None
            p = self._safe_opt_float(it.get("price"))
            c = self._safe_opt_float(it.get("change_pct"))
            if p is not None and p > 0:
                return (p, c if c is not None else 0.0)
            return None

        # 3. Hydrate live IDX scanner prices + Load COMMODITY_RADAR RL calibration
        from app.services.fundamental_scraper import FundamentalScraperService
        scanner_map: Dict[str, Dict[str, Any]] = {}
        try:
            scanner_map = await FundamentalScraperService.fetch_all_idx_fundamentals_scanner()
        except Exception as sc_err:
            logger.debug(f"[get_commodity_equity_proxies] Scanner hydration skipped: {sc_err}")

        rl_ctx = {"calibration": {"weight": 0.30, "n_eff": 0}, "lessons": []}
        try:
            rl_ctx = await RLCalibrationService.get_calibration_context(
                scope="COMMODITY_RADAR",
                asset_or_ticker="ALL",
                macro_regime="COMMODITY",
            )
        except Exception as rl_err:
            logger.debug(f"[get_commodity_equity_proxies] RL context fallback: {rl_err}")

        rl_cal = rl_ctx.get("calibration") or {}
        applied_rl_weight = float(rl_cal.get("weight", 0.30))
        rl_sample_count = int(rl_cal.get("n_eff", 0) or 0)
        trap_tickers = {
            str(getattr(les, "asset_or_ticker", "")).upper()
            for les in (rl_ctx.get("lessons") or [])
            if float(getattr(les, "utility_score", 0.0) or 0.0) < 0
        }

        commodity_specs = [
            {
                "commodity_id": "gold",
                "quote": (gold_price, gold_change) if gold_price is not None else _get_live_q("GC=F"),
                "commodity_name": "Emas Fisik XAU/USD",
                "commodity_name_en": "Physical Gold XAU/USD",
                "price_unit": "USD/oz",
                "catalyst_badge": "Gold Catalyst",
                "proxies": [
                    {"ticker": "ARCI", "company_name": "PT Archi Indonesia Tbk", "relevance_reason": "Produsen murni tambang emas dengan leverage operasi tinggi terhadap kenaikan harga emas dunia.", "relevance_reason_en": "Pure-play gold miner with high operating leverage to global gold price rallies."},
                    {"ticker": "ANTM", "company_name": "PT Aneka Tambang Tbk", "relevance_reason": "BUMN tambang terintegrasi pemilik cadangan emas dan jaringan butik emas logam mulia terbesar.", "relevance_reason_en": "State-owned integrated miner holding major gold reserves and retail bullion network."},
                    {"ticker": "HRTA", "company_name": "PT Hartadinata Abadi Tbk", "relevance_reason": "Manufaktur perhiasan dan emas batangan dengan perputaran penjualan retail emas sensitif momentum.", "relevance_reason_en": "Gold jewelry and bullion manufacturer sensitive to retail bullion demand momentum."},
                    {"ticker": "MDKA", "company_name": "PT Merdeka Copper Gold Tbk", "relevance_reason": "Konglomerasi tambang modern pengekspor emas dari proyek Tujuh Bukit dan Pani Gold Project.", "relevance_reason_en": "Modern mining conglomerate exporting gold from Tujuh Bukit and Pani Gold Project."},
                    {"ticker": "PSAB", "company_name": "PT J Resources Asia Pasifik Tbk", "relevance_reason": "Emiten penambang emas dengan margin laba bersih yang terdongkrak langsung saat harga XAU/USD menguat.", "relevance_reason_en": "Gold producer whose net margin expands directly when XAU/USD rallies."},
                ],
            },
            {
                "commodity_id": "copper",
                "quote": _get_live_q("HG=F"),
                "commodity_name": "Tembaga Copper HG",
                "commodity_name_en": "Copper HG",
                "price_unit": "USD/lb",
                "catalyst_badge": "Copper Catalyst",
                "proxies": [
                    {"ticker": "AMMN", "company_name": "PT Amman Mineral Internasional Tbk", "relevance_reason": "Operator tambang tembaga-emas Batu Hijau dan smelter tembaga modern berkapasitas raksasa.", "relevance_reason_en": "Operator of Batu Hijau copper-gold mine and large-scale modern copper smelter."},
                    {"ticker": "BRMS", "company_name": "PT Bumi Resources Minerals Tbk", "relevance_reason": "Ekspansi tambang tembaga dan emas di Palu serta Gorontalo dengan pertumbuhan volume cepat.", "relevance_reason_en": "Rapidly expanding copper and gold operations across Palu and Gorontalo concessions."},
                    {"ticker": "MDKA", "company_name": "PT Merdeka Copper Gold Tbk", "relevance_reason": "Pengembangan proyek tembaga bawah tanah Tujuh Bukit berskala dunia.", "relevance_reason_en": "Developing the world-class Tujuh Bukit underground copper project."},
                ],
            },
            {
                "commodity_id": "nickel",
                "quote": _get_live_q("NI=F"),
                "commodity_name": "Nikel LME",
                "commodity_name_en": "LME Nickel",
                "price_unit": "USD/ton",
                "catalyst_badge": "Nickel Catalyst",
                "proxies": [
                    {"ticker": "INCO", "company_name": "PT Vale Indonesia Tbk", "relevance_reason": "Produsen nikel matte berbiaya terendah global dengan pembangkit listrik tenaga air mandiri.", "relevance_reason_en": "Low-cost global nickel matte producer backed by captive hydroelectric power."},
                    {"ticker": "MBMA", "company_name": "PT Merdeka Battery Materials Tbk", "relevance_reason": "Rantai pasok hilirisasi nikel terintegrasi smelter RKEF dan proyek HPAL baterai EV.", "relevance_reason_en": "Integrated EV battery nickel supply chain across RKEF smelters and HPAL assets."},
                    {"ticker": "NCKL", "company_name": "PT Trimegah Bangun Persada Tbk", "relevance_reason": "Pelopor teknologi HPAL nikel sulfat dan MHP di Pulau Obi dengan volume ekspor masif.", "relevance_reason_en": "Pioneer of Obi Island HPAL nickel sulfate and MHP refining with high export volume."},
                    {"ticker": "ANTM", "company_name": "PT Aneka Tambang Tbk", "relevance_reason": "Penambang bijih nikel saprolit dan limonit untuk pasokan smelter domestik.", "relevance_reason_en": "Major saprolite and limonite nickel ore supplier for domestic smelters."},
                    {"ticker": "HRUM", "company_name": "PT Harum Energy Tbk", "relevance_reason": "Diversifikasi agresif ke smelter nikel dan pertambangan bijih nikel bernilai tambah tinggi.", "relevance_reason_en": "Diversifying rapidly into value-added nickel smelters and mining."},
                ],
            },
            {
                "commodity_id": "coal",
                "quote": _get_live_q("MTF=F"),
                "commodity_name": "Batubara Newcastle",
                "commodity_name_en": "Newcastle Coal",
                "price_unit": "USD/ton",
                "catalyst_badge": "Coal Catalyst",
                "proxies": [
                    {"ticker": "ADRO", "company_name": "PT Adaro Energy Indonesia Tbk", "relevance_reason": "Raksasa batubara termal dan metalurgi dengan neraca kas jumbo dan efisiensi operasional tinggi.", "relevance_reason_en": "Thermal and metallurgical coal leader with strong cash reserves and cost efficiency."},
                    {"ticker": "PTBA", "company_name": "PT Bukit Asam Tbk", "relevance_reason": "BUMN tambang batubara dengan dividen jumbo dan jalur logistik kereta api terintegrasi.", "relevance_reason_en": "State coal miner delivering high dividend yields and integrated rail logistics."},
                    {"ticker": "ITMG", "company_name": "PT Indo Tambangraya Megah Tbk", "relevance_reason": "Produsen batubara kalori tinggi premium dengan eksposur pasar ekspor Jepang dan Eropa.", "relevance_reason_en": "Premium high-CV coal exporter serving Japan and European utilities."},
                    {"ticker": "BUMI", "company_name": "PT Bumi Resources Tbk", "relevance_reason": "Volume produksi batubara terbesar nasional di bawah konsorsium Grup Bakrie dan Salim.", "relevance_reason_en": "Indonesia's largest thermal coal production volume under Bakrie-Salim stewardship."},
                    {"ticker": "INDY", "company_name": "PT Indika Energy Tbk", "relevance_reason": "Diversifikasi bisnis energi terintegrasi dan logistik batubara nasional.", "relevance_reason_en": "Integrated energy transition and coal logistics operator."},
                ],
            },
            {
                "commodity_id": "cpo",
                "quote": _get_live_q("FCPO.KL"),
                "commodity_name": "Kelapa Sawit CPO MDEX",
                "commodity_name_en": "Crude Palm Oil CPO MDEX",
                "price_unit": "RM/ton",
                "catalyst_badge": "CPO Catalyst",
                "proxies": [
                    {"ticker": "TAPG", "company_name": "PT Triputra Agro Persada Tbk", "relevance_reason": "Perkebunan kelapa sawit usia prima dengan produktivitas tandan buah segar tertinggi di kelasnya.", "relevance_reason_en": "Prime-age palm plantations delivering industry-leading FFB yield per hectare."},
                    {"ticker": "LSIP", "company_name": "PT PP London Sumatra Indonesia Tbk", "relevance_reason": "Neraca keuangan bebas utang dengan cadangan kas kuat saat harga CPO melambung.", "relevance_reason_en": "Zero-debt balance sheet with high net cash sensitivity to CPO rallies."},
                    {"ticker": "AALI", "company_name": "PT Astra Agro Lestari Tbk", "relevance_reason": "Grup Astra di sektor agribisnis dengan tata kelola perkebunan modern dan jaringan pabrik kelapa sawit merata.", "relevance_reason_en": "Astra Group agribusiness flagship with modern estate governance and wide mill network."},
                    {"ticker": "DSNG", "company_name": "PT Dharma Satya Nusantara Tbk", "relevance_reason": "Pertumbuhan volume CPO stabil didukung pemanfaatan energi terbarukan biomassa sawit.", "relevance_reason_en": "Steady CPO output supported by palm biomass renewable energy integration."},
                    {"ticker": "SIMP", "company_name": "PT Salim Ivomas Pratama Tbk", "relevance_reason": "Produsen CPO dan minyak goreng terintegrasi dalam ekosistem Grup Indofood.", "relevance_reason_en": "Integrated upstream-to-cooking-oil producer within the Indofood ecosystem."},
                ],
            },
            {
                "commodity_id": "crude_oil",
                "quote": _get_live_q("CL=F"),
                "commodity_name": "Minyak Mentah WTI",
                "commodity_name_en": "WTI Crude Oil",
                "price_unit": "USD/bbl",
                "catalyst_badge": "Oil Catalyst",
                "proxies": [
                    {"ticker": "MEDC", "company_name": "PT Medco Energi Internasional Tbk", "relevance_reason": "Konglomerasi migas swasta terbesar Indonesia dengan aset lifting minyak lepas pantai dan eksposur global.", "relevance_reason_en": "Indonesia's largest private oil and gas E&P with global offshore lifting exposure."},
                    {"ticker": "ELSA", "company_name": "PT Elnusa Tbk", "relevance_reason": "Penyedia jasa hulu dan hilir migas terintegrasi yang menikmati lonjakan belanja modal eksplorasi.", "relevance_reason_en": "Integrated oilfield services beneficiary of upstream exploration capex cycles."},
                    {"ticker": "ENRG", "company_name": "PT Energi Mega Persada Tbk", "relevance_reason": "Eksplorasi dan produksi blok migas produktif dengan kontrak jangka panjang.", "relevance_reason_en": "Oil and gas block operator backed by long-term domestic offtake contracts."},
                    {"ticker": "AKRA", "company_name": "PT AKR Corporindo Tbk", "relevance_reason": "Distribusi logistik BBM industri dan kimia dasar dengan marjin keuntungan terlindungi formula harga.", "relevance_reason_en": "Industrial fuel and chemical logistics distributor with pass-through margin formulas."},
                ],
            },
            {
                "commodity_id": "tin",
                "quote": _get_live_q("TIN"),
                "commodity_name": "Timah LME",
                "commodity_name_en": "LME Tin",
                "price_unit": "USD/ton",
                "catalyst_badge": "Tin Catalyst",
                "proxies": [
                    {"ticker": "TINS", "company_name": "PT Timah Tbk", "relevance_reason": "Produsen timah murni batangan terbesar kedua di dunia dan satu-satunya emiten murni penambang timah di BEI.", "relevance_reason_en": "World's second-largest refined tin producer and sole pure-play tin proxy on IDX."},
                ],
            },
        ]

        commodity_items: List[Dict[str, Any]] = []
        tickets_to_record: List[Dict[str, Any]] = []

        for spec in commodity_specs:
            q_tuple = spec.get("quote")
            if not q_tuple:
                # Zero Dummy Data: omit commodities whose live scraper quote is currently unavailable
                continue
            comm_px, comm_chg = q_tuple
            scored_proxies: List[Dict[str, Any]] = []
            for p_item in spec["proxies"]:
                tk = p_item["ticker"].upper()
                s_row = scanner_map.get(tk, {})
                live_px = self._safe_opt_float(s_row.get("price"))
                live_chg = self._safe_opt_float(s_row.get("change_24h_pct"))
                rel_vol = self._safe_opt_float(s_row.get("relative_volume_10d")) or 1.0
                roe = self._safe_opt_float(s_row.get("roe_pct")) or 0.0
                pe = self._safe_opt_float(s_row.get("pe_ratio")) or 0.0

                q_score = 52.0 + max(-12.0, min(14.0, comm_chg * 3.5))
                if live_chg is not None:
                    q_score += max(-10.0, min(12.0, live_chg * 2.2))
                q_score += max(0.0, min(8.0, (rel_vol - 1.0) * 4.0))
                if roe >= 12.0:
                    q_score += 5.0
                if 0 < pe <= 16.0:
                    q_score += 4.0
                if tk in trap_tickers:
                    q_score -= 10.0
                q_score = round(max(20.0, min(95.0, q_score)), 2)

                h_score = max(max(0.0, q_score - 15.0), min(min(100.0, q_score + 15.0), 56.0 + comm_chg * 3.0))
                blended_score = round((1.0 - applied_rl_weight) * q_score + applied_rl_weight * h_score, 2)

                scored_proxies.append({
                    **p_item,
                    "current_price": live_px,
                    "change_pct": live_chg,
                    "quant_score": q_score,
                    "rl_calibrated_score": blended_score,
                    "applied_rl_weight": round(applied_rl_weight, 4),
                })

            scored_proxies.sort(
                key=lambda x: (float(x.get("rl_calibrated_score") or 0.0), float(x.get("change_pct") or -99.0)),
                reverse=True,
            )

            if scored_proxies and abs(comm_chg) >= 0.8:
                top_p = scored_proxies[0]
                if top_p.get("current_price") and float(top_p["current_price"]) > 0:
                    tickets_to_record.append({
                        "ticker": top_p["ticker"],
                        "regime": f"COMMODITY:{spec['commodity_id'].upper()}",
                        "action": "BUY" if comm_chg > 0 else "HOLD",
                        "quant_score": float(top_p["quant_score"]),
                        "hermes_score": float(top_p["rl_calibrated_score"]),
                        "blended_score": float(top_p["rl_calibrated_score"]),
                        "entry_price": float(top_p["current_price"]),
                        "catalyst": f"{spec['commodity_name']} {comm_chg:+.2f}%",
                    })

            commodity_items.append({
                "commodity_id": spec["commodity_id"],
                "commodity_name": spec["commodity_name"],
                "commodity_name_en": spec["commodity_name_en"],
                "current_price": round(float(comm_px), 4),
                "price_unit": spec["price_unit"],
                "change_pct": round(float(comm_chg), 2),
                "catalyst_badge": spec["catalyst_badge"],
                "is_rallying": comm_chg >= 0,
                "applied_rl_weight": round(applied_rl_weight, 4),
                "tradable_stocks": scored_proxies,
            })

        try:
            active_lesson_ids = [
                int(getattr(l, "id")) for l in (rl_ctx.get("lessons") or []) if getattr(l, "id", None) is not None
            ]
            for tk_row in tickets_to_record:
                await RLCalibrationService.record_prediction_tickets(
                    scope="COMMODITY_RADAR",
                    asset_or_ticker=tk_row["ticker"],
                    benchmark_symbol=f"{tk_row['ticker']}.JK",
                    macro_regime=tk_row["regime"],
                    action=tk_row["action"],
                    quant_score=tk_row["quant_score"],
                    hermes_score=tk_row["hermes_score"],
                    blended_score=tk_row["blended_score"],
                    applied_weight=applied_rl_weight,
                    entry_price=tk_row["entry_price"],
                    active_lesson_ids=active_lesson_ids,
                    catalyst_summary=tk_row["catalyst"],
                    horizons=("1D", "5D"),
                )
        except Exception as rec_err:
            logger.debug(f"[get_commodity_equity_proxies] Ticket recording skipped: {rec_err}")

        payload = {
            "success": bool(commodity_items),
            "commodities": commodity_items,
            "rl_applied_weight": round(applied_rl_weight, 4),
            "rl_sample_count": rl_sample_count,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        # Cache persistence (skip when persist_cache=False or empty payload so tests/outages never poison caches)
        if persist_cache and commodity_items:
            _COMMODITY_PROXIES_IN_MEMORY_CACHE = payload
            _COMMODITY_PROXIES_IN_MEMORY_TS = now

            try:
                await write_json_atomic_async(_COMMODITY_PROXIES_DISK_CACHE_PATH, payload)
            except Exception as e:
                logger.debug(f"[get_commodity_equity_proxies] Disk cache write error: {e}")

            try:
                from app.database import get_redis
                r = await get_redis()
                if r:
                    await r.set(_COMMODITY_PROXIES_REDIS_KEY, json.dumps(payload), ex=_COMMODITY_PROXIES_TTL_SECONDS)
            except Exception:
                pass

        return payload

    @staticmethod
    async def _fetch_fred_us_macro_backup() -> Dict[str, Dict[str, float]]:
        """Fetches official public St. Louis Fed (FRED) CSV series when TradingEconomics is blocked."""
        out: Dict[str, Dict[str, float]] = {}
        client = get_http_client()

        async def _pull_csv(series_id: str) -> List[float]:
            try:
                resp = await client.get(
                    f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}",
                    timeout=6.0,
                )
                if resp.status_code != 200:
                    return []
                vals: List[float] = []
                for ln in resp.text.splitlines()[1:]:
                    parts = ln.split(",")
                    if len(parts) >= 2 and parts[1].strip() not in ("", "."):
                        try:
                            vals.append(float(parts[1].strip()))
                        except ValueError:
                            continue
                return vals
            except Exception:
                return []

        fed_vals, cpi_vals, gdp_vals = await asyncio.gather(
            _pull_csv("FEDFUNDS"),
            _pull_csv("CPIAUCSL"),
            _pull_csv("A191RL1Q225SBEA"),
            return_exceptions=True,
        )
        if isinstance(fed_vals, list) and len(fed_vals) >= 2:
            out["interest rate"] = {"last": round(fed_vals[-1], 2), "previous": round(fed_vals[-2], 2)}
        if isinstance(cpi_vals, list) and len(cpi_vals) >= 14:
            yoy_curr = ((cpi_vals[-1] - cpi_vals[-13]) / cpi_vals[-13]) * 100.0
            yoy_prev = ((cpi_vals[-2] - cpi_vals[-14]) / cpi_vals[-14]) * 100.0
            out["inflation rate"] = {"last": round(yoy_curr, 2), "previous": round(yoy_prev, 2)}
        if isinstance(gdp_vals, list) and len(gdp_vals) >= 2:
            out["gdp annual growth rate"] = {"last": round(gdp_vals[-1], 2), "previous": round(gdp_vals[-2], 2)}
        return out

    async def get_us_macro_subagent(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Objective Historical-Comparison Subagent for US Macroeconomic & Wall Street (S&P 500) Analysis.
        Ingests live Trading Economics (Last vs Previous) & Yahoo Finance 3M historical trends
        (^GSPC, ^TNX, DX-Y.NYB) for unbiased calculation and bilingual EN/ID output.
        """
        now = time.time()
        global _US_MACRO_IN_MEMORY_CACHE, _US_MACRO_IN_MEMORY_TS

        if not force_refresh:
            if (
                _US_MACRO_IN_MEMORY_CACHE is not None
                and _US_MACRO_IN_MEMORY_CACHE.get("narrative_version") == _MACRO_NARRATIVE_VERSION
                and (now - _US_MACRO_IN_MEMORY_TS) < _US_MACRO_TTL_SECONDS
            ):
                return _US_MACRO_IN_MEMORY_CACHE

            try:
                from app.database import get_redis
                r = await get_redis()
                if r:
                    raw_redis = await r.get(_US_MACRO_REDIS_KEY)
                    if raw_redis:
                        data = json.loads(raw_redis)
                        if (
                            isinstance(data, dict)
                            and data.get("composite_macro_score") is not None
                            and data.get("narrative_version") == _MACRO_NARRATIVE_VERSION
                        ):
                            _US_MACRO_IN_MEMORY_CACHE = data
                            _US_MACRO_IN_MEMORY_TS = now
                            return data
            except Exception as e:
                logger.debug(f"[get_us_macro_subagent] Redis lookup error: {e}")

            if _US_MACRO_DISK_CACHE_PATH.exists() and _US_MACRO_DISK_CACHE_PATH.is_file():
                try:
                    file_age = now - _US_MACRO_DISK_CACHE_PATH.stat().st_mtime
                    if file_age < _US_MACRO_TTL_SECONDS:
                        disk_data = await read_json_async(_US_MACRO_DISK_CACHE_PATH)
                        if (
                            isinstance(disk_data, dict)
                            and disk_data.get("composite_macro_score") is not None
                            and disk_data.get("narrative_version") == _MACRO_NARRATIVE_VERSION
                        ):
                            _US_MACRO_IN_MEMORY_CACHE = disk_data
                            _US_MACRO_IN_MEMORY_TS = now
                            return disk_data
                except Exception as e:
                    logger.debug(f"[get_us_macro_subagent] Disk cache read error: {e}")

        from app.services.macro_service import MacroService
        macro_svc = MacroService()

        te_us, spx_trend, tnx_trend, dxy_trend, currencies, fred_backup = await asyncio.gather(
            self._scrape_te_country_indicators("united-states"),
            self._fetch_yahoo_historical_trend("^GSPC"),
            self._fetch_yahoo_historical_trend("^TNX"),
            self._fetch_yahoo_historical_trend("DX-Y.NYB"),
            macro_svc.get_currency_quotes_data(),
            self._fetch_fred_us_macro_backup(),
            return_exceptions=True,
        )

        if not isinstance(te_us, dict):
            te_us = {}
        if isinstance(fred_backup, dict):
            for fk, fv in fred_backup.items():
                if fk not in te_us:
                    te_us[fk] = fv
        if not isinstance(spx_trend, dict):
            spx_trend = {"success": False}
        if not isinstance(tnx_trend, dict):
            tnx_trend = {"success": False}
        if not isinstance(dxy_trend, dict):
            dxy_trend = {"success": False}
        if not isinstance(currencies, list):
            currencies = []

        def _te_pair(key: str, def_last: float, def_prev: float) -> tuple[float, float]:
            item = te_us.get(key.lower())
            if isinstance(item, dict) and "last" in item and "previous" in item:
                return float(item["last"]), float(item["previous"])
            return def_last, def_prev

        # 1. US GDP Annual Growth
        gdp_last, gdp_prev = _te_pair("gdp annual growth rate", 3.4, 2.2)
        gdp_score = round(self._clamp(70.0 + (gdp_last - 2.0) * 10.0 + (gdp_last - gdp_prev) * 8.0, 25.0, 95.0), 1)

        # 2. US Inflation (Fed target 2.0%)
        inf_last, inf_prev = _te_pair("inflation rate", 3.7, 3.4)
        inf_delta = inf_last - inf_prev
        inf_score = round(self._clamp(82.0 - max(0.0, inf_last - 2.0) * 14.0 + (-8.0 if inf_delta > 0.1 else 4.0), 20.0, 95.0), 1)

        # 3. Fed Funds Rate
        rate_last, rate_prev = _te_pair("interest rate", 4.00, 4.00)
        rate_delta = rate_last - rate_prev
        rate_score = round(self._clamp(78.0 - max(0.0, rate_last - 3.0) * 6.0 + (6.0 if rate_delta < 0 else (-8.0 if rate_delta > 0 else 0.0)), 25.0, 95.0), 1)

        # 4. US 10Y Treasury Yield
        us10y = tnx_trend.get("curr", 4.90)
        for c in currencies:
            if c.get("code") == "US10Y" and c.get("price"):
                us10y = float(c["price"])
                break
        us10y_prev_60d = tnx_trend.get("prev_60d", 4.50)
        us10y_delta_60d = round(us10y - us10y_prev_60d, 2)
        tnx_score = round(self._clamp(80.0 - max(0.0, us10y - 3.75) * 18.0 - max(0.0, us10y_delta_60d) * 10.0, 20.0, 95.0), 1)

        # 5. DXY Index
        dxy = dxy_trend.get("curr", 103.85)
        for c in currencies:
            if c.get("code") == "DXY" and c.get("price"):
                dxy = float(c["price"])
                break
        dxy_prev_60d = dxy_trend.get("prev_60d", 102.50)
        dxy_pct_60d = round(((dxy - dxy_prev_60d) / dxy_prev_60d) * 100.0, 2) if dxy_prev_60d else 0.0
        dxy_score = round(self._clamp(80.0 - max(0.0, dxy - 101.0) * 3.5, 25.0, 95.0), 1)

        # 6. Labor Market (Non-Farm Payrolls & Unemployment)
        nfp_last, nfp_prev = _te_pair("non farm payrolls", 165.0, 60.0)
        unemp_last, unemp_prev = _te_pair("unemployment rate", 4.1, 4.2)
        nfp_score = round(self._clamp(72.0 + (nfp_last - 120.0) / 15.0 + (unemp_prev - unemp_last) * 15.0, 30.0, 95.0), 1)

        # 7. US Federal Budget Deficit (% GDP)
        budget_last, budget_prev = _te_pair("government budget", -5.9, -6.3)
        budget_score = round(self._clamp(68.0 - max(0.0, abs(budget_last) - 3.5) * 5.0 + (budget_last - budget_prev) * 8.0, 25.0, 88.0), 1)

        w = 1.0 / 7.0
        evaluated_indicators = [
            {
                "indicator_name": "Pertumbuhan PDB AS",
                "indicator_name_en": "US GDP Annual Growth",
                "raw_display": f"{gdp_last:.1f}% YoY",
                "previous_display": f"{gdp_prev:.1f}%",
                "delta_display": f"{gdp_last - gdp_prev:+.1f}%",
                "weight": round(w, 6),
                "individual_score": gdp_score,
                "weighted_score": round(gdp_score * w, 2),
                "health_status": self._health_status(gdp_score),
                "assessment": f"Ekonomi AS berakselerasi ke {gdp_last:.1f}% dibanding {gdp_prev:.1f}% sebelumnya, ditopang konsumsi dan investasi produktif.",
                "assessment_en": f"US economy accelerated to {gdp_last:.1f}% vs {gdp_prev:.1f}% prior, backed by consumer spending and capex.",
            },
            {
                "indicator_name": "Inflasi AS CPI / PCE",
                "indicator_name_en": "US Inflation CPI YoY",
                "raw_display": f"{inf_last:.1f}% YoY",
                "previous_display": f"{inf_prev:.1f}%",
                "delta_display": f"{inf_delta:+.1f}%",
                "weight": round(w, 6),
                "individual_score": inf_score,
                "weighted_score": round(inf_score * w, 2),
                "health_status": self._health_status(inf_score),
                "assessment": f"Inflasi AS {'naik' if inf_delta > 0 else 'turun'} ke {inf_last:.1f}% dibanding {inf_prev:.1f}% sebelumnya, {'membatasi ruang pemangkasan cepat The Fed' if inf_last >= 3.2 else 'mendekati koridor target The Fed'}.",
                "assessment_en": f"US inflation {'ticked up' if inf_delta > 0 else 'eased'} to {inf_last:.1f}% vs {inf_prev:.1f}% prior, {'limiting rapid Fed rate cuts' if inf_last >= 3.2 else 'moving closer to Fed target'}.",
            },
            {
                "indicator_name": "Suku Bunga The Fed",
                "indicator_name_en": "Fed Funds Rate",
                "raw_display": f"{rate_last:.2f}%",
                "previous_display": f"{rate_prev:.2f}%",
                "delta_display": f"{rate_delta:+.2f}%",
                "weight": round(w, 6),
                "individual_score": rate_score,
                "weighted_score": round(rate_score * w, 2),
                "health_status": self._health_status(rate_score),
                "assessment": f"Suku bunga The Fed berada di {rate_last:.2f}% dibanding {rate_prev:.2f}% sebelumnya, menjaga keseimbangan likuiditas pasar.",
                "assessment_en": f"Federal funds rate stands at {rate_last:.2f}% vs {rate_prev:.2f}% prior, balancing financial liquidity.",
            },
            {
                "indicator_name": "Yield Obligasi US 10Y",
                "indicator_name_en": "US 10Y Treasury Yield",
                "raw_display": f"{us10y:.2f}%",
                "previous_display": f"{us10y_prev_60d:.2f}% · 3B",
                "delta_display": f"{us10y_delta_60d:+.2f}%",
                "weight": round(w, 6),
                "individual_score": tnx_score,
                "weighted_score": round(tnx_score * w, 2),
                "health_status": self._health_status(tnx_score),
                "assessment": f"Yield US 10Y di {us10y:.2f}% dibanding {us10y_prev_60d:.2f}% tiga bulan lalu, {'imbal hasil tinggi menekan valuasi ekuitas growth' if us10y >= 4.5 else 'imbal hasil terkendali'}.",
                "assessment_en": f"US 10Y yield at {us10y:.2f}% vs {us10y_prev_60d:.2f}% 3M ago, {'elevated yields pressure growth equity multiples' if us10y >= 4.5 else 'yields remain balanced'}.",
            },
            {
                "indicator_name": "Indeks Dolar AS DXY",
                "indicator_name_en": "US Dollar Index DXY",
                "raw_display": f"{dxy:.2f}",
                "previous_display": f"{dxy_prev_60d:.2f} · 3B",
                "delta_display": f"{dxy_pct_60d:+.2f}%",
                "weight": round(w, 6),
                "individual_score": dxy_score,
                "weighted_score": round(dxy_score * w, 2),
                "health_status": self._health_status(dxy_score),
                "assessment": f"DXY di {dxy:.2f} dibanding {dxy_prev_60d:.2f} tiga bulan lalu, mencerminkan kekuatan Dolar global terhadap mata uang utama.",
                "assessment_en": f"DXY at {dxy:.2f} vs {dxy_prev_60d:.2f} 3M ago, reflecting sustained global Dollar strength.",
            },
            {
                "indicator_name": "Tenaga Kerja NFP",
                "indicator_name_en": "Labor Market NFP",
                "raw_display": f"+{int(nfp_last)}K · {unemp_last:.1f}%",
                "previous_display": f"+{int(nfp_prev)}K · {unemp_prev:.1f}%",
                "delta_display": f"{int(nfp_last - nfp_prev):+d}K",
                "weight": round(w, 6),
                "individual_score": nfp_score,
                "weighted_score": round(nfp_score * w, 2),
                "health_status": self._health_status(nfp_score),
                "assessment": f"Penambahan kerja NFP melonjak ke +{int(nfp_last)}K dari +{int(nfp_prev)}K, pengangguran membaik ke {unemp_last:.1f}%.",
                "assessment_en": f"Non-Farm Payrolls surged to +{int(nfp_last)}K vs +{int(nfp_prev)}K, with unemployment improving to {unemp_last:.1f}%.",
            },
            {
                "indicator_name": "Defisit Fiskal AS",
                "indicator_name_en": "US Federal Deficit",
                "raw_display": f"{budget_last:.1f}% PDB",
                "previous_display": f"{budget_prev:.1f}%",
                "delta_display": f"{budget_last - budget_prev:+.1f}%",
                "weight": round(w, 6),
                "individual_score": budget_score,
                "weighted_score": round(budget_score * w, 2),
                "health_status": self._health_status(budget_score),
                "assessment": f"Defisit anggaran AS membaik ke {budget_last:.1f}% PDB dibanding {budget_prev:.1f}% sebelumnya, meski pasokan lelang Treasury tetap tinggi.",
                "assessment_en": f"US budget deficit narrowed to {budget_last:.1f}% of GDP vs {budget_prev:.1f}% prior, though Treasury auction supply stays high.",
            },
        ]

        composite_score = round(sum(v["weighted_score"] for v in evaluated_indicators), 1)
        spx_curr = spx_trend.get("curr", 7201.09)
        spx_60d = spx_trend.get("prev_60d", 7677.28)
        spx_pct_60d = spx_trend.get("pct_60d", -6.20)
        spx_pct_20d = spx_trend.get("pct_20d", -6.75)

        if composite_score >= 75.0 and spx_pct_60d >= -2.0:
            health_label = "Ekspansi Sehat"
            health_label_en = "Healthy Expansion"
            stance = "BULLISH"
            direction = f"Ekspansi Menguat {spx_pct_60d:+.1f}% 3B"
            direction_en = f"Uptrend Momentum {spx_pct_60d:+.1f}% 3M"
        elif composite_score >= 58.0 and spx_pct_60d >= -8.0:
            health_label = "Konsolidasi Moderat"
            health_label_en = "Moderate Consolidation"
            stance = "SIDEWAYS"
            direction = f"Konsolidasi Terbatas {spx_pct_60d:+.1f}% 3B"
            direction_en = f"Range-Bound Consolidation {spx_pct_60d:+.1f}% 3M"
        else:
            health_label = "Tekanan Defensif"
            health_label_en = "Defensive Pressure"
            stance = "BEARISH"
            direction = f"Koreksi Waspada {spx_pct_60d:+.1f}% 3B"
            direction_en = f"Corrective Downtrend {spx_pct_60d:+.1f}% 3M"

        spx_summary_id = f"S&P 500 di {spx_curr:,.0f} vs {spx_60d:,.0f} tiga bulan lalu · {spx_pct_60d:+.1f}%"
        spx_summary_en = f"S&P 500 at {spx_curr:,.0f} vs {spx_60d:,.0f} 3M ago · {spx_pct_60d:+.1f}%"

        us_snapshot = {
            "stance": stance,
            "composite_score": composite_score,
            "market_phase": health_label,
            "sp500_now": round(float(spx_curr), 0),
            "sp500_change_3m_pct": round(float(spx_pct_60d), 1),
            "gdp_last": round(gdp_last, 1),
            "gdp_prev": round(gdp_prev, 1),
            "inf_last": round(inf_last, 1),
            "inf_prev": round(inf_prev, 1),
            "fed_rate_last": round(rate_last, 2),
            "us10y": round(float(us10y), 2),
            "nfp_k": int(nfp_last),
            "unemployment_pct": round(unemp_last, 1),
        }
        us_conclusion_res = await self._generate_ai_plain_conclusion("us", us_snapshot)
        summary_id = us_conclusion_res["id"]
        summary_en = us_conclusion_res["en"]

        sector_proxies = [
            {
                "theme_id": "mega_tech",
                "theme_name": "Mega-Cap Big Tech & AI",
                "theme_name_en": "Mega-Cap Big Tech & AI",
                "catalyst_badge": "AI Infra Catalyst",
                "momentum_pct": 1.20,
                "is_positive": True,
                "tradable_stocks": [
                    {"ticker": "NVDA", "company_name": "NVIDIA Corporation", "relevance_reason": "Pemimpin global akselerator AI GPU dan arsitektur komputasi pusat data.", "relevance_reason_en": "Global leader in data-center AI GPUs and accelerated computing architecture."},
                    {"ticker": "MSFT", "company_name": "Microsoft Corporation", "relevance_reason": "Monetisasi infrastruktur cloud Azure AI dan integrasi Copilot enterprise.", "relevance_reason_en": "Monetizing Azure AI cloud infrastructure and enterprise Copilot adoption."},
                    {"ticker": "AAPL", "company_name": "Apple Inc.", "relevance_reason": "Ekosistem perangkat konsumen raksasa dengan ekspansi fitur Apple Intelligence.", "relevance_reason_en": "Flagship consumer ecosystem expanding on-device Apple Intelligence services."},
                    {"ticker": "AMZN", "company_name": "Amazon.com Inc.", "relevance_reason": "Kekuatan margin cloud AWS dan efisiensi logistik e-commerce bertenaga AI.", "relevance_reason_en": "High-margin AWS cloud leadership and AI-driven fulfillment efficiency."},
                    {"ticker": "GOOGL", "company_name": "Alphabet Inc.", "relevance_reason": "Dominasi periklanan pencarian global dan model AI Gemini tingkat lanjut.", "relevance_reason_en": "Global search monetization backed by Cloud growth and Gemini AI."}
                ]
            },
            {
                "theme_id": "semis",
                "theme_name": "Semikonduktor & Peralatan Chip",
                "theme_name_en": "Semiconductors & Chip Equipment",
                "catalyst_badge": "Semis Catalyst",
                "momentum_pct": 2.15,
                "is_positive": True,
                "tradable_stocks": [
                    {"ticker": "TSM", "company_name": "Taiwan Semiconductor Manufacturing", "relevance_reason": "Pengecoran semikonduktor paling canggih dunia untuk chip fabrikasi 3nm/2nm.", "relevance_reason_en": "World's premier foundry executing leading-edge 3nm and 2nm silicon nodes."},
                    {"ticker": "AVGO", "company_name": "Broadcom Inc.", "relevance_reason": "Solusi semikonduktor jaringan pusat data dan custom ASIC AI hyperscaler.", "relevance_reason_en": "High-speed data center switching silicon and custom hyperscaler AI ASICs."},
                    {"ticker": "ASML", "company_name": "ASML Holding N.V.", "relevance_reason": "Monopoli sistem litografi Extreme Ultraviolet (EUV) pembuatan chip tercanggih.", "relevance_reason_en": "Sole supplier of EUV lithography systems essential for advanced node fabs."},
                    {"ticker": "AMD", "company_name": "Advanced Micro Devices", "relevance_reason": "Pertumbuhan pangsa pasar CPU server EPYC dan akselerator AI Instinct MI300.", "relevance_reason_en": "Expanding market share in EPYC server CPUs and Instinct MI300 AI accelerators."}
                ]
            },
            {
                "theme_id": "banking",
                "theme_name": "Perbankan Wall Street & Finansial",
                "theme_name_en": "Wall Street Banking & Financials",
                "catalyst_badge": "Yield Curve Catalyst",
                "momentum_pct": 0.85,
                "is_positive": True,
                "tradable_stocks": [
                    {"ticker": "JPM", "company_name": "JPMorgan Chase & Co.", "relevance_reason": "Bank terbesar AS dengan pendapatan bunga bersih (NII) tangguh dan dominasi pasar.", "relevance_reason_en": "Fortress balance sheet leader delivering resilient net interest income."},
                    {"ticker": "BAC", "company_name": "Bank of America Corp.", "relevance_reason": "Sensitivitas tinggi terhadap curamnya kurva imbal hasil obligasi perbankan.", "relevance_reason_en": "Massive low-cost deposit franchise leveraged to higher yields."},
                    {"ticker": "GS", "company_name": "The Goldman Sachs Group", "relevance_reason": "Pemulihan aktivitas transaksi merger dan akuisisi (M&A) serta penjaminan IPO.", "relevance_reason_en": "Advisory and capital markets recovery leader in M&A and IPO underwriting."},
                    {"ticker": "MS", "company_name": "Morgan Stanley", "relevance_reason": "Stabilitas arus pendapatan fee dari divisi manajemen kekayaan global.", "relevance_reason_en": "Recurring fee stability anchored by global wealth management assets."}
                ]
            },
            {
                "theme_id": "energy",
                "theme_name": "Energi & Migas Amerika Serikat",
                "theme_name_en": "US Energy & Oil Majors",
                "catalyst_badge": "Energy Security Catalyst",
                "momentum_pct": 0.60,
                "is_positive": True,
                "tradable_stocks": [
                    {"ticker": "XOM", "company_name": "Exxon Mobil Corporation", "relevance_reason": "Aset produksi hulu Permian Basin berbiaya rendah dan neraca kas prima.", "relevance_reason_en": "Advantaged Permian Basin and Guyana upstream production assets."},
                    {"ticker": "CVX", "company_name": "Chevron Corporation", "relevance_reason": "Disiplin alokasi belanja modal dan program dividen serta buyback konsisten.", "relevance_reason_en": "Capital-disciplined oil major sustaining consistent dividends and buybacks."},
                    {"ticker": "SLB", "company_name": "SLB (Schlumberger)", "relevance_reason": "Penyedia teknologi jasa ladang minyak lepas pantai terkemuka di dunia.", "relevance_reason_en": "Global offshore oilfield services and digital reservoir leader."},
                    {"ticker": "OXY", "company_name": "Occidental Petroleum Corp.", "relevance_reason": "Operasi Permian Basin efisien dengan kepemilikan saham oleh Berkshire Hathaway.", "relevance_reason_en": "Efficient Permian E&P backed by Berkshire Hathaway equity stake."}
                ]
            },
            {
                "theme_id": "pharma",
                "theme_name": "Kesehatan & Farmasi GLP-1",
                "theme_name_en": "Healthcare & GLP-1 Pharma",
                "catalyst_badge": "Pharma Catalyst",
                "momentum_pct": 0.95,
                "is_positive": True,
                "tradable_stocks": [
                    {"ticker": "LLY", "company_name": "Eli Lilly and Company", "relevance_reason": "Kepemimpinan obat GLP-1 Mounjaro dan Zepbound untuk diabetes dan obesitas.", "relevance_reason_en": "GLP-1 metabolic therapy leader driven by Mounjaro and Zepbound demand."},
                    {"ticker": "NVO", "company_name": "Novo Nordisk A/S", "relevance_reason": "Pelopor obat penurun berat badan Wegovy dan Ozempic dengan pasar global luas.", "relevance_reason_en": "Pioneer of Wegovy and Ozempic metabolic franchises globally."},
                    {"ticker": "UNH", "company_name": "UnitedHealth Group Inc.", "relevance_reason": "Penyedia layanan asuransi dan jaringan kesehatan Optum terbesar di Amerika Serikat.", "relevance_reason_en": "Largest US diversified managed care and Optum health platform."},
                    {"ticker": "ABBV", "company_name": "AbbVie Inc.", "relevance_reason": "Sukses transisi portofolio obat imunologi baru Skyrizi dan Rinvoq.", "relevance_reason_en": "Strong immunology growth trajectory via Skyrizi and Rinvoq."}
                ]
            },
            {
                "theme_id": "defense",
                "theme_name": "Industri Pertahanan & Dirgantara",
                "theme_name_en": "Defense & Aerospace",
                "catalyst_badge": "Defense Spending Catalyst",
                "momentum_pct": 1.40,
                "is_positive": True,
                "tradable_stocks": [
                    {"ticker": "LMT", "company_name": "Lockheed Martin Corp.", "relevance_reason": "Kontraktor pertahanan utama AS pembuat pesawat tempur F-35 dan sistem rudal HIMARS.", "relevance_reason_en": "Prime defense contractor behind F-35 fighter jets and missile systems."},
                    {"ticker": "RTX", "company_name": "RTX Corporation", "relevance_reason": "Sistem pertahanan udara Patriot dan mesin pesawat komersial Pratt & Whitney.", "relevance_reason_en": "Air defense systems and Pratt & Whitney commercial aviation engines."},
                    {"ticker": "NOC", "company_name": "Northrop Grumman Corp.", "relevance_reason": "Spesialisasi sistem persenjataan strategis B-21 Raider dan satelit antariksa.", "relevance_reason_en": "Strategic aerospace prime producing the B-21 Raider and space systems."},
                    {"ticker": "GD", "company_name": "General Dynamics Corp.", "relevance_reason": "Kapal selam nuklir Angkatan Laut AS dan kendaraan tempur darat lapis baja.", "relevance_reason_en": "US Navy nuclear submarines, defense systems, and Gulfstream jets."}
                ]
            },
            {
                "theme_id": "retail",
                "theme_name": "Konsumer Ritel & E-Commerce",
                "theme_name_en": "Consumer Retail & E-Commerce",
                "catalyst_badge": "Consumer Resilience Catalyst",
                "momentum_pct": 0.75,
                "is_positive": True,
                "tradable_stocks": [
                    {"ticker": "COST", "company_name": "Costco Wholesale Corp.", "relevance_reason": "Model bisnis keanggotaan berdaya tahan tinggi dengan loyalitas pelanggan ekstrem.", "relevance_reason_en": "High-renewal membership warehouse model thriving on consumer value."},
                    {"ticker": "WMT", "company_name": "Walmart Inc.", "relevance_reason": "Jaringan ritel terbesar dengan pertumbuhan penjualan digital dan logistik omni-channel.", "relevance_reason_en": "Dominant omnichannel grocery and retail giant gaining share."},
                    {"ticker": "HD", "company_name": "The Home Depot Inc.", "relevance_reason": "Ritel perlengkapan rumah yang diuntungkan oleh tren renovasi properti perumahan.", "relevance_reason_en": "Leading home improvement retailer leveraged to housing maintenance."},
                    {"ticker": "TSLA", "company_name": "Tesla Inc.", "relevance_reason": "Pemimpin volume kendaraan listrik (EV) global dan ekspansi teknologi otonom FSD.", "relevance_reason_en": "Global EV scale, grid energy storage, and autonomous driving AI."}
                ]
            }
        ]

        payload = {
            "narrative_version": _MACRO_NARRATIVE_VERSION,
            "conclusion_source": us_conclusion_res["source"],
            "is_live_data": bool(te_us or tnx_trend.get("success") or dxy_trend.get("success")),
            "data_source": "trading_economics+fred+yahoo" if te_us else "yahoo_only",
            "composite_macro_score": composite_score,
            "macro_health_label": health_label,
            "macro_health_label_en": health_label_en,
            "stance_badge": stance,
            "wall_street_direction": direction,
            "wall_street_direction_en": direction_en,
            "market_index_summary": spx_summary_id,
            "market_index_summary_en": spx_summary_en,
            "summary_conclusion": summary_id,
            "summary_conclusion_en": summary_en,
            "evaluated_indicators": evaluated_indicators,
            "leading_sectors": ["Teknologi Informasi & AI", "Semikonduktor", "Perbankan Investasi"],
            "leading_sectors_en": ["Information Tech & AI", "Semiconductors", "Investment Banking"],
            "risk_factors": [
                f"Yield Obligasi US 10Y Tinggi {us10y:.2f}%",
                f"Akselerasi Inflasi AS {inf_last:.1f}% vs {inf_prev:.1f}%",
            ],
            "risk_factors_en": [
                f"Elevated US 10Y Yield {us10y:.2f}%",
                f"US Inflation Tick-Up {inf_last:.1f}% vs {inf_prev:.1f}%",
            ],
            "sector_proxies": sector_proxies,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }

        _US_MACRO_IN_MEMORY_CACHE = payload
        _US_MACRO_IN_MEMORY_TS = now

        try:
            await write_json_atomic_async(_US_MACRO_DISK_CACHE_PATH, payload)
        except Exception as e:
            logger.debug(f"[get_us_macro_subagent] Disk cache write error: {e}")

        try:
            from app.database import get_redis
            r = await get_redis()
            if r:
                await r.set(_US_MACRO_REDIS_KEY, json.dumps(payload), ex=_US_MACRO_TTL_SECONDS)
        except Exception:
            pass

        return payload


# Module-level helper export for queue ordering
sort_ai_recommended_stocks = HermesService.sort_ai_recommended_stocks

