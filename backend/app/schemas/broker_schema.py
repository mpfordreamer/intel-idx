"""Pydantic v2 Dual-Schema definitions for Stockbit-style Broker Analysis Suite."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class BrokerRowItem(BaseModel):
    symbol: str
    broker_code: str
    broker_name: str = ""
    broker_group: str = "LOCAL"
    board: str = "RG"
    investor_type: str = "ALL"
    last_7d_nets: List[float] = Field(default_factory=list)
    buy_val: float = 0.0
    buy_lot: float = 0.0
    buy_freq: int = 0
    buy_avg: float = 0.0
    sell_val: float = 0.0
    sell_lot: float = 0.0
    sell_freq: int = 0
    sell_avg: float = 0.0
    net_val: float = 0.0
    net_lot: float = 0.0
    last_price: Optional[float] = None
    price_diff_pct: Optional[float] = None
    quadrant: Optional[Literal["BOUGHT_LOW", "UNDERWATER", "SOLD_LOW", "SOLD_HIGH"]] = None
    source: str = "idx_official_public"


class BandarDetectorSummary(BaseModel):
    overall_status: str = "Neutral"
    top_1_net: float = 0.0
    top_1_status: str = "Neutral"
    top_3_net: float = 0.0
    top_3_status: str = "Neutral"
    top_5_net: float = 0.0
    top_5_status: str = "Neutral"
    top_10_net: float = 0.0
    top_10_status: str = "Neutral"
    bcr_pct: float = 0.0
    foreign_net_val: float = 0.0
    domestic_net_val: float = 0.0
    avg_buy_top3: Optional[float] = None
    avg_sell_top3: Optional[float] = None
    price_vs_avg_pct: Optional[float] = None


class QuadrantCounts(BaseModel):
    bought_low: int = 0
    underwater: int = 0
    sold_low: int = 0
    sold_high: int = 0


class BrokerAnalysisResponse(BaseModel):
    status: str = "success"
    availability_status: Literal["LIVE_SCRAPED", "DB_CACHED", "USER_IMPORTED", "AUTH_REQUIRED_OR_UNCONFIGURED"] = "DB_CACHED"
    message: str = ""
    trade_date: str = ""
    available_dates: List[str] = Field(default_factory=list)
    broker_code: Optional[str] = None
    broker_name: str = ""
    symbol: Optional[str] = None
    view_mode: Literal["activity", "transaction", "stock"] = "transaction"
    filters: Dict[str, Any] = Field(default_factory=dict)
    top_buyers: List[BrokerRowItem] = Field(default_factory=list)
    top_sellers: List[BrokerRowItem] = Field(default_factory=list)
    quadrant_points: List[BrokerRowItem] = Field(default_factory=list)
    quadrant_counts: QuadrantCounts = Field(default_factory=QuadrantCounts)
    bandar_detector: Optional[BandarDetectorSummary] = None
    ai_narrative: str = ""
    saved_count: int = 0
    source: str = ""
    social_text: str = ""
    formatted_social_text: str = ""


class BrokerSaveRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    trade_date: str = Field(..., min_length=8, max_length=16)
    broker_code: Optional[str] = None
    symbol: Optional[str] = None
    view_mode: str = "transaction"
    filters: Dict[str, Any] = Field(default_factory=dict)
    notes: str = ""
    snapshot_payload: Optional[Dict[str, Any]] = None


class BrokerImportRequest(BaseModel):
    format: Literal["csv", "json"] = "csv"
    content: str = Field(..., min_length=1)
    trade_date: str = Field(..., min_length=8, max_length=16)
    broker_code: Optional[str] = None
    broker_name: str = ""
    symbol: Optional[str] = None
    board: str = "RG"
    investor_type: str = "ALL"
