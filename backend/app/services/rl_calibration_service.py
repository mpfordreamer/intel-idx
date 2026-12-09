"""Hybrid Dual-Layer RL Engine: Discounted Hedge + Bayesian Shrinkage + Batch Contrastive Critic + FinMem Rank."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import math
import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from app.models.rl_model import RLCorrectiveLesson, RLPredictionOutcome
from app.repositories.rl_repository import RLRepository
from app.utils.db_session import async_session_factory
from app.utils.logger import get_logger

logger = get_logger("services.rl_calibration")

DEFAULT_PRIOR_WEIGHT = 0.45
MIN_HERMES_WEIGHT = 0.30
MAX_HERMES_WEIGHT = 0.65
BAYESIAN_PRIOR_STRENGTH = 20.0
HEDGE_DISCOUNT_GAMMA = 0.94
HEDGE_LEARNING_RATE = 1.0
HORIZON_DAYS: Dict[str, int] = {"1D": 1, "5D": 5, "20D": 20}

# Case-Aware RL Judge policies: fee hurdle (roundtrip BEI ~0.40%), drawdown penalty threshold, & neutral deadband
RL_OUTCOME_CASE_POLICIES: Dict[Tuple[str, str], Dict[str, float]] = {
    ("MACRO_ADVISOR", "*"): {"fee_hurdle": 0.0, "dd_threshold": 0.030, "dd_weight": 0.50, "neutral_band": 0.002},
    ("GOLD_ANALYSIS", "*"): {"fee_hurdle": 0.002, "dd_threshold": 0.025, "dd_weight": 0.65, "neutral_band": 0.0025},
    ("IDX_STOCK_PICKS", "DAILY_TRADE"): {"fee_hurdle": 0.004, "dd_threshold": 0.025, "dd_weight": 0.85, "neutral_band": 0.004},
    ("IDX_STOCK_PICKS", "SWING_TRADE"): {"fee_hurdle": 0.004, "dd_threshold": 0.040, "dd_weight": 0.60, "neutral_band": 0.005},
    ("IDX_STOCK_PICKS", "INVESTING"): {"fee_hurdle": 0.004, "dd_threshold": 0.080, "dd_weight": 0.35, "neutral_band": 0.010},
    ("COMMODITY_RADAR", "*"): {"fee_hurdle": 0.004, "dd_threshold": 0.045, "dd_weight": 0.55, "neutral_band": 0.005},
    ("DAILY_TRADE", "*"): {"fee_hurdle": 0.004, "dd_threshold": 0.025, "dd_weight": 0.85, "neutral_band": 0.004},
}


def resolve_rl_case_policy(scope: str = "MACRO_ADVISOR", macro_regime: str = "") -> Dict[str, float]:
    """Select outcome-judging policy (fee hurdle, drawdown tolerance, deadband) per RL scope & style."""
    sc = (scope or "MACRO_ADVISOR").upper().strip()
    reg = (macro_regime or "").upper()
    if sc == "DAILY_TRADE":
        return RL_OUTCOME_CASE_POLICIES[("DAILY_TRADE", "*")]
    if sc == "IDX_STOCK_PICKS":
        for style in ("DAILY_TRADE", "SWING_TRADE", "INVESTING"):
            if style in reg:
                return RL_OUTCOME_CASE_POLICIES[("IDX_STOCK_PICKS", style)]
        return RL_OUTCOME_CASE_POLICIES[("IDX_STOCK_PICKS", "SWING_TRADE")]
    return RL_OUTCOME_CASE_POLICIES.get((sc, "*"), RL_OUTCOME_CASE_POLICIES[("MACRO_ADVISOR", "*")])


def _action_direction(action: str, score: float) -> float:
    act = (action or "").upper().strip()
    if act in ("BUY", "ACCUMULATION", "INVEST", "STRONG BUY AKUMULASI", "STRONG_BUY_AKUMULASI"):
        return 1.0
    if act in ("HOLD", "HOLD WATCH", "HOLD_WATCH", "SELL", "BE_CAREFUL", "AVOID"):
        return -1.0
    return 1.0 if score >= 51.0 else -1.0


def compute_non_overlapping_block_key(
    scope: str,
    asset_or_ticker: str,
    horizon: str,
    ts: Optional[datetime] = None,
) -> str:
    """Bucket predictions into non-overlapping calendar windows per horizon to avoid serial correlation."""
    dt = ts or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    h_key = horizon.upper().strip()
    days = HORIZON_DAYS.get(h_key, 5)
    bucket_idx = int(dt.timestamp()) // (days * 86400)
    return f"{scope.upper()}:{asset_or_ticker.upper()}:{h_key}:B{bucket_idx}"


def _clip(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


def compute_proper_outcome_metrics(
    quant_score: float,
    hermes_score: Optional[float],
    applied_weight: float,
    action: str,
    entry_price: float,
    exit_price: float,
    sigma_20d: float,
    max_drawdown_pct: float = 0.0,
    scope: str = "MACRO_ADVISOR",
    macro_regime: str = "",
) -> Dict[str, float]:
    """
    Compute Case-Aware Proper Scoring (Brier Score) and volatility-normalized Risk-Adjusted Reward R_t
    with scope/style-specific fee hurdles, drawdown thresholds, and neutral deadbands.
    """
    if entry_price <= 0 or exit_price <= 0:
        raise ValueError("entry_price and exit_price must be positive")

    policy = resolve_rl_case_policy(scope=scope, macro_regime=macro_regime)
    fee_hurdle = policy["fee_hurdle"]
    dd_threshold = policy["dd_threshold"]
    dd_weight = policy["dd_weight"]
    neutral_band = policy["neutral_band"]

    raw_ret = (exit_price - entry_price) / entry_price
    vol_floor = max(float(sigma_20d or 0.015), 0.004)
    clamped_hermes = (
        _clip(float(hermes_score), max(0.0, quant_score - 15.0), min(100.0, quant_score + 15.0))
        if hermes_score is not None
        else float(quant_score)
    )
    blended_score = (1.0 - applied_weight) * quant_score + applied_weight * clamped_hermes
    baseline_score = (1.0 - DEFAULT_PRIOR_WEIGHT) * quant_score + DEFAULT_PRIOR_WEIGHT * clamped_hermes

    # Neutral deadband & fee-hurdle aware probability outcome
    up_hurdle = max(neutral_band, fee_hurdle)
    if raw_ret > up_hurdle:
        realized_up = 1.0
    elif abs(raw_ret) <= neutral_band:
        realized_up = 0.5
    else:
        realized_up = 0.0

    p_blended = _clip(blended_score / 100.0, 0.05, 0.95)
    p_baseline = _clip(baseline_score / 100.0, 0.05, 0.95)
    brier_blended = (p_blended - realized_up) ** 2
    brier_baseline = (p_baseline - realized_up) ** 2

    tail_dd = abs(min(0.0, float(max_drawdown_pct)))
    dd_penalty = dd_weight * max(0.0, tail_dd - dd_threshold)

    def _score_reward(s_val: float, act_label: str) -> float:
        d = _action_direction(act_label, s_val)
        effective_ret = (raw_ret - fee_hurdle) if d > 0 else raw_ret
        return round(_clip((effective_ret / vol_floor) * d, -2.0, 2.0) - dd_penalty, 4)

    return {
        "realized_return_pct": round(raw_ret * 100.0, 4),
        "reward_blended": _score_reward(blended_score, action),
        "reward_quant": _score_reward(quant_score, "BUY" if quant_score >= 51 else "HOLD"),
        "reward_hermes": _score_reward(clamped_hermes, "BUY" if clamped_hermes >= 51 else "HOLD"),
        "brier_blended": round(brier_blended, 4),
        "brier_baseline": round(brier_baseline, 4),
    }


def compute_discounted_hedge_shrinkage(
    settled_rows: Sequence[Any],
    prior_weight: float = DEFAULT_PRIOR_WEIGHT,
    gamma: float = HEDGE_DISCOUNT_GAMMA,
    eta: float = HEDGE_LEARNING_RATE,
    min_w: float = MIN_HERMES_WEIGHT,
    max_w: float = MAX_HERMES_WEIGHT,
    prior_strength: float = BAYESIAN_PRIOR_STRENGTH,
) -> Dict[str, Any]:
    """
    Compute bounded Hermes ensemble weight using Discounted Hedge multiplicative weights,
    Bayesian Empirical Shrinkage toward prior 0.30, and Sequential Soft Decay Gate.
    """
    independent = []
    for r in settled_rows:
        is_ind = r.get("is_independent_sample", True) if isinstance(r, Mapping) else getattr(r, "is_independent_sample", True)
        status = r.get("status", "SETTLED") if isinstance(r, Mapping) else getattr(r, "status", "SETTLED")
        if is_ind and status == "SETTLED":
            independent.append(r)

    n_eff = len(independent)
    if n_eff == 0:
        return {
            "weight": prior_weight,
            "raw_hedge_p": prior_weight,
            "shrunk_weight": prior_weight,
            "soft_decay_factor": 1.0,
            "n_eff": 0,
            "shadow_delta": 0.0,
            "status": "COLD_START_PRIOR",
        }

    loss_q = 0.0
    loss_h = 0.0
    brier_edges: List[float] = []
    reward_edges: List[float] = []

    for r in independent:
        rq = float((r.get("reward_quant") if isinstance(r, Mapping) else getattr(r, "reward_quant", 0.0)) or 0.0)
        rh = float((r.get("reward_hermes") if isinstance(r, Mapping) else getattr(r, "reward_hermes", 0.0)) or rq)
        rb = float((r.get("reward_blended") if isinstance(r, Mapping) else getattr(r, "reward_blended", 0.0)) or 0.0)
        bb = float((r.get("brier_blended") if isinstance(r, Mapping) else getattr(r, "brier_blended", 0.25)) or 0.25)
        b0 = float((r.get("brier_baseline") if isinstance(r, Mapping) else getattr(r, "brier_baseline", bb)) or bb)

        # Convert bounded reward [-2.5..+2.0] into nonnegative Hedge loss [0..4.5]
        lq_t = max(0.0, 2.0 - rq)
        lh_t = max(0.0, 2.0 - rh)
        loss_q = gamma * loss_q + lq_t
        loss_h = gamma * loss_h + lh_t

        brier_edges.append(b0 - bb)  # positive => calibrated beats baseline
        reward_edges.append(rb - rq)

    # Numerically stable softmax ratio over discounted loss difference
    diff = _clip(-eta * (loss_h - loss_q), -8.0, 8.0)
    raw_hedge_p = 1.0 / (1.0 + math.exp(-diff))

    shrunk = (n_eff * raw_hedge_p + prior_strength * prior_weight) / (n_eff + prior_strength)

    # Sequential Soft Decay Gate: smoothly shrink deviation toward prior if recent Brier calibration lags baseline
    recent_brier_edge = sum(brier_edges[-min(20, n_eff) :]) / float(min(20, n_eff))
    soft_decay = 1.0
    gate_status = "ACTIVE_CALIBRATED"
    if recent_brier_edge < -0.015:
        soft_decay = _clip(1.0 + (recent_brier_edge * 20.0), 0.0, 1.0)
        gate_status = "SOFT_DECAY_DAMPENED"

    decayed = prior_weight + soft_decay * (shrunk - prior_weight)
    final_w = round(_clip(decayed, min_w, max_w), 4)

    return {
        "weight": final_w,
        "raw_hedge_p": round(raw_hedge_p, 4),
        "shrunk_weight": round(shrunk, 4),
        "soft_decay_factor": round(soft_decay, 4),
        "n_eff": n_eff,
        "shadow_delta": round(recent_brier_edge, 4),
        "status": gate_status,
    }


def rank_lessons_finmem(
    lessons: Sequence[Any],
    asset_or_ticker: Optional[str] = None,
    macro_regime: Optional[str] = None,
    now_dt: Optional[datetime] = None,
    top_k: int = 5,
    ttl_days: int = 90,
) -> List[Dict[str, Any]]:
    """FinMem multi-factor ranker combining Recency decay, Context match, and Utility score."""
    cur = now_dt or datetime.now(timezone.utc)
    if cur.tzinfo is None:
        cur = cur.replace(tzinfo=timezone.utc)
    target_asset = (asset_or_ticker or "").upper().strip()
    target_regime = (macro_regime or "").upper().strip()

    scored: List[Tuple[float, Dict[str, Any]]] = []
    for item in lessons:
        d = item.to_dict() if hasattr(item, "to_dict") else dict(item)
        if str(d.get("status", "ACTIVE")).upper() == "RETIRED":
            continue
        raw_ts = d.get("last_validated_at") or d.get("created_at")
        if isinstance(raw_ts, str):
            try:
                val_dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            except ValueError:
                val_dt = cur
        elif isinstance(raw_ts, datetime):
            val_dt = raw_ts
        else:
            val_dt = cur
        if val_dt.tzinfo is None:
            val_dt = val_dt.replace(tzinfo=timezone.utc)

        age_days = max(0.0, (cur - val_dt).total_seconds() / 86400.0)
        if age_days > ttl_days:
            continue

        recency = math.exp(-age_days / 30.0)
        l_asset = str(d.get("asset_or_ticker") or "").upper().strip()
        l_regime = str(d.get("macro_regime") or "ALL").upper().strip()
        asset_bonus = 0.50 if (target_asset and l_asset == target_asset) else (0.15 if l_asset == "ALL" else 0.0)
        regime_bonus = 0.35 if (target_regime and l_regime == target_regime) else (0.10 if l_regime == "ALL" else 0.0)
        utility = _clip(float(d.get("utility_score") or 0.0), -0.5, 1.0)
        finmem_score = round(recency + asset_bonus + regime_bonus + utility, 4)
        d["finmem_score"] = finmem_score
        scored.append((finmem_score, d))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [pair[1] for pair in scored[:top_k]]


def _spearman_rank_ic(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Compute Spearman Rank Information Coefficient without external SciPy overhead."""
    n = len(xs)
    if n < 3 or len(ys) != n:
        return 0.0

    def _ranks(vals: Sequence[float]) -> List[float]:
        indexed = sorted(enumerate(vals), key=lambda p: p[1])
        ranks = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
                j += 1
            avg_rank = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                ranks[indexed[k][0]] = avg_rank
            i = j + 1
        return ranks

    rx = _ranks(xs)
    ry = _ranks(ys)
    mx = sum(rx) / n
    my = sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den_x = math.sqrt(sum((a - mx) ** 2 for a in rx))
    den_y = math.sqrt(sum((b - my) ** 2 for b in ry))
    if den_x == 0.0 or den_y == 0.0:
        return 0.0
    return round(num / (den_x * den_y), 4)


def evaluate_rl_metrics(
    settled_rows: Sequence[Any],
    lesson_counts: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """
    Compute 3-layer RL evaluation dashboard metrics:
    1. Score Calibration: Brier Score & Spearman Rank IC
    2. Risk Performance: Mean Risk-Adj Return (R_t/sigma_t), Sortino Ratio, Max Drawdown
    3. LLM Memory Effect: Rule Lift (Delta R with vs without active lessons) & Shadow A/B
    """
    rows = [
        r for r in settled_rows
        if (r.get("status") if isinstance(r, Mapping) else getattr(r, "status", "")) == "SETTLED"
    ]
    if not rows:
        return {
            "sample_count": 0,
            "score_calibration": {"brier_score": None, "brier_baseline": None, "rank_ic": 0.0},
            "risk_performance": {"mean_risk_adj_return": 0.0, "sortino_ratio": 0.0, "max_drawdown_pct": 0.0},
            "llm_memory_effect": {"rule_lift_delta_r": 0.0, "shadow_ab_reward_diff": 0.0, "lesson_counts": lesson_counts or {}},
        }

    scores: List[float] = []
    returns: List[float] = []
    briers: List[float] = []
    briers_base: List[float] = []
    rewards_b: List[float] = []
    rewards_q: List[float] = []
    dds: List[float] = []
    with_rule_r: List[float] = []
    without_rule_r: List[float] = []

    for r in rows:
        sc = float((r.get("blended_score") if isinstance(r, Mapping) else getattr(r, "blended_score", 50.0)) or 50.0)
        ret = float((r.get("realized_return_pct") if isinstance(r, Mapping) else getattr(r, "realized_return_pct", 0.0)) or 0.0)
        bb = float((r.get("brier_blended") if isinstance(r, Mapping) else getattr(r, "brier_blended", 0.25)) or 0.25)
        b0 = float((r.get("brier_baseline") if isinstance(r, Mapping) else getattr(r, "brier_baseline", bb)) or bb)
        rb = float((r.get("reward_blended") if isinstance(r, Mapping) else getattr(r, "reward_blended", 0.0)) or 0.0)
        rq = float((r.get("reward_quant") if isinstance(r, Mapping) else getattr(r, "reward_quant", 0.0)) or 0.0)
        dd = float((r.get("max_drawdown_pct") if isinstance(r, Mapping) else getattr(r, "max_drawdown_pct", 0.0)) or 0.0)
        lids = (r.get("active_lesson_ids") if isinstance(r, Mapping) else getattr(r, "active_lesson_ids", [])) or []

        scores.append(sc)
        returns.append(ret)
        briers.append(bb)
        briers_base.append(b0)
        rewards_b.append(rb)
        rewards_q.append(rq)
        dds.append(dd)
        if lids:
            with_rule_r.append(rb)
        else:
            without_rule_r.append(rb)

    mean_r = sum(rewards_b) / len(rewards_b)
    downside = [min(0.0, x) ** 2 for x in rewards_b]
    downside_dev = math.sqrt(sum(downside) / len(downside)) if downside else 0.0
    sortino = round(mean_r / downside_dev, 4) if downside_dev > 1e-6 else round(mean_r, 4)

    # Cumulative drawdown on sequential reward returns (%)
    peak = 1.0
    eq = 1.0
    max_dd = 0.0
    for r_pct, single_dd in zip(returns, dds):
        eq *= max(0.1, 1.0 + (r_pct / 100.0))
        peak = max(peak, eq)
        cur_dd = (eq - peak) / peak
        max_dd = min(max_dd, cur_dd, -abs(single_dd))

    avg_with = (sum(with_rule_r) / len(with_rule_r)) if with_rule_r else mean_r
    avg_without = (sum(without_rule_r) / len(without_rule_r)) if without_rule_r else mean_r
    rule_lift = round(avg_with - avg_without, 4) if (with_rule_r and without_rule_r) else 0.0

    # Shadow A/B: mean calibrated reward vs pure baseline reward weighted at 0.30 proxy
    shadow_diff = round(mean_r - (sum(rewards_q) / len(rewards_q)), 4)

    return {
        "sample_count": len(rows),
        "score_calibration": {
            "brier_score": round(sum(briers) / len(briers), 4),
            "brier_baseline": round(sum(briers_base) / len(briers_base), 4),
            "rank_ic": _spearman_rank_ic(scores, returns),
        },
        "risk_performance": {
            "mean_risk_adj_return": round(mean_r, 4),
            "sortino_ratio": sortino,
            "max_drawdown_pct": round(max_dd * 100.0, 2),
        },
        "llm_memory_effect": {
            "rule_lift_delta_r": rule_lift,
            "shadow_ab_reward_diff": shadow_diff,
            "lesson_trials_with_rules": len(with_rule_r),
            "lesson_counts": lesson_counts or {},
        },
    }


class RLCalibrationService:
    """Async Service Layer orchestrating Bounded RL calibration, settlement, and Batch Contrastive Critic."""

    @classmethod
    async def get_calibration_context(
        cls,
        scope: str,
        asset_or_ticker: str,
        macro_regime: str,
    ) -> Dict[str, Any]:
        """Load calibrated Hedge weight + FinMem ranked active lessons for inference."""
        try:
            async with async_session_factory() as session:
                repo = RLRepository(session)
                settled = await repo.get_independent_settled_outcomes(
                    scope=scope,
                    asset_or_ticker=asset_or_ticker,
                    macro_regime=macro_regime,
                    limit=120,
                )
                if len(settled) < 10:
                    settled = await repo.get_independent_settled_outcomes(
                        scope=scope,
                        asset_or_ticker=asset_or_ticker,
                        limit=120,
                    )
                lessons = await repo.get_active_lessons(scope=scope, asset_or_ticker=asset_or_ticker, limit=25)
            cal = compute_discounted_hedge_shrinkage(settled)
            ranked = rank_lessons_finmem(lessons, asset_or_ticker=asset_or_ticker, macro_regime=macro_regime, top_k=5)
            return {"calibration": cal, "lessons": ranked}
        except Exception as exc:
            logger.debug(f"[RLCalibrationService] DB context fallback to prior 0.30: {exc}")
            return {
                "calibration": compute_discounted_hedge_shrinkage([]),
                "lessons": [],
            }

    @classmethod
    async def record_prediction_tickets(
        cls,
        scope: str,
        asset_or_ticker: str,
        benchmark_symbol: str,
        macro_regime: str,
        action: str,
        quant_score: float,
        hermes_score: Optional[float],
        blended_score: float,
        applied_weight: float,
        entry_price: float,
        sigma_20d: float = 0.015,
        active_lesson_ids: Optional[List[int]] = None,
        catalyst_summary: str = "",
        horizons: Tuple[str, ...] = ("1D", "5D", "20D"),
    ) -> int:
        """Persist time-horizon prediction outcomes into PostgreSQL with non-overlapping sample marking."""
        if entry_price <= 0:
            return 0
        now_dt = datetime.now(timezone.utc)
        created = 0
        try:
            async with async_session_factory() as session:
                async with session.begin():
                    repo = RLRepository(session)
                    for h in horizons:
                        days = HORIZON_DAYS.get(h, 5)
                        bkey = compute_non_overlapping_block_key(scope, asset_or_ticker, h, now_dt)
                        already = await repo.has_block_sample(bkey)
                        row = RLPredictionOutcome(
                            scope=scope,
                            asset_or_ticker=asset_or_ticker,
                            benchmark_symbol=benchmark_symbol,
                            macro_regime=macro_regime,
                            horizon=h,
                            non_overlapping_block_key=bkey,
                            is_independent_sample=not already,
                            action=action,
                            quant_score=float(quant_score),
                            hermes_score=float(hermes_score) if hermes_score is not None else None,
                            blended_score=float(blended_score),
                            applied_weight=float(applied_weight),
                            baseline_weight=DEFAULT_PRIOR_WEIGHT,
                            entry_price=float(entry_price),
                            sigma_20d=max(float(sigma_20d or 0.015), 0.004),
                            due_at=now_dt + timedelta(days=days),
                            status="OPEN",
                            active_lesson_ids=list(active_lesson_ids or []),
                            catalyst_summary=str(catalyst_summary or "")[:400],
                        )
                        await repo.create_outcome(row)
                        created += 1
        except Exception as exc:
            logger.debug(f"[RLCalibrationService] Failed recording tickets: {exc}")
        return created

    @classmethod
    async def evaluate_due_outcomes_and_run_critic(cls, run_llm_critic: bool = True) -> Dict[str, Any]:
        """Background settlement job: settles due predictions vs real prices and runs Batch Contrastive Critic."""
        from app.services.market_data_service import MarketDataService

        now_dt = datetime.now(timezone.utc)
        settled_count = 0
        critic_rules_added = 0
        retired_count = 0

        try:
            async with async_session_factory() as session:
                async with session.begin():
                    repo = RLRepository(session)
                    due_rows = await repo.get_due_open_outcomes(now_dt, limit=80)
                    price_cache: Dict[str, Tuple[float, float]] = {}

                    for row in due_rows:
                        sym = str(row.benchmark_symbol or row.asset_or_ticker).upper().strip()
                        if row.scope in ("IDX_STOCK_PICKS", "DAILY_TRADE", "COMMODITY_RADAR") and sym.isalpha() and len(sym) == 4:
                            sym = f"{sym}.JK"
                        if sym not in price_cache:
                            try:
                                chart = await MarketDataService.get_chart_data(sym, "1M" if row.horizon == "20D" else "1W")
                                pts = chart.get("points") or [] if isinstance(chart, dict) else []
                                cur_px = float(chart.get("current_price") or (pts[-1] if pts else 0.0) or 0.0)
                                low_px = float(chart.get("min_val") or cur_px)
                                max_dd = ((low_px - row.entry_price) / row.entry_price) if row.entry_price > 0 and low_px > 0 else 0.0
                                price_cache[sym] = (cur_px, min(0.0, max_dd))
                            except Exception:
                                price_cache[sym] = (0.0, 0.0)

                        exit_px, max_dd = price_cache[sym]
                        if exit_px <= 0:
                            continue

                        metrics = compute_proper_outcome_metrics(
                            quant_score=row.quant_score,
                            hermes_score=row.hermes_score,
                            applied_weight=row.applied_weight,
                            action=row.action,
                            entry_price=row.entry_price,
                            exit_price=exit_px,
                            sigma_20d=row.sigma_20d,
                            max_drawdown_pct=max_dd,
                            scope=row.scope,
                            macro_regime=row.macro_regime,
                        )
                        row.settled_at = now_dt
                        row.exit_price = exit_px
                        row.max_drawdown_pct = max_dd
                        row.realized_return_pct = metrics["realized_return_pct"]
                        row.reward_blended = metrics["reward_blended"]
                        row.reward_quant = metrics["reward_quant"]
                        row.reward_hermes = metrics["reward_hermes"]
                        row.brier_blended = metrics["brier_blended"]
                        row.brier_baseline = metrics["brier_baseline"]
                        row.status = "SETTLED"
                        settled_count += 1

                        if row.active_lesson_ids:
                            await repo.apply_lesson_feedback(row.active_lesson_ids, metrics["reward_blended"])

                    retired_count = await repo.retire_stale_lessons(ttl_days=90)

                    if run_llm_critic and settled_count > 0:
                        for active_scope in ("MACRO_ADVISOR", "IDX_STOCK_PICKS", "COMMODITY_RADAR", "GOLD_ANALYSIS"):
                            recent_settled = await repo.get_recent_settled_for_critic(active_scope, limit=30)
                            critic_rules_added += await cls._run_batch_contrastive_critic(
                                repo, recent_settled, scope=active_scope
                            )

            return {
                "status": "ok",
                "settled_count": settled_count,
                "critic_rules_added": critic_rules_added,
                "retired_count": retired_count,
            }
        except Exception as exc:
            logger.warning(f"[RLCalibrationService] Settlement run error: {exc}")
            return {"status": "error", "error": str(exc)}

    @classmethod
    async def _run_batch_contrastive_critic(
        cls,
        repo: RLRepository,
        settled_rows: Sequence[RLPredictionOutcome],
        scope: str = "MACRO_ADVISOR",
    ) -> int:
        """Training-Free GRPO style Batch Contrastive Critic comparing Top Winners vs Worst Losers."""
        winners = [r for r in settled_rows if (r.reward_blended or 0.0) >= 0.40]
        losers = [r for r in settled_rows if (r.reward_blended or 0.0) <= -0.40]
        if len(winners) < 2 or len(losers) < 2:
            return 0

        winners_sorted = sorted(winners, key=lambda x: float(x.reward_blended or 0.0), reverse=True)[:3]
        losers_sorted = sorted(losers, key=lambda x: float(x.reward_blended or 0.0))[:3]

        w_desc = [
            f"[WIN id={w.id}] {w.asset_or_ticker} ({w.macro_regime}, {w.horizon}) action={w.action} q={w.quant_score:.0f} h={w.hermes_score or 0:.0f} ret={w.realized_return_pct:+.2f}% | {w.catalyst_summary[:110]}"
            for w in winners_sorted
        ]
        l_desc = [
            f"[LOSS id={l.id}] {l.asset_or_ticker} ({l.macro_regime}, {l.horizon}) action={l.action} q={l.quant_score:.0f} h={l.hermes_score or 0:.0f} ret={l.realized_return_pct:+.2f}% | {l.catalyst_summary[:110]}"
            for l in losers_sorted
        ]

        prompt = (
            f"Bandingkan batch prediksi pasar scope {scope} yang SUKSES vs GAGAL berikut (Training-Free GRPO Batch Contrastive Critic).\n"
            "WINNERS:\n" + "\n".join(w_desc) + "\n\nLOSERS:\n" + "\n".join(l_desc) + "\n\n"
            "Ekstrak MAKSIMAL 2 aturan pemisah konkret (1 kalimat bahasa Indonesia bersih tanpa underscore '_') "
            "tentang kondisi apa yang membedakan WINNER vs LOSER. "
            'Kembalikan STRICT JSON array: [{"asset":"ALL|TICKER","regime":"...","pattern":"...","rule":"...","contrast":"..."}]'
        )
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            from app.services.llm_factory import LLMFactory

            raw = await LLMFactory.invoke_resilient(
                [
                    SystemMessage(content="Quantitative Risk Auditor. Output ONLY valid JSON array without underscores."),
                    HumanMessage(content=prompt),
                ],
                temperature=0.1,
                max_tokens=500,
                purpose="terminal",
            )
            cleaned = re.sub(r"```(?:json)?|```", "", str(raw or "")).strip()
            start = cleaned.find("[")
            end = cleaned.rfind("]")
            if start == -1 or end <= start:
                return 0
            items = json.loads(cleaned[start : end + 1])
            if not isinstance(items, list):
                return 0
            evidence_ids = [w.id for w in winners_sorted] + [l.id for l in losers_sorted]
            added = 0
            for it in items[:2]:
                if not isinstance(it, dict) or not it.get("rule"):
                    continue
                rule_clean = str(it["rule"]).replace("_", " ").strip()
                await repo.upsert_lesson(
                    scope=scope,
                    asset_or_ticker=str(it.get("asset") or "ALL").upper()[:32],
                    macro_regime=str(it.get("regime") or "ALL").upper()[:64],
                    trap_pattern=str(it.get("pattern") or "CONTRASTIVE_RULE").upper()[:64],
                    distilled_rule=rule_clean,
                    contrastive_summary=str(it.get("contrast") or "").replace("_", " ").strip()[:300],
                    evidence_ids=evidence_ids,
                )
                added += 1
            return added
        except Exception as exc:
            logger.debug(f"[RLCalibrationService] Contrastive critic skipped: {exc}")
            return 0

    @classmethod
    async def get_metrics_dashboard(cls, scope: str = "MACRO_ADVISOR") -> Dict[str, Any]:
        """Return RL evaluation metrics and calibration status for /api/v1/macro/advisor/rl-metrics."""
        try:
            async with async_session_factory() as session:
                repo = RLRepository(session)
                settled = await repo.get_independent_settled_outcomes(scope=scope, limit=200)
                counts = await repo.count_lesson_statuses(scope=scope)
            metrics = evaluate_rl_metrics(settled, lesson_counts=counts)
            cal = compute_discounted_hedge_shrinkage(settled)
            metrics["calibration_state"] = cal
            metrics["status"] = "success"
            return metrics
        except Exception as exc:
            logger.debug(f"[RLCalibrationService] Metrics read fallback: {exc}")
            return {
                "status": "success",
                **evaluate_rl_metrics([], lesson_counts={}),
                "calibration_state": compute_discounted_hedge_shrinkage([]),
            }
