import asyncio
from typing import Any, List, Optional
from fastapi import APIRouter, HTTPException, Query, status
from app.schemas.fundamental_schema import XAUUSDFundamentalData
from app.schemas.arbitrage_schema import (
    ArbitrageCatalystTemplate,
    ArbitrageEvaluateRequest,
    ArbitrageEvaluateResponse,
)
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
)
from app.services.fundamental_service import FundamentalAIService, or_na
from app.services.xau_service import XAUService
from app.services.trading_council_service import TradingCouncilService
from app.utils.logger import get_logger

logger = get_logger("routers.xau")

router = APIRouter(prefix="/api/v1/xau", tags=["Gold & Precious Metals Intelligence"])
fundamental_service = FundamentalAIService()
xau_service = XAUService()
council_service = TradingCouncilService()


# 1. 🟡 EMAS ALL-IN-ONE & NEWS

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


# 🟡 ARBITRASE DATA ENGINE (XAU/USD HIGH-IMPACT RELEASES)

@router.get(
    "/arbitrage-data/catalysts",
    response_model=List[ArbitrageCatalystTemplate],
    summary="Get Gold sub-data arbitrage indicator templates",
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/arbitrage-4-news/catalysts",
    include_in_schema=False,
    response_model=List[ArbitrageCatalystTemplate],
    status_code=status.HTTP_200_OK,
)
async def get_arbitrage_catalysts(
    auto_sync: bool = Query(default=True, description="Sinkronkan nilai aktual dari kalender resmi secara otomatis"),
):
    """
    Mengembalikan template sub-data simultan untuk rilis berita berdampak tinggi (PPI, CPI, NFP, FOMC).
    Jika auto_sync=true, otomatis memetakan angka rilis terkini dari TradingView Economic Calendar.
    """
    try:
        templates = xau_service.get_arbitrage_catalyst_templates()
        if auto_sync:
            synced_results = await asyncio.gather(
                *(xau_service.sync_catalyst_metrics_from_calendar(t.catalyst_id) for t in templates)
            )
            return [res or t for res, t in zip(synced_results, templates)]
        return templates
    except Exception as e:
        logger.error(f"Failed to get arbitrage catalysts: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/arbitrage-data/sync",
    response_model=ArbitrageCatalystTemplate,
    summary="Sync actual catalyst release values from TradingView",
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/arbitrage-4-news/sync",
    include_in_schema=False,
    response_model=ArbitrageCatalystTemplate,
    status_code=status.HTTP_200_OK,
)
async def sync_arbitrage_catalyst(
    catalyst_id: str = Query(default="PPI", description="Katalis ID: PPI, CPI, NFP, atau FOMC"),
):
    """
    Menarik nilai Actual, Forecast, dan Previous terkini langsung dari TradingView Economic Calendar.
    """
    try:
        res = await xau_service.sync_catalyst_metrics_from_calendar(catalyst_id=catalyst_id)
        if not res:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Katalis {catalyst_id} tidak ditemukan")
        return res
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to sync catalyst {catalyst_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/arbitrage-data/news",
    summary="Get verified catalyst breaking news stream",
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/arbitrage-4-news/news",
    include_in_schema=False,
    status_code=status.HTTP_200_OK,
)
async def get_arbitrage_catalyst_news(
    catalyst_id: str = Query(default="PPI", description="Katalis ID: PPI, CPI, NFP, atau FOMC"),
    limit: int = Query(default=10, ge=1, le=25, description="Jumlah artikel maksimal"),
):
    """
    Mengembalikan feed berita real-time dan terverifikasi dari TradingView, Fed Wire,
    dan Reuters/Bloomberg khusus untuk katalis terpilih. Zero dummy data.
    """
    try:
        return await xau_service.get_arbitrage_news(catalyst_id=catalyst_id, limit=limit)
    except Exception as e:
        logger.error(f"Failed to fetch arbitrage news for {catalyst_id}: {e}")
        return []


@router.post(
    "/arbitrage-data/evaluate",
    response_model=ArbitrageEvaluateResponse,
    summary="Evaluate simultaneous Gold sub-data arbitrage and divergence",
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/arbitrage-4-news/evaluate",
    include_in_schema=False,
    response_model=ArbitrageEvaluateResponse,
    status_code=status.HTTP_200_OK,
)
async def evaluate_arbitrage_4_news(request: ArbitrageEvaluateRequest):
    """
    Mengevaluasi sub-data yang dirilis secara bersamaan (Actual vs Forecast vs Previous).
    Menghasilkan rasio konsensus, peringatan jebakan headline (fakeout), vonis arah XAU, dan panduan pips.
    """
    try:
        return await xau_service.evaluate_arbitrage_4_news_async(request)
    except Exception as e:
        logger.error(f"Failed to evaluate arbitrage data: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/forensics",
    summary="Get deep macro forensic analysis for XAU/USD (Gold) via Dual Engine",
    status_code=status.HTTP_200_OK,
)
async def get_gold_forensics(
    context: str | None = Query(default=None, description="Optional macro context override"),
    engine: str | None = Query(default=None, description="Analysis engine: 'hermes' (deep cognitive dossier) or 'langgraph' (fast deterministic)"),
    router_mode: str | None = Query(default=None, alias="router", description="Optional AI router override for /gold-analysis: 'default', 'bifrost', or '9router'"),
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
        return await orchestrator.execute_xau_forensics(context=context, engine=engine, router_mode=router_mode)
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
    router_mode: str | None = Query(default=None, alias="router", description="Optional AI router override: 'default', 'bifrost', or '9router'"),
):
    """
    Returns Spot Gold analysis. Allows toggling between fast deterministic LangGraph engine and deep Hermes macro engine.
    """
    selected_engine = engine or ("langgraph" if agent and agent.lower() == "native" else agent)
    return await get_gold_forensics(engine=selected_engine, router_mode=router_mode)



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


# 3. 🏛️ BACKWARDS COMPATIBILITY (Hidden from Swagger /docs)

@router.get("/fundamental", include_in_schema=False)
async def get_gold_fundamental():
    return await fundamental_service.get_xau_fundamental()


@router.get("/macro-drivers", include_in_schema=False)
async def get_gold_macro_drivers():
    overview = await fundamental_service.get_global_macro_fundamental()
    gold_data = overview.gold_xauusd
    return {
        "asset": "Spot Gold (XAU/USD)",
        "spot_price_usd": gold_data.spot_price_usd,
        "drivers": {
            "real_yield_impact": f"US 10Y TIPS: {or_na(gold_data.us_10y_tips_real_yield_pct, '.2f', '%')}",
            "dollar_correlation": f"DXY Index: {or_na(gold_data.dxy_dollar_index)}",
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


# 3. 🏛️ 15 AI SPECIALIST TRADING COUNCIL & GOLD FUNDAMENTAL ANALYSIS

@router.get(
    "/calendar",
    response_model=EconomicCalendarResponse,
    summary="Get 2-year Gold-focused economic calendar",
    status_code=status.HTTP_200_OK,
)
async def get_gold_economic_calendar(
    date_from: Optional[str] = Query(default=None, description="Filter tanggal awal (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(default=None, description="Filter tanggal akhir (YYYY-MM-DD)"),
    date_exact: Optional[str] = Query(default=None, description="Filter tanggal tertentu (YYYY-MM-DD)"),
    country: Optional[str] = Query(default=None, description="Filter negara ISO (None=semua global, US/EU/GB)"),
    impact: Optional[int] = Query(default=None, ge=1, le=3, description="Filter dampak minimum (1-3)"),
    category: Optional[str] = Query(default=None, description="Filter kategori"),
    query: Optional[str] = Query(default=None, description="Pencarian kata kunci"),
    limit: int = Query(default=300, ge=1, le=500, description="Batas jumlah peristiwa"),
    force_live: bool = Query(default=False, description="Paksa sinkronisasi live langsung dari TradingView"),
):
    """
    Fungsi/Tujuan:
    Menampilkan jadwal kalender ekonomi global 2+ tahun lengkap dengan strip mingguan navigator khusus Spot Gold.
    Untuk data masa lalu: Menggunakan AI prompt cache (<10ms).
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
            force_live=force_live,
        )
        if hasattr(res, "events") and isinstance(res.events, list):
            res.events.sort(key=lambda ev: (getattr(ev, "date", "") or "", getattr(ev, "time", "") or ""), reverse=True)
        return res
    except Exception as e:
        logger.error(f"Error fetching gold economic calendar: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/calendar/sync",
    response_model=CalendarSyncResponse,
    summary="Sync Gold economic calendar releases from TradingView",
    status_code=status.HTTP_200_OK,
)
async def sync_gold_economic_calendar():
    """
    Fungsi/Tujuan:
    Memicu proses live scraping TradingView dan menyinkronkan data rilis riil ke berkas kalender emas.
    """
    try:
        return await council_service.sync_calendar_events_with_live_data()
    except Exception as e:
        logger.error(f"Error executing gold calendar sync: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get(
    "/council/arguments",
    response_model=CouncilArgumentsResponse,
    summary="Get 15 specialist Gold trading council viewpoints",
    status_code=status.HTTP_200_OK,
)
async def get_gold_council_arguments(
    catalyst: str = Query(default="US Non-Farm Payrolls (NFP)", description="Katalis penggerak emas"),
    event_date: Optional[str] = Query(default=None, description="Tanggal rilis peristiwa (YYYY-MM-DD)"),
    router_mode: Optional[str] = Query(default=None, alias="router", description="Optional AI router override: 'default', 'bifrost', or '9router'"),
):
    """
    Fungsi/Tujuan:
    Menyajikan analisis independen dari 15 meja spesialis dewan trading dipimpin Grand Master Vance untuk XAU/USD,
    lengkap dengan tingkat keyakinan (conviction %), target pips, 4 metrik kuantitatif,
    playbook SMC, dan distribusi konsensus voting dewan (Bullish, Bearish, Neutral).
    """
    try:
        return await council_service.get_council_arguments(
            catalyst=catalyst,
            event_date=event_date,
            router_mode=router_mode,
        )
    except Exception as e:
        logger.error(f"Error fetching gold council arguments: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/council/what-if",
    response_model=WhatIfMatrixResponse,
    summary="Simulate 3-tier Gold release What-If scenarios",
    status_code=status.HTTP_200_OK,
)
async def generate_gold_what_if_matrix(request: WhatIfMatrixRequest):
    """
    Fungsi/Tujuan:
    Menghitung simulasi skenario 3-tier rilis berita ekonomi khusus pasar emas dalam rentang Pips institusional
    dan playbook Smart Money Concepts (SMC):
    - Tier 1: Hot Surprise (Tekanan Jual Emas -180 s/d -320 Pips)
    - Tier 2: In-Line Consensus (Konsolidasi Choppy ±50 s/d ±90 Pips)
    - Tier 3: Cool Miss (Reli Emas +220 s/d +380 Pips)
    """
    try:
        return council_service.generate_what_if_matrix(request=request)
    except Exception as e:
        logger.error(f"Error generating gold what-if matrix: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/council/debate",
    response_model=CouncilDebateResponse,
    summary="Execute 15-desk Spot Gold council synthesis debate",
    status_code=status.HTTP_200_OK,
)
async def conduct_gold_council_debate(
    request: CouncilDebateRequest,
    router_mode: Optional[str] = Query(default=None, alias="router", description="Optional AI router override: 'default', 'bifrost', or '9router'"),
):
    """
    Fungsi/Tujuan:
    Menjalankan proses deliberasi mendalam menggunakan Hermes Agent Gateway (:8642) untuk Spot Gold (XAU/USD)
    dengan persona Grand Master Vance untuk menghasilkan:
    - Rekomendasi terstruktur (Format: 🎯 Rekomendasi : <NAMA_KELAS_BERSIH>)
    - Analisis volatilitas 2-fase dalam rentang PIPS (Knee-Jerk 0-15m vs Absorption 15m-4h)
    - Playbook eksekusi SMC (Order Block, FVG, Judas Swing, Liquidity Sweep)
    - Zero-crash fallback ke calibrated simulation jika container Hermes sedang sibuk.
    """
    try:
        return await council_service.conduct_debate(
            request=request,
            router_mode=router_mode,
            router_domain="xau",
        )
    except Exception as e:
        logger.error(f"Error conducting gold council debate: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/council/vault/analyze",
    response_model=SingleNewsVaultResponse,
    summary="Analyze single news item impact on Spot Gold",
    status_code=status.HTTP_200_OK,
)
async def analyze_gold_vault_single(request: SingleNewsVaultRequest):
    """
    Fungsi/Tujuan:
    Menganalisis dampak parsial dari satu berita rilis secara mandiri di news vault
    sebelum digabungkan ke dalam evaluasi benturan data simultan untuk emas.
    """
    try:
        return council_service.analyze_vault_single(request=request)
    except Exception as e:
        logger.error(f"Error analyzing single news in gold vault: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/council/cascade",
    response_model=CascadeDebateResponse,
    summary="Resolve conflicting simultaneous Gold news releases",
    status_code=status.HTTP_200_OK,
)
async def arbitrate_gold_cascade(
    request: CascadeDebateRequest,
    router_mode: Optional[str] = Query(default=None, alias="router", description="Optional AI router override: 'default', 'bifrost', or '9router'"),
):
    """
    Fungsi/Tujuan:
    Menyelesaikan konflik arah dan benturan data ketika 2 hingga 4 berita berdampak tinggi
    dirilis bersamaan menggunakan hierarki makro emas Grand Master Vance via Hermes Agent Gateway (:8642).
    """
    try:
        return await council_service.arbitrate_cascade(
            request=request,
            router_mode=router_mode,
            router_domain="xau",
        )
    except Exception as e:
        logger.error(f"Error arbitrating gold cascade debate: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

