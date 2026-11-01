import json
import pytest
from pathlib import Path
from app.scrapers.tradingview_news_scraper import TradingViewNewsScraper
from app.scrapers.yahoo_finance_scraper import YahooFinanceScraper
from app.services.sector_mapping import classify_document_to_sectors
from app.services.waha import WAHAClient
from app.utils.logger import get_logger

logger = get_logger("tests.tv_yf_caching")

TEST_TARGET_WA = "6285183071646"


@pytest.mark.asyncio
async def test_tradingview_caching():
    """
    Tests that TradingViewNewsScraper scrapes real-time headlines and saves them
    into backend/cache/tradingview_realtime_history.jsonl.
    """
    scraper = TradingViewNewsScraper()
    docs = await scraper.scrape()
    assert len(docs) > 0, "TradingView scraper should collect at least 1 document"

    cache_file = scraper.cache_dir / "tradingview_realtime_history.jsonl"
    assert cache_file.exists(), f"Cache file {cache_file} must exist"
    assert cache_file.stat().st_size > 0, "Cache file must not be empty"

    # Verify JSONL content integrity
    with open(cache_file, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
        assert len(lines) > 0
        last_record = json.loads(lines[-1])
        assert "ticker" in last_record
        assert "title" in last_record
        assert "source_name" in last_record
        assert last_record["source_name"] == "TRADINGVIEW_REALTIME"

    print(f"\n[OK] TradingView cache verified: {len(docs)} documents scraped, cache size: {cache_file.stat().st_size} bytes")


@pytest.mark.asyncio
async def test_yahoo_finance_caching():
    """
    Tests that YahooFinanceScraper fetches news across IDX, S&P 500, and commodities,
    and persists them into backend/cache/yahoo_finance_realtime_history.jsonl.
    """
    scraper = YahooFinanceScraper()
    docs = await scraper.scrape()
    assert len(docs) > 0, "Yahoo Finance scraper should collect at least 1 document"

    cache_file = scraper.cache_dir / "yahoo_finance_realtime_history.jsonl"
    assert cache_file.exists(), f"Cache file {cache_file} must exist"
    assert cache_file.stat().st_size > 0, "Cache file must not be empty"

    # Verify JSONL content integrity
    with open(cache_file, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
        assert len(lines) > 0
        last_record = json.loads(lines[-1])
        assert "ticker" in last_record
        assert "title" in last_record
        assert "source_name" in last_record
        assert last_record["source_name"] == "YAHOO_FINANCE_REALTIME"

    print(f"\n[OK] Yahoo Finance cache verified: {len(docs)} documents scraped, cache size: {cache_file.stat().st_size} bytes")


from app.services.sector_service import SectorIntelligenceService


@pytest.mark.asyncio
async def test_tradingview_ai_analysis_and_send():
    """
    Tests natural Indonesian market synthesis of a TradingView document and dispatches
    the executive briefing to WhatsApp recipient 6285183071646 without 'AI' or 'WAHA' tags.
    """
    scraper = TradingViewNewsScraper()
    docs = await scraper.scrape()
    assert len(docs) > 0, "TradingView scraper returned 0 docs"
    sample_doc = docs[0]

    # Generate natural dynamic market synthesis in Indonesian
    synthesis = await SectorIntelligenceService.generate_market_synthesis(
        doc=sample_doc,
        commodity_summary="",
        is_global=False,
    )

    tv_ticker = f"${sample_doc.ticker}" if sample_doc.ticker and sample_doc.ticker != "UNKNOWN" else "IHSG / Makro BEI"
    formatted_message = f"""🇮🇩 *[IDX-INTEL — ANALISIS PASAR & SEKTOR BEI]*
----------------------------------------
*Judul:* {sample_doc.title}
*Simbol/Ticker:* {tv_ticker}
*Sumber:* TradingView
*Tautan:* {sample_doc.source_url}

📊 *Sintesis & Prospek Pasar:*
{synthesis}

⚠️ Analisis berbasis data keterbukaan & pergerakan pasar — bersifat informasional, bukan saran finansial.""".strip()

    assert "WAHA" not in formatted_message, "Message must not mention WAHA"
    assert "Analisis AI" not in formatted_message, "Message must not mention 'Analisis AI'"

    waha = WAHAClient()
    success = await waha.send_text(TEST_TARGET_WA, formatted_message)
    assert success is True, f"Failed to dispatch TradingView natural alert to {TEST_TARGET_WA}"
    print(f"\n[OK] TradingView natural briefing dispatched successfully to WhatsApp {TEST_TARGET_WA}")


@pytest.mark.asyncio
async def test_yahoo_finance_ai_analysis_and_send():
    """
    Tests natural Indonesian market synthesis of a Yahoo Finance document, includes
    live 12-commodity movements (XAU, XAG, WTI, Brent, Coal, Nickel, Tin, etc.),
    and dispatches the executive briefing to WhatsApp recipient 6285183071646 without 'AI' or 'WAHA' tags.
    """
    scraper = YahooFinanceScraper()
    docs = await scraper.scrape()
    assert len(docs) > 0, "Yahoo Finance scraper returned 0 docs"
    sample_doc = docs[0]

    # Fetch live commodity price movements with Indonesian momentum labels
    commodity_summary = await SectorIntelligenceService.get_live_commodities_movement_id()

    # Generate natural dynamic market synthesis in Indonesian
    synthesis = await SectorIntelligenceService.generate_market_synthesis(
        doc=sample_doc,
        commodity_summary=commodity_summary,
        is_global=True,
    )

    yf_ticker = f"${sample_doc.ticker}" if sample_doc.ticker and sample_doc.ticker != "GLOBAL" else "Global Macro / Komoditas"
    formatted_message = f"""🇺🇸 *[US-INTEL — OUTLOOK MAKRO & KOMODITAS GLOBAL]*
----------------------------------------
*Judul:* {sample_doc.title}
*Simbol/Ticker:* {yf_ticker}
*Sumber:* Yahoo Finance
*Tautan:* {sample_doc.source_url}

{commodity_summary}

📊 *Sintesis & Prospek Pasar:*
{synthesis}""".strip()

    assert "WAHA" not in formatted_message, "Message must not mention WAHA"
    assert "Analisis AI" not in formatted_message, "Message must not mention 'Analisis AI'"
    assert "KOMODITAS" in formatted_message
    assert "Emas" in formatted_message

    waha = WAHAClient()
    success = await waha.send_text(TEST_TARGET_WA, formatted_message)
    assert success is True, f"Failed to dispatch Yahoo Finance natural alert to {TEST_TARGET_WA}"
    print(f"\n[OK] Yahoo Finance natural briefing dispatched successfully to WhatsApp {TEST_TARGET_WA}")

