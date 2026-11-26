from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.schemas.arbitrage_schema import ArbitrageEvaluateRequest, ArbitrageSubMetric
from app.schemas.council_schema import CouncilDebateRequest, TradingViewNewsItem
from app.services.hermes.gateway import resolve_ai_router
from app.services.hermes_service import HermesService
from app.services.news_intelligence_service import NewsIntelligenceService
from app.services.trading_council_service import TradingCouncilService
from app.services.xau_service import XAUService


def _fake_settings(**overrides):
    defaults = {
        "AI_ROUTER_MODE": "default",
        "XAU_AI_ROUTER_MODE": "default",
        "IHSG_AI_ROUTER_MODE": "default",
        "BIFROST_BASE_URL": "http://43.156.248.9:8080/v1",
        "BIFROST_API_KEY": "sk-bf-test-token",
        "LLM_MODEL_NAME": "gemini/gemini-3.5-flash",
        "OPENAI_BASE_URL": "",
        "OPENAI_API_KEY": "",
        "NINE_ROUTER_BASE_URL": "http://127.0.0.1:20128/v1",
        "NINE_ROUTER_API_KEY": "9router-test",
        "NINE_ROUTER_MODEL": "gemini-2.5-flash",
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_resolve_ai_router_default_bifrost_9router_and_fallback():
    cfg_default = _fake_settings()
    mode, target = resolve_ai_router(domain="xau", settings_obj=cfg_default)
    assert mode == "default"
    assert target is None

    # Domain override via env settings for XAU & IHSG independently
    cfg_split = _fake_settings(XAU_AI_ROUTER_MODE="bifrost", IHSG_AI_ROUTER_MODE="9router")
    xau_mode, xau_cfg = resolve_ai_router(domain="xau", settings_obj=cfg_split)
    ihsg_mode, ihsg_cfg = resolve_ai_router(domain="ihsg", settings_obj=cfg_split)
    assert xau_mode == "bifrost"
    assert xau_cfg is not None
    assert xau_cfg["base_url"] == "http://43.156.248.9:8080/v1"
    assert xau_cfg["model"] == "gemini/gemini-3.5-flash"

    assert ihsg_mode == "9router"
    assert ihsg_cfg is not None
    assert ihsg_cfg["base_url"] == "http://127.0.0.1:20128/v1"
    assert ihsg_cfg["model"] == "gemini-2.5-flash"

    # Per-request query override wins over domain config
    ovr_mode, ovr_cfg = resolve_ai_router(domain="xau", override_mode="default", settings_obj=cfg_split)
    assert ovr_mode == "default"
    assert ovr_cfg is None

    # Incomplete Bifrost config falls back safely to default
    cfg_broken = _fake_settings(
        XAU_AI_ROUTER_MODE="bifrost",
        BIFROST_BASE_URL="",
        BIFROST_API_KEY="",
        OPENAI_BASE_URL="",
        OPENAI_API_KEY="",
    )
    fb_mode, fb_cfg = resolve_ai_router(domain="xau", settings_obj=cfg_broken)
    assert fb_mode == "default"
    assert fb_cfg is None


@pytest.mark.asyncio
async def test_sync_catalyst_matches_nfp_and_dot_plot_with_1q_1y_trends():
    events = []
    for i in range(13):
        year = 2026 if i < 6 else 2025
        month = ((6 - i - 1) % 12) + 1
        d_str = f"{year}-{month:02d}-01"
        events.append({
            "country": "US",
            "title": "Non Farm Payrolls",
            "date": d_str,
            "time": "19:30",
            "actual": f"{150 + i * 5}K",
            "forecast": "160K",
            "previous": f"{155 + i * 5}K",
        })
        events.append({
            "country": "USD",
            "title": "FOMC Economic Projections",
            "date": d_str,
            "time": "01:00",
            "actual": "3.75%",
            "forecast": "3.75%",
            "previous": "4.00%",
        })

    xau_svc = XAUService()
    with patch.object(xau_svc._council_service, "fetch_live_economic_calendar", AsyncMock(return_value=events)):
        nfp_tpl = await xau_svc.sync_catalyst_metrics_from_calendar("NFP")
        fomc_tpl = await xau_svc.sync_catalyst_metrics_from_calendar("FOMC")

    nfp_metric = next(m for m in nfp_tpl.metrics if m.key == "nfp_change")
    assert nfp_tpl.is_live_synced is True
    assert nfp_metric.actual == "150K"
    assert nfp_metric.trend_1q_summary and "1Q lalu" in nfp_metric.trend_1q_summary
    assert nfp_metric.trend_1y_summary and "1Y lalu" in nfp_metric.trend_1y_summary

    dot_metric = next(m for m in fomc_tpl.metrics if m.key == "dot_plot_terminal")
    assert fomc_tpl.is_live_synced is True
    assert dot_metric.actual == "3.75%"


def test_arbitrage_4_quadrant_regimes_all_15_desks_active_no_em_dash():
    xau_svc = XAUService()

    # Scenario 1: STAGFLATION_TRAP (hot wages + rising unemployment) -> BULLISH Gold / BUY
    stag_req = ArbitrageEvaluateRequest(
        catalyst_id="NFP",
        metrics=[
            ArbitrageSubMetric(
                key="nfp_change",
                name="Non-Farm Payrolls",
                category="headline",
                previous="190K",
                forecast="180K",
                actual="145K",
                unit="K",
                higher_is_bullish_usd=True,
            ),
            ArbitrageSubMetric(
                key="unemployment_rate",
                name="US Unemployment Rate",
                category="core",
                previous="4.1%",
                forecast="4.1%",
                actual="4.4%",
                unit="%",
                higher_is_bullish_usd=False,
            ),
            ArbitrageSubMetric(
                key="avg_hourly_earnings_mom",
                name="Average Hourly Earnings MoM",
                category="core",
                previous="0.3%",
                forecast="0.3%",
                actual="0.5%",
                unit="%",
                higher_is_bullish_usd=True,
            ),
            ArbitrageSubMetric(
                key="participation_rate",
                name="Labor Force Participation Rate",
                category="secondary",
                previous="62.6%",
                forecast="62.6%",
                actual="62.6%",
                unit="%",
                higher_is_bullish_usd=True,
            ),
        ],
    )
    with patch.object(xau_svc, "_get_live_or_cached_xau_spot", return_value=4650.0):
        stag_res = xau_svc.evaluate_arbitrage_4_news(stag_req)

    assert stag_res.macro_regime == "STAGFLATION_TRAP"
    assert "BUY" in stag_res.xau_verdict
    assert stag_res.invalidation_condition
    assert stag_res.evaluated_metrics[0].momentum_direction == "DECELERATING"
    assert len(stag_res.council_specialists) == 15
    assert all(d["status"] == "EVALUATED" for d in stag_res.council_specialists)
    buffett_stag = next(d for d in stag_res.council_specialists if d["id"] == 14)
    assert buffett_stag["bias"] == "BULLISH"
    assert "arus kas" in buffett_stag["thesis"].lower()
    assert "—" not in stag_res.institutional_summary

    # Scenario 2: TIGHTENING_SHOCK (4/4 hawkish prints) -> BEARISH Gold / STRONG SELL DUMP
    tight_req = ArbitrageEvaluateRequest(
        catalyst_id="CPI",
        metrics=[
            ArbitrageSubMetric(key="cpi_mom", name="US CPI MoM", category="headline", previous="0.2%", forecast="0.2%", actual="0.5%", unit="%", higher_is_bullish_usd=True),
            ArbitrageSubMetric(key="core_cpi_mom", name="Core CPI MoM", category="core", previous="0.2%", forecast="0.2%", actual="0.4%", unit="%", higher_is_bullish_usd=True),
            ArbitrageSubMetric(key="cpi_yoy", name="US CPI YoY", category="headline", previous="2.7%", forecast="2.7%", actual="3.1%", unit="%", higher_is_bullish_usd=True),
            ArbitrageSubMetric(key="core_cpi_yoy", name="Core CPI YoY", category="core", previous="3.0%", forecast="3.0%", actual="3.4%", unit="%", higher_is_bullish_usd=True),
        ],
    )
    with patch.object(xau_svc, "_get_live_or_cached_xau_spot", return_value=4650.0):
        tight_res = xau_svc.evaluate_arbitrage_4_news(tight_req)

    assert tight_res.macro_regime == "TIGHTENING_SHOCK"
    assert "STRONG SELL DUMP" in tight_res.xau_verdict
    buffett_tight = next(d for d in tight_res.council_specialists if d["id"] == 14)
    assert buffett_tight["bias"] == "NEUTRAL"
    assert all("—" not in d["thesis"] for d in tight_res.council_specialists)


@pytest.mark.asyncio
async def test_council_debate_fallback_not_unconditionally_bullish_and_news_service():
    council = TradingCouncilService()

    hawkish_news = [
        TradingViewNewsItem(
            title="Fed signals hawkish higher for longer as inflation surge pushes yield rise",
            source="Reuters",
            published_at="2026-11-26 12:00",
            url="https://www.tradingview.com/news/",
            urgency="HIGH",
            related_symbols=["XAUUSD", "DXY", "US10Y"],
        )
    ]

    with patch.object(council, "get_or_scrape_tradingview_news", AsyncMock(return_value=hawkish_news)):
        with patch.object(council.hermes_svc, "invoke_agent", AsyncMock(return_value="")):
            with patch("app.services.trading_council_service.write_json_atomic_async", AsyncMock(return_value=None)):
                args_res = await council.get_council_arguments(catalyst="US CPI Hot Surprise Test")

    assert args_res.consensus.bearish_count > args_res.consensus.bullish_count

    debate_req = CouncilDebateRequest(
        catalyst="US CPI Hot Surprise Test",
        previous="0.2%",
        consensus="0.2%",
        actual="0.5%",
        yield_dxy="Hawkish higher for longer yield rise",
    )
    with patch.object(council, "get_or_scrape_tradingview_news", AsyncMock(return_value=hawkish_news)):
        with patch.object(council.hermes_svc, "invoke_agent", AsyncMock(return_value="")):
            with patch("app.services.trading_council_service.write_json_atomic_async", AsyncMock(return_value=None)):
                debate_res = await council.conduct_debate(debate_req)

    assert "STRONG BUY" not in debate_res.verdict_headline
    assert "STRONG BUY" not in debate_res.supreme_dean_ruling
    assert debate_res.verdict_headline.startswith("🎯 Rekomendasi : ")
    assert "—" not in debate_res.synthesis_markdown

    news_svc = NewsIntelligenceService()
    with patch.object(council, "get_economic_calendar", AsyncMock(return_value=SimpleNamespace(events=[]))):
        with patch.object(council, "get_council_arguments", AsyncMock(return_value=args_res)):
            dec = await news_svc.build_automated_decision(
                council,
                [{"title": hawkish_news[0].title, "source": "Reuters", "time": "2m ago"}],
            )

    assert dec["status"] == "success"
    assert dec["recommendation"].startswith("🎯 Rekomendasi : ")
    assert "_" not in dec["recommendation"]
    assert "—" not in dec["expert_synthesis_summary"]["id"]["lead_thesis"]


@pytest.mark.asyncio
async def test_yahoo_historical_trend_computes_1q_and_1y_metrics():
    closes = [100.0 + 0.5 * i for i in range(255)]
    fake_payload = {
        "chart": {
            "result": [
                {
                    "meta": {"regularMarketPrice": closes[-1]},
                    "indicators": {"quote": [{"close": closes}]},
                }
            ]
        }
    }

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = fake_payload

    with patch("app.utils.scraper_guard.UniversalScraperGuard.guarded_get", AsyncMock(return_value=fake_resp)):
        trend = await HermesService()._fetch_yahoo_historical_trend("GC=F")

    assert trend.get("success") is True
    assert "pct_1d" in trend
    assert "pct_1q" in trend
    assert "pct_1y" in trend
    assert "high_1y" in trend
    assert "low_1y" in trend
    assert trend["pct_1q"] > 0
    assert trend["pct_1y"] > trend["pct_1q"]


def test_cross_asset_matrix_populates_moderate_and_bull_trap_scenarios():
    xau_svc = XAUService()

    # Moderate dovish majority (only 2 dovish, 2 neutral -> previously fell into 0 Aset!)
    mod_req = ArbitrageEvaluateRequest(
        catalyst_id="CPI",
        metrics=[
            ArbitrageSubMetric(key="cpi_mom", name="US CPI MoM", category="headline", previous="0.3%", forecast="0.3%", actual="0.2%", unit="%", higher_is_bullish_usd=True),
            ArbitrageSubMetric(key="core_cpi_mom", name="Core CPI MoM", category="core", previous="0.3%", forecast="0.3%", actual="0.2%", unit="%", higher_is_bullish_usd=True),
            ArbitrageSubMetric(key="cpi_yoy", name="US CPI YoY", category="headline", previous="2.7%", forecast="2.7%", actual="2.7%", unit="%", higher_is_bullish_usd=True),
            ArbitrageSubMetric(key="core_cpi_yoy", name="Core CPI YoY", category="core", previous="3.0%", forecast="3.0%", actual="3.0%", unit="%", higher_is_bullish_usd=True),
        ],
    )
    with patch.object(xau_svc, "_get_live_or_cached_xau_spot", return_value=4650.0):
        mod_res = xau_svc.evaluate_arbitrage_4_news(mod_req)

    assert len(mod_res.impacted_instruments.bullish_instruments) > 0
    assert len(mod_res.impacted_instruments.bearish_instruments) > 0
    assert any(item.ticker == "XAU/USD" for item in mod_res.impacted_instruments.bullish_instruments)
    all_mod_tickers = [
        item.ticker
        for item in (
            mod_res.impacted_instruments.bullish_instruments
            + mod_res.impacted_instruments.bearish_instruments
            + mod_res.impacted_instruments.neutral_instruments
        )
    ]
    assert "IHSG" not in all_mod_tickers
    assert mod_res.invalidation_condition not in mod_res.tactical_action

    # Bull Trap divergence: headline dovish, core hawkish -> Gold pressured, DXY/US10Y bullish
    trap_req = ArbitrageEvaluateRequest(
        catalyst_id="PPI",
        metrics=[
            ArbitrageSubMetric(key="ppi_mom", name="US PPI MoM", category="headline", previous="0.3%", forecast="0.3%", actual="0.1%", unit="%", higher_is_bullish_usd=True),
            ArbitrageSubMetric(key="core_ppi_mom", name="Core PPI MoM", category="core", previous="0.2%", forecast="0.2%", actual="0.5%", unit="%", higher_is_bullish_usd=True),
            ArbitrageSubMetric(key="ppi_yoy", name="US PPI YoY", category="headline", previous="2.5%", forecast="2.5%", actual="2.4%", unit="%", higher_is_bullish_usd=True),
            ArbitrageSubMetric(key="core_ppi_yoy", name="Core PPI YoY", category="core", previous="2.6%", forecast="2.6%", actual="2.9%", unit="%", higher_is_bullish_usd=True),
        ],
    )
    with patch.object(xau_svc, "_get_live_or_cached_xau_spot", return_value=4650.0):
        trap_res = xau_svc.evaluate_arbitrage_4_news(trap_req)

    assert trap_res.alignment_type == "DIVERGENCE_SPLIT"
    assert any(item.ticker == "DXY" for item in trap_res.impacted_instruments.bullish_instruments)
    assert any(item.ticker == "XAU/USD" for item in trap_res.impacted_instruments.bearish_instruments)
    all_trap_tickers = [
        item.ticker
        for item in (
            trap_res.impacted_instruments.bullish_instruments
            + trap_res.impacted_instruments.bearish_instruments
            + trap_res.impacted_instruments.neutral_instruments
        )
    ]
    assert "IHSG" not in all_trap_tickers
    assert trap_res.invalidation_condition not in trap_res.tactical_action


@pytest.mark.asyncio
async def test_sync_catalyst_ignores_em_dash_and_projects_ppi_trend():
    # Simulates TradingView 2026-12-15 upcoming em-dash placeholder over 2026-11-13 released PPI
    ppi_events = [
        {"country": "US", "title": "PPI MoM", "date": "2026-12-15", "time": "20:30", "actual": "—", "forecast": "Konsensus —", "previous": "Sebelumnya 0.3%"},
        {"country": "US", "title": "PPI MoM", "date": "2026-11-13", "time": "20:30", "actual": "0.3%", "forecast": "Konsensus 0.4%", "previous": "Sebelumnya 1.4%"},
        {"country": "US", "title": "Core PPI MoM", "date": "2026-12-15", "time": "20:30", "actual": "—", "forecast": "Konsensus —", "previous": "Sebelumnya 0.3%"},
        {"country": "US", "title": "Core PPI MoM", "date": "2026-11-13", "time": "20:30", "actual": "0.3%", "forecast": "Konsensus —", "previous": "Sebelumnya 0.8%"},
        {"country": "US", "title": "Core PPI MoM", "date": "2026-10-15", "time": "20:30", "actual": "0.5%", "forecast": "Konsensus —", "previous": "Sebelumnya 0.2%"},
    ]

    xau_svc = XAUService()
    with patch.object(xau_svc._council_service, "fetch_live_economic_calendar", AsyncMock(return_value=ppi_events)):
        ppi_tpl = await xau_svc.sync_catalyst_metrics_from_calendar("PPI")

    ppi_mom = next(m for m in ppi_tpl.metrics if m.key == "ppi_mom")
    assert ppi_mom.actual == "0.3%"
    assert ppi_mom.forecast == "0.4%"
    assert ppi_mom.previous == "1.4%"

    core_ppi = next(m for m in ppi_tpl.metrics if m.key == "core_ppi_mom")
    assert core_ppi.actual == "0.3%"
    assert core_ppi.forecast not in ("-", "—")
    assert core_ppi.forecast.endswith("%")


@pytest.mark.asyncio
async def test_llm_factory_rejects_empty_response_and_fails_over():
    from langchain_core.messages import HumanMessage
    from app.services.llm_factory import LLMFactory
    from app.utils.llm_circuit_breaker import LLMCircuitBreaker

    tiers = [
        {"tier": 2, "name": "Groq Cloud", "model": "openai/gpt-oss-120b", "base_url": "https://api.groq.com/openai/v1", "api_key": "k2", "timeout": 10.0, "max_tokens": 1000},
        {"tier": 3, "name": "Local Qwen", "model": "qwen2.5:7b", "base_url": "http://127.0.0.1:11434/v1", "api_key": "ollama", "timeout": 10.0, "max_tokens": 1000},
    ]

    empty_model = MagicMock()
    empty_model.ainvoke = AsyncMock(return_value=SimpleNamespace(content=""))
    valid_model = MagicMock()
    valid_model.ainvoke = AsyncMock(return_value=SimpleNamespace(content="Ringkasan valid dari Tier 3"))

    def _fake_model(cfg, **kwargs):
        return empty_model if cfg["tier"] == 2 else valid_model

    with patch.object(LLMFactory, "get_tier_configs", return_value=tiers):
        with patch.object(LLMFactory, "create_chat_model_for_tier", side_effect=_fake_model):
            with patch.object(LLMCircuitBreaker, "is_tier_available", return_value=True):
                with patch.object(LLMCircuitBreaker, "record_tier_failure") as mock_fail:
                    with patch.object(LLMCircuitBreaker, "record_tier_success") as mock_ok:
                        out = await LLMFactory.invoke_resilient([HumanMessage(content="Test")])

    assert out == "Ringkasan valid dari Tier 3"
    mock_fail.assert_called_once()
    mock_ok.assert_called_once_with(3)


@pytest.mark.asyncio
async def test_hermes_gateway_cooldown_skips_retry_when_unreachable():
    import app.services.hermes.gateway as gw

    gw._HERMES_FAILURE_COOLDOWN_UNTIL = 0.0
    fake_client = MagicMock()
    fake_client.post = AsyncMock(side_effect=OSError("[Errno -2] Name or service not known"))

    with patch.object(gw, "get_http_client", return_value=fake_client):
        with patch.object(gw, "resolve_ai_router", return_value=("default", None)):
            with patch.object(gw.LLMFactory, "invoke_resilient", AsyncMock(return_value="OK_FALLBACK")) as mock_llm:
                res1 = await gw.invoke_hermes_gateway(
                    chat_endpoints=["http://hermes:8642/v1/chat/completions"],
                    api_key="test",
                    model="hermes",
                    messages=[{"role": "user", "content": "ping"}],
                )
                assert res1 == "OK_FALLBACK"
                assert fake_client.post.call_count == 1

                # Second call during 180s cooldown skips HTTP probe completely
                res2 = await gw.invoke_hermes_gateway(
                    chat_endpoints=["http://hermes:8642/v1/chat/completions"],
                    api_key="test",
                    model="hermes",
                    messages=[{"role": "user", "content": "ping 2"}],
                )
                assert res2 == "OK_FALLBACK"
                assert fake_client.post.call_count == 1
                assert mock_llm.call_count == 2

    gw._HERMES_FAILURE_COOLDOWN_UNTIL = 0.0


def test_arbitrage_bilingual_output_en_and_id():
    xau_svc = XAUService()
    metrics = [
        ArbitrageSubMetric(key="cpi_mom", name="US CPI MoM", category="headline", previous="0.2%", forecast="0.2%", actual="0.5%", unit="%", higher_is_bullish_usd=True),
        ArbitrageSubMetric(key="core_cpi_mom", name="Core CPI MoM", category="core", previous="0.2%", forecast="0.2%", actual="0.4%", unit="%", higher_is_bullish_usd=True),
        ArbitrageSubMetric(key="cpi_yoy", name="US CPI YoY", category="headline", previous="2.7%", forecast="2.7%", actual="3.1%", unit="%", higher_is_bullish_usd=True),
        ArbitrageSubMetric(key="core_cpi_yoy", name="Core CPI YoY", category="core", previous="3.0%", forecast="3.0%", actual="3.4%", unit="%", higher_is_bullish_usd=True),
    ]

    with patch.object(xau_svc, "_get_live_or_cached_xau_spot", return_value=3600.0):
        res_en = xau_svc.evaluate_arbitrage_4_news(ArbitrageEvaluateRequest(catalyst_id="CPI", lang="en", metrics=metrics))
        res_id = xau_svc.evaluate_arbitrage_4_news(ArbitrageEvaluateRequest(catalyst_id="CPI", lang="id", metrics=metrics))

    assert res_en.macro_regime == "TIGHTENING_SHOCK"
    assert res_id.macro_regime == "TIGHTENING_SHOCK"
    assert "tightening" in res_en.institutional_summary.lower()
    assert "hawkish" in res_en.tactical_action.lower() or "yield" in res_en.tactical_action.lower() or "buy" in res_en.tactical_action.lower() or "short" in res_en.tactical_action.lower() or "sell" in res_en.tactical_action.lower()
    all_en_instruments = (
        res_en.impacted_instruments.bullish_instruments
        + res_en.impacted_instruments.bearish_instruments
        + res_en.impacted_instruments.neutral_instruments
    )
    all_id_instruments = (
        res_id.impacted_instruments.bullish_instruments
        + res_id.impacted_instruments.bearish_instruments
        + res_id.impacted_instruments.neutral_instruments
    )
    assert all("IHSG" not in item.ticker for item in all_en_instruments)
    assert all("IHSG" not in item.ticker for item in all_id_instruments)
    buffett_en = next(d for d in res_en.council_specialists if d["id"] == 14)
    assert "cash" in buffett_en["thesis"].lower()
    assert "arus kas" not in buffett_en["thesis"].lower()

    assert "pengetatan" in res_id.institutional_summary.lower() or "hawkish" in res_id.institutional_summary.lower()
    buffett_id = next(d for d in res_id.council_specialists if d["id"] == 14)
    assert "arus kas" in buffett_id["thesis"].lower()


def test_expert_prompts_enforce_objective_unbiased_persona():
    import inspect

    for fn in (
        TradingCouncilService.get_council_arguments,
        TradingCouncilService.conduct_debate,
        TradingCouncilService.arbitrate_cascade,
        HermesService.analyze_xau_forensics,
    ):
        src = inspect.getsource(fn)
        assert "objective and not bias" in src.lower(), f"Missing unbiased instruction in {fn.__name__}"




