"""
realtime_quote_model.py — SQLAlchemy 2.0 Async Model for Real-Time Market Quotes.
Provides ACID storage and sub-millisecond retrieval for multi-asset quotes
(IHSG, S&P 500, BTC, XAU, and top equities) with intraday sparklines and institutional ratios.
"""

from typing import Any, List
from sqlalchemy import Float, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class RealtimeMarketQuote(Base):
    """
    Stores snapshot of real-time price, intraday movement, and fundamental multiples
    for multi-asset securities across Indonesia (IDX), United States (US),
    Bitcoin (BTC), and Spot Gold (XAU).
    """
    __tablename__ = "realtime_market_quotes"
    __table_args__ = (
        Index("ix_realtime_quotes_market_ticker", "market", "ticker"),
        Index("ix_realtime_quotes_updated_at", "updated_at"),
    )

    ticker: Mapped[str] = mapped_column(String(15), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    market: Mapped[str] = mapped_column(String(15), nullable=False, index=True)  # IDX, US, BTC, XAU, COMMODITY
    sector: Mapped[str | None] = mapped_column(String(100), nullable=True)
    sub_industry: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Price and intraday movement
    price: Mapped[float] = mapped_column(Float, nullable=False)
    change_pct: Mapped[float] = mapped_column(Float, nullable=False)
    change_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(5), default="USD", nullable=False)

    high_24h: Mapped[float | None] = mapped_column(Float, nullable=True)
    low_24h: Mapped[float | None] = mapped_column(Float, nullable=True)
    high_52w: Mapped[float | None] = mapped_column(Float, nullable=True)
    low_52w: Mapped[float | None] = mapped_column(Float, nullable=True)
    open_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    previous_close: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Institutional fundamental multiples
    market_cap: Mapped[str | None] = mapped_column(String(100), nullable=True)
    pe_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    forward_pe: Mapped[float | None] = mapped_column(Float, nullable=True)
    peg_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    pbv_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    roe_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    der_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_margin_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    dividend_yield_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Institutional analysis & forensic tags
    recommendation: Mapped[str | None] = mapped_column(String(50), nullable=True)
    moat: Mapped[str | None] = mapped_column(String(50), nullable=True)
    conglomerate: Mapped[str | None] = mapped_column(String(100), nullable=True)
    congress_trades_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Intraday points for visual SVG chart & custom dynamic metrics (e.g. BTC, XAU, commodities)
    sparkline_points: Mapped[List[float]] = mapped_column(JSONB, nullable=False, default=list)
    custom_metrics: Mapped[List[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True, default=list)
    source: Mapped[str] = mapped_column(String(50), default="finnhub_yahoo", nullable=False)

    def to_dict(self) -> dict[str, Any]:
        """Convert model instance to standard dictionary representation."""
        return {
            "ticker": self.ticker,
            "name": self.name,
            "company_name": self.name,
            "market": self.market,
            "sector": self.sector,
            "sub_industry": self.sub_industry,
            "price": self.price,
            "change_pct": self.change_pct,
            "change_24h_pct": self.change_pct,
            "change_value": self.change_value,
            "currency": self.currency,
            "high_24h": self.high_24h,
            "low_24h": self.low_24h,
            "high_52w": self.high_52w,
            "low_52w": self.low_52w,
            "open_price": self.open_price,
            "previous_close": self.previous_close,
            "market_cap": self.market_cap,
            "pe_ratio": self.pe_ratio,
            "forward_pe": self.forward_pe,
            "peg_ratio": self.peg_ratio,
            "pbv_ratio": self.pbv_ratio,
            "roe_pct": self.roe_pct,
            "der_ratio": self.der_ratio,
            "net_margin_pct": self.net_margin_pct,
            "dividend_yield_pct": self.dividend_yield_pct,
            "recommendation": self.recommendation,
            "moat": self.moat,
            "conglomerate": self.conglomerate,
            "congress_trades_count": self.congress_trades_count,
            "sparkline_points": self.sparkline_points or [],
            "custom_metrics": self.custom_metrics or [],
            "source": self.source,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

