import pytest
from unittest.mock import AsyncMock, patch
from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.event_schema import ScrapedRawDocument
from app.schemas.sector_schema import SectorRecommendationItem
from app.scrapers.tradingview_news_scraper import TradingViewNewsScraper
from app.scrapers.yahoo_finance_scraper import YahooFinanceScraper
from app.services.sector_mapping import (
    classify_document_to_sectors,
    COMMODITY_TAXONOMY,
    SP500_TAXONOMY,
    IDX_TAXONOMY,
)
from app.services.sector_service import SectorIntelligenceService
from app.services.prompt import format_wa_alert_message


def test_classify_document_to_sectors_commodities():
    # 1. Tin / Timah
    matches = classify_document_to_sectors(
        title="Harga Timah Dunia Melejit Menembus USD 34.000",
        text="Emiten TINS memacu produksi smelter",
        ticker="TINS",
    )
    categories = [m[0] for m in matches]
    keys = [m[1] for m in matches]
    assert "commodity" in categories
    assert "tin" in keys

    # 2. Aluminium
    matches_alu = classify_document_to_sectors(
        title="Smelter Aluminium di Mempawah Mulai Uji Coba",
        text="Emiten INAI bersiap meningkatkan pasokan",
        ticker="INAI",
    )
    assert any(m[1] == "aluminium" for m in matches_alu)

    # 3. Gold & Silver
    matches_gold = classify_document_to_sectors(
        title="Harga Emas Antam Rekor Baru di Tengah Ketegangan Geopolitik",
        text="Investor memburu safe haven xauusd",
        ticker="ANTM",
    )
    assert any(m[1] == "gold_silver" for m in matches_gold)


def test_classify_document_to_sectors_sp500():
    # 1. Semiconductors
    matches_semi = classify_document_to_sectors(
        title="Nvidia Meluncurkan Chip AI Generasi Terbaru",
        text="Permintaan datacenter gpu melonjak",
        ticker="NVDA",
    )
    assert any(m[0] == "sp500" and m[1] == "us_semiconductors" for m in matches_semi)

    # 2. US Banks
    matches_banks = classify_document_to_sectors(
        title="Wall Street Banks Report Q3 Earnings Ahead of Estimates",
        text="JPMorgan and Goldman Sachs net interest income expands",
        ticker="JPM",
    )
    assert any(m[0] == "sp500" and m[1] == "us_financials" for m in matches_banks)


def test_classify_document_to_sectors_idx():
    matches_bank = classify_document_to_sectors(
        title="Kredit Perbankan Tumbuh Dobel Digit",
        text="Bank Mandiri dan BCA mencatatkan penurunan NPL",
        ticker="BBCA",
    )
    assert any(m[0] == "idx" and m[1] == "financials" for m in matches_bank)


def test_tradingview_scraper_parse():
    scraper = TradingViewNewsScraper()
    mock_payload = {
        "items": [
            {
                "title": "Siemens Energy AG ENR buys 1.10M shares in buyback window",
                "storyPath": "/news/tradingview-enr-123/",
                "published": 1729000000,
                "source": "Reuters",
                "relatedSymbols": [{"symbol": "NYSE:ENR"}],
            }
        ]
    }
    docs = scraper._parse_items(mock_payload)
    assert len(docs) == 1
    doc = docs[0]
    assert doc.ticker == "ENR"
    assert "https://www.tradingview.com/news/tradingview-enr-123/" == doc.source_url
    assert doc.source_name == "TRADINGVIEW_REALTIME"


def test_yahoo_finance_scraper_parse():
    scraper = YahooFinanceScraper()
    mock_payload = {
        "news": [
            {
                "title": "Wall Street rallies as S&P 500 hits new milestone",
                "link": "https://finance.yahoo.com/news/wall-street-rally-123.html",
                "providerPublishTime": 1729000000,
                "publisher": "Reuters",
                "relatedTickers": ["NVDA"],
            }
        ]
    }
    docs = scraper._parse_news(mock_payload)
    assert len(docs) == 1
    doc = docs[0]
    assert doc.ticker == "NVDA"
    assert "Reuters" in doc.raw_text
    assert doc.source_name == "YAHOO_FINANCE_REALTIME"


def test_sector_wa_message_formatting_preserves_underscores():
    service = SectorIntelligenceService()
    recs = [
        SectorRecommendationItem(
            sector_key="tin",
            sector_name="Timah (Tin)",
            category="commodity",
            stance="OVERWEIGHT",
            score=0.88,
            ai_analysis="Pengetatan kuota ekspor RKAB menopang reli harga timah global.",
            top_picks=["$TINS"],
            catalysts=["Defisit pasokan"],
            risk_factors=["Fluktuasi dolar"],
            news_count=3,
        ),
        SectorRecommendationItem(
            sector_key="us_semiconductors",
            sector_name="US Semiconductors & AI Hardware",
            category="sp500",
            stance="ACCUMULATE_ON_WEAKNESS",
            score=0.72,
            ai_analysis="Permintaan akselerator komputasi AI tetap ekspansif.",
            top_picks=["NVDA", "TSM"],
            catalysts=["Belanja modal hyperscaler"],
            risk_factors=["Restriksi ekspor"],
            news_count=5,
        ),
    ]

    sp500_msg = service.format_sp500_wa_message(recs)
    assert "[US-INTEL AI - WALL STREET & US ETFS]" in sp500_msg
    assert "[Class:" not in sp500_msg

    idx_recs = [
        SectorRecommendationItem(
            sector_key="financials",
            sector_name="Keuangan (Financials - Big Banks)",
            category="idx",
            stance="STRONG_BUY_AKUMULASI",  # type: ignore
            score=0.90,
            ai_analysis="Arus dana asing masuk ke bank berkapitalisasi besar.",
            top_picks=["$BBCA", "$BMRI"],
            catalysts=["Pertumbuhan kredit"],
            risk_factors=["Suku bunga acuan"],
            news_count=4,
        )
    ]
    idx_msg = service.format_idx_wa_message(idx_recs)
    assert "[IDX-INTEL AI]" in idx_msg
    assert "[Class:" not in idx_msg


def test_format_wa_alert_message_dynamic_ai_and_underscore():
    msg = format_wa_alert_message(
        ticker="BUMI",
        event_type="KONGLO_MOVE",
        title="Grup Salim dan Bakrie Konsolidasi Kepemilikan Saham BUMI",
        extracted_data={"action_type": "Private Placement", "investor_or_group": "Mach Energy (Grup Salim)"},
        impact_analysis="Restrukturisasi modal menuntaskan utang historis dan memperkuat arus kas.",
        recommendation_class="STRONG_BUY_AKUMULASI",
        source_url="https://idx.co.id/news/bumi",
        multi_horizon={
            "short_term": "Volatilitas tinggi menguji resisten psikologis.",
            "medium_term": "Menunggu konfirmasi RUPSLB.",
            "long_term": "Struktur utang sehat memperbesar potensi dividen.",
        },
        invalidation_triggers=["Gagal penyelesaian di KSEI", "Breakdown support kritis Rp 95"],
        action_plan="Akumulasi bertahap saat retest support.",
        dynamic_narrative="Konsorsium Mach Energy resmi mengeksekusi konsolidasi modal untuk memperkuat stabilitas operasional emiten.",
    )

    # 1. Clean non-technical headline without [Class: ] and without underscores
    assert "*🎯 Rekomendasi : STRONG BUY AKUMULASI*" in msg
    assert "[Class:" not in msg
    assert "STRONG BUY AKUMULASI" in msg

    # 2. Dynamic AI narrative must be present
    assert "Konsorsium Mach Energy resmi mengeksekusi" in msg

    # 3. Static bullet points must NOT be present
    assert "dieksekusi di harga Rp" not in msg
    assert "dengan total nilai mencapai" not in msg

    # 4. Multi-horizon and invalidation triggers must NOT be present (streamlined WhatsApp output)
    assert "*Horizon Investasi:*" not in msg
    assert "Jangka Pendek" not in msg
    assert "*Batas Pembatalan Analisis" not in msg
    assert "Invalidation Trigger" not in msg


def test_sector_api_endpoints():
    client = TestClient(app)

    # 1. Recommendations endpoint
    resp = client.get("/api/v1/sectors/recommendations")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_sectors" in data
    assert "recommendations" in data
    assert len(data["recommendations"]) > 0

    # 2. Filter by category
    resp_comm = client.get("/api/v1/sectors/recommendations?category=commodity")
    assert resp_comm.status_code == 200
    comm_data = resp_comm.json()
    assert all(r["category"] == "commodity" for r in comm_data["recommendations"])

    # 3. Deep-dive specific sector
    resp_tin = client.get("/api/v1/sectors/commodity/tin")
    assert resp_tin.status_code == 200
    tin_data = resp_tin.json()
    assert tin_data["sector_key"] == "tin"
    assert "Timah" in tin_data["sector_name"]

    # 4. Realtime news feed
    resp_news = client.get("/api/v1/sectors/news/realtime")
    assert resp_news.status_code == 200


@pytest.mark.asyncio
async def test_live_commodities_summary_pricing_and_circuit_breaker():
    service = SectorIntelligenceService()
    # Test format_ternak_news_wa_message circuit breaker:
    # If live_comm_body has an anomalous +16.67% gain for Timah, but Brent has +3.71%,
    # the circuit breaker (<= 8.0%) must skip the anomalous move and select Brent!
    anomalous_body = (
        "🛢 LIVE PERGERAKAN HARGA KOMODITAS DUNIA:\n"
        "📈 Timah: 32,400.00 USD (+16.67%) — Strong Buyer Momentum\n"
        "📈 Minyak Mentah Brent: 109.69 USD (+3.71%) — Strong Buyer Momentum\n\n"
        "🔥 Top Kenaikan: Timah (+16.67%), Minyak Mentah Brent (+3.71%)\n"
        "🔻 Top Penurunan: Perak (-2.10%)"
    )
    msg = service.format_ternak_news_wa_message(recs=[], live_comm_body=anomalous_body)
    # Timah (+16.67%) must NOT be selected as Top 1 Pick because it exceeds 8.0%!
    assert "🏆 Top 1 Pick Hari Ini: Minyak Mentah Brent (+3.71%)" in msg
    assert "🏆 Top 1 Pick Hari Ini: Timah (+16.67%)" not in msg


@pytest.mark.asyncio
async def test_notification_node_daily_hold_watch_quota():
    from app.agents.nodes.notification_node import notification_node, _MEMORY_HOLD_WATCH_COUNTS

    # Reset in-memory counter
    _MEMORY_HOLD_WATCH_COUNTS.clear()

    doc = ScrapedRawDocument(
        ticker="AAPL",
        title="Apple Previews WWDC Announcements",
        publication_date=datetime.now(timezone.utc),
        source_url="https://finance.yahoo.com/news/aapl-1",
        source_name="YAHOO_FINANCE_US",
        raw_text="Apple announced updates to its developer platform.",
    )

    state = {
        "document": doc,
        "event_hash": "testhash123",
        "category": "KONGLO_MOVE",
        "recommendation_class": "HOLD_WATCH",
        "wa_formatted_message": "Apple update alert",
        "saved_event_id": 1,
    }

    with patch("app.agents.nodes.notification_node.get_redis_client", return_value=None), \
         patch("app.agents.nodes.notification_node.UserRepository") as mock_user_repo_cls, \
         patch("httpx.AsyncClient.post") as mock_http_post:

        mock_repo = AsyncMock()
        mock_repo.get_subscribers_by_ticker.return_value = ["628123456789"]
        mock_user_repo_cls.return_value = mock_repo

        mock_resp = AsyncMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"id": "wa_msg_id"}
        mock_http_post.return_value = mock_resp

        # First 3 alerts with HOLD_WATCH must be allowed
        res1 = await notification_node(state)
        assert res1["notified_subscribers_count"] > 0

        res2 = await notification_node(state)
        assert res2["notified_subscribers_count"] > 0

        res3 = await notification_node(state)
        assert res3["notified_subscribers_count"] > 0

        # 4th alert with HOLD_WATCH must be suppressed (quota exceeded)!
        res4 = await notification_node(state)
        assert res4["notified_subscribers_count"] == 0

        # Actionable signal (BUY) must NOT be blocked even after HOLD_WATCH quota is reached
        buy_state = dict(state)
        buy_state["recommendation_class"] = "BUY"
        res_buy = await notification_node(buy_state)
        assert res_buy["notified_subscribers_count"] > 0


@pytest.mark.asyncio
async def test_fetch_newcastle_coal_price():
    # 1. Test parsing meta description tag from Trading Economics
    sample_te_html = (
        '<html><head><meta id="metaDesc" name="description" content="Coal rose to 151.15 USD/T on October 22, 2026, '
        'up 0.40% from the previous day. Over the past month, Coal\'s price has risen 4.46%..." /></head><body></body></html>'
    )
    with patch("httpx.AsyncClient.get") as mock_get, \
         patch("app.services.sector_service.get_redis_client", return_value=None):
        mock_resp = AsyncMock()
        mock_resp.status_code = 200
        mock_resp.text = sample_te_html
        mock_get.return_value = mock_resp

        price, pct = await SectorIntelligenceService.fetch_newcastle_coal_price()
        assert price == 151.15
        assert pct == 0.40

    # 2. Test fallback when request fails
    with patch("httpx.AsyncClient.get", side_effect=Exception("Connection timeout")), \
         patch("app.services.sector_service.get_redis_client", return_value=None):
        fallback_p, fallback_pct = await SectorIntelligenceService.fetch_newcastle_coal_price()
        assert fallback_p == 151.15
        assert fallback_pct == 0.40


@pytest.mark.asyncio
async def test_fetch_trading_economics_commodities():
    # 1. Test parsing sample HTML table from Trading Economics
    sample_html = """
    <table>
        <tr><td>GoldUSD/t.oz</td><td>4,017.41</td><td>+23.45</td><td>+0.59%</td></tr>
        <tr><td>SilverUSD/t.oz</td><td>54.12</td><td>+0.24</td><td>+0.46%</td></tr>
        <tr><td>Crude OilUSD/Bbl</td><td>100.99</td><td>-2.27</td><td>-2.21%</td></tr>
        <tr><td>BrentUSD/Bbl</td><td>114.98</td><td>-1.73</td><td>-1.49%</td></tr>
        <tr><td>Natural gasUSD/MMBtu</td><td>2.54</td><td>-0.09</td><td>-3.64%</td></tr>
        <tr><td>CoalUSD/T</td><td>150.70</td><td>-0.45</td><td>-0.30%</td></tr>
        <tr><td>NickelUSD/T</td><td>15,778</td><td>-88</td><td>-0.55%</td></tr>
        <tr><td>TinUSD/T</td><td>50,517</td><td>+428</td><td>+0.85%</td></tr>
        <tr><td>CopperUSD/Lbs</td><td>6.49</td><td>+0.01</td><td>+0.25%</td></tr>
        <tr><td>AluminumUSD/T</td><td>3,034.25</td><td>-13.05</td><td>-0.43%</td></tr>
        <tr><td>WheatUSd/Bu</td><td>623.06</td><td>-1.94</td><td>-0.31%</td></tr>
        <tr><td>CornUSd/BU</td><td>451.82</td><td>-4.18</td><td>-0.92%</td></tr>
    </table>
    """
    with patch("httpx.AsyncClient.get") as mock_get, \
         patch("app.services.sector_service.get_redis_client", return_value=None):
        mock_resp = AsyncMock()
        mock_resp.status_code = 200
        mock_resp.text = sample_html
        mock_get.return_value = mock_resp

        res = await SectorIntelligenceService.fetch_trading_economics_commodities()
        assert res["Emas"]["price"] == 4017.41
        assert res["Batubara"]["price"] == 150.70
        assert res["Timah"]["price"] == 50517.0
        assert res["Nikel"]["price"] == 15778.0

        # Test formatting without Yahoo Finance
        body = await SectorIntelligenceService.get_live_commodities_movement_id()
        assert "Emas: 4,017.41 USD (+0.59%)" in body
        assert "Batubara: 150.70 USD (-0.30%)" in body
        assert "Timah: 50,517.00 USD (+0.85%)" in body
        assert "Nikel: 15,778.00 USD (-0.55%)" in body


