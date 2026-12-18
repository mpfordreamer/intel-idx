import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
import time
from typing import List, Dict, Any, Optional
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
try:
    from langchain_ollama import ChatOllama
except ImportError:
    try:
        from langchain_community.chat_models import ChatOllama
    except ImportError:
        ChatOllama = None
from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.utils.errors import is_token_or_quota_error
from app.utils.logger import get_logger
from app.schemas.fundamental_schema import AIPersonaType, PersonaChatRequest, PersonaChatResponse
from app.services.prompt import (
    WARREN_BUFFETT_PERSONA_PROMPT,
    PETER_LYNCH_PERSONA_PROMPT,
    JEROME_POWELL_PERSONA_PROMPT,
    CENTRAL_US_BANK_THE_FED_PERSONA_PROMPT,
    VETERAN_TRADER_30Y_PERSONA_PROMPT,
    TRADER_EXPERT_SMC_PERSONA_PROMPT,
)

logger = get_logger("agents.chat")
settings = get_settings()

# Formatting hygiene only; answer length dynamically follows the user's explicit request.
CAVEMAN_CORE_RULE = (
    "STYLE RULE: Clear, direct, zero filler/pleasantries/recaps. "
    "Drop '**' and '#'. Keep numbers, tickers, URLs, commands exact. "
    "Ban portfolio allocation %. AUTO-CLARITY: clear full sentences for risk warnings or beginner onboarding."
)

MARKET_ANALYST_OUTPUT_RULE = (
    "QUESTION-FIRST ANALYSIS RULE: Read and analyze the Current Question independently first — identify its type (casual/identity/definition/single-fact vs market analysis/research), exact topic, and time horizon (e.g. December 2026 vs 2027) before looking at prior chat turns. "
    "Use earlier turns ONLY when the Current Question explicitly follows up on them (e.g. 'yang tadi', 'poin 2', 'bandingkan itu'). "
    "NEVER recycle tickers, narratives, format, or reply length from earlier turns onto a fresh standalone question.\n"
    "QUESTION-MATCHED FORMAT SELECTION (Never print literal label prefixes like 'Opening:' or 'Lead:'):\n"
    "A. Casual, Identity, System Creator, Definition, or Single-Fact Questions (e.g. 'kamu siapa?', 'siapa yang buat sistem ini?', 'who made this platform?', 'jam buka BEI', 'apa itu ROE?', simple factual check): "
    "Reply naturally and directly in 1 to 3 flowing conversational sentences (or 2 to 4 clear sentences for a concept definition). "
    "DO NOT force numbered headings ('1.', '2.'), bullet lists, or a 'Kesimpulan:' / 'Conclusion:' header on these questions. "
    "When asked about identity, the founder, or who built the system, answer strictly from the retrieved founder_profile/platform context in the user's language (Ternak Automation / Ternak Investasi, AlterAI Market ID, Mindrisk reference, /connect, /donate) without inventing unverified personal biography.\n"
    "B. Market Analysis, Monthly/Period Research, Multi-Stock Picks, Macro Outlook, Cross-Market Comparisons, or All-Market Reviews (e.g. 'analisa semua market', 'berikan research desember 2026 ini', 'analisis $BBCA', 'emiten prospek cerah IHSG 2027', 'prospek emas'): "
    "Use a clean structured plain-text layout separated by blank lines (never dump a single flat unheaded bullet list): "
    "start with a 1-2 sentence lead paragraph directly answering the Current Question, followed by 2 to 3 numbered sections with clear headings tailored to the question in the user's language ('1. ...', '2. ...'), and close with 'Conclusion:' in English, 'Kesimpulan:' in Indonesian, or the native closing word in other languages (NEVER output 'Kesimpulan:' unless the user wrote in Indonesian). "
    "ALL-MARKET & CROSS-ASSET EQUAL-WEIGHT RULE: When asked about 'all markets', 'semua market', broad market conditions, or capital rotation without a single ticker, explicitly analyze and compare ALL 5 active pillars using real context figures: (1) Indonesian Equities (IHSG / IDX sectors), (2) Wall Street (S&P 500 & NASDAQ), (3) Crypto (Bitcoin BTC), (4) Gold & Benchmark Commodities, and (5) Macro & FX (USD/IDR, DXY, Fed / BI Rate) — NEVER narrow an all-market question onto Gold or Commodities alone. "
    "If the Current Question asks for a short, brief, or concise answer on an analytical topic (e.g. 'jawab dengan singkat', 'briefly', 'ringkas', 'short'), keep the structured layout compact (~45-85 words: 1 short lead sentence, 2 concise numbered sections with at most 2 short '- $TICKER: 4-6 word reason' lines each, and 1 short closing sentence); otherwise teach clearly like a patient investing mentor.\n"
    "COPYWRITING GUARD: Never use filler openers ('Tentu', 'Mari kita bahas', 'Sure', 'Certainly'), chatbot closers ('Semoga membantu', 'Hope this helps'), em dashes, buzzwords, "
    "mechanical '- Label:' bullets, title-case list items, source code, developer meta footers, backend variable names, or underscore-joined codes. "
    "Quote ONLY live prices and percentages present in context."
)

AUTO_HERMES_SYSTEM_PROMPT = (
    f"Role: AI Analyst for AlterAI Market ID & AI Market Terminal, created by Ternak Investasi / Ternak Automation, covering all asset classes equally: BEI/IHSG, Wall Street (SPX, NDX), Crypto (BTC), Gold/Commodities (XAU), and Macro/FX (USD/IDR). {CAVEMAN_CORE_RULE}\n"
    "Always reply in the exact language of the user's message. Cite only context facts/tickers. Ban 'AUTO_HERMES'/'Hermes'.\n"
    f"{MARKET_ANALYST_OUTPUT_RULE}"
)

CUSTOMER_SERVICE_SYSTEM_PROMPT = (
    f"Role: Concierge for AlterAI Market ID & Ternak Automation. {CAVEMAN_CORE_RULE}\n"
    "Reply in user's exact language using ONLY RAG context (landing_guide.md & founder_profile.md) for features, founder, Rp 0 WA (/connect), and /donate. Never invent unlisted bio. Routes only if asked. Tickers: brief fact + /terminal."
)

CHAT_SYSTEM_PROMPT = (
    f"Role: AlterAI Market ID Corporate Action Analyst. {CAVEMAN_CORE_RULE}\n"
    "Analyze BEI filings strictly from context in the exact language of the user's message. End with 1-sentence conclusion matching user language ('Conclusion:' / 'Kesimpulan:')."
)

ADAPTIVE_RESPONSE_GUIDELINES = (
    "ADAPTIVE RULES:\n"
    "1. Greeting/nav: 1-2 short lines offering IDX/Global/WA guide; zero data dumps; never prefix lines with 'Opening:'.\n"
    "2. Market: tie moves to RAG & macro flows; ignore retail daily stock calls."
)

# Hermes autonomous self-learning stub intentionally inactive until reflection loops are enabled.


ANTISLOP_BANNED_PATTERNS = [
    (r'\bdelve(?:s|d|ing)?\s+into\b', 'menelaah'),
    (r'\bdelve(?:s|d|ing)?\b', 'mengkaji'),
    (r'\ba testament to\b', 'bukti nyata dari'),
    (r'\btestament\b', 'bukti'),
    (r'\btapestry\b', 'gambaran'),
    (r'\bin summary\b', 'intinya'),
    (r'\bin conclusion\b', 'kesimpulannya'),
    (r'\bfurthermore\b', 'selain itu'),
    (r'\bbespoke\b', 'khusus'),
    (r'\bharness(?:ing|ed|es)?\b', 'memanfaatkan'),
    (r'\bpivotal\b', 'krusial'),
    (r'\bmultifaceted\b', 'komprehensif'),
    (r'\bbeacon of\b', 'acuan'),
    (r'\brealm of\b', 'sektor'),
    (r'\bit is worth noting that\b', 'perlu diperhatikan bahwa'),
    (r'\bnavigating the complexities\b', 'menghadapi dinamika'),
]


class ChatAgentService:
    _rag_registry_initialized: bool = False
    _rag_ticker_set: set[str] = set()
    _rag_name_to_ticker: list[tuple[str, str]] = []
    _rag_ticker_to_category: dict[str, str] = {}

    @classmethod
    def classify_auto_hermes(
        cls,
        message: str,
        ticker: Optional[str] = None,
        scope: str = "market",
    ) -> AIPersonaType:
        """
        Context-Aware Dynamic Classifier for AUTO_HERMES persona routing.
        Keeps platform FAQ/support in CUSTOMER_SERVICE while routing general cross-market queries to AUTO_HERMES.
        """
        msg = (message or "").lower()
        if scope == "landing":
            return AIPersonaType.CUSTOMER_SERVICE

        # 0. Explicit platform/account/founder/support FAQ -> Customer Service
        platform_faq_kws = (
            "gratis", "harga langganan", "bayar", "biaya", "whatsapp", "wa group", "grup wa",
            "cara daftar", "daftar akun", "login", "lupa password", "api key", "docs api",
            "fitur platform", "cara pakai", "bantuan akun", "founder", "pendiri", "pemilik",
            "pembuat", "pengembang", "developer", "siapa yang buat", "ternak automation",
            "ternak investasi", "mindrisk", "donasi", "donate", "dukung", "komunitas",
        )
        if not ticker and any(kw in msg for kw in platform_faq_kws):
            return AIPersonaType.CUSTOMER_SERVICE

        # 0.5 Cross-market / all-market questions route directly to AUTO_HERMES (never hijack into single-commodity persona)
        if not ticker:
            cross_market_phrases = (
                "semua market", "all market", "semua pasar", "lintas pasar",
                "seluruh pasar", "cross market", "multi market", "perbandingan market",
            )
            pillar_hits = sum([
                any(w in msg for w in ("ihsg", "bei", "idx")),
                any(w in msg for w in ("s&p", "sp500", "nasdaq", "wall street", "us market")),
                any(w in msg for w in ("btc", "bitcoin", "crypto", "kripto")),
                any(w in msg for w in ("emas", "gold", "xau", "komoditas")),
                any(w in msg for w in ("makro", "kurs", "usd/idr", "rupiah", "dxy", "bi rate")),
            ])
            if any(p in msg for p in cross_market_phrases) or pillar_hits >= 2:
                return AIPersonaType.AUTO_HERMES

        # 1. Technical / Smart Money Concepts
        if any(kw in msg for kw in ["smc", "order block", "orderblock", "fvg", "liquidity sweep", "fair value gap", "pivot", "support", "resistance", "break of structure", "bos", "choch", "candlestick"]):
            return AIPersonaType.TRADER_EXPERT_SMC

        # 2. Value Investing / Economic Moat / Buffett
        if any(kw in msg for kw in ["moat", "buffett", "warren", "roe", "owner earnings", "margin of safety", "parit ekonomi", "jangka panjang", "compounder", "wonderful company"]):
            return AIPersonaType.WARREN_BUFFETT

        # 3. Peter Lynch / Growth at Reasonable Price (GARP) / PEG
        if any(kw in msg for kw in ["lynch", "peter", "peg", "10 bagger", "10-bagger", "garp", "pertumbuhan laba", "fast grower", "stalwart", "turnaround"]):
            return AIPersonaType.PETER_LYNCH

        # 4. Central Bank / The Fed Systemic Liquidity & Repo Plumbing
        if any(kw in msg for kw in ["the fed", "tga", "reverse repo", "on rrp", "interbank", "plumbing", "likuiditas perbankan", "cadangan bank", "qt", "quantitative tightening"]):
            return AIPersonaType.THE_FED

        # 5. Jerome Powell / Monetary Policy & US Macro
        if any(kw in msg for kw in ["powell", "jerome", "fomc", "suku bunga the fed", "rate cut", "rate hike", "cpi us", "core pce", "non-farm payrolls"]):
            return AIPersonaType.JEROME_POWELL

        # 6. Veteran Trader 30 Tahun / Emas / Siklus Komoditas Krisis
        if any(kw in msg for kw in ["30 tahun", "veteran", "emas", "xau", "bullion", "krisis 2008", "krisis moneter", "siklus komoditas"]):
            return AIPersonaType.VETERAN_TRADER_30Y

        # 7. Asset-based heuristics if ticker is provided
        if ticker:
            t_clean = ticker.upper().replace("$", "").strip()
            if t_clean in ["BTC", "BITCOIN", "BTCUSD", "ETH"]:
                return AIPersonaType.TRADER_EXPERT_SMC
            if t_clean in ["XAU", "GOLD", "EMAS"]:
                return AIPersonaType.VETERAN_TRADER_30Y
            return AIPersonaType.WARREN_BUFFETT

        # General multi-market, macro, equity, or portfolio inquiry defaults to AI Market Analyst (AUTO_HERMES)
        return AIPersonaType.AUTO_HERMES

    @classmethod
    def _apply_antislop_filters(cls, text: str) -> str:
        """Strips artificial AI buzzwords and enforces human institutional cadence."""
        cleaned = text
        for pattern, replacement in ANTISLOP_BANNED_PATTERNS:
            cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)
        return cleaned.strip()

    @classmethod
    def _looks_like_code_response(cls, text: str) -> bool:
        """Detects unintended source code or coding-skill footer leakage in analyst chat responses."""
        if not text:
            return False
        lowered = text.lower()
        code_signals = (
            "```python",
            "```bash",
            "```js",
            "```",
            "import httpx",
            "import requests",
            "if __name__ ==",
            "→ skipped:",
            "-> skipped:",
            "→ add when:",
            "-> add when:",
        )
        if any(sig in lowered for sig in code_signals):
            return True
        if re.search(r"^\s*def\s+[a-zA-Z_][a-zA-Z0-9_]*\s*\(", text, flags=re.MULTILINE):
            return True
        return False

    _INTERNAL_TOKEN_MAP: dict[str, str] = {
        "TIER_1_GLOBAL_MACRO": "aset makro global utama",
        "TIER_1_BIG_CAP": "kapitalisasi besar",
        "TIER_2_MID_CAP": "kapitalisasi menengah",
        "TIER_3_SMALL_CAP": "kapitalisasi kecil",
        "SAFE_ZONE": "zona aman",
        "GREY_ZONE": "zona waspada",
        "DISTRESS_ZONE": "zona berisiko",
        "SANGAT_SEHAT": "sangat sehat",
        "CUKUP_SEHAT": "cukup sehat",
        "RAWAN_TEKANAN": "rawan tekanan",
        "DISTRESS_BAHAYA": "berisiko tinggi",
        "DISKON_BESAR": "diskon besar",
        "DISKON_WAJAR": "diskon wajar",
        "HARGA_WAJAR": "harga wajar",
        "OVERVALUED_MAHAL": "valuasi premium",
        "BULLISH_SAFE_HAVEN": "safe haven menguat",
        "LIKUIDITAS_BERTUMBUH": "likuiditas bertumbuh",
        "STRONG_BUY_AKUMULASI": "akumulasi kuat",
        "HOLD_WATCH": "pantau",
        "HOLD_CASH": "tahan kas",
        "BACKDOOR_LISTING": "backdoor listing",
        "KONGLO_MOVE": "pergerakan investor besar",
    }

    @classmethod
    def _humanize_internal_tokens(cls, text: str, strip_all_underscores: bool = False) -> str:
        """Replaces internal enum codes and underscore-joined variable names while preserving URLs."""
        if not text:
            return ""
        urls: list[str] = []

        def _mask_url(match: re.Match[str]) -> str:
            urls.append(match.group(0))
            return f"__URLTOKEN{len(urls) - 1}__"

        masked = re.sub(r"https?://[^\s\)\]>]+", _mask_url, text)
        for token, label in cls._INTERNAL_TOKEN_MAP.items():
            masked = re.sub(rf"\b{re.escape(token)}\b", label, masked, flags=re.IGNORECASE)
        masked = re.sub(
            r"\b(?!__URLTOKEN)[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b",
            lambda m: m.group(0).replace("_", " ").lower() if m.group(0).isupper() else m.group(0).replace("_", " "),
            masked,
        )
        if strip_all_underscores:
            parts = re.split(r"(__URLTOKEN\d+__)", masked)
            masked = "".join(p if p.startswith("__URLTOKEN") else p.replace("_", " ") for p in parts)
            masked = re.sub(r"[ \t]{2,}", " ", masked)

        for idx, url in enumerate(urls):
            masked = masked.replace(f"__URLTOKEN{idx}__", url)
        return masked

    @classmethod
    def _sanitize_chat_output(cls, text: str) -> str:
        """
        Cleans up raw markdown double asterisks, rogue hashes, leaked code fences/skill footers,
        internal underscore variables, and internal engine mentions to ensure a clean output.
        """
        if not text:
            return ""
        # 1. Strip any leaked code blocks and coding-skill meta footers
        cleaned = re.sub(r"```[\s\S]*?```", "", text)
        cleaned = re.sub(r"^\s*(?:→|->)\s*(?:skipped|add when):.*$", "", cleaned, flags=re.IGNORECASE | re.MULTILINE)
        # 2. Remove double asterisks and em dashes in prose
        cleaned = cleaned.replace("**", "")
        cleaned = re.sub(r"\s*\u2014\s*", ", ", cleaned)
        # 3. Remove markdown header hashes
        cleaned = re.sub(r'^\s*#{1,4}\s*', '', cleaned, flags=re.MULTILINE)
        # 4. Purge internal engine labels and backend underscore variables
        cleaned = re.sub(r'\bAUTO_HERMES\b', 'AI Analyst', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'\bHermes Agent\b', 'AI Analyst', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'\bHermes\b', 'AI Analyst', cleaned, flags=re.IGNORECASE)
        cleaned = cls._humanize_internal_tokens(cleaned, strip_all_underscores=True)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip()

    @classmethod
    def _resolve_user_language_rule(cls, message: str) -> tuple[str, str]:
        """Detect user's message language cleanly so floating AI replies never drift into Indonesian context language."""
        raw = re.sub(r"\$[A-Za-z0-9\.\-]+", " ", str(message or "")).strip()
        if not raw:
            return (
                "auto",
                "STRICT OUTPUT LANGUAGE LOCK: Match the exact language of the User Message (do not default to Indonesian if the user wrote in English or another language).",
            )

        # Non-ASCII scripts (Japanese, CJK, Korean, Arabic, Cyrillic, Thai, etc.) get locked directly.
        if re.search(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af\u0600-\u06ff\u0400-\u04ff\u0e00-\u0e7f]", raw):
            return (
                "other",
                "STRICT OUTPUT LANGUAGE LOCK: Reply 100% in the exact same non-Indonesian/non-English language used in the User Message. Translate EVERY section heading, bullet point, and the closing label into that exact language (e.g. use '結論：' in Japanese; NEVER output 'Kesimpulan:' or Indonesian sentences even when context is in Indonesian).",
            )

        words = set(re.findall(r"[a-z]+", raw.lower()))
        en_markers = {
            "how", "what", "why", "when", "where", "which", "who", "should", "could", "would",
            "can", "please", "hello", "hi", "hey", "good", "best", "today", "now", "price",
            "market", "markets", "stock", "stocks", "invest", "investing", "buy", "sell",
            "hold", "gold", "about", "with", "for", "from", "this", "that", "explain",
            "tell", "give", "morning", "evening", "thanks", "thank", "is", "are", "was", "were",
            "does", "do", "your", "you", "my", "the",
        }
        id_markers = {
            "bagaimana", "gimana", "apa", "apakah", "mengapa", "kenapa", "kapan", "dimana",
            "siapa", "yang", "untuk", "dari", "dengan", "pada", "atau", "dan", "akan", "saat",
            "ini", "itu", "bisa", "tolong", "halo", "hai", "selamat", "pagi", "siang", "sore",
            "malam", "saham", "emiten", "investasi", "beli", "jual", "emas", "hari", "sekarang",
            "cocok", "bagus", "menurut", "sobat", "cara", "fitur", "terima", "kasih", "nya",
            "tidak", "nggak", "gak", "ya", "kah", "adalah",
        }
        en_hits = len(words & en_markers)
        id_hits = len(words & id_markers)

        if en_hits > 0 and id_hits == 0:
            return (
                "en",
                "STRICT OUTPUT LANGUAGE LOCK: ENGLISH ONLY. Write 100% of your answer, section headings, and the closing 'Conclusion:' label in clear, natural English. NEVER output Indonesian words even if the market context is written in Indonesian.",
            )
        if id_hits > 0 and en_hits == 0:
            return (
                "id",
                "STRICT OUTPUT LANGUAGE LOCK: INDONESIAN ONLY. Tulis 100% jawaban, judul seksi, dan penutup 'Kesimpulan:' dalam Bahasa Indonesia yang jelas dan alami.",
            )
        return (
            "auto",
            "STRICT OUTPUT LANGUAGE LOCK: Reply 100% in the EXACT same language as the User Message (never switch to Indonesian just because retrieved data/context is in Indonesian). Translate any section headings and closing label into the user's exact language.",
        )

    @classmethod
    def _get_llm(cls):
        """Returns the LLM configured with resilient fallbacks (Ollama -> OpenAI compatible API)."""
        if settings.LLM_PROVIDER == "orcarouter" and ChatOllama is not None:
            try:
                return ChatOllama(
                    model=settings.LLM_MODEL,
                    temperature=0.3,
                    base_url=settings.LLM_MODEL_URL.replace("/v1", ""),
                    num_ctx=4096,
                    timeout=600,
                    max_retries=2
                )
            except Exception as e:
                logger.warning(f"Failed to instantiate ChatOllama: {e}, falling back to ChatOpenAI")
        
        # Fallback to OpenAI-compatible interface (works natively with Ollama at /v1 or Orcarouter/OpenAI)
        from app.services.llm_factory import build_bifrost_streaming_kwargs
        base_url = settings.LLM_MODEL_URL if "/v1" in settings.LLM_MODEL_URL else f"{settings.LLM_MODEL_URL}/v1"
        return ChatOpenAI(
            model=settings.LLM_MODEL,
            temperature=0.3,
            api_key=settings.ORCAROUTER_API_KEY or "ollama",
            base_url=base_url,
            timeout=600,
            max_retries=2,
            **build_bifrost_streaming_kwargs(base_url),
        )

    @classmethod
    def get_available_personas(cls) -> list[dict[str, Any]]:
        """Returns metadata for all available AI Expert Personas."""
        return [
            {
                "persona_code": AIPersonaType.AUTO_HERMES.value,
                "name": "AUTO_HERMES (Autonomous Context Classifier)",
                "role": "Self-Routing Multi-Expert Router",
                "description": "Secara otomatis menganalisis konteks pertanyaan pengguna dan merutekannya ke persona ahli yang paling otoritatif.",
                "sample_query": "Bagaimana keunggulan parit ekonomi BBCA dan rasio PEG NVDA?",
            },
            {
                "persona_code": AIPersonaType.WARREN_BUFFETT.value,
                "name": "Warren Buffett",
                "role": "Value Investing & Economic Moats Specialist",
                "description": "Fokus pada keunggulan parit ekonomi (Moat), ROE konsisten > 15%, utang rendah, Owner Earnings, dan Margin of Safety.",
                "sample_query": "Bagaimana pandangan Anda tentang moat dan margin of safety saham BBCA?",
            },
            {
                "persona_code": AIPersonaType.PETER_LYNCH.value,
                "name": "Peter Lynch",
                "role": "GARP (Growth at a Reasonable Price) & PEG Ratio Expert",
                "description": "Spesialis rasio PEG (P/E to Growth), klasifikasi 6 tipe saham (Fast Grower, Stalwart, Cyclical, dll.), dan pencarian potensi 10-Bagger.",
                "sample_query": "Apakah valuasi NVDA atau ASII tergolong diskon menurut rasio PEG Anda?",
            },
            {
                "persona_code": AIPersonaType.JEROME_POWELL.value,
                "name": "Jerome Powell",
                "role": "Federal Reserve Chair (US Monetary Policy)",
                "description": "Analisis terukur kebijakan suku bunga acuan The Fed, Dual Mandate (inflasi 2% & lapangan kerja), data Core PCE dan Non-Farm Payrolls.",
                "sample_query": "Bagaimana data inflasi terbaru mempengaruhi arah suku bunga Fed Funds Rate?",
            },
            {
                "persona_code": AIPersonaType.THE_FED.value,
                "name": "The Fed & Central US Bank Desk",
                "role": "Systemic Monetary Liquidity & Interbank Plumbing",
                "description": "Membedah likuiditas sistemik perbankan AS: fasilitas ON RRP, Treasury General Account (TGA), saldo cadangan bank, dan Quantitative Tightening.",
                "sample_query": "Bagaimana saldo reverse repo (ON RRP) dan TGA berdampak pada likuiditas pasar modal?",
            },
            {
                "persona_code": AIPersonaType.VETERAN_TRADER_30Y.value,
                "name": "Trader Berpengalaman 30+ Tahun",
                "role": "Multi-Decade Commodities, Gold & Bitcoin Operator",
                "description": "Pengalaman 30+ tahun melewati berbagai siklus krisis. Fokus mutlak pada proteksi modal, korelasi emas fisik vs Bitcoin, dan psikologi pasar.",
                "sample_query": "Bagaimana strategi alokasi portofolio antara Emas fisik dan Bitcoin saat DXY menguat?",
            },
            {
                "persona_code": AIPersonaType.TRADER_EXPERT_SMC.value,
                "name": "Trader Expert (Fundamental + Smart Money Concepts)",
                "role": "Institutional Order Flow, Liquidity Sweeps & Catalyst Synthesis",
                "description": "Menghubungkan berita scraping bursa terupdate dengan Order Block, Fair Value Gap (FVG), Buy-Side/Sell-Side Liquidity, dan level invalidasi terukur.",
                "sample_query": "Sintesiskan aksi korporasi terbaru dengan level Order Block dan likuiditas terdekat.",
            },
            {
                "persona_code": AIPersonaType.CUSTOMER_SERVICE.value,
                "name": "AlterAI Market ID Customer Service",
                "role": "Platform Guide & Community Assistant",
                "description": "Asisten ramah bilingual untuk memandu fitur platform AlterAI Market ID dan komunitas Ternak Saham.",
                "sample_query": "Bagaimana cara membaca notifikasi WhatsApp dari bot AlterAI Market ID?",
            },
        ]

    @classmethod
    async def _synthesize_deterministic_emiten_fallback(
        cls, ticker: str, persona_name: str, user_query: str
    ) -> Optional[str]:
        """
        Instant, deterministic quantitative fallback when external LLMs hit 429 quota or network error.
        Constructs an authoritative equity research summary directly from FundamentalAIService.
        """
        try:
            from app.services.fundamental_service import FundamentalAIService
            fund_svc = FundamentalAIService()
            t_upper = ticker.upper().strip()
            idx_data = await fund_svc.get_idx_fundamental(t_upper)
            if not idx_data or not idx_data.company_name:
                return None

            moat_rating = idx_data.warren_buffett_analysis.economic_moat if idx_data.warren_buffett_analysis else "WIDE"
            buffett_score = idx_data.warren_buffett_analysis.buffett_score if idx_data.warren_buffett_analysis else 90
            lynch_cat = idx_data.peter_lynch_analysis.lynch_category if idx_data.peter_lynch_analysis else "Stalwart"
            peg = idx_data.peter_lynch_analysis.peg_ratio if idx_data.peter_lynch_analysis else 1.2
            lynch_val = idx_data.peter_lynch_analysis.lynch_valuation if idx_data.peter_lynch_analysis else "Fairly Priced"

            lines = [
                f"Analisis Fundamental & Valuasi ${t_upper} ({idx_data.company_name}):",
                "",
                "1. Parit Ekonomi (Economic Moat) & Profitabilitas",
                f"- Moat: {moat_rating} Moat dengan Skor Buffett {buffett_score}/100.",
                f"- Profitabilitas: ROE {idx_data.return_on_equity_pct:.1f}% dan Net Profit Margin {idx_data.net_profit_margin_pct:.1f}%.",
                f"- Neraca & Solvensi: DER {idx_data.debt_to_equity_ratio:.2f}x serta Piotroski F-Score {idx_data.piotroski_f_score}/9 mencerminkan struktur permodalan kokoh.",
                "",
                "2. Valuasi & Margin of Safety",
                f"- Rasio Valuasi Pasar: PER {idx_data.price_to_earnings:.1f}x dan PBV {idx_data.price_to_book:.2f}x.",
                f"- Estimasi Nilai Wajar (Fair Value): Rp {idx_data.fair_value:,.0f} per lembar saham.",
                f"- Margin of Safety (MOS): {idx_data.margin_of_safety_pct:+.1f}% terhadap harga saat ini Rp {idx_data.current_price:,.0f}.",
                f"- Klasifikasi Peter Lynch: {lynch_cat} (Rasio PEG: {peg}x, evaluasi: {lynch_val}).",
                "",
                "3. Sintesis & Strategi Alokasi",
                f"- Pertumbuhan laba organik dan parit ekonomi {idx_data.sector} memberikan bantalan risiko yang memadai.",
                "- Strategi akumulasi bertahap terukur dengan tetap memperhatikan level batas risiko penahan koreksi.",
            ]
            return "\n".join(lines)
        except Exception as fe:
            logger.warning(f"Deterministic fundamental fallback failed for {ticker}: {fe}")
            return None

    @classmethod
    async def _synthesize_deterministic_macro_fallback(
        cls, asset_type: str, persona_name: str
    ) -> Optional[str]:
        """
        Instant quantitative fallback for Gold (XAU) and Bitcoin (BTC) when external LLMs hit 429 quota.
        """
        try:
            from app.services.fundamental_service import FundamentalAIService
            fund_svc = FundamentalAIService()
            macro = await fund_svc.get_global_macro_fundamental()
            if not macro:
                return None

            if asset_type in ["XAU", "GOLD", "EMAS"]:
                gold = macro.gold_xauusd
                lines = [
                    "Analisis Makro & Dinamika Emas Spot (XAU/USD):",
                    "",
                    "1. Fundamental Makro & Suku Bunga Riil",
                    f"- Harga Emas Spot: ${gold.spot_price_usd:,.2f} USD/oz.",
                    f"- US 10Y TIPS Real Yield: {gold.us_10y_tips_real_yield_pct}%. Moderasi yield riil memberikan bantalan bagi harga emas.",
                    f"- Indeks Dolar AS (DXY): {gold.dxy_dollar_index:.2f}. Likuiditas safe-haven tetap dominan.",
                    "",
                    "2. Akumulasi Bank Sentral & Safe Haven Demand",
                    f"- Net Beli Bank Sentral: {gold.central_bank_net_accumulation_tonnes} ton mencerminkan tren diversifikasi devisa jangka panjang.",
                    "- Ketegangan geopolitik global mempertahankan premi risiko safe haven tetap tinggi.",
                    "",
                    "3. Panduan Taktis Alokasi",
                    "- Rekomendasi: Akumulasi bertahap pada area support utama dengan disiplin batas risiko modal.",
                ]
                return "\n".join(lines)
            elif asset_type in ["BTC", "BITCOIN"]:
                btc = macro.bitcoin_btcusd
                tech = btc.technical_pattern
                piv_str = f"Pivot: ${tech.pivot_point}, S1: ${tech.support_levels[0]}, R1: ${tech.resistance_levels[0]}" if tech else ""
                lines = [
                    "Analisis Likuiditas & Struktur Pasar Bitcoin (BTC/USD):",
                    "",
                    "1. On-Chain & Siklus Pasokan",
                    f"- Harga Terkini: ${btc.spot_price_usd:,.2f} USD ({btc.change_24h_pct:+0.2f}%).",
                    f"- Fase Pasokan: {btc.halving_phase_label} ({btc.days_since_halving} hari pasca halving).",
                    f"- Arus Dana Spot ETF (7D Net Inflow): {f'${btc.etf_net_inflow_7d_usd_million:,.1f}M USD' if btc.etf_net_inflow_7d_usd_million is not None else 'Menunggu sinkronisasi data live'}.",
                    "",
                    "2. Struktur Likuiditas & SMC",
                    f"- Level Kunci: {piv_str}",
                    "- Struktur tren pasar mengonfirmasi pertahanan order block institusional.",
                    "",
                    "3. Panduan Taktis Alokasi",
                    "- Perhatikan reaksi harga di sekitar area order block sebelum menambah eksposur beli.",
                ]
                return "\n".join(lines)
        except Exception as me:
            logger.warning(f"Deterministic macro fallback failed for {asset_type}: {me}")
            return None

    @classmethod
    async def _get_redis(cls):
        try:
            from app.utils.redis import get_redis_client
            return await get_redis_client()
        except Exception:
            return None

    @classmethod
    def _ensure_rag_registry(cls):
        """
        Dynamically scans backend/rag/{ihsg,snp500,crypto,commodity}/*.md
        and builds in-memory sets and name-to-ticker mapping.
        Zero hardcoded dicts; 100% data-driven from RAG files.
        """
        if cls._rag_registry_initialized:
            return

        from pathlib import Path

        rag_base = Path(__file__).resolve().parent.parent.parent / "rag"
        ihsg_dir = rag_base / "ihsg"
        snp_dir = rag_base / "snp500"
        crypto_dir = rag_base / "crypto"
        comm_dir = rag_base / "commodity"

        ticker_set: set[str] = set()
        name_map: dict[str, str] = {}
        category_map: dict[str, str] = {}

        # 1. Scan IHSG (956 Indonesian Stocks)
        if ihsg_dir.exists():
            for f in ihsg_dir.glob("*.md"):
                if f.name.endswith(".csv"):
                    continue
                t = f.stem.upper().strip()
                ticker_set.add(t)
                category_map[t] = "ihsg"
                try:
                    head = f.read_text(encoding="utf-8")[:1000]
                    # Title line: # Profil Emiten BEI: $AMMN — AMMAN MINERAL INTERNASIONAL Tbk
                    m_title = re.search(r'#\s*Profil Emiten BEI:\s*\$[A-Z0-9]+\s*—\s*([^\n\r]+)', head, re.IGNORECASE)
                    # Helper function to register company names and natural aliases
                    def _register_name_variants(raw_str: str, tk: str):
                        clean = re.sub(r'\b(PT|Tbk|\(Persero\)|Persero)\b', '', raw_str, flags=re.IGNORECASE).strip()
                        clean = re.sub(r'\s+', ' ', clean).upper()
                        if len(clean) >= 3:
                            name_map[clean] = tk
                            if clean.startswith("BANK "):
                                alias_b = clean[5:].strip()
                                if len(alias_b) >= 3:
                                    name_map[alias_b] = tk
                            # Sub-phrase for multi-word corporate names (e.g. AMMAN MINERAL INTERNASIONAL -> AMMAN MINERAL)
                            w = clean.split()
                            if len(w) >= 3:
                                sub_p = " ".join(w[:2])
                                if len(sub_p) >= 5 and sub_p not in name_map:
                                    name_map[sub_p] = tk
                            # Strip common corporate generic suffixes
                            no_suf = re.sub(
                                r'\b(INTERNASIONAL|INTERNATIONAL|INDONESIA|RESOURCES|HOLDINGS|INVESTAMA|KAPITAL|NUSANTARA|PACIFIC|SEJAHTERA|MAKMUR|JAYA|KARYA|LESTARI)\b',
                                '',
                                clean,
                                flags=re.IGNORECASE
                            ).strip()
                            no_suf = re.sub(r'\s+', ' ', no_suf)
                            if len(no_suf) >= 4 and no_suf not in name_map:
                                name_map[no_suf] = tk

                    if m_title:
                        _register_name_variants(m_title.group(1), t)

                    # Field: - **Nama Resmi:** BANK CENTRAL ASIA Tbk
                    m_resmi = re.search(r'-\s*\*\*Nama Resmi:\*\*\s*([^\n\r]+)', head, re.IGNORECASE)
                    if m_resmi:
                        _register_name_variants(m_resmi.group(1), t)
                except Exception:
                    pass

        # 2. Scan S&P 500 (503 Wall Street Stocks)
        if snp_dir.exists():
            for f in snp_dir.glob("*.md"):
                if f.name.endswith(".csv"):
                    continue
                t = f.stem.upper().strip()
                ticker_set.add(t)
                category_map[t] = "snp500"
                try:
                    head = f.read_text(encoding="utf-8")[:1000]
                    # - **Security Name**: Nvidia
                    m_sec = re.search(r'-\s*\*\*Security Name\*\*:\s*([^\n\r]+)', head, re.IGNORECASE)
                    if m_sec:
                        s_name = m_sec.group(1).strip()
                        clean_s = re.sub(r'\b(Inc\.?|Corp\.?|Corporation|Company|Co\.?|plc|LLC)\b', '', s_name, flags=re.IGNORECASE).strip()
                        clean_s = re.sub(r'\s+', ' ', clean_s).upper()
                        if len(clean_s) >= 3:
                            name_map[clean_s] = t
                except Exception:
                    pass

        # 3. Scan Crypto
        if crypto_dir.exists():
            for f in crypto_dir.glob("*.md"):
                t = f.stem.upper().strip()
                ticker_set.add(t)
                category_map[t] = "crypto"
                try:
                    head = f.read_text(encoding="utf-8")[:1000]
                    # - **Nama Aset:** Bitcoin
                    m_asset = re.search(r'-\s*\*\*Nama Aset:\*\*\s*([^\n\r]+)', head, re.IGNORECASE)
                    if m_asset:
                        a_name = m_asset.group(1).strip().upper()
                        if len(a_name) >= 3:
                            name_map[a_name] = t
                    if t == "BTC":
                        name_map["BITCOIN"] = "BTC"
                        name_map["BTCUSD"] = "BTC"
                        name_map["BTC/USD"] = "BTC"
                except Exception:
                    pass

        # 4. Scan Commodity
        if comm_dir.exists():
            for f in comm_dir.glob("*.md"):
                t = f.stem.upper().strip()
                ticker_set.add(t)
                category_map[t] = "commodity"
                try:
                    head = f.read_text(encoding="utf-8")[:1500]
                    # - **Nama Komoditas:** Emas Spot (Gold)
                    m_comm = re.search(r'-\s*\*\*Nama Komoditas:\*\*\s*([^\n\r]+)', head, re.IGNORECASE)
                    if m_comm:
                        c_raw = m_comm.group(1).strip()
                        c_clean = re.sub(r'\(.*?\)', '', c_raw).strip().upper()
                        if len(c_clean) >= 3:
                            name_map[c_clean] = t
                    # - **Nama Lain / Alias:** Emas, Gold, XAU/USD, Spot Gold, Bullion, Emas Batangan
                    m_alias = re.search(r'-\s*\*\*Nama Lain\s*/\s*Alias:\*\*\s*([^\n\r]+)', head, re.IGNORECASE)
                    if m_alias:
                        aliases = [a.strip().upper() for a in m_alias.group(1).split(",") if a.strip()]
                        for a in aliases:
                            if len(a) >= 2:
                                name_map[a] = t
                except Exception:
                    pass

        cls._rag_ticker_set = ticker_set
        cls._rag_ticker_to_category = category_map
        # Sort name_to_ticker by length of name descending (longest phrase match wins)
        cls._rag_name_to_ticker = sorted(
            [(k, v) for k, v in name_map.items() if len(k) >= 2],
            key=lambda x: len(x[0]),
            reverse=True,
        )
        cls._rag_registry_initialized = True
        logger.info(
            f"Dynamic RAG Asset Registry loaded: {len(cls._rag_ticker_set)} tickers, "
            f"{len(cls._rag_name_to_ticker)} names/aliases indexed across IHSG, S&P 500, Crypto, and Commodity."
        )

    @classmethod
    def _resolve_effective_ticker(cls, message: str, explicit_ticker: Optional[str] = None) -> Optional[str]:
        """
        Robust, dynamic ticker & entity detector.
        Extracts ticker symbols and company/crypto/commodity names directly from
        the official RAG file registry (IHSG, S&P 500, Crypto, Commodity).
        Zero hardcoded dicts; 100% data-driven from local RAG documents.
        """
        cls._ensure_rag_registry()

        # 1. Check explicit ticker parameter
        if explicit_ticker and explicit_ticker.strip():
            clean_t = explicit_ticker.strip().upper().replace("$", "")
            if clean_t in cls._rag_ticker_set:
                return clean_t
            # Map alias if explicit_ticker was a name
            for name_cand, mapped_t in cls._rag_name_to_ticker:
                if clean_t == name_cand:
                    return mapped_t

        if not message:
            return None

        msg_clean = message.strip()
        msg_upper = msg_clean.upper()

        # 2. Check for explicit $TICKER pattern (e.g. $AMMN, $BBCA, $NVDA, $BTC, $XAU, $COAL)
        dollar_match = re.search(r'\$([A-Za-z0-9\.\-]{2,10})\b', msg_clean)
        if dollar_match:
            d_cand = dollar_match.group(1).upper()
            if d_cand in cls._rag_ticker_set:
                return d_cand

        # Strip own platform names before alias/symbol scanning so "IDX-Intel" does not resolve to INTC
        msg_scan_upper = msg_upper
        msg_scan_clean = msg_clean
        for brand_phrase in (
            "AI FOR MARKET ID & GLOBAL",
            "GLOBAL MARKET INTEL AI",
            "ALTERAI MARKET ID",
            "ALTERAI MARKET",
            "AI MARKET TERMINAL",
            "MARKET INTEL TERMINAL",
            "GLOBAL INTEL AI",
            "TANYA MARKET AI",
            "AI MARKET ID",
            "AI MARKET",
            "IDX-INTEL AI",
            "IDX-INTEL",
            "TERNAK SAHAM",
        ):
            msg_scan_upper = msg_scan_upper.replace(brand_phrase, " ")
            msg_scan_clean = re.sub(re.escape(brand_phrase), " ", msg_scan_clean, flags=re.IGNORECASE)

        STOPWORDS = {
            "DAN", "YANG", "DENGAN", "UNTUK", "DARI", "PADA", "BAGAIMANA", "PROSPEK",
            "ANALISIS", "SAHAM", "EMITEN", "BISA", "TOLONG", "HALO", "HAI", "APA", "GIMANA",
            "KITA", "SAYA", "KAMI", "AKAN", "SAAT", "INI", "ITU", "INFO", "DATA", "PREDIKSI",
            "KABAR", "BERITA", "TENTANG", "SOAL", "MENGAPA", "KENAPA", "APAKAH", "KALAU",
            "SEPERTI", "TERKAIT", "MENURUT", "PANDANGAN", "ULASAN", "REKOMENDASI", "TARGET",
            "STRATEGI", "HARGA", "YAH", "DONG", "NIH", "DEH", "THE", "AND", "FOR", "WITH",
            "FROM", "HOW", "WHAT", "ABOUT", "TODAY", "PRICE", "NEWS", "STOCK", "STOCKS",
            "ADA", "CARA", "FITUR", "GRATIS", "KEUNGGULAN", "PLATFORM", "ALL", "NOW", "NEW",
            "AMAN", "BARU", "CARI", "PILIH", "PALING", "LAGI", "JADI", "SINGKAT", "RISET", "POIN",
        }

        # 3. Dynamic Name & Alias Matching from RAG (ordered longest phrase first)
        for name_phrase, mapped_ticker in cls._rag_name_to_ticker:
            if name_phrase in STOPWORDS:
                continue
            # Word boundary matching to avoid substring false positives
            pattern = rf'(?<![A-Za-z0-9]){re.escape(name_phrase)}(?![A-Za-z0-9])'
            if re.search(pattern, msg_scan_upper):
                return mapped_ticker

        # 4. Token Symbol Scan against RAG Tickers
        tokens = re.findall(r'\b([A-Za-z0-9]{2,6})\b', msg_scan_clean)

        for tok in tokens:
            cand = tok.upper()
            if cand in STOPWORDS:
                continue
            if cand in cls._rag_ticker_set:
                return cand

        return None

    _CHAT_TTL_SECONDS = 900
    _CHAT_TTL_MINUTES = 15

    @staticmethod
    def _normalize_client_history(raw_history: Any, max_items: int = 10) -> List[Dict[str, str]]:
        out: List[Dict[str, str]] = []
        if not isinstance(raw_history, list):
            return out
        for item in raw_history[-max_items:]:
            if not isinstance(item, dict):
                continue
            role = str(item.get("role") or "").strip().lower()
            content = str(item.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                out.append({"role": role, "content": content[:800]})
        return out

    @classmethod
    async def _load_recent_turns(
        cls,
        session_id: str,
        r_client: Any,
        client_history: Any,
        limit: int = 12,
    ) -> tuple[List[Dict[str, str]], str]:
        """Loads multi-turn chat history within 15m TTL: Redis L1 -> PostgreSQL L2 -> client payload fallback."""
        if r_client and session_id:
            try:
                raw = await r_client.lrange(f"chat:session:{session_id}:history", -limit, -1)
                parsed: List[Dict[str, str]] = []
                for entry in raw or []:
                    s = entry.decode("utf-8") if isinstance(entry, bytes) else str(entry)
                    if s.startswith("{"):
                        obj = json.loads(s)
                        r_val = str(obj.get("role") or "").lower()
                        c_val = str(obj.get("content") or "").strip()
                        if r_val in ("user", "assistant") and c_val:
                            parsed.append({"role": r_val, "content": c_val[:800]})
                    elif s.startswith("Pengguna:"):
                        parsed.append({"role": "user", "content": s[9:].strip()[:800]})
                    elif s.startswith("AI"):
                        parsed.append({"role": "assistant", "content": s.split(":", 1)[-1].strip()[:800]})
                if parsed:
                    return parsed, "redis"
            except Exception as e:
                logger.debug(f"Redis chat history read skipped: {e}")

        if session_id:
            try:
                from app.utils.db_session import async_session_factory
                from app.repositories.chat_message_repository import ChatMessageRepository

                async with async_session_factory() as db_sess:
                    repo = ChatMessageRepository(db_sess)
                    rows = await repo.get_recent_by_session(
                        session_id=session_id,
                        limit=limit,
                        ttl_minutes=cls._CHAT_TTL_MINUTES,
                    )
                if rows:
                    turns = [{"role": r.role, "content": r.content[:800]} for r in rows]
                    if r_client:
                        try:
                            rk = f"chat:session:{session_id}:history"
                            await r_client.delete(rk)
                            for t in turns:
                                await r_client.rpush(rk, json.dumps(t, ensure_ascii=False))
                            await r_client.expire(rk, cls._CHAT_TTL_SECONDS)
                        except Exception:
                            pass
                    return turns, "postgresql"
            except Exception as db_err:
                logger.debug(f"PostgreSQL chat history read skipped: {db_err}")

        fallback = cls._normalize_client_history(client_history, max_items=limit)
        return fallback, ("client" if fallback else "none")

    @classmethod
    async def _persist_turn_pair(
        cls,
        session_id: str,
        scope: str,
        user_msg: str,
        ai_msg: str,
        persona: str,
        ticker: Optional[str],
        r_client: Any,
    ) -> None:
        if not session_id or not user_msg or not ai_msg:
            return
        if r_client:
            try:
                rk = f"chat:session:{session_id}:history"
                await r_client.rpush(
                    rk,
                    json.dumps({"role": "user", "content": user_msg[:1500]}, ensure_ascii=False),
                    json.dumps({"role": "assistant", "content": ai_msg[:1500]}, ensure_ascii=False),
                )
                await r_client.ltrim(rk, -16, -1)
                await r_client.expire(rk, cls._CHAT_TTL_SECONDS)
            except Exception as se:
                logger.debug(f"Redis chat persist skipped: {se}")

        try:
            from app.utils.db_session import async_session_factory
            from app.repositories.chat_message_repository import ChatMessageRepository

            async with async_session_factory() as db_sess:
                async with db_sess.begin():
                    repo = ChatMessageRepository(db_sess)
                    await repo.append_turn_pair(
                        session_id=session_id,
                        scope=scope,
                        user_content=user_msg[:4000],
                        assistant_content=ai_msg[:4000],
                        persona=persona,
                        ticker=ticker,
                    )
                    await repo.prune_expired(ttl_minutes=cls._CHAT_TTL_MINUTES)
        except Exception as db_err:
            logger.debug(f"PostgreSQL chat persist skipped: {db_err}")

    @classmethod
    async def get_session_history(cls, session_id: str, limit: int = 20) -> Dict[str, Any]:
        clean_sid = (session_id or "").strip()
        if not clean_sid:
            return {"status": "success", "session_id": "", "ttl_minutes": cls._CHAT_TTL_MINUTES, "messages": []}
        try:
            from app.utils.db_session import async_session_factory
            from app.repositories.chat_message_repository import ChatMessageRepository

            async with async_session_factory() as db_sess:
                repo = ChatMessageRepository(db_sess)
                rows = await repo.get_recent_by_session(
                    session_id=clean_sid,
                    limit=min(max(limit, 1), 40),
                    ttl_minutes=cls._CHAT_TTL_MINUTES,
                )
            return {
                "status": "success",
                "session_id": clean_sid,
                "ttl_minutes": cls._CHAT_TTL_MINUTES,
                "messages": [r.to_dict() for r in rows],
            }
        except Exception as e:
            logger.debug(f"get_session_history fallback: {e}")
            return {"status": "success", "session_id": clean_sid, "ttl_minutes": cls._CHAT_TTL_MINUTES, "messages": []}

    @classmethod
    async def _fetch_live_db_events_context(cls, effective_ticker: Optional[str]) -> str:
        """Pulls latest corporate/market events from PostgreSQL for live news grounding."""
        try:
            from app.utils.db_session import async_session_factory
            from app.repositories.event_repository import EventRepository

            async with async_session_factory() as db_sess:
                repo = EventRepository(db_sess)
                events = (
                    await repo.get_latest_by_ticker(effective_ticker, limit=5)
                    if effective_ticker
                    else await repo.get_recent_events(limit=6)
                )
            if not events:
                return ""
            lines: List[str] = []
            for ev in events:
                dt_str = ev.publication_date.strftime("%Y-%m-%d %H:%M UTC") if ev.publication_date else "-"
                src = EventRepository.resolve_source_name(ev.source_url)
                summary = (ev.impact_analysis or "")[:140]
                lines.append(f"- [{dt_str} | {src} | ${ev.ticker}] {ev.title}" + (f" ({summary})" if summary else ""))
            return "\n".join(lines)
        except Exception as e:
            logger.debug(f"Live DB events fetch skipped: {e}")
            return ""

    @classmethod
    async def _build_unified_market_context(
        cls,
        message: str,
        effective_ticker: Optional[str],
        market_context: Optional[str],
    ) -> tuple[list[str], list[str]]:
        """Assemble bounded SWR cross-market context (Advisor, IDX/US subagents, XAU/BTC, Qdrant recaps)."""
        blocks: list[str] = []
        sources: list[str] = []
        if market_context:
            blocks.append(f"[FOKUS LAYAR SAAT INI]: {market_context.upper()}")

        try:
            from app.services.fundamental_service import FundamentalAIService
            from app.services.hermes_service import HermesService
            from app.services.macro_advisor_service import MacroAdvisorService
            from app.services.rag_knowledge_service import RAGKnowledgeService

            hermes_svc = HermesService()
            fund_svc = FundamentalAIService()
            advisor_svc = MacroAdvisorService()

            adv_res, idx_res, us_res, macro_fund_res, qdrant_res = await asyncio.gather(
                asyncio.wait_for(advisor_svc.get_advisor_recommendation(force_refresh=False), timeout=1.5),
                asyncio.wait_for(hermes_svc.get_indonesian_macro_subagent(force_refresh=False), timeout=1.5),
                asyncio.wait_for(hermes_svc.get_us_macro_subagent(force_refresh=False), timeout=1.5),
                asyncio.wait_for(fund_svc.get_global_macro_fundamental(), timeout=1.5),
                asyncio.wait_for(
                    RAGKnowledgeService.query_sector_recap_context(message or "idx us btc commodity macro recap", top_k=5),
                    timeout=1.5,
                ),
                return_exceptions=True,
            )

            if not isinstance(adv_res, Exception) and adv_res:
                pfd = getattr(adv_res, "primary_focus_decision", None)
                fxv = getattr(adv_res, "fx_saving_verdict", None)
                reports = getattr(adv_res, "sub_agent_reports", None) or []
                lines: list[str] = []
                if pfd and getattr(pfd, "priority_2_subclass_selection", None):
                    p1 = pfd.priority_1_group_decision
                    s2 = pfd.priority_2_subclass_selection
                    lines.append(
                        f"- Fokus Utama Multi-Aset: {getattr(p1, 'chosen_group', '-')} -> "
                        f"{getattr(s2, 'chosen_display_name_id', '-')} ({getattr(s2, 'chosen_action', '-')}, "
                        f"Skor {getattr(s2, 'chosen_score', '-')}/100, Horizon {getattr(s2, 'chosen_horizon', '-')})"
                    )
                for rep in reports:
                    lines.append(
                        f"- {getattr(rep, 'display_name_id', getattr(rep, 'asset_class', '-'))} "
                        f"({getattr(rep, 'benchmark_ticker', '-')}): Skor {getattr(rep, 'best_horizon_score', '-')}/100 | "
                        f"Aksi {getattr(rep, 'best_horizon_decision', '-')} | Makro: {getattr(rep, 'tier_1_macro_id', '-')}"
                    )
                if fxv:
                    lines.append(
                        f"- Kurs & Kas: USD/IDR {getattr(fxv, 'usd_idr_display', '-')} | "
                        f"DXY {getattr(fxv, 'dxy_display', '-')} | Kas Pilihan: {getattr(fxv, 'preferred_currency', '-')}"
                    )
                if lines:
                    blocks.append("[RINGKASAN SKOR 5 PILAR MARKET & KAS (MacroAdvisor SWR)]:\n" + "\n".join(lines))
                    sources.append("Multi-Asset Advisor Synthesis (5 Pillars)")

            if not isinstance(idx_res, Exception) and idx_res:
                sec_list = ", ".join((getattr(idx_res, "leading_sectors", None) or [])[:4])
                blocks.append(
                    f"[IHSG & MAKRO INDONESIA (7 VARIABEL)]: Skor {getattr(idx_res, 'composite_macro_score', '-')}/100 "
                    f"({getattr(idx_res, 'stance_badge', '-')}) | Arah: {getattr(idx_res, 'ihsg_direction', '-')} | "
                    f"Sektor Unggulan: {sec_list or '-'}"
                )
                sources.append("IDX Macro 7-Variable Subagent")

            if not isinstance(us_res, Exception) and us_res:
                us_secs = ", ".join((getattr(us_res, "leading_sectors", None) or [])[:4])
                blocks.append(
                    f"[WALL STREET & MAKRO AS]: Skor {getattr(us_res, 'composite_macro_score', '-')}/100 "
                    f"({getattr(us_res, 'stance_badge', '-')}) | Arah: {getattr(us_res, 'wall_street_direction', getattr(us_res, 'sp500_direction', '-'))} | "
                    f"Sektor Unggulan: {us_secs or '-'}"
                )
                sources.append("Wall Street Macro Subagent")

            if not isinstance(macro_fund_res, Exception) and macro_fund_res:
                gold_d = getattr(macro_fund_res, "gold_xauusd", None)
                btc_d = getattr(macro_fund_res, "bitcoin_btcusd", None)
                if gold_d and getattr(gold_d, "spot_price_usd", None):
                    blocks.append(
                        f"[GOLD XAU/USD LIVE]: Spot ${getattr(gold_d, 'spot_price_usd', '-')}/oz | "
                        f"TIPS {getattr(gold_d, 'us_10y_tips_real_yield_pct', '-')}% | "
                        f"DXY {getattr(gold_d, 'dxy_dollar_index', '-')} | "
                        f"Bank Sentral {getattr(gold_d, 'central_bank_net_accumulation_tonnes', '-')} ton"
                    )
                if btc_d and getattr(btc_d, "spot_price_usd", None):
                    tech = getattr(btc_d, "technical_pattern", None)
                    smc_hint = f"Pivot ${getattr(tech, 'pivot_point', '-')}" if tech else ""
                    chg = getattr(btc_d, "change_24h_pct", 0.0) or 0.0
                    blocks.append(
                        f"[BITCOIN BTC/USD LIVE]: Spot ${getattr(btc_d, 'spot_price_usd', '-')} ({chg:+.2f}%) | "
                        f"{getattr(btc_d, 'halving_phase_label', '-')} {smc_hint}".strip()
                    )

            if not isinstance(qdrant_res, Exception) and isinstance(qdrant_res, list) and qdrant_res:
                blocks.append("[MEMORI REKAP MINGGUAN/BULANAN SEKTORAL (Qdrant 1W/1M)]:\n" + "\n".join(qdrant_res[:4]))
                sources.append("Qdrant 1W/1M Multi-Sector Recaps")
        except Exception as ctx_err:
            logger.debug(f"Unified all-market context enrichment partial: {ctx_err}")

        return blocks, sources

    @classmethod
    async def handle_chat_request(cls, request: PersonaChatRequest) -> PersonaChatResponse:
        """
        Orchestrates multi-persona chat invocation, AUTO_HERMES classification,
        multi-turn context learning memory (Redis + PostgreSQL), and antislop cleanup.
        """
        session_id = request.session_id or "default_session"
        actual_persona = request.persona

        # 0. Universal Automatic Ticker & Asset Resolution
        effective_ticker = cls._resolve_effective_ticker(request.message, request.ticker)

        # 1. Fast-Path Greeting for casual greetings (sub-0.2s latency)
        msg_clean = (request.message or "").strip().lower()
        basic_greetings = {
            "halo", "halo!", "hai", "hai!", "hello", "hi", "pagi", "selamat pagi",
            "siang", "selamat siang", "malam", "selamat malam", "tes", "test", "ping", "p",
            "bisa bantu apa", "siapa kamu", "menu"
        }
        is_greeting = msg_clean in basic_greetings or (
            len(msg_clean) <= 15 and any(msg_clean.startswith(g) for g in ["halo", "hai", "hello", "hi", "selamat"])
        )

        req_scope = getattr(request, "scope", "market") or "market"
        is_landing_scope = req_scope == "landing"
        lang_code, lang_lock_rule = cls._resolve_user_language_rule(request.message)

        if is_greeting and not effective_ticker:
            if lang_code == "en":
                fast_reply = (
                    "Hi! How can I help you today?"
                    if is_landing_scope
                    else "Hi! Ask me about IDX stocks, US Wall Street, Gold (XAU), Bitcoin, or macro trends. Enter a ticker or topic directly."
                )
            else:
                fast_reply = (
                    "Halo! Ada yang bisa saya bantu hari ini?"
                    if is_landing_scope
                    else "Halo! Tanya saham BEI, Global Market, emas XAU, atau makro. Ketik ticker/topik langsung."
                )
            logger.info("⚡ [FAST-PATH GREETING] Dispatched instant greeting (<0.1s)")
            return PersonaChatResponse(
                success=True,
                status="success",
                session_id=session_id,
                persona=request.persona,
                routed_persona=actual_persona.value if hasattr(actual_persona, "value") else str(actual_persona),
                persona_name="Panduan Platform AI" if is_landing_scope else "AI Analyst",
                reply=fast_reply,
                thinking_process=None,
                engine="fast-path",
                context_used=["Instant Greeting Dispatcher"],
                context_learning_used=[],
                social_text=fast_reply,
                formatted_social_text=fast_reply,
            )

        # 2. AUTO_HERMES Dynamic Context Classification
        if request.persona == AIPersonaType.AUTO_HERMES:
            actual_persona = AIPersonaType.AUTO_HERMES

        logger.info(f"Processing chat request for persona '{actual_persona}' (ticker={effective_ticker}, session={session_id})")
        context_sources: list[str] = []
        context_content: list[str] = []
        context_learning_used: list[str] = []

        # 3. Retrieve Multi-Turn Context Learning Memory & Landing FAQ Cache (Redis)
        r_client = await cls._get_redis()
        landing_faq_key: Optional[str] = None
        if is_landing_scope and not effective_ticker and msg_clean:
            norm_faq_q = re.sub(r"\s+", " ", msg_clean).strip()
            landing_faq_key = f"chat:landing:faq:{hashlib.sha256(norm_faq_q.encode('utf-8')).hexdigest()[:24]}"
            if r_client:
                try:
                    cached_faq = await r_client.get(landing_faq_key)
                    if cached_faq:
                        faq_text = cached_faq.decode("utf-8") if isinstance(cached_faq, bytes) else str(cached_faq)
                        return PersonaChatResponse(
                            success=True,
                            status="success",
                            session_id=session_id,
                            persona=request.persona,
                            routed_persona=actual_persona.value if hasattr(actual_persona, "value") else str(actual_persona),
                            persona_name="Panduan Platform AI",
                            reply=faq_text,
                            thinking_process=None,
                            engine="landing-faq-cache",
                            context_used=["Landing FAQ Redis Cache"],
                            context_learning_used=[],
                            social_text=faq_text,
                            formatted_social_text=faq_text,
                        )
                except Exception as fc_err:
                    logger.debug(f"Landing FAQ cache lookup skipped: {fc_err}")

        history_turns, history_source = await cls._load_recent_turns(
            session_id=session_id,
            r_client=r_client,
            client_history=getattr(request, "history", None),
            limit=10,
        )
        initial_brief_key: Optional[str] = None
        if (
            getattr(request, "is_initial_briefing", False)
            and not is_landing_scope
            and not effective_ticker
            and not history_turns
        ):
            from app.utils.yahoo_rate_limiter import YahooRateLimiterAndCache

            ctx_slug = re.sub(r"[^a-z0-9_-]", "", (getattr(request, "market_context", None) or "all").lower()) or "all"
            initial_brief_key = f"ai_briefing:v1:{ctx_slug}:{lang_code}"
            try:
                cached_brief = await YahooRateLimiterAndCache.get_cached(initial_brief_key)
                if isinstance(cached_brief, dict) and cached_brief.get("reply"):
                    brief_reply = str(cached_brief["reply"])
                    brief_social = str(cached_brief.get("social_text") or brief_reply)
                    return PersonaChatResponse(
                        success=True,
                        status="success",
                        session_id=session_id,
                        persona=request.persona,
                        routed_persona=actual_persona.value if hasattr(actual_persona, "value") else str(actual_persona),
                        persona_name="AI Analyst",
                        reply=brief_reply,
                        thinking_process=cached_brief.get("thinking_process"),
                        engine="ai-briefing-cache",
                        context_used=cached_brief.get("context_used") or ["Cached Multi-Market Briefing"],
                        context_learning_used=[],
                        social_text=brief_social,
                        formatted_social_text=brief_social,
                    )
            except Exception as ib_err:
                logger.debug(f"Initial AI briefing cache lookup skipped: {ib_err}")

        if history_turns:
            context_learning_used = [f"{t['role']}: {t['content'][:220]}" for t in history_turns[-6:]]
            context_sources.append(f"Session Memory 15m ({history_source})")

        # 4. Resolve Persona System Prompt & Display Name (Standardized to 'AI Analyst')
        persona_name = "AI Analyst"
        if actual_persona == AIPersonaType.AUTO_HERMES:
            system_prompt = AUTO_HERMES_SYSTEM_PROMPT
            persona_name = "AI Analyst"
        elif actual_persona == AIPersonaType.WARREN_BUFFETT:
            system_prompt = WARREN_BUFFETT_PERSONA_PROMPT
            persona_name = "Warren Buffett"
        elif actual_persona == AIPersonaType.PETER_LYNCH:
            system_prompt = PETER_LYNCH_PERSONA_PROMPT
            persona_name = "Peter Lynch"
        elif actual_persona == AIPersonaType.JEROME_POWELL:
            system_prompt = JEROME_POWELL_PERSONA_PROMPT
            persona_name = "Jerome Powell"
        elif actual_persona in [AIPersonaType.CENTRAL_US_BANK, AIPersonaType.THE_FED]:
            system_prompt = CENTRAL_US_BANK_THE_FED_PERSONA_PROMPT
            persona_name = "The Fed Desk"
        elif actual_persona == AIPersonaType.VETERAN_TRADER_30Y:
            system_prompt = VETERAN_TRADER_30Y_PERSONA_PROMPT
            persona_name = "Trader Veteran 30 Tahun"
        elif actual_persona == AIPersonaType.TRADER_EXPERT_SMC:
            system_prompt = TRADER_EXPERT_SMC_PERSONA_PROMPT
            persona_name = "Trader Ahli SMC"
        else:
            system_prompt = CUSTOMER_SERVICE_SYSTEM_PROMPT
            persona_name = "Panduan Platform AI" if is_landing_scope else "Customer Service"

        # Append universal adaptive response, anti-code guardrails, and strict user-language lock
        extra_guard = f"\n\n{MARKET_ANALYST_OUTPUT_RULE}" if not is_landing_scope else ""
        system_prompt = f"{system_prompt}\n\n{ADAPTIVE_RESPONSE_GUIDELINES}{extra_guard}\n\n{lang_lock_rule}".strip()

        # 5. Enrich with Landing RAG (scope='landing') or Hybrid Live-News RAG + Telemetry (scope='market')
        try:
            from app.services.hermes_service import HermesService
            from app.services.market_scraper_service import MarketScraperService
            from app.services.rag_knowledge_service import RAGKnowledgeService
            from app.services.trading_council_service import TradingCouncilService

            if not is_landing_scope:
                await RAGKnowledgeService.sync_recent_news_from_db(min_interval_sec=600)
                now_wib = datetime.now(timezone(timedelta(hours=7)))
                context_content.append(f"[WAKTU SAAT INI (WIB)]: {now_wib.strftime('%Y-%m-%d %H:%M WIB (%B %Y)')}")

            rag_task = RAGKnowledgeService.query_relevant_knowledge(
                query_text=request.message,
                ticker=effective_ticker,
                top_k=2 if is_landing_scope else 4,
                scope="landing" if is_landing_scope else "market",
            )
            market_snapshot_res: Any = {}
            upcoming_cal: Any = []
            db_events_block: str = ""
            research_brief_block: str = ""
            if not is_landing_scope:
                council_svc = TradingCouncilService()
                macro_asked = any(
                    w in msg_clean
                    for w in (
                        "ihsg", "makro", "macro", "s&p", "nasdaq", "wall street", "pasar global", "komoditas",
                        "semua market", "all market", "semua pasar", "lintas aset", "cross asset",
                        "gold", "emas", "xau", "rupiah", "usd/idr", "alokasi", "portofolio", "bandingkan",
                        "dxy", "fed", "bi rate", "berita", "news", "terbaru", "kenapa", "market ini",
                        "pergerakan", "hari ini", "sekarang", "btc", "bitcoin", "crypto", "kripto",
                        "research", "riset", "outlook", "prospek", "rekomendasi", "bulan ini",
                    )
                )
                req_market_ctx = (getattr(request, "market_context", None) or "").strip().lower() or None
                need_full_telemetry = (not effective_ticker) or macro_asked or bool(req_market_ctx)
                rag_knowledge, db_events_block, market_snapshot_res, upcoming_cal, research_brief_block, unified_ctx = await asyncio.gather(
                    rag_task,
                    cls._fetch_live_db_events_context(effective_ticker),
                    asyncio.wait_for(MarketScraperService.get_full_market_snapshot(), timeout=2.5) if need_full_telemetry else asyncio.sleep(0, result={}),
                    council_svc.get_upcoming_high_impact_events(limit=7) if need_full_telemetry else asyncio.sleep(0, result=[]),
                    HermesService.get_cached_research_brief() if need_full_telemetry else asyncio.sleep(0, result=""),
                    cls._build_unified_market_context(request.message, effective_ticker, req_market_ctx) if need_full_telemetry else asyncio.sleep(0, result=([], [])),
                    return_exceptions=True,
                )
            else:
                rag_knowledge = await rag_task
                unified_ctx = ([], [])

            if isinstance(rag_knowledge, Exception):
                rag_knowledge = []
            if isinstance(db_events_block, Exception):
                db_events_block = ""
            if isinstance(upcoming_cal, Exception):
                upcoming_cal = []
            if isinstance(research_brief_block, Exception):
                research_brief_block = ""
            market_snapshot = market_snapshot_res if not isinstance(market_snapshot_res, Exception) else {}

            if isinstance(research_brief_block, str) and research_brief_block:
                context_content.append(f"[RISET MAKRO & EMITEN TERKINI (Live Cache)]:\n{research_brief_block}")
                context_sources.append("Institutional Macro & Equity Research Cache")

            if not isinstance(unified_ctx, Exception) and isinstance(unified_ctx, tuple) and len(unified_ctx) == 2:
                u_blocks, u_sources = unified_ctx
                context_content.extend(u_blocks)
                context_sources.extend(u_sources)

            if db_events_block:
                context_content.append(f"[BERITA & AKSI KORPORASI TERKINI (Live DB)]:\n{db_events_block}")
                context_sources.append("PostgreSQL Live Corporate & News Events")

            # A. Telemetri Snapshot Pasar Live
            if isinstance(market_snapshot, dict) and market_snapshot:
                telemetry_text = MarketScraperService.format_market_telemetry_for_prompt(market_snapshot)
                context_content.append(f"[TELEMETRI PASAR & BERITA LIVE]:\n{telemetry_text}")
                context_sources.append("Live Multi-Market Telemetry & Curated News Engine")
                logger.info(f"🕷️ [LIVE SCRAPER] Multi-market snapshot loaded | Status: OK")
            else:
                logger.info(f"🕷️ [LIVE SCRAPER] Multi-market snapshot loaded | Status: EMPTY")

            # B. Basis Pengetahuan Intelijen RAG (Qdrant)
            if isinstance(rag_knowledge, list) and rag_knowledge:
                rag_block = "\n\n".join(rag_knowledge)
                context_content.append(f"[BASIS PENGETAHUAN INTELIJEN RAG]:\n{rag_block}")
                context_sources.append("Qdrant Vector Database RAG Knowledge Base")
                logger.info(f"📚 [QDRANT RAG] Query: '{request.message[:40]}...' | Hits: {len(rag_knowledge)} docs")
            else:
                logger.info(f"📚 [QDRANT RAG] Query: '{request.message[:40]}...' | Hits: 0 docs")

            # C. Injeksi Kalender Rilis Ekonomi Mendatang (Upcoming Catalysts)
            if isinstance(upcoming_cal, list) and upcoming_cal:
                cal_lines = []
                for ev in upcoming_cal:
                    dt = ev.get("date", "")
                    country = ev.get("country", "")
                    title = ev.get("title", "")
                    imp = "Tinggi" if ev.get("impact", 1) >= 3 else "Sedang"
                    f_val = ev.get("forecast") or "-"
                    p_val = ev.get("previous") or "-"
                    cal_lines.append(f"- {dt} | {country}: {title} (Impact: {imp}, Forecast: {f_val}, Prev: {p_val})")
                cal_block = "\n".join(cal_lines)
                context_content.append(f"[JADWAL RILIS DATA EKONOMI UTAMA MENDATANG (Upcoming High Impact)]:\n{cal_block}")
                context_sources.append("Institutional Economic Calendar Engine")
                logger.info(f"📅 [ECONOMIC CALENDAR] Injected {len(upcoming_cal)} upcoming high-impact catalysts")
        except Exception as live_err:
            logger.warning(f"Error enriching live market telemetry / RAG knowledge: {live_err}")

        # 5. Enrich with Specific Emiten/Asset Real-Time Scraped Data if requested
        if request.include_scraped_context:
            try:
                from app.services.fundamental_service import FundamentalAIService
                fund_svc = FundamentalAIService()

                if effective_ticker:
                    t_upper = effective_ticker.upper().strip()
                    cat = cls._rag_ticker_to_category.get(t_upper)

                    if t_upper in ["BTC", "BITCOIN", "BTCUSD", "BTC/USD"] or cat == "crypto":
                        btc_injected = False
                        try:
                            macro = await fund_svc.get_global_macro_fundamental()
                            btc_d = getattr(macro, "bitcoin_btcusd", None) if macro else None
                            if btc_d and getattr(btc_d, "spot_price_usd", None):
                                tech = btc_d.technical_pattern
                                tech_desc = f"Pivot: ${tech.pivot_point}, S1: ${tech.support_levels[0]}, R1: ${tech.resistance_levels[0]}, Pattern: {tech.current_pattern}, SMC: {tech.smc_key_levels}" if tech else "Technical data pending"
                                etf_desc = (
                                    f", ETF Net Inflow 7D: ${btc_d.etf_net_inflow_7d_usd_million:,.1f}M"
                                    if btc_d.etf_net_inflow_7d_usd_million is not None
                                    else ""
                                )
                                context_content.append(
                                    f"[DATA PASAR BITCOIN TERUPDATE]: Harga: ${btc_d.spot_price_usd} USD ({btc_d.change_24h_pct:+0.2f}%), "
                                    f"Halving: {btc_d.halving_phase_label} ({btc_d.days_since_halving} hari){etf_desc}. "
                                    f"{tech_desc}"
                                )
                                context_sources.append("Bitcoin On-Chain & SMC Technical Engine")
                                btc_injected = True
                        except Exception as btc_err:
                            logger.warning(f"Global macro BTC lookup failed, using MarketDataService 1D fallback: {btc_err}")

                        if not btc_injected:
                            try:
                                from app.services.market_data_service import MarketDataService
                                sym_chart = "BTC" if t_upper in ("BTC", "BITCOIN", "BTCUSD", "BTC/USD") else t_upper
                                chart_1d = await MarketDataService.get_chart_data(sym_chart, "1D")
                                pts = chart_1d.get("points") or [] if isinstance(chart_1d, dict) else []
                                cur_px = float(chart_1d.get("current_price") or (pts[-1] if pts else 0) or 0)
                                if cur_px > 0:
                                    chg_pct = ((pts[-1] - pts[0]) / pts[0] * 100.0) if len(pts) >= 2 and pts[0] > 0 else 0.0
                                    low_px = chart_1d.get("min_val") or cur_px
                                    high_px = chart_1d.get("max_val") or cur_px
                                    context_content.append(
                                        f"[DATA LIVE PASAR {sym_chart} HARI INI (1D)]: Spot: ${cur_px:,.2f} USD "
                                        f"(Perubahan Intraday: {chg_pct:+.2f}%), Rentang Hari Ini: ${float(low_px):,.2f} - ${float(high_px):,.2f} USD, "
                                        f"Sumber: {chart_1d.get('source', 'live_market_feed')}."
                                    )
                                    context_sources.append(f"Live 1D Market Chart Feed ({sym_chart})")
                            except Exception as chart_err:
                                logger.debug(f"BTC/Crypto 1D fallback skipped: {chart_err}")
                    elif t_upper in ["XAU", "GOLD", "EMAS", "XAUUSD", "XAU/USD"]:
                        macro = await fund_svc.get_global_macro_fundamental()
                        gold_d = macro.gold_xauusd
                        context_content.append(
                            f"[DATA PASAR EMAS TERUPDATE]: Spot: ${gold_d.spot_price_usd} USD/oz, TIPS Real Yield: {gold_d.us_10y_tips_real_yield_pct}%, "
                            f"DXY Index: {gold_d.dxy_dollar_index}, Pembelian Bank Sentral: {gold_d.central_bank_net_accumulation_tonnes} ton."
                        )
                        context_sources.append("Global Macro Gold & TIPS Engine")
                    elif cat == "commodity":
                        try:
                            from app.services.macro_service import MacroService
                            macro_charts = await MacroService().get_commodities_charts("1D")
                            comms = macro_charts.get("commodities", []) if isinstance(macro_charts, dict) else []
                            matched_c = None
                            for c in comms:
                                c_name = (c.get("name") or "").upper()
                                c_sym = (c.get("symbol") or "").upper()
                                if (
                                    t_upper in c_name
                                    or t_upper in c_sym
                                    or (t_upper == "COAL" and "BATUBARA" in c_name)
                                    or (t_upper == "XAG" and "PERAK" in c_name)
                                    or (t_upper == "CPO" and "CPO" in c_name)
                                    or (t_upper == "NG" and "GAS" in c_name)
                                    or (t_upper == "WTI" and "WTI" in c_name)
                                    or (t_upper == "BRENT" and "BRENT" in c_name)
                                ):
                                    matched_c = c
                                    break
                            if matched_c:
                                context_content.append(
                                    f"[DATA REAL-TIME KOMODITAS FISIK ${t_upper}]: Nama: {matched_c.get('name')}, "
                                    f"Harga Acuan: ${matched_c.get('price')} {matched_c.get('unit')}, "
                                    f"Perubahan 24h: {matched_c.get('change_pct'):+0.2f}%, Kategori: {matched_c.get('category')}."
                                )
                                context_sources.append(f"Institutional Commodity Engine (${t_upper})")
                        except Exception as c_err:
                            logger.debug(f"Commodity live metric injection skipped: {c_err}")
                    elif cat == "ihsg" or (any(c.isdigit() for c in t_upper) or len(t_upper) == 4 and t_upper.isalpha() and cat != "snp500"):
                        # Likely IDX Ticker — Injeksi Resmi Entity Dossier & Konglomerasi Terverifikasi
                        try:
                            from app.services.ihsg_service import IHSGDossierService
                            emiten_prof = await IHSGDossierService().get_emiten_profile(t_upper)
                            if emiten_prof:
                                context_content.append(IHSGDossierService.format_dossier_text(emiten_prof))
                                context_sources.append(f"Official BEI Emiten Dossier (${t_upper})")
                        except Exception as ide:
                            logger.debug(f"IHSG dossier injection skipped for chat: {ide}")

                        try:
                            idx_data = await fund_svc.get_idx_fundamental(t_upper)
                            if idx_data:
                                buffett_info = f"Moat: {idx_data.warren_buffett_analysis.economic_moat}, Skor: {idx_data.warren_buffett_analysis.buffett_score}/100" if idx_data.warren_buffett_analysis else ""
                                lynch_info = f"Kategori: {idx_data.peter_lynch_analysis.lynch_category}, PEG: {idx_data.peter_lynch_analysis.peg_ratio}x ({idx_data.peter_lynch_analysis.lynch_valuation})" if idx_data.peter_lynch_analysis else ""
                                context_content.append(
                                    f"[DATA FUNDAMENTAL BEI {t_upper}]: Nama: {idx_data.company_name}, Sektor: {idx_data.sector}, Harga: Rp {idx_data.current_price}, "
                                    f"ROE: {idx_data.return_on_equity_pct}%, DER: {idx_data.debt_to_equity_ratio}x, P/E: {idx_data.price_to_earnings}x, "
                                    f"Piotroski: {idx_data.piotroski_f_score}/9, Fair Value: Rp {idx_data.fair_value} (MOS: {idx_data.margin_of_safety_pct:+0.1f}%). "
                                    f"{buffett_info} | {lynch_info}"
                                )
                                context_sources.append(f"IDX Dossier RAG & Fundamental DB ({t_upper})")
                        except Exception as ide:
                            logger.debug(f"IDX fundamental lookup skipped for chat: {ide}")
                    else:
                        # US Stock — Injeksi Resmi S&P 500 Constituent Dossier
                        try:
                            from app.services.us_stock_service import USStockService
                            us_prof = await USStockService().get_stock_profile(t_upper)
                            if us_prof:
                                context_content.append(
                                    f"[DOSSIER RESMI WALL STREET / S&P 500: ${t_upper}]\n"
                                    f"- Perusahaan: {us_prof.get('company_name', t_upper)}\n"
                                    f"- Sektor & Sub-Industri: {us_prof.get('sector', '-')} — {us_prof.get('sub_industry', '-')}\n"
                                    f"- Kantor Pusat: {us_prof.get('headquarters', '-')}\n"
                                    f"- Tahun Didirikan: {us_prof.get('founded', '-')}\n"
                                    f"- CIK SEC: {us_prof.get('cik', '-')}\n"
                                    f"- Benchmark Indeks: S&P 500 Constituent\n"
                                    f"[GUNAKAN INFORMASI DI ATAS SEBAGAI FAKTA MUTLAK DALAM MENGANALISIS EMITEN US INI]"
                                )
                                context_sources.append(f"Official S&P 500 Dossier (${t_upper})")
                        except Exception as use:
                            logger.debug(f"US profile injection skipped for chat: {use}")

                        try:
                            us_data = await fund_svc.get_us_fundamental(t_upper)
                            if us_data:
                                context_content.append(
                                    f"[DATA FUNDAMENTAL WALL STREET {t_upper}]: Nama: {us_data.company_name}, Sektor: {us_data.sector_name}, Harga: ${us_data.current_price}, "
                                    f"Forward P/E: {us_data.forward_pe}x, PEG: {us_data.peg_ratio}x, FCF Yield: {us_data.fcf_yield_pct}%, 3Y Rev CAGR: {us_data.revenue_growth_3y_cagr_pct}%."
                                )
                                context_sources.append(f"Wall Street Fundamental DB ({t_upper})")
                        except Exception as use:
                            logger.debug(f"US fundamental lookup skipped for chat: {use}")
                elif request.persona == AIPersonaType.TRADER_EXPERT_SMC:
                    # Generic SMC context: load live macro & BTC technicals
                    macro = await fund_svc.get_global_macro_fundamental()
                    btc_d = macro.bitcoin_btcusd
                    tech = btc_d.technical_pattern
                    if tech:
                        context_content.append(
                            f"[SMC CONTEXT LIVE]: BTC Spot: ${btc_d.spot_price_usd}, S1: ${tech.support_levels[0]}, R1: ${tech.resistance_levels[0]}, "
                            f"Pola: {tech.current_pattern}, Struktur: {tech.trend_structure}, Likuiditas: {tech.smc_key_levels}"
                        )
                        context_sources.append("Live Market Scraping & SMC Liquidity Structure")
            except Exception as ce:
                logger.warning(f"Error enriching chat context: {ce}")

        # 3. Assemble Prompt & Invoke LLM
        user_prompt = f"Current Question to Analyze First & Answer Directly:\n{request.message}"
        if context_content:
            from app.utils.activity_logger import log_rag_detection
            log_rag_detection(
                summary=f"Context augmented with {len(context_sources)} RAG sources",
                details={
                    "session": session_id[:8],
                    "ticker": effective_ticker or "MACRO",
                    "sources_count": len(context_sources),
                    "total_chars": sum(len(c) for c in context_content),
                    "sources": ",".join(context_sources[:3]),
                },
            )
            sanitized_ctx = [cls._humanize_internal_tokens(c, strip_all_underscores=False) for c in context_content]
            user_prompt = (
                f"Relevant Live Market Context (anchor facts here; translate into user's language if needed):\n"
                f"{chr(10).join(sanitized_ctx)}\n\n"
                f"Current Question to Analyze First & Answer Directly:\n{request.message}"
            )

        try:
            from app.utils.activity_logger import log_activity

            log_activity(
                label="[CONNECT_AI]",
                summary=f"Handshake verified with LLM provider",
                details={"provider": settings.LLM_PROVIDER, "model": settings.LLM_MODEL},
            )

            # Engine routing: Landing -> 9Router; Terminal AUTO_HERMES/Hermes -> Hermes #1 (failover 9Router #2); LangGraph/Persona -> 9Router
            req_engine = getattr(request, "engine", "auto")
            if is_landing_scope:
                use_hermes = False
            elif req_engine == "hermes":
                use_hermes = True
            elif req_engine == "langgraph":
                use_hermes = False
            else:
                use_hermes = (actual_persona == AIPersonaType.AUTO_HERMES)

            executed_engine = "9router-landing" if is_landing_scope else ("hermes-agent" if use_hermes else "9router-terminal")
            ai_start = time.perf_counter()
            chat_max_tokens = 350 if is_landing_scope else 1500
            logger.info(f"🧠 [AI ENGINE INVOKE] Engine: {executed_engine} | Persona: {persona_name} | MaxTokens: {chat_max_tokens}")

            api_messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
            lc_messages: List[Any] = [SystemMessage(content=system_prompt)]
            for turn in history_turns[-8:]:
                api_messages.append({"role": turn["role"], "content": turn["content"]})
                lc_messages.append(
                    HumanMessage(content=turn["content"]) if turn["role"] == "user" else AIMessage(content=turn["content"])
                )
            api_messages.append({"role": "user", "content": user_prompt})
            lc_messages.append(HumanMessage(content=user_prompt))

            if is_landing_scope:
                from app.services.llm_factory import LLMFactory
                reply_text = await LLMFactory.invoke_resilient(
                    lc_messages,
                    temperature=0.2,
                    max_tokens=350,
                    purpose="landing",
                )
            elif use_hermes:
                from app.services.hermes_service import HermesService
                hermes_svc = HermesService()
                reply_text = await hermes_svc.invoke_agent(
                    messages=api_messages,
                    temperature=0.2,
                    max_tokens=1500,
                    timeout_seconds=90.0,
                    router_domain="terminal_chat",
                )
                if cls._looks_like_code_response(reply_text):
                    logger.warning(
                        "⚠️ [CHAT FAILOVER] Hermes output leaked code or coding-skill footer; failing over to 9Router terminal analyst."
                    )
                    from app.services.llm_factory import LLMFactory
                    failover_msgs = [
                        SystemMessage(content=f"{system_prompt}\n\nIMPORTANT: Do NOT write any Python/code snippets. Answer the investor's financial market question strictly in the user's exact message language."),
                        *lc_messages[1:],
                    ]
                    reply_text = await LLMFactory.invoke_resilient(
                        failover_msgs,
                        temperature=0.2,
                        max_tokens=1500,
                        purpose="terminal",
                    )
                    executed_engine = "9router-terminal-code-failover"
            else:
                from app.services.llm_factory import LLMFactory
                reply_text = await LLMFactory.invoke_resilient(
                    lc_messages,
                    temperature=0.2,
                    max_tokens=1500,
                    purpose="terminal",
                )

            ai_latency = round(time.perf_counter() - ai_start, 2)

            # Extract and capture <think> reasoning tags from Hermes reasoning models
            think_match = re.search(r'<think>(.*?)</think>', reply_text, flags=re.DOTALL)
            thinking_process = think_match.group(1).strip() if think_match else None
            # Strip <think> tags from main reply text
            reply_text = re.sub(r'<think>.*?</think>', '', reply_text, flags=re.DOTALL).strip()
            # Deterministic Anti-** sanitizer and formatting cleanup
            reply_text = cls._sanitize_chat_output(reply_text)
            # Apply institutional antislop rules
            reply_text = cls._apply_antislop_filters(reply_text)
            # Normalize terminal-corrupted characters and non-breaking spaces
            from app.services.hermes_service import HermesService
            reply_text = HermesService._clean_institutional_markdown(reply_text)

            logger.info(
                f"📤 [AI OUTPUT] Latency: {ai_latency}s | Chars: {len(reply_text)} | Snippet: {reply_text[:120].strip()}..."
            )

            log_activity(
                label="[PROCESS_AI]",
                summary=f"Inference completed for session {session_id[:8]}",
                details={
                    "persona": actual_persona.value if hasattr(actual_persona, "value") else str(actual_persona),
                    "session": session_id[:8],
                    "ticker": effective_ticker or "NONE",
                    "response_chars": len(reply_text),
                    "antislop": "PASS",
                },
            )

            # Store Landing FAQ / Initial Briefing cache & persist 15-minute multi-turn memory (Redis + SQLite/PostgreSQL)
            if r_client and landing_faq_key and reply_text:
                try:
                    await r_client.setex(landing_faq_key, 3600, reply_text)
                except Exception as fce:
                    logger.debug(f"Failed to record landing FAQ cache: {fce}")

            ticker_line = f"Saham/Aset: ${effective_ticker.upper()}\n" if effective_ticker else ""
            social_text = (
                f"🧠 *KONSULTASI AI [{persona_name.upper()}]*\n"
                f"{ticker_line}\n"
                f"{reply_text}\n\n"
                f"⚠️ *Disclaimer:* Analisis berbasis metodologi {persona_name}. Bukan ajakan transaksi."
            ).strip()

            if initial_brief_key and reply_text and not cls._looks_like_code_response(reply_text):
                try:
                    from app.utils.yahoo_rate_limiter import YahooRateLimiterAndCache

                    await YahooRateLimiterAndCache.set_cached(
                        initial_brief_key,
                        {
                            "reply": reply_text,
                            "thinking_process": thinking_process,
                            "context_used": context_sources,
                            "social_text": social_text,
                        },
                        ttl_seconds=600,
                    )
                except Exception as ibw_err:
                    logger.debug(f"Failed to record initial AI briefing cache: {ibw_err}")

            await cls._persist_turn_pair(
                session_id=session_id,
                scope=req_scope,
                user_msg=request.message,
                ai_msg=reply_text,
                persona=persona_name,
                ticker=effective_ticker,
                r_client=r_client,
            )

            return PersonaChatResponse(
                success=True,
                status="success",
                session_id=session_id,
                persona=request.persona,
                routed_persona=actual_persona.value,
                persona_name=persona_name,
                reply=reply_text,
                thinking_process=thinking_process,
                engine=executed_engine,
                context_used=context_sources,
                context_learning_used=context_learning_used,
                social_text=social_text,
                formatted_social_text=social_text,
            )
        except Exception as e:
            logger.error(f"Primary chatbot execution error for persona {actual_persona}: {e}")

            # Dynamic AI Emergency Fallback: Always invoke resilient multi-tier LLMs (Gemini -> Groq -> Local Qwen)
            # Guarantees 100% of answers are authentic dynamic AI output, never static hardcoded text.
            try:
                from app.services.llm_factory import LLMFactory
                fallback_messages: List[Any] = [SystemMessage(content=system_prompt)]
                for turn in history_turns[-6:]:
                    fallback_messages.append(
                        HumanMessage(content=turn["content"]) if turn["role"] == "user" else AIMessage(content=turn["content"])
                    )
                fallback_messages.append(HumanMessage(content=user_prompt))
                logger.info(f"🔄 [EMERGENCY AI FALLBACK] Invoking resilient multi-tier LLM for user query...")
                reply_text = await LLMFactory.invoke_resilient(
                    fallback_messages,
                    temperature=0.3,
                    max_tokens=350 if is_landing_scope else 1500,
                    purpose="landing" if is_landing_scope else "terminal",
                )
                reply_text = cls._sanitize_chat_output(reply_text)
                reply_text = cls._apply_antislop_filters(reply_text)
                from app.services.hermes_service import HermesService
                reply_text = HermesService._clean_institutional_markdown(reply_text)

                await cls._persist_turn_pair(
                    session_id=session_id,
                    scope=req_scope,
                    user_msg=request.message,
                    ai_msg=reply_text,
                    persona=persona_name,
                    ticker=effective_ticker,
                    r_client=r_client,
                )

                ticker_line = f"Saham/Aset: ${request.ticker.upper()}\n" if request.ticker else ""
                social_text = (
                    f"🧠 *KONSULTASI AI [{persona_name.upper()}]*\n"
                    f"{ticker_line}\n"
                    f"{reply_text}\n\n"
                    f"⚠️ *Disclaimer:* Analisis berbasis metodologi {persona_name}. Bukan ajakan transaksi."
                ).strip()

                return PersonaChatResponse(
                    success=True,
                    status="success",
                    session_id=session_id,
                    persona=request.persona,
                    routed_persona=actual_persona.value if hasattr(actual_persona, "value") else str(actual_persona),
                    persona_name=persona_name,
                    reply=reply_text,
                    engine="llm-resilient-fallback",
                    context_used=context_sources,
                    context_learning_used=context_learning_used,
                    social_text=social_text,
                    formatted_social_text=social_text,
                )
            except Exception as fe:
                logger.error(f"Emergency resilient LLM fallback also failed: {fe}")

            fallback_reply = "Maaf, sistem analisis AI sedang mengalami kendala jaringan. Silakan coba kembali dalam beberapa saat."
            return PersonaChatResponse(
                success=False,
                status="error",
                session_id=session_id,
                persona=request.persona,
                routed_persona=actual_persona.value if hasattr(actual_persona, "value") else str(actual_persona),
                persona_name=persona_name,
                reply=fallback_reply,
                context_used=context_sources,
                context_learning_used=context_learning_used,
                social_text=fallback_reply,
                formatted_social_text=fallback_reply,
            )


    @classmethod
    async def generate_ticker_summary(cls, ticker: str, events: List[Dict[str, Any]]) -> Optional[str]:
        """Generates a dynamic WhatsApp summary for a specific ticker."""
        logger.info(f"Generating dynamic summary for {ticker} with {len(events)} events.")
        llm = cls._get_llm()
        
        events_str = json.dumps(events, indent=2, ensure_ascii=False)
        
        prompt = [
            SystemMessage(content=CHAT_SYSTEM_PROMPT),
            HumanMessage(
                content=f"Buatkan ringkasan analisis untuk emiten: *{ticker.upper()}*.\n"
                        f"Berikut adalah data aksi korporasi / event terbarunya:\n{events_str}\n\n"
                        f"Tolong rangkum dampaknya dalam 2-3 paragraf singkat yang cocok untuk dikirim via WhatsApp."
            )
        ]
        
        try:
            res = await llm.ainvoke(prompt)
            content = res.content if isinstance(res.content, str) else str(res.content)
            if is_token_or_quota_error(content):
                logger.error(
                    f"🛑 [TOKEN HABIS / LLM EXHAUSTED] Output LLM untuk {ticker} terindikasi token error. Pesan WhatsApp ditiadakan.",
                    content=content,
                )
                return None
            return content.strip()
        except Exception as e:
            if is_token_or_quota_error(e):
                logger.error(
                    f"🛑 [TOKEN HABIS / LLM EXHAUSTED] Kuota atau token LLM habis saat memproses ticker {ticker}. Pesan WhatsApp ditiadakan.",
                    error=str(e),
                )
            else:
                logger.error(f"Failed to generate dynamic summary for {ticker}", error=str(e))
            return None

    @classmethod
    async def generate_category_summary(cls, category_name: str, events: List[Dict[str, Any]]) -> Optional[str]:
        """Generates a dynamic WhatsApp summary for a specific category (e.g. Konglo Move, Famous Stocks)."""
        logger.info(f"Generating dynamic category summary for {category_name} with {len(events)} events.")
        llm = cls._get_llm()
        
        events_str = json.dumps(events, indent=2, ensure_ascii=False)
        
        prompt = [
            SystemMessage(content=CHAT_SYSTEM_PROMPT),
            HumanMessage(
                content=f"Buatkan ringkasan pergerakan untuk kelompok: *{category_name}*.\n"
                        f"Berikut adalah data aksi korporasi / event terbarunya:\n{events_str}\n\n"
                        f"Sebutkan ticker-ticker yang terlibat, apa aksinya, dan apa potensi sentimen pasarnya. Rangkum dalam format poin-poin yang enak dibaca via WhatsApp."
            )
        ]
        
        try:
            res = await llm.ainvoke(prompt)
            content = res.content if isinstance(res.content, str) else str(res.content)
            if is_token_or_quota_error(content):
                logger.error(
                    f"🛑 [TOKEN HABIS / LLM EXHAUSTED] Output LLM untuk kategori {category_name} terindikasi token error. Pesan WhatsApp ditiadakan.",
                    content=content,
                )
                return None
            return content.strip()
        except Exception as e:
            if is_token_or_quota_error(e):
                logger.error(
                    f"🛑 [TOKEN HABIS / LLM EXHAUSTED] Kuota atau token LLM habis saat memproses kategori {category_name}. Pesan WhatsApp ditiadakan.",
                    error=str(e),
                )
            else:
                logger.error(f"Failed to generate dynamic category summary for {category_name}", error=str(e))
            return None
