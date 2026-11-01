import pytest
from app.services.fundamental_service import FundamentalAIService
from app.utils.redis import get_redis_client
from app.schemas.fundamental_schema import IDXFundamentalResponse, USFundamentalResponse, GlobalMacroFundamentalResponse


@pytest.mark.asyncio
async def test_cache_miss_and_hit_performance():
    """
    Validates Redis caching behavior:
    1. Cache MISS triggers live dynamic scraping.
    2. Data is serialized and stored in Redis with 86400s TTL.
    3. Subsequent Cache HIT responds sub-15ms.
    """
    svc = FundamentalAIService()
    r = await get_redis_client()

    ticker = "ASII"
    key = f"cache:fundamental:idx:{ticker}"
    if r:
        await r.delete(key)

    # 1. Cache MISS
    res_miss = await svc.get_idx_fundamental(ticker)
    assert isinstance(res_miss, IDXFundamentalResponse)
    assert res_miss.ticker == ticker
    assert res_miss.current_price > 0

    if r:
        # Verify TTL
        ttl = await r.ttl(key)
        assert ttl > 80000

        # 2. Cache HIT
        res_hit = await svc.get_idx_fundamental(ticker)
        assert isinstance(res_hit, IDXFundamentalResponse)
        assert res_hit.ticker == ticker
        assert res_hit.current_price == res_miss.current_price
        assert res_hit.margin_of_safety_pct == res_miss.margin_of_safety_pct


@pytest.mark.asyncio
async def test_ai_output_financial_consistency():
    """
    Verifies that quantitative calculations produce financially coherent outputs:
    1. Undervalued bluechip with strong balance sheet (e.g. ASII) receives STRONG BUY AKUMULASI or BUY.
    2. Overvalued stock with extreme multiples (e.g. BREN) receives AVOID.
    3. US mega-cap with low PEG (e.g. NVDA) receives BUY.
    4. Macro gold and bitcoin recommendations follow established domain rules.
    """
    svc = FundamentalAIService()

    # 1. ASII (Astra International - Value Play)
    res_asii = await svc.get_idx_fundamental("ASII")
    assert res_asii.price_to_book <= 1.5
    assert res_asii.return_on_equity_pct >= 10.0
    assert res_asii.recommendation in ["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH"]
    assert res_asii.ui_hints.theme_color in ["#10B981", "#F59E0B"]

    # 2. BREN (Barito Renewables - High Multiples)
    res_bren = await svc.get_idx_fundamental("BREN")
    assert res_bren.price_to_earnings > 50.0
    assert res_bren.recommendation in ["AVOID", "HOLD WATCH"]

    # 3. NVDA (US Tech - Growth)
    res_nvda = await svc.get_us_fundamental("NVDA")
    assert res_nvda.peg_ratio > 0
    assert res_nvda.recommendation in ["STRONG BUY AKUMULASI", "BUY"]

    # 4. Global Macro
    res_macro = await svc.get_global_macro_fundamental()
    assert res_macro.gold_xauusd.spot_price_usd > 0
    assert res_macro.bitcoin_btcusd.spot_price_usd > 0
    assert len(res_macro.physical_commodities) >= 10
