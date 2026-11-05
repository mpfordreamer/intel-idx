"""
crypto.py — API Router for Crypto Intelligence & WhaleAlpha Screener.
Prefix: /api/v1/crypto
Tags: ["Crypto Intelligence & WhaleAlpha Screener"]

Provides enterprise endpoints for:
- WhaleAlpha Smart Money Screener (filtering by Win Rate, Max DD, Chain, Strategy, Anti-Wash Trading)
- Detailed Whale Dossier (Performance ratios, equity curve, monthly heatmap, closed trades)
- Real-time Live Whale Signals stream
- Deep Bitcoin (BTC) cycle intelligence & macro forensics
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.crypto_screener_schema import (
    CryptoScreenerResponse,
    WhaleDetailResponse,
    LiveWhaleSignal,
)
from app.schemas.council_schema import (
    CryptoAnalyzeRequest,
    CryptoAnalyzeResponse,
    CryptoCouncilArgumentsResponse,
    CryptoCouncilDebateRequest,
    CryptoCouncilDebateResponse,
    MacroTransmissionResponse,
)
from app.services.crypto_screener_service import CryptoScreenerService
from app.services.crypto_service import CryptoIntelligenceService
from app.services.trading_council_service import TradingCouncilService
from app.services.engine_orchestrator import EngineOrchestrator
from app.services.broadcast_service import BroadcastService
from app.utils.logger import get_logger

logger = get_logger("routers.crypto")

router = APIRouter(prefix="/api/v1/crypto", tags=["Crypto Intelligence & WhaleAlpha Screener"])
crypto_service = CryptoIntelligenceService()
council_service = TradingCouncilService()
orchestrator = EngineOrchestrator()
broadcast_service = BroadcastService()


# =====================================================================
# 1. 🐋 WHALEALPHA RADAR & SCREENER ENDPOINTS
# =====================================================================

@router.get(
    "/screener",
    response_model=CryptoScreenerResponse,
    summary="Get WhaleAlpha institutional screener with multi-parameter filtering",
    status_code=status.HTTP_200_OK,
)
async def get_crypto_whale_screener(
    min_win_rate: float = Query(default=75.0, description="Minimum win rate percentage (default: 75%)"),
    max_drawdown: float = Query(default=10.0, description="Maximum drawdown percentage (default: 10%)"),
    chain: Optional[str] = Query(default=None, description="Blockchain filter: 'Ethereum', 'Solana', 'Arbitrum', 'Base', or None"),
    strategy: Optional[str] = Query(default=None, description="Strategy filter: 'Delta-Neutral Arbitrage', 'Mean Reversion', etc."),
    search: Optional[str] = Query(default=None, description="Search query by name, wallet address (0x...), or token"),
    anti_wash_trading: bool = Query(default=True, description="Enforce anti-wash trading verification"),
):
    """
    Returns filtered institutional whales with verified win rate, drawdown, and alpha scores.
    """
    try:
        return CryptoScreenerService.get_screener_whales(
            min_win_rate=min_win_rate,
            max_drawdown=max_drawdown,
            chain=chain,
            strategy=strategy,
            search=search,
            anti_wash_trading=anti_wash_trading,
        )
    except Exception as e:
        logger.error(f"Error fetching crypto whale screener: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load whale screener: {str(e)}",
        )


@router.get(
    "/screener/{whale_id}",
    response_model=WhaleDetailResponse,
    summary="Get deep performance dossier for a specific whale",
    status_code=status.HTTP_200_OK,
)
async def get_whale_detail(whale_id: str):
    """
    Returns full equity curve, BTC & ETH benchmarks, monthly PnL heatmap,
    and recent closed trades for the specified whale.
    """
    try:
        detail = CryptoScreenerService.get_whale_detail(whale_id)
        if not detail:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Whale profile not found")
        return detail
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching whale detail for {whale_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load whale detail: {str(e)}",
        )


@router.get(
    "/signals",
    response_model=list[LiveWhaleSignal],
    summary="Get real-time live whale signals feed",
    status_code=status.HTTP_200_OK,
)
async def get_live_whale_signals():
    """
    Returns real-time live BUY/SELL events detected across institutional wallets.
    """
    try:
        return CryptoScreenerService.get_live_signals()
    except Exception as e:
        logger.error(f"Error fetching live whale signals: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load whale signals: {str(e)}",
        )


@router.post(
    "/screener/broadcast",
    summary="Broadcast WhaleAlpha crypto screener radar to WhatsApp, Telegram, Discord, and Website",
    status_code=status.HTTP_200_OK,
)
async def broadcast_crypto_screener_report(
    channel: str = Query(default="all", description="Target platform: 'all', 'whatsapp', 'telegram', 'discord', or 'website'"),
    target: Optional[str] = Query(default=None, description="Optional target override (e.g. phone/chatId, Telegram ID, or Discord Webhook)"),
    whale_id: Optional[str] = Query(default=None, description="Optional specific whale ID to broadcast (e.g. 'ironclad-capital'). If omitted, broadcasts top whale radar summary"),
    min_win_rate: float = Query(default=75.0, description="Minimum win rate percentage"),
    max_drawdown: float = Query(default=10.0, description="Maximum drawdown percentage"),
    chain: Optional[str] = Query(default=None, description="Blockchain network filter (Ethereum, Solana, Arbitrum, Base)"),
):
    """
    Dispatches WhaleAlpha institutional screener radar to multi-channel destinations.
    """
    channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
    overrides = {"whatsapp": target, "telegram": target, "discord": target} if target else None
    rec, title, text, metrics = CryptoScreenerService.format_crypto_screener_broadcast(
        whale_id=whale_id,
        min_win_rate=min_win_rate,
        max_drawdown=max_drawdown,
        chain=chain,
    )
    return await broadcast_service.broadcast_multichannel(
        category="crypto_screener",
        channels=channels,
        message=text,
        title=title,
        headline_recommendation=rec,
        target_overrides=overrides,
    )


@router.post(
    "/signals/broadcast",
    summary="Broadcast latest verified big whale transaction alert to WhatsApp, Telegram, Discord, and Website",
    status_code=status.HTTP_200_OK,
)
async def broadcast_crypto_signal_alert(
    channel: str = Query(default="all", description="Target platform: 'all', 'whatsapp', 'telegram', 'discord', or 'website' (routes to BROADCAST_CHAT_ID_CRYPTO)"),
    target: Optional[str] = Query(default=None, description="Optional target override (e.g. phone/chatId)"),
    min_amount_usd: float = Query(default=100000.0, description="Minimum transaction amount in USD threshold (default: $100k)"),
    force: bool = Query(default=False, description="Bypass Redis deduplication guard to force test dispatch"),
):
    """
    Dispatches on-demand alert for new big transactions (>= min_amount_usd) from institutional whales.
    WhatsApp is strictly isolated to BROADCAST_CHAT_ID_CRYPTO from .env.
    """
    channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
    overrides = {"whatsapp": target, "telegram": target, "discord": target} if target else None
    count = await CryptoScreenerService.detect_and_dispatch_new_big_whale_transactions(
        min_amount_usd=min_amount_usd,
        channels=channels,
        target_overrides=overrides,
        force=force,
    )
    if count == 0:
        # If all were already dispatched or none above threshold, force dispatch the top signal for manual testing
        from app.services.crypto_screener_service import LIVE_SIGNALS_FEED
        sig = LIVE_SIGNALS_FEED[0] if LIVE_SIGNALS_FEED else {}
        rec, title, text, metrics = CryptoScreenerService.format_big_transaction_alert(sig)
        return await broadcast_service.broadcast_multichannel(
            category="crypto_signal",
            channels=channels,
            message=text,
            title=title,
            headline_recommendation=rec,
            target_overrides=overrides,
        )
    return {"status": "success", "message": f"{count} big whale transaction alert(s) dispatched to {channel}."}


# =====================================================================
# 2. 🟠 BITCOIN (BTC) SPECIFIC INTELLIGENCE (Unified under /api/v1/crypto/btc)
# =====================================================================

@router.get(
    "/btc",
    summary="Get all-in-one Bitcoin intelligence: Halving, ETF flows, SMC technicals, & social text",
    status_code=status.HTTP_200_OK,
)
async def get_crypto_btc_intelligence():
    """
    Unified endpoint for Bitcoin cycle metrics (4th halving days & phase),
    Wall Street spot ETF flows, SMC mathematical pivot/SR/order block, and macro briefing.
    """
    try:
        return await crypto_service.get_bitcoin_intelligence()
    except Exception as e:
        logger.error(f"Failed to retrieve Bitcoin intelligence: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve Bitcoin intelligence: {str(e)}",
        )


@router.get(
    "/btc/news",
    summary="Get real-time Bitcoin & Crypto market news feed",
    status_code=status.HTTP_200_OK,
)
async def get_crypto_btc_news():
    """
    Returns real-time Bitcoin, crypto market, and ETF inflow news headlines.
    """
    return await crypto_service.get_news()


@router.get(
    "/btc/forensics",
    summary="Get deep macro forensic analysis for BTC/USD via Dual Engine",
    status_code=status.HTTP_200_OK,
)
async def get_crypto_btc_forensics(
    context: Optional[str] = Query(default=None, description="Optional macro context override"),
    engine: Optional[str] = Query(default=None, description="Analysis engine: 'hermes' or 'langgraph'"),
):
    """
    Executes cross-asset macro synthesis for Bitcoin (BTC/USD) via Dual-Engine Architecture.
    """
    try:
        return await orchestrator.execute_btc_forensics(context=context, engine=engine)
    except Exception as e:
        logger.error(f"Failed to generate Bitcoin forensics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Bitcoin forensic synthesis failed: {str(e)}",
        )


@router.get(
    "/btc/analysis",
    summary="Get Bitcoin analysis with engine selector ('hermes' or 'langgraph')",
    status_code=status.HTTP_200_OK,
)
async def get_crypto_btc_analysis(
    engine: Optional[str] = Query(default=None, description="Analysis engine: 'hermes' or 'langgraph'"),
    agent: Optional[str] = Query(default=None, description="Backwards compatible engine alias"),
):
    selected_engine = engine or ("langgraph" if agent and agent.lower() == "native" else agent)
    return await get_crypto_btc_forensics(engine=selected_engine)


@router.post(
    "/btc/broadcast",
    summary="Broadcast Bitcoin cycle intelligence to WhatsApp, Telegram, Discord, and Website",
    status_code=status.HTTP_200_OK,
)
async def broadcast_crypto_btc_report(
    channel: str = Query(default="all", description="Target platform: 'all', 'whatsapp', 'telegram', 'discord', or 'website'"),
    target: Optional[str] = Query(default=None, description="Optional target override (e.g. phone/chatId)"),
):
    channels = [channel] if channel != "all" else ["whatsapp", "telegram", "discord", "website"]
    overrides = {"whatsapp": target} if target else None
    return await broadcast_service.broadcast_multichannel(category="btc", channels=channels, target_overrides=overrides)


# =====================================================================
# 3. 🔬 MULTI-TOKEN CRYPTO FORENSIC & ON-DEMAND ANALYZER
# =====================================================================

@router.post(
    "/analyze",
    response_model=CryptoAnalyzeResponse,
    summary="[Analisis Token Kripto] Forensik multi-dimensi token (WhaleAlpha, Derivatif, SMC) via Hermes AI",
    status_code=status.HTTP_200_OK,
)
async def analyze_crypto_token(request: CryptoAnalyzeRequest):
    """
    Fungsi/Tujuan:
    Melakukan analisis mendalam on-demand untuk token kripto apapun (BTC, ETH, SOL, dsb.):
    - Akumulasi Smart Money WhaleAlpha
    - Arus dana institusional ETF Spot Wall Street
    - Sentimen derivatif (Funding Rate & Open Interest)
    - Level teknikal institusional SMC (Order Block, FVG, Invalidation)
    - Putusan resmi Grand Master Vance via Hermes AI (:8642) dengan format standar:
      🎯 Rekomendasi : <NAMA_KELAS_BERSIH>
    """
    try:
        return await crypto_service.analyze_crypto_token(request=request)
    except Exception as e:
        logger.error(f"Error analyzing crypto token {request.symbol}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# =====================================================================
# 4. 🏛️ 15 AI SPECIALIST TRADING COUNCIL FOR CRYPTO
# =====================================================================

@router.get(
    "/council/arguments",
    response_model=CryptoCouncilArgumentsResponse,
    summary="[15 Meja Spesialis Kripto] Argumen independen 15 meja AI dan bar konsensus suara dewan",
    status_code=status.HTTP_200_OK,
)
async def get_crypto_council_arguments(
    symbol: str = Query(default="BTC", description="Simbol token kripto (BTC, ETH, SOL)"),
    catalyst: str = Query(default="Federal Reserve Rate Cycle & Global M2 Expansion", description="Nama katalis pasar / penggerak harga"),
):
    """
    Fungsi/Tujuan:
    Menyajikan argumen independen dari 15 meja spesialis dewan trading kripto yang dipimpin Grand Master Vance:
    - Supreme Dean Vance (Makro Kripto & Tape Reading)
    - Global Liquidity & M2 Desk
    - On-Chain Whale Alpha Desk
    - Wall Street Spot ETF Desk
    - CME & Derivatives Desk
    - SMC & Order Flow Desk
    - Mining Economics & Hashrate Floor Desk
    - Halving Cycle Desk
    - dsb.
    Lengkap dengan keyakinan (conviction %), proyeksi pergerakan harga dollar, 4 metrik pasar, dan bar konsensus suara.
    """
    try:
        return council_service.get_crypto_council_arguments(symbol=symbol, catalyst=catalyst)
    except Exception as e:
        logger.error(f"Error fetching crypto council arguments for {symbol}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.post(
    "/council/debate",
    response_model=CryptoCouncilDebateResponse,
    summary="[Debat Kripto Hermes :8642] Putusan resmi Grand Master Vance dan sintesis 15 meja untuk aset digital",
    status_code=status.HTTP_200_OK,
)
async def conduct_crypto_council_debate(request: CryptoCouncilDebateRequest):
    """
    Fungsi/Tujuan:
    Menjalankan proses deliberasi mendalam menggunakan Hermes Agent Gateway (:8642) untuk aset kripto:
    - Rekomendasi terstruktur (Format: 🎯 Rekomendasi : <NAMA_KELAS_BERSIH>)
    - Proyeksi volatilitas 2-fase dalam rentang dollar AS (Knee-Jerk 0-15m vs Absorption 15m-4h)
    - Playbook eksekusi SMC (Order Block, FVG, Judas Swing, Liquidity Sweep)
    - Zero-crash fallback ke calibrated simulation jika container Hermes sedang sibuk.
    """
    try:
        return await council_service.conduct_crypto_debate(request=request)
    except Exception as e:
        logger.error(f"Error conducting crypto council debate: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# =====================================================================
# 5. 🌊 MACRO-TO-CRYPTO TRANSMISSION MATRIX
# =====================================================================

@router.get(
    "/macro-transmission",
    response_model=MacroTransmissionResponse,
    summary="[Matriks Transmisi Makro-ke-Kripto] Sensitivitas volatilitas BTC terhadap rilis data makro AS",
    status_code=status.HTTP_200_OK,
)
async def get_macro_to_crypto_transmission():
    """
    Fungsi/Tujuan:
    Memetakan sensitivitas likuiditas dan jalur transmisi dari rilis makro AS (CPI, NFP, Suku Bunga Fed, DXY)
    terhadap harga Bitcoin dan likuidasi derivatif kripto:
    - Beta sensitivitas historis Bitcoin terhadap kejutan makro (1.85x)
    - Rantai transmisi 4-fase (Yield -> DXY -> ETF Arbitrage -> SMC Stabilization)
    - Simulasi What-If 3-Tier (Cool Miss, In-Line, Hot Surprise) lengkap dengan target harga dan invalidasi.
    """
    try:
        return crypto_service.get_macro_to_crypto_transmission()
    except Exception as e:
        logger.error(f"Error fetching macro-to-crypto transmission: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


