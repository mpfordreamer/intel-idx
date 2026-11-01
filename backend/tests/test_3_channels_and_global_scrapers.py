import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.scrapers.cnbc_global_scraper import CNBCGlobalScraper
from app.scrapers.tradingview_news_scraper import TradingViewNewsScraper
from app.scrapers.yahoo_finance_scraper import YahooFinanceScraper
from app.services.sector_mapping import (
    classify_document_to_sectors,
    SP500_TAXONOMY,
    COMMODITY_TAXONOMY,
    IDX_TAXONOMY,
)
from app.services.sector_service import SectorIntelligenceService
from app.config import get_settings


@pytest.fixture(scope="module")
def client():
    app = create_app()
    return TestClient(app)


@pytest.fixture(scope="module")
def sector_service():
    return SectorIntelligenceService()


def test_cnbc_global_scraper_and_cache():
    """Validates CNBC Global feeds and caching."""
    scraper = CNBCGlobalScraper()
    assert len(scraper.RSS_ENDPOINTS) >= 4
    cached = scraper.load_from_cache()
    # Cache was populated during isolated test
    assert isinstance(cached, list)
    for doc in cached[:10]:
        assert not doc.ticker.endswith(".JK")
        assert not doc.ticker.endswith(".ID")


def test_tradingview_scraper_no_idx():
    """Validates TradingView scraper operates without IDX contamination."""
    scraper = TradingViewNewsScraper()
    assert "lang=en" in scraper.HEADLINES_ENDPOINT_EN
    assert not hasattr(scraper, "HEADLINES_ENDPOINT_ID")
    cached = scraper.load_from_cache()
    assert isinstance(cached, list)
    for doc in cached[:10]:
        assert not doc.ticker.endswith(".JK")
        assert "IDX:" not in doc.ticker


def test_yahoo_finance_scraper_no_idx_and_high_yield_queries():
    """Validates Yahoo Finance scraper has 0% Indonesian tickers and includes all commodities."""
    scraper = YahooFinanceScraper()
    queries = scraper.SEARCH_QUERIES
    assert "SPY" in queries
    assert "NASDAQ" in queries
    assert "Gold" in queries
    assert "Copper" in queries
    assert "Nickel" in queries
    assert "Tin" in queries
    assert "CPO" in queries
    cached = scraper.load_from_cache()
    assert isinstance(cached, list)
    for doc in cached[:10]:
        assert not doc.ticker.endswith(".JK")


def test_us_etf_and_commodity_taxonomy_isolation():
    """Tests US-listed ETF detection and strict isolation between domestic and global sources."""
    # SPY US Benchmark ETF
    res_spy = classify_document_to_sectors("SPY surges to new record", "S&P 500 ETF rally", "SPY", "YAHOO_FINANCE_REALTIME")
    assert any(cat == "sp500" and k == "us_broad_market_etfs" for cat, k, _ in res_spy)
    assert not any(cat == "idx" for cat, _, _ in res_spy)

    # SMH Semiconductor ETF
    res_smh = classify_document_to_sectors("Semis chipmakers rally", "SMH gains 3%", "SMH", "CNBC_US")
    assert any(cat == "sp500" and k == "us_semiconductors" for cat, k, _ in res_smh)
    assert not any(cat == "idx" for cat, _, _ in res_smh)

    # GLD Gold ETF
    res_gld = classify_document_to_sectors("Gold tracks higher", "GLD safe haven bullion", "GLD", "YAHOO_FINANCE_REALTIME")
    assert any(cat == "commodity" and k == "gold_silver" for cat, k, _ in res_gld)

    # CPER Copper ETF
    res_cper = classify_document_to_sectors("Copper demand solid", "CPER copper fund", "CPER", "CNBC_US")
    assert any(cat == "commodity" and k == "copper" for cat, k, _ in res_cper)

    # BBCA Domestic Isolation
    res_bbca = classify_document_to_sectors("BBCA Cetak Laba Tertinggi", "Perbankan bertumbuh", "BBCA", "IDX_DISCLOSURE")
    assert res_bbca == [("idx", "financials", "Keuangan (Financials - Big Banks)")]


def test_prefixed_api_endpoints(client):
    """Verifies all new prefixed endpoints and OpenAPI clean tags."""
    # 1. IDX
    r_idx = client.get("/api/v1/idx/sectors")
    assert r_idx.status_code == 200
    assert len(r_idx.json().get("recommendations", [])) == 11

    # 2. US
    r_us = client.get("/api/v1/us/sectors")
    assert r_us.status_code == 200
    assert len(r_us.json().get("recommendations", [])) == 7

    # 3. Macro & Commodities (11 Physical Commodities + Bitcoin)
    r_macro = client.get("/api/v1/macro/commodities")
    assert r_macro.status_code == 200
    assert len(r_macro.json().get("recommendations", [])) == 12


def test_whatsapp_channels_configuration():
    """Verifies all 3 WhatsApp channels are properly configured in Settings."""
    settings = get_settings()
    assert settings.BROADCAST_CHAT_ID == "120363413148121187@g.us"
    assert settings.BROADCAST_CHAT_ID_SP500 == "120363433329604841@g.us"
    assert settings.BROADCAST_CHAT_ID_TERNAK_NEWS == "120363410893963015@g.us"


@pytest.mark.asyncio
async def test_3_whatsapp_channels_dispatch_and_simplified_format(sector_service):
    """
    Verifies live dispatch capability exclusively to the user's test phone number (6285183071646@c.us),
    and validates all format simplifications (Kevin Warsh, TOP MOMENTUM, US ETFs, Top Kenaikan/Penurunan, no [Class:], no (Skor:), no Top Picks).
    """
    TEST_PHONE = "6285183071646@c.us"

    recs_idx = [r for r in sector_service.get_latest_recommendations().recommendations if r.category == "idx"]
    recs_us = [r for r in sector_service.get_latest_recommendations().recommendations if r.category == "sp500"]
    recs_macro = [r for r in sector_service.get_latest_recommendations().recommendations if r.category == "commodity"]

    # 1. Format Validations
    idx_msg = sector_service.format_idx_wa_message(recs_idx)
    assert "[Class:" not in idx_msg
    assert "(Skor:" not in idx_msg
    assert "Top Picks:" not in idx_msg
    assert "Conviction:" in idx_msg
    assert "TOP MOMENTUM" in idx_msg
    assert any(action in idx_msg for action in ["BUY", "HOLD", "AVOID"])

    us_msg = sector_service.format_us_wa_message(recs_us)
    assert "[Class:" not in us_msg
    assert "(Skor:" not in us_msg
    assert "Top Picks:" not in us_msg
    assert "Conviction:" in us_msg
    assert any(action in us_msg for action in ["BUY", "HOLD", "AVOID"])

    live_body = await sector_service.get_live_commodities_movement_id()
    ternak_msg = sector_service.format_ternak_news_wa_message(recs_macro, live_comm_body=live_body)
    assert "[Class:" not in ternak_msg
    assert "(Skor:" not in ternak_msg
    assert "Top Picks:" not in ternak_msg
    assert "Conviction:" in ternak_msg
    assert "TOP MOMENTUM" in ternak_msg
    assert "Kevin Warsh" in ternak_msg
    assert "US ETF:" in ternak_msg
    assert "🛢 LIVE PERGERAKAN HARGA KOMODITAS DUNIA:" in ternak_msg
    assert "Emas:" in ternak_msg
    assert "Perak:" in ternak_msg
    assert "XAU" not in ternak_msg
    assert "XAG" not in ternak_msg
    assert "USD (" in ternak_msg
    assert "Rekomendasi Investasi:" in ternak_msg
    assert "Simbol Terdeteksi:" not in ternak_msg
    assert "(+" in ternak_msg or "(-" in ternak_msg
    assert any(action in ternak_msg for action in ["BUY", "HOLD", "AVOID"])
    assert "🔥 Top Kenaikan:" in ternak_msg
    assert "🔻 Top Penurunan:" in ternak_msg
    assert any(term in ternak_msg for term in ["Strong Buyer Momentum", "Moderate Buying Interest", "Consolidation Range", "Minor Seller Pressure", "Sellers In Control"])

    # 2. Live Dispatch to User's Test Phone Only
    ok1 = await sector_service.dispatch_idx_report(TEST_PHONE)
    assert ok1 is True

    ok2 = await sector_service.dispatch_us_report(TEST_PHONE)
    assert ok2 is True

    ok3 = await sector_service.dispatch_ternak_news_report(TEST_PHONE)
    assert ok3 is True
