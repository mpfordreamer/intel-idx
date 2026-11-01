from datetime import datetime
from sqlalchemy import BigInteger, Float, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class FundamentalSnapshot(Base):
    """
    Stores historical and current fundamental snapshots of IDX and US equities.
    Provides L2 database persistence, change detection (content-hash), and
    offline resilience against scraper rate-limiting.
    """
    __tablename__ = "fundamental_snapshots"
    __table_args__ = (
        Index("ix_fundamental_ticker_market", "ticker", "market"),
        Index("ix_fundamental_hash", "fundamental_hash"),
        Index("ix_fundamental_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(15), nullable=False, index=True)
    market: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # 'IDX' or 'US'
    fundamental_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # SHA-256

    # Real Financial Metrics
    price: Mapped[float] = mapped_column(Float, nullable=False)
    eps: Mapped[float | None] = mapped_column(Float, nullable=True)
    bvps: Mapped[float | None] = mapped_column(Float, nullable=True)
    pe_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    forward_pe: Mapped[float | None] = mapped_column(Float, nullable=True)
    pbv_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    peg_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)  # User requested: PEG ratio
    roe_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    der_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_margin_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    fcf: Mapped[float | None] = mapped_column(Float, nullable=True)
    dividend_yield_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Deterministic Quantitative Scores
    piotroski_f_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    altman_z_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    altman_zone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    fair_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    margin_of_safety_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    recommendation: Mapped[str | None] = mapped_column(String(35), nullable=True)

    # Full Payload for Instant Replay & Zero-Latency Fetching
    full_response_json: Mapped[dict] = mapped_column(JSONB, nullable=False)
    formatted_social_text: Mapped[str] = mapped_column(Text, nullable=False)
    data_source: Mapped[str] = mapped_column(String(50), nullable=False)
