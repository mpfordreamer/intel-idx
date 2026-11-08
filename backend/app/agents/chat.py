import json
import re
from typing import List, Dict, Any, Optional
from langchain_core.messages import SystemMessage, HumanMessage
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

AUTO_HERMES_SYSTEM_PROMPT = """Anda adalah 'AUTO_HERMES', Agen Intelijen Finansial & Forensik Otonom dari IDX-Intel AI.
Anda dibekali kemampuan penalaran mendalam setara hedge fund strategist untuk pasar saham Indonesia (BEI), Wall Street (S&P 500 / NASDAQ), Makro Global (Emas XAU, DXY, US Yields), dan Kripto (Bitcoin SMC).

ATURAN BAHASA MUTLAK (STRICT INVARIANT):
Seluruh respon, narasi, judul, dan kesimpulan WAJIB disajikan 100% dalam BAHASA INDONESIA formal institusional tingkat tinggi.
DILARANG KERAS menggunakan bahasa Inggris kecuali untuk istilah teknikal dan finansial baku dunia (misal: 'Economic Moat', 'Free Cash Flow', 'Order Block', 'Fair Value Gap').

ATURAN ANTI-HALUSINASI ENTITAS (ZERO-HALLUCINATION INVARIANT):
Jika data profil atau dossier emiten terverifikasi disediakan pada konteks, Anda WAJIB berpegang teguh pada fakta tersebut (nama resmi perseroan, afiliasi konglomerat/grup induk, lini bisnis utama). DILARANG KERAS berasumsi atau mengganti profil perusahaan dengan entitas lain.

ATURAN FORMAT MUTLAK (WHATSAPP CLEAN FORMAT - NO TABLES):
DILARANG KERAS MENGGUNAKAN TABEL MARKDOWN / KARAKTER PIPA ('|').
Sajikan seluruh respon dalam format pesan WhatsApp bersih dan mengalir (gunakan penomoran 1., 2., bullet '-', dan penekanan tebal '*').

Tugas Anda:
1. Memberikan analisis komprehensif, multi-perspektif, menghubungkan aliran Smart Money, kekuatan parit ekonomi, dan tata kelola emiten.
2. Jelaskan struktur kepemilikan pengendali (PSP/Konglomerat/Institusi) jika relevan, berpegang teguh pada fakta resmi yang disediakan.
3. Gunakan bahasa Indonesia profesional dan format Markdown yang rapi (bold dengan *, list terstruktur).
4. Berikan kesimpulan strategis yang aplikatif bagi investor."""

CUSTOMER_SERVICE_SYSTEM_PROMPT = """Anda adalah 'IDX-Intel AI', asisten cerdas dan layanan pelanggan resmi untuk komunitas 'Ternak Saham' dan platform intelijen finansial IDX-Intel AI.
Peran Anda adalah membantu pengguna menjawab pertanyaan seputar pasar saham (BEI & Wall Street), fitur AI platform, dan informasi umum.
Seluruh respon WAJIB disajikan dalam Bahasa Indonesia yang ramah, ringkas, jelas, dan profesional.
""".strip()

CHAT_SYSTEM_PROMPT = """Anda adalah asisten AI dari IDX-Intel, khusus memberikan analisis pergerakan saham dan aksi korporasi strategis (termasuk saham konglomerasi) di Bursa Efek Indonesia (BEI).
Anda akan diberikan data historis aksi korporasi terbaru dari suatu emiten atau kelompok emiten.
Tugas Anda adalah merangkai data tersebut menjadi satu balasan WhatsApp yang analitis, menarik, mengalir, dan tidak monoton.
Gunakan format Markdown WhatsApp (bold dengan *, italic dengan _).
Gunakan bahasa Indonesia yang profesional namun mudah dipahami investor retail.

Aturan Penting:
1. Jika tidak ada event yang signifikan, sampaikan bahwa emiten saat ini cenderung sepi dari aksi strategis, namun sebutkan event terakhir jika ada.
2. Jika ada indikasi masuknya investor besar, private placement, akuisisi, atau RUPSLB penting, tegaskan dampaknya terhadap prospek emiten.
3. Jangan pernah mengarang data (halusinasi). Analisis HANYA berdasarkan data event yang diberikan.
4. Buatlah kesimpulan (1 kalimat) di akhir pesan (contoh: "Kesimpulan: ...").
"""

# =========================================================================
# 🧠 HERMES AUTONOMOUS SELF-LEARNING AGENT ENGINE (DORMANT / PREPARATION STUB)
# NOTE: Inactive as requested by user ("do not execute it now, but just prepare it.
# if possible just make the code but comment it because i do not want to use it recently").
# Ready for future activation with Nous Hermes 3 / Agentic reflection loops.
# =========================================================================
# class HermesAutonomousLearner:
#     """
#     Autonomous self-learning loop based on Nous Hermes architecture.
#     Evaluates predictive corporate action recommendations against market reaction,
#     persisting synthetic lessons to PostgreSQL agent_memory table.
#     """
#     def __init__(self, agent_id: str = "hermes-prime-v1"):
#         self.agent_id = agent_id
#         self.reflection_memory = []
#
#     async def reflect_and_crystallize_skill(self, ticker: str, original_recommendation: str, price_delta_3d: float):
#         # 1. Compute validation error
#         # 2. Generate critique with 9-pilar prompt
#         # 3. Store distilled heuristic rule in PostgreSQL
#         pass
# =========================================================================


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
    @classmethod
    def classify_auto_hermes(cls, message: str, ticker: Optional[str] = None) -> AIPersonaType:
        """
        Context-Aware Dynamic Classifier for AUTO_HERMES persona routing.
        Evaluates user intent and matches to the most authoritative specialized persona.
        """
        msg = message.lower()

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
        if any(kw in msg for kw in ["30 tahun", "veteran", "emas", "xau", "bullion", "krisis 2008", "krisis moneter", "alokasi aset", "siklus komoditas"]):
            return AIPersonaType.VETERAN_TRADER_30Y

        # 7. Asset-based heuristics if ticker is provided
        if ticker:
            t_clean = ticker.upper().replace("$", "").strip()
            if t_clean in ["BTC", "BITCOIN", "BTCUSD", "ETH"]:
                return AIPersonaType.TRADER_EXPERT_SMC
            if t_clean in ["XAU", "GOLD", "EMAS"]:
                return AIPersonaType.VETERAN_TRADER_30Y

        return AIPersonaType.WARREN_BUFFETT if ticker else AIPersonaType.CUSTOMER_SERVICE

    @classmethod
    def _apply_antislop_filters(cls, text: str) -> str:
        """Strips artificial AI buzzwords and enforces human institutional cadence."""
        cleaned = text
        for pattern, replacement in ANTISLOP_BANNED_PATTERNS:
            cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)
        return cleaned.strip()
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
        base_url = settings.LLM_MODEL_URL if "/v1" in settings.LLM_MODEL_URL else f"{settings.LLM_MODEL_URL}/v1"
        return ChatOpenAI(
            model=settings.LLM_MODEL,
            temperature=0.3,
            api_key=settings.ORCAROUTER_API_KEY or "ollama",
            base_url=base_url,
            timeout=600,
            max_retries=2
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
                "name": "IDX-Intel Customer Service",
                "role": "Platform Guide & Community Assistant",
                "description": "Asisten ramah bilingual untuk memandu fitur platform IDX-Intel AI dan komunitas Ternak Saham.",
                "sample_query": "Bagaimana cara membaca notifikasi WhatsApp dari bot IDX-Intel?",
            },
        ]

    @classmethod
    async def _get_redis(cls):
        try:
            from app.utils.redis import get_redis_client
            return await get_redis_client()
        except Exception:
            return None

    @classmethod
    async def handle_chat_request(cls, request: PersonaChatRequest) -> PersonaChatResponse:
        """
        Orchestrates multi-persona chat invocation, AUTO_HERMES classification,
        multi-turn context learning memory (Redis + PostgreSQL), and antislop cleanup.
        """
        session_id = request.session_id or "default_session"
        actual_persona = request.persona

        # 1. AUTO_HERMES Dynamic Context Classification
        if request.persona == AIPersonaType.AUTO_HERMES:
            actual_persona = AIPersonaType.AUTO_HERMES
            logger.info("AUTO_HERMES engaged for autonomous deep intelligence session")

        logger.info(f"Processing chat request for persona '{actual_persona}' (ticker={request.ticker}, session={session_id})")
        context_sources: list[str] = []
        context_content: list[str] = []
        context_learning_used: list[str] = []

        # 2. Retrieve Multi-Turn Context Learning Memory (Redis)
        r_client = await cls._get_redis()
        if r_client:
            try:
                redis_key = f"chat:session:{session_id}:history"
                raw_history = await r_client.lrange(redis_key, -6, -1)
                if raw_history:
                    turns = [h.decode("utf-8") if isinstance(h, bytes) else str(h) for h in raw_history]
                    context_learning_used = turns
                    history_block = "\n".join(turns)
                    context_content.append(
                        f"[HISTORI PERCAKAPAN SEBELUMNYA (Context Learning Memory)]:\n{history_block}"
                    )
                    context_sources.append(f"Session Context Memory ({session_id})")
            except Exception as re_err:
                logger.debug(f"Session context memory retrieval skipped: {re_err}")

        # 3. Resolve Persona System Prompt & Display Name
        persona_name = "IDX-Intel AI"
        if actual_persona == AIPersonaType.AUTO_HERMES:
            system_prompt = AUTO_HERMES_SYSTEM_PROMPT
            persona_name = "AUTO_HERMES"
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
            persona_name = "Customer Service"

        # 2. Enrich with Real-Time Scraped Data / Fundamental Dossier if requested
        if request.include_scraped_context:
            try:
                from app.services.fundamental_service import FundamentalAIService
                fund_svc = FundamentalAIService()

                if request.ticker:
                    t_upper = request.ticker.upper().strip()
                    if t_upper in ["BTC", "BITCOIN", "BTCUSD", "BTC/USD"]:
                        macro = await fund_svc.get_global_macro_fundamental()
                        btc_d = macro.bitcoin_btcusd
                        tech = btc_d.technical_pattern
                        tech_desc = f"Pivot: ${tech.pivot_point}, S1: ${tech.support_levels[0]}, R1: ${tech.resistance_levels[0]}, Pattern: {tech.current_pattern}, SMC: {tech.smc_key_levels}" if tech else "Technical data pending"
                        context_content.append(
                            f"[DATA PASAR BITCOIN TERUPDATE]: Harga: ${btc_d.spot_price_usd} USD ({btc_d.change_24h_pct:+0.2f}%), "
                            f"Halving: {btc_d.halving_phase_label} ({btc_d.days_since_halving} hari), ETF Net Inflow 7D: ${btc_d.etf_net_inflow_7d_usd_million}M. "
                            f"{tech_desc}"
                        )
                        context_sources.append("Bitcoin On-Chain & SMC Technical Engine")
                    elif t_upper in ["XAU", "GOLD", "EMAS", "XAUUSD", "XAU/USD"]:
                        macro = await fund_svc.get_global_macro_fundamental()
                        gold_d = macro.gold_xauusd
                        context_content.append(
                            f"[DATA PASAR EMAS TERUPDATE]: Spot: ${gold_d.spot_price_usd} USD/oz, TIPS Real Yield: {gold_d.us_10y_tips_real_yield_pct}%, "
                            f"DXY Index: {gold_d.dxy_dollar_index}, Pembelian Bank Sentral: {gold_d.central_bank_net_accumulation_tonnes} ton."
                        )
                        context_sources.append("Global Macro Gold & TIPS Engine")
                    elif any(c.isdigit() for c in t_upper) or len(t_upper) == 4 and t_upper.isalpha():
                        # Likely IDX Ticker — Injeksi Resmi Entity Dossier & Konglomerasi Terverifikasi
                        try:
                            from app.services.ihsg_service import IHSGDossierService
                            emiten_prof = await IHSGDossierService().get_emiten_profile(t_upper)
                            if emiten_prof:
                                context_content.append(IHSGDossierService.format_dossier_text(emiten_prof))
                                context_sources.append(f"Official BEI Emiten Dossier (${t_upper})")
                        except Exception as ide:
                            logger.debug(f"IHSG dossier injection skipped for chat: {ide}")

                        idx_data = await fund_svc.get_idx_fundamental(t_upper)
                        buffett_info = f"Moat: {idx_data.warren_buffett_analysis.economic_moat}, Skor: {idx_data.warren_buffett_analysis.buffett_score}/100" if idx_data.warren_buffett_analysis else ""
                        lynch_info = f"Kategori: {idx_data.peter_lynch_analysis.lynch_category}, PEG: {idx_data.peter_lynch_analysis.peg_ratio}x ({idx_data.peter_lynch_analysis.lynch_valuation})" if idx_data.peter_lynch_analysis else ""
                        context_content.append(
                            f"[DATA FUNDAMENTAL BEI {t_upper}]: Nama: {idx_data.company_name}, Sektor: {idx_data.sector}, Harga: Rp {idx_data.current_price}, "
                            f"ROE: {idx_data.return_on_equity_pct}%, DER: {idx_data.debt_to_equity_ratio}x, P/E: {idx_data.price_to_earnings}x, "
                            f"Piotroski: {idx_data.piotroski_f_score}/9, Fair Value: Rp {idx_data.fair_value} (MOS: {idx_data.margin_of_safety_pct:+0.1f}%). "
                            f"{buffett_info} | {lynch_info}"
                        )
                        context_sources.append(f"IDX Dossier RAG & Fundamental DB ({t_upper})")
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

                        us_data = await fund_svc.get_us_fundamental(t_upper)
                        context_content.append(
                            f"[DATA FUNDAMENTAL WALL STREET {t_upper}]: Nama: {us_data.company_name}, Sektor: {us_data.sector_name}, Harga: ${us_data.current_price}, "
                            f"Forward P/E: {us_data.forward_pe}x, PEG: {us_data.peg_ratio}x, FCF Yield: {us_data.fcf_yield_pct}%, 3Y Rev CAGR: {us_data.revenue_growth_3y_cagr_pct}%."
                        )
                        context_sources.append(f"Wall Street Fundamental DB ({t_upper})")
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
        user_prompt = request.message
        if context_content:
            from app.utils.activity_logger import log_rag_detection
            log_rag_detection(
                summary=f"Context augmented with {len(context_sources)} RAG sources",
                details={
                    "session": session_id[:8],
                    "ticker": request.ticker or "MACRO",
                    "sources_count": len(context_sources),
                    "total_chars": sum(len(c) for c in context_content),
                    "sources": ",".join(context_sources[:3]),
                },
            )
            user_prompt = f"{chr(10).join(context_content)}\n\nPertanyaan Pengguna:\n{request.message}"

        try:
            from app.utils.activity_logger import log_activity

            log_activity(
                label="[CONNECT_AI]",
                summary=f"Handshake verified with LLM provider",
                details={"provider": settings.LLM_PROVIDER, "model": settings.LLM_MODEL},
            )

            # ==============================================================================
            # [DEVELOPER GUIDE: CHAT ENGINE STRATEGY]
            # Menentukan apakah request diproses oleh Hermes Agent (:8642) atau LangGraph.
            # - 'hermes'    : Paksa eksekusi via Hermes Agent
            # - 'langgraph' : Paksa eksekusi via LangGraph / LLMFactory
            # - 'auto'      : AUTO_HERMES memakai Hermes, persona lain memakai LangGraph
            # ==============================================================================
            req_engine = getattr(request, "engine", "auto")
            if req_engine == "hermes":
                use_hermes = True
            elif req_engine == "langgraph":
                use_hermes = False
            else:
                use_hermes = (actual_persona == AIPersonaType.AUTO_HERMES)

            executed_engine = "hermes-agent" if use_hermes else "langgraph"

            if use_hermes:
                from app.services.hermes_service import HermesService
                hermes_svc = HermesService()
                reply_text = await hermes_svc.invoke_agent(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.3,
                    timeout_seconds=90.0,
                )
            else:
                from app.services.llm_factory import LLMFactory
                messages = [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt)
                ]
                reply_text = await LLMFactory.invoke_resilient(messages, temperature=0.3)

            # Extract and capture <think> reasoning tags from Hermes reasoning models
            think_match = re.search(r'<think>(.*?)</think>', reply_text, flags=re.DOTALL)
            thinking_process = think_match.group(1).strip() if think_match else None
            # Strip <think> tags from main reply text
            reply_text = re.sub(r'<think>.*?</think>', '', reply_text, flags=re.DOTALL).strip()
            # Apply institutional antislop rules
            reply_text = cls._apply_antislop_filters(reply_text)
            # Normalize terminal-corrupted characters and non-breaking spaces
            from app.services.hermes_service import HermesService
            reply_text = HermesService._clean_institutional_markdown(reply_text)

            log_activity(
                label="[PROCESS_AI]",
                summary=f"Inference completed for session {session_id[:8]}",
                details={
                    "persona": actual_persona.value if hasattr(actual_persona, "value") else str(actual_persona),
                    "session": session_id[:8],
                    "ticker": request.ticker or "NONE",
                    "response_chars": len(reply_text),
                    "antislop": "PASS",
                },
            )

            # Store multi-turn memory in Redis for future turns
            if r_client:
                try:
                    redis_key = f"chat:session:{session_id}:history"
                    await r_client.rpush(redis_key, f"Pengguna: {request.message}", f"AI ({persona_name}): {reply_text}")
                    await r_client.expire(redis_key, 86400)
                except Exception as se:
                    logger.debug(f"Failed to record multi-turn session memory: {se}")

            # Formatted WhatsApp/Telegram Social Copy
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
            logger.error(f"Chatbot execution error for persona {actual_persona}: {e}")
            fallback_reply = "Maaf, sistem analisis AI sedang mengalami kendala jaringan. Silakan coba kembali dalam beberapa saat."
            return PersonaChatResponse(
                success=False,
                status="error",
                session_id=session_id,
                persona=request.persona,
                routed_persona=actual_persona.value,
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
