"""SQLAlchemy models for IDX Broker Summary snapshots and user-saved broker analyses."""

from typing import Any, Dict, Optional
from sqlalchemy import Float, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class IDXBrokerSnapshot(Base):
    """Stores authentic daily IDX broker/stock transaction rows scraped, imported, or fetched via provider."""

    __tablename__ = "idx_broker_snapshots"
    __table_args__ = (
        Index("ix_idx_broker_date_broker", "trade_date", "broker_code"),
        Index("ix_idx_broker_date_symbol", "trade_date", "symbol"),
        Index("ix_idx_broker_lookup", "trade_date", "symbol", "broker_code", "board", "investor_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    trade_date: Mapped[str] = mapped_column(String(16), nullable=False)  # YYYY-MM-DD
    broker_code: Mapped[str] = mapped_column(String(16), nullable=False)
    broker_name: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    broker_group: Mapped[str] = mapped_column(String(16), default="LOCAL", nullable=False)  # LOCAL | FOREIGN | BUMN
    symbol: Mapped[str] = mapped_column(String(16), default="__MARKET__", nullable=False)
    board: Mapped[str] = mapped_column(String(8), default="RG", nullable=False)  # RG | NG | TN | ALL
    investor_type: Mapped[str] = mapped_column(String(16), default="ALL", nullable=False)  # ALL | FOREIGN | DOMESTIC

    buy_val: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    buy_lot: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    buy_freq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    buy_avg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    sell_val: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sell_lot: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sell_freq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sell_avg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    net_val: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    net_lot: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    source: Mapped[str] = mapped_column(String(48), default="idx_official_public", nullable=False)


class IDXSavedBrokerAnalysis(Base):
    """Stores user-bookmarked / saved Broker Summary analyses for instant historical reload."""

    __tablename__ = "idx_saved_broker_analyses"
    __table_args__ = (
        Index("ix_idx_saved_broker_date", "trade_date", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    trade_date: Mapped[str] = mapped_column(String(16), nullable=False)
    broker_code: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    symbol: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    view_mode: Mapped[str] = mapped_column(String(24), default="transaction", nullable=False)
    filters_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    snapshot_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    def to_summary_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "trade_date": self.trade_date,
            "broker_code": self.broker_code,
            "symbol": self.symbol,
            "view_mode": self.view_mode,
            "filters": self.filters_json or {},
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
