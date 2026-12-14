import asyncio
from typing import Any, Dict, List, Optional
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
from app.services.trading_council_service import TradingCouncilService
from app.schemas.council_schema import (
    EconomicCalendarResponse,
    CalendarSyncResponse,
    CouncilArgumentsResponse,
    WhatIfMatrixRequest,
    WhatIfMatrixResponse,
    CouncilDebateRequest,
    CouncilDebateResponse,
    SingleNewsVaultRequest,
    SingleNewsVaultResponse,
    CascadeDebateRequest,
    CascadeDebateResponse,
    MacroAnalyzeRequest,
    MacroAnalyzeResponse,
    MacroRegimeResponse,
)
from app.utils.logger import get_logger
from app.schemas.market_data_schema import (
    ChartMarket,
    ForexOverviewResponse,
    IndexOverviewResponse,
    StockMoversResponse,
)
from app.services.market_overview_service import MarketOverviewService

logger = get_logger("routers.macro")

router = APIRouter(prefix="/api/v1/macro", tags=["Global Macro and Commodities"])
sector_service = SectorIntelligenceService()
fundamental_service = FundamentalAIService()
macro_service = MacroService()
council_service = TradingCouncilService()


# 1. 🌐 GLOBAL MACRO DASHBOARD OVERVIEW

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
        logger.error(f"[ROUTER_ERROR] Error generating macro overview: {e}", endpoint="/overview", error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate macro overview: {str(e)}",
        )


@router.get(
    "/barometer",
    summary="Get real-time 4-asset benchmark barometer (IHSG, SPX, BTC, XAU) directly from PostgreSQL",
    status_code=status.HTTP_200_OK,
)
async def get_realtime_barometer():
    """
    Returns live benchmark prices, 24h change %, and sparkline history for the 4 core assets:
    IHSG (IDX Composite), SPX (S&P 500), BTC (Bitcoin), and XAU (Spot Gold).
    Read directly from PostgreSQL `realtime_market_quotes` table with sub-millisecond latency.
    """
    from app.services.unified_stock_service import UnifiedStockService
    unified_svc = UnifiedStockService()
    try:
        data = await unified_svc.get_barometer_quotes()
        return {"status": "success", "barometer": data}
    except Exception as e:
        logger.error(f"[ROUTER_ERROR] Error fetching real-time barometer: {e}", endpoint="/barometer", error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch real-time barometer: {str(e)}",
        )


@router.get(
    "/commodities/charts",
    summary="Get real-time quotes, momentum badges, and visual chart points for global benchmark commodities",
    status_code=status.HTTP_200_OK,
)
async def get_commodities_charts(
    timeframe: str = Query(default="1D", description="Timeframe: '1D', '1W', '1M', 'YTD', '1Y', '3Y', or '5Y'"),
):
    """
    Returns live prices in USD, % change, momentum badges, and SVG chart point series
    for global benchmark commodities (Perak, WTI, Brent, Gas Alam, Batubara, Nikel, Timah,
    Tembaga, Aluminium, Gandum, Jagung, and CPO).
    """
    try:
        return await macro_service.get_commodities_charts(timeframe=timeframe)
    except Exception as e:
        logger.error(f"[ROUTER_ERROR] Error fetching commodities charts: {e}", endpoint="/commodities/charts", timeframe=timeframe, error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch commodities charts: {str(e)}",
        )


@router.get('/indices', response_model=IndexOverviewResponse)
async def get_macro_indices_overview(force_refresh: bool = Query(default=False)):
    return await MarketOverviewService.get_indices_overview(force_refresh=force_refresh)


@router.get('/forex', response_model=ForexOverviewResponse)
async def get_forex_overview(force_refresh: bool = Query(default=False)):
    try:
        return await MarketOverviewService.get_forex_overview(force_refresh=force_refresh)
    except Exception:
        logger.error('Forex overview failed', exc_info=True)
        raise HTTPException(status_code=500, detail='Forex overview unavailable')


@router.get('/commodities/movers', response_model=StockMoversResponse)
async def get_commodity_movers(force_refresh: bool = Query(default=False)):
    return await MarketOverviewService.get_commodity_movers(force_refresh=force_refresh)


@router.get(
    "/charts/{ticker:path}",
    summary="Get multi-timeframe chart points (1D, 1W, 1M, YTD, 1Y, 3Y, 5Y) with selectable candle interval",
    status_code=status.HTTP_200_OK,
)
async def get_multi_timeframe_chart(
    ticker: str,
    timeframe: str = Query(default="1D", description="Timeframe: '1D', '1W', '1M', 'YTD', '1Y', '3Y', or '5Y'"),
    interval: str | None = Query(default=None, description="Optional candle duration: '1m', '5m', '15m', '30m', '1h', '4h', '1D', '1W', '1M'"),
    market: ChartMarket | None = Query(default=None),
    strict_data: bool = Query(default=False),
):
    """
    Returns time series close points, OHLCV candles, and metadata for interactive SVG charts.
    Sourced from 100% free, open-source Binance Klines and Yahoo/CNBC feeds.
    """
    from app.services.market_data_service import MarketDataService
    try:
        return await MarketDataService.get_chart_data(
            ticker=ticker, timeframe=timeframe, interval=interval,
            market=market, strict_data=strict_data,
        )
    except ValueError:
        raise HTTPException(status_code=422, detail='Invalid chart request')
    except Exception as e:
        logger.error(f"[ROUTER_ERROR] Error fetching chart data for {ticker}: {e}", endpoint=f"/charts/{ticker}", ticker=ticker, timeframe=timeframe, error=str(e), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Chart data unavailable",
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


@router.get(
    "/stocks/ai-recommended",
    summary="Get AI-curated 3-pillar IDX stock recommendations",
    status_code=status.HTTP_200_OK,
)
async def get_ai_recommended_idx_stocks(
    force_refresh: bool = Query(default=False, description="Paksa refresh kalkulasi dari sumber live"),
):
    """
    Mengembalikan daftar saham IDX yang dikurasi secara cerdas oleh Hermes AI Engine
    berdasarkan 3 pilar analitik:
    - Pilar 1: Rezim Makro Global (DXY, Yields, Komoditas) via MacroService
    - Pilar 2: Kondisi IHSG & Sentimen Pasar Domestik via IHSGDossierService
    - Pilar 3: Rekomendasi Sektor Komoditas via SectorService (category='commodity')

    Menyertakan evaluasi gaya trading (DAILY_TRADE, SWING_TRADE, INVESTING),
    persona Warren Buffett dengan kriteria Jumbo Dividen (yield > 5%),
    blok penalaran kognitif <think>, dan penyesuaian pre-market sebelum 10:00 WITA.
    Dilengkapi Multi-Tier Persistent Cache (<5ms cold start recovery).
    """
    from app.services.unified_stock_service import UnifiedStockService
    unified_svc = UnifiedStockService()
    try:
        return await unified_svc.get_ai_recommended_idx_stocks(force_refresh=force_refresh)
    except Exception as e:
        logger.error(f"Error fetching AI-recommended IDX stocks: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch AI-recommended IDX stocks: {str(e)}",
        )


# 2. 🌐 12 KOMODITAS FISIK GLOBAL & PROKSI ETF ACUAN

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


# 3. 📰 BERITA MAKRO GLOBAL REAL-TIME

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


# 4. 📢 TERNAK SAHAM NEWS BROADCASTING & FUNDAMENTAL SYNC

@router.post(
    "/fundamentals/sync",
    summary="Trigger on-demand synchronization of stock fundamental multiples (US & IDX)",
    status_code=status.HTTP_200_OK,
)
async def trigger_stock_fundamentals_sync(
    background: bool = Query(default=True, description="Run sync in background task or wait synchronously"),
):
    """
    Triggers institutional fundamental multiples sync (P/E, PBV, PEG, ROE, DER, NPM, Dividend Yield, Market Cap)
    for US and IDX equities using Yahoo Finance with session crumb & TradingView scanner dual fallback.
    Updates PostgreSQL SSOT table `realtime_market_quotes` and writes local cache files.
    """
    from app.services.yahoo_fundamental_service import YahooFundamentalService
    yfs = YahooFundamentalService()
    if background:
        asyncio.create_task(yfs.sync_all_stock_fundamentals())
        return {
            "status": "success",
            "message": "Stock fundamentals synchronization initiated in background task.",
            "mode": "background",
        }
    else:
        updated_count = await yfs.sync_all_stock_fundamentals()
        return {
            "status": "success",
            "message": f"Stock fundamentals sync complete: {updated_count} equities updated.",
            "updated_count": updated_count,
            "mode": "synchronous",
        }


@router.post(
    "/commodities/broadcast",
    summary="Broadcast Global Commodities Intelligence to dedicated Commodity group (isolated from Ternak News)",
    status_code=status.HTTP_200_OK,
)
async def broadcast_commodities_report(
    channel: str = Query(default="all", description="Target platform: 'all', 'whatsapp', 'telegram', 'discord', or 'website'"),
    target: str | None = Query(default=None, description="Optional target override (single phone/groupId or comma-separated)"),
):
    """
    Triggers formatted Global Commodities intelligence dispatch across selected broadcast channels.
    Routes strictly to dedicated Commodity groups (configured in BROADCAST_CHANNELS_CONFIG or BROADCAST_CHAT_ID_COMMODITY).
    Zero Cross-Domain Leakage: Strictly isolated from Ternak Saham Community and IDX Intel AI groups.
    """
    from app.services.broadcast_service import BroadcastService
    b_svc = BroadcastService()
    channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
    overrides = {"whatsapp": target} if target else None
    return await b_svc.broadcast_multichannel(category="commodity", channels=channels, target_overrides=overrides)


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


# 5. 🏛️ BACKWARDS COMPATIBILITY (Hidden from Swagger /docs)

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
        "target_chat_id": settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS,
        "is_sent_today": is_sent_today,
        "last_dispatch_state": state,
        "active_scheduler_jobs": jobs_info,
    }
@router.post(
    "/sync-monthly-fundamentals",
    summary="Trigger on-demand monthly stock fundamentals sync from Yahoo Finance",
    status_code=status.HTTP_200_OK,
)
async def sync_monthly_fundamentals_endpoint(force: bool = Query(default=False)):
    """
    Executes on-demand fundamental sync from Yahoo Finance for US and IDX equities,
    updating PostgreSQL SSOT, Redis L1 cache, and dedicated disk cache (cache/us/fundamental & cache/idx/fundamental).
    """
    try:
        from app.services.yahoo_fundamental_service import YahooFundamentalService
        svc = YahooFundamentalService()
        count = await svc.sync_all_stock_fundamentals()
        return {
            "status": "success",
            "message": f"Synchronized fundamentals for {count} stocks.",
            "stocks_updated": count,
        }
    except Exception as e:
        logger.error(f"Failed to execute manual monthly fundamental sync: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Monthly fundamental sync failed: {str(e)}",
        )


# 6. 🏛️ 15 AI SPECIALIST TRADING COUNCIL & INSTITUTIONAL CALENDAR

@router.get(
    "/calendar",
    response_model=EconomicCalendarResponse,
    summary="Get 2-year global economic release calendar",
    status_code=status.HTTP_200_OK,
)
async def get_macro_economic_calendar(
    date_from: Optional[str] = Query(default=None, description="Filter tanggal awal (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(default=None, description="Filter tanggal akhir (YYYY-MM-DD)"),
    date_exact: Optional[str] = Query(default=None, description="Filter tanggal tertentu (YYYY-MM-DD)"),
    country: Optional[str] = Query(default=None, description="Filter negara ISO (USD, EUR, GBP, JPY, CNY, AUD, DEU)"),
    impact: Optional[int] = Query(default=None, ge=1, le=3, description="Filter dampak minimum: 1 (Low), 2 (Medium), 3 (High)"),
    category: Optional[str] = Query(default=None, description="Filter kategori (Employment, Inflation, Central Bank, Growth)"),
    query: Optional[str] = Query(default=None, description="Pencarian kata kunci"),
    limit: int = Query(default=300, ge=1, le=500, description="Batas jumlah peristiwa"),
):
    """
    Fungsi/Tujuan:
    Menampilkan jadwal kalender ekonomi global 2+ tahun lengkap dengan strip mingguan navigator.
    Untuk data masa lalu: Menggunakan AI analysis / prompt cache (<10ms).
    Untuk data hari ini / mendatang: Dikorelasikan dengan breaking news TradingView secara real-time.
    """
    try:
        res = await council_service.get_economic_calendar(
            date_from=date_from,
            date_to=date_to,
            date_exact=date_exact,
            country=country,
            impact_min=impact,
            category=category,
            query=query,
            limit=limit,
        )
        if hasattr(res, "events") and isinstance(res.events, list):
            res.events.sort(key=lambda ev: (getattr(ev, "date", "") or "", getattr(ev, "time", "") or ""), reverse=True)
        return res
    except Exception as e:
        logger.error(f"Error fetching economic calendar: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/calendar/sync",
    response_model=CalendarSyncResponse,
    summary="Sync dynamic economic calendar from TradingView",
    status_code=status.HTTP_200_OK,
)
async def sync_macro_economic_calendar(
    force_live: bool = Query(default=False, description="Paksa live scrape TradingView langsung (default: False / Cache-First <50ms)"),
):
    """
    Fungsi/Tujuan:
    Menyinkronkan angka rilis aktual (actual release) ekonomi terbaru secara otomatis
    menggunakan arsitektur Cache-First (<50ms) dari breaking news TradingView
    ke dalam berkas disk calendar_events.json dan me-reload memori runtime.
    """
    try:
        return await council_service.sync_calendar_events_with_live_data(force_live=force_live)
    except Exception as e:
        logger.error(f"Error executing calendar sync: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/council/arguments",
    response_model=CouncilArgumentsResponse,
    summary="Get 15 specialist global macro council viewpoints",
    status_code=status.HTTP_200_OK,
)
async def get_macro_council_arguments(
    catalyst: str = Query(default="US Non-Farm Payrolls (NFP)", description="Nama katalis ekonomi / peristiwa"),
    event_date: Optional[str] = Query(default=None, description="Tanggal rilis peristiwa (YYYY-MM-DD)"),
):
    """
    Fungsi/Tujuan:
    Menyajikan analisis independen dari 15 meja spesialis dewan trading dipimpin Grand Master Vance
    lengkap dengan tingkat keyakinan (conviction %), estimasi dampak pips, 4 metrik kuantitatif,
    playbook taktis SMC, dan distribusi konsensus voting dewan (Bullish, Bearish, Neutral).
    """
    try:
        return await council_service.get_council_arguments(catalyst=catalyst, event_date=event_date)
    except Exception as e:
        logger.error(f"Error fetching council arguments: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/council/what-if",
    response_model=WhatIfMatrixResponse,
    summary="Simulate 3-tier macro release What-If scenarios",
    status_code=status.HTTP_200_OK,
)
async def generate_macro_what_if_matrix(request: WhatIfMatrixRequest):
    """
    Fungsi/Tujuan:
    Menghitung simulasi skenario 3-tier rilis berita ekonomi dalam rentang target Pips institusional
    dan playbook Smart Money Concepts (SMC):
    - Tier 1: Hot Surprise (Hawkish Dollar / Bearish Bullion)
    - Tier 2: In-Line Consensus (Choppy / Neutral Consolidation)
    - Tier 3: Cool Miss (Dovish Dollar / Bullish Bullion Rally)
    """
    try:
        return council_service.generate_what_if_matrix(request=request)
    except Exception as e:
        logger.error(f"Error generating what-if matrix: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/council/debate",
    response_model=CouncilDebateResponse,
    summary="Execute global macro 15-desk consensus debate",
    status_code=status.HTTP_200_OK,
)
async def conduct_macro_council_debate(request: CouncilDebateRequest):
    """
    Fungsi/Tujuan:
    Menjalankan proses deliberasi mendalam menggunakan Hermes Agent Gateway (:8642) dengan persona
    Grand Master Vance (50-Yr Master Trader) untuk menghasilkan:
    - Rekomendasi terstruktur (Format: 🎯 Rekomendasi : <NAMA_KELAS_BERSIH>)
    - Analisis volatilitas 2-fase dalam rentang PIPS (Knee-Jerk 0-15m vs Absorption 15m-4h)
    - Playbook eksekusi SMC (Order Block, FVG, Judas Swing, Liquidity Sweep)
    - Zero-crash fallback ke calibrated simulation jika container Hermes sedang sibuk.
    """
    try:
        return await council_service.conduct_debate(
            request=request,
            router_domain="global",  # Phase 2 Macro Council: "hermes_deep"
        )
    except Exception as e:
        logger.error(f"Error conducting council debate: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/council/vault/analyze",
    response_model=SingleNewsVaultResponse,
    summary="Analyze single news item impact within cluster",
    status_code=status.HTTP_200_OK,
)
async def analyze_macro_vault_single(request: SingleNewsVaultRequest):
    """
    Fungsi/Tujuan:
    Menganalisis dampak parsial dari satu berita rilis secara mandiri di news vault
    sebelum digabungkan ke dalam evaluasi benturan data simultan.
    """
    try:
        return council_service.analyze_vault_single(request=request)
    except Exception as e:
        logger.error(f"Error analyzing single news in vault: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/council/cascade",
    response_model=CascadeDebateResponse,
    summary="Resolve conflicting simultaneous macro news releases",
    status_code=status.HTTP_200_OK,
)
async def arbitrate_macro_cascade(request: CascadeDebateRequest):
    """
    Fungsi/Tujuan:
    Menyelesaikan konflik arah dan benturan data ketika 2 hingga 4 berita berdampak tinggi
    dirilis pada detik/jam yang sama (split-data) menggunakan arbitrase hierarki makro
    Grand Master Vance via Hermes Agent Gateway (:8642).
    """
    try:
        return await council_service.arbitrate_cascade(
            request=request,
            router_domain="global",  # Phase 2 Macro Cascade: "hermes_deep"
        )
    except Exception as e:
        logger.error(f"Error arbitrating cascade debate: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# 7. 🌐 COMPREHENSIVE MACRO STANCE & REGIME INTELLIGENCE

@router.post(
    "/analyze",
    response_model=MacroAnalyzeResponse,
    summary="Get integrated global macro intelligence synthesis",
    status_code=status.HTTP_200_OK,
)
async def analyze_macro_stance(request: MacroAnalyzeRequest):
    """
    Fungsi/Tujuan:
    Menganalisis kondisi fundamental makroekonomi global secara on-demand:
    - Imbal hasil obligasi AS (2Y/10Y spread & TIPS real yield)
    - Momentum Indeks Dolar AS (DXY)
    - Indeks komoditas fisik dunia (CRB)
    - Menghasilkan Stance Makro resmi (🎯 Rekomendasi : <NAMA_KELAS_BERSIH>)
    - Sintesis mendalam lintas instrumen (Saham, Emas, Komoditas, Kripto) via Hermes Reasoning Engine (:8642).
    """
    try:
        return await macro_service.analyze_macro_stance(request=request)
    except Exception as e:
        logger.error(f"Error analyzing macro stance: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/regime",
    response_model=MacroRegimeResponse,
    summary="Get 4-quadrant All-Weather global macro regime",
    status_code=status.HTTP_200_OK,
)
async def get_macro_regime():
    """
    Menghitung klasifikasi siklus makroekonomi global dalam 4 kuadran institusional
    beserta arahan posisi taktis kualitatif per kelas aset.
    """
    try:
        return macro_service.get_macro_regime()
    except Exception as e:
        logger.error(f"Error calculating macro regime: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@router.get(
    "/advisor",
    summary="Get Hermes Multi-Asset AI Advisor, 6 Sector Sub-Agents, Technical Signals & 6 News Categories",
    status_code=status.HTTP_200_OK,
)
async def get_multi_asset_macro_advisor(
    force_refresh: bool = Query(default=False, description="Force bypass cache and rerun Hermes + technical pipeline"),
):
    """
    Returns unified multi-asset AI expert verdict (Short-Term vs Long-Term),
    6 Sector Sub-Agent dossiers (with RSI 14, AlgoBuddy MA Reversals, MindRisk SMC S&R),
    and 6 Hermes-classified & summarized news digests (Indonesian Macro, US Macro, Global Macro, Gold, Silver, Crypto).
    """
    from app.services.macro_advisor_service import MacroAdvisorService
    svc = MacroAdvisorService()
    try:
        return await svc.get_advisor_recommendation(force_refresh=force_refresh, wait_for_llm=False)
    except Exception as e:
        logger.error(f"Error executing MacroAdvisorService: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate multi-asset macro advisor: {str(e)}",
        )


@router.get(
    "/advisor/rl-metrics",
    summary="Get Dual-Layer RL calibration weights, Brier/Rank-IC, Sortino, and Rule Lift metrics",
    status_code=status.HTTP_200_OK,
)
async def get_macro_advisor_rl_metrics(
    scope: str = Query(
        default="MACRO_ADVISOR",
        description="RL outcome scope (MACRO_ADVISOR, IDX_STOCK_PICKS, COMMODITY_RADAR, or DAILY_TRADE)",
    ),
):
    from app.services.rl_calibration_service import RLCalibrationService
    return await RLCalibrationService.get_metrics_dashboard(scope=scope)


# 8. 🌐 GLOBAL MARKET DUAL TICKER STRIP (SESI BURSA & MATA UANG WITA)

@router.get(
    "/ticker/strip",
    summary="Get dual market session and FX ticker strip",
    status_code=status.HTTP_200_OK,
)
async def get_macro_ticker_strip():
    """
    Returns unified payload for GlobalMarketTickerStrip:
    - Track 1: Sesi Bursa (Jakarta IDX, Tokyo, London, New York, Sydney, Frankfurt)
    - Track 2: Currencies vs USD & benchmarks (USD/IDR, EUR/USD, GBP/USD, etc.) with exact prices
    """
    try:
        return await macro_service.get_ticker_strip_payload()
    except Exception as e:
        logger.error(f"Error fetching ticker strip: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/ticker/sessions",
    summary="Get global exchange open/close status in WITA",
    status_code=status.HTTP_200_OK,
)
async def get_macro_ticker_sessions():
    """Return live open, closed, or pre-market session statuses for major global stock exchanges in WITA.

    Data Source & Caching:
    - Computes deterministic exchange trading windows mapped to WITA (UTC+8).

    Notes:
    - Used by the global market header ticker to show active market sessions in real time.
    """
    try:
        return {
            "success": True,
            "timezone": "WITA (UTC+8)",
            "sessions": macro_service.get_market_sessions_data(),
        }
    except Exception as e:
        logger.error(f"Error fetching market sessions: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/ticker/currencies",
    summary="Get live global currency and benchmark asset quotes",
    status_code=status.HTTP_200_OK,
)
async def get_macro_ticker_currencies():
    """Fetch live global currency pairs and benchmark asset quotes synced from real-time market scrapers.

    Data Source & Caching:
    - Reads latest validated quote records from PostgreSQL and upstream market scrapers without synthetic fallback.

    Notes:
    - Returns all currency and benchmark quotes formatted with WITA (UTC+8) timestamps.
    """
    try:
        return {
            "success": True,
            "timezone": "WITA (UTC+8)",
            "currencies": await macro_service.get_currency_quotes_data(),
        }
    except Exception as e:
        logger.error(f"Error fetching currency quotes: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/ticker-strip",
    summary="Backwards compatibility alias for /ticker/strip",
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def get_macro_ticker_strip_alias():
    return await macro_service.get_ticker_strip_payload()



