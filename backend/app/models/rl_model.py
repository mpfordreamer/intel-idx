"""SQLAlchemy models for Dual-Layer Reinforcement Learning outcome settlement and FinMem insight governance."""

from datetime import datetime
from typing import Any, List, Optional
from sqlalchemy import Boolean, DateTime, Float, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, utc_now


class RLPredictionOutcome(Base):
    """Stores time-horizon predictions settled against real market prices for Discounted Hedge & evaluation."""

    __tablename__ = "rl_prediction_outcomes"
    __table_args__ = (
        Index("ix_rl_outcomes_scope_ctx", "scope", "asset_or_ticker", "macro_regime"),
        Index("ix_rl_outcomes_status_due", "status", "due_at"),
        Index("ix_rl_outcomes_block_key", "non_overlapping_block_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    scope: Mapped[str] = mapped_column(String(32), default="MACRO_ADVISOR", nullable=False)
    asset_or_ticker: Mapped[str] = mapped_column(String(32), nullable=False)
    benchmark_symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    macro_regime: Mapped[str] = mapped_column(String(64), default="SELECTIVE ALLOCATION", nullable=False)
    horizon: Mapped[str] = mapped_column(String(8), nullable=False)  # 1D, 5D, 20D
    non_overlapping_block_key: Mapped[str] = mapped_column(String(120), nullable=False)
    is_independent_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    action: Mapped[str] = mapped_column(String(24), nullable=False)
    quant_score: Mapped[float] = mapped_column(Float, nullable=False)
    hermes_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    blended_score: Mapped[float] = mapped_column(Float, nullable=False)
    applied_weight: Mapped[float] = mapped_column(Float, default=0.30, nullable=False)
    baseline_weight: Mapped[float] = mapped_column(Float, default=0.30, nullable=False)

    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    sigma_20d: Mapped[float] = mapped_column(Float, default=0.015, nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False)  # OPEN | SETTLED | SKIPPED

    settled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    exit_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_drawdown_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    realized_return_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    reward_blended: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    reward_quant: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    reward_hermes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    brier_blended: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    brier_baseline: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    active_lesson_ids: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    catalyst_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)


class RLCorrectiveLesson(Base):
    """Stores 3-layer governed corrective insights distilled by Batch Contrastive Critic."""

    __tablename__ = "rl_corrective_lessons"
    __table_args__ = (
        Index("ix_rl_lessons_scope_status", "scope", "status"),
        Index("ix_rl_lessons_asset_regime", "asset_or_ticker", "macro_regime"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    scope: Mapped[str] = mapped_column(String(32), default="MACRO_ADVISOR", nullable=False)
    asset_or_ticker: Mapped[str] = mapped_column(String(32), nullable=False)
    macro_regime: Mapped[str] = mapped_column(String(64), default="ALL", nullable=False)
    trap_pattern: Mapped[str] = mapped_column(String(64), default="CONTRASTIVE_RULE", nullable=False)
    distilled_rule: Mapped[str] = mapped_column(Text, nullable=False)
    contrastive_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evidence_outcome_ids: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    hit_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    miss_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    utility_score: Mapped[float] = mapped_column(Float, default=0.15, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)  # ACTIVE | PROBATION | RETIRED
    last_validated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "scope": self.scope,
            "asset_or_ticker": self.asset_or_ticker,
            "macro_regime": self.macro_regime,
            "trap_pattern": self.trap_pattern,
            "distilled_rule": self.distilled_rule,
            "contrastive_summary": self.contrastive_summary,
            "evidence_outcome_ids": list(self.evidence_outcome_ids or []),
            "hit_count": self.hit_count,
            "miss_count": self.miss_count,
            "utility_score": round(float(self.utility_score or 0.0), 4),
            "status": self.status,
            "last_validated_at": self.last_validated_at.isoformat() if self.last_validated_at else None,
        }
