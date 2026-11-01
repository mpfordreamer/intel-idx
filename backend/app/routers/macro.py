from fastapi import APIRouter, HTTPException, Query, status
from app.schemas.sector_schema import (
    SectorRecommendationsResponse,
    SectorDetailResponse,
)
from app.schemas.fundamental_schema import (
    GlobalMacroFundamentalResponse,
)
from app.services.sector_service import SectorIntelligenceService
from app.services.fundamental_service import FundamentalAIService
from app.services.macro_service import MacroService
from app.utils.logger import get_logger

logger = get_logger("routers.macro")

router = APIRouter(prefix="/api/v1/macro", tags=["Global Macro and Commodities"])
sector_service = SectorIntelligenceService()
fundamental_service = FundamentalAIService()
macro_service = MacroService()


# =====================================================================
# 1. 🌐 GLOBAL MACRO DASHBOARD OVERVIEW
# =====================================================================

@router.get(
    "/overview",
    summary="Get unified global macro overview: Spot Gold, Bitcoin, 12 Commodities, & social_text",
    status_code=status.HTTP_200_OK,
)
async def get_macro_overview(
    session: str = Query(default="Morning Commodity Briefing", description="Session label")
):
    """
    Unified endpoint: Real-time Spot Gold (XAU/USD with TIPS & DXY),
    Bitcoin (halving & institutional flows), 12 physical benchmark commodities, and dual output.
    """
    try:
        return await macro_service.get_overview(session=session)
    except Exception as e:
        logger.error(f"Error generating macro overview: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate macro overview: {str(e)}",
        )


@router.get(
    "/stocks/browse",
    summary="Browse multi-asset stocks grid feed (IDX, US S&P 500, Congress Trades, BTC, XAU)",
    status_code=status.HTTP_200_OK,
)
async def browse_multi_asset_stocks(
    market: str = Query(default="all", description="Market category: 'all', 'idx', 'us', 'btc', 'xau', or 'congress'"),
    q: str | None = Query(default=None, description="Search keyword"),
    sector: str | None = Query(default=None, description="GICS or IDX sector filter"),
    page: int = Query(default=1, ge=1, description="Page number"),
    limit: int = Query(default=24, ge=1, le=100, description="Items per page"),
):
    """
    Unified multi-asset feed powering the Stocks Intelligence Grid Dashboard.
    Combines BEI 955 stocks, S&P 500 constituents, Congress trade records, Bitcoin, and Gold.
    """
    from app.services.unified_stock_service import UnifiedStockService
    unified_svc = UnifiedStockService()
    try:
        return await unified_svc.browse_stocks(
            market=market,
            query=q,
            sector=sector,
            page=page,
            limit=limit,
        )
    except Exception as e:
        logger.error(f"Error browsing multi-asset stocks: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to browse stocks: {str(e)}",
        )


# =====================================================================
# 2. 🌐 12 KOMODITAS FISIK GLOBAL & PROKSI ETF ACUAN
# =====================================================================

@router.get(
    "/commodities",
    response_model=SectorRecommendationsResponse,
    summary="Get 12 Global Commodities intelligence and momentum recommendations",
    status_code=status.HTTP_200_OK,
)
async def get_commodities():
    """
    Returns latest stance, AI analysis, and proxy instruments/ETFs for 12 key global commodities:
    Gold, Silver, Copper, Aluminium, Nickel, Tin, Coal, Crude Oil, CPO, Natural Gas, Lithium, and Uranium.
    """
    return sector_service.get_latest_recommendations(category="commodity")


@router.get(
    "/commodities/{commodity_key}",
    summary="Get deep-dive recommendations and underlying articles for a specific commodity",
    status_code=status.HTTP_200_OK,
)
async def get_commodity_detail(commodity_key: str):
    """
    Returns detailed stance, AI thesis, and underlying news articles for a single commodity.
    """
    detail = await macro_service.get_commodity_detail(commodity_key=commodity_key)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Commodity '{commodity_key}' not found.",
        )
    return detail


# =====================================================================
# 3. 📰 BERITA MAKRO GLOBAL REAL-TIME
# =====================================================================

@router.get(
    "/news",
    summary="Get real-time global macroeconomic news: Fed, CPI, Tariffs, Energy",
    status_code=status.HTTP_200_OK,
)
async def get_macro_news():
    """
    Returns real-time global macroeconomic and commodity news headlines.
    Clean boundary: filters in service layer, zero logic in router.
    """
    return await macro_service.get_news()


# =====================================================================
# 4. 📢 TERNAK SAHAM NEWS BROADCASTING
# =====================================================================

@router.post(
    "/broadcast",
    summary="Broadcast Global Macro & Commodities report to WhatsApp, Telegram, Discord, or Website",
    status_code=status.HTTP_200_OK,
)
async def broadcast_macro_report(
    channel: str = Query(default="whatsapp", description="Target platform: 'whatsapp', 'telegram', 'discord', 'website', or 'all'"),
    session: str = Query(default="Manual Trigger", description="Session label (e.g. Morning Commodity Briefing)"),
    target_chat_id: str | None = Query(default=None, description="Optional override WhatsApp Chat ID / target"),
    force: bool = Query(default=False, description="Bypass idempotency guard and force dispatch even if already sent today"),
):
    """
    Triggers on-demand generation and dispatch of the Ternak Saham News macro report.
    """
    if channel != "whatsapp":
        from app.services.broadcast_service import BroadcastService
        b_svc = BroadcastService()
        channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
        overrides = {"whatsapp": target_chat_id} if target_chat_id else None
        res = await b_svc.broadcast_multichannel(category="macro", channels=channels, target_overrides=overrides)
        return {
            "status": res.status,
            "category": "macro",
            "platforms_dispatched": res.platforms_dispatched,
            "delivered": res.status in ("success", "partial_success"),
            "session": session,
        }
    else:
        result = await sector_service.generate_and_dispatch_daily_ternak_news(
            session_name=session,
            target_chat_id=target_chat_id,
            force=force,
        )
        return {
            "status": "success" if result.get("delivered") else ("skipped" if result.get("idempotent_skip") else "failed"),
            "chat_id_used": result.get("chat_id"),
            "delivered": result.get("delivered"),
            "session": result.get("session"),
            "timestamp": result.get("timestamp"),
            "idempotent_skip": result.get("idempotent_skip", False),
            "reason": result.get("reason"),
            "error": result.get("error"),
        }


# =====================================================================
# 5. 🏛️ BACKWARDS COMPATIBILITY (Hidden from Swagger /docs)
# =====================================================================

@router.get("/fundamental/overview", include_in_schema=False)
async def get_macro_fundamental_overview_legacy(session: str = Query(default="Morning Commodity Briefing")):
    return await fundamental_service.get_global_macro_fundamental(session_name=session)

@router.post("/weekly-broadcast", include_in_schema=False)
async def broadcast_weekly_sector_radar(target_chat_id: str | None = Query(default=None), force: bool = Query(default=False)):
    return await sector_service.generate_and_dispatch_weekly_sector_radar(target_chat_id=target_chat_id, force=force)

@router.get("/schedule-status", include_in_schema=False)
async def get_schedule_status():
    from app.config import get_settings
    from app.scheduler import scheduler
    settings = get_settings()
    utc_hour = (settings.TERNAK_NEWS_CRON_HOUR_WIB - 7) % 24
    jobs_info = []
    for job in scheduler.get_jobs():
        next_run = getattr(job, "next_run_time", getattr(job, "next_fire_time", None))
        jobs_info.append({"id": job.id, "name": job.name, "next_run_time": next_run.isoformat() if next_run else None, "trigger": str(job.trigger)})
    state = await sector_service.get_daily_news_state()
    is_sent_today = await sector_service.is_daily_news_already_sent_today()
    return {
        "enabled": getattr(settings, "TERNAK_NEWS_DAILY_ENABLED", True),
        "scheduled_time_wib": f"{settings.TERNAK_NEWS_CRON_HOUR_WIB:02d}:{settings.TERNAK_NEWS_CRON_MINUTE_WIB:02d} WIB",
        "scheduled_time_utc": f"{utc_hour:02d}:{settings.TERNAK_NEWS_CRON_MINUTE_WIB:02d} UTC",
        "catchup_enabled": getattr(settings, "TERNAK_NEWS_DAILY_CATCHUP_ENABLED", True),
        "startup_delay_seconds": getattr(settings, "TERNAK_NEWS_STARTUP_DELAY_SECONDS", 15),
        "target_chat_id": settings.BROADCAST_CHAT_ID_TERNAK_NEWS,
        "is_sent_today": is_sent_today,
        "last_dispatch_state": state,
        "active_scheduler_jobs": jobs_info,
    }
