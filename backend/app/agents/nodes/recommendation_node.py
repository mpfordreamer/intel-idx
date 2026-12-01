import json
import re
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from app.agents.state import AgentState
from app.config import get_settings
from app.repositories.event_repository import EventRepository
from app.services.llm_factory import build_bifrost_streaming_kwargs
from app.services.prompt import RECOMMENDATION_SYSTEM_PROMPT
from app.services.rating_engine import (
    calculate_objective_rating,
    sync_recommendation_with_rating,
    is_price_weakness,
)
from app.services.sector_mapping import GLOBAL_SOURCES, SP500_TAXONOMY, is_pure_us_alert
from app.utils.db_session import async_session_factory
from app.utils.llm_circuit_breaker import LLMCircuitBreaker
from app.utils.logger import get_logger

logger = get_logger("agents.recommendation")
settings = get_settings()

US_RECOMMENDATION_SYSTEM_PROMPT = """
You are an expert US Capital Markets (Wall Street, S&P 500, NASDAQ, NYSE) Investment Strategist.
Analyze the corporate catalyst or news event for this US stock to formulate a multi-horizon investment thesis.

Primary Stance Options (MUST PRESERVE EXACT UNDERSCORE NOTATION):
1. "STRONG_BUY_AKUMULASI": Aggressive accumulation, activist investor stake building (e.g. Starboard, Elliott), major institutional buying, or transformational acquisition.
2. "BUY": High-conviction catalyst, clear accretive corporate action, strong price target upside (e.g. ARK Invest), tech breakthrough (e.g. Robotaxi, autonomous, AI), or earnings beat.
3. "ACCUMULATE_ON_WEAKNESS": High quality company with attractive long-term valuation pulling back.
4. "MOMENTUM_BUY": High volume momentum or positive market-moving breakthrough.
5. "STRATEGIC_HOLD" / "HOLD_WATCH": Neutral corporate action, share buyback window, or awaiting official confirmation.
6. "WAIT_AND_SEE": High market uncertainty or pending earnings/regulatory clarity.
7. "AVOID" / "AVOID_HIGH_RISK": High debt distress, SEC/DOJ fraud investigation, or hostile divestment.

Output JSON format:
{
  "primary_stance": "HOLD_WATCH",
  "conviction_level": "HIGH",
  "dynamic_narrative": "A concise 2-3 sentence AI narrative in Bahasa Indonesia summarizing the EXACT real-world event (e.g. activist stake, price target, robotaxi, earnings) without boilerplate phrases.",
  "multi_horizon": {
    "short_term": "1-14 hari: Sentimen pasar dan respon harga saham jangka pendek",
    "medium_term": "1-3 bulan: Realisasi katalis bisnis dan kinerja keuangan per kuartal",
    "long_term": "6-12+ bulan: Valuasi fundamental dan pertumbuhan bisnis global"
  },
  "action_plan": "Panduan langkah taktis bagi investor"
}

CRITICAL CONSTRAINTS:
- NEVER use generic templates like 'teridentifikasi dalam Corporate Action / Crossing', 'Aktivitas pasar strategis pada emiten bursa AS', 'Aktivitas ini dianalisis untuk mengukur kesinambungan likuiditas pasar', or 'Pantau realisasi likuiditas pasar terlebih dahulu'.
- You MUST explicitly reference the ACTUAL news facts, figures, catalysts, and entities (e.g. Starboard taking a stake in Solstice, Cathie Wood / ARK $4,400 target on robotaxis & SpaceX merger, earnings results, etc.).
- DO NOT include Indonesian regulatory references (OJK, BEI) and DO NOT include invalidation_triggers.
""".strip()


def _raw_fallback_recommendation(
    category: str,
    extracted: dict | None,
    title: str,
    text: str,
    ticker: str = "",
    is_us: bool = False,
) -> dict:
    """
    Deterministic rule-based recommendation fallback synthesized dynamically from actual news content.
    Eliminates generic boilerplate phrases and tailors narratives to real catalysts ($TSLA, $SOLS, etc.).
    """
    content_lower = f"{title} {text}".lower()
    clean_title = title.split(" - ")[0].split(" | ")[0].strip()
    inv_name = str(extracted.get("investor_or_group")) if extracted and extracted.get("investor_or_group") else ""
    inv_str = f" melibatkan entitas {inv_name}" if inv_name else ""
    action_type = extracted.get("action_type") if extracted and extracted.get("action_type") else "keterbukaan informasi"

    if is_us:
        # === US / GLOBAL MARKET EVALUATION ===
        # 1. Activist Stake (e.g. Starboard in Solstice)
        if re.search(r"\b(?:activist|starboard|takes stake|builds stake|stake in|buys stake)\b", content_lower):
            actor = inv_name or "investor aktivis"
            return {
                "recommendation_class": "STRONG_BUY_AKUMULASI",
                "dynamic_narrative": (
                    f"Emiten bursa AS ${ticker.upper() if ticker else 'EMITEN'} menarik perhatian pasar setelah {actor} "
                    f"membangun kepemilikan saham strategis dan mendorong optimalisasi pada portofolio bisnis utama. "
                    f"Langkah keterlibatan pemegang saham aktivis ini berpotensi memicu efisiensi biaya dan re-rating valuasi perseroan."
                ),
                "multi_horizon": {
                    "short_term": "Pantau respon harga dan likuiditas pasar bursa AS atas rilis masuknya investor aktivis.",
                    "medium_term": "Cermati keterbukaan informasi terkait dialog strategis antara investor aktivis dan direksi.",
                    "long_term": "Evaluasi dampak restrukturisasi operasional dan fokus bisnis inti terhadap margin laba tahunan.",
                },
                "invalidation_triggers": [],
                "action_plan": f"Lakukan akumulasi bertahap memanfaatkan katalis perbaikan tata kelola dari {actor}.",
            }

        # 2. Price Target / Cathie Wood / ARK Invest / Analyst Upgrade
        if re.search(r"\b(?:price target|target price|pins hopes|forecast|rating|upgrade|sees \$|cathie wood|ark)\b", content_lower):
            analyst = inv_name or "analis pasar modal"
            rec = "BUY" if any(w in content_lower for w in ["upgrade", "bullish", "4,400", "surge", "beat"]) else "HOLD_WATCH"
            return {
                "recommendation_class": rec,
                "dynamic_narrative": (
                    f"Emiten bursa AS ${ticker.upper() if ticker else 'EMITEN'} menjadi fokus perhatian pasar menyusul rilis analisis riset "
                    f"dan proyeksi valuasi dari {analyst} yang menggarisbawahi potensi katalis pertumbuhan masa depan. "
                    f"Proyeksi ini mencerminkan optimisme terhadap model bisnis dan inovasi disrupsi perseroan."
                ),
                "multi_horizon": {
                    "short_term": "Cermati respon harga jangka pendek dan pergerakan volume merespons rilis target analis.",
                    "medium_term": "Evaluasi laporan keuangan kuartalan untuk menguji realisme laju monetisasi produk perseroan.",
                    "long_term": "Ukur pencapaian pangsa pasar dan penguatan posisi kompetitif global secara fundamental.",
                },
                "invalidation_triggers": [],
                "action_plan": "Pertimbangkan akumulasi bertahap pada area pullback teknikal." if rec == "BUY" else "Pantau konfirmasi volume transaksi dan rilis resmi kinerja emiten.",
            }

        # 3. Technology Breakthrough / Robotaxi / Autonomous / AI
        if re.search(r"\b(?:robotaxi|autonomous|ai|breakthrough|spacex)\b", content_lower):
            return {
                "recommendation_class": "BUY",
                "dynamic_narrative": (
                    f"Emiten bursa AS ${ticker.upper() if ticker else 'EMITEN'} mencatatkan katalis akselerasi inovasi teknologi otonom dan komersialisasi produk baru. "
                    f"Pengembangan ini diproyeksikan membuka lini pendapatan berkecepatan tinggi dengan margin yang ekspansif."
                ),
                "multi_horizon": {
                    "short_term": "Pantau volatilitas pasar menjelang pembuktian tonggak teknologi (technology milestone).",
                    "medium_term": "Cermati regulasi perizinan dan kesiapan uji coba komersial di pasar utama.",
                    "long_term": "Evaluasi kontribusi segmen bisnis baru terhadap diversifikasi arus kas perseroan.",
                },
                "invalidation_triggers": [],
                "action_plan": "Manfaatkan momentum inovasi teknologi dengan strategi entry bertahap.",
            }

        # 4. Share Buyback
        if re.search(r"\b(?:buyback|share repurchase)\b", content_lower):
            return {
                "recommendation_class": "BUY",
                "dynamic_narrative": (
                    f"Emiten bursa AS ${ticker.upper() if ticker else 'EMITEN'} mengumumkan program pembelian kembali saham (share buyback) "
                    f"guna mengoptimalkan struktur modal dan meningkatkan laba per saham (EPS) bagi pemegang saham."
                ),
                "multi_horizon": {
                    "short_term": "Pantau serapan likuiditas pasar selama jendela eksekusi buyback berjalan.",
                    "medium_term": "Perhatikan persentase realisasi anggaran buyback yang telah terserap pada laporan kuartalan.",
                    "long_term": "Dampak pengurangan jumlah saham beredar terhadap pertumbuhan valuasi jangka panjang.",
                },
                "invalidation_triggers": [],
                "action_plan": "Akumulasi bertahap di area support memanfaatkan bantalan likuiditas program buyback.",
            }

        # 5. M&A / Akuisisi
        if re.search(r"\b(?:acquisition|merger|takeover|buys|acquires)\b", content_lower):
            return {
                "recommendation_class": "BUY",
                "dynamic_narrative": (
                    f"Emiten bursa AS ${ticker.upper() if ticker else 'EMITEN'} mengeksekusi inisiatif M&A strategis guna memperluas skala bisnis "
                    f"dan memperkuat rantai pasok industri terkait."
                ),
                "multi_horizon": {
                    "short_term": "Pantau struktur pembiayaan transaksi dan valuasi aset yang diakuisisi.",
                    "medium_term": "Perhatikan proses persetujuan regulator pasar modal dan closing transaksi.",
                    "long_term": "Evaluasi integrasi operasional dan sinergi kontribusi laba pasca-akuisisi.",
                },
                "invalidation_triggers": [],
                "action_plan": "Pantau konfirmasi penyelesaian transaksi sebelum menambah eksposur portofolio.",
            }

        # 6. Default US News Contextual Synthesis
        return {
            "recommendation_class": "HOLD_WATCH",
            "dynamic_narrative": (
                f"Emiten bursa AS ${ticker.upper() if ticker else 'EMITEN'} menjadi fokus perhatian pasar menyusul kabar '{clean_title}'. "
                f"Pelaku pasar mencermati perkembangan katalis ini terhadap konsensus proyeksi kinerja dan sentimen sektor terkait."
            ),
            "multi_horizon": {
                "short_term": "Pantau pergerakan harga saham dan respon likuiditas Wall Street atas kabar terkini.",
                "medium_term": "Perhatikan konfirmasi rilis resmi perseroan serta pembaruan estimasi analis bursa AS.",
                "long_term": "Evaluasi dampak fundamental dan kesinambungan pertumbuhan laba tahunan perseroan.",
            },
            "invalidation_triggers": [],
            "action_plan": "Pantau konfirmasi rilis data pasar dan laporan keterbukaan informasi lebih lanjut.",
        }

    # === INDONESIAN / IDX EVALUATION ===
    konglo_keywords = [
        "salim", "prajogo", "barito", "bakrie", "djarum", "hartono",
        "aguan", "agung sedayu", "panin", "chandra asri", "boy thohir",
        "sukanto tanoto", "hermanto tanoko", "tahir", "sinarmas", "medco",
        "panigoro", "astra", "lippo", "ct corp", "saratoga", "mach energy",
    ]
    has_konglo = any(k in inv_name.lower() for k in konglo_keywords) or any(
        k in content_lower for k in konglo_keywords
    )

    avoid_keywords = [
        "gagal bayar", "wanprestasi", "sita aset", "pailit", "pkpu", "sanksi bursa", "sanksi ojk",
        "manipulasi harga", "manipulasi saham", "tindak pidana", "pemeriksaan kejaksaan",
        "pemeriksaan kpk", "pemeriksaan polisi", "penyelidikan pidana", "dugaan manipulasi", "kasus manipulasi"
    ]
    revenue_keywords = [
        "raih pendapatan", "pendapatan naik", "pendapatan melonjak", "cetak laba",
        "laba bersih naik", "laba melonjak", "kinerja keuangan positif", "pendapatan bertumbuh",
        "kantongi laba", "laba bersih melesat", "torehkan laba", "pertumbuhan laba", "pertumbuhan pendapatan",
        "pendapatan tembus", "laba bersih tumbuh", "pendapatan rp", "laba rp"
    ]
    is_revenue_positive = any(kw in content_lower for kw in revenue_keywords)
    transaction_keywords = [
        "crossing", "akuisisi", "takeover", "tender offer", "standby buyer",
        "pembelian saham", "rights issue", "injeksi aset", "penambahan modal",
        "pmthmetd", "private placement", "reverse takeover", "buyback"
    ]

    is_avoid = any(w in content_lower for w in avoid_keywords)
    # Fundamental Protection: Positive earnings & revenue growth reports must NOT trigger AVOID on routine audit terms
    if is_revenue_positive and not any(k in content_lower for k in ["gagal bayar", "wanprestasi", "pailit", "pkpu", "sanksi bursa", "sanksi ojk"]):
        is_avoid = False
    has_real_transaction = any(tk in content_lower for tk in transaction_keywords)

    if is_avoid:
        rec_class = "AVOID"
        dynamic_narrative = (
            f"Emiten ${ticker.upper() if ticker else 'EMITEN'} terindikasi menghadapi perhatian regulator atau isu risiko terkait '{clean_title}'. "
            f"Pelaku pasar diimbau menahan diri dan mengutamakan manajemen risiko hingga ada kepastian resmi."
        )
        action_plan = "Hindari entry baru (AVOID) dan pantau perkembangan investigasi regulator."
    elif category == "BACKDOOR_LISTING":
        rec_class = "STRONG_BUY_AKUMULASI" if has_konglo else "BUY"
        dynamic_narrative = (
            f"Emiten ${ticker.upper() if ticker else 'EMITEN'} terindikasi memproses aksi backdoor listing atau injeksi aset baru{inv_str}. "
            f"Transformasi kegiatan usaha ini berpotensi merombak fundamental perseroan secara signifikan."
        )
        action_plan = "Lakukan akumulasi bertahap dengan manajemen risiko terukur mengantisipasi transformasi fundamental perseroan."
    elif category in ("SMART_MONEY_MOVE", "KONGLO_MOVE") and has_konglo and has_real_transaction:
        rec_class = "STRONG_BUY_AKUMULASI"
        dynamic_narrative = (
            f"Emiten ${ticker.upper() if ticker else 'EMITEN'} mencatatkan manuver akumulasi modal strategis{inv_str}. "
            f"Masuknya smart money dan dukungan kelompok usaha besar menjadi sinyal positif penguatan ekosistem perseroan."
        )
        action_plan = "Lakukan akumulasi bertahap di area konsolidasi harga didukung oleh kehadiran smart money."
    elif category == "SURPRISE_FUNDAMENTAL" or is_revenue_positive:
        rec_class = "BUY"
        dynamic_narrative = (
            f"Pertumbuhan pendapatan dan penguatan fundamental operasional ${ticker.upper() if ticker else 'EMITEN'} "
            f"mempertegas tren perbaikan kinerja perseroan, memberikan bantalan valuasi yang lebih menarik bagi investor institusi."
        )
        action_plan = "Manfaatkan momentum perbaikan kinerja fundamental perseroan untuk akumulasi bertahap dengan horizon investasi menengah-panjang."
    elif has_real_transaction:
        if is_price_weakness(title=title, text=text):
            rec_class = "ACCUMULATE_ON_WEAKNESS"
            dynamic_narrative = (
                f"Emiten ${ticker.upper() if ticker else 'EMITEN'} teridentifikasi memproses {action_type}{inv_str}, "
                f"namun pergerakan harga saham jangka pendek sedang berada dalam fase penyesuaian atau koreksi sehat. "
                f"Kondisi pelemahan ini membuka peluang akumulasi bertahap bagi investor jangka panjang sebelum realisasi penuh katalis bisnis."
            )
            action_plan = "Jangan mengejar harga di pucuk; lakukan cicil beli bertahap (Buy on Weakness) saat harga menguji area support konsolidasi."
        else:
            rec_class = "BUY"
            dynamic_narrative = (
                f"Emiten ${ticker.upper() if ticker else 'EMITEN'} teridentifikasi mengeksekusi {action_type}{inv_str}. "
                f"Aksi korporasi ini memperkuat kapasitas permodalan dan kesiapan ekspansi perseroan di pasar domestik."
            )
            action_plan = "Lakukan akumulasi langsung di harga pasar dengan target valuasi bertahap mengikuti katalis pertumbuhan perseroan."
    else:
        rec_class = "HOLD_WATCH"
        dynamic_narrative = (
            f"Emiten ${ticker.upper() if ticker else 'EMITEN'} menarik perhatian bursa terkait publikasi '{clean_title}'{inv_str}. "
            f"Pelaku pasar mencermati kelanjutan perkembangan ini terhadap likuiditas perdagangan dan valuasi emiten."
        )
        action_plan = "Pantau konfirmasi data keterbukaan informasi lebih lanjut."

    return {
        "recommendation_class": rec_class,
        "multi_horizon": {
            "short_term": "Pantau volatilitas sesaat dan arah arus dana investor institusi di BEI.",
            "medium_term": "Perhatikan jadwal pelaksanaan aksi korporasi definitif dan rilis prospektus resmi.",
            "long_term": "Evaluasi dampak fundamental, pertumbuhan laba, dan penciptaan nilai pemegang saham tahunan.",
        },
        "invalidation_triggers": [
            "Penyelidikan berlanjut menjadi sanksi atau suspensi perdagangan oleh OJK / BEI.",
            "Terjadi wanprestasi, pembatalan aksi korporasi, atau pembalikan arah arus dana institusi.",
        ],
        "action_plan": action_plan,
        "dynamic_narrative": dynamic_narrative,
    }


def _fallback_recommendation(
    category: str,
    extracted: dict | None,
    title: str,
    text: str,
    ticker: str = "",
    is_us: bool = False,
) -> dict:
    """Computes fallback recommendation and enriches with objective 1-100 rating."""
    res = _raw_fallback_recommendation(category, extracted, title, text, ticker, is_us)
    score, tier, breakdown = calculate_objective_rating(
        category=category,
        event_nature=None,
        recommendation_class=res.get("recommendation_class"),
        extracted_data=extracted,
        title=title,
        text=text,
        is_us=is_us,
    )
    res["recommendation_class"] = sync_recommendation_with_rating(res.get("recommendation_class", "HOLD_WATCH"), score)
    res["rating_score"] = score
    res["rating_tier"] = tier
    res["rating_breakdown"] = breakdown
    return res


async def recommendation_node(state: AgentState) -> dict:
    """
    Enhanced Context-Aware Recommendation Engine Node:
    1. Fetches historical corporate actions for the emiten from PostgreSQL to understand continuity.
    2. Analyzes multi-horizon timeframes (short, medium, long term) and invalidation triggers.
    3. Produces 100% dynamic AI narrative without static bullet points.
    4. Strictly preserves underscore notation for recommendation classes.
    5. Omits invalidation triggers and Indonesian regulatory references for US market alerts.
    """
    doc = state["document"]
    cat = state.get("category", "SMART_MONEY_MOVE")
    extracted = state.get("extracted_data", {})

    us_tickers = {t for info in SP500_TAXONOMY.values() for t in info.get("tickers", [])}
    raw_is_us = (
        doc.source_name in GLOBAL_SOURCES
        or doc.source_name in ("YAHOO_FINANCE", "YAHOO_FINANCE_US")
        or doc.ticker.upper() in us_tickers
    )
    is_us = raw_is_us and is_pure_us_alert(
        ticker=doc.ticker,
        title=doc.title,
        raw_text=doc.raw_text or "",
        extracted_data=extracted,
    )

    # 1. Fetch up to 5 latest corporate events for this ticker from DB (only for IDX)
    history_context = ""
    if not is_us:
        try:
            async with async_session_factory() as session:
                repo = EventRepository(session)
                past_events = await repo.get_latest_by_ticker(doc.ticker, limit=5)
                if past_events:
                    history_lines = []
                    for pe in past_events:
                        pub_str = pe.publication_date.strftime("%Y-%m-%d") if pe.publication_date else "-"
                        history_lines.append(
                            f"- [{pub_str}] ({pe.event_type}) {pe.title} -> Stance: {pe.recommendation_class}"
                        )
                    history_context = "\n".join(history_lines)
        except Exception as e:
            logger.debug(f"Could not load historical events for {doc.ticker}: {e}")

    if not LLMCircuitBreaker.is_available():
        return _fallback_recommendation(cat, extracted, doc.title, doc.raw_text, doc.ticker, is_us=is_us)

    try:
        llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            temperature=0,
            api_key=settings.ORCAROUTER_API_KEY,
            base_url=settings.LLM_MODEL_URL,
            timeout=600,
            max_retries=0,
            **build_bifrost_streaming_kwargs(settings.LLM_MODEL_URL),
        )

        dossier_section = f"\n{state.get('emiten_dossier')}\n" if state.get("emiten_dossier") else ""

        user_content = (
            f"Ticker: {doc.ticker}\nCategory: {cat}\n"
            f"Investor/Group: {extracted.get('investor_or_group') if extracted else '-'}\n"
            f"Title: {doc.title}\n"
            f"{dossier_section}"
            f"Riwayat Aksi Korporasi Emiten Terdahulu (Historical Continuity):\n"
            f"{history_context if history_context else 'Belum ada data historis sebelumnya di database.'}\n\n"
            f"Raw Document Text:\n{doc.raw_text[:1200]}"
        )


        selected_prompt = US_RECOMMENDATION_SYSTEM_PROMPT if is_us else RECOMMENDATION_SYSTEM_PROMPT
        prompt_messages = [
            SystemMessage(content=selected_prompt),
            HumanMessage(content=user_content),
        ]

        res = await llm.ainvoke(prompt_messages)
        LLMCircuitBreaker.record_success()
        content_str = res.content.strip() if isinstance(res.content, str) else str(res.content).strip()

        # Try to parse JSON output
        parsed_json = None
        json_match = re.search(r"\{.*\}", content_str, re.DOTALL)
        if json_match:
            try:
                parsed_json = json.loads(json_match.group(0))
            except Exception:
                pass

        if parsed_json and isinstance(parsed_json, dict):
            rec_class = parsed_json.get("primary_stance", "").strip()
            multi_horizon = parsed_json.get("multi_horizon")
            invalidation_triggers = parsed_json.get("invalidation_triggers") if not is_us else []
            action_plan = parsed_json.get("action_plan")
            dynamic_narrative = parsed_json.get("dynamic_narrative")
        else:
            rec_class = content_str
            multi_horizon = None
            invalidation_triggers = None
            action_plan = None
            dynamic_narrative = None

        valid_classes = {
            "STRONG_BUY_AKUMULASI",
            "BUY",
            "ACCUMULATE_ON_WEAKNESS",
            "MOMENTUM_BUY",
            "STRATEGIC_HOLD",
            "HOLD_WATCH",
            "WAIT_AND_SEE",
            "AVOID",
            "AVOID_HIGH_RISK",
        }

        # Fallback if unparsable
        if rec_class not in valid_classes:
            fb = _fallback_recommendation(cat, extracted, doc.title, doc.raw_text, doc.ticker, is_us=is_us)
            rec_class = fb["recommendation_class"]
            if not multi_horizon:
                multi_horizon = fb["multi_horizon"]
            if not invalidation_triggers:
                invalidation_triggers = fb["invalidation_triggers"]
            if not action_plan:
                action_plan = fb["action_plan"]
            if not dynamic_narrative:
                dynamic_narrative = fb["dynamic_narrative"]

        # Centralized Objective Rating & Risk Guardrail Synchronization via rating_engine.py

        score, tier, breakdown = calculate_objective_rating(
            category=cat,
            event_nature=state.get("event_nature"),
            recommendation_class=rec_class,
            extracted_data=extracted,
            title=doc.title,
            text=doc.raw_text,
            is_us=is_us,
        )
        rec_class = sync_recommendation_with_rating(rec_class, score)

        return {
            "recommendation_class": rec_class,
            "multi_horizon": multi_horizon,
            "invalidation_triggers": [] if is_us else invalidation_triggers,
            "action_plan": action_plan,
            "dynamic_narrative": dynamic_narrative,
            "rating_score": score,
            "rating_tier": tier,
            "rating_breakdown": breakdown,
        }

    except Exception as e:
        LLMCircuitBreaker.record_failure(str(e))
        logger.warning("LLM recommendation engine failed, using rule-based fallback", error=str(e))
        return _fallback_recommendation(cat, extracted, doc.title, doc.raw_text, doc.ticker, is_us=is_us)
