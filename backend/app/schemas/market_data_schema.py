"""Typed, source-attributed market panels and unmodified daily observations."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Availability = Literal['available', 'partial', 'stale', 'unavailable']
ChartMarket = Literal['index', 'forex', 'idx', 'us']
VolumeKind = Literal['traded', 'tick', 'reported', 'unavailable']


class MarketModel(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)


class PerformanceReturns(MarketModel):
    d1: float | None = None
    w1: float | None = None
    m1: float | None = None
    m3: float | None = None
    ytd: float | None = None
    y1: float | None = None


class MarketSeriesPoint(MarketModel):
    time: int = Field(gt=0)
    close: float = Field(gt=0)


class DailyHistoryBar(MarketSeriesPoint):
    open: float | None = None
    high: float | None = None
    low: float | None = None
    volume: float | None = None
    completed: bool = False


class DailyHistoryResult(MarketModel):
    provider_symbol: str
    source: str = 'yahoo_finance_v8'
    fetched_at: float
    bars: list[DailyHistoryBar] = Field(default_factory=list)
    quote_price: float | None = Field(default=None, gt=0)
    quote_time: int | None = None
    currency: str | None = None
    timezone: str | None = None
    session_status: Literal['open', 'closed', 'unknown'] = 'unknown'
    availability: Availability = 'unavailable'
    reason: str | None = None
    volume_kind: VolumeKind = 'unavailable'
    volume_unit: str | None = None


class MarketUniverseCoverage(MarketModel):
    universe: str
    expected: int | None = None
    received: int = 0
    complete: bool = False
    missing_symbols: list[str] = Field(default_factory=list)


class MarketRowProvenance(MarketModel):
    timezone: str | None = None
    source: str
    as_of: int | None = None
    history_as_of: int | None = None
    availability: Availability
    session_status: Literal['open', 'closed', 'unknown'] = 'unknown'
    reason: str | None = None


class IndexPerformanceRow(MarketRowProvenance):
    symbol: str
    provider_symbol: str
    name: str
    market: Literal['index'] = 'index'
    region: str
    currency: str
    price: float | None = None
    returns: PerformanceReturns = Field(default_factory=PerformanceReturns)
    missing_periods: dict[str, str] = Field(default_factory=dict)
    sma50: float | None = None
    sma200: float | None = None
    trend: Literal['strong_up', 'up', 'strong_down', 'down', 'sideways', 'unavailable']


class Range52w(MarketModel):
    low: float
    high: float
    position_pct: float | None = None


class ForexPerformanceRow(MarketRowProvenance):
    symbol: str
    provider_symbol: str
    name: str
    market: Literal['forex'] = 'forex'
    currency: str
    base_currency: str
    quote_currency: str
    precision: int
    price: float | None = None
    returns: PerformanceReturns = Field(default_factory=PerformanceReturns)
    missing_periods: dict[str, str] = Field(default_factory=dict)
    sparkline: list[MarketSeriesPoint] = Field(default_factory=list)
    range52w: Range52w | None = None


class MarketMoverRow(MarketRowProvenance):
    symbol: str
    name: str
    market: Literal['idx', 'us', 'all', 'macro']
    exchange: str
    currency: str
    precision: int | None = None
    price: float = Field(gt=0)
    change_pct: float
    volume: float | None = None
    sparkline: list[MarketSeriesPoint] = Field(default_factory=list)


class MarketOverviewEnvelope(MarketModel):
    source: str
    fetched_at: int
    as_of: int | None = None
    availability: Availability
    error: str | None = None
    coverage: MarketUniverseCoverage


class IndexOverviewResponse(MarketOverviewEnvelope):
    rows: list[IndexPerformanceRow]


class ForexOverviewResponse(MarketOverviewEnvelope):
    rows: list[ForexPerformanceRow]


class StockMoversResponse(MarketOverviewEnvelope):
    market: Literal['idx', 'us', 'all', 'macro']
    gainers: list[MarketMoverRow]
    losers: list[MarketMoverRow]


class EquitySnapshotResult(MarketModel):
    market: Literal['idx', 'us']
    source: str = 'tradingview_scanner'
    fetched_at: int
    as_of: int | None = None
    rows: list[dict] = Field(default_factory=list)
    total: int | None = None
    availability: Availability = 'unavailable'
    reason: str | None = None
