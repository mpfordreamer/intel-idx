from datetime import date
from typing import Any
from fastapi import APIRouter, HTTPException, Query, status
from app.schemas.fundamental_schema import BitcoinFundamentalData, BTCTechnicalPattern
from app.services.fundamental_calculator import FundamentalCalculator
from app.services.fundamental_service import FundamentalAIService
from app.services.crypto_service import CryptoIntelligenceService
from app.utils.logger import get_logger

logger = get_logger("routers.btc")

router = APIRouter(prefix="/api/v1/btc", tags=["Bitcoin Intelligence"])
fundamental_service = FundamentalAIService()
crypto_service = CryptoIntelligenceService()


# =====================================================================
# 1. 🟠 BITCOIN ALL-IN-ONE & NEWS
# =====================================================================

@router.get(
    "",
    summary="Get all-in-one Bitcoin intelligence: Halving, ETF flows, SMC technicals, & social_text",
    status_code=status.HTTP_200_OK,
)
async def get_bitcoin_all_in_one():
    """
    Unified endpoint: All-in-one Bitcoin cycle metrics (4th halving days & phase),
    Wall Street spot ETF flows, SMC mathematical pivot/SR/order block, and dual output.
    """
    try:
        return await crypto_service.get_bitcoin_intelligence()
    except Exception as e:
        logger.error(f"Failed to generate Bitcoin intelligence: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve Bitcoin intelligence: {str(e)}",
        )


@router.get(
    "/news",
    summary="Get real-time Bitcoin & Crypto market news feed",
    status_code=status.HTTP_200_OK,
)
async def get_bitcoin_news():
    """
    Returns real-time Bitcoin, crypto market, and ETF inflow news headlines.
    """
    return await crypto_service.get_news()


@router.get(
    "/forensics",
    summary="Get deep macro forensic analysis for BTC/USD (Bitcoin) via Dual Engine",
    status_code=status.HTTP_200_OK,
)
async def get_bitcoin_forensics(
    context: str | None = Query(default=None, description="Optional macro context override"),
    engine: str | None = Query(default=None, description="Analysis engine: 'hermes' (deep cognitive dossier) or 'langgraph' (fast deterministic)"),
):
    """
    Executes cross-asset macro synthesis for Bitcoin (BTC/USD) via Dual-Engine Architecture:
    - 'hermes'    : Synthesizes US 10Y TIPS real yields, M2 liquidity, 4th halving supply shock, Spot ETF flows, and SMC liquidity.
    - 'langgraph' : Instant halving cycle, ETF inflow, and SMC pivot dashboard in clean WhatsApp format.
    Default engine is controlled via DEFAULT_ANALYSIS_ENGINE in .env.
    """
    from app.services.engine_orchestrator import EngineOrchestrator
    orchestrator = EngineOrchestrator()
    try:
        return await orchestrator.execute_btc_forensics(context=context, engine=engine)
    except Exception as e:
        logger.error(f"Failed to generate Bitcoin forensics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Bitcoin forensic synthesis failed: {str(e)}",
        )


@router.get(
    "/analysis",
    summary="Get Bitcoin analysis with engine selector ('hermes' or 'langgraph')",
    status_code=status.HTTP_200_OK,
)
async def get_bitcoin_analysis(
    engine: str | None = Query(default=None, description="Analysis engine: 'hermes' or 'langgraph'"),
    agent: str | None = Query(default=None, description="Backwards compatible engine alias ('native' or 'hermes')"),
):
    """
    Returns Bitcoin analysis. Allows toggling between fast deterministic LangGraph engine and deep Hermes macro engine.
    """
    selected_engine = engine or ("langgraph" if agent and agent.lower() == "native" else agent)
    return await get_bitcoin_forensics(engine=selected_engine)


@router.post(
    "/broadcast",
    summary="Broadcast Bitcoin cycle intelligence to WhatsApp, Telegram, Discord, and Website",
    status_code=status.HTTP_200_OK,
)
async def broadcast_bitcoin_report(
    channel: str = Query(default="all", description="Target platform: 'all', 'whatsapp', 'telegram', 'discord', or 'website'"),
    target: str | None = Query(default=None, description="Optional target override (e.g. phone/chatId)"),
):
    """
    Triggers formatted Bitcoin cycle intelligence dispatch across selected broadcast channels.
    """
    from app.services.broadcast_service import BroadcastService
    b_svc = BroadcastService()
    channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
    overrides = {"whatsapp": target} if target else None
    return await b_svc.broadcast_multichannel(category="btc", channels=channels, target_overrides=overrides)


# =====================================================================
# 3. 🏛️ BACKWARDS COMPATIBILITY (Hidden from Swagger /docs)
# =====================================================================

@router.get("/fundamental", include_in_schema=False)
async def get_bitcoin_fundamental():
    overview = await fundamental_service.get_global_macro_fundamental()
    return overview.bitcoin_btcusd

@router.get("/halving", include_in_schema=False)
async def get_bitcoin_halving_cycle():
    days, phase_code, phase_label = FundamentalCalculator.evaluate_bitcoin_halving_cycle()
    return {
        "asset": "Bitcoin (BTC/USD)",
        "halving_cycle_number": 4,
        "halving_date": "2024-04-19",
        "days_since_halving": days,
        "halving_phase_code": phase_code,
        "halving_phase_label": phase_label,
        "estimated_next_halving_date": "2028-04-17",
        "days_until_next_halving": max(0, 1460 - days),
    }

@router.get("/etf-flows", include_in_schema=False)
async def get_bitcoin_etf_flows():
    overview = await fundamental_service.get_global_macro_fundamental()
    btc_data = overview.bitcoin_btcusd
    return {
        "asset": "Bitcoin (BTC/USD)",
        "spot_price_usd": btc_data.spot_price_usd,
        "rolling_7d_net_inflow_usd_million": btc_data.etf_net_inflow_7d_usd_million,
        "benchmark_etfs_and_proxies": [
            {"ticker": "$IBIT", "issuer": "BlackRock"},
            {"ticker": "$FBTC", "issuer": "Fidelity"},
            {"ticker": "$BITO", "issuer": "ProShares"},
            {"ticker": "$MSTR", "issuer": "MicroStrategy"},
        ],
    }

@router.get("/technical", include_in_schema=False)
async def get_bitcoin_technical_analysis():
    return await fundamental_service.get_btc_technical_analysis()

