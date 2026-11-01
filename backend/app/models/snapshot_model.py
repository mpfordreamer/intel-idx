from datetime import datetime
from typing import Any
import uuid
from sqlalchemy import DateTime, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class MarketIntelligenceSnapshot(Base):
    """
    Stores structured historical intelligence snapshots for all 5 domains:
    IDX, US (S&P 500/Wall Street), Macro (Commodities), BTC (Crypto), and XAU (Gold).
    Provides ACID audit trail for Next.js Connect Dashboard and historical performance queries.
    """
    __tablename__ = "market_intelligence_snapshots"
    __table_args__ = (
        Index("ix_snapshots_category_created_at", "category", "created_at"),
        Index("ix_snapshots_recommendation", "headline_recommendation"),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        doc="Canonical UUID string identifier",
    )
    category: Mapped[str] = mapped_column(
        String(20),
        index=True,
        nullable=False,
        doc="Domain category: idx, us, macro, btc, or xau",
    )
    headline_recommendation: Mapped[str] = mapped_column(
        String(50),
        index=True,
        nullable=False,
        doc="Institutional stance: STRONG BUY AKUMULASI, BUY, HOLD WATCH, or AVOID",
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    news_analysis: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        doc="Full un-truncated Markdown analysis with official copyright footer",
    )
    key_metrics: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        doc="Quantitative indicators (spot price, 24h change, P/E, TIPS real yield, etc.)",
    )
    platforms_delivered: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        doc="Record of dispatched platforms: whatsapp, telegram, discord, website",
    )
    author: Mapped[str] = mapped_column(
        String(100),
        default="Ternak Automation Autonomous Agent",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        index=True,
        nullable=False,
    )

