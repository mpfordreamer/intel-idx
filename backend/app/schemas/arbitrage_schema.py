"""
arbitrage_schema.py — Pydantic Schemas for 'Arbitrase 4 News' XAU/USD Analysis.
Models the composite evaluation of 4 simultaneous high-impact economic sub-metrics
(PPI, CPI, NFP, FOMC) to identify divergence, fakeout traps, and XAU/USD pips action.
"""

from datetime import datetime, timezone
from typing import List, Optional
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


class ArbitrageCatalystTemplate(BaseModel):
    catalyst_id: str = Field(description="Katalis ID: PPI, CPI, NFP, or FOMC")
    catalyst_name: str = Field(description="Full name, e.g. US Producer Price Index (PPI)")
    schedule_context: str = Field(description="Release schedule & impact tier")
    dominant_rule: str = Field(description="Macro priority hierarchy rule")
    metrics: List[ArbitrageSubMetric] = Field(description="The 4 sub-metrics of this release")


class ArbitrageEvaluateRequest(BaseModel):
    catalyst_id: str = Field(default="PPI", description="Catalyst to evaluate: PPI, CPI, NFP, or FOMC")
    metrics: Optional[List[ArbitrageSubMetric]] = Field(
        default=None,
        description="Optional list of 4 sub-metrics with actual values. If omitted, uses template defaults.",
    )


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
    evaluated_metrics: List[ArbitrageSubMetric]
    council_specialists: Optional[List[dict]] = None
    timestamp: datetime = Field(default_factory=utc_now)
