from typing import Any
from fastapi import APIRouter, HTTPException, Query, status
from app.schemas.fundamental_schema import XAUUSDFundamentalData
from app.services.fundamental_service import FundamentalAIService
from app.services.xau_service import XAUService
from app.utils.logger import get_logger

logger = get_logger("routers.xau")

router = APIRouter(prefix="/api/v1/xau", tags=["Gold & Precious Metals Intelligence"])
fundamental_service = FundamentalAIService()
xau_service = XAUService()


# =====================================================================
# 1. 🟡 EMAS ALL-IN-ONE & NEWS
# =====================================================================

@router.get(
    "",
    summary="Get all-in-one Spot Gold intelligence: Macro drivers, US ETFs, IDX miners, & social_text",
    status_code=status.HTTP_200_OK,
)
async def get_gold_all_in_one():
    """
    Unified endpoint: All-in-one Spot Gold (XAU/USD) macro drivers,
    Wall Street physical gold ETFs, domestic BEI mining equities, and dual output.
    """
    try:
        return await xau_service.get_gold_intelligence()
    except Exception as e:
        logger.error(f"Failed to retrieve Gold intelligence: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate Gold intelligence: {str(e)}",
        )


@router.get(
    "/news",
    summary="Get real-time Gold & Precious Metals news feed",
    status_code=status.HTTP_200_OK,
)
async def get_gold_news():
    """
    Returns real-time Gold, central bank bullion purchases, and precious metals news headlines.
    """
    return await xau_service.get_news()


@router.get(
    "/forensics",
    summary="Get deep macro forensic analysis for XAU/USD (Gold) via Dual Engine",
    status_code=status.HTTP_200_OK,
)
async def get_gold_forensics(
    context: str | None = Query(default=None, description="Optional macro context override"),
    engine: str | None = Query(default=None, description="Analysis engine: 'hermes' (deep cognitive dossier) or 'langgraph' (fast deterministic)"),
):
    """
    Executes cross-asset macro synthesis for Gold (XAU/USD) via Dual-Engine Architecture:
    - 'hermes'    : Correlates US 10Y TIPS real yields, DXY, and central bank gold accumulation in deep dossier.
    - 'langgraph' : Instant macro driver dashboard, safe haven regime, and industrial AISC floor.
    Default engine is controlled via DEFAULT_ANALYSIS_ENGINE in .env.
    """
    from app.services.engine_orchestrator import EngineOrchestrator
    orchestrator = EngineOrchestrator()
    try:
        return await orchestrator.execute_xau_forensics(context=context, engine=engine)
    except Exception as e:
        logger.error(f"Failed to generate Gold forensics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Gold forensic synthesis failed: {str(e)}",
        )


@router.get(
    "/analysis",
    summary="Get Gold analysis with engine selector ('hermes' or 'langgraph')",
    status_code=status.HTTP_200_OK,
)
async def get_gold_analysis(
    engine: str | None = Query(default=None, description="Analysis engine: 'hermes' or 'langgraph'"),
    agent: str | None = Query(default=None, description="Backwards compatible engine alias ('native' or 'hermes')"),
):
    """
    Returns Spot Gold analysis. Allows toggling between fast deterministic LangGraph engine and deep Hermes macro engine.
    """
    selected_engine = engine or ("langgraph" if agent and agent.lower() == "native" else agent)
    return await get_gold_forensics(engine=selected_engine)



@router.post(
    "/broadcast",
    summary="Broadcast Spot Gold & Bullion intelligence to WhatsApp, Telegram, Discord, and Website",
    status_code=status.HTTP_200_OK,
)
async def broadcast_gold_report(
    channel: str = Query(default="all", description="Target platform: 'all', 'whatsapp', 'telegram', 'discord', or 'website'"),
    target: str | None = Query(default=None, description="Optional target override (e.g. phone/chatId)"),
):
    """
    Triggers formatted Spot Gold intelligence dispatch across selected broadcast channels.
    """
    from app.services.broadcast_service import BroadcastService
    b_svc = BroadcastService()
    channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
    overrides = {"whatsapp": target} if target else None
    return await b_svc.broadcast_multichannel(category="xau", channels=channels, target_overrides=overrides)


# =====================================================================
# 3. 🏛️ BACKWARDS COMPATIBILITY (Hidden from Swagger /docs)
# =====================================================================

@router.get("/fundamental", include_in_schema=False)
async def get_gold_fundamental():
    overview = await fundamental_service.get_global_macro_fundamental()
    return overview.gold_xauusd


@router.get("/macro-drivers", include_in_schema=False)
async def get_gold_macro_drivers():
    overview = await fundamental_service.get_global_macro_fundamental()
    gold_data = overview.gold_xauusd
    return {
        "asset": "Spot Gold (XAU/USD)",
        "spot_price_usd": gold_data.spot_price_usd,
        "drivers": {
            "real_yield_impact": f"US 10Y TIPS: {gold_data.us_10y_tips_real_yield_pct}%",
            "dollar_correlation": f"DXY Index: {gold_data.dxy_dollar_index}",
            "central_bank_purchases_tonnes": gold_data.central_bank_net_accumulation_tonnes,
            "cost_support_floor_usd": gold_data.aisc_mining_floor_usd,
        },
        "safe_haven_regime": gold_data.safe_haven_regime,
        "recommendation": gold_data.recommendation,
        "thesis": gold_data.thesis,
    }


@router.get("/proxies", include_in_schema=False)
async def get_gold_proxies():
    return {
        "asset": "Gold Proxies & Equities",
        "us_benchmark_etfs": [
            {"ticker": "$GLD", "name": "SPDR Gold Shares"},
            {"ticker": "$IAU", "name": "iShares Gold Trust"},
            {"ticker": "$GDX", "name": "VanEck Gold Miners ETF"},
        ],
        "us_mining_stocks": [
            {"ticker": "$NEM", "name": "Newmont Corporation"},
            {"ticker": "$GOLD", "name": "Barrick Gold Corporation"},
        ],
        "idx_mining_stocks": [
            {"ticker": "$ANTM", "name": "Aneka Tambang"},
            {"ticker": "$BRMS", "name": "Bumi Resources Minerals"},
            {"ticker": "$MDKA", "name": "Merdeka Copper Gold"},
        ],
    }
