import json
from langchain_core.messages import SystemMessage, HumanMessage
from app.agents.state import AgentState
from app.config import get_settings
from app.schemas.event_schema import EventClassificationResult
from app.services.llm_factory import LLMFactory
from app.services.prompt import CLASSIFIER_SYSTEM_PROMPT
from app.services.sector_mapping import GLOBAL_SOURCES, SP500_TAXONOMY
from app.utils.llm_circuit_breaker import LLMCircuitBreaker
from app.utils.logger import get_logger

logger = get_logger("agents.classifier")
settings = get_settings()


def _fallback_keyword_classify(ticker: str, title: str, text: str, is_us: bool = False) -> EventClassificationResult:
    """
    Deterministic keyword rule-based fallback classifier when API key is missing or testing.
    Adheres strictly to market isolation: Indonesian konglomerat rules are NEVER applied to US/Global news.
    """
    content_lower = f"{title} {text}".lower()

    # 0. SELL THE NEWS & RUMOR EXCLUSION (Applies to both US & IDX)
    sell_the_news_kws = [
        "sell the news", "sell on news", "priced in", "exit liquidity", "aksi ambil untung",
        "profit taking", "bantah isu", "klarifikasi bursa", "belum ada rencana definitif",
        "belum memiliki rencana", "tidak ada informasi material", "rumor beredar",
        "membantah kabar", "klarifikasi atas volatilitas",
    ]
    if any(kw in content_lower for kw in sell_the_news_kws):
        return EventClassificationResult(
            category="IRRELEVANT",
            event_nature="SELL_THE_NEWS",
            confidence_score=0.95,
            reasoning="Terdeteksi sentimen Sell the News, klarifikasi/bantahan manajemen, atau aksi ambil untung.",
        )

    if is_us:
        # === US / GLOBAL MARKET EVALUATION ===
        us_accum_kws = [
            "buyback", "share repurchase", "stake acquisition", "activist", "builds stake",
            "takes stake", "starboard", "berkshire", "buffett", "elliott management",
            "icahn", "cathie wood", "ark invest", "robotaxi", "strategic investment",
            "merger", "takeover", "tender offer", "institutional accumulation", "rate cut",
            "fed pivot", "cpi inflation", "earnings beat", "revenue surge", "price target",
            "upgrade", "outperform", "strategic stake", "blackrock", "vanguard", "spacex",
        ]
        if any(kw in content_lower for kw in us_accum_kws):
            nature = "BUYBACK" if any(x in content_lower for x in ["buyback", "share repurchase"]) else "BUY_BIG_FUND"
            return EventClassificationResult(
                category="SMART_MONEY_MOVE",
                event_nature=nature,
                confidence_score=0.90,
                reasoning="Deteksi pergerakan akumulasi strategis / katalis makro pasar saham AS dan global.",
            )
        return EventClassificationResult(
            category="IRRELEVANT",
            event_nature="ROUTINE_NOISE",
            confidence_score=0.95,
            reasoning="Berita pasar AS rutin tanpa indikasi akumulasi strategis atau katalis makro besar.",
        )

    # === INDONESIAN / IDX MARKET EVALUATION ===
    # 1. Loan collateral / share pledge exclusion (bukan akumulasi modal)
    pledge_kws = ["agunan saham", "gadai saham", "jaminan kredit", "risiko saham bakrie", "risiko membayangi"]
    if any(kw in content_lower for kw in pledge_kws) and not any(kw in content_lower for kw in ["crossing pasar negosiasi", "akuisisi", "injeksi aset", "tender offer", "pengambilalihan"]):
        return EventClassificationResult(
            category="IRRELEVANT",
            event_nature="ROUTINE_NOISE",
            confidence_score=0.95,
            reasoning="Berita terkait agunan/gadai saham atau risiko kredit perbankan tanpa aksi akumulasi modal.",
        )

    # 2. Regulatory scrutiny / inspection exclusion (pemeriksaan/penyelidikan bukan akumulasi konglomerat)
    reg_kws = [
        "pemeriksaan kejaksaan", "pemeriksaan kpk", "pemeriksaan polisi", "penyelidikan pidana",
        "klarifikasi bursa", "dugaan manipulasi", "sanksi ojk", "sanksi bursa", "jatah ipo", "kasus manipulasi"
    ]
    if any(kw in content_lower for kw in reg_kws) and not any(kw in content_lower for kw in ["crossing pasar negosiasi", "akuisisi", "injeksi aset", "tender offer", "pengambilalihan"]):
        return EventClassificationResult(
            category="IRRELEVANT",
            event_nature="ROUTINE_NOISE",
            confidence_score=0.95,
            reasoning="Berita terkait pemeriksaan atau penyelidikan regulator tanpa aksi transaksi modal nyata.",
        )

    # 3. Backdoor Listing keywords
    backdoor_kws = ["backdoor listing", "backdoor", "injeksi aset", "reverse takeover", "perusahaan cangkang", "dormant"]
    if any(kw in content_lower for kw in backdoor_kws):
        return EventClassificationResult(
            category="BACKDOOR_LISTING",
            event_nature="INJECT_ASSET",
            confidence_score=0.92,
            reasoning="Keyword-based detection of Backdoor Listing / Asset Injection.",
        )

    # 4. Fundamental & Financial Report keywords (Laporan Keuangan & Kinerja Positif)
    fundamental_kws = [
        "raih pendapatan", "pendapatan naik", "pendapatan melonjak", "kantongi laba",
        "cetak laba", "laba bersih naik", "laba melonjak", "kinerja keuangan positif",
        "laba bersih melesat", "balik untung", "torehkan laba", "pertumbuhan laba",
        "pertumbuhan pendapatan", "turnaround", "pembalikan rugi", "pendapatan tembus",
        "laba bersih tumbuh", "pendapatan rp", "laba rp"
    ]
    if any(kw in content_lower for kw in fundamental_kws):
        return EventClassificationResult(
            category="SURPRISE_FUNDAMENTAL",
            event_nature="TURNAROUND_STORY",
            confidence_score=0.92,
            reasoning="Deteksi pertumbuhan kinerja keuangan & pendapatan fundamental emiten.",
        )

    # 5. Konglo Move keywords (HANYA UNTUK IDX: Top 200 Konglomerat & Smart Money Accumulation)
    konglo_kws = [
        # Konglomerat & Grup Bisnis Besar
        "salim", "anthony salim", "indofood",
        "prajogo pangestu", "barito", "chandra asri", "bren", "petrindo",
        "bakrie", "bumi", "brms", "energi mega",
        "djarum", "hartono", "budi hartono", "michael hartono",
        "aguan", "agung sedayu", "pantai indah kapuk",
        "panin", "mukmin ali",
        "boy thohir", "garibaldi thohir", "adaro",
        "sukanto tanoto", "rge", "royal golden eagle",
        "hermanto tanoko", "tancorp", "avian", "cleo",
        "tahir", "mayapada",
        "sinarmas", "widjaja", "dssa",
        "medco", "panigoro", "arifin panigoro", "hilmi panigoro",
        "astra", "jardine", "united tractors",
        "lippo", "riady", "mochtar riady", "james riady",
        "ct corp", "chairul tanjung",
        "triputra", "teddy rachmat",
        "harum energy", "kiki barki",
        "saratoga", "sandiaga", "soeryadjaya",
        "mnc", "hary tanoe",
        "rajawali", "peter sondakh",
        "wilmar", "martua sitorus",
        "indika", "arsjad rasjid",
        "artha graha", "tomy winata",
        "happy hapsoro", "mach energy",
        # Smart Money & Aksi Korporasi Strategis
        "crossing pasar negosiasi", "pasar negosiasi", "private placement jumbo",
        "private placement", "akuisisi", "akuisisi psp", "pengendali baru",
        "pengambilalihan", "perubahan pengendali", "pemegang saham pengendali",
        "tender offer", "mandatory tender offer", "mto", "rights issue",
        "penambahan modal", "pmhmtd", "pmthmetd", "buyback saham", "share buyback",
        "smart money", "akumulasi strategis", "investasi strategis", "masuknya investor",
        "kepemilikan saham", "blok migas", "injeksi modal",
    ]
    if any(kw in content_lower for kw in konglo_kws):
        if any(x in content_lower for x in ["buyback saham", "share buyback"]):
            nature = "BUYBACK"
        elif any(x in content_lower for x in ["crossing pasar negosiasi", "pasar negosiasi", "dana pensiun", "sovereign"]):
            nature = "BUY_BIG_FUND"
        elif any(x in content_lower for x in ["akuisisi", "pengambilalihan", "merger"]):
            nature = "REAL_CORPORATE_ACTION"
        else:
            nature = "OWNER_MOVE"

        cat = "SMART_MONEY_MOVE" if is_us else "KONGLO_MOVE"
        return EventClassificationResult(
            category=cat,
            event_nature=nature,
            confidence_score=0.90,
            reasoning="Keyword-based detection of Top 200 Konglomerat / Smart Money accumulation.",
        )

    # 6. Otherwise IRRELEVANT
    return EventClassificationResult(
        category="IRRELEVANT",
        event_nature="ROUTINE_NOISE",
        confidence_score=0.95,
        reasoning="Does not contain Backdoor Listing or Top Konglomerat accumulation criteria.",
    )


async def classifier_node(state: AgentState) -> dict:
    """
    Classifier Node:
    Strictly categorizes news/announcement into BACKDOOR_LISTING, KONGLO_MOVE, or IRRELEVANT
    using Pydantic structured output with LLM.
    Identifies event nature and suppresses SELL_THE_NEWS with UNKNOWN label.
    """
    doc = state["document"]

    us_tickers = {t for info in SP500_TAXONOMY.values() for t in info.get("tickers", [])}
    is_us = (
        doc.source_name in GLOBAL_SOURCES
        or doc.source_name in ("YAHOO_FINANCE", "YAHOO_FINANCE_US")
        or doc.ticker.upper() in us_tickers
    )

    if not LLMFactory.is_purpose_available("broadcast"):
        res = _fallback_keyword_classify(doc.ticker, doc.title, doc.raw_text, is_us=is_us)
        rec_class = "UNKNOWN" if getattr(res, "event_nature", "") == "SELL_THE_NEWS" else None
        return {
            "category": res.category,
            "event_nature": getattr(res, "event_nature", "ROUTINE_NOISE"),
            "recommendation_class": rec_class,
            "confidence_score": res.confidence_score,
            "reasoning": res.reasoning,
        }

    try:
        if is_us:
            sys_prompt = (
                "You are an expert US Capital Market (Wall Street, S&P 500, NASDAQ, NYSE, The Fed) Intelligence Classifier.\n"
                "Classify the news into category and event_nature:\n"
                "- Categories: 'SMART_MONEY_MOVE' (Institutional accumulation, activist stakes, buybacks, strategic M&A, Fed catalysts), 'BACKDOOR_LISTING' (SPAC merger, reverse takeover), or 'IRRELEVANT' (routine noise, foreign non-US stocks, or SELL THE NEWS).\n"
                "- Event Natures: 'REAL_CORPORATE_ACTION', 'INJECT_ASSET', 'OWNER_MOVE', 'BUYBACK', 'TURNAROUND_STORY', 'BUY_BIG_FUND', 'SELL_THE_NEWS', or 'ROUTINE_NOISE'.\n"
                "CRITICAL 'SELL THE NEWS' RULE: If the news is post-rally distribution, exit liquidity, company denial, unbacked rumors, or priced-in sentiment, you MUST classify with category='IRRELEVANT' and event_nature='SELL_THE_NEWS'.\n"
                "CRITICAL: Non-US foreign stocks (European, Asian, LSE, TSX) MUST be classified strictly as 'IRRELEVANT'. DO NOT search for or attach Indonesian conglomerates."
            )
        else:
            sys_prompt = CLASSIFIER_SYSTEM_PROMPT

        sys_prompt = (
            f"{sys_prompt}\n\n"
            "Output STRICT JSON ONLY with keys: "
            '{"category": "...", "event_nature": "...", "confidence_score": 0.85, "reasoning": "..."}'
        )

        dossier_text = state.get("emiten_dossier")
        user_body = f"Ticker: {doc.ticker}\nTitle: {doc.title}\nSource: {doc.source_name}\n\n"
        if dossier_text:
            user_body += f"{dossier_text}\n\n"
        user_body += f"Content:\n{doc.raw_text[:2500]}"

        prompt_messages = [
            SystemMessage(content=sys_prompt),
            HumanMessage(content=user_body),
        ]

        raw_text = await LLMFactory.invoke_for_broadcast(prompt_messages, temperature=0.0, max_tokens=550)
        parsed = LLMFactory.extract_json_dict(raw_text)
        if not parsed:
            raise ValueError(f"Classifier returned non-JSON output: {raw_text[:120]}")
        result = EventClassificationResult.model_validate(parsed)
        LLMCircuitBreaker.record_success()
        category = result.category
        if not is_us and category == "SMART_MONEY_MOVE":
            category = "KONGLO_MOVE"
        elif is_us and category == "KONGLO_MOVE":
            category = "SMART_MONEY_MOVE"
        event_nature = getattr(result, "event_nature", "ROUTINE_NOISE")

        # Strict Sell-the-News rule: assign UNKNOWN label and suppress alerts
        if event_nature == "SELL_THE_NEWS":
            category = "IRRELEVANT"
            logger.info(
                "Event classified as SELL_THE_NEWS, assigning UNKNOWN label and suppressing alert",
                ticker=doc.ticker,
                title=doc.title,
            )
            return {
                "category": "IRRELEVANT",
                "event_nature": "SELL_THE_NEWS",
                "recommendation_class": "UNKNOWN",
                "confidence_score": result.confidence_score,
                "reasoning": result.reasoning or "Terdeteksi sentimen Sell the News / distribusi pasar.",
            }

        logger.info(
            "Event classified successfully",
            ticker=doc.ticker,
            category=category,
            event_nature=event_nature,
            confidence=result.confidence_score,
            is_us=is_us,
        )
        return {
            "category": category,
            "event_nature": event_nature,
            "confidence_score": result.confidence_score,
            "reasoning": result.reasoning,
        }
    except Exception as e:
        LLMCircuitBreaker.record_failure(str(e))
        logger.warning("LLM classifier failed, falling back to keyword rules", error=str(e))
        res = _fallback_keyword_classify(doc.ticker, doc.title, doc.raw_text, is_us=is_us)
        rec_class = "UNKNOWN" if getattr(res, "event_nature", "") == "SELL_THE_NEWS" else None
        return {
            "category": res.category,
            "event_nature": getattr(res, "event_nature", "ROUTINE_NOISE"),
            "recommendation_class": rec_class,
            "confidence_score": res.confidence_score,
            "reasoning": res.reasoning,
        }
