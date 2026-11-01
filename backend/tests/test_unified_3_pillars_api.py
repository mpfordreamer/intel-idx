import pytest
from httpx import AsyncClient, ASGITransport
from app.main import create_app

app = create_app()


@pytest.mark.asyncio
async def test_unified_idx_intelligence_canonical_endpoints():
    """Validates the unified /api/v1/idx/* canonical endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Domestic Sectors
        resp_sectors = await client.get("/api/v1/idx/sectors")
        assert resp_sectors.status_code == 200
        data_sectors = resp_sectors.json()
        assert "recommendations" in data_sectors

        # 2. Sector Detail
        resp_sec_detail = await client.get("/api/v1/idx/sectors/financials")
        assert resp_sec_detail.status_code == 200
        data_sec_detail = resp_sec_detail.json()
        assert data_sec_detail["sector_key"] == "financials"

        # 3. Entity Universe Stats
        resp_stats = await client.get("/api/v1/idx/entities/stats")
        assert resp_stats.status_code == 200

        # 4. Conglomerates
        resp_conglo = await client.get("/api/v1/idx/entities/conglomerates")
        assert resp_conglo.status_code == 200

        # 5. Search
        resp_search = await client.get("/api/v1/idx/entities/search?q=BCA")
        assert resp_search.status_code == 200

        # 6. Entity Dossier & Prompt Injection
        resp_dossier = await client.get("/api/v1/idx/entities/BBCA")
        assert resp_dossier.status_code == 200
        data_dossier = resp_dossier.json()
        assert data_dossier["ticker"] == "BBCA"
        assert "profile" in data_dossier
        assert "rag_prompt_injection" in data_dossier

        # 7. Unified Fundamental AI
        resp_fund = await client.get("/api/v1/idx/fundamental/BBCA")
        assert resp_fund.status_code == 200
        data_fund = resp_fund.json()
        assert data_fund["ticker"] == "BBCA"
        assert "piotroski_f_score" in data_fund
        assert "altman_z_score" in data_fund
        assert "graham_number" in data_fund
        assert "formatted_social_text" in data_fund


@pytest.mark.asyncio
async def test_unified_us_intelligence_canonical_endpoints():
    """Validates the unified /api/v1/us/* canonical endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. US Sectors
        resp_sectors = await client.get("/api/v1/us/sectors")
        assert resp_sectors.status_code == 200
        data_sectors = resp_sectors.json()
        assert "recommendations" in data_sectors

        # 2. US Sector Detail
        resp_sec_detail = await client.get("/api/v1/us/sectors/us_semiconductors")
        assert resp_sec_detail.status_code == 200
        data_sec_detail = resp_sec_detail.json()
        assert data_sec_detail["sector_key"] == "us_semiconductors"

        # 3. Unified US Fundamental AI
        resp_fund = await client.get("/api/v1/us/fundamental/NVDA")
        assert resp_fund.status_code == 200
        data_fund = resp_fund.json()
        assert data_fund["ticker"] == "NVDA"
        assert "peg_ratio" in data_fund
        assert "fcf_yield_pct" in data_fund
        assert "fair_value_usd" in data_fund
        assert "formatted_social_text" in data_fund


@pytest.mark.asyncio
async def test_unified_macro_commodities_canonical_endpoints():
    """Validates the unified /api/v1/macro/* canonical endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Commodities List
        resp_comm = await client.get("/api/v1/macro/commodities")
        assert resp_comm.status_code == 200

        # 2. Commodity Detail
        resp_gold = await client.get("/api/v1/macro/commodities/gold_silver")
        assert resp_gold.status_code == 200

        # 3. Macro Fundamental Overview
        resp_overview = await client.get("/api/v1/macro/fundamental/overview")
        assert resp_overview.status_code == 200
        data_overview = resp_overview.json()
        assert "gold_xauusd" in data_overview
        assert "bitcoin_btcusd" in data_overview
        assert "physical_commodities" in data_overview

        # 4. Spot Gold Deep Dive (Canonical Dedicated Route)
        resp_xau = await client.get("/api/v1/xau/fundamental")
        assert resp_xau.status_code == 200
        data_xau = resp_xau.json()
        assert "spot_price_usd" in data_xau
        assert "us_10y_tips_real_yield_pct" in data_xau

        # 5. Bitcoin Macro Deep Dive (Canonical Dedicated Route)
        resp_btc = await client.get("/api/v1/btc/fundamental")
        assert resp_btc.status_code == 200
        data_btc = resp_btc.json()
        assert "spot_price_usd" in data_btc
        assert "halving_phase_code" in data_btc

        # 6. Realtime News & Schedule Status
        resp_news = await client.get("/api/v1/macro/news")
        assert resp_news.status_code == 200

        resp_sched = await client.get("/api/v1/macro/schedule-status")
        assert resp_sched.status_code == 200


@pytest.mark.asyncio
async def test_legacy_backward_compatibility_aliases():
    """Ensures existing clients and test suites can still call legacy paths with zero breakage."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Legacy IHSG RAG
        resp_rag = await client.get("/api/v1/rag/ihsg/emitens/BBCA")
        assert resp_rag.status_code == 200

        # Legacy Fundamental
        assert (await client.get("/api/v1/fundamental/idx/BBCA")).status_code == 200
        assert (await client.get("/api/v1/fundamental/us/NVDA")).status_code == 200
        assert (await client.get("/api/v1/fundamental/macro/overview")).status_code == 200

        # Legacy Sectors
        assert (await client.get("/api/v1/sectors/recommendations")).status_code == 200


@pytest.mark.asyncio
async def test_openapi_schema_clean_structure():
    """Validates that OpenAPI / Swagger schema only shows the clean canonical 3-pillar tags."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/openapi.json")
        assert resp.status_code == 200
        schema = resp.json()
        paths = schema.get("paths", {})

        # Check canonical endpoints are included in schema
        assert "/api/v1/idx/entities/{ticker}" in paths
        assert "/api/v1/idx/fundamental/{ticker}" in paths
        assert "/api/v1/us/fundamental/{ticker}" in paths
        assert "/api/v1/macro/fundamental/overview" in paths

        # Check that legacy duplicate paths are NOT cluttering the schema
        assert "/api/v1/sectors/recommendations" not in paths
        assert "/api/v1/rag/ihsg/emitens/{ticker}" not in paths
        assert "/api/v1/fundamental/idx/{ticker}" not in paths
