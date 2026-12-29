"""
council_schema.py — Pydantic Schemas for Macro & Commodities 15 AI Trading Council
Strictly validated data contracts for TradingView Economic Calendar, 15 Specialist Desks,
What-If Scenarios, Hermes-Powered Debate, and Multi-News Arbitration.
"""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


# TradingView News & Scraped Sentiment

class TradingViewNewsItem(BaseModel):
    id: Optional[str] = None
    title: str
    source: str = "TradingView"
    published_at: str
    url: str = "https://www.tradingview.com/news/"
    summary: Optional[str] = None
    symbols: List[str] = Field(default_factory=list)


# Economic Calendar (2+ Years)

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
    status_label: Optional[str] = Field(default=None, description="Status rilis: RELEASED, UPCOMING, HISTORICAL_AI_CACHE")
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


# Specialist Arguments & Consensus Stance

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


# What-If Scenario Matrix (3-Tier Institutional Pips & SMC)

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


# Hermes-Powered Council Debate & Grand Master Vance Ruling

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


# Multi-News Vault & Cascade Conflict Arbitration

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


# Comprehensive Macro Stance & Regime Intelligence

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
    asset_allocation_weights: Dict[str, float] = Field(
        default_factory=dict,
        description="Deprecated numeric field maintained empty for Rule 9 compliance",
    )
    tactical_asset_stances: Dict[str, str] = Field(
        default_factory=dict,
        description="Arahan taktis kualitatif per kelas aset tanpa bobot persentase",
    )
    historical_playbook: str = Field(description="Panduan taktis rotasi aset institusional")
    key_signals: List[Dict[str, Any]] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# Crypto Intelligence & Multi-Token Forensic Schemas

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


# AI Specialist Trading Council for Crypto & Macro Transmission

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




# Multi-Asset Hermes Advisor, Sector Sub-Agents & Categorized News Schemas

DecisionAction = Literal["BUY", "ACCUMULATION", "WAIT_AND_SEE", "BE_CAREFUL", "SELL", "HOLD", "INVEST"]
AssetGroupType = Literal["ASSETS", "FIAT"]
HorizonWindowType = Literal["SHORT_TERM", "LONG_TERM"]
AssetClassType = Literal[
    "IDX_EQUITIES",
    "US_EQUITIES",
    "GOLD_SILVER",
    # "BONDS",
    "BTC_CRYPTO",
    # "COMMODITIES",
    "CASH_USD",
    "CASH_IDR",
]
NewsCategoryType = Literal[
    "INDONESIAN_MACRO",
    "US_MACRO",
    "GLOBAL_MACRO",
    "GOLD",
    "SILVER",
    "CRYPTO",
]


class TechnicalSignalSummary(BaseModel):
    ma_type: str = Field(default="EMA")
    ma_length: int = Field(default=21)
    rsi_14: float = Field(default=50.0)
    ma_distance_pct: float = Field(default=0.0)
    extension_ma_10: float = Field(default=0.0)
    lowest_252d_pct: float = Field(default=0.0)
    highest_252d_pct: float = Field(default=0.0)
    is_extreme_low: bool = Field(default=False)
    is_extreme_high: bool = Field(default=False)
    sma_50: Optional[float] = None
    sma50_distance_pct: float = Field(default=0.0)
    ema21_above_sma50: bool = Field(default=False)
    bb_percent_b: float = Field(default=0.5)
    bb_width_pct: float = Field(default=0.0)
    bb_expanding: bool = Field(default=False)
    rsi_signal_ma: float = Field(default=50.0)
    rsi_signal_spread: float = Field(default=0.0)
    momentum_score: int = Field(default=50)
    trend_score: int = Field(default=50)
    bb_score: int = Field(default=50)
    smc_score: int = Field(default=50)
    smc_bias: str = Field(default="NEUTRAL_RANGE")
    nearest_fresh_support: Optional[float] = None
    nearest_fresh_resistance: Optional[float] = None
    recent_liquidity_sweep: str = Field(default="NONE")
    liquidity_note: str = Field(default="")


class MacroForecastMetric(BaseModel):
    indicator_key: str
    label_id: str
    label_en: str
    current_display: str
    forecast_display: str
    direction: str = Field(description="BULLISH, NEUTRAL_EASING, STABLE, PRESSURED, CONTRACTION")
    impact_note_id: str
    impact_note_en: str


class AssetClassSubAgentReport(BaseModel):
    asset_class: AssetClassType
    asset_group: AssetGroupType = Field(default="ASSETS")
    display_name_id: str
    display_name_en: str
    benchmark_ticker: str
    target_route: str = Field(default="/terminal/macro")
    source_conclusion_ref: str = Field(default="")
    index_decision: DecisionAction
    short_term_decision: DecisionAction
    long_term_decision: DecisionAction
    best_horizon: HorizonWindowType = Field(default="LONG_TERM")
    best_horizon_score: int = Field(default=50)
    best_horizon_decision: DecisionAction = Field(default="WAIT_AND_SEE")
    newbie_action_id: str = Field(default="")
    newbie_action_en: str = Field(default="")
    tier_1_score: int = Field(default=50)
    tier_2_score: int = Field(default=50)
    tier_3_score: int = Field(default=50)
    upside_opportunity_score: int = Field(default=50)
    short_term_score: int = Field(default=50)
    long_term_score: int = Field(default=50)
    top_down_score: int = Field(default=50)
    quant_score: Optional[int] = None
    hermes_ai_score: Optional[int] = None
    hermes_weight_pct: int = Field(default=0)
    score_breakdown_note: str = Field(default="")
    health_label: str = Field(default="MODERAT")
    tier_1_macro_id: str = Field(default="")
    tier_1_macro_en: str = Field(default="")
    tier_2_sector_id: str = Field(default="")
    tier_2_sector_en: str = Field(default="")
    tier_3_instrument_id: str = Field(default="")
    tier_3_instrument_en: str = Field(default="")
    leading_drivers: List[str] = Field(default_factory=list)
    risk_factors: List[str] = Field(default_factory=list)
    technical_summary: TechnicalSignalSummary = Field(default_factory=TechnicalSignalSummary)
    current_signal_id: str
    current_signal_en: str
    forecast_outlook_id: str
    forecast_outlook_en: str
    reasoning_id: str
    reasoning_en: str
    example_instruments: List[str] = Field(default_factory=list)


class FxSavingVerdict(BaseModel):
    preferred_currency: Literal["USD", "IDR", "BALANCED"] = Field(default="BALANCED")
    headline_id: str
    headline_en: str
    summary_id: str
    summary_en: str
    usd_idr_display: str = Field(default="Menunggu Kutipan")
    dxy_display: str = Field(default="Menunggu Kutipan")
    rate_spread_display: str = Field(default="-")


class HorizonDecision(BaseModel):
    horizon: Literal["SHORT_TERM", "LONG_TERM"]
    horizon_label_id: str
    horizon_label_en: str
    headline_action: DecisionAction
    primary_asset_classes: List[AssetClassType] = Field(default_factory=list)
    accumulate_on_weakness_classes: List[AssetClassType] = Field(default_factory=list)
    cautious_or_avoid_classes: List[AssetClassType] = Field(default_factory=list)
    tactical_guidance_id: str
    tactical_guidance_en: str
    key_catalysts: List[str] = Field(default_factory=list)


class CategorizedNewsItem(BaseModel):
    title: str
    source: str
    url: str = Field(default="")
    published_at: str = Field(default="")
    sentiment: str = Field(default="NEUTRAL")
    impact: str = Field(default="MEDIUM")


class NewsCategoryDigest(BaseModel):
    category: NewsCategoryType
    label_id: str
    label_en: str
    sentiment_class: Literal["BULLISH", "NEUTRAL", "BEARISH"] = Field(default="NEUTRAL")
    summary_id: str
    summary_en: str
    articles: List[CategorizedNewsItem] = Field(default_factory=list)


class GroupPriorityDecision(BaseModel):
    chosen_group: AssetGroupType
    assets_upside_opportunity_score: int
    fiat_safety_carry_score: int
    macro_alignment: str = Field(default="SELECTIVE")
    technical_alignment: str = Field(default="NEUTRAL")
    group_rationale_id: str
    group_rationale_en: str


class SubclassPrioritySelection(BaseModel):
    chosen_asset_class: AssetClassType
    chosen_display_name_id: str
    chosen_display_name_en: str
    chosen_horizon: HorizonWindowType = Field(default="LONG_TERM")
    chosen_action: DecisionAction
    chosen_score: int
    upside_opportunity_score: int
    macro_score: int
    technical_score: int
    target_route: str
    subclass_rationale_id: str
    subclass_rationale_en: str


class FiatAssetAlternative(BaseModel):
    asset_class: AssetClassType
    display_name_id: str
    display_name_en: str
    benchmark_ticker: str
    best_horizon: HorizonWindowType = Field(default="LONG_TERM")
    action: DecisionAction
    score: int
    target_route: str
    rationale_id: str
    rationale_en: str


class PrimaryFocusDecision(BaseModel):
    priority_1_group_decision: GroupPriorityDecision
    priority_2_subclass_selection: SubclassPrioritySelection
    asset_alternative_when_fiat_wins: Optional[FiatAssetAlternative] = None
    fiat_liquidity_action: Dict[str, Any] = Field(default_factory=dict)


class MacroAssetAdvisorResponse(BaseModel):
    schema_version: int = Field(default=6)
    status: str = Field(default="ok")
    primary_focus_decision: PrimaryFocusDecision
    macro_regime: str
    macro_regime_label_id: str
    macro_regime_label_en: str
    macro_news_synthesis_id: str
    macro_news_synthesis_en: str
    current_vs_forecast: List[MacroForecastMetric] = Field(default_factory=list)
    fx_saving_verdict: FxSavingVerdict
    short_term_decision: HorizonDecision
    long_term_decision: HorizonDecision
    sub_agent_reports: List[AssetClassSubAgentReport] = Field(default_factory=list)
    categorized_news_digests: List[NewsCategoryDigest] = Field(default_factory=list)
    stability_state: Dict[str, Any] = Field(default_factory=dict)
    agent_team: Optional[Dict[str, Any]] = Field(
        default=None, description="Finished sub-agent count and time; null when a single AI call was used"
    )
    engine_used: str = Field(default="hermes-thinking-caveman")
    generated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
