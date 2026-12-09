"""SQLAlchemy model for persistent Sticky INVESTING picks (`sticky_investing_picks`)."""

from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy import JSON, DateTime, Float, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class StickyInvestingPick(Base):
    """Retains validated long-term INVESTING stock picks across refreshes until thesis/technical invalidation."""

    __tablename__ = "sticky_investing_picks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(16), unique=True, index=True, nullable=False)
    payload_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    fundamental_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    quant_score: Mapped[float] = mapped_column(Float, default=65.0, nullable=False)
    hermes_score: Mapped[float] = mapped_column(Float, default=68.0, nullable=False)
    applied_weight: Mapped[float] = mapped_column(Float, default=0.30, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", index=True, nullable=False)
    invalidation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_validated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    retired_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"<StickyInvestingPick(ticker={self.ticker}, status={self.status})>"
