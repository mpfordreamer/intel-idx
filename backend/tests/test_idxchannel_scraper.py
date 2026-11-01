import asyncio
from datetime import datetime, timezone, timedelta
from pathlib import Path
import pytest
import httpx

from app.schemas.event_schema import ScrapedRawDocument
from app.scrapers.idx_channel_scraper import IDXChannelScraper, WIB_TIMEZONE
from app.services.sector_mapping import extract_idx_ticker_from_text


MOCK_LISTING_HTML = """
<!DOCTYPE html>
<html>
<head><title>Market News - IDX Channel</title></head>
<body>
    <div class="container-news">
        <div class="bt-con">
            <div class="tab--content">
                <div class="title-capt">
                    <h2 class="list-berita-baru">
                        <a href="https://www.idxchannel.com/market-news/bri-bbri-siapkan-buyback-saham-rp1-triliun-hingga-januari-2027">
                            BRI (BBRI) Siapkan Buyback Saham Rp1 Triliun hingga Januari 2027
                        </a>
                    </h2>
                </div>
                <div class="headline-date">
                    <span class="mh-clock">22/10/2026 18:40 WIB</span>
                </div>
            </div>
        </div>
        <div class="bt-con">
            <div class="tab--content">
                <div class="title-capt">
                    <h2 class="list-berita-baru">
                        <a href="https://www.idxchannel.com/market-news/tempo-scan-tspc-umumkan-dividen-interim-rp33824-miliar">
                            Tempo Scan (TSPC) Umumkan Dividen Interim Rp338,24 Miliar
                        </a>
                    </h2>
                </div>
                <div class="headline-date">
                    <span class="mh-clock">22/10/2026 17:55 WIB</span>
                </div>
            </div>
        </div>
    </div>
</body>
</html>
"""

MOCK_AMP_HTML = """
<!doctype html>
<html ⚡>
<head><title>AMP News</title></head>
<body>
    <h1>BRI (BBRI) Siapkan Buyback Saham Rp1 Triliun hingga Januari 2027</h1>
    <span class="label_author">Rahmat Fiansyah 22/10/2026 18:40 WIB</span>
    <div class="article">
        <p>PT Bank Rakyat Indonesia (Persero) Tbk (BBRI) menyiapkan dana maksimal Rp1 triliun untuk melaksanakan share buyback.</p>
        <p>Aksi korporasi ini akan berlangsung hingga 21 Januari 2027 sebagai bagian dari kebijakan menjaga stabilitas pasar modal.</p>
    </div>
</body>
</html>
"""


def test_idxchannel_scraper_initialization():
    scraper = IDXChannelScraper()
    assert scraper.source_name == "IDXCHANNEL_MARKET_NEWS"
    assert "market-news" in scraper.LISTING_URL
    assert "amp/market-news" in scraper.AMP_BASE_URL


def test_parse_wib_datetime():
    scraper = IDXChannelScraper()
    raw = "22/10/2026 18:48 WIB"
    parsed_utc = scraper._parse_wib_datetime(raw)
    assert parsed_utc.tzinfo == timezone.utc
    assert parsed_utc.year == 2026
    assert parsed_utc.month == 10
    assert parsed_utc.day == 22
    assert parsed_utc.hour == 11
    assert parsed_utc.minute == 48

    # Fallback on empty or bad format
    fallback = scraper._parse_wib_datetime("")
    assert isinstance(fallback, datetime)
    assert fallback.tzinfo == timezone.utc


def test_extract_slug_from_url():
    scraper = IDXChannelScraper()
    url = "https://www.idxchannel.com/market-news/bri-bbri-siapkan-buyback-saham-rp1-triliun-hingga-januari-2027"
    slug = scraper._extract_slug_from_url(url)
    assert slug == "bri-bbri-siapkan-buyback-saham-rp1-triliun-hingga-januari-2027"


def test_parse_listing_cards():
    scraper = IDXChannelScraper()
    items = scraper._parse_listing(MOCK_LISTING_HTML)
    assert len(items) == 2
    assert items[0]["title"] == "BRI (BBRI) Siapkan Buyback Saham Rp1 Triliun hingga Januari 2027"
    assert items[0]["slug"] == "bri-bbri-siapkan-buyback-saham-rp1-triliun-hingga-januari-2027"
    assert items[0]["publication_date"].hour == 11  # 18:40 WIB = 11:40 UTC
    assert items[0]["publication_date"].minute == 40
    assert items[1]["slug"] == "tempo-scan-tspc-umumkan-dividen-interim-rp33824-miliar"


@pytest.mark.asyncio
async def test_hydrate_amp_article_mocked(monkeypatch):
    scraper = IDXChannelScraper()

    class MockResponse:
        status_code = 200
        text = MOCK_AMP_HTML

    async def mock_get(self, url, **kwargs):
        return MockResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    async with httpx.AsyncClient() as client:
        text = await scraper._hydrate_amp_article(client, "test-slug", "Fallback Title")

    assert "PT Bank Rakyat Indonesia (Persero) Tbk (BBRI)" in text
    assert "Aksi korporasi ini akan berlangsung" in text


def test_ticker_extraction_from_idxchannel_headlines():
    headlines = [
        ("BRI (BBRI) Siapkan Buyback Saham Rp1 Triliun", "BBRI"),
        ("Tempo Scan (TSPC) Umumkan Dividen Interim", "TSPC"),
        ("Bank Mandiri (BMRI) Kucurkan Dividen Rp50 Triliun", "BMRI"),
        ("Bakrie Plantations (UNSP) Dirikan Anak Usaha Baru", "UNSP"),
        ("Akuisisi Lima Data Center, Anak Usaha DSSA Perluas Infrastruktur", "DSSA"),
        ("Prima Globalindo (PPGL) Siapkan Saham Bonus", "PPGL"),
        ("CIMB Bantah Rencana Privatisasi Saham CIMB Niaga (BNGA)", "BNGA"),
    ]
    for title, expected in headlines:
        extracted = extract_idx_ticker_from_text(title=title)
        assert extracted == expected, f"Failed for {title}: got {extracted}, expected {expected}"


def test_cache_save_and_load(tmp_path, monkeypatch):
    scraper = IDXChannelScraper()
    # Point cache_dir to tmp_path for isolated unit test
    scraper.cache_dir = tmp_path

    doc1 = ScrapedRawDocument(
        ticker="BBRI",
        title="BRI Buyback Rp1 Triliun",
        source_url="https://www.idxchannel.com/market-news/bbri-buyback",
        publication_date=datetime.now(timezone.utc),
        raw_text="BRI Buyback detail paragraphs",
        source_name=scraper.source_name,
    )
    doc2 = ScrapedRawDocument(
        ticker="BMRI",
        title="Bank Mandiri Dividen",
        source_url="https://www.idxchannel.com/market-news/bmri-dividen",
        publication_date=datetime.now(timezone.utc),
        raw_text="BMRI Dividen detail paragraphs",
        source_name=scraper.source_name,
    )

    scraper.save_to_cache([doc1, doc2])

    cache_file = tmp_path / f"{scraper.source_name.lower()}_history.jsonl"
    assert cache_file.exists()

    loaded = scraper.load_from_cache()
    assert len(loaded) == 2
    assert loaded[0].ticker == "BBRI"
    assert loaded[1].ticker == "BMRI"
    assert loaded[0].source_name == "IDXCHANNEL_MARKET_NEWS"


@pytest.mark.asyncio
async def test_live_scrape_and_cache_population():
    """
    Live integration test: connects to https://www.idxchannel.com/market-news,
    extracts documents with AMP hydration, and verifies that the dedicated cache
    file in backend/cache/idxchannel_market_news_history.jsonl is created/appended.
    """
    scraper = IDXChannelScraper()
    docs = await scraper.scrape()
    assert isinstance(docs, list)
    assert len(docs) >= 5, f"Expected at least 5 market news articles, got {len(docs)}"

    for doc in docs[:3]:
        assert doc.source_name == "IDXCHANNEL_MARKET_NEWS"
        assert doc.source_url.startswith("https://www.idxchannel.com/market-news/")
        assert len(doc.raw_text) > 20
        assert isinstance(doc.publication_date, datetime)

    # Verify cache file in project backend/cache
    cache_file = Path(scraper.cache_dir) / f"{scraper.source_name.lower()}_history.jsonl"
    assert cache_file.exists(), f"Cache file {cache_file} was not created!"
    assert cache_file.stat().st_size > 0, f"Cache file {cache_file} is empty!"

    # Verify loading from cache
    cached_docs = scraper.load_from_cache()
    assert len(cached_docs) >= len(docs)
