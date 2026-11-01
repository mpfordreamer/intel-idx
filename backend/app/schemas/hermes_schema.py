from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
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
    model: str = "gemini-3.8-flash"
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class HermesXAUAnalysisResponse(BaseModel):
    success: bool
    asset: str = "XAU/USD (Gold)"
    macro_thesis: str
    key_drivers: List[str]
    latency_seconds: float
    engine: str = "hermes-agent"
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
