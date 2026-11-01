import pytest
from datetime import date, datetime, timezone
from fastapi.testclient import TestClient

from app.main import app
from app.services.fundamental_calculator import FundamentalCalculator
from app.services.fundamental_service import FundamentalAIService
from app.services.sector_mapping import (
    classify_document_to_sectors,
    COMMODITY_TAXONOMY,
    COMMODITY_BENCHMARK_US_ETFS,
)
from app.schemas.fundamental_schema import (
    IDXFundamentalResponse,
    USFundamentalResponse,
    GlobalMacroFundamentalResponse,
    BitcoinHalvingPhase,
)

client = TestClient(app)


def test_fundamental_calculator_piotroski():
    # 1. Healthy company (all 9 criteria met)
    score_high, breakdown_high = FundamentalCalculator.calculate_piotroski_f_score({
        "roa": 0.15,
        "cfo": 150.0,
        "delta_roa": 0.03,
        "net_income": 100.0,
        "delta_leverage": -0.05,
        "delta_liquidity": 0.5,
        "shares_issued_pct": 0.0,
        "delta_gross_margin": 0.05,
        "delta_asset_turnover": 0.2,
    })
    assert score_high == 9
    assert breakdown_high["positive_roa"] is True
    assert breakdown_high["positive_cfo"] is True
    assert breakdown_high["higher_gross_margin"] is True

    # 2. Distressed company (poor financials)
    score_low, breakdown_low = FundamentalCalculator.calculate_piotroski_f_score({
        "roa": -0.05,
        "cfo": -70.0,
        "delta_roa": -0.03,
        "net_income": -20.0,
        "delta_leverage": 0.10,
        "delta_liquidity": -0.4,
        "shares_issued_pct": 0.20,
        "delta_gross_margin": -0.15,
        "delta_asset_turnover": -0.3,
    })
    assert score_low == 0
    assert breakdown_low["positive_roa"] is False
    assert breakdown_low["lower_leverage"] is False


def test_fundamental_calculator_altman_z():
    # 1. Safe zone (Strong balance sheet & profitability)
    z_safe, zone_safe = FundamentalCalculator.calculate_altman_z_score(
        working_capital=50.0,
        total_assets=100.0,
        retained_earnings=40.0,
        ebit=25.0,
        book_value_equity=80.0,
        total_liabilities=20.0,
    )
    assert z_safe > 2.60
    assert zone_safe == "SAFE_ZONE"

    # 2. Distress zone (High liabilities, negative retained earnings & ebit)
    z_distress, zone_distress = FundamentalCalculator.calculate_altman_z_score(
        working_capital=-30.0,
        total_assets=100.0,
        retained_earnings=-40.0,
        ebit=-10.0,
        book_value_equity=10.0,
        total_liabilities=90.0,
    )
    assert z_distress < 1.10
    assert zone_distress == "DISTRESS_ZONE"


def test_fundamental_calculator_graham_fair_value():
    current_price = 5000.0
    eps = 450.0
    bvps = 3200.0
    pe = current_price / eps
    pbv = current_price / bvps

    graham_num, fair_val, mos_pct, mos_badge = FundamentalCalculator.calculate_graham_fair_value_and_mos(
        current_price=current_price,
        eps=eps,
        bvps=bvps,
        historical_pe=pe,
        historical_pbv=pbv,
    )
    assert graham_num > 0
    assert fair_val > 0
    assert mos_badge in ["DISKON_BESAR", "DISKON_WAJAR", "HARGA_WAJAR", "OVERVALUED_MAHAL"]


def test_fundamental_calculator_bitcoin_halving():
    # Day ~100 post halving: 2024-07-28
    days_100, phase_100, label_100 = FundamentalCalculator.evaluate_bitcoin_halving_cycle(date(2024, 7, 28))
    assert phase_100 == BitcoinHalvingPhase.FASE_AKUMULASI_MURAH
    assert "Akumulasi" in label_100

    # Day ~300 post halving: 2025-02-13
    days_300, phase_300, label_300 = FundamentalCalculator.evaluate_bitcoin_halving_cycle(date(2025, 2, 13))
    assert phase_300 == BitcoinHalvingPhase.FASE_LONJAKAN_BULL_RUN
    assert "Lonjakan Bull Run" in label_300

    # Day ~600 post halving: 2025-12-10
    days_600, phase_600, label_600 = FundamentalCalculator.evaluate_bitcoin_halving_cycle(date(2025, 12, 10))
    assert phase_600 == BitcoinHalvingPhase.FASE_PUNCAK_AMBIL_PROFIT
    assert "Puncak" in label_600

    # Day ~900 post halving: 2026-10-06
    days_900, phase_900, label_900 = FundamentalCalculator.evaluate_bitcoin_halving_cycle(date(2026, 10, 6))
    assert phase_900 == BitcoinHalvingPhase.FASE_KOREKSI_DAN_RESET
    assert "Koreksi" in label_900


def test_sector_mapping_bitcoin_and_gold():
    # Test Bitcoin taxonomy
    assert "bitcoin" in COMMODITY_TAXONOMY
    assert "bitcoin" in COMMODITY_BENCHMARK_US_ETFS
    assert "$IBIT" in COMMODITY_BENCHMARK_US_ETFS["bitcoin"]

    # Test classification
    matches_btc = classify_document_to_sectors(
        title="Bitcoin Menembus USD 95.000 Pasca Inflow ETF Spot Jumbo",
        text="Arus masuk dana institusi ke ETF BTC kian deras",
        ticker="BTCUSD",
    )
    assert any(m[0] == "commodity" and m[1] == "bitcoin" for m in matches_btc)

    # Test Gold classification
    matches_xau = classify_document_to_sectors(
        title="Emas Dunia Cetak All Time High Baru Akibat Ketegangan Geopolitik",
        text="Investor memburu spot gold safe haven",
        ticker="ANTM",
    )
    assert any(m[0] == "commodity" and m[1] == "gold_silver" for m in matches_xau)


@pytest.mark.asyncio
async def test_fundamental_service_idx():
    svc = FundamentalAIService()
    res = await svc.get_idx_fundamental("BBCA")
    assert isinstance(res, IDXFundamentalResponse)
    assert res.ticker == "BBCA"
    assert res.piotroski_f_score >= 0
    assert res.altman_zone in ["SAFE_ZONE", "GREY_ZONE", "DISTRESS_ZONE"]
    assert res.recommendation in ["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"]
    assert res.ui_hints.theme_color.startswith("#")
    assert "🎯 Rekomendasi" in res.formatted_social_text


@pytest.mark.asyncio
async def test_fundamental_service_us():
    svc = FundamentalAIService()
    res = await svc.get_us_fundamental("NVDA")
    assert isinstance(res, USFundamentalResponse)
    assert res.ticker == "NVDA"
    assert res.peg_ratio > 0
    assert res.ui_hints.theme_color.startswith("#")
    assert "🎯 Rekomendasi" in res.formatted_social_text


@pytest.mark.asyncio
async def test_fundamental_service_macro():
    svc = FundamentalAIService()
    res = await svc.get_global_macro_fundamental()
    assert isinstance(res, GlobalMacroFundamentalResponse)
    assert res.gold_xauusd.spot_price_usd > 0
    assert res.bitcoin_btcusd.spot_price_usd > 0
    assert "TERNAK SAHAM NEWS — GLOBAL MACRO, EMAS & BITCOIN" in res.formatted_social_text
    assert "EMAS FISIK (XAU/USD)" in res.formatted_social_text
    assert "BITCOIN (BTC/USD)" in res.formatted_social_text


def test_fundamental_endpoints_api():
    # 1. IDX Endpoint
    resp_idx = client.get("/api/v1/fundamental/idx/BBCA")
    assert resp_idx.status_code == 200
    data_idx = resp_idx.json()
    assert data_idx["ticker"] == "BBCA"
    assert "ui_hints" in data_idx
    assert "formatted_social_text" in data_idx

    # 2. US Endpoint
    resp_us = client.get("/api/v1/fundamental/us/NVDA")
    assert resp_us.status_code == 200
    data_us = resp_us.json()
    assert data_us["ticker"] == "NVDA"
    assert "peg_ratio" in data_us
    assert "formatted_social_text" in data_us

    # 3. Macro Overview Endpoint
    resp_macro = client.get("/api/v1/fundamental/macro/overview")
    assert resp_macro.status_code == 200
    data_macro = resp_macro.json()
    assert "gold_xauusd" in data_macro
    assert "bitcoin_btcusd" in data_macro
    assert "physical_commodities" in data_macro

    # 4. Spot Gold XAU Endpoint (Dedicated Canonical Route)
    resp_xau = client.get("/api/v1/xau/fundamental")
    assert resp_xau.status_code == 200
    data_xau = resp_xau.json()
    assert "spot_price_usd" in data_xau
    assert "us_10y_tips_real_yield_pct" in data_xau

    # 5. Bitcoin Macro Endpoint (Dedicated Canonical Route)
    resp_btc = client.get("/api/v1/btc/fundamental")
    assert resp_btc.status_code == 200
    data_btc = resp_btc.json()
    assert "spot_price_usd" in data_btc
    assert "halving_phase_code" in data_btc
    assert "halving_phase_label" in data_btc
