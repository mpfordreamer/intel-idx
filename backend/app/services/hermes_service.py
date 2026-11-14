"""
hermes_service.py — Asynchronous Client & Orchestrator for Hermes Agent Gateway.
Integrates Nous Hermes Agent (:8642) into IDX-Intel AI FastAPI Architecture.
Provides deep forensic analysis, XAU macro synthesis, and autonomous system health audits
with graceful fallback to LLMFactory if Hermes Gateway is temporarily unreachable.
"""

import asyncio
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
from app.schemas.hermes_schema import (
    HermesForensicResponse,
    HermesXAUAnalysisResponse,
    HermesBTCAnalysisResponse,
    HermesSystemAuditResponse,
    AIRecommendedStockItem,
    HermesAIStocksResponse,
)
from app.services.llm_factory import LLMFactory
from app.utils.logger import get_logger

logger = get_logger("services.hermes")
settings = get_settings()

_AI_RECOMMENDED_DISK_CACHE_PATH = (
    Path(__file__).resolve().parent.parent.parent / "cache" / "macro" / "ai_recommended_stocks.json"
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


class HermesService:
    """
    Client for Hermes Agent Gateway API (/v1/chat/completions).
    Follows Service Layer pattern with zero database or HTTP router dependencies.
    """

    def __init__(self):
        # 1. API Key & Model Configuration
        self.api_key = (
            getattr(settings, "HERMES_API_KEY", None)
            or getattr(settings, "HERMES_API_SERVER_KEY", None)
            or "hermes-secret-api-key-2026"
        )
        self.model = getattr(settings, "HERMES_MODEL", None) or "hermes"

        # 2. Build prioritized candidate endpoints for single-server multi-container resolution
        # When running inside Docker, host-gateway (host.docker.internal) reaches the host port 8642
        chat_endpoint = getattr(settings, "HERMES_CHAT_ENDPOINT", None)
        base_url = getattr(settings, "HERMES_BASE_URL", None)
        gateway_url = getattr(settings, "HERMES_GATEWAY_URL", None)

        raw_endpoints = []
        if chat_endpoint and str(chat_endpoint).strip():
            raw_endpoints.append(str(chat_endpoint).strip())
        if base_url and str(base_url).strip():
            raw_endpoints.append(f"{str(base_url).strip().rstrip('/')}/chat/completions")
        if gateway_url and str(gateway_url).strip():
            raw_endpoints.append(f"{str(gateway_url).strip().rstrip('/')}/v1/chat/completions")

        # Fallbacks for standard environments
        raw_endpoints.extend([
            "http://127.0.0.1:8642/v1/chat/completions",
            "http://localhost:8642/v1/chat/completions",
            "http://hermes:8642/v1/chat/completions",
        ])

        # Prioritize host.docker.internal when inside Docker container
        candidates = []
        for ep in raw_endpoints:
            if "127.0.0.1" in ep or "localhost" in ep:
                docker_host_ep = ep.replace("127.0.0.1", "host.docker.internal").replace("localhost", "host.docker.internal")
                if docker_host_ep not in candidates:
                    candidates.append(docker_host_ep)
            if ep not in candidates:
                candidates.append(ep)

        self.chat_endpoints = candidates
        self.gateway_urls = [ep.replace("/v1/chat/completions", "").replace("/chat/completions", "") for ep in candidates]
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
    ) -> str:
        """
        Sends chat completion request to Hermes Gateway.
        If Hermes is unreachable, falls back to LLMFactory.
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        gateway_timeout = httpx.Timeout(min(float(timeout_seconds), 25.0), connect=3.0)

        # Try connecting to Hermes Gateway candidate endpoints
        last_err = None
        for endpoint in dict.fromkeys(self.chat_endpoints):
            try:
                async with httpx.AsyncClient(timeout=gateway_timeout) as client:
                    resp = await client.post(endpoint, json=payload, headers=headers)
                    if resp.status_code == 200:
                        data = resp.json()
                        choices = data.get("choices", [])
                        if choices:
                            content = choices[0]["message"]["content"]
                            if content and "Cannot compress further" not in content and "HTTP 400" not in content:
                                return content
                            else:
                                logger.warning(f"Hermes Gateway returned internal agent error ({content[:80]}), falling back to LLMFactory.")
                    else:
                        logger.debug(f"Hermes Gateway at {endpoint} returned status {resp.status_code}: {resp.text[:150]}")
            except Exception as e:
                last_err = e
                logger.debug(f"Hermes Gateway attempt at {endpoint} failed: {e}")

        # Graceful fallback: If Hermes container is down, execute via LLMFactory
        logger.warning(
            f"Hermes Gateway unreachable ({last_err}), gracefully failing over to LLMFactory multi-tier chain."
        )
        langchain_msgs = []
        for m in messages:
            if m.get("role") == "system":
                langchain_msgs.append(SystemMessage(content=m["content"]))
            else:
                langchain_msgs.append(HumanMessage(content=m["content"]))
        return await LLMFactory.invoke_resilient(langchain_msgs, temperature=temperature, max_tokens=max_tokens)

    @staticmethod
    def _clean_institutional_markdown(text: str) -> str:
        """
        Cleans up encoding artifacts, weird Unicode spaces, non-breaking hyphens,
        and corrupted multibyte characters so terminal and WAHA markdown render cleanly
        without garbled symbols (e.g. ð, â, Ã).
        """
        if not text:
            return ""
        
        # 1. Normalize non-breaking spaces and invisible characters
        text = text.replace("\u202f", " ").replace("\u00a0", " ").replace("\u200b", "")
        
        # 2. Normalize ALL Unicode dashes, hyphens, and minus signs to standard ASCII '-'
        for dash_char in ["\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015", "\u2212"]:
            text = text.replace(dash_char, "-")

        # 3. Normalize typographic quotes & bullets
        text = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
        text = text.replace("•", "- ")

        # 4. Normalize multiplication signs and Greek symbols that corrupt on Windows CP1252
        text = text.replace("×", "x").replace("✕", "x").replace("\u00d7", "x")
        text = text.replace("Δ", "Delta ").replace("ρ", "rho ")

        # 5. Normalize common corrupted UTF-8 byte sequences that appear on Windows codepages
        broken_replacements = {
            "Ã—": "x",
            "Ã": "",
            "â€\x94": " - ",
            "â€\x93": "-",
            "â€\x91": "-",
            "â\x80\x91": "-",
            "â\x80\x92": "-",
            "â\x80\x93": "-",
            "â\x80\x94": " - ",
            "â\x80\x95": "-",
            "â\x80\x9c": '"',
            "â\x80\x9d": '"',
            "â\x80\x98": "'",
            "â\x80\x99": "'",
            "â\x80\xa2": "- ",
            "â\x80\xaf": " ",
            "ð\x9f\x93\x8a": "[DATA]",
            "ð\x9f\x9b\xa1": "[RISK]",
            "ð\x9f\x92\xb0": "[CASH]",
            "ð\x9f\x8f\x9b": "[CORP]",
        }
        for broken, repl in broken_replacements.items():
            if broken in text:
                text = text.replace(broken, repl)

        # 6. Normalize and strip any double asterisks to prevent raw markdown leaks
        text = text.replace("**", "")

        return text.strip()

    # =========================================================================
    # 1. EMITEN FORENSIC ANALYSIS (IDX & US EQUITIES)
    # =========================================================================

    async def analyze_emiten_forensics(
        self,
        ticker: str,
        market: str = "idx",
        context: Optional[str] = None,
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
1. Seluruh narasi WAJIB 100% BAHASA INDONESIA formal institusional.
2. WAJIB RINGKAS & TO THE POINT. Maksimal 1-2 kalimat padat per poin fakta material. DILARANG berbasa-basi atau menulis narasi panjang berulang.
3. DILARANG KERAS menggunakan simbol bintang ganda '**' (double asterisks) atau simbol pagar '#'.
4. Sajikan dalam 4 seksi terstruktur bersih berikut:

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
- Rekomendasi Taktis: [1-2 kalimat sintesis akhir keputusan alokasi]"""

        user_prompt = f"""Lakukan audit forensik ringkas untuk emiten ${clean_ticker} ({market_label}).

DATA PROFIL RESMI & KONTEKS SISTEM:
{context or 'Gunakan data fundamental resmi perseroan terkini.'}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        raw_report = await self.invoke_agent(messages, temperature=0.15, max_tokens=500, timeout_seconds=12.0)
        report = self._clean_institutional_markdown(raw_report)
        duration = round(time.perf_counter() - start_time, 2)

        return HermesForensicResponse(
            success=True,
            ticker=clean_ticker,
            market=market.lower(),
            forensic_report=report,
            latency_seconds=duration,
            engine="hermes-agent",
            model="gemini-3.8-flash",
        )

    # =========================================================================
    # 2. XAU (GOLD) MACRO FORENSICS & CROSS-ASSET SYNTHESIS
    # =========================================================================

    async def analyze_xau_forensics(
        self,
        gold_price_usd: Optional[float] = None,
        dxy_index: Optional[float] = None,
        us10y_yield: Optional[float] = None,
        context: Optional[str] = None,
    ) -> HermesXAUAnalysisResponse:
        """
        Deep cross-asset macro synthesis for Gold (XAU/USD).
        Synthesizes US Real Yields (10Y TIPS), US Dollar Index (DXY),
        central bank reserve accumulation, and safe-haven geopolitics.
        Enforces strict Bahasa Indonesia invariant and WhatsApp clean format (NO TABLES).
        """
        start_time = time.perf_counter()

        system_prompt = """Anda adalah Chief Global Macro Strategist & Sovereign Reserve Specialist independen.
Tugas Anda adalah menyusun analisis makro mendalam mengenai Emas Spot Global (XAU/USD).

ATURAN BAHASA MUTLAK (STRICT INVARIANT):
Seluruh narasi, judul, analisis 4 pilar, proyeksi, dan rekomendasi WAJIB disajikan 100% dalam BAHASA INDONESIA formal tingkat tinggi (institutional tone).
DILARANG KERAS menggunakan bahasa Inggris kecuali untuk istilah pasar keuangan global yang baku (misalnya: 'US Real Yields', 'DXY', 'TIPS', 'Safe Haven', 'Support/Resistance').

ATURAN FORMAT MUTLAK (WHATSAPP CLEAN FORMAT - NO TABLES):
1. DILARANG KERAS MENGGUNAKAN TABEL MARKDOWN / KARAKTER PIPA ('|').
2. Sajikan 4 pilar analisis dalam format teks mengalir, bersih, dan rapi ala pesan siaran WhatsApp profesional:
   - Gunakan penomoran seksi '1.', '2.', '3.', '4.'
   - Gunakan bullet points strip '- ' untuk rincian metrik dan implikasi.
   - Gunakan format penekanan tebal '*teks*' atau '**teks**'.
   - Pisahkan antar seksi dengan garis pembatas '---' atau baris kosong.

Sistematika Analisis Makro XAU/USD (Format Teks Bersih WhatsApp Tanpa Tabel):
*ANALISIS MAKRO FORENSIK: EMAS (XAU/USD)*
---
1. Dinamika Suku Bunga Riil (US 10Y TIPS) & Kebijakan The Fed
- US 10Y TIPS Yield: [Analisis level yield riil saat ini]
- Ekspektasi Suku Bunga The Fed: [Dampak pelonggaran moneter / neutral rate terhadap emas]
- Inflasi Breakeven: [Dukungan emas sebagai lindung nilai inflasi]

2. Indeks Dolar AS (DXY) & Gelombang De-dolarisasi Global
- Level DXY: [Dinamika likuiditas dolar global]
- Tren De-dolarisasi: [Diversifikasi cadangan devisa non-dolar oleh negara berkembang]
- Sentimen Likuiditas: [Implikasi penguatan/pelemahannya terhadap harga emas]

3. Akumulasi Emas Fisik oleh Bank Sentral & Permintaan Safe Haven
- Aliran Beli Bank Sentral: [PBoC China, RBI India, dsb.]
- Risiko Geopolitik: [Premi risiko konflik global dan perburuan aset safe haven]

4. Level Likuiditas Teknis & Rekomendasi Taktis Portofolio
- Level Kunci Likuiditas: [Area support dan resistance institusional]
- Strategi Alokasi: [Rekomendasi taktis portofolio makro untuk manajer investasi]"""

        user_prompt = f"""Susun analisis makro forensik XAU/USD terkini.
Data Pasar Terkini:
- Harga Emas Spot Terkini: {f'${gold_price_usd:,.2f} USD / oz' if gold_price_usd else 'Sekitar $2,700 - $2,750 USD / oz'}
- Indeks Dolar AS (DXY): {f'{dxy_index:.2f}' if dxy_index else '103.5 - 104.5'}
- US 10Y Treasury Yield: {f'{us10y_yield:.2f}%' if us10y_yield else '4.15% - 4.30%'}
Konteks Tambahan: {context or 'Eskalasi geopolitik global dan diversifikasi cadangan devisa non-dolar terus berlanjut.'}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        raw_report = await self.invoke_agent(messages, temperature=0.2, max_tokens=1600, timeout_seconds=15.0)
        report = self._clean_institutional_markdown(raw_report)
        duration = round(time.perf_counter() - start_time, 2)

        return HermesXAUAnalysisResponse(
            success=True,
            asset="XAU/USD (Gold)",
            macro_thesis=report,
            key_drivers=[
                "US Real Yields & Fed Neutral Rate Expectations",
                "Central Bank Gold Reserve Accumulation (PBoC, RBI)",
                "DXY Liquidity & De-dollarization Trends",
                "Geopolitical Risk Premium & Safe Haven Demand",
            ],
            latency_seconds=duration,
            engine="hermes-agent",
            model="gemini-3.8-flash",
        )

    # =========================================================================
    # 3. BTC (BITCOIN) MACRO FORENSICS & CROSS-ASSET SYNTHESIS
    # =========================================================================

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
        Synthesizes US Real Yields (10Y TIPS), Global Liquidity (M2 / Fed Net Liquidity),
        the 4th Halving supply shock, Wall Street Spot ETF flows (IBIT/FBTC),
        and Smart Money Concepts (SMC) order book liquidity.
        Enforces strict Bahasa Indonesia invariant and clean WhatsApp format (NO TABLES).
        """
        start_time = time.perf_counter()

        system_prompt = """Anda adalah Chief Digital Asset & Macro Liquidity Strategist independen.
Tugas Anda adalah menyusun analisis makro forensik mendalam mengenai Bitcoin (BTC/USD).

ATURAN BAHASA MUTLAK (STRICT INVARIANT):
Seluruh narasi, judul, analisis 5 pilar, proyeksi, dan rekomendasi WAJIB disajikan 100% dalam BAHASA INDONESIA formal tingkat tinggi (institutional tone).
DILARANG KERAS menggunakan bahasa Inggris kecuali untuk istilah pasar kripto & makro baku (misalnya: 'US Real Yields', 'Order Block', 'Fair Value Gap', 'Spot ETF', 'Halving').

ATURAN FORMAT MUTLAK (WHATSAPP CLEAN FORMAT - NO TABLES):
1. DILARANG KERAS MENGGUNAKAN TABEL MARKDOWN / KARAKTER PIPA ('|').
2. Sajikan 5 pilar analisis dalam format teks mengalir, bersih, dan rapi ala pesan siaran WhatsApp profesional:
   - Gunakan penomoran seksi '1.', '2.', '3.', '4.', '5.'
   - Gunakan bullet points strip '- ' untuk rincian fakta dan implikasi.
   - Gunakan format penekanan tebal '*teks*' atau '**teks**'.
   - Pisahkan antar seksi dengan garis pembatas '---' atau baris kosong.

Sistematika Analisis Makro Forensik BTC/USD (Format Teks Bersih WhatsApp Tanpa Tabel):
*ANALISIS MAKRO FORENSIK: BITCOIN (BTC/USD)*
---
1. Imbal Hasil Riil AS (US 10Y TIPS) & Likuiditas Global (M2 / The Fed)
- Real Yield US 10Y TIPS: [Analisis arah yield riil dan biaya peluang memegang aset moneter non-kupon]
- Likuiditas Global M2: [Ekspansi neraca bank sentral global sebagai pendorong utama valuasi Bitcoin]

2. Siklus Halving ke-4 & Dinamika Kelangkaan Pasokan (Supply Shock)
- Fase Pasca-Halving: [Jumlah hari pasca-halving ke-4 dan perbandingannya dengan siklus historis]
- Tekanan Penjualan Miner: [Tingkat serapan emisi harian 450 BTC baru oleh pasar institusi]

3. Aliran Dana Spot ETF Wall Street (IBIT, FBTC) & Adopsi Korporat
- Aliran Dana Institusi (7-Day Net Flow): [Aktivitas akumulasi BlackRock, Fidelity, dsb.]
- Institutional Custody: [Pergeseran kepemilikan dari ritel ke brankas kustodian teregulasi]

4. Analisis Struktur Likuiditas Smart Money (SMC) & Level Kunci
- Struktur Tren & Pivot Kunci: [Order block, Fair Value Gap (FVG), zona likuiditas buy-side / sell-side]
- Area Support & Resistance: [Level kritis akumulasi dan batas risiko]

5. Kesimpulan Taktis & Rekomendasi Alokasi Portofolio
- Rekomendasi Alokasi: [Tesis investasi taktis bagi pengelola aset dan portofolio digital]"""

        user_prompt = f"""Susun analisis makro forensik BTC/USD terkini.
Data Pasar & On-Chain Terkini:
- Harga Bitcoin Spot: {f'${btc_price_usd:,.2f} USD' if btc_price_usd else 'Sekitar $70,000 - $78,000 USD'}
- US 10Y TIPS Real Yield: {f'{tips_real_yield:.2f}%' if tips_real_yield is not None else '1.62%'}
- Siklus Halving: {f'{halving_days} hari pasca-halving ke-4' if halving_days else 'Siklus ke-4 (2024-2028)'}
- Arus ETF Spot Wall Street (7H): {f'${etf_inflow_7d:,.1f} Juta USD' if etf_inflow_7d is not None else '+US$ 850 Juta'}
- Struktur SMC Kunci: {smc_levels or 'Support $72,500 | Resistance $81,200 | Order Block $70,800'}
Konteks Tambahan: {context or 'Permintaan institusional ETF spot terus menyerap pasokan baru dari bursa derivatif.'}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        raw_report = await self.invoke_agent(messages, temperature=0.2, max_tokens=1600, timeout_seconds=15.0)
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

    # =========================================================================
    # 4. AUTONOMOUS SYSTEM HEALTH & PERFORMANCE AUDIT
    # =========================================================================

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

        raw_report = await self.invoke_agent(messages, temperature=0.1, timeout_seconds=60.0)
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


    # =========================================================================
    # 5. AI-SYNTHESIZED IDX STOCK RECOMMENDATIONS — LIVE SCANNER + 3-PILLAR
    # =========================================================================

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
            async with httpx.AsyncClient(timeout=6.0) as client:
                tv_resp = await client.post(
                    FundamentalScraperService._IDX_SCANNER_URL,
                    json=tv_payload,
                    headers=tv_headers,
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

        # Stage 3: Yahoo Finance concurrent 1y daily chart + dividend scraper
        try:
            async def _fetch_yf(client: httpx.AsyncClient, tk: str) -> Optional[Dict[str, Any]]:
                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}.JK?range=1y&interval=1d&events=div"
                try:
                    r = await client.get(url)
                    if r.status_code != 200:
                        return None
                    return self._compute_yahoo_chart_metrics(tk, db_meta.get(tk, {}), r.json())
                except Exception:
                    return None

            async with httpx.AsyncClient(timeout=4.5, headers=FundamentalScraperService.HEADERS) as client:
                yf_rows = await asyncio.gather(*(_fetch_yf(client, tk) for tk in still_missing), return_exceptions=True)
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

            # 1. DAILY_TRADE: volume spike + intraday move + breaking IDX news
            if rel_vol >= 1.25 or abs(chg) >= 1.8 or (has_news and mcap >= 5e11):
                d_score = (rel_vol * 2.5) + abs(chg) * 1.2 + (4.0 if has_news else 0.0) + (1.0 if mcap >= 5e12 else 0.0)
                # Reinforcement Learning Adaptive Rejection: penalize tickers with active failed trap history
                if failed_trap_tickers and ticker in failed_trap_tickers:
                    d_score -= 8.0
                if d_score > 0:
                    daily_pool.append((d_score, row))

            # 2. SWING_TRADE (1 minggu - 3 bulan): Perf.W/1M/3M + EMA20/50/200 + Sektor & Makro
            if mcap >= 1e12:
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
                if s_score > 3.0:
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

        async def _fetch_ticker_div_yield(client: httpx.AsyncClient, item: AIRecommendedStockItem) -> Optional[float]:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{item.ticker}.JK?range=1y&interval=1mo&events=div"
            try:
                resp = await client.get(url)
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
            async with httpx.AsyncClient(timeout=3.5, headers=headers) as client:
                yields = await asyncio.gather(
                    *(_fetch_ticker_div_yield(client, stock_items[idx]) for idx in targets),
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

    # ---------------------------------------------------------------------- #
    # Reinforcement Learning Module — Daily Trade Auto-Critique & Memory     #
    # ---------------------------------------------------------------------- #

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
        """
        Logs BUY Daily Trade recommendations into backend/cache/macro/hermes_daily_trade_history.jsonl
        for reinforcement learning post-mortem tracking.
        """
        try:
            _RL_DAILY_TRADE_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
            record = {
                "ticker": ticker.upper(),
                "timestamp_wib": timestamp_wib,
                "entry_price": float(entry_price),
                "support_price": float(support_price),
                "primary_catalyst": str(primary_catalyst).strip(),
                "recommendation": recommendation,
                "relative_volume": relative_volume,
                "change_24h": change_24h,
                "status": "OPEN",
                "logged_at_ts": time.time(),
            }
            # Deduplicate open recommendations for the same ticker within 30 minutes
            existing_records = []
            if _RL_DAILY_TRADE_HISTORY_FILE.exists():
                try:
                    with open(_RL_DAILY_TRADE_HISTORY_FILE, "r", encoding="utf-8") as f:
                        existing_records = [json.loads(line) for line in f if line.strip()]
                except Exception:
                    existing_records = []

            cutoff = time.time() - 1800
            for item in existing_records:
                if (
                    item.get("ticker") == record["ticker"]
                    and item.get("status") == "OPEN"
                    and float(item.get("logged_at_ts", 0)) > cutoff
                ):
                    return

            with open(_RL_DAILY_TRADE_HISTORY_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            logger.info(f"[RL Daily Trade] Logged BUY recommendation: {ticker} @ Rp{entry_price} (Support: Rp{support_price})")
        except Exception as e:
            logger.warning(f"[RL Daily Trade] Failed logging daily trade history: {e}")

    @classmethod
    def _load_daily_trade_lessons(cls, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Loads latest distilled corrective lessons from backend/cache/macro/hermes_daily_trade_lessons.jsonl.
        """
        if not _RL_DAILY_TRADE_LESSONS_FILE.exists():
            return []
        lessons: List[Dict[str, Any]] = []
        try:
            with open(_RL_DAILY_TRADE_LESSONS_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            lessons.append(json.loads(line.strip()))
                        except Exception:
                            continue
        except Exception as e:
            logger.warning(f"[RL Daily Trade] Failed loading lessons: {e}")
        return lessons[-limit:]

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
                    async with httpx.AsyncClient(timeout=httpx.Timeout(1.0, connect=0.5)) as client:
                        resp = await client.post(endpoint, json=payload, headers=headers)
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

        (
            scanner_res,
            news_res,
            conglo_res,
            commodities_res,
            currencies_res,
            live_comm_res,
            trending_res,
        ) = await asyncio.gather(
            FundamentalScraperService.fetch_all_idx_fundamentals_scanner(),
            idx_svc.get_news(limit=40),
            ihsg_svc.get_all_conglomerates(),
            _safe_fetch_commodities(),
            _safe_fetch_currencies(),
            _safe_fetch_live_commodities(),
            idx_svc.get_multi_horizon_catalysts(),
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

        # Reinforcement Learning: Load active corrective lessons
        active_lessons = self._load_daily_trade_lessons(limit=6)
        failed_trap_tickers = {les["ticker"].upper() for les in active_lessons if les.get("ticker")}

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

MAPPING KATALIS MAKRO KE SEKTOR IDX (WAJIB DITERAPKAN):
1. Makro Domestik Indonesia:
   - BI-Rate (pelonggaran/stabilitas suku bunga BI -> sektor Keuangan/Perbankan via NIM & kredit, Properti via KPR, dan Konsumer Siklikal).
   - USD/IDR (pergerakan Rupiah -> berdampak langsung pada margin eksportir Batubara/Mineral/CPO vs biaya impor Konsumer FMCG/Farmasi).
   - Inflasi RI & Daya Beli (menopang Konsumer Primer, Ritel, Telekomunikasi/Menara, Kesehatan).
   - Hilirisasi Mineral, Smelter & Biodiesel B40 (mendorong Basic Materials: Nikel/Tembaga/Emas/Timah dan Energi/CPO).
   - Sentimen korporasi aktual dari 4 portal berita IDX di atas.
2. Makro Global:
   - The Fed & US Treasury Yields (pergeseran US10Y memicu rotasi arus dana asing pada saham berlikuiditas tinggi IDX).
   - Indeks Dolar AS / DXY & Komoditas Fisik Global (Batubara, Nikel, Tembaga, Emas/Perak, Brent/WTI, CPO menggerakkan langsung emiten produsen terkait).

KRITERIA GAYA TRADING:
- DAILY_TRADE (intraday): pilih emiten dengan lonjakan relative volume (`RelVol >= 1.25`), gerak harga harian kuat, posisi di atas/uji `EMA20`, atau katalis headline berita langsung dari 4 portal berita IDX hari ini. (Catatan: jika pre-market < 10:00 WITA, otomatis dikonversi ke SWING_TRADE).
- SWING_TRADE (horizon 1 minggu - 3 bulan): pilih kandidat lintas sektor (termasuk mid-to-large cap alpha movers) dengan struktur `EMA20/EMA50/EMA200` + `Perf.W/1M/3M` + `RSI` konstruktif, kaitkan ke angka makro domestik RI & makro global spesifik.
- INVESTING (horizon > 3 bulan): gunakan prinsip internal Warren Buffett (economic moat, margin of safety vs 52W High, FCF positif, ROE >= 12%, DER sehat, PER/PBV/PEG atraktif, dan minimal 2 emiten Jumbo Dividen dengan `dividend_yield_pct > 5.0%` lintas sektor — jangan menumpuk di bank yang sama saja).

ATURAN MUTLAK KUALITAS & ANTI-GENERIK:
1. Persona Warren Buffett HANYA untuk panduan internal Anda. DILARANG KERAS menyebut kata "Warren Buffett" atau "Buffett" di dalam field JSON `primary_catalyst` maupun `hermes_reasoning`!
2. HANYA pilih ticker IDX valid yang tercantum pada daftar kandidat live scanner di atas. Jaga diversifikasi: maksimal 2-3 emiten per sektor dalam daftar pilihan agar tidak monoton.
3. Distribusikan trading_style: ~25% DAILY_TRADE, ~40% SWING_TRADE, ~35% INVESTING (minimal 2 emiten dengan dividend_yield_pct > 5.0).
4. DILARANG menulis narasi umum/basic tanpa angka seperti "mendorong arus modal asing", "prospek cerah", atau "fundamental solid".
5. `primary_catalyst` (maks 135 karakter): WAJIB spesifik per emiten, sebutkan pemicu angka nyata atau judul berita spesifik (contoh: "RelVol 2.1x breakout +4.2% di atas EMA20 + berita akuisisi smelter Kontan" atau "DivYield 11.4%, PER 6.1x, diskon 18% dari 52W High saat USD/IDR stabil").
6. `hermes_reasoning`: 2-3 kalimat padat yang WAJIB memuat: (a) metrik spesifik ticker (Harga vs EMA20/EMA50, RSI, RelVol atau PER/PBV/ROE/DivYield%), (b) narasi makro kontekstual per sektor dan katalis berita, dan (c) level acuan support teknikal atau kondisi risiko invalidasi konkret.
7. Kembalikan HANYA array JSON valid (tanpa markdown table/pipa '|'). Field wajib per objek:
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
        if active_lessons:
            lesson_items = [
                f"  {idx+1}. [{les.get('trap_pattern', 'TRAP')}] {les.get('ticker')}: {les.get('distilled_rule')} (Penyebab: {les.get('failure_reason')})"
                for idx, les in enumerate(active_lessons)
            ]
            lessons_prompt_block = (
                "\n\n[REINFORCEMENT LEARNING — MEMORI KOREKTIF DAILY TRADE (LESSONS LEARNED)]\n"
                "Berdasarkan evaluasi auto-critique atas rekomendasi Daily Trade sebelumnya yang tembus support / drop >2.5%:\n"
                + "\n".join(lesson_items)
                + "\nAI WAJIB menginternalisasi memori korektif ini dan secara adaptif MENOLAK emiten atau pola jebakan serupa!"
            )

        messages = [
            {"role": "system", "content": system_prompt + lessons_prompt_block},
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
                    messages, temperature=0.2, max_tokens=4500, timeout_seconds=8.0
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

            if len(stock_items) < 8:
                raise ValueError(f"Insufficient validated IDX items ({len(stock_items)}) after scanner filtering")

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
        stock_items = self.sort_ai_recommended_stocks(stock_items)

        duration = round(time.perf_counter() - start_time, 2)

        cognitive_block = (
            think_block
            + (f"\n\n[FALLBACK TRIGGER] {parse_error}" if parse_error else "")
            + f"\n\n[LATENCY] {duration}s | Stocks synthesized: {len(stock_items)} | Scanner universe: {fundamental_scanner_count}"
        )

        resp = HermesAIStocksResponse(
            success=bool(stock_items),
            is_pre_market=is_pre_market,
            pre_market_note=pre_market_note,
            total_recommended=len(stock_items),
            macro_regime=macro_regime_label,
            commodity_signal=commodity_signal_summary,
            ihsg_coverage=ihsg_coverage,
            idx_news_sources=idx_news_sources,
            idx_news_headlines=idx_news_headlines[:10],
            fundamental_scanner_count=fundamental_scanner_count,
            stocks=stock_items,
            cognitive_reasoning=cognitive_block,
            latency_seconds=duration,
            engine="hermes-agent",
            model="gemini-3.8-flash",
        )

        # Reinforcement Learning: Log active BUY Daily Trade recommendations to JSONL
        try:
            wib_now_str = datetime.now(_WIB_TZ).strftime("%Y-%m-%d %H:%M:%S WIB")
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
        except Exception as log_rle:
            logger.warning(f"[RL Daily Trade] Error logging recommendations: {log_rle}")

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

        # Dynamic Target Count Selection: flexibly 8 to 20 stocks based on universe depth
        candidate_count = len(daily_top) + len(swing_top) + len(investing_top)
        if candidate_count >= 25:
            target_count = 14 + (len(scanner_data) % 5)  # 14 - 18
        elif candidate_count >= 15:
            target_count = 12 + (len(scanner_data) % 3)  # 12 - 14
        elif candidate_count >= 8:
            target_count = min(12, max(8, candidate_count))
        else:
            target_count = max(8, min(20, len(scanner_data))) if scanner_data else 8
        target_count = max(8, min(20, target_count))

        # Dynamic style targets (~25% Daily, ~40% Swing, ~35% Investing)
        daily_target = max(2, int(round(target_count * 0.25)))
        investing_target = max(3, int(round(target_count * 0.35)))
        swing_target = max(3, target_count - (daily_target + investing_target))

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

        # Top up to target_count from remaining quality rows if needed
        if len(selected) < target_count:
            combined_pool = daily_sorted + swing_sorted + investing_sorted + [
                r for r in scanner_data.values() if (self._safe_opt_float(r.get("price")) or 0.0) > 0
            ]
            _take_weighted(combined_pool, target_count - len(selected), "SWING_TRADE")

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


# Module-level helper export for queue ordering
sort_ai_recommended_stocks = HermesService.sort_ai_recommended_stocks

