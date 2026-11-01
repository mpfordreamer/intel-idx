from fastapi import APIRouter, HTTPException, Query, status
from app.schemas.sector_schema import (
    SectorRecommendationsResponse,
    SectorDetailResponse,
)
from app.schemas.fundamental_schema import IDXFundamentalResponse
from app.services.sector_service import SectorIntelligenceService
from app.services.ihsg_service import IHSGDossierService
from app.services.fundamental_service import FundamentalAIService
from app.services.idx_stock_service import IDXStockService
from app.utils.logger import get_logger

logger = get_logger("routers.idx")

router = APIRouter(prefix="/api/v1/idx", tags=["IDX Intelligence"])
sector_service = SectorIntelligenceService()
emiten_service = IHSGDossierService()
fundamental_service = FundamentalAIService()
idx_stock_service = IDXStockService()


# =====================================================================
# 1. 🇮🇩 SEKTOR PASAR MODAL INDONESIA (11 Sektor IDX-IC)
# =====================================================================

@router.get(
    "/sectors",
    summary="Get IDX domestic sector intelligence recommendations",
    status_code=status.HTTP_200_OK,
)
async def get_idx_sectors():
    """
    Returns latest sector recommendations and stances across the 11 official BEI sectors.
    """
    return sector_service.get_latest_recommendations(category="idx")


@router.get(
    "/sectors/{sector_key}",
    response_model=SectorDetailResponse,
    summary="Get deep-dive recommendations and underlying articles for an IDX sector",
    status_code=status.HTTP_200_OK,
)
async def get_idx_sector_detail(sector_key: str):
    """
    Returns detailed stance, AI thesis, and underlying news articles for a single IDX sector.
    """
    detail = sector_service.get_sector_detail(category="idx", sector_key=sector_key)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"IDX sector '{sector_key}' not found.",
        )
    return detail


# =====================================================================
# 2. 🏛️ SAHAM BEI, VALUASI ALL-IN-ONE & PENCARIAN
# =====================================================================

@router.get(
    "/stocks/{ticker}",
    summary="Get all-in-one IDX stock intelligence, Piotroski, Altman Z, Buffett Moat, & dual output",
    status_code=status.HTTP_200_OK,
)
async def get_idx_stock_all_in_one(ticker: str):
    """
    Unified endpoint: All-in-one issuer profile, conglomerate ownership,
    quantitative Piotroski F-score, Altman Z-score, Buffett Moat, Lynch GARP, and social_text.
    """
    try:
        return await idx_stock_service.get_stock_detail(ticker=ticker)
    except Exception as e:
        logger.error(f"Error retrieving IDX stock detail for {ticker}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate stock intelligence for '{ticker}': {str(e)}",
        )


@router.get(
    "/stocks/{ticker}/forensics",
    summary="Get qualitative or quantitative forensic equity analysis (Dual Engine: Hermes or LangGraph)",
    status_code=status.HTTP_200_OK,
)
async def get_idx_stock_forensics(
    ticker: str,
    engine: str | None = Query(
        default=None,
        description="Analysis engine: 'hermes' (deep cognitive dossier) or 'langgraph' (fast quantitative)"
    ),
):
    """
    Executes forensic equity analysis via Dual-Engine Architecture:
    - 'hermes'    : Investigates beneficial ownership, conglomerate ties, repo risks, and RUPSLB disclosures.
    - 'langgraph' : Instant solvency, Piotroski F-score, Altman Z, Buffett Moat, and consensus breakdown.
    Default engine is controlled via DEFAULT_ANALYSIS_ENGINE in .env.
    """
    from app.services.engine_orchestrator import EngineOrchestrator
    orchestrator = EngineOrchestrator()
    try:
        return await orchestrator.execute_emiten_forensics(ticker=ticker, market="idx", engine=engine)
    except Exception as e:
        logger.error(f"Error in IDX stock forensics for {ticker}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Forensic investigation failed: {str(e)}",
        )



@router.get(
    "/stocks",
    summary="Search IDX stocks multi-criteria, conglomerates view, or stats",
    status_code=status.HTTP_200_OK,
)
async def search_idx_stocks(
    q: str | None = Query(default=None, description="Search keyword (ticker, company name, or PSP)"),
    view: str | None = Query(default=None, description="Alternative view: 'stats' for market statistics or 'conglomerates' for conglomerate group trees"),
    limit: int = Query(default=20, ge=1, le=100, description="Max results to return"),
):
    """
    Unified search endpoint over 955 official BEI stocks, conglomerate groups, and market statistics.
    """
    return await idx_stock_service.search_stocks(query=q, view=view, limit=limit)


@router.get(
    "/stocks/suggest",
    summary="Autocomplete search suggestion for IDX BEI stocks",
    status_code=status.HTTP_200_OK,
)
async def suggest_idx_stocks(
    q: str = Query(..., min_length=1, description="Search keyword"),
    limit: int = Query(default=10, ge=1, le=30),
):
    """Fast autocomplete query returning ticker, company name, and sector for IDX stocks."""
    res = await idx_stock_service.search_stocks(query=q, limit=limit)
    return {
        "status": "success",
        "query": q,
        "suggestions": [
            {
                "symbol": r.get("ticker", ""),
                "name": r.get("company_name", ""),
                "market": "IDX",
                "sector": r.get("sector", "IDX Equities"),
            }
            for r in res.get("results", [])
        ],
    }


@router.get(
    "/news",
    summary="Get real-time IDX corporate actions & domestic market news feed",
    status_code=status.HTTP_200_OK,
)
async def get_idx_news():
    """
    Returns real-time BEI corporate action disclosure and domestic market news headlines.
    """
    return await idx_stock_service.get_news()


# =====================================================================
# 3. ⚡ SCRAPER PIPELINE & ALERTING
# =====================================================================

@router.post(
    "/scrapers/run",
    summary="Trigger domestic news scrapers and refresh IDX intelligence",
    status_code=status.HTTP_200_OK,
)
async def run_idx_scrapers(broadcast: bool = Query(default=False, description="Broadcast to IDX Intel AI channel if true")):
    """
    Executes domestic news scrapers, analyzes IDX sectors, and optionally dispatches alert.
    """
    try:
        result = await sector_service.run_full_sector_pipeline(broadcast=broadcast)
        return {
            "status": "success",
            "message": "IDX sector pipeline executed successfully",
            "articles_scraped": result.articles_scraped,
            "sectors_analyzed": len([r for r in result.recommendations if r.category == "idx"]),
            "broadcast_sent": result.broadcast_sent.get("idx_sent", False),
        }
    except Exception as e:
        logger.error("Failed to run IDX scraper pipeline", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute IDX pipeline: {str(e)}",
        )


@router.post(
    "/broadcast",
    summary="Broadcast IDX sector intelligence to WhatsApp, Telegram, Discord, or Website",
    status_code=status.HTTP_200_OK,
)
async def broadcast_idx_report(
    channel: str = Query(default="whatsapp", description="Target platform: 'whatsapp', 'telegram', 'discord', 'website', or 'all'"),
    target_chat_id: str | None = Query(default=None, description="Optional override WhatsApp Chat ID / target"),
):
    """
    Manually triggers formatted alert dispatch to IDX Intel AI broadcast channels.
    """
    if channel != "whatsapp":
        from app.services.broadcast_service import BroadcastService
        b_svc = BroadcastService()
        channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
        overrides = {"whatsapp": target_chat_id} if target_chat_id else None
        res = await b_svc.broadcast_multichannel(category="idx", channels=channels, target_overrides=overrides)
        return {
            "status": res.status,
            "category": "idx",
            "platforms_dispatched": res.platforms_dispatched,
            "delivered": res.status in ("success", "partial_success"),
        }
    else:
        success = await sector_service.dispatch_idx_report(target_chat_id=target_chat_id)
        return {
            "status": "success" if success else "failed",
            "chat_id_used": target_chat_id or "default_idx_channel",
            "delivered": success,
        }


# =====================================================================
# 4. 🏛️ BACKWARDS COMPATIBILITY (Hidden from Swagger /docs)
# =====================================================================

@router.get("/entities/stats", include_in_schema=False)
async def get_universe_stats():
    return await emiten_service.get_stats()

@router.get("/entities/conglomerates", include_in_schema=False)
async def get_conglomerates():
    return await emiten_service.get_all_conglomerates()

@router.get("/entities/search", include_in_schema=False)
async def search_emitens(q: str = Query(..., min_length=2), limit: int = Query(default=20)):
    results = await emiten_service.search_emitens(query=q, limit=limit)
    return {"query": q, "total_results": len(results), "results": results}

@router.get("/entities/{ticker}", include_in_schema=False)
async def get_emiten_dossier(ticker: str):
    clean_ticker = ticker.upper().replace("$", "").strip()
    profile = await emiten_service.get_emiten_profile(clean_ticker)
    if not profile:
        raise HTTPException(status_code=404, detail="Emiten not found")
    return {"ticker": clean_ticker, "profile": profile, "rag_prompt_injection": emiten_service.format_dossier_text(profile)}

@router.post("/entities/seed", include_in_schema=False)
async def seed_emiten_universe():
    from scripts.seed_ihsg_rag import run_seed
    return await run_seed()

@router.delete("/entities/{ticker}/cache", include_in_schema=False)
async def invalidate_emiten_cache(ticker: str):
    clean_ticker = ticker.upper().replace("$", "").strip()
    cleared = await emiten_service.invalidate_cache(clean_ticker)
    return {"ticker": clean_ticker, "cache_invalidated": cleared}

@router.delete("/entities/cache/all", include_in_schema=False)
async def invalidate_all_emiten_cache():
    count = await emiten_service.invalidate_all_cache()
    return {"keys_cleared": count}

@router.get("/fundamental/{ticker}", include_in_schema=False)
async def get_idx_stock_fundamental(ticker: str):
    clean_ticker = ticker.upper().replace("$", "").strip()
    return await fundamental_service.get_idx_fundamental(clean_ticker)
