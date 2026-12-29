"""
arbitrage_schema.py — Pydantic Schemas for 'Arbitrase 4 News' XAU/USD Analysis.
Models the composite evaluation of 4 simultaneous high-impact economic sub-metrics
(PPI, CPI, NFP, FOMC) to identify divergence, fakeout traps, and XAU/USD pips action.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ArbitrageSubMetric(BaseModel):
    key: str = Field(description="Unique metric key, e.g. ppi_mom, core_ppi_mom")
    name: str = Field(description="Display title, e.g. US PPI MoM (Headline)")
    category: str = Field(default="headline", description="'headline' or 'core' or 'secondary'")
    previous: str = Field(default="0.0%", description="Previous period actual value")
    forecast: str = Field(default="0.0%", description="Consensus forecast / expectation")
    actual: Optional[str] = Field(default=None, description="Actual released number")
    unit: str = Field(default="%", description="Unit of measurement (% or K)")
    is_live: bool = Field(default=False, description="True when actual came from the live calendar, not the sample template")
    higher_is_bullish_usd: bool = Field(
        default=True,
        description="True if actual > forecast strengthens USD (Bearish Gold). False for Unemployment Rate.",
    )
    individual_bias: Optional[str] = Field(
        default=None,
        description="HAWKISH_USD (Bearish Gold), DOVISH_USD (Bullish Gold), or NEUTRAL",
    )
    bias_explanation: Optional[str] = Field(
        default=None,
        description="Brief institutional explanation of the metric impact",
    )
    delta_vs_forecast: Optional[str] = Field(
        default=None,
        description="Difference between Actual and Consensus Forecast",
    )
    delta_vs_previous: Optional[str] = Field(
        default=None,
        description="Difference between Latest Actual and Previous period value",
    )
    momentum_direction: Optional[str] = Field(
        default=None,
        description="ACCELERATING, DECELERATING, or FLAT relative to previous period",
    )
    trend_1q_summary: Optional[str] = Field(
        default=None,
        description="1-Quarter (~3 monthly prints) historical trajectory for this metric",
    )
    trend_1y_summary: Optional[str] = Field(
        default=None,
        description="1-Year (~12 months ago) historical comparison for this metric",
    )


class ArbitrageCatalystTemplate(BaseModel):
    catalyst_id: str = Field(description="Katalis ID: PPI, CPI, NFP, or FOMC")
    catalyst_name: str = Field(description="Full name, e.g. US Producer Price Index (PPI)")
    schedule_context: str = Field(description="Release schedule & impact tier")
    dominant_rule: str = Field(description="Macro priority hierarchy rule")
    is_live_synced: bool = Field(default=False, description="True when values came from live economic calendar")
    as_of_date: Optional[str] = Field(default=None, description="Date of newest matched release")
    metrics: List[ArbitrageSubMetric] = Field(description="The 4 sub-metrics of this release")


class ArbitrageEvaluateRequest(BaseModel):
    catalyst_id: str = Field(default="PPI", description="Catalyst to evaluate: PPI, CPI, NFP, or FOMC")
    lang: str = Field(default="id", description="Output language: 'id' or 'en'")
    is_simulation: bool = Field(
        default=False,
        description="True when evaluating user what-if edits so simulated scenarios do not log RL tickets",
    )
    metrics: Optional[List[ArbitrageSubMetric]] = Field(
        default=None,
        description="Optional list of 4 sub-metrics with actual values. If omitted, uses template defaults.",
    )


class InstrumentImpactItem(BaseModel):
    ticker: str = Field(description="Instrument ticker, e.g. XAU/USD, DXY, US10Y, BTC/USD")
    name: str = Field(description="Readable instrument name, e.g. Emas Fisik, Indeks Dolar AS")
    asset_class: str = Field(default="Precious Metals", description="Asset class category")
    bias: str = Field(description="BULLISH, BEARISH, or NEUTRAL")
    expected_move: str = Field(description="Estimated move percentage or range, e.g. '+1.8% to +2.5%'")
    target_pips: Optional[str] = Field(default=None, description="Pips target if applicable")
    transmission_reason: str = Field(description="Macro transmission thesis for this asset")


class CrossAssetImpactMatrix(BaseModel):
    bullish_instruments: List[InstrumentImpactItem] = Field(default_factory=list)
    bearish_instruments: List[InstrumentImpactItem] = Field(default_factory=list)
    neutral_instruments: List[InstrumentImpactItem] = Field(default_factory=list)
    macro_catalyst_context: str = Field(default="")


class ArbitrageEvaluateResponse(BaseModel):
    success: bool = True
    catalyst_id: str
    catalyst_name: str
    composite_ratio: str
    hawkish_count: int
    dovish_count: int
    neutral_count: int
    alignment_type: str  # HARMONIC_ALIGNED, DIVERGENCE_SPLIT, BALANCED_CONFLICT
    headline_trap_risk: str  # HIGH, MEDIUM, LOW
    trap_warning_detail: Optional[str] = None
    xau_verdict: str  # Standardized IDX-Intel non-technical headline
    expected_pips: str
    tactical_action: str
    institutional_summary: str
    macro_regime: str = "CONSOLIDATION"
    invalidation_condition: Optional[str] = None
    historical_context: Optional[Dict[str, Any]] = None
    evaluated_metrics: List[ArbitrageSubMetric]
    council_specialists: Optional[List[dict]] = None
    impacted_instruments: Optional[CrossAssetImpactMatrix] = None
    rl_calibration: Optional[Dict[str, Any]] = None
    agent_team: Optional[Dict[str, Any]] = Field(
        default=None, description="Sub-agent team view in the requested language; null when no team result applies"
    )
    router_used: str = "default"
    timestamp: datetime = Field(default_factory=utc_now)
