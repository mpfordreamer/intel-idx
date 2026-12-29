from fastapi import APIRouter, Depends, HTTPException, Query, status
from typing import Optional, Dict, Any

from app.schemas.sector_schema import (
    SectorRecommendationsResponse,
    SectorDetailResponse,
)
from app.schemas.fundamental_schema import USFundamentalResponse
from app.schemas.top_down_schema import USMacroSubagentOutput
from app.services.auth_service import require_admin_or_api_secret
from app.services.sector_service import SectorIntelligenceService
from app.services.fundamental_service import FundamentalAIService
from app.services.us_stock_service import USStockService, USUniverseUnavailableError
from app.utils.logger import get_logger
from app.schemas.market_data_schema import IndexOverviewResponse, StockMoversResponse
from app.services.market_overview_service import MarketOverviewService

logger = get_logger("routers.us")

router = APIRouter(prefix="/api/v1/us", tags=["US Intelligence"])
sector_service = SectorIntelligenceService()
fundamental_service = FundamentalAIService()
us_stock_service = USStockService()


# 0. 🇺🇸 US MACRO SUBAGENT & WALL STREET HEALTH ANALYSIS (S&P 500)

@router.get(
    "/macro-subagent",
    response_model=USMacroSubagentOutput,
    summary="Get US macroeconomic analysis and Wall Street outlook",
    status_code=status.HTTP_200_OK,
)
async def get_us_macro_subagent(
    force_refresh: bool = Query(default=False, description="Force live refresh bypassing cached US macro analysis"),
):
    """
    Evaluate US macroeconomic indicators and generate an objective Wall Street stance.

    **Data Source & Caching:** Trading Economics & Yahoo Finance persisted in Redis and `backend/cache/us/macro_subagent_latest.json`.
    **Notes:** Pass `force_refresh=true` to recompute immediately.
    """
    from app.services.hermes_service import HermesService
    hermes_svc = HermesService()
    try:
        return await hermes_svc.get_us_macro_subagent(force_refresh=force_refresh)
    except Exception as e:
        logger.error(f"Error executing USMacroSubagent: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute USMacroSubagent: {str(e)}",
        )


# 1. 🇺🇸 SEKTOR PASAR MODAL US & BENCHMARK ETFS (S&P 500, NASDAQ, SEMIS)

@router.get(
    "/sectors",
    summary="Get US Intelligence sector recommendations (S&P 500, NASDAQ, Mega-Tech, Semis, US ETFs)",
    status_code=status.HTTP_200_OK,
)
async def get_us_sectors():
    """
    Returns latest sector recommendations and stances across Wall Street indices,
    leading US sectors, and US-listed benchmark ETFs (SPY, QQQ, DIA, IWM, SMH, XLK, etc.).
    """
    return sector_service.get_latest_recommendations(category="sp500")


@router.get(
    "/sectors/{sector_key}",
    response_model=SectorDetailResponse,
    summary="Get deep-dive recommendations and underlying articles for a US sector",
    status_code=status.HTTP_200_OK,
)
async def get_us_sector_detail(sector_key: str):
    """
    Returns detailed stance, AI thesis, and underlying news articles for a single US sector.
    """
    detail = sector_service.get_sector_detail(category="sp500", sector_key=sector_key)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"US sector '{sector_key}' not found.",
        )
    return detail


# 2. 🏛️ SAHAM US, VALUASI ALL-IN-ONE & PENCARIAN S&P 500

@router.get('/indices', response_model=IndexOverviewResponse)
async def get_us_indices_overview(force_refresh: bool = Query(default=False)):
    try:
        return await MarketOverviewService.get_indices_overview(force_refresh=force_refresh)
    except Exception:
        logger.error('US indices overview failed', exc_info=True)
        raise HTTPException(status_code=500, detail='Market overview unavailable')


@router.get('/stocks/movers', response_model=StockMoversResponse)
async def get_us_stock_movers(force_refresh: bool = Query(default=False)):
    try:
        return await MarketOverviewService.get_stock_movers('us', force_refresh=force_refresh)
    except (FileNotFoundError, USUniverseUnavailableError):
        raise HTTPException(status_code=503, detail='Local S&P 500 universe unavailable')
    except Exception:
        logger.error('US movers failed', exc_info=True)
        raise HTTPException(status_code=500, detail='Market movers unavailable')


@router.get(
    "/stocks/{ticker}",
    summary="Get all-in-one Wall Street equity intelligence, Forward P/E, PEG, Moat, & dual output",
    status_code=status.HTTP_200_OK,
)
async def get_us_stock_all_in_one(ticker: str):
    """
    Unified endpoint: All-in-one US stock profile, Wall Street multiples (Forward P/E, PEG, FCF yield),
    Buffett Moat, Lynch GARP, and social_text.
    """
    try:
        return await us_stock_service.get_stock_detail(ticker=ticker)
    except Exception as e:
        logger.error(f"Error retrieving US stock detail for {ticker}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate US stock intelligence for '{ticker}': {str(e)}",
        )


@router.get(
    "/stocks/{ticker}/forensics",
    summary="Get qualitative or quantitative forensic equity analysis for US stocks (Dual Engine: Hermes or LangGraph)",
    status_code=status.HTTP_200_OK,
)
async def get_us_stock_forensics(
    ticker: str,
    engine: Optional[str] = Query(
        default=None,
        description="Analysis engine: 'hermes' (deep cognitive dossier) or 'langgraph' (fast quantitative)",
    ),
):
    """
    Executes deep qualitative or quantitative forensic analysis for US stocks via Dual-Engine Architecture:
    - 'hermes'    : Investigates institutional whale ownership, SEC 13F/8-K disclosures, and moat decay risks.
    - 'langgraph' : Instant Wall Street multiples (Forward P/E, PEG, FCF yield), CAGR, and rating breakdown.
    Default engine is controlled via DEFAULT_ANALYSIS_ENGINE in .env.
    """
    from app.services.engine_orchestrator import EngineOrchestrator
    orchestrator = EngineOrchestrator()
    try:
        return await orchestrator.execute_emiten_forensics(ticker=ticker, market="us", engine=engine)
    except Exception as e:
        logger.error(f"Error in US stock forensics for {ticker}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"US Forensic investigation failed: {str(e)}",
        )


@router.get(
    "/stocks",
    summary="Search 503 S&P 500 constituent stocks by ticker, name, or sector",
    status_code=status.HTTP_200_OK,
)
async def search_us_stocks(
    q: Optional[str] = Query(default=None, description="Search keyword (ticker, company name, or sub-industry)"),
    sector: Optional[str] = Query(default=None, description="Filter by GICS Sector (e.g. Information Technology, Financials)"),
    limit: int = Query(default=50, ge=1, le=503, description="Max results to return"),
):
    """
    Multi-criteria search over 503 S&P 500 constituents loaded from backend/rag/us.csv.
    Symmetrically harmonized with IDX search endpoint.
    """
    return await us_stock_service.search_stocks(query=q, sector=sector, limit=limit)


@router.get(
    "/stocks/suggest",
    summary="Autocomplete search suggestion for S&P 500 stocks",
    status_code=status.HTTP_200_OK,
)
async def suggest_us_stocks(
    q: str = Query(..., min_length=1, description="Search keyword"),
    limit: int = Query(default=10, ge=1, le=30),
):
    """Fast autocomplete query returning ticker, company name, and sector."""
    res = await us_stock_service.search_stocks(query=q, limit=limit)
    return {
        "status": "success",
        "query": q,
        "suggestions": [
            {
                "symbol": r.get("ticker", ""),
                "name": r.get("company_name", ""),
                "market": "US",
                "sector": r.get("sector", "US Equities"),
            }
            for r in res.get("results", [])
        ],
    }


# 3. 👑 KONGLOMERASI & STRUKTUR KEPEMILIKAN (Top 20 US Richest Persons)

@router.get(
    "/conglomerates",
    summary="Get Top 20 US Richest Persons & Institutional Empires (Musk, Bezos, Ellison, Zuckerberg, Buffett, Huang, etc.)",
    status_code=status.HTTP_200_OK,
)
async def get_us_conglomerates():
    """
    Returns structured list of Top 20 US Richest Persons and their constituent Wall Street equity tickers.
    Symmetrically mirrors the IDX /conglomerates endpoint.
    """
    return us_stock_service.get_all_conglomerates()


@router.get(
    "/conglomerates/{group_id}",
    summary="Get detail and constituent tickers of a specific US tycoon/conglomerate group",
    status_code=status.HTTP_200_OK,
)
async def get_us_conglomerate_detail(group_id: str):
    """
    Retrieves deep dossier and affiliated issuers for a specific US tycoon/conglomerate group.
    """
    detail = us_stock_service.get_conglomerate_detail(group_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"US Conglomerate / Tycoon group '{group_id}' not found.",
        )
    return detail


@router.get(
    "/quote/{ticker}",
    summary="Get real-time US stock quote and Finnhub basic metrics",
    status_code=status.HTTP_200_OK,
)
async def get_us_stock_quote(ticker: str):
    """Returns real-time quote, company profile, and basic metrics via Finnhub with Redis caching."""
    from app.services.finnhub_service import FinnhubService
    finnhub_svc = FinnhubService()
    clean_sym = ticker.upper().replace("$", "").strip()
    quote = await finnhub_svc.get_quote(clean_sym)
    profile = await finnhub_svc.get_company_profile(clean_sym)
    metrics = await finnhub_svc.get_basic_financials(clean_sym)
    return {
        "status": "success",
        "ticker": clean_sym,
        "market": "US",
        "currency": "USD",
        "quote": quote,
        "profile": profile,
        "metrics": metrics.get("metric", {}),
    }


@router.get(
    "/dossier/{ticker}",
    summary="Get S&P 500 Constituent Entity Dossier for RAG Injection",
    status_code=status.HTTP_200_OK,
)
async def get_snp500_dossier(ticker: str):
    """
    Returns official S&P 500 constituent corporate identity, GICS sector,
    and formatted zero-hallucination RAG prompt block.
    """
    clean_ticker = ticker.upper().replace("$", "").strip()
    data = await us_stock_service.get_dossier_detail(clean_ticker)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticker ${clean_ticker} is not an S&P 500 constituent in database",
        )
    return data


@router.get(
    "/stocks/{ticker}/insider",
    summary="Get US Congressional & Institutional Insider trading disclosures (STOCK Act) for a ticker",
    status_code=status.HTTP_200_OK,
)
async def get_us_stock_insider(ticker: str):
    """
    Returns official STOCK Act filings and insider disclosures for target US ticker.
    Symmetrically mirrors the IDX /stocks/{ticker}/insider endpoint.
    """
    return await us_stock_service.get_insider_trades(ticker)


@router.get(
    "/stocks/{ticker}/congress",
    summary="Get US Congressional stock trading disclosures (STOCK Act) for a ticker (Backwards Compatible)",
    status_code=status.HTTP_200_OK,
)
async def get_us_stock_congress_trades(ticker: str):
    """Returns official STOCK Act filings (Senate & House of Representatives) for target ticker."""
    return await us_stock_service.get_insider_trades(ticker)


@router.get(
    "/congress/recent",
    summary="Get recent US Congressional stock trades across all members (STOCK Act)",
    status_code=status.HTTP_200_OK,
)
async def get_recent_congress_trades(limit: int = Query(default=15, ge=1, le=50)):
    """Returns latest disclosed stock transactions across all US Congress members."""
    from app.services.congress_service import CongressService
    congress_svc = CongressService()
    return await congress_svc.get_recent_trades(limit=limit)


@router.post(
    "/analyze-cache",
    summary="Analyze US cached articles using S&P 500 RAG dossiers",
    status_code=status.HTTP_200_OK,
)
async def analyze_us_cache_articles(
    limit: int = Query(default=15, ge=1, le=50, description="Max cached articles to analyze"),
    ticker: Optional[str] = Query(default=None, description="Optional S&P 500 ticker filter (e.g. BX, NVDA, AAPL)"),
):
    """
    Scans recent articles in backend/cache/us (CNBC US and TradingView),
    matches each constituent with its official S&P 500 RAG dossier,
    and produces grounded Wall Street news analysis.
    """
    return await us_stock_service.analyze_us_cache(limit=limit, ticker_filter=ticker)


@router.get(
    "/news",
    summary="Get real-time Wall Street & US market news feed",
    status_code=status.HTTP_200_OK,
)
async def get_us_news():
    """
    Returns real-time Wall Street and US sector news headlines.
    """
    return await us_stock_service.get_news()


# Scraper pipeline and alerting

@router.post(
    "/scrapers/run",
    summary="Trigger US and global news scrapers (TradingView US, CNBC Global)",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def run_us_scrapers(broadcast: bool = Query(default=False, description="Send the commodities report to the announcements group if true")):
    """
    Executes TradingView and CNBC Global news scrapers, updates S&P 500 taxonomy,
    and optionally dispatches alert.
    """
    try:
        result = await sector_service.run_full_sector_pipeline(broadcast=broadcast)
        return {
            "status": "success",
            "message": "US sector pipeline executed successfully",
            "articles_scraped": result.articles_scraped,
            "sectors_analyzed": len([r for r in result.recommendations if r.category == "sp500"]),
            "broadcast_sent": result.broadcast_sent.get("us_sent", False),
        }
    except Exception as e:
        logger.error("Failed to run US scraper pipeline", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute US pipeline: {str(e)}",
        )


# Disabled: the group only gets the daily digest from market_digest_service.py.
# @router.post(
#     "/broadcast",
#     summary="Broadcast US sector intelligence to WhatsApp, Telegram, Discord, or Website",
#     status_code=status.HTTP_200_OK,
# )
# async def broadcast_us_report(
#     channel: str = Query(default="whatsapp", description="Target platform: 'whatsapp', 'telegram', 'discord', 'website', or 'all'"),
#     target_chat_id: Optional[str] = Query(default=None, description="Optional override WhatsApp Chat ID / target"),
# ):
#     """
#     Manually triggers formatted alert dispatch to US Intel AI broadcast channels.
#     """
#     if channel != "whatsapp":
#         from app.services.broadcast_service import BroadcastService
#         b_svc = BroadcastService()
#         channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
#         overrides = {"whatsapp": target_chat_id} if target_chat_id else None
#         res = await b_svc.broadcast_multichannel(category="us", channels=channels, target_overrides=overrides)
#         return {
#             "status": res.status,
#             "category": "us",
#             "platforms_dispatched": res.platforms_dispatched,
#             "delivered": res.status in ("success", "partial_success"),
#         }
#     else:
#         success = await sector_service.dispatch_us_report(target_chat_id=target_chat_id)
#         return {
#             "status": "success" if success else "failed",
#             "chat_id_used": target_chat_id or "default_us_channel",
#             "delivered": success,
#         }


# 5. 🏛️ BACKWARDS COMPATIBILITY (Hidden from Swagger /docs)

@router.get(
    "/stocks/{ticker}/fundamental",
    response_model=USFundamentalResponse,
    summary="Get official Yahoo Finance Wall Street fundamental ratios for ticker",
    status_code=status.HTTP_200_OK,
)
@router.get("/fundamental/{ticker}", include_in_schema=False)
async def get_us_stock_fundamental(ticker: str):
    """Retrieve official Yahoo Finance Wall Street fundamental valuation ratios for a US equity ticker.

    Data Source & Caching:
    - Aggregates profitability, multiples, solvency, and cash flow metrics via fundamental_service.

    Notes:
    - Normalizes ticker symbols by stripping `$` prefixes and converting to uppercase before lookup.
    """
    clean_ticker = ticker.upper().replace("$", "").strip()
    return await fundamental_service.get_us_fundamental(clean_ticker)
