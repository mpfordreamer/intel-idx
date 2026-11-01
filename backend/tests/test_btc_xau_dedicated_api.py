import pytest
from httpx import AsyncClient, ASGITransport
from app.main import create_app

app = create_app()


@pytest.mark.asyncio
async def test_dedicated_bitcoin_intelligence_endpoints():
    """Validates the dedicated /api/v1/btc/* first-class endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Fundamental
        resp_fund = await client.get("/api/v1/btc/fundamental")
        assert resp_fund.status_code == 200
        data_fund = resp_fund.json()
        assert data_fund["spot_price_usd"] > 0
        assert "halving_phase_code" in data_fund
        assert "halving_phase_label" in data_fund
        assert data_fund["recommendation"] in ["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"]
        assert len(data_fund["thesis"]) > 0

        # 2. Halving Cycle Breakdown
        resp_halving = await client.get("/api/v1/btc/halving")
        assert resp_halving.status_code == 200
        data_halving = resp_halving.json()
        assert data_halving["halving_cycle_number"] == 4
        assert data_halving["days_since_halving"] > 0
        assert "estimated_next_halving_date" in data_halving
        assert "historical_cycle_insight" in data_halving

        # 3. Institutional ETF Flows
        resp_etf = await client.get("/api/v1/btc/etf-flows")
        assert resp_etf.status_code == 200
        data_etf = resp_etf.json()
        assert "rolling_7d_net_inflow_usd_million" in data_etf
        assert len(data_etf["benchmark_etfs_and_proxies"]) >= 4
        assert any(e["ticker"] == "$IBIT" for e in data_etf["benchmark_etfs_and_proxies"])
        assert any(e["ticker"] == "$MSTR" for e in data_etf["benchmark_etfs_and_proxies"])


@pytest.mark.asyncio
async def test_dedicated_gold_xau_intelligence_endpoints():
    """Validates the dedicated /api/v1/xau/* first-class endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Fundamental
        resp_fund = await client.get("/api/v1/xau/fundamental")
        assert resp_fund.status_code == 200
        data_fund = resp_fund.json()
        assert data_fund["spot_price_usd"] > 0
        assert "us_10y_tips_real_yield_pct" in data_fund
        assert "dxy_dollar_index" in data_fund
        assert "central_bank_net_accumulation_tonnes" in data_fund
        assert data_fund["aisc_mining_floor_usd"] > 1000.0
        assert data_fund["recommendation"] in ["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"]

        # 2. Macro Drivers
        resp_drivers = await client.get("/api/v1/xau/macro-drivers")
        assert resp_drivers.status_code == 200
        data_drivers = resp_drivers.json()
        assert "drivers" in data_drivers
        assert "real_yield_impact" in data_drivers["drivers"]
        assert "dollar_correlation" in data_drivers["drivers"]

        # 3. Proxies (ETFs & Mining Equities)
        resp_proxies = await client.get("/api/v1/xau/proxies")
        assert resp_proxies.status_code == 200
        data_proxies = resp_proxies.json()
        assert any(e["ticker"] == "$GLD" for e in data_proxies["us_benchmark_etfs"])
        assert any(e["ticker"] == "$NEM" for e in data_proxies["us_mining_stocks"])
        assert any(e["ticker"] == "$ANTM" for e in data_proxies["idx_mining_stocks"])
        assert any(e["ticker"] == "$BRMS" for e in data_proxies["idx_mining_stocks"])


@pytest.mark.asyncio
async def test_openapi_schema_4_asset_classes():
    """Validates that OpenAPI / Swagger schema correctly shows the 4 dedicated asset tags."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/openapi.json")
        assert resp.status_code == 200
        schema = resp.json()
        paths = schema.get("paths", {})

        # Verify dedicated prefixes are in paths
        assert "/api/v1/idx/sectors" in paths
        assert "/api/v1/us/sectors" in paths
        assert "/api/v1/btc" in paths
        assert "/api/v1/btc/news" in paths
        assert "/api/v1/xau" in paths
        assert "/api/v1/xau/news" in paths
        assert "/api/v1/macro/commodities" in paths

        # Extract all tags
        all_tags = {tag for p in paths.values() for m in p.values() for tag in m.get("tags", [])}
        assert "IDX Intelligence" in all_tags
        assert "US Intelligence" in all_tags
        assert "Bitcoin Intelligence" in all_tags
        assert "Gold & Precious Metals Intelligence" in all_tags
        assert "Global Macro and Commodities" in all_tags
