"""Technical indicator engine: Wilder RSI(14), AlgoBuddy Moving Average Reversals, and MindRisk SMC S&R."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Literal, Optional, Sequence

MAType = Literal["EMA", "SMA", "HMA", "WMA", "VWMA"]
DecisionAction = Literal["BUY", "ACCUMULATION", "WAIT_AND_SEE", "BE_CAREFUL", "SELL"]


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        out = float(val)
        return out if math.isfinite(out) else default
    except (TypeError, ValueError):
        return default


def _compute_wma(values: Sequence[float], length: int) -> List[Optional[float]]:
    n = len(values)
    out: List[Optional[float]] = [None] * n
    if length <= 0 or n < length:
        return out
    denom = length * (length + 1) / 2.0
    for i in range(length - 1, n):
        weighted = sum(values[i - length + 1 + j] * (j + 1) for j in range(length))
        out[i] = weighted / denom
    return out


def _compute_sma(values: Sequence[Optional[float]], length: int) -> List[Optional[float]]:
    n = len(values)
    out: List[Optional[float]] = [None] * n
    if length <= 0 or n == 0:
        return out
    for i in range(n):
        start = max(0, i - length + 1)
        window = [v for v in values[start : i + 1] if v is not None]
        if len(window) >= min(length, i + 1) and len(window) == length:
            out[i] = sum(window) / float(length)
    return out


def _compute_ema(values: Sequence[float], length: int) -> List[Optional[float]]:
    n = len(values)
    out: List[Optional[float]] = [None] * n
    if length <= 0 or n == 0:
        return out
    alpha = 2.0 / (length + 1.0)
    seed_len = min(length, n)
    if n < length:
        prev = values[0]
        out[0] = prev
        for i in range(1, n):
            prev = (values[i] * alpha) + (prev * (1.0 - alpha))
            out[i] = prev
        return out
    sma_seed = sum(values[:seed_len]) / float(seed_len)
    out[seed_len - 1] = sma_seed
    prev = sma_seed
    for i in range(seed_len, n):
        prev = (values[i] * alpha) + (prev * (1.0 - alpha))
        out[i] = prev
    return out


def _compute_hma(values: Sequence[float], length: int) -> List[Optional[float]]:
    n = len(values)
    if length <= 1 or n < length:
        return _compute_ema(values, length)
    half = max(1, length // 2)
    sqrt_len = max(1, int(round(math.sqrt(length))))
    wma_half = _compute_wma(values, half)
    wma_full = _compute_wma(values, length)
    diff: List[float] = []
    valid_indices: List[int] = []
    for i in range(n):
        if wma_half[i] is not None and wma_full[i] is not None:
            diff.append(2.0 * float(wma_half[i]) - float(wma_full[i]))
            valid_indices.append(i)
    hma_raw = _compute_wma(diff, sqrt_len)
    out: List[Optional[float]] = [None] * n
    for pos, idx in enumerate(valid_indices):
        out[idx] = hma_raw[pos]
    return out


def _compute_vwma(closes: Sequence[float], volumes: Sequence[float], length: int) -> List[Optional[float]]:
    n = len(closes)
    out: List[Optional[float]] = [None] * n
    if length <= 0 or n < length:
        return out
    for i in range(length - 1, n):
        pv = 0.0
        vol_sum = 0.0
        for j in range(i - length + 1, i + 1):
            v = volumes[j] if j < len(volumes) and volumes[j] > 0 else 1.0
            pv += closes[j] * v
            vol_sum += v
        if vol_sum > 0:
            out[i] = pv / vol_sum
    return out


def _compute_atr(candles: Sequence[Dict[str, Any]], period: int = 14) -> List[float]:
    n = len(candles)
    if n == 0:
        return []
    trs: List[float] = []
    for i, bar in enumerate(candles):
        h = _safe_float(bar.get("high"), _safe_float(bar.get("close")))
        l = _safe_float(bar.get("low"), _safe_float(bar.get("close")))
        prev_c = _safe_float(candles[i - 1].get("close"), h) if i > 0 else _safe_float(bar.get("open"), h)
        tr = max(h - l, abs(h - prev_c), abs(l - prev_c))
        trs.append(max(tr, 0.0))

    atr: List[float] = [0.0] * n
    seed_n = min(period, n)
    first_atr = sum(trs[:seed_n]) / float(seed_n)
    for i in range(seed_n):
        atr[i] = first_atr
    prev = first_atr
    for i in range(seed_n, n):
        prev = ((prev * (period - 1)) + trs[i]) / float(period)
        atr[i] = prev
    return atr


class TechnicalIndicatorService:
    """Deterministic OHLCV technical engine shared by charts and Hermes decision models."""

    @staticmethod
    def compute_rsi(closes: Sequence[float], period: int = 14) -> List[Optional[float]]:
        """Compute Wilder's Relative Strength Index (RSI)."""
        n = len(closes)
        out: List[Optional[float]] = [None] * n
        if n <= period:
            if n >= 3:
                gains = [max(closes[i] - closes[i - 1], 0.0) for i in range(1, n)]
                losses = [max(closes[i - 1] - closes[i], 0.0) for i in range(1, n)]
                avg_g = sum(gains) / len(gains)
                avg_l = sum(losses) / len(losses)
                out[-1] = 100.0 if avg_l == 0 else round(100.0 - (100.0 / (1.0 + avg_g / avg_l)), 2)
            return out

        gains: List[float] = []
        losses: List[float] = []
        for i in range(1, period + 1):
            delta = closes[i] - closes[i - 1]
            gains.append(max(delta, 0.0))
            losses.append(max(-delta, 0.0))

        avg_gain = sum(gains) / float(period)
        avg_loss = sum(losses) / float(period)
        out[period] = 100.0 if avg_loss == 0 else round(100.0 - (100.0 / (1.0 + avg_gain / avg_loss)), 2)

        for i in range(period + 1, n):
            delta = closes[i] - closes[i - 1]
            g = max(delta, 0.0)
            l = max(-delta, 0.0)
            avg_gain = ((avg_gain * (period - 1)) + g) / float(period)
            avg_loss = ((avg_loss * (period - 1)) + l) / float(period)
            out[i] = 100.0 if avg_loss == 0 else round(100.0 - (100.0 / (1.0 + avg_gain / avg_loss)), 2)
        return out

    @staticmethod
    def compute_moving_average_reversals(
        candles: Sequence[Dict[str, Any]],
        ma_type: MAType = "EMA",
        ma_length: int = 21,
        ext_ma_length: int = 10,
        lookback: int = 252,
    ) -> Dict[str, Any]:
        """Compute AlgoBuddy Moving Average Reversals (distance %, extension_ma, 252-bar extremes)."""
        closes = [_safe_float(c.get("close")) for c in candles]
        volumes = [_safe_float(c.get("volume"), 1.0) for c in candles]
        n = len(closes)
        if n == 0:
            return {"distance": [], "extension_ma": [], "latest": {}}

        if ma_type == "SMA":
            ma_vals = _compute_sma([float(x) for x in closes], min(ma_length, max(1, n)))
        elif ma_type == "HMA":
            ma_vals = _compute_hma(closes, min(ma_length, max(2, n)))
        elif ma_type == "WMA":
            ma_vals = _compute_wma(closes, min(ma_length, max(1, n)))
        elif ma_type == "VWMA":
            ma_vals = _compute_vwma(closes, volumes, min(ma_length, max(1, n)))
        else:
            ma_vals = _compute_ema(closes, ma_length)

        distance: List[Optional[float]] = [None] * n
        for i in range(n):
            ma_v = ma_vals[i]
            if ma_v is not None and ma_v > 0 and closes[i] > 0:
                distance[i] = round(((closes[i] / ma_v) - 1.0) * 100.0, 2)

        ext_ma = _compute_sma(distance, min(ext_ma_length, max(1, n)))
        lowest_arr: List[Optional[float]] = [None] * n
        highest_arr: List[Optional[float]] = [None] * n
        for i in range(n):
            start = max(0, i - lookback + 1)
            win = [d for d in distance[start : i + 1] if d is not None]
            if win:
                lowest_arr[i] = min(win)
                highest_arr[i] = max(win)

        last_dist = next((v for v in reversed(distance) if v is not None), 0.0)
        last_ext = next((v for v in reversed(ext_ma) if v is not None), last_dist)
        last_low = lowest_arr[-1] if lowest_arr[-1] is not None else last_dist
        last_high = highest_arr[-1] if highest_arr[-1] is not None else last_dist
        last_ma = next((v for v in reversed(ma_vals) if v is not None), closes[-1])

        return {
            "ma_type": ma_type,
            "ma_length": ma_length,
            "ext_ma_length": ext_ma_length,
            "ma": ma_vals,
            "distance": distance,
            "extension_ma": ext_ma,
            "lowest": lowest_arr,
            "highest": highest_arr,
            "latest": {
                "close": round(closes[-1], 2),
                "ma_value": round(float(last_ma), 2),
                "distance_pct": round(float(last_dist), 2),
                "extension_ma_10": round(float(last_ext), 2),
                "lowest_252d_pct": round(float(last_low), 2),
                "highest_252d_pct": round(float(last_high), 2),
                "is_extreme_low": bool(last_low < 0 and last_dist <= last_low * 0.92),
                "is_extreme_high": bool(last_high > 0 and last_dist >= last_high * 0.92),
            },
        }

    @staticmethod
    def compute_smc_institutional_sr(
        candles: Sequence[Dict[str, Any]],
        left_bars: int = 10,
        right_bars: int = 10,
        atr_period: int = 14,
        atr_mult: float = 0.15,
    ) -> Dict[str, Any]:
        """Compute MindRisk SMC High-Probability Institutional S&R Engine (pivots, BOS S&R, BSL/SSL pools)."""
        n = len(candles)
        if n < 8:
            return {
                "sr_lines": [],
                "liquidity_boxes": [],
                "summary": {
                    "last_bos_bias": "NEUTRAL_RANGE",
                    "nearest_fresh_support": None,
                    "nearest_fresh_resistance": None,
                    "recent_liquidity_sweep": "NONE",
                    "fresh_support_count": 0,
                    "fresh_resistance_count": 0,
                    "fresh_bsl_count": 0,
                    "fresh_ssl_count": 0,
                },
            }

        eff_left = left_bars if n >= 45 else max(2, min(left_bars, n // 6))
        eff_right = right_bars if n >= 45 else max(2, min(right_bars, n // 6))

        highs = [_safe_float(b.get("high"), _safe_float(b.get("close"))) for b in candles]
        lows = [_safe_float(b.get("low"), _safe_float(b.get("close"))) for b in candles]
        closes = [_safe_float(b.get("close")) for b in candles]
        atr_vals = _compute_atr(candles, period=atr_period)

        last_ph_val: Optional[float] = None
        last_ph_idx: Optional[int] = None
        ph_broken = True

        last_pl_val: Optional[float] = None
        last_pl_idx: Optional[int] = None
        pl_broken = True

        last_bos_bias = "NEUTRAL_RANGE"
        recent_sweep = "NONE"

        sr_lines: List[Dict[str, Any]] = []
        liq_boxes: List[Dict[str, Any]] = []

        for bar_idx in range(n):
            buffer = atr_vals[bar_idx] * atr_mult

            if bar_idx >= eff_left + eff_right:
                piv_idx = bar_idx - eff_right
                win_start = piv_idx - eff_left
                win_end = piv_idx + eff_right + 1
                cand_h = highs[piv_idx]
                cand_l = lows[piv_idx]

                # Exclusive peak/trough confirmation over [piv_idx - eff_left, piv_idx + eff_right]
                if all(cand_h > highs[k] for k in range(win_start, win_end) if k != piv_idx):
                    last_ph_val = cand_h
                    last_ph_idx = piv_idx
                    ph_broken = False
                    liq_boxes.append({
                        "left": piv_idx,
                        "right": bar_idx,
                        "top": round(cand_h + buffer, 4),
                        "bottom": round(cand_h - buffer, 4),
                        "trigger_level": round(cand_h, 4),
                        "is_bsl": True,
                        "is_fresh": True,
                    })

                if all(cand_l < lows[k] for k in range(win_start, win_end) if k != piv_idx):
                    last_pl_val = cand_l
                    last_pl_idx = piv_idx
                    pl_broken = False
                    liq_boxes.append({
                        "left": piv_idx,
                        "right": bar_idx,
                        "top": round(cand_l + buffer, 4),
                        "bottom": round(cand_l - buffer, 4),
                        "trigger_level": round(cand_l, 4),
                        "is_bsl": False,
                        "is_fresh": True,
                    })

            if not ph_broken and last_ph_val is not None and closes[bar_idx] > last_ph_val:
                ph_broken = True
                last_bos_bias = "BULLISH_BOS_HOLDING"
                if last_pl_val is not None and last_pl_idx is not None:
                    sr_lines.append({
                        "x1": last_pl_idx,
                        "x2": bar_idx,
                        "level": round(last_pl_val, 4),
                        "is_support": True,
                        "is_fresh": True,
                    })

            if not pl_broken and last_pl_val is not None and closes[bar_idx] < last_pl_val:
                pl_broken = True
                last_bos_bias = "BEARISH_BOS_ACTIVE"
                if last_ph_val is not None and last_ph_idx is not None:
                    sr_lines.append({
                        "x1": last_ph_idx,
                        "x2": bar_idx,
                        "level": round(last_ph_val, 4),
                        "is_support": False,
                        "is_fresh": True,
                    })

            for ln in sr_lines:
                if ln["is_fresh"]:
                    ln["x2"] = bar_idx
                    if ln["is_support"] and lows[bar_idx] <= ln["level"]:
                        ln["is_fresh"] = False
                    elif not ln["is_support"] and highs[bar_idx] >= ln["level"]:
                        ln["is_fresh"] = False

            for bx in liq_boxes:
                if bx["is_fresh"]:
                    bx["right"] = bar_idx
                    if bx["is_bsl"] and highs[bar_idx] >= bx["trigger_level"]:
                        bx["is_fresh"] = False
                        recent_sweep = "BSL_SWEPT"
                    elif not bx["is_bsl"] and lows[bar_idx] <= bx["trigger_level"]:
                        bx["is_fresh"] = False
                        recent_sweep = "SSL_SWEPT"

            if len(sr_lines) > 60:
                sr_lines.pop(0)
            if len(liq_boxes) > 40:
                liq_boxes.pop(0)

        last_close = closes[-1] if closes else 0.0
        fresh_supports = sorted(
            [ln["level"] for ln in sr_lines if ln["is_fresh"] and ln["is_support"] and ln["level"] <= last_close * 1.05],
            reverse=True,
        )
        fresh_resistances = sorted(
            [ln["level"] for ln in sr_lines if ln["is_fresh"] and not ln["is_support"] and ln["level"] >= last_close * 0.95]
        )

        return {
            "sr_lines": sr_lines,
            "liquidity_boxes": liq_boxes,
            "summary": {
                "last_bos_bias": last_bos_bias,
                "nearest_fresh_support": round(fresh_supports[0], 2) if fresh_supports else None,
                "nearest_fresh_resistance": round(fresh_resistances[0], 2) if fresh_resistances else None,
                "recent_liquidity_sweep": recent_sweep,
                "fresh_support_count": sum(1 for ln in sr_lines if ln["is_fresh"] and ln["is_support"]),
                "fresh_resistance_count": sum(1 for ln in sr_lines if ln["is_fresh"] and not ln["is_support"]),
                "fresh_bsl_count": sum(1 for bx in liq_boxes if bx["is_fresh"] and bx["is_bsl"]),
                "fresh_ssl_count": sum(1 for bx in liq_boxes if bx["is_fresh"] and not bx["is_bsl"]),
            },
        }

    @classmethod
    def classify_action(
        cls,
        rsi_14: float,
        ma_latest: Dict[str, Any],
        smc_summary: Dict[str, Any],
        macro_bias: str = "NEUTRAL",
    ) -> DecisionAction:
        """Classify asset/sector into BUY, ACCUMULATION, WAIT_AND_SEE, BE_CAREFUL, or SELL."""
        dist = _safe_float(ma_latest.get("distance_pct"))
        ext_ma = _safe_float(ma_latest.get("extension_ma_10"))
        is_ext_high = bool(ma_latest.get("is_extreme_high"))
        is_ext_low = bool(ma_latest.get("is_extreme_low"))
        bos = str(smc_summary.get("last_bos_bias") or "NEUTRAL_RANGE")
        sweep = str(smc_summary.get("recent_liquidity_sweep") or "NONE")
        close_px = _safe_float(ma_latest.get("close"))
        near_sup = smc_summary.get("nearest_fresh_support")
        near_res = smc_summary.get("nearest_fresh_resistance")

        near_support_zone = bool(near_sup and close_px > 0 and abs(close_px - float(near_sup)) / close_px <= 0.025)
        near_resist_zone = bool(near_res and close_px > 0 and abs(float(near_res) - close_px) / close_px <= 0.02)

        bearish_macro = macro_bias.upper() in ("BEARISH", "RISK_OFF", "AVOID", "UNDERWEIGHT")
        bullish_macro = macro_bias.upper() in ("BULLISH", "OVERWEIGHT", "RISK_ON")

        if (bearish_macro and bos == "BEARISH_BOS_ACTIVE" and rsi_14 < 45 and dist < ext_ma) or (
            rsi_14 < 38 and dist < -2.0 and dist < ext_ma and bos == "BEARISH_BOS_ACTIVE"
        ):
            return "SELL"

        if rsi_14 >= 68.0 or is_ext_high or (sweep == "BSL_SWEPT" and near_resist_zone and rsi_14 >= 60.0):
            return "BE_CAREFUL"

        if (
            is_ext_low
            or rsi_14 <= 42.5
            or (dist < 0 and dist >= ext_ma)
            or (sweep == "SSL_SWEPT" and not bearish_macro)
            or (near_support_zone and not bearish_macro and rsi_14 < 58.0)
        ):
            return "ACCUMULATION"

        if (45.0 <= rsi_14 <= 67.5) and dist > ext_ma and (bullish_macro or bos == "BULLISH_BOS_HOLDING"):
            return "BUY"

        return "WAIT_AND_SEE"

    @staticmethod
    def compute_trend_and_bollinger(
        closes: Sequence[float],
        bb_length: int = 20,
        bb_mult: float = 2.0,
        sma_length: int = 50,
    ) -> Dict[str, Any]:
        """Compute SMA(50) alignment and Bollinger Bands(20, 2.0) %B / width / expansion."""
        n = len(closes)
        last_c = float(closes[-1]) if n > 0 else 0.0
        sma50_series = _compute_sma(closes, sma_length)
        sma_50 = next((v for v in reversed(sma50_series) if v is not None), None)
        ema21_series = _compute_ema(closes, 21)
        ema_21 = next((v for v in reversed(ema21_series) if v is not None), None)

        sma50_dist = round(((last_c / sma_50) - 1.0) * 100.0, 2) if (sma_50 and sma_50 > 0 and last_c > 0) else 0.0
        ema21_above_sma50 = bool(ema_21 is not None and sma_50 is not None and ema_21 > sma_50)

        pct_b = 0.5
        bb_width_pct = 0.0
        bb_expanding = False
        if n >= bb_length and last_c > 0:
            widths: List[float] = []
            last_upper = last_c
            last_lower = last_c
            for i in range(bb_length - 1, n):
                win = closes[i - bb_length + 1 : i + 1]
                mean = sum(win) / float(bb_length)
                var = sum((x - mean) ** 2 for x in win) / float(bb_length)
                std = math.sqrt(max(0.0, var))
                upper = mean + bb_mult * std
                lower = mean - bb_mult * std
                widths.append(((upper - lower) / mean) * 100.0 if mean > 0 else 0.0)
                last_upper, last_lower = upper, lower
            span = last_upper - last_lower
            pct_b = round((last_c - last_lower) / span, 3) if span > 1e-9 else 0.5
            bb_width_pct = round(widths[-1], 2)
            if len(widths) >= 2:
                prior = widths[-11:-1]
                bb_expanding = bool(widths[-1] > (sum(prior) / float(len(prior))) * 1.02)

        return {
            "sma_50": round(float(sma_50), 2) if sma_50 is not None else None,
            "sma50_distance_pct": sma50_dist,
            "ema21_above_sma50": ema21_above_sma50,
            "bb_percent_b": pct_b,
            "bb_width_pct": bb_width_pct,
            "bb_expanding": bb_expanding,
        }

    @staticmethod
    def compute_technical_pillars(
        rsi_14: float,
        ma_latest: Dict[str, Any],
        smc_summary: Dict[str, Any],
        bb_meta: Optional[Dict[str, Any]] = None,
        rsi_signal_spread: float = 0.0,
    ) -> Dict[str, int]:
        """Compute 4 orthogonal 0-100 technical pillars and average equally (25% each)."""
        dist = _safe_float(ma_latest.get("distance_pct"))
        ext_ma = _safe_float(ma_latest.get("extension_ma_10"))
        is_ext_high = bool(ma_latest.get("is_extreme_high"))
        is_ext_low = bool(ma_latest.get("is_extreme_low"))
        bos = str(smc_summary.get("last_bos_bias") or "NEUTRAL_RANGE")
        sweep = str(smc_summary.get("recent_liquidity_sweep") or "NONE")
        close_px = _safe_float(ma_latest.get("close"))
        near_sup = smc_summary.get("nearest_fresh_support")
        near_res = smc_summary.get("nearest_fresh_resistance")

        near_sup_zone = bool(near_sup and close_px > 0 and abs(close_px - float(near_sup)) / close_px <= 0.025)
        near_res_zone = bool(near_res and close_px > 0 and abs(float(near_res) - close_px) / close_px <= 0.02)

        # Pillar 1 (0-100): Momentum (RSI 14 + RSI Signal MA 14 spread)
        if 46.0 <= rsi_14 <= 62.0:
            mom_base = 72.0 if bos != "BEARISH_BOS_ACTIVE" else 48.0
        elif 62.0 < rsi_14 < 70.0:
            mom_base = 68.0 - (rsi_14 - 62.0) * 2.5
        elif rsi_14 >= 70.0:
            mom_base = max(15.0, 45.0 - (rsi_14 - 70.0) * 3.0)
        elif 36.0 <= rsi_14 < 46.0:
            mom_base = 70.0 if bos == "BULLISH_BOS_HOLDING" else (52.0 if bos == "NEUTRAL_RANGE" else 30.0)
        else:
            mom_base = 68.0 if (near_sup_zone or sweep == "SSL_SWEPT") and bos != "BEARISH_BOS_ACTIVE" else 24.0

        spread_adj = 15.0 if rsi_signal_spread >= 2.0 else (8.0 if rsi_signal_spread >= 0.5 else (-15.0 if rsi_signal_spread <= -2.0 else (-8.0 if rsi_signal_spread <= -0.5 else 0.0)))
        momentum_score = int(round(max(0.0, min(100.0, mom_base + spread_adj))))

        # Pillar 2 (0-100): Trend & Mean-Reversion (EMA 21, SMA 50, 252-bar extreme)
        trend_raw = 55.0
        bb = bb_meta or {}
        if bb.get("sma_50") is not None:
            sma50_dist = _safe_float(bb.get("sma50_distance_pct"))
            ema21_above = bool(bb.get("ema21_above_sma50"))
            if ema21_above and sma50_dist > 0:
                trend_raw += 18.0
            elif ema21_above and -3.0 <= sma50_dist <= 0.0:
                trend_raw += 10.0
            elif (not ema21_above) and sma50_dist < 0:
                trend_raw -= 18.0

        if is_ext_high:
            trend_raw -= 28.0
        elif dist > 5.0:
            trend_raw -= 15.0
        elif -2.5 <= dist <= 2.5:
            trend_raw += 15.0 if dist >= ext_ma else 4.0
        elif is_ext_low:
            trend_raw += 18.0 if bos != "BEARISH_BOS_ACTIVE" else -22.0
        elif dist < -3.5:
            trend_raw += -22.0 if bos == "BEARISH_BOS_ACTIVE" else -6.0
        trend_score = int(round(max(0.0, min(100.0, trend_raw))))

        # Pillar 3 (0-100): Volatility & Breakout (Bollinger Bands 20, 2.0)
        pct_b = _safe_float(bb.get("bb_percent_b"), 0.5)
        expanding = bool(bb.get("bb_expanding", False))
        if 0.50 <= pct_b <= 0.85:
            bb_raw = 68.0 + (18.0 if (expanding and bos != "BEARISH_BOS_ACTIVE") else 6.0)
        elif 0.20 <= pct_b < 0.50:
            bb_raw = 54.0 if bos != "BEARISH_BOS_ACTIVE" else 34.0
        elif pct_b < 0.20:
            bb_raw = 66.0 if (near_sup_zone or sweep == "SSL_SWEPT") else 32.0
        else:
            bb_raw = (42.0 if expanding else 28.0) if pct_b > 1.0 else 56.0
        bb_score = int(round(max(0.0, min(100.0, bb_raw))))

        # Pillar 4 (0-100): MindRisk SMC Structure & Liquidity
        smc_raw = 74.0 if bos == "BULLISH_BOS_HOLDING" else (22.0 if bos == "BEARISH_BOS_ACTIVE" else 50.0)
        if sweep == "SSL_SWEPT":
            smc_raw += 16.0
        elif sweep == "BSL_SWEPT":
            smc_raw -= 20.0
        if near_sup_zone and bos != "BEARISH_BOS_ACTIVE":
            smc_raw += 10.0
        if near_res_zone:
            smc_raw -= 14.0
        smc_score = int(round(max(0.0, min(100.0, smc_raw))))

        total = int(round(0.25 * (momentum_score + trend_score + bb_score + smc_score)))
        return {
            "momentum_score": momentum_score,
            "trend_score": trend_score,
            "bb_score": bb_score,
            "smc_score": smc_score,
            "technical_score": total,
        }

    @staticmethod
    def compute_technical_score(
        rsi_14: float,
        ma_latest: Dict[str, Any],
        smc_summary: Dict[str, Any],
        bb_meta: Optional[Dict[str, Any]] = None,
        rsi_signal_spread: float = 0.0,
    ) -> int:
        """Compute equal-weighted 0-100 composite across 4 orthogonal technical pillars."""
        return TechnicalIndicatorService.compute_technical_pillars(
            rsi_14=rsi_14,
            ma_latest=ma_latest,
            smc_summary=smc_summary,
            bb_meta=bb_meta,
            rsi_signal_spread=rsi_signal_spread,
        )["technical_score"]

    @staticmethod
    def compute_distribution_profile(candles: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        """Counts 25-session institutional distribution days (IBD rule); fails closed when volume == 0."""
        recent = list(candles[-26:]) if candles else []
        if len(recent) < 10:
            return {"distribution_available": False, "distribution_days_25d": 0, "market_posture": "NORMAL"}
        vol_bars = sum(1 for c in recent if _safe_float(c.get("volume")) > 0)
        if vol_bars < max(8, len(recent) // 2):
            return {"distribution_available": False, "distribution_days_25d": 0, "market_posture": "NORMAL"}
        dist_days = 0
        for i in range(1, len(recent)):
            prev_c = _safe_float(recent[i - 1].get("close"))
            curr_c = _safe_float(recent[i].get("close"))
            prev_v = _safe_float(recent[i - 1].get("volume"))
            curr_v = _safe_float(recent[i].get("volume"))
            if prev_c > 0 and prev_v > 0 and curr_v > prev_v and curr_c <= (prev_c * 0.998):
                dist_days += 1
        posture = "CORRECTION" if dist_days >= 6 else ("PRESSURE" if dist_days >= 4 else "NORMAL")
        return {"distribution_available": True, "distribution_days_25d": dist_days, "market_posture": posture}

    @classmethod
    def analyze_candles(
        cls,
        candles: Sequence[Dict[str, Any]],
        macro_bias: str = "NEUTRAL",
        ma_type: MAType = "EMA",
        ma_length: int = 21,
    ) -> Dict[str, Any]:
        """Run full RSI(14) + Signal MA(14) + EMA(21)/SMA(50) + BB(20,2.0) + SMC S&R analysis."""
        closes = [_safe_float(c.get("close")) for c in candles if _safe_float(c.get("close")) > 0]
        if len(candles) < 5 or len(closes) < 5:
            return {
                "rsi_14": 50.0,
                "rsi_signal_ma": 50.0,
                "rsi_signal_spread": 0.0,
                "ma_reversal": {
                    "ma_type": ma_type,
                    "ma_length": ma_length,
                    "distance_pct": 0.0,
                    "extension_ma_10": 0.0,
                    "lowest_252d_pct": 0.0,
                    "highest_252d_pct": 0.0,
                    "is_extreme_low": False,
                    "is_extreme_high": False,
                    "close": closes[-1] if closes else 0.0,
                    "ma_value": closes[-1] if closes else 0.0,
                },
                "bb_sma": {
                    "sma_50": None,
                    "sma50_distance_pct": 0.0,
                    "ema21_above_sma50": False,
                    "bb_percent_b": 0.5,
                    "bb_width_pct": 0.0,
                    "bb_expanding": False,
                },
                "pillars": {
                    "momentum_score": 50,
                    "trend_score": 50,
                    "bb_score": 50,
                    "smc_score": 50,
                    "technical_score": 50,
                },
                "smc": {
                    "last_bos_bias": "NEUTRAL_RANGE",
                    "nearest_fresh_support": None,
                    "nearest_fresh_resistance": None,
                    "recent_liquidity_sweep": "NONE",
                    "fresh_support_count": 0,
                    "fresh_resistance_count": 0,
                    "fresh_bsl_count": 0,
                    "fresh_ssl_count": 0,
                },
                "baseline_action": "WAIT_AND_SEE",
                "technical_score": 50,
                "distribution_profile": {"distribution_available": False, "distribution_days_25d": 0, "market_posture": "NORMAL"},
                "bar_count": len(candles),
            }

        rsi_series = cls.compute_rsi(closes, period=14)
        latest_rsi = next((v for v in reversed(rsi_series) if v is not None), 50.0)
        rsi_ma_series = _compute_sma(rsi_series, 14)
        valid_rsi = [v for v in rsi_series if v is not None]
        rsi_signal_ma = next(
            (v for v in reversed(rsi_ma_series) if v is not None),
            (sum(valid_rsi[-14:]) / float(len(valid_rsi[-14:]))) if valid_rsi else float(latest_rsi),
        )
        rsi_signal_spread = round(float(latest_rsi) - float(rsi_signal_ma), 2)

        ma_rev = cls.compute_moving_average_reversals(candles, ma_type=ma_type, ma_length=ma_length)
        bb_sma = cls.compute_trend_and_bollinger(closes)
        smc = cls.compute_smc_institutional_sr(candles)
        action = cls.classify_action(
            rsi_14=float(latest_rsi),
            ma_latest=ma_rev["latest"],
            smc_summary=smc["summary"],
            macro_bias=macro_bias,
        )
        pillars = cls.compute_technical_pillars(
            rsi_14=float(latest_rsi),
            ma_latest=ma_rev["latest"],
            smc_summary=smc["summary"],
            bb_meta=bb_sma,
            rsi_signal_spread=rsi_signal_spread,
        )

        dist_prof = cls.compute_distribution_profile(candles)
        return {
            "rsi_14": round(float(latest_rsi), 2),
            "rsi_signal_ma": round(float(rsi_signal_ma), 2),
            "rsi_signal_spread": rsi_signal_spread,
            "ma_reversal": ma_rev["latest"],
            "bb_sma": bb_sma,
            "smc": smc["summary"],
            "pillars": pillars,
            "distribution_profile": dist_prof,
            "baseline_action": action,
            "technical_score": pillars["technical_score"],
            "bar_count": len(candles),
        }
