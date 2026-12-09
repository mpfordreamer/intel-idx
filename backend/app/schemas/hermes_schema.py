from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class HermesForensicRequest(BaseModel):
    ticker: str = Field(..., description="Ticker emiten (contoh: BBCA, NVDA)")
    market: str = Field(default="idx", description="'idx' untuk BEI atau 'us' untuk Wall Street")
    context: Optional[str] = Field(default=None, description="Konteks tambahan dari berita/filing")


class HermesForensicResponse(BaseModel):
    success: bool
    ticker: str
    market: str
    forensic_report: str
    latency_seconds: float
    engine: str = "hermes-agent"
    router_used: str = "default"
    model: str = "gemini-3.8-flash"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class HermesXAUAnalysisResponse(BaseModel):
    success: bool
    asset: str = "XAU/USD (Gold)"
    macro_thesis: str
    key_drivers: List[str]
    latency_seconds: float
    engine: str = "hermes-agent"
    router_used: str = "default"
    model: str = "gemini-3.8-flash"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class HermesBTCAnalysisResponse(BaseModel):
    success: bool
    asset: str = "BTC/USD (Bitcoin)"
    macro_thesis: str
    key_drivers: List[str]
    latency_seconds: float
    engine: str = "hermes-agent"
    model: str = "gemini-3.8-flash"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class HermesSystemAuditResponse(BaseModel):
    success: bool
    status: str
    operational_health: str
    daily_quotas_status: Dict[str, Any]
    audit_findings: List[str]
    recommendations: List[str]
    latency_seconds: float
    engine: str = "hermes-agent"
    model: str = "gemini-3.8-flash"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())



# =========================================================================
# AI RECOMMENDED STOCKS — Synthesized Output Schema
# =========================================================================

class AIRecommendedStockItem(BaseModel):
    """Single AI-curated IDX stock card enriched with Hermes analytical metadata."""

    ticker: str
    company_name: str
    market: str = "IDX"
    sector: str = ""
    sub_industry: str = ""
    price: float = 0.0
    change_24h_pct: float = 0.0
    currency: str = "IDR"
    pe_ratio: Optional[float] = None
    forward_pe: Optional[float] = None
    peg_ratio: Optional[float] = None
    pbv_ratio: Optional[float] = None
    roe_pct: Optional[float] = None
    der_ratio: Optional[float] = None
    net_margin_pct: Optional[float] = None
    dividend_yield_pct: float = 0.0
    revenue_growth_pct: Optional[float] = None
    eps_growth_pct: Optional[float] = None
    operating_margin_pct: Optional[float] = None
    fcf_ttm: Optional[float] = None
    perf_w_pct: Optional[float] = None
    perf_1m_pct: Optional[float] = None
    perf_3m_pct: Optional[float] = None
    market_cap: str = ""
    moat: str = "NARROW"
    recommendation: str = "HOLD"
    congress_trades_count: int = 0
    conglomerate: Optional[str] = None
    high_52w: Optional[float] = None
    low_52w: Optional[float] = None
    sparkline_points: List[float] = Field(default_factory=list)
    custom_metrics: List[Dict[str, Any]] = Field(default_factory=list)
    # === New AI-enriched fields ===
    trading_style: Literal["DAILY_TRADE", "SWING_TRADE", "INVESTING"] = "SWING_TRADE"
    is_jumbo_dividend: bool = False
    primary_catalyst: str = ""
    hermes_reasoning: str = ""
    confidence_score: Optional[float] = None
    # === Hybrid Dual-Layer RL & Sticky Cache Telemetry ===
    quant_score: Optional[float] = None
    hermes_score: Optional[float] = None
    rl_calibrated_score: Optional[float] = None
    applied_rl_weight: Optional[float] = None
    sticky_retained: bool = False
    active_rl_lessons_count: int = 0


class HermesAIStocksResponse(BaseModel):
    """Full synthesized AI stock recommendations payload from HermesService."""

    success: bool
    is_pre_market: bool = False
    pre_market_note: str = ""
    total_recommended: int
    macro_regime: str = ""
    commodity_signal: str = ""
    ihsg_coverage: int = 0
    idx_news_sources: List[str] = Field(default_factory=list)
    idx_news_headlines: List[str] = Field(default_factory=list)
    fundamental_scanner_count: int = 0
    rl_applied_weight: Optional[float] = None
    rl_sample_count: Optional[int] = None
    sticky_investing_count: int = 0
    stocks: List[AIRecommendedStockItem]
    cognitive_reasoning: str = ""
    latency_seconds: float
    engine: str = "hermes-agent"
    model: str = "gemini-3.8-flash"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
