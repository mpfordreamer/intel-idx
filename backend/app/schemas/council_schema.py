"""
council_schema.py — Pydantic Schemas for Macro & Commodities 15 AI Trading Council
Strictly validated data contracts for TradingView Economic Calendar, 15 Specialist Desks,
What-If Scenarios, Hermes-Powered Debate, and Multi-News Arbitration.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ============================================================================
# 1. TradingView News & Scraped Sentiment
# ============================================================================

class TradingViewNewsItem(BaseModel):
    id: Optional[str] = None
    title: str
    source: str = "TradingView"
    published_at: str
    url: str = "https://www.tradingview.com/news/"
    summary: Optional[str] = None
    symbols: List[str] = Field(default_factory=list)


# ============================================================================
# 2. Economic Calendar (2+ Years)
# ============================================================================

class EconomicEventItem(BaseModel):
    id: str
    date: str = Field(description="Format YYYY-MM-DD")
    time: str = Field(description="Jam rilis (e.g. 20:30 WIB atau 13:30 UTC)")
    country: str = Field(description="Kode negara ISO: USD, EUR, GBP, JPY, CNY, AUD, DEU, IDR")
    flag: str = Field(description="Emoji bendera (e.g. 🇺🇸, 🇪🇺, 🇯🇵)")
    currency: str = Field(default="USD")
    impact: int = Field(ge=1, le=3, description="Bobot dampak pasar: 1 (Low), 2 (Medium), 3 (High)")
    category: str = Field(description="Employment, Inflation, Central Bank, Growth, Trade, Commodity")
    title: str = Field(description="Judul peristiwa ekonomi")
    actual: Optional[str] = None
    forecast: Optional[str] = None
    previous: Optional[str] = None
    unit: Optional[str] = "%"
    institutional_note: Optional[str] = None
    is_past: bool = False
    status_label: Optional[str] = Field(default=None, description="Status rilis: RELEASED, PENDING_TODAY, UPCOMING, HISTORICAL_AI_CACHE")
    ai_analysis_cache: Optional[str] = Field(default=None, description="Analisis AI prompt cache khusus data historis")
    related_news: Optional[List[TradingViewNewsItem]] = Field(default_factory=list)


class DayEventCount(BaseModel):
    date: str
    day_name: str
    day_short: str
    is_today: bool = False
    economy_count: int = 0
    earnings_count: int = 0
    dividends_count: int = 0
    ipo_count: int = 0
    total_count: int = 0


class EconomicCalendarResponse(BaseModel):
    success: bool = True
    total_events: int
    week_strip: List[DayEventCount]
    events: List[EconomicEventItem]
    filter_applied: Dict[str, Any] = Field(default_factory=dict)


class CalendarSyncResponse(BaseModel):
    success: bool = True
    message: str
    total_events: int
    events_updated: int
    news_scraped: int
    today_pending_count: int = 0
    today_released_count: int = 0
    sync_details: List[str] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# 3. 15 Specialist Arguments & Consensus Stance
# ============================================================================

class KeyMetricItem(BaseModel):
    label: str
    value: str
    signal: str = Field(description="BULLISH, BEARISH, atau NEUTRAL")


class AgentArgumentCard(BaseModel):
    agent_id: int = Field(ge=1, le=15)
    name: str
    role: str
    desk_title: str
    avatar: str
    bias: str = Field(description="BULLISH, BEARISH, atau NEUTRAL")
    conviction_pct: int = Field(ge=50, le=100)
    pips_impact_estimate: str = Field(description="Estimasi rentang pergerakan dalam pips (e.g. +180 s/d +320 Pips)")
    argument_text: str
    key_metrics: List[KeyMetricItem] = Field(default_factory=list)
    smc_tactics: str = Field(description="SMC Playbook (Order Block, FVG, Judas Swing, Liquidity Sweep)")
    characteristics: List[Dict[str, Any]] = Field(default_factory=list, description="Karakteristik metode analisis dan skor valid di backend")


class ConsensusVoteBar(BaseModel):
    bullish_count: int
    bullish_pct: float
    bearish_count: int
    bearish_pct: float
    neutral_count: int
    neutral_pct: float
    dominant_stance: str = Field(description="BULLISH, BEARISH, NEUTRAL, atau CONTESTED")
    total_agents: int = 15


class CouncilArgumentsResponse(BaseModel):
    success: bool = True
    catalyst: str
    consensus: ConsensusVoteBar
    arguments: List[AgentArgumentCard]
    intelligence_source: str = Field(default="TradingView Real-Time Scraped News")
    supporting_news: List[TradingViewNewsItem] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# 4. What-If Scenario Matrix (3-Tier Institutional Pips & SMC)
# ============================================================================

class WhatIfScenarioItem(BaseModel):
    scenario_id: str = Field(description="HOT_SURPRISE, IN_LINE_CHOPPY, COOL_MISS")
    tier_name: str
    condition: str
    bias: str = Field(description="BEARISH, NEUTRAL, atau BULLISH")
    pips_target: str = Field(description="Rentang target pips institusional")
    market_dynamics: str
    smc_playbook: str


class WhatIfMatrixRequest(BaseModel):
    catalyst: str
    previous: Optional[str] = None
    consensus: Optional[str] = None
    unit: Optional[str] = "%"


class WhatIfMatrixResponse(BaseModel):
    success: bool = True
    catalyst: str
    consensus_reference: str
    scenarios: List[WhatIfScenarioItem]
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# 5. Hermes-Powered Council Debate & Grand Master Vance Ruling
# ============================================================================

class CouncilDebateRequest(BaseModel):
    catalyst: str
    news_time: Optional[str] = "20:30 WIB"
    previous: Optional[str] = None
    consensus: Optional[str] = None
    actual: Optional[str] = None
    yield_dxy: Optional[str] = "Normal"
    geopolitics: Optional[str] = "Normal"
    trader_notes: Optional[str] = None


class CouncilDebateResponse(BaseModel):
    success: bool = True
    catalyst: str
    verdict: str = Field(description="BULLISH, BEARISH, NEUTRAL, atau AVOID_VOLATILITY")
    verdict_headline: str = Field(description="Format headline: 🎯 Rekomendasi : <NAMA_KELAS_BERSIH>")
    supreme_dean_ruling: str
    pips_volatility: Dict[str, str] = Field(description="Dampak volatilitas 2-fase: Knee-Jerk 0-15m vs Absorption 15m-4h")
    smc_execution_playbook: Dict[str, str] = Field(description="Order Block, FVG, Liquidity Sweeps, Invalidation")
    synthesis_markdown: str
    engine_used: str = Field(default="hermes-agent")
    supporting_news: List[TradingViewNewsItem] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# 6. Multi-News Vault & Cascade Conflict Arbitration
# ============================================================================

class SingleNewsVaultRequest(BaseModel):
    news_name: str
    tier: str = "TIER 1"
    actual: Optional[str] = None
    forecast: Optional[str] = None
    previous: Optional[str] = None


class SingleNewsVaultResponse(BaseModel):
    success: bool = True
    news_name: str
    partial_bias: str
    institutional_pips_bias: str
    preliminary_summary: str


class NewsItemCascade(BaseModel):
    name: str
    tier: str = "TIER 1"
    prev: Optional[str] = None
    cons: Optional[str] = None
    scenario: Optional[str] = None


class CascadeDebateRequest(BaseModel):
    news_items: List[NewsItemCascade]
    yield_dxy: Optional[str] = "Choppy"
    geopolitics: Optional[str] = "Moderat"


class CascadeDebateResponse(BaseModel):
    success: bool = True
    conflict_matrix: List[Dict[str, Any]]
    dominant_catalyst: str
    supreme_dean_arbitration: str
    net_pips_bias: str
    tactical_action: str
    engine_used: str = Field(default="hermes-agent")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# 7. Comprehensive Macro Stance & Regime Intelligence
# ============================================================================

class MacroAnalyzeRequest(BaseModel):
    focus_theme: str = Field(default="Federal Reserve Rate Cycle & Inflation Trajectory", description="Topik / fokus riset makro")
    include_commodities: bool = Field(default=True, description="Sertakan dinamika 12 komoditas fisik")
    include_yield_curve: bool = Field(default=True, description="Sertakan analisis kurva imbal hasil 2Y/10Y & TIPS real yield")
    engine: Optional[str] = Field(default="hermes", description="Mesin AI penalaran: 'hermes' atau 'calibrated'")


class MacroAnalyzeResponse(BaseModel):
    success: bool = True
    headline_recommendation: str = Field(description="Format headline: 🎯 Rekomendasi : <NAMA_KELAS_BERSIH>")
    stance: str = Field(description="BULLISH, BEARISH, NEUTRAL, atau STAGFLATION_DEFENSIVE")
    regime: str = Field(description="Nama rezim makro aktif (e.g. Disinflationary Growth, Stagflation, Reflation)")
    key_metrics: List[KeyMetricItem] = Field(default_factory=list)
    cross_asset_impact: Dict[str, str] = Field(description="Dampak terhadap Equities, Bullion (XAU), Energy, dan Crypto")
    narrative_synthesis: str = Field(description="Ulasan kognitif mendalam dari kacamata institusi")
    engine_used: str = Field(default="hermes-agent")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class MacroRegimeResponse(BaseModel):
    success: bool = True
    active_regime: str = Field(description="Reflation, Overheat/Boom, Stagflation, Deflation/Contraction")
    regime_probability_pct: float = Field(description="Probabilitas keyakinan rezim saat ini (0-100%)")
    growth_momentum: str = Field(description="EXPANDING, SLOWING, atau CONTRACTING")
    inflation_momentum: str = Field(description="ACCELERATING, DECELERATING, atau STICKY")
    asset_allocation_weights: Dict[str, float] = Field(description="Persentase bobot alokasi ideal: Equities, Gold, Commodities, Bonds, Crypto, Cash")
    historical_playbook: str = Field(description="Panduan taktis rotasi aset institusional")
    key_signals: List[Dict[str, Any]] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# 8. Crypto Intelligence & Multi-Token Forensic Schemas
# ============================================================================

class CryptoAnalyzeRequest(BaseModel):
    symbol: str = Field(default="BTC", description="Ticker kripto (BTC, ETH, SOL, atau custom token)")
    timeframe: str = Field(default="4h", description="Timeframe analisis teknikal SMC: 1h, 4h, 1d")
    include_whale_flows: bool = Field(default=True, description="Sertakan data akumulasi Smart Money WhaleAlpha")
    include_derivatives: bool = Field(default=True, description="Sertakan funding rate & Open Interest")
    engine: Optional[str] = Field(default="hermes", description="Mesin analisis: 'hermes' atau 'calibrated'")


class CryptoAnalyzeResponse(BaseModel):
    success: bool = True
    symbol: str
    headline_recommendation: str = Field(description="Format headline: 🎯 Rekomendasi : <NAMA_KELAS_BERSIH>")
    spot_price_usd: float
    change_24h_pct: float
    whale_flow_score: int = Field(ge=0, le=100, description="Skor akumulasi smart money (0-100)")
    whale_flow_label: str = Field(description="Heavy Accumulation, Moderate Inflow, Distribution, Neutral")
    derivatives_sentiment: str = Field(description="Bullish / Long Heavy, Neutral, Bearish / Short Heavy")
    funding_rate_est: str = Field(description="Estimasi persentase funding rate per 8 jam (e.g. +0.0120%)")
    open_interest_trend: str = Field(description="Expanding, Contracting, Clustered")
    smc_levels: Dict[str, Any] = Field(description="Pivot, Support, Resistance, Order Block, Invalidation")
    hermes_verdict: str = Field(description="Putusan kognitif Hermes Reasoning Engine")
    social_text: str = Field(description="Naskah siap siar rapi ke WhatsApp / Telegram")
    engine_used: str = Field(default="hermes-agent")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ============================================================================
# 9. 15 AI Specialist Trading Council for Crypto & Macro Transmission
# ============================================================================

class CryptoCouncilArgumentsResponse(BaseModel):
    success: bool = True
    symbol: str
    catalyst: str
    intelligence_source: str = Field(default="On-Chain Radar & Real-Time Macro Transmission")
    consensus_distribution: ConsensusVoteBar
    desks: List[AgentArgumentCard]
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class CryptoCouncilDebateRequest(BaseModel):
    symbol: str = Field(default="BTC", description="Simbol token kripto (BTC, ETH, SOL)")
    catalyst: str = Field(default="Federal Reserve Rate Decision & Global M2 Expansion", description="Nama katalis pasar aktif")
    timeframe: str = Field(default="4h", description="Timeframe trading SMC")
    engine: Optional[str] = Field(default="hermes", description="Mesin deliberasi: 'hermes' atau 'calibrated'")


class CryptoCouncilDebateResponse(BaseModel):
    success: bool = True
    symbol: str
    catalyst: str
    verdict: str = Field(description="BULLISH, BEARISH, NEUTRAL, atau AVOID_VOLATILITY")
    verdict_headline: str = Field(description="Format: 🎯 Rekomendasi : <NAMA_KELAS_BERSIH>")
    supreme_dean_ruling: str
    dollar_volatility_projection: Dict[str, str] = Field(description="Estimasi pergerakan dollar/pips Knee-Jerk 0-15m vs Absorption 15m-4h")
    smc_execution_playbook: Dict[str, str] = Field(description="Order Block, Fair Value Gap, Liquidity Sweep, Invalidation")
    synthesis_markdown: str
    engine_used: str = Field(default="hermes-agent")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class MacroTransmissionResponse(BaseModel):
    success: bool = True
    macro_catalyst: str
    historical_btc_beta: float = Field(description="Koefisien sensitivitas historis volatilitas Bitcoin terhadap kejutan data")
    dxy_correlation: str = Field(description="Korelasi negatif dengan indeks Dolar AS")
    liquidity_transmission_pathway: List[str] = Field(description="Langkah-langkah rantai transmisi makro ke likuiditas kripto")
    scenarios: List[WhatIfScenarioItem] = Field(description="3-Tier Skenario Reaksi BTC: Hot Surprise, In-Line, Cool Miss")
    tactical_playbook: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


