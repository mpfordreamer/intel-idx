import re
from typing import Any
from langchain_core.messages import SystemMessage, HumanMessage
from app.agents.state import AgentState
from app.config import get_settings
from app.schemas.event_schema import ExtractedEventData
from app.services.llm_factory import LLMFactory
from app.services.prompt import EXTRACTOR_SYSTEM_PROMPT
from app.services.sector_mapping import GLOBAL_SOURCES, SP500_TAXONOMY
from app.utils.llm_circuit_breaker import LLMCircuitBreaker
from app.utils.logger import get_logger

logger = get_logger("agents.extractor")
settings = get_settings()


def _fallback_regex_extract(title: str, text: str, is_us: bool = False) -> dict[str, Any]:
    """
    Regex fallback extractor for execution price, transaction value, action type, and market actors.
    Strictly isolated: Indonesian conglomerates are NEVER matched on US market news.
    Eliminates generic 'Corporate Action / Crossing' boilerplate.
    """
    content = f"{title}\n{text}"
    is_pledge_or_debt = bool(re.search(r"\b(?:agunan|gadai|pinjaman|kredit|utang|repo)\b", content, re.IGNORECASE))
    
    # Initialize default structure
    data: dict[str, Any] = {
        "action_type": "Perkembangan Pasar Strategis",
        "investor_or_group": None,
        "execution_price_idr": None,
        "transaction_value_idr": None,
        "ownership_percentage": None,
        "key_dates": {},
        "additional_metadata": {},
    }

    if is_us:
        # === US MARKET INSTITUTION & ACTOR DETECTION ===
        us_institutions = [
            ("Starboard Value / Investor Aktivis", r"\b(?:starboard)\b"),
            ("ARK Invest / Cathie Wood", r"\b(?:ark invest|cathie wood)\b"),
            ("Berkshire Hathaway / Warren Buffett", r"\b(?:berkshire|buffett)\b"),
            ("Elliott Management / Paul Singer", r"\b(?:elliott management|paul singer)\b"),
            ("Carl Icahn / Icahn Enterprises", r"\b(?:carl icahn|icahn enterprises)\b"),
            ("Pershing Square / Bill Ackman", r"\b(?:pershing square|bill ackman)\b"),
            ("BlackRock", r"\b(?:blackrock|larry fink)\b"),
            ("Vanguard", r"\b(?:vanguard)\b"),
            ("Citadel", r"\b(?:citadel|ken griffin)\b"),
            ("Bridgewater Associates", r"\b(?:bridgewater|ray dalio)\b"),
            ("Morgan Stanley", r"\b(?:morgan stanley)\b"),
            ("Goldman Sachs", r"\b(?:goldman sachs)\b"),
            ("J.P. Morgan", r"\b(?:j\.?p\.?\s*morgan)\b"),
            ("Federal Reserve / The Fed", r"\b(?:federal reserve|the fed|jerome powell|fomc)\b"),
        ]
        for group_name, pattern in us_institutions:
            if re.search(pattern, content, re.IGNORECASE):
                data["investor_or_group"] = group_name
                break

        # Dynamically determine US action type based on actual catalysts
        if re.search(r"\b(?:activist|starboard|takes stake|builds stake|stake in|buys stake)\b", content, re.IGNORECASE):
            data["action_type"] = "Akumulasi Saham oleh Investor Aktivis"
        elif re.search(r"\b(?:price target|target price|pins hopes|forecast|rating|upgrade|sees \$)\b", content, re.IGNORECASE):
            data["action_type"] = "Target Harga & Proyeksi Riset Pasar"
        elif re.search(r"\b(?:robotaxi|autonomous|breakthrough|spacex|ai)\b", content, re.IGNORECASE):
            data["action_type"] = "Inovasi Teknologi & Katalis Masa Depan"
        elif re.search(r"\b(?:buyback|share repurchase)\b", content, re.IGNORECASE):
            data["action_type"] = "Share Buyback / Buyback Saham"
        elif re.search(r"\b(?:acquisition|merger|takeover|acquires)\b", content, re.IGNORECASE):
            data["action_type"] = "M&A / Akuisisi Strategis"
        elif re.search(r"\b(?:fed|rate cut|interest rate|cpi|inflation|powell)\b", content, re.IGNORECASE):
            data["action_type"] = "Katalis Makroekonomi & The Fed"
        elif re.search(r"\b(?:earnings|revenue|profit|eps|quarterly)\b", content, re.IGNORECASE):
            data["action_type"] = "Kinerja Keuangan & Laba Kuartalan"
        else:
            data["action_type"] = "Katalis Pasar & Riset Emiten"

        return data

    # === INDONESIAN / IDX EVALUATION ===
    if is_pledge_or_debt:
        data["action_type"] = "Agunan Saham / Fasilitas Kredit"
    elif re.search(r"\b(?:akuisisi|pengambilalihan|pengendali baru)\b", content, re.IGNORECASE):
        data["action_type"] = "Akuisisi & Pengambilalihan PSP"
    elif re.search(r"\b(?:rights issue|pmhmtd|pmthmetd|private placement|penambahan modal)\b", content, re.IGNORECASE):
        data["action_type"] = "Penambahan Modal & Rights Issue"
    elif re.search(r"\b(?:buyback|pembelian kembali saham)\b", content, re.IGNORECASE):
        data["action_type"] = "Share Buyback / Pembelian Saham Kembali"
    elif re.search(r"\b(?:tender offer|mto)\b", content, re.IGNORECASE):
        data["action_type"] = "Mandatory Tender Offer (MTO)"
    elif re.search(r"\b(?:crossing|pasar negosiasi)\b", content, re.IGNORECASE):
        data["action_type"] = "Crossing Pasar Negosiasi"
    elif re.search(r"\b(?:laba bersih|turnaround|kinerja keuangan)\b", content, re.IGNORECASE):
        data["action_type"] = "Kinerja Keuangan & Laba Bersih"
    elif re.search(r"\b(?:kontrak|tender|proyek jumbo|joint venture)\b", content, re.IGNORECASE):
        data["action_type"] = "Proyek Jumbo & Kontrak Strategis"
    else:
        data["action_type"] = "Aksi Korporasi Strategis"

    # Detect Konglomerat name
    konglo_list = [
        ("Medco Group / Panigoro", r"\b(?:medco|panigoro|medc)\b"),
        ("Astra Group / Jardine", r"\b(?:astra|asii|untr)\b"),
        ("Grup Sinar Mas", r"\b(?:sinarmas|dssa|smart|widjaja)\b"),
        ("Grup Salim", r"\b(?:salim|mach energy|anthony salim|indofood)\b"),
        ("Grup Barito / Prajogo Pangestu", r"\b(?:prajogo|barito|chandra asri|bren|petrindo)\b"),
        ("Grup Bakrie", r"\b(?:bakrie|bumi|brms|energi mega)\b"),
        ("Grup Djarum / Hartono", r"\b(?:djarum|hartono|bbca|sarana menara)\b"),
        ("Agung Sedayu / Aguan", r"\b(?:aguan|agung sedayu|pantai indah kapuk)\b"),
        ("Panin Group", r"\b(?:panin|mukmin ali)\b"),
        ("Hermanto Tanoko / Tancorp", r"\b(?:hermanto tanoko|tancorp|avian|cleo)\b"),
        ("Boy Thohir / Adaro", r"\b(?:boy thohir|garibaldi thohir|adaro)\b"),
        ("Sukanto Tanoto / RGE", r"\b(?:sukanto tanoto|rge)\b"),
        ("Lippo Group", r"\b(?:lippo|riady)\b"),
        ("CT Corp / Chairul Tanjung", r"\b(?:ct corp|chairul tanjung)\b"),
        ("Saratoga / Sandiaga", r"\b(?:saratoga|sandiaga|soeryadjaya)\b"),
        ("Dato Sri Tahir / Mayapada", r"\b(?:tahir|mayapada)\b"),
    ]
    for group_name, pattern in konglo_list:
        m = re.search(pattern, content, re.IGNORECASE)
        if m:
            # Check surrounding context: do not extract if cited merely as a historical risk analogy
            start = max(0, m.start() - 35)
            end = min(len(content), m.end() + 35)
            surrounding = content[start:end].lower()
            if re.search(r"\b(?:risiko|kasus|seperti|membayangi|krisis)\b", surrounding):
                continue
            data["investor_or_group"] = group_name
            break

    # Price per share
    price_match = re.search(r"Rp\s*([\d\.\,]+)\s*(?:/|\s+per\s+)?saham", content, re.IGNORECASE)
    if price_match:
        try:
            raw_num = price_match.group(1).replace(".", "").replace(",", ".")
            data["execution_price_idr"] = float(raw_num)
        except Exception:
            pass

    # Transaction value in Triliun or Miliar
    tril_match = re.search(r"Rp\s*([\d\.\,]+)\s*Triliun", content, re.IGNORECASE)
    if tril_match:
        try:
            raw_num = tril_match.group(1).replace(",", ".")
            data["transaction_value_idr"] = float(raw_num) * 1_000_000_000_000
        except Exception:
            pass
    else:
        miliar_match = re.search(r"Rp\s*([\d\.\,]+)\s*Miliar", content, re.IGNORECASE)
        if miliar_match:
            try:
                raw_num = miliar_match.group(1).replace(",", ".")
                data["transaction_value_idr"] = float(raw_num) * 1_000_000_000
            except Exception:
                pass

    # Ownership percentage
    pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", content)
    if pct_match:
        try:
            data["ownership_percentage"] = float(pct_match.group(1))
        except Exception:
            pass

    return data


async def extractor_node(state: AgentState) -> dict:
    """
    Extractor Node:
    Extracts quantitative financial facts (execution price, transaction value, ownership %, investor group)
    using LLM structured output or regex fallback.
    """
    doc = state["document"]

    us_tickers = {t for info in SP500_TAXONOMY.values() for t in info.get("tickers", [])}
    is_us = (
        doc.source_name in GLOBAL_SOURCES
        or doc.source_name in ("YAHOO_FINANCE", "YAHOO_FINANCE_US")
        or doc.ticker.upper() in us_tickers
    )

    if not LLMFactory.is_purpose_available("broadcast"):
        return {"extracted_data": _fallback_regex_extract(doc.title, doc.raw_text, is_us=is_us)}

    try:
        if is_us:
            sys_prompt = (
                "You are a Quantitative Financial Fact Extractor for US and Global Financial Markets (Wall Street, S&P 500, NASDAQ, Commodities).\n"
                "Extract structured parameters into the ExtractedEventData schema:\n"
                "- action_type: e.g., 'Share Buyback', 'Institutional Accumulation', 'M&A Acquisition', 'Activist Stake', 'The Fed Macro Catalyst'\n"
                "- investor_or_group: Identify the specific US institution, activist investor, or company (e.g. Berkshire Hathaway, Elliott Management, Apple, Nvidia, The Fed). DO NOT extract Indonesian conglomerates.\n"
                "- ownership_percentage: Percentage of ownership acquired or held (float if mentioned)\n"
                "- execution_price_idr: null (unless explicitly in IDR, otherwise null)\n"
                "If not explicitly mentioned, leave null."
            )
        else:
            sys_prompt = EXTRACTOR_SYSTEM_PROMPT

        sys_prompt = (
            f"{sys_prompt}\n\n"
            "Output STRICT JSON ONLY with keys: action_type, investor_or_group, execution_price_idr, "
            "transaction_value_idr, ownership_percentage, key_dates, additional_metadata."
        )

        prompt_messages = [
            SystemMessage(content=sys_prompt),
            HumanMessage(
                content=f"Title: {doc.title}\nCategory: {state.get('category')}\n\nText:\n{doc.raw_text[:2000]}"
            ),
        ]
        raw_text = await LLMFactory.invoke_for_broadcast(prompt_messages, temperature=0.1, max_tokens=550)
        parsed = LLMFactory.extract_json_dict(raw_text)
        if not parsed:
            raise ValueError(f"Extractor returned non-JSON output: {raw_text[:120]}")
        res = ExtractedEventData.model_validate(parsed)
        LLMCircuitBreaker.record_success()
        return {"extracted_data": res.model_dump()}
    except Exception as e:
        LLMCircuitBreaker.record_failure(str(e))
        logger.warning("LLM extractor failed, using fallback regex extractor", error=str(e))
        return {"extracted_data": _fallback_regex_extract(doc.title, doc.raw_text, is_us=is_us)}
