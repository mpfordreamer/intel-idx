"""
hermes_service.py — Asynchronous Client & Orchestrator for Hermes Agent Gateway.
Integrates Nous Hermes Agent (:8642) into IDX-Intel AI FastAPI Architecture.
Provides deep forensic analysis, XAU macro synthesis, and autonomous system health audits
with graceful fallback to LLMFactory if Hermes Gateway is temporarily unreachable.
"""

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import httpx
from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings
from app.schemas.hermes_schema import (
    HermesForensicResponse,
    HermesXAUAnalysisResponse,
    HermesBTCAnalysisResponse,
    HermesSystemAuditResponse,
)
from app.services.llm_factory import LLMFactory
from app.utils.logger import get_logger

logger = get_logger("services.hermes")
settings = get_settings()


class HermesService:
    """
    Client for Hermes Agent Gateway API (/v1/chat/completions).
    Follows Service Layer pattern with zero database or HTTP router dependencies.
    """

    def __init__(self):
        # Auto-detect gateway endpoints based on environment (Docker network vs host)
        configured_url = getattr(settings, "HERMES_GATEWAY_URL", None)
        urls = []
        if configured_url:
            urls.append(configured_url)
        urls.extend([
            "http://hermes:8642",
            "http://hermes-agent:8642",
            "http://localhost:8642",
            "http://127.0.0.1:8642",
        ])
        self.gateway_urls = list(dict.fromkeys(urls))
        self.api_key = getattr(
            settings,
            "HERMES_API_SERVER_KEY",
            "f94d87b491914d13fabbcfe8973fcbd8183268c82e647ef9b5767e7fc5679378",
        )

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
            "model": "gemini-3.8-flash",
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        # Try connecting to Hermes Gateway
        last_err = None
        for base_url in dict.fromkeys(self.gateway_urls):
            endpoint = f"{base_url.rstrip('/')}/v1/chat/completions"
            try:
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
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
        Conducts deep qualitative forensic analysis on an equity (IDX / US).
        Investigates beneficial ownership, conglomerate backing, RUPSLB/SEC filings,
        and capital allocation risks.
        Enforces strict Bahasa Indonesia invariant, ground-truth entity adherence,
        and clean WhatsApp-friendly format (NO TABLES).
        """
        start_time = time.perf_counter()
        clean_ticker = ticker.upper().replace("$", "").strip()
        market_label = "Bursa Efek Indonesia (BEI)" if market.lower() == "idx" else "Wall Street (S&P 500 / NASDAQ)"

        system_prompt = f"""Anda adalah Senior Equity Forensics & Corporate Governance Auditor independen terkemuka.
Tugas Anda adalah melakukan investigasi mendalam terhadap emiten ${clean_ticker} di {market_label}.

ATURAN BAHASA MUTLAK (STRICT INVARIANT):
Seluruh narasi, judul, heading, bullet points, dan kesimpulan WAJIB disajikan 100% dalam BAHASA INDONESIA formal tingkat tinggi (institutional tone).
DILARANG KERAS menggunakan bahasa Inggris untuk kalimat pengantar, analisis, atau kesimpulan, kecuali untuk istilah keuangan baku yang diakui global (misalnya: 'Free Cash Flow', 'Economic Moat', 'Debt-to-Equity Ratio', 'Beneficial Ownership').

ATURAN FORMAT MUTLAK (WHATSAPP CLEAN FORMAT - NO TABLES):
1. DILARANG KERAS MENGGUNAKAN TABEL MARKDOWN / KARAKTER PIPA ('|').
2. Sajikan seluruh informasi dalam format teks mengalir, bersih, dan rapi seperti pesan siaran WhatsApp profesional:
   - Gunakan penomoran seksi '1.', '2.', '3.', '4.'
   - Gunakan bullet points strip '- ' untuk rincian fakta/metrik.
   - Gunakan format penekanan tebal '*teks*' atau '**teks**'.
   - Pisahkan antar seksi dengan garis pembatas '---' atau baris kosong.

ATURAN ENTITAS & ANTI-HALUSINASI MUTLAK:
Jika data profil atau dossier terverifikasi disediakan pada konteks, Anda WAJIB berpegang teguh pada fakta tersebut (nama resmi perseroan, afiliasi konglomerat/grup induk, lini bisnis utama). DILARANG KERAS berasumsi atau mengganti profil perusahaan dengan entitas lain.

Sistematika Analisis Forensik (Format Teks Bersih WhatsApp Tanpa Tabel):
*LAPORAN FORENSIK EMITEN: ${clean_ticker}*
---
1. Struktur Kepemilikan & Pengendali Akhir (Beneficial Ownership)
- Pengendali Utama: [Nama pengendali / kelompok pemegang saham]
- Afiliasi Konglomerasi / Tokoh: [Nama grup konglomerasi jika ada]
- Stabilitas Kendali Saham: [Evaluasi stabilitas kendali PSP]

2. Rekam Jejak Aksi Korporasi & Transaksi Afiliasi
- Aksi Korporasi Terakhir: [Evaluasi rights issue, obligasi, ekspansi, atau M&A]
- Evaluasi Risiko: [Ada tidaknya repo saham, dilusi, atau transaksi berelasi]

3. Integritas Keuangan & Parit Ekonomi (Economic Moat vs Red Flags)
- Parit Ekonomi (Moat): [Keunggulan kompetitif struktural]
- Red Flags / Risiko: [Gearing ratio, utang, atau tata kelola]

4. Kesimpulan Strategis & Rekomendasi Alokasi
- Rekomendasi Taktis: [Sintesis akhir bagi manajer investasi dan publik]"""

        user_prompt = f"""Lakukan audit forensik menyeluruh untuk emiten ${clean_ticker} ({market_label}).

DATA PROFIL RESMI & KONTEKS SISTEM:
{context or 'Tidak ada catatan anomali spesifik. Gunakan data fundamental resmi terkini perseroan.'}"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        raw_report = await self.invoke_agent(messages, temperature=0.2, timeout_seconds=90.0)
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

        raw_report = await self.invoke_agent(messages, temperature=0.2, timeout_seconds=90.0)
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

        raw_report = await self.invoke_agent(messages, temperature=0.2, timeout_seconds=90.0)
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
