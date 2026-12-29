from datetime import datetime
from enum import Enum
from typing import Any, Literal
from pydantic import BaseModel, Field


class BitcoinHalvingPhase(str, Enum):
    FASE_AKUMULASI_MURAH = "FASE_AKUMULASI_MURAH"
    FASE_LONJAKAN_BULL_RUN = "FASE_LONJAKAN_BULL_RUN"
    FASE_PUNCAK_AMBIL_PROFIT = "FASE_PUNCAK_AMBIL_PROFIT"
    FASE_KOREKSI_DAN_RESET = "FASE_KOREKSI_DAN_RESET"


class UIHints(BaseModel):
    """
    Metadata strictly designed for seamless mapping to frontend dashboard UI widgets
    (gauges, status badges, metric cards, charts, and colors).
    """
    theme_color: str = Field(
        description="Hex color code for dashboard visual accents: #10B981 (Green/Buy), #F59E0B (Amber/Hold), #EF4444 (Red/Avoid)"
    )
    mos_badge: Literal["DISKON_BESAR", "DISKON_WAJAR", "HARGA_WAJAR", "OVERVALUED_MAHAL"] = Field(
        description="Margin of Safety classification badge for dashboard card"
    )
    financial_health_status: Literal["SANGAT_SEHAT", "CUKUP_SEHAT", "RAWAN_TEKANAN", "DISTRESS_BAHAYA"] = Field(
        description="High-level financial health tier"
    )
    gauge_score: float = Field(
        ge=0.0,
        le=100.0,
        description="Normalized 0-100 score for circular gauge / meter dashboard component",
    )


class ValuationBand(BaseModel):
    """Historical valuation standard deviation bands for interactive charts."""
    mean_pe_3y: float
    pe_std_plus_1: float
    pe_std_minus_1: float
    mean_pbv_3y: float


# =====================================================================
# 🌟 INVESTOR PERSONAS & TECHNICAL SMC SCHEMAS
# =====================================================================

class WarrenBuffettAnalysis(BaseModel):
    """
    Warren Buffett Value & Moat Methodology:
    Evaluates Economic Moat, Return on Equity (ROE), Debt Profile, Owner Earnings, and Intrinsic Value Verdict.
    """
    economic_moat: Literal["WIDE_MOAT", "NARROW_MOAT", "NO_MOAT"] = Field(
        description="Competitive advantage barrier protecting long-term profitability"
    )
    moat_sources: list[str] = Field(
        default_factory=list,
        description="Key drivers of economic moat (Brand, Switching Costs, Cost Advantage, Network Effects)"
    )
    roe_quality_pass: bool = Field(description="True if ROE > 15% consistently")
    conservative_debt_pass: bool = Field(description="True if DER <= 1.0 or interest coverage is strong")
    owner_earnings: float = Field(description="Estimated Owner Earnings (Free Cash Flow proxy)")
    buffett_score: int = Field(ge=0, le=100, description="Buffett Investment Quality Score (0-100)")
    buffett_verdict: str = Field(description="Buffett stance: e.g. WONDERFUL_COMPANY_AT_FAIR_PRICE, COMPOUNDER_HOLD, AVOID_NO_MOAT")


class PeterLynchAnalysis(BaseModel):
    """
    Peter Lynch Growth At A Reasonable Price (GARP) & PEG Methodology:
    Categorizes the business into Lynch's 6 archetypes and evaluates PEG-based valuation.
    """
    lynch_category: Literal[
        "FAST_GROWER", "STALWART", "SLOW_GROWER", "CYCLICAL", "TURNAROUND", "ASSET_PLAY"
    ] = Field(
        description="Peter Lynch's 6 corporate growth classifications"
    )
    peg_ratio: float = Field(description="Price/Earnings to Growth ratio (P/E / Growth %)")
    adjusted_peg_ratio: float = Field(
        description="PEG adjusted for dividend yield: P/E / (Growth % + Dividend Yield %)"
    )
    lynch_valuation: Literal[
        "BARGAIN_UNDERVALUED", "FAIR_VALUE", "OVERVALUED_EXPENSIVE"
    ] = Field(
        description="Lynch valuation tier: PEG < 1.0 = Bargain, 1.0-1.5 = Fair, > 2.0 = Overvalued"
    )
    ten_bagger_potential: Literal["TINGGI", "SEDANG", "RENDAH"] = Field(
        description="Potential to become a 10-bagger multi-year compounder"
    )
    lynch_summary: str = Field(description="Concise GARP investment rationale")


class BTCTechnicalPattern(BaseModel):
    """
    SMC & Technical Support-Resistance price structure for Bitcoin.
    """
    pivot_point: float = Field(description="Central pivot level in USD")
    support_levels: list[float] = Field(description="Primary support floors: S1, S2, S3 in USD")
    resistance_levels: list[float] = Field(description="Primary resistance ceilings: R1, R2, R3 in USD")
    current_pattern: str = Field(description="Dominant technical pattern (e.g. Bullish Flag Consolidation, Ascending Channel)")
    trend_structure: str = Field(description="Market structure: BULLISH_EXPANSION, CONSOLIDATION, BEARISH_CORRECTION")
    smc_key_levels: str = Field(description="High-probability SMC Order Block and Liquidity Pools")
    tactical_invalidation_level: float = Field(description="Critical invalidation level for bullish thesis in USD")


class AIPersonaType(str, Enum):
    AUTO_HERMES = "AUTO_HERMES"
    WARREN_BUFFETT = "WARREN_BUFFETT"
    PETER_LYNCH = "PETER_LYNCH"
    JEROME_POWELL = "JEROME_POWELL"
    CENTRAL_US_BANK = "CENTRAL_US_BANK"
    THE_FED = "THE_FED"
    VETERAN_TRADER_30Y = "VETERAN_TRADER_30Y"
    TRADER_EXPERT_SMC = "TRADER_EXPERT_SMC"
    CUSTOMER_SERVICE = "CUSTOMER_SERVICE"


class PersonaChatRequest(BaseModel):
    message: str = Field(description="User prompt or inquiry")
    session_id: str | None = Field(default="default_session", description="Session ID for context learning memory")
    persona: AIPersonaType = Field(default=AIPersonaType.AUTO_HERMES, description="Selected AI persona or AUTO_HERMES")
    ticker: str | None = Field(default=None, description="Optional stock ticker (e.g. BBCA, NVDA) or asset (BTC, XAU)")
    include_scraped_context: bool = Field(default=True, description="Enrich analysis with latest scraped market events")
    engine: Literal["auto", "hermes", "langgraph"] = Field(
        default="auto",
        description="Execution engine: 'auto' (smart routing), 'hermes' (Nous Hermes Agent), or 'langgraph' (LangGraph pipeline)"
    )
    scope: Literal["market", "landing"] = Field(
        default="market",
        description="Chat context scope: 'landing' (Platform Guide RAG) or 'market' (Live Market Intelligence)"
    )
    market_context: str | None = Field(
        default=None,
        description="Active frontend market view context (e.g. home, idx, us, btc, all, xau, macro)",
    )
    is_initial_briefing: bool = Field(
        default=False,
        description="Whether this request is the deterministic 1st-open cross-market briefing eligible for shared server cache",
    )
    history: list[dict[str, str]] = Field(
        default_factory=list,
        description="Optional client-supplied recent conversation turns fallback"
    )


class PersonaChatResponse(BaseModel):
    success: bool = Field(default=True)
    status: str = Field(default="success")
    session_id: str | None = Field(default=None)
    persona: AIPersonaType = Field(default=AIPersonaType.CUSTOMER_SERVICE)
    routed_persona: str | None = Field(default=None, description="Actual persona executed after AUTO_HERMES classification")
    persona_name: str | None = Field(default=None, description="Human friendly persona title")
    reply: str
    thinking_process: str | None = Field(default=None, description="Extracted step-by-step thinking reasoning from Hermes reasoning models")
    engine: str = Field(default="hermes-agent", description="Execution engine utilized for response ('hermes-agent' or 'langgraph')")
    context_used: list[str] = Field(default_factory=list)
    context_learning_used: list[str] = Field(default_factory=list, description="Historical multi-turn conversation memory retrieved")
    social_text: str | None = Field(default=None, description="Formatted WhatsApp/Telegram copy")
    formatted_social_text: str | None = Field(default=None, description="Backwards-compatible copy")


# =====================================================================
# 1. 🇮🇩 IDX INTELLIGENCE FUNDAMENTAL SCHEMA
# =====================================================================

class IDXFundamentalResponse(BaseModel):
    """
    Comprehensive fundamental intelligence response for Indonesia Stock Exchange (BEI) issuers.
    Equipped with Pydantic JSON for future dashboard and broadcast-ready formatted social media text.
    """
    ticker: str = Field(description="Official 4-letter IDX ticker, e.g. BBCA, BUMI, ASII")
    company_name: str = Field(description="Official registered corporate name on BEI")
    sector: str = Field(description="1 of 11 official BEI sectors")
    sub_sector: str = Field(description="Specific industry classification")
    market_cap_tier: str = Field(description="TIER_1_BIG_CAP (>50T), TIER_2_MID_CAP (10T-50T), or TIER_3_SMALL_CAP (<10T)")
    current_price: float = Field(description="Latest stock price in IDR")

    # Financial Ratios & Profitability
    price_to_earnings: float = Field(description="Price to Earnings (P/E) Multiple")
    price_to_book: float = Field(description="Price to Book Value (P/BV) Multiple")
    return_on_equity_pct: float = Field(description="Return on Equity (ROE %)")
    debt_to_equity_ratio: float = Field(description="Debt-to-Equity Ratio (DER)")
    net_profit_margin_pct: float = Field(description="Net Profit Margin (NPM %)")
    dividend_yield_pct: float | None = Field(default=None, description="Annualized Dividend Yield %")

    # Mathematical Quality Scores (Zero-Hallucination)
    piotroski_f_score: int = Field(ge=0, le=9, description="Piotroski F-Score (0-9)")
    piotroski_score_breakdown: dict[str, bool] = Field(description="Detailed 9-point criteria evaluation")
    altman_z_score: float = Field(description="Altman Z''-Score Emerging Market risk metric")
    altman_zone: Literal["SAFE_ZONE", "GREY_ZONE", "DISTRESS_ZONE"] = Field(description="Bankruptcy risk zone")

    # Valuation & Margin of Safety (MOS)
    graham_number: float = Field(description="Graham intrinsic value calculation in IDR")
    fair_value: float = Field(description="Consensus intrinsic fair value in IDR")
    margin_of_safety_pct: float = Field(description="Discount percentage relative to fair value")

    # Controlling Shareholder & Conglomerate Backing
    controlling_shareholder: str = Field(description="Name of Pemegang Saham Pengendali (PSP)")
    psp_ownership_pct: float = Field(description="Ownership percentage of the controlling shareholder")
    conglomerate_group: str | None = Field(default=None, description="Associated conglomerate group (e.g. Djarum, Salim, Barito)")

    # Recommendation adhering strictly to domain rules
    recommendation: Literal["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"] = Field(
        description="Clean headline recommendation: STRONG BUY AKUMULASI, BUY, HOLD WATCH, or AVOID"
    )
    ai_thesis: str = Field(description="Professional qualitative synthesis in Indonesian")
    key_strengths: list[str] = Field(description="Key fundamental advantages")
    risk_factors: list[str] = Field(description="Key fundamental risks or vulnerabilities")

    # Legendary Investor Personas Framework (Buffett & Lynch)
    warren_buffett_analysis: WarrenBuffettAnalysis | None = Field(
        default=None, description="Warren Buffett Value, Moat, and Owner Earnings evaluation"
    )
    peter_lynch_analysis: PeterLynchAnalysis | None = Field(
        default=None, description="Peter Lynch GARP, PEG ratio, and 6-category growth classification"
    )

    # Dashboard Mapping Hints & WhatsApp Pre-Rendered Copy
    ui_hints: UIHints
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    formatted_social_text: str = Field(
        description="Ready-to-broadcast copy for WhatsApp group / Telegram / Social Media"
    )


# =====================================================================
# 2. 🇺🇸 US INTELLIGENCE FUNDAMENTAL SCHEMA
# =====================================================================

class USFundamentalResponse(BaseModel):
    """
    Fundamental intelligence response for US Equities (S&P 500, NASDAQ, Megacaps).
    Equipped with Pydantic JSON for future dashboard and broadcast-ready formatted social media text.
    """
    ticker: str = Field(description="US Stock Ticker, e.g. NVDA, MSFT, AAPL, SPY")
    company_name: str = Field(description="Official corporate name")
    sector_name: str = Field(description="US Sector Taxonomy, e.g. US Semiconductors & AI Hardware")
    current_price: float = Field(description="Current price in USD")

    # Wall Street Valuation & Multiples
    trailing_pe: float = Field(description="Trailing 12-Month P/E")
    forward_pe: float = Field(description="Forward 1-Year Projected P/E")
    peg_ratio: float = Field(description="P/E to Growth Ratio (<1.0 implies undervalued relative to growth)")
    fcf_yield_pct: float = Field(description="Free Cash Flow Yield %")
    revenue_growth_3y_cagr_pct: float = Field(description="3-Year Revenue Compound Annual Growth Rate %")
    operating_margin_pct: float = Field(description="Operating Margin %")

    # Valuation & Margin of Safety
    fair_value_usd: float = Field(description="Fair Value target in USD")
    margin_of_safety_pct: float = Field(description="Discount percentage relative to fair value")
    benchmark_etf_tracking: list[str] = Field(description="Related benchmark ETFs (e.g. ['$SPY', '$QQQ', '$SMH'])")

    # Recommendation adhering strictly to domain rules
    recommendation: Literal["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"] = Field(
        description="Clean headline recommendation"
    )
    conviction_score: int = Field(ge=50, le=100, description="Conviction score (50-100%)")
    ai_thesis: str = Field(description="Wall Street fundamental outlook and institutional thesis")

    # Legendary Investor Personas Framework (Buffett & Lynch)
    warren_buffett_analysis: WarrenBuffettAnalysis | None = Field(
        default=None, description="Warren Buffett Value, Moat, and Owner Earnings evaluation"
    )
    peter_lynch_analysis: PeterLynchAnalysis | None = Field(
        default=None, description="Peter Lynch GARP, PEG ratio, and 6-category growth classification"
    )

    # Dashboard Mapping Hints & WhatsApp Pre-Rendered Copy
    ui_hints: UIHints
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    formatted_social_text: str = Field(
        description="Ready-to-broadcast copy for WhatsApp group / Telegram / Social Media"
    )


# =====================================================================
# 3. 🌐 GLOBAL MARKET & COMMODITIES INTELLIGENCE FUNDAMENTAL SCHEMA
# =====================================================================

class XAUUSDFundamentalData(BaseModel):
    """Macro fundamental indicators and drivers for Spot Gold (XAU/USD)."""
    spot_price_usd: float = Field(description="Current spot price per troy ounce in USD")
    change_24h_pct: float = Field(description="Daily price change %")
    us_10y_tips_real_yield_pct: float | None = Field(default=None, description="Estimated US 10-year real yield %, null when the feed failed")
    dxy_dollar_index: float | None = Field(default=None, description="US Dollar Currency Index (DXY), null when the feed failed")
    central_bank_net_accumulation_tonnes: float | None = Field(default=None, description="Quarterly net central bank purchases (tonnes), null because no source is connected yet")
    aisc_mining_floor_usd: float = Field(description="All-In Sustaining Cost industry support floor (~$1,350-$1,450/oz)")
    safe_haven_regime: Literal["BULLISH_SAFE_HAVEN", "NETRAL", "TEKANAN_DOLAR"]
    recommendation: Literal["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"]
    thesis: str = Field(description="Macro thesis explaining gold driver dynamics")


class BitcoinFundamentalData(BaseModel):
    """
    Macro and on-chain fundamental indicators for Bitcoin (BTC/USD).
    Featuring intuitive, human-understandable halving phase terminology.
    """
    spot_price_usd: float = Field(description="Current Bitcoin spot price in USD")
    change_24h_pct: float = Field(description="Daily price change %")
    days_since_halving: int = Field(description="Number of days elapsed since the April 2024 halving")
    halving_phase_code: BitcoinHalvingPhase = Field(
        description="Machine-readable enum code for Bitcoin cycle phase"
    )
    halving_phase_label: str = Field(
        description="Intuitive investor-friendly phase label (e.g. 'Fase Lonjakan Bull Run (Kenaikan Pesat)')"
    )
    etf_net_inflow_7d_usd_million: float | None = Field(default=None, description="Rolling 7-day institutional ETF net inflow in USD Millions")
    mvrv_z_score: float | None = Field(default=None, description="Market Value to Realized Value ratio Z-Score")
    global_m2_liquidity_trend: Literal["LIKUIDITAS_BERTUMBUH", "LIKUIDITAS_STABIL", "LIKUIDITAS_MENGETAT"] = Field(
        description="Global M2 money supply trend"
    )
    recommendation: Literal["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"]
    thesis: str = Field(description="Fundamental cycle and institutional liquidity thesis")
    technical_pattern: BTCTechnicalPattern | None = Field(
        default=None,
        description="Deterministic technical S/R levels and SMC pattern to complement fundamental cycle"
    )


class GlobalMacroFundamentalResponse(BaseModel):
    """
    Comprehensive Global Macro, Commodities, Spot Gold (XAU/USD), and Bitcoin Intelligence Response.
    Equipped with Pydantic JSON for future dashboard and broadcast-ready formatted social media text.
    """
    session_name: str = Field(description="Briefing session label (e.g. Morning Commodity Briefing)")
    report_date: str = Field(description="Formatted publication date")
    gold_xauusd: XAUUSDFundamentalData
    bitcoin_btcusd: BitcoinFundamentalData
    physical_commodities: dict[str, dict[str, float]] = Field(
        description="Physical price and change % for 12 benchmark commodities (WTI, Brent, Coal, Nickel, Tin, etc.)"
    )
    top_gainers: list[str] = Field(description="Top gaining macro assets of the day")
    top_losers: list[str] = Field(description="Top declining macro assets of the day")

    # Dashboard Mapping Hints & WhatsApp Pre-Rendered Copy
    ui_hints: UIHints
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    formatted_social_text: str = Field(
        description="Ready-to-broadcast copy for Ternak Saham News WhatsApp channel / Social Media"
    )
