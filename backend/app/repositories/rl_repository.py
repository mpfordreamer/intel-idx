"""Async PostgreSQL repository for RL prediction outcomes and 3-layer governed corrective lessons."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rl_model import RLCorrectiveLesson, RLPredictionOutcome


class RLRepository:
    """Encapsulates asyncpg queries for RL outcome tracking, calibration, and lesson lifecycle."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def has_block_sample(self, block_key: str) -> bool:
        stmt = select(RLPredictionOutcome.id).where(
            RLPredictionOutcome.non_overlapping_block_key == block_key,
            RLPredictionOutcome.is_independent_sample.is_(True),
        ).limit(1)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none() is not None

    async def create_outcome(self, row: RLPredictionOutcome) -> RLPredictionOutcome:
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_due_open_outcomes(self, now_dt: datetime, limit: int = 120) -> List[RLPredictionOutcome]:
        stmt = (
            select(RLPredictionOutcome)
            .where(RLPredictionOutcome.status == "OPEN", RLPredictionOutcome.due_at <= now_dt)
            .order_by(RLPredictionOutcome.due_at.asc())
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_independent_settled_outcomes(
        self,
        scope: str,
        asset_or_ticker: Optional[str] = None,
        macro_regime: Optional[str] = None,
        horizon: Optional[str] = None,
        limit: int = 160,
    ) -> List[RLPredictionOutcome]:
        stmt = select(RLPredictionOutcome).where(
            RLPredictionOutcome.scope == scope,
            RLPredictionOutcome.status == "SETTLED",
            RLPredictionOutcome.is_independent_sample.is_(True),
        )
        if asset_or_ticker:
            stmt = stmt.where(RLPredictionOutcome.asset_or_ticker == asset_or_ticker)
        if macro_regime:
            stmt = stmt.where(RLPredictionOutcome.macro_regime == macro_regime)
        if horizon:
            stmt = stmt.where(RLPredictionOutcome.horizon == horizon)
        stmt = stmt.order_by(RLPredictionOutcome.settled_at.desc()).limit(limit)
        res = await self.session.execute(stmt)
        rows = list(res.scalars().all())
        rows.reverse()
        return rows

    async def get_recent_settled_for_critic(self, scope: str, limit: int = 40) -> List[RLPredictionOutcome]:
        stmt = (
            select(RLPredictionOutcome)
            .where(RLPredictionOutcome.scope == scope, RLPredictionOutcome.status == "SETTLED")
            .order_by(RLPredictionOutcome.settled_at.desc())
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_active_lessons(
        self,
        scope: str,
        asset_or_ticker: Optional[str] = None,
        limit: int = 30,
    ) -> List[RLCorrectiveLesson]:
        stmt = select(RLCorrectiveLesson).where(
            RLCorrectiveLesson.scope == scope,
            RLCorrectiveLesson.status.in_(("ACTIVE", "PROBATION")),
        )
        if asset_or_ticker:
            stmt = stmt.where(RLCorrectiveLesson.asset_or_ticker.in_((asset_or_ticker, "ALL")))
        stmt = stmt.order_by(RLCorrectiveLesson.last_validated_at.desc()).limit(limit)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def upsert_lesson(
        self,
        scope: str,
        asset_or_ticker: str,
        macro_regime: str,
        trap_pattern: str,
        distilled_rule: str,
        contrastive_summary: str,
        evidence_ids: Sequence[int],
    ) -> RLCorrectiveLesson:
        clean_rule = distilled_rule.strip()
        stmt = select(RLCorrectiveLesson).where(
            RLCorrectiveLesson.scope == scope,
            RLCorrectiveLesson.asset_or_ticker == asset_or_ticker,
            RLCorrectiveLesson.distilled_rule == clean_rule,
        ).limit(1)
        res = await self.session.execute(stmt)
        existing = res.scalar_one_or_none()
        now_dt = datetime.now(timezone.utc)
        if existing:
            merged_ids = list(dict.fromkeys([*(existing.evidence_outcome_ids or []), *evidence_ids]))[-30:]
            existing.evidence_outcome_ids = merged_ids
            existing.contrastive_summary = contrastive_summary or existing.contrastive_summary
            existing.last_validated_at = now_dt
            if existing.status == "RETIRED":
                existing.status = "PROBATION"
            return existing

        lesson = RLCorrectiveLesson(
            scope=scope,
            asset_or_ticker=asset_or_ticker,
            macro_regime=macro_regime,
            trap_pattern=trap_pattern,
            distilled_rule=clean_rule,
            contrastive_summary=contrastive_summary,
            evidence_outcome_ids=list(evidence_ids)[-30:],
            utility_score=0.15,
            status="ACTIVE",
            last_validated_at=now_dt,
        )
        self.session.add(lesson)
        await self.session.flush()
        return lesson

    async def apply_lesson_feedback(self, lesson_ids: Sequence[int], reward_score: float) -> None:
        if not lesson_ids:
            return
        stmt = select(RLCorrectiveLesson).where(RLCorrectiveLesson.id.in_(list(lesson_ids)))
        res = await self.session.execute(stmt)
        now_dt = datetime.now(timezone.utc)
        for lesson in res.scalars().all():
            if reward_score >= 0.0:
                lesson.hit_count += 1
                lesson.utility_score = round(0.85 * float(lesson.utility_score) + 0.15 * min(reward_score, 1.5), 4)
            else:
                lesson.miss_count += 1
                lesson.utility_score = round(0.85 * float(lesson.utility_score) + 0.15 * max(reward_score, -1.5), 4)
            lesson.last_validated_at = now_dt
            total_trials = lesson.hit_count + lesson.miss_count
            if total_trials >= 5 and lesson.utility_score < -0.10:
                lesson.status = "RETIRED"
            elif total_trials >= 3 and lesson.utility_score < 0.0:
                lesson.status = "PROBATION"
            elif lesson.utility_score >= 0.05:
                lesson.status = "ACTIVE"

    async def retire_stale_lessons(self, ttl_days: int = 90) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=ttl_days)
        stmt = (
            update(RLCorrectiveLesson)
            .where(
                RLCorrectiveLesson.status != "RETIRED",
                RLCorrectiveLesson.last_validated_at < cutoff,
            )
            .values(status="RETIRED")
        )
        res = await self.session.execute(stmt)
        return int(res.rowcount or 0)

    async def count_lesson_statuses(self, scope: Optional[str] = None) -> Dict[str, int]:
        stmt = select(RLCorrectiveLesson.status)
        if scope:
            stmt = stmt.where(RLCorrectiveLesson.scope == scope)
        res = await self.session.execute(stmt)
        counts = {"ACTIVE": 0, "PROBATION": 0, "RETIRED": 0}
        for st in res.scalars().all():
            counts[st] = counts.get(st, 0) + 1
        return counts
