import re
import random
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from app.agents.state import AgentState
from app.config import get_settings
from app.services.llm_factory import build_bifrost_streaming_kwargs
from app.services.prompt import IMPACT_SYSTEM_PROMPT
from app.services.sector_mapping import GLOBAL_SOURCES, SP500_TAXONOMY
from app.utils.llm_circuit_breaker import LLMCircuitBreaker
from app.utils.logger import get_logger

logger = get_logger("agents.impact")
settings = get_settings()


def _fallback_impact_analysis(
    ticker: str,
    category: str,
    extracted: dict | None,
    is_us: bool = False,
    title: str = "",
    raw_text: str = "",
) -> str:
    """Fallback crisp analytical summary in Indonesian synthesized dynamically from actual news catalysts."""
    content_lower = f"{title} {raw_text}".lower()
    investor = str(extracted.get("investor_or_group") or "investor institusi") if extracted else "investor institusi"
    clean_title = title.split(" - ")[0].split(" | ")[0].strip()

    if is_us:
        if ticker.upper() == "GLOBAL_MACRO":
            return (
                "Arah kebijakan moneter dan katalis makroekonomi ini menjadi penggerak utama likuiditas Wall Street, "
                "mempengaruhi biaya modal (cost of capital) serta dinamika rotasi sektor saham berkapitalisasi besar."
            )

        # 1. Activist Stake
        if re.search(r"\b(?:activist|starboard|stake|builds stake)\b", content_lower):
            inv_display = investor if investor != "investor institusi" else "investor aktivis"
            return (
                f"Masuknya {inv_display} pada ${ticker.upper()} membawa katalis positif bagi tata kelola emiten, "
                f"mendorong manajemen untuk fokus pada optimalisasi bisnis inti dan efisiensi biaya guna membuka nilai valuasi (value unlocking)."
            )

        # 2. Price Target / Cathie Wood / Analyst Forecast
        if re.search(r"\b(?:target|pins hopes|price target|pt|upgrade|sees \$)\b", content_lower):
            inv_display = investor if investor != "investor institusi" else "analis pasar modal"
            return (
                f"Proyeksi target harga dan riset dari {inv_display} memberikan dorongan sentimen bullish bagi ${ticker.upper()}. "
                f"Pelaku pasar mencermati kelayakan asumsi pertumbuhan jangka panjang dan katalis teknologi yang diproyeksikan."
            )

        # 3. Technology / Autonomous / Robotaxi
        if re.search(r"\b(?:robotaxi|autonomous|ai|breakthrough|spacex)\b", content_lower):
            return (
                f"Perkembangan inovasi teknologi otonom dan AI berpotensi menciptakan lini pendapatan bernilai margin tinggi bagi ${ticker.upper()}. "
                f"Pasar merespons positif komersialisasi teknologi ini sebagai penggerak pertumbuhan valuasi jangka panjang."
            )

        # 4. Share Buyback
        if re.search(r"\b(?:buyback|share repurchase)\b", content_lower):
            return (
                f"Langkah pembelian kembali saham (buyback) oleh ${ticker.upper()} mencerminkan kepercayaan manajemen terhadap nilai wajar perusahaan, "
                f"sekaligus menopang laba per saham (EPS) dan menjaga stabilitas harga saham di bursa."
            )

        # 5. M&A / Acquisition
        if re.search(r"\b(?:acquisition|merger|takeover|buys)\b", content_lower):
            return (
                f"Inisiatif M&A strategis pada ${ticker.upper()} memperkuat pangsa pasar dan skala operasional di industrinya. "
                f"Pelaku pasar mengantisipasi potensi sinergi bisnis serta kontribusi laba anorganik pasca-integrasi."
            )

        # 6. Earnings / Results
        if re.search(r"\b(?:earnings|revenue|profit|quarterly)\b", content_lower):
            return (
                f"Realisasi kinerja operasional kuartalan ${ticker.upper()} menjadi barometer kesehatan fundamental perusahaan, "
                f"mempengaruhi revisi target konsensus analis Wall Street terhadap proyeksi pertumbuhan mendatang."
            )

        # Contextual synthesis from title
        return (
            f"Rilis informasi pasar mengenai ${ticker.upper()} terkait '{clean_title}' menjadi fokus perhatian pelaku pasar. "
            f"Investor institusi mencermati perkembangan katalis ini terhadap konsensus estimasi laba dan sentimen sektor terkait."
        )

    # === INDONESIAN / IDX EVALUATION ===
    inv_display = str(extracted.get("investor_or_group")) if extracted and extracted.get("investor_or_group") else ""
    inv_clause = f" bersama {inv_display}" if inv_display else ""

    if category == "BACKDOOR_LISTING":
        return (
            f"Injeksi aset dan perubahan kegiatan usaha berpotensi mentransformasi prospek fundamental ${ticker.upper()} secara menyeluruh. "
            f"Dukungan permodalan strategis{inv_clause} membuka kepastian permodalan baru bagi ekspansi bisnis jangka panjang."
        )

    if re.search(r"\b(?:akuisisi|pengambilalihan|pengendali baru)\b", content_lower):
        return (
            f"Pengambilalihan saham dan masuknya pemegang saham pengendali baru{inv_clause} menjadi katalis re-rating fundamental bagi ${ticker.upper()}. "
            f"Pasar merespons positif potensi integrasi ekosistem bisnis dan penguatan struktur permodalan ke depan."
        )

    if re.search(r"\b(?:rights issue|pmhmtd|private placement|penambahan modal)\b", content_lower):
        return (
            f"Aksi penambahan modal ${ticker.upper()} memperkuat struktur neraca dan rasio likuiditas perseroan untuk ekspansi operasional, "
            f"didukung oleh komitmen investasi strategis dari pemegang saham utama."
        )

    if re.search(r"\b(?:buyback)\b", content_lower):
        return (
            f"Eksekusi share buyback oleh ${ticker.upper()} mencerminkan kas internal yang sehat serta keyakinan manajemen terhadap valuasi emiten di tengah dinamika pasar IHSG."
        )

    if re.search(r"\b(?:laba bersih|turnaround)\b", content_lower):
        return (
            f"Pertumbuhan laba bersih dan penguatan fundamental operasional ${ticker.upper()} mempertegas tren perbaikan kinerja perseroan, "
            f"memberikan bantalan valuasi yang lebih menarik bagi investor institusi."
        )

    return (
        f"Aksi korporasi strategis pada ${ticker.upper()} terkait '{clean_title}' menjadi perhatian pelaku pasar modal. "
        f"Investor mencermati rilis keterbukaan informasi definitif untuk mengukur arah arus dana institusi dan dampaknya terhadap valuasi saham."
    )


async def impact_node(state: AgentState) -> dict:
    """
    Impact Analysis Node:
    Generates a crisp 2-3 sentence financial & strategic impact summary in Indonesian.
    Enforces strict constraints forbidding generic boilerplate.
    """
    doc = state["document"]
    cat = state.get("category", "SMART_MONEY_MOVE")
    extracted = state.get("extracted_data", {})

    us_tickers = {t for info in SP500_TAXONOMY.values() for t in info.get("tickers", [])}
    is_us = (
        doc.source_name in GLOBAL_SOURCES
        or doc.source_name in ("YAHOO_FINANCE", "YAHOO_FINANCE_US")
        or doc.ticker.upper() in us_tickers
    )

    if not LLMCircuitBreaker.is_available():
        return {
            "impact_analysis": _fallback_impact_analysis(
                doc.ticker, cat, extracted, is_us=is_us, title=doc.title, raw_text=doc.raw_text
            )
        }

    try:
        # === CPU-Optimized Configuration ===
        llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            temperature=0,
            api_key=settings.ORCAROUTER_API_KEY,
            base_url=settings.LLM_MODEL_URL,
            timeout=600,
            max_retries=0,
            **build_bifrost_streaming_kwargs(settings.LLM_MODEL_URL),
        )

        if is_us:
            sys_prompt = (
                "You are an expert US Capital Market (Wall Street, S&P 500, NASDAQ, Global Macro) Financial Analyst.\n"
                "Provide a crisp 2-3 sentence strategic impact analysis in Bahasa Indonesia for this US market news or catalyst.\n"
                "CRITICAL INSTRUCTIONS:\n"
                "- Directly address the specific real-world event (e.g. activist stake, analyst target, robotaxi, earnings, M&A) described in the title and text.\n"
                "- STRICTLY FORBIDDEN to use generic templates like 'Aktivitas pasar strategis pada emiten bursa AS', 'teridentifikasi dalam Corporate Action / Crossing', or 'berpotensi mempengaruhi valuasi emiten serta dinamika likuiditas'.\n"
                "- DO NOT mention or attach Indonesian conglomerates."
            )
        else:
            sys_prompt = (
                f"{IMPACT_SYSTEM_PROMPT}\n"
                "CRITICAL: STRICTLY FORBIDDEN to use generic phrases like 'Aktivitas korporasi terdeteksi' or 'Informasi keterbukaan terdeteksi'. "
                "Analyze the SPECIFIC corporate event, company, numbers, and impact from the provided title and text."
            )

        prompt_messages = [
            SystemMessage(content=sys_prompt),
            HumanMessage(
                content=(
                    f"Ticker: {doc.ticker}\nCategory: {cat}\n"
                    f"Extracted Data: {extracted}\n\nNews Title: {doc.title}\nText:\n{doc.raw_text[:1500]}"
                )
            ),
        ]
        res = await llm.ainvoke(prompt_messages)
        LLMCircuitBreaker.record_success()
        content_str = res.content if isinstance(res.content, str) else str(res.content)
        return {"impact_analysis": content_str.strip()}
    except Exception as e:
        LLMCircuitBreaker.record_failure(str(e))
        logger.warning("LLM impact analysis failed, using dynamic fallback", error=str(e))
        return {
            "impact_analysis": _fallback_impact_analysis(
                doc.ticker, cat, extracted, is_us=is_us, title=doc.title, raw_text=doc.raw_text
            )
        }
