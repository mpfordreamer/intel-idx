from fastapi import APIRouter, Depends, HTTPException, Query, status
from typing import Optional, Dict, Any

from app.schemas.sector_schema import (
    SectorRecommendationsResponse,
    SectorDetailResponse,
)
from app.schemas.fundamental_schema import IDXFundamentalResponse
from app.schemas.top_down_schema import (
    TopDownIHSGAnalysisResponse,
    IndonesianMacroSubagentOutput,
    CommodityProxyRadarResponse,
)
from app.services.auth_service import require_admin_or_api_secret
from app.services.sector_service import SectorIntelligenceService
from app.services.ihsg_service import IHSGDossierService
from app.services.fundamental_service import FundamentalAIService
from app.services.idx_stock_service import IDXStockService
from app.utils.logger import get_logger
from app.schemas.market_data_schema import IndexOverviewResponse, StockMoversResponse
from app.services.market_overview_service import MarketOverviewService

logger = get_logger("routers.idx")

router = APIRouter(prefix="/api/v1/idx", tags=["IDX Intelligence"])
sector_service = SectorIntelligenceService()
emiten_service = IHSGDossierService()
fundamental_service = FundamentalAIService()
idx_stock_service = IDXStockService()


# 0. 🏛️ TOP-DOWN FUNDAMENTAL & MAKRO INDONESIA (7 VARIABEL MAKRO RI)

@router.get(
    "/top-down-analysis",
    response_model=TopDownIHSGAnalysisResponse,
    summary="Get Indonesian top-down fundamental analysis",
    status_code=status.HTTP_200_OK,
)
async def get_idx_top_down_analysis(
    force_refresh: bool = Query(default=False, description="Paksa refresh analisis dari sumber live"),
):
    """
    Mengembalikan pohon analisis fundamental Top-Down IHSG:
    - Tingkat 1: 7 Variabel Makroekonomi Indonesia (PDB, Inflasi, BI-Rate, Kurs Rupiah, Defisit APBN, Investasi Swasta, Neraca Perdagangan)
    - Tingkat 2: Kondisi Sektoral Industri BEI (Pertumbuhan kredit OJK, insentif fiskal & kemudahan investasi)
    - Tingkat 3: Kurasi Emiten Pilihan dengan atribusi 3 lapis Top-Down
    """
    from app.services.hermes_service import HermesService
    hermes_svc = HermesService()
    try:
        return await hermes_svc.get_top_down_ihsg_analysis(force_refresh=force_refresh)
    except Exception as e:
        logger.error(f"Error generating Top-Down IHSG analysis: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate Top-Down analysis: {str(e)}",
        )


@router.get(
    "/macro-subagent",
    response_model=IndonesianMacroSubagentOutput,
    summary="Get Indonesian macro analysis and IHSG outlook",
    status_code=status.HTTP_200_OK,
)
async def get_idx_macro_subagent(
    force_refresh: bool = Query(default=False, description="Force live refresh bypassing cached analysis"),
):
    """
    Evaluate Indonesian macroeconomic indicators and generate an objective IHSG directional stance.

    **Data Source & Caching:** Trading Economics & Yahoo Finance persisted in Redis and `backend/cache/idx/macro_subagent_latest.json`.
    **Notes:** Pass `force_refresh=true` to bypass warm cache.
    """
    from app.services.hermes_service import HermesService
    hermes_svc = HermesService()
    try:
        return await hermes_svc.get_indonesian_macro_subagent(force_refresh=force_refresh)
    except Exception as e:
        logger.error(f"Error executing IndonesianMacroSubagent: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute IndonesianMacroSubagent: {str(e)}",
        )


@router.get(
    "/commodity-proxies",
    response_model=CommodityProxyRadarResponse,
    summary="Get commodity radar and IDX proxy equities",
    status_code=status.HTTP_200_OK,
)
async def get_idx_commodity_proxies(
    force_refresh: bool = Query(default=False, description="Paksa refresh quotes komoditas live"),
):
    """
    Mengembalikan data radar proksi saham komoditas BEI:
    - Kenaikan harga fisik komoditas acuan dunia (Emas, Tembaga, Nikel, Batubara, CPO, Minyak, Timah)
    - Saham proksi trading di BEI (ARCI, ANTM, HRTA, AMMN, BRMS, INCO, ADRO, TAPG, MEDC, TINS, dll.)
    - Best option badge (Gold Catalyst, Copper Catalyst, dll.)
    - Multi-Tier Cache di backend/cache/commodity/commodity_proxies_latest.json
    """
    from app.services.hermes_service import HermesService
    hermes_svc = HermesService()
    try:
        return await hermes_svc.get_commodity_equity_proxies(force_refresh=force_refresh)
    except Exception as e:
        logger.error(f"Error fetching commodity equity proxies: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch commodity equity proxies: {str(e)}",
        )


# 1. 🇮🇩 SEKTOR PASAR MODAL INDONESIA (11 Sektor IDX-IC)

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


# 2. 🏛️ SAHAM BEI, VALUASI ALL-IN-ONE & PENCARIAN

@router.get('/indices', response_model=IndexOverviewResponse)
async def get_idx_indices_overview(force_refresh: bool = Query(default=False)):
    try:
        return await MarketOverviewService.get_indices_overview(force_refresh=force_refresh)
    except Exception:
        logger.error('IDX indices overview failed', exc_info=True)
        raise HTTPException(status_code=500, detail='Market overview unavailable')


@router.get('/stocks/movers', response_model=StockMoversResponse)
async def get_idx_stock_movers(force_refresh: bool = Query(default=False)):
    try:
        return await MarketOverviewService.get_stock_movers('idx', force_refresh=force_refresh)
    except Exception:
        logger.error('IDX movers failed', exc_info=True)
        raise HTTPException(status_code=500, detail='Market movers unavailable')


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
    engine: Optional[str] = Query(
        default=None,
        description="Analysis engine: 'hermes' (deep cognitive dossier) or 'langgraph' (fast quantitative)",
    ),
    router_mode: Optional[str] = Query(
        default=None,
        alias="router",
        description="Optional AI router override for /ihsg: 'default', 'bifrost', or '9router'",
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
        return await orchestrator.execute_emiten_forensics(
            ticker=ticker,
            market="idx",
            engine=engine,
            router_mode=router_mode,
        )
    except Exception as e:
        logger.error(f"Error in IDX stock forensics for {ticker}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Forensic investigation failed: {str(e)}",
        )


@router.get(
    "/stocks",
    summary="Search IDX stocks multi-criteria, sector filtering, conglomerates, or stats",
    status_code=status.HTTP_200_OK,
)
async def search_idx_stocks(
    q: Optional[str] = Query(default=None, description="Search keyword (ticker, company name, or PSP)"),
    sector: Optional[str] = Query(default=None, description="Filter by sector (e.g. Financials, Energy, Basic Materials)"),
    view: Optional[str] = Query(default=None, description="Alternative view: 'stats' or 'conglomerates'"),
    limit: int = Query(default=20, ge=1, le=100, description="Max results to return"),
):
    """
    Unified search endpoint over 955 official BEI stocks, sector filtering, and market statistics.
    Symmetrically harmonized with US search endpoint.
    """
    return await idx_stock_service.search_stocks(query=q, sector=sector, view=view, limit=limit)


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


# 3. 👑 KONGLOMERASI & STRUKTUR KEPEMILIKAN

@router.get(
    "/conglomerates",
    summary="Get Top 200 Indonesian Conglomerates & Business Groups",
    status_code=status.HTTP_200_OK,
)
async def get_idx_conglomerates():
    """
    Returns structured list of Top 200 Indonesian Conglomerates and their constituent BEI tickers.
    Symmetrically mirrors the US /conglomerates endpoint.
    """
    return await idx_stock_service.get_all_conglomerates()


@router.get(
    "/conglomerates/{group_id}",
    summary="Get detail and constituent tickers of a specific Indonesian conglomerate group",
    status_code=status.HTTP_200_OK,
)
async def get_idx_conglomerate_detail(group_id: str):
    """
    Retrieves deep dossier and affiliated issuers for a specific conglomerate group.
    """
    detail = await idx_stock_service.get_conglomerate_detail(group_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conglomerate group '{group_id}' not found.",
        )
    return detail


@router.get(
    "/quote/{ticker}",
    summary="Get real-time IDX stock quote, company profile, and basic metrics",
    status_code=status.HTTP_200_OK,
)
async def get_idx_stock_quote(ticker: str):
    """
    Returns real-time quote, company profile, and basic metrics for target IDX stock.
    Symmetrically mirrors the US /quote/{ticker} endpoint.
    """
    return await idx_stock_service.get_quote(ticker)


@router.get(
    "/dossier/{ticker}",
    summary="Get BEI Constituent Entity Dossier for RAG Prompt Injection",
    status_code=status.HTTP_200_OK,
)
async def get_idx_emiten_dossier(ticker: str):
    """
    Returns official BEI corporate identity, conglomerate ties, and formatted RAG prompt block.
    Symmetrically mirrors the US /dossier/{ticker} endpoint.
    """
    data = await idx_stock_service.get_dossier_detail(ticker)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Emiten '{ticker}' not found in BEI database",
        )
    return data


@router.get(
    "/stocks/{ticker}/insider",
    summary="Get Beneficial Ownership & Controlling Shareholder (PSP) disclosures for IDX emiten",
    status_code=status.HTTP_200_OK,
)
async def get_idx_stock_insider(ticker: str):
    """
    Returns controlling shareholders (PSP), director/commissioner stakes (>5%), and beneficial owners.
    Symmetrically mirrors the US /stocks/{ticker}/insider endpoint.
    """
    return await idx_stock_service.get_insider_trades(ticker)


@router.get(
    "/news",
    summary="Get real-time IDX corporate actions & domestic market news feed",
    status_code=status.HTTP_200_OK,
)
async def get_idx_news(
    limit: int = Query(default=20, ge=1, le=20, description="Max news items to return (capped at 20)"),
    include_briefing: bool = Query(default=True, description="Whether to include daily AI macro/commodity/politic briefing"),
    force_refresh: bool = Query(default=False, description="Force re-generation of news & briefing cache"),
):
    """
    Returns real-time BEI corporate action disclosure and domestic market news headlines
    filtered by Macro, Commodities, and Speculative Politics with dual-tier AI briefing.
    """
    return await idx_stock_service.get_news(
        limit=limit,
        include_briefing=include_briefing,
        force_refresh=force_refresh,
    )


# Scraper pipeline and alerting

@router.post(
    "/scrapers/run",
    summary="Trigger domestic news scrapers and refresh IDX intelligence",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def run_idx_scrapers(broadcast: bool = Query(default=False, description="Send the commodities report to the announcements group if true")):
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


# Disabled: the group only gets the daily digest from market_digest_service.py.
# @router.post(
#     "/broadcast",
#     summary="Broadcast IDX sector intelligence to WhatsApp, Telegram, Discord, or Website",
#     status_code=status.HTTP_200_OK,
#     dependencies=[Depends(require_admin_or_api_secret)],
# )
# async def broadcast_idx_report(
#     channel: str = Query(default="whatsapp", description="Target platform: 'whatsapp', 'telegram', 'discord', 'website', or 'all'"),
#     target_chat_id: Optional[str] = Query(default=None, description="Optional override WhatsApp Chat ID / target"),
# ):
#     """
#     Manually triggers formatted alert dispatch to IDX Intel AI broadcast channels.
#     """
#     if channel != "whatsapp":
#         from app.services.broadcast_service import BroadcastService
#         b_svc = BroadcastService()
#         channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
#         overrides = {"whatsapp": target_chat_id} if target_chat_id else None
#         res = await b_svc.broadcast_multichannel(category="idx", channels=channels, target_overrides=overrides)
#         return {
#             "status": res.status,
#             "category": "idx",
#             "platforms_dispatched": res.platforms_dispatched,
#             "delivered": res.status in ("success", "partial_success"),
#         }
#     else:
#         success = await sector_service.dispatch_idx_report(target_chat_id=target_chat_id)
#         return {
#             "status": "success" if success else "failed",
#             "chat_id_used": target_chat_id or "default_idx_channel",
#             "delivered": success,
#         }


# 5. 🏛️ BACKWARDS COMPATIBILITY (Hidden from Swagger /docs)

@router.get("/entities/stats", include_in_schema=False)
async def get_universe_stats():
    return await emiten_service.get_stats()

@router.get("/entities/conglomerates", include_in_schema=False)
async def get_conglomerates_legacy():
    return await emiten_service.get_all_conglomerates()

@router.get("/entities/search", include_in_schema=False)
async def search_emitens(q: str = Query(..., min_length=2), limit: int = Query(default=20)):
    results = await emiten_service.search_emitens(query=q, limit=limit)
    return {"query": q, "total_results": len(results), "results": results}

@router.get("/entities/{ticker}", include_in_schema=False)
async def get_emiten_dossier_legacy(ticker: str):
    clean_ticker = ticker.upper().replace("$", "").strip()
    profile = await emiten_service.get_emiten_profile(clean_ticker)
    if not profile:
        raise HTTPException(status_code=404, detail="Emiten not found")
    return {"ticker": clean_ticker, "profile": profile, "rag_prompt_injection": emiten_service.format_dossier_text(profile)}

@router.post("/entities/seed", include_in_schema=False, dependencies=[Depends(require_admin_or_api_secret)])
async def seed_emiten_universe():
    from scripts.seed_ihsg_rag import run_seed
    return await run_seed()

@router.delete("/entities/{ticker}/cache", include_in_schema=False, dependencies=[Depends(require_admin_or_api_secret)])
async def invalidate_emiten_cache(ticker: str):
    clean_ticker = ticker.upper().replace("$", "").strip()
    cleared = await emiten_service.invalidate_cache(clean_ticker)
    return {"ticker": clean_ticker, "cache_invalidated": cleared}

@router.delete("/entities/cache/all", include_in_schema=False, dependencies=[Depends(require_admin_or_api_secret)])
async def invalidate_all_emiten_cache():
    count = await emiten_service.invalidate_all_cache()
    return {"keys_cleared": count}

@router.get(
    "/stocks/{ticker}/fundamental",
    response_model=IDXFundamentalResponse,
    summary="Get official Yahoo Finance and BEI fundamental ratios for ticker",
    status_code=status.HTTP_200_OK,
)
@router.get("/fundamental/{ticker}", include_in_schema=False)
async def get_idx_stock_fundamental(ticker: str):
    """Retrieve official Yahoo Finance and IDX fundamental valuation ratios for an Indonesian ticker.

    Data Source & Caching:
    - Aggregates valuation, profitability, balance sheet, and cash flow metrics via fundamental_service.

    Notes:
    - Normalizes ticker symbols by stripping `$` prefixes and converting to uppercase before lookup.
    """
    clean_ticker = ticker.upper().replace("$", "").strip()
    return await fundamental_service.get_idx_fundamental(clean_ticker)
