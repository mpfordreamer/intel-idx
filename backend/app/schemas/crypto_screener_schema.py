"""
crypto_screener_schema.py — Pydantic Schemas for WhaleAlpha Crypto Radar & Screener.
Powers the institutional smart money tracking, multi-chain whale ranking,
performance dossiers, and real-time whale trading signals.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class WhaleCardItem(BaseModel):
    id: str
    name: str
    chain: str  # Ethereum, Solana, Arbitrum, Base
    address: str  # Display shortened address
    full_address: str  # Full copyable address
    verified: bool = True
    win_rate_pct: float
    wins_count: int
    losses_count: int
    max_drawdown_pct: float
    drawdown_status: str
    growth_90d_pct: float
    growth_subtitle: str
    sharpe_ratio: float
    profit_factor: float
    calmar_ratio: float
    sortino_ratio: float
    consistency_score: int
    alpha_score: int
    strategy_type: str
    description: str
    anti_wash_trading_verified: bool = True


class LiveWhaleSignal(BaseModel):
    id: str
    whale_name: str
    action: str  # BUY or SELL
    amount_usd: float
    asset: str
    chain: str
    win_rate_pct: float
    max_drawdown_pct: float
    time_ago: str
    timestamp: int


class MonthlyPnLItem(BaseModel):
    month: str
    return_pct: float


class ClosedTradeItem(BaseModel):
    type: str  # BUY or SELL
    asset: str
    entry_price: str
    position_size: str
    pnl_realized_pct: float
    time: str
    tx_hash: str


class WhaleDetailResponse(BaseModel):
    whale: WhaleCardItem
    equity_growth_curve: List[float]
    btc_benchmark_curve: List[float]
    eth_benchmark_curve: List[float]
    underwater_drawdown_curve: List[float]
    timestamps: List[str]
    monthly_pnl: List[MonthlyPnLItem]
    closed_trades: List[ClosedTradeItem]


class CryptoScreenerResponse(BaseModel):
    total_whales: int
    live_radar_status: str = "9 Whales Terverifikasi"
    avg_win_rate_pct: float = 82.9
    max_drawdown_threshold: float = 8.0
    filters_applied: dict
    whales: List[WhaleCardItem]
    live_signals: List[LiveWhaleSignal]

