import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport

from app.main import create_app
from app.schemas.sector_schema import SectorScrapeAndAnalyzeResponse
from app.services.sector_service import SectorIntelligenceService

app = create_app()

@pytest.fixture(autouse=True)
def mock_external_network_scrapers():
    mock_idx = {
        "price": 10200.0,
        "eps": 420.0,
        "bvps": 2500.0,
        "pe": 24.2,
        "pbv": 4.1,
        "roe": 17.5,
        "der": 0.45,
        "npm": 28.0,
        "fcf": 25000000000000.0,
        "shares": 123000000000,
        "dividend_yield": 2.8,
        "op_margin": 32.0,
        "f_score": 8,
        "z_score": 3.8,
        "data_source": "TradingView Official Scanner",
    }
    mock_us = {
        "price": 128.5,
        "eps": 2.45,
        "bvps": 18.2,
        "pe": 52.4,
        "pbv": 7.0,
        "roe": 34.0,
        "der": 0.25,
        "npm": 45.0,
        "fcf": 28000000000.0,
        "shares": 24600000000,
        "dividend_yield": 0.1,
        "op_margin": 55.0,
        "f_score": 8,
        "z_score": 6.5,
        "growth_rate_pct": 25.0,
        "peg": 1.6,
        "data_source": "TradingView US Scanner",
    }
    mock_comm = {
        "Emas": {"price": 4017.41, "pct": 0.59},
        "Perak": {"price": 54.12, "pct": 0.46},
        "Minyak Mentah WTI": {"price": 100.99, "pct": -2.21},
        "Minyak Mentah Brent": {"price": 114.98, "pct": -1.49},
        "Gas Alam": {"price": 2.54, "pct": -3.64},
        "Batubara": {"price": 151.15, "pct": 0.40},
        "Nikel": {"price": 15778.0, "pct": -0.55},
        "Timah": {"price": 50517.0, "pct": 0.85},
        "Tembaga": {"price": 6.49, "pct": 0.25},
        "Aluminium": {"price": 3034.25, "pct": -0.43},
        "Gandum": {"price": 623.06, "pct": -0.31},
        "Jagung": {"price": 451.82, "pct": -0.92},
        "Bitcoin": {"price": 94250.0, "pct": 1.25},
    }
    with patch("app.services.fundamental_scraper.FundamentalScraperService.fetch_idx_live_fundamental", new_callable=AsyncMock) as m_idx, \
         patch("app.services.fundamental_scraper.FundamentalScraperService.fetch_us_live_fundamental", new_callable=AsyncMock) as m_us, \
         patch("app.services.sector_service.SectorIntelligenceService.fetch_trading_economics_commodities", new_callable=AsyncMock) as m_comm:
        m_idx.return_value = mock_idx
        m_us.return_value = mock_us
        m_comm.return_value = mock_comm
        yield


# =====================================================================
# 1. 🇮🇩 PILAR 1: IDX INTELLIGENCE (10 ENDPOINTS)
# =====================================================================

@pytest.mark.asyncio
async def test_idx_intelligence_all_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Domestic sectors list
        res = await client.get("/api/v1/idx/sectors")
        assert res.status_code == 200
        assert "recommendations" in res.json()

        # 2. Sector detail
        res = await client.get("/api/v1/idx/sectors/financials")
        assert res.status_code == 200
        assert res.json()["sector_key"] == "financials"

        # 3. Entity stats
        res = await client.get("/api/v1/idx/entities/stats")
        assert res.status_code == 200
        assert res.json()["total_emitens"] >= 950

        # 4. Conglomerates list
        res = await client.get("/api/v1/idx/entities/conglomerates")
        assert res.status_code == 200
        assert isinstance(res.json(), dict)

        # 5. Search emiten
        res = await client.get("/api/v1/idx/entities/search?q=BCA")
        assert res.status_code == 200
        assert res.json()["total_results"] >= 1

        # 6. Entity dossier
        res = await client.get("/api/v1/idx/entities/BBCA")
        assert res.status_code == 200
        data = res.json()
        assert data["ticker"] == "BBCA"
        assert "rag_prompt_injection" in data

        # 7. Seed universe (mocked heavy disk/DB re-seeding)
        with patch("scripts.seed_ihsg_rag.run_seed", new_callable=AsyncMock) as mock_seed:
            mock_seed.return_value = {"status": "success", "seeded_emitens": 955}
            res = await client.post("/api/v1/idx/entities/seed")
            assert res.status_code == 200
            assert res.json()["status"] == "success"

        # 8. Fundamental analysis (real calculation engine & cache)
        res = await client.get("/api/v1/idx/fundamental/BBCA")
        assert res.status_code == 200
        fund = res.json()
        assert fund["ticker"] == "BBCA"
        assert fund["piotroski_f_score"] >= 0
        assert fund["altman_zone"] in ["SAFE_ZONE", "GREY_ZONE", "DISTRESS_ZONE"]
        assert fund["graham_number"] > 0
        assert "ui_hints" in fund
        assert "formatted_social_text" in fund
        # Assert Buffett & Lynch Analysis
        assert fund.get("warren_buffett_analysis") is not None
        assert fund["warren_buffett_analysis"]["economic_moat"] in ["WIDE_MOAT", "NARROW_MOAT", "NO_MOAT"]
        assert fund.get("peter_lynch_analysis") is not None
        assert fund["peter_lynch_analysis"]["lynch_category"] in ["FAST_GROWER", "STALWART", "SLOW_GROWER", "CYCLICAL", "TURNAROUND", "ASSET_PLAY"]

        # 9. Scrapers run (mocked external web fetch)
        mock_pipeline_res = SectorScrapeAndAnalyzeResponse(
            status="success",
            articles_scraped=15,
            sectors_analyzed=11,
            recommendations=[],
            broadcast_sent={"idx_sent": False, "us_sent": False},
        )
        with patch.object(SectorIntelligenceService, "run_full_sector_pipeline", new_callable=AsyncMock) as mock_pipe:
            mock_pipe.return_value = mock_pipeline_res
            res = await client.post("/api/v1/idx/scrapers/run?broadcast=false")
            assert res.status_code == 200
            assert res.json()["status"] == "success"

        # 10. Broadcast (mocked external WAHA send)
        with patch.object(SectorIntelligenceService, "dispatch_idx_report", new_callable=AsyncMock) as mock_dispatch:
            mock_dispatch.return_value = True
            res = await client.post("/api/v1/idx/broadcast?target_chat_id=test_group@c.us")
            assert res.status_code == 200
            assert res.json()["status"] == "success"
            assert res.json()["delivered"] is True


# =====================================================================
# 2. 🇺🇸 PILAR 2: US INTELLIGENCE (5 ENDPOINTS)
# =====================================================================

@pytest.mark.asyncio
async def test_us_intelligence_all_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 11. US sectors list
        res = await client.get("/api/v1/us/sectors")
        assert res.status_code == 200
        assert "recommendations" in res.json()

        # 12. US Sector detail
        res = await client.get("/api/v1/us/sectors/us_semiconductors")
        assert res.status_code == 200
        assert res.json()["sector_key"] == "us_semiconductors"

        # 13. US Fundamental
        res = await client.get("/api/v1/us/fundamental/NVDA")
        assert res.status_code == 200
        fund = res.json()
        assert fund["ticker"] == "NVDA"
        assert fund["peg_ratio"] > 0
        assert fund["fair_value_usd"] > 0
        assert "ui_hints" in fund
        assert "formatted_social_text" in fund
        # Assert Buffett & Lynch Analysis
        assert fund.get("warren_buffett_analysis") is not None
        assert fund.get("peter_lynch_analysis") is not None
        assert fund["peter_lynch_analysis"]["lynch_category"] in ["FAST_GROWER", "STALWART", "SLOW_GROWER", "CYCLICAL", "TURNAROUND", "ASSET_PLAY"]

        # 14. Scrapers run (mocked external web fetch)
        mock_pipeline_res = SectorScrapeAndAnalyzeResponse(
            status="success",
            articles_scraped=12,
            sectors_analyzed=8,
            recommendations=[],
            broadcast_sent={"idx_sent": False, "us_sent": False},
        )
        with patch.object(SectorIntelligenceService, "run_full_sector_pipeline", new_callable=AsyncMock) as mock_pipe:
            mock_pipe.return_value = mock_pipeline_res
            res = await client.post("/api/v1/us/scrapers/run?broadcast=false")
            assert res.status_code == 200
            assert res.json()["status"] == "success"

        # 15. Broadcast (mocked external WAHA send)
        with patch.object(SectorIntelligenceService, "dispatch_us_report", new_callable=AsyncMock) as mock_dispatch:
            mock_dispatch.return_value = True
            res = await client.post("/api/v1/us/broadcast?target_chat_id=test_us_group@c.us")
            assert res.status_code == 200
            assert res.json()["status"] == "success"
            assert res.json()["delivered"] is True


# =====================================================================
# 3. 🟠 PILAR 3: BITCOIN INTELLIGENCE (3 ENDPOINTS)
# =====================================================================

@pytest.mark.asyncio
async def test_bitcoin_intelligence_all_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 16. BTC Fundamental
        res = await client.get("/api/v1/btc/fundamental")
        assert res.status_code == 200
        data = res.json()
        assert data["spot_price_usd"] > 0
        assert "halving_phase_code" in data
        assert "halving_phase_label" in data
        assert data["recommendation"] in ["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"]

        # 17. BTC Halving cycle
        res = await client.get("/api/v1/btc/halving")
        assert res.status_code == 200
        halving = res.json()
        assert halving["halving_cycle_number"] == 4
        assert halving["days_since_halving"] > 0
        assert "estimated_next_halving_date" in halving

        # 18. BTC ETF Flows
        res = await client.get("/api/v1/btc/etf-flows")
        assert res.status_code == 200
        flows = res.json()
        assert "rolling_7d_net_inflow_usd_million" in flows
        assert len(flows["benchmark_etfs_and_proxies"]) >= 4

        # 18b. BTC Technical S/R & SMC Pattern
        res_tech = await client.get("/api/v1/btc/technical")
        assert res_tech.status_code == 200
        tech = res_tech.json()
        assert tech["pivot_point"] > 0
        assert len(tech["support_levels"]) == 3
        assert len(tech["resistance_levels"]) == 3
        assert "smc_key_levels" in tech
        assert "current_pattern" in tech


# =====================================================================
# 4. 🟡 PILAR 4: GOLD & PRECIOUS METALS (3 ENDPOINTS)
# =====================================================================

@pytest.mark.asyncio
async def test_gold_xau_intelligence_all_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 19. XAU Fundamental
        res = await client.get("/api/v1/xau/fundamental")
        assert res.status_code == 200
        data = res.json()
        assert data["spot_price_usd"] > 0
        assert "us_10y_tips_real_yield_pct" in data
        assert "dxy_dollar_index" in data
        assert "aisc_mining_floor_usd" in data

        # 20. XAU Macro Drivers
        res = await client.get("/api/v1/xau/macro-drivers")
        assert res.status_code == 200
        drivers = res.json()
        assert "drivers" in drivers
        assert "safe_haven_regime" in drivers

        # 21. XAU Proxies
        res = await client.get("/api/v1/xau/proxies")
        assert res.status_code == 200
        proxies = res.json()
        assert "us_benchmark_etfs" in proxies
        assert "idx_mining_stocks" in proxies


# =====================================================================
# 5. 🌐 PILAR 5: GLOBAL MACRO & COMMODITIES (9 ENDPOINTS)
# =====================================================================

@pytest.mark.asyncio
async def test_macro_commodities_all_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 22. Commodities list
        res = await client.get("/api/v1/macro/commodities")
        assert res.status_code == 200
        assert "recommendations" in res.json()

        # 23. Commodity detail
        res = await client.get("/api/v1/macro/commodities/gold_silver")
        assert res.status_code == 200
        assert res.json()["sector_key"] == "gold_silver"

        # 24. Macro Fundamental Overview
        res = await client.get("/api/v1/macro/fundamental/overview")
        assert res.status_code == 200
        overview = res.json()
        assert "gold_xauusd" in overview
        assert "bitcoin_btcusd" in overview
        assert "physical_commodities" in overview


        # 27. Real-time macro news
        res = await client.get("/api/v1/macro/news")
        assert res.status_code == 200

        # 28. Broadcast Ternak News (mocked WAHA call)
        with patch.object(SectorIntelligenceService, "generate_and_dispatch_daily_ternak_news", new_callable=AsyncMock) as mock_daily:
            mock_daily.return_value = {"delivered": True, "chat_id": "test", "session": "test", "timestamp": "now"}
            res = await client.post("/api/v1/macro/broadcast?force=false")
            assert res.status_code == 200
            assert res.json()["status"] == "success"

        # 29. Weekly Broadcast Sunday Radar (mocked WAHA call)
        with patch.object(SectorIntelligenceService, "generate_and_dispatch_weekly_sector_radar", new_callable=AsyncMock) as mock_weekly:
            mock_weekly.return_value = {"delivered": True, "chat_id": "test", "week": "W43", "timestamp": "now"}
            res = await client.post("/api/v1/macro/weekly-broadcast?force=false")
            assert res.status_code == 200
            assert res.json()["status"] == "success"

        # 30. Schedule status
        res = await client.get("/api/v1/macro/schedule-status")
        assert res.status_code == 200
        assert "enabled" in res.json()
        assert "scheduled_time_wib" in res.json()


# =====================================================================
# 6. ⚙️ OPERATIONAL, MONITORING & SYSTEM (3 ENDPOINTS)
# =====================================================================

@pytest.mark.asyncio
async def test_operations_and_system_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 31. Health Check
        res_health = await client.get("/health")
        assert res_health.status_code == 200
        assert res_health.json()["success"] is True
        assert res_health.json()["data"]["status"] == "healthy"

        res_metrics = await client.get("/metrics")
        assert res_metrics.status_code == 200
        assert res_metrics.json()["success"] is True

        # 32. Events Feed
        res_events = await client.get("/api/v1/events")
        assert res_events.status_code == 200
        assert res_events.json()["success"] is True

        # 33. WAHA Webhook Endpoint
        webhook_payload = {
            "event": "message",
            "session": "default",
            "payload": {
                "id": "test_msg_id_123",
                "from": "628123456789@c.us",
                "body": "ping",
                "fromMe": False,
            },
        }
        res_hook = await client.post("/webhook/waha", json=webhook_payload)
        assert res_hook.status_code == 200
        assert res_hook.json()["success"] is True


# =====================================================================
# 7. 🛡️ EDGE CASES & ERROR HANDLING (404, 422)
# =====================================================================

@pytest.mark.asyncio
async def test_edge_cases_and_error_handling():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 404 on unknown IDX entity
        res_404_emiten = await client.get("/api/v1/idx/entities/INVALID_TICKER")
        assert res_404_emiten.status_code == 404

        # 404 on unknown IDX sector
        res_404_sector = await client.get("/api/v1/idx/sectors/unknown_sector_xyz")
        assert res_404_sector.status_code == 404

        # 404 on unknown US sector
        res_404_us_sec = await client.get("/api/v1/us/sectors/unknown_us_sector")
        assert res_404_us_sec.status_code == 404

        # 404 on unknown commodity
        res_404_comm = await client.get("/api/v1/macro/commodities/unknown_commodity")
        assert res_404_comm.status_code == 404

        # 422 on search query too short (min_length=2)
        res_422_search = await client.get("/api/v1/idx/entities/search?q=a")
        assert res_422_search.status_code == 422


# =====================================================================
# 8. ⚡ IN-PLACE CIRCUIT BREAKER & CACHE INVALIDATION TESTS
# =====================================================================

@pytest.mark.asyncio
async def test_cache_invalidation_and_circuit_breaker():
    from app.scrapers.base_scraper import CircuitBreaker

    # 1. Test CircuitBreaker State Transitions
    cb = CircuitBreaker(failure_threshold=3, recovery_cooldown_seconds=1.0)
    assert cb.state == "CLOSED"
    assert cb.is_available() is True

    # Record 2 failures -> should still be CLOSED
    cb.record_failure()
    cb.record_failure()
    assert cb.state == "CLOSED"
    assert cb.is_available() is True

    # Record 3rd failure -> trips to OPEN
    cb.record_failure()
    assert cb.state == "OPEN"
    assert cb.is_available() is False

    # Simulate success reset
    cb.record_success()
    assert cb.state == "CLOSED"
    assert cb.is_available() is True

    # 2. Test Cache Invalidation Endpoints
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Test DELETE /api/v1/idx/entities/{ticker}/cache
        res_del_single = await client.delete("/api/v1/idx/entities/BREN/cache")
        assert res_del_single.status_code == 200
        assert res_del_single.json()["ticker"] == "BREN"

        # Test DELETE /api/v1/idx/entities/cache/all
        res_del_all = await client.delete("/api/v1/idx/entities/cache/all")
        assert res_del_all.status_code == 200
        assert "keys_cleared" in res_del_all.json()


# =====================================================================
# 9. 🧠 MULTI-PERSONA AI CHATBOT & EXPERT PERSONA TESTS
# =====================================================================

@pytest.mark.asyncio
async def test_multi_persona_chat_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Get Personas Catalog
        res_catalog = await client.get("/api/v1/chat/personas")
        assert res_catalog.status_code == 200
        personas = res_catalog.json()
        assert len(personas) >= 7
        persona_codes = [p["persona_code"] for p in personas]
        assert "WARREN_BUFFETT" in persona_codes
        assert "PETER_LYNCH" in persona_codes
        assert "JEROME_POWELL" in persona_codes
        assert "THE_FED" in persona_codes
        assert "VETERAN_TRADER_30Y" in persona_codes
        assert "TRADER_EXPERT_SMC" in persona_codes

        # 2. Test Multi-Persona Chat Endpoint (Backward-compatible default call)
        with patch("app.agents.chat.ChatAgentService._get_llm") as mock_llm_factory:
            mock_llm = AsyncMock()
            mock_resp = AsyncMock()
            mock_resp.content = "Halo! Saya IDX-Intel AI, asisten analis Anda."
            mock_llm.ainvoke.return_value = mock_resp
            mock_llm_factory.return_value = mock_llm

            # Call with legacy request body (message only)
            res_legacy = await client.post("/api/v1/chat", json={"message": "Halo apa kabar?"})
            assert res_legacy.status_code == 200
            legacy_data = res_legacy.json()
            assert legacy_data["success"] is True
            assert legacy_data["persona"] == "CUSTOMER_SERVICE"
            assert "IDX-Intel AI" in legacy_data["reply"]

            # Call with Warren Buffett persona & ticker BBCA
            mock_resp.content = "Sebagai investor jangka panjang, BBCA memiliki parit ekonomi (Moat) yang luar biasa kokoh."
            res_buffett = await client.post(
                "/api/v1/chat",
                json={
                    "message": "Bagaimana pandangan Anda tentang BBCA?",
                    "persona": "WARREN_BUFFETT",
                    "ticker": "BBCA",
                    "include_scraped_context": False,
                },
            )
            assert res_buffett.status_code == 200
            buffett_data = res_buffett.json()
            assert buffett_data["success"] is True
            assert buffett_data["persona"] == "WARREN_BUFFETT"
            assert "Moat" in buffett_data["reply"]

            # Call with Peter Lynch persona & ticker NVDA
            mock_resp.content = "NVDA adalah tipikal Fast Grower yang harus selalu dicek rasio PEG-nya."
            res_lynch = await client.post(
                "/api/v1/chat",
                json={
                    "message": "Apakah NVDA masih menarik?",
                    "persona": "PETER_LYNCH",
                    "ticker": "NVDA",
                    "include_scraped_context": False,
                },
            )
            assert res_lynch.status_code == 200
            lynch_data = res_lynch.json()
            assert lynch_data["success"] is True
            assert lynch_data["persona"] == "PETER_LYNCH"
            assert "PEG" in lynch_data["reply"]


# =====================================================================
# 10. 🎯 MASTER CANONICAL CLEAN 14 & DEDICATED SERVICES TESTS
# =====================================================================

@pytest.mark.asyncio
async def test_canonical_clean_14_endpoints_and_services():
    """
    Comprehensive test validating 100% of the new Canonical Clean 14 unified endpoints,
    dual schema output (clean JSON + social_text), AUTO_HERMES auto-routing,
    and WAHA QR multi-session controllers.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. IDX All-in-One Stock Detail
        res_idx_stock = await client.get("/api/v1/idx/stocks/BBCA")
        assert res_idx_stock.status_code == 200
        idx_data = res_idx_stock.json()
        assert idx_data["ticker"] == "BBCA"
        assert "social_text" in idx_data
        assert "🎯 Rekomendasi :" in idx_data["social_text"]

        # 2. IDX Multi-Criteria Stocks Search
        res_idx_search = await client.get("/api/v1/idx/stocks?q=BCA")
        assert res_idx_search.status_code == 200
        assert res_idx_search.json()["total_results"] >= 1

        # 3. IDX News Feed
        res_idx_news = await client.get("/api/v1/idx/news")
        assert res_idx_news.status_code == 200

        # 4. US All-in-One Stock Detail
        res_us_stock = await client.get("/api/v1/us/stocks/NVDA")
        assert res_us_stock.status_code == 200
        us_data = res_us_stock.json()
        assert us_data["ticker"] == "NVDA"
        assert "social_text" in us_data
        assert "🎯 Rekomendasi :" in us_data["social_text"]
        assert us_data["sp500_constituent"] is True

        # 5. US S&P 500 Constituent Search (503 constituents)
        res_us_search = await client.get("/api/v1/us/stocks?q=Apple")
        assert res_us_search.status_code == 200
        assert res_us_search.json()["total_matches"] >= 1
        assert res_us_search.json()["results"][0]["ticker"] == "AAPL"

        # 6. US News Feed
        res_us_news = await client.get("/api/v1/us/news")
        assert res_us_news.status_code == 200

        # 7. Bitcoin All-in-One Intelligence
        res_btc = await client.get("/api/v1/btc")
        assert res_btc.status_code == 200
        btc_data = res_btc.json()
        assert btc_data["asset"] == "Bitcoin (BTC/USD)"
        assert "halving_cycle" in btc_data
        assert "institutional_flows" in btc_data
        assert "technical_smc" in btc_data
        assert "social_text" in btc_data
        assert "🎯 Rekomendasi :" in btc_data["social_text"]

        # 8. Bitcoin News Feed
        res_btc_news = await client.get("/api/v1/btc/news")
        assert res_btc_news.status_code == 200

        # 9. Gold All-in-One Intelligence
        res_xau = await client.get("/api/v1/xau")
        assert res_xau.status_code == 200
        xau_data = res_xau.json()
        assert xau_data["asset"] == "Spot Gold (XAU/USD)"
        assert "macro_drivers" in xau_data
        assert "us_etf_picks" in xau_data
        assert len(xau_data["us_etf_picks"]) >= 3
        # Flat simple ETF schema check
        assert "ticker" in xau_data["us_etf_picks"][0]
        assert "recommendation" in xau_data["us_etf_picks"][0]
        assert "social_text" in xau_data
        assert "🎯 Rekomendasi :" in xau_data["social_text"]

        # 10. Gold News Feed
        res_xau_news = await client.get("/api/v1/xau/news")
        assert res_xau_news.status_code == 200

        # 11. Global Macro Overview
        res_macro = await client.get("/api/v1/macro/overview")
        assert res_macro.status_code == 200
        macro_data = res_macro.json()
        assert "gold_xauusd" in macro_data
        assert "bitcoin_btcusd" in macro_data
        assert "social_text" in macro_data

        # 12. Global Macro News
        res_macro_news = await client.get("/api/v1/macro/news")
        assert res_macro_news.status_code == 200

        # 13. AUTO_HERMES AI Chat & Multi-Turn Memory Test
        with patch("app.agents.chat.ChatAgentService._get_llm") as mock_llm_factory:
            mock_llm = AsyncMock()
            mock_resp = AsyncMock()
            mock_resp.content = "BBCA adalah Wonderful Company dengan parit ekonomi (Moat) yang tak tertandingi."
            mock_llm.ainvoke.return_value = mock_resp
            mock_llm_factory.return_value = mock_llm

            chat_payload = {
                "session_id": "test_session_canonical_14",
                "message": "Bagaimana keunggulan moat dan margin of safety BBCA?",
                "persona": "AUTO_HERMES",
                "ticker": "BBCA",
                "include_scraped_context": False,
            }
            res_chat = await client.post("/api/v1/ai/chat", json=chat_payload)
            assert res_chat.status_code == 200
            chat_data = res_chat.json()
            assert chat_data["success"] is True
            assert chat_data["routed_persona"] == "WARREN_BUFFETT"
            assert chat_data["persona_name"] == "Warren Buffett"
            assert "social_text" in chat_data

        # 14. WAHA Multi-Session QR & Status
        res_waha_qr = await client.get("/api/v1/waha/default/qr")
        assert res_waha_qr.status_code == 200
        assert "state" in res_waha_qr.json()

        res_waha_status = await client.get("/api/v1/waha/default/status")
        assert res_waha_status.status_code == 200
        assert "state" in res_waha_status.json()


# =====================================================================
# 11. 🧪 DEDICATED SERVICE UNITS TEST (NO CONTROLLER)
# =====================================================================

@pytest.mark.asyncio
async def test_dedicated_services_unit():
    from app.services.us_stock_service import USStockService
    from app.services.crypto_service import CryptoIntelligenceService
    from app.services.xau_service import XAUService
    from app.services.macro_service import MacroService
    from app.services.idx_stock_service import IDXStockService

    # 1. USStockService unit tests
    us_svc = USStockService()
    search_res = await us_svc.search_stocks(query="Apple")
    assert search_res["total_matches"] >= 1
    assert search_res["results"][0]["ticker"] == "AAPL"

    # 2. CryptoIntelligenceService unit tests
    crypto_svc = CryptoIntelligenceService()
    btc_intel = await crypto_svc.get_bitcoin_intelligence()
    assert btc_intel["asset"] == "Bitcoin (BTC/USD)"
    assert btc_intel["recommendation"] in ["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"]
    assert "social_text" in btc_intel

    # 3. XAUService unit tests
    xau_svc = XAUService()
    xau_intel = await xau_svc.get_gold_intelligence()
    assert xau_intel["asset"] == "Spot Gold (XAU/USD)"
    assert len(xau_intel["us_etf_picks"]) >= 3
    assert "social_text" in xau_intel

    # 4. MacroService unit tests
    macro_svc = MacroService()
    news = await macro_svc.get_news()
    assert isinstance(news, dict)

    # 5. IDXStockService unit tests
    idx_svc = IDXStockService()
    idx_search = await idx_svc.search_stocks(query="BCA")
    assert idx_search["total_results"] >= 1

