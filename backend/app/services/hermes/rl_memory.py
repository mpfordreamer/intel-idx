"""Bounded reinforcement-learning trade log and corrective lesson persistence."""

from collections import deque
import json
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

from app.utils.logger import get_logger

logger = get_logger("services.hermes.rl_memory")

_MAX_RL_LINES = 500


def log_daily_trade_recommendation(
    history_file: Path,
    ticker: str,
    timestamp_wib: str,
    entry_price: float,
    support_price: float,
    primary_catalyst: str,
    recommendation: str = "BUY",
    relative_volume: Optional[float] = None,
    change_24h: Optional[float] = None,
) -> None:
    """Append deduplicated BUY daily-trade signals to a bounded JSONL history file."""
    try:
        history_file.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "ticker": ticker.upper(),
            "timestamp_wib": timestamp_wib,
            "entry_price": float(entry_price),
            "support_price": float(support_price),
            "primary_catalyst": str(primary_catalyst).strip(),
            "recommendation": recommendation,
            "relative_volume": relative_volume,
            "change_24h": change_24h,
            "status": "OPEN",
            "logged_at_ts": time.time(),
        }

        existing_lines: List[str] = []
        if history_file.exists():
            try:
                with open(history_file, "r", encoding="utf-8") as f:
                    existing_lines = [ln.strip() for ln in deque(f, maxlen=_MAX_RL_LINES) if ln.strip()]
            except Exception:
                existing_lines = []

        cutoff = time.time() - 1800
        for raw_ln in existing_lines:
            try:
                item = json.loads(raw_ln)
                if (
                    item.get("ticker") == record["ticker"]
                    and item.get("status") == "OPEN"
                    and float(item.get("logged_at_ts", 0)) > cutoff
                ):
                    return
            except Exception:
                continue

        new_line = json.dumps(record, ensure_ascii=False)
        if len(existing_lines) >= _MAX_RL_LINES:
            merged = (existing_lines + [new_line])[-_MAX_RL_LINES:]
            tmp_path = history_file.with_suffix(".jsonl.tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                for ln in merged:
                    f.write(ln + "\n")
            os.replace(tmp_path, history_file)
        else:
            with open(history_file, "a", encoding="utf-8") as f:
                f.write(new_line + "\n")
    except Exception as exc:
        logger.warning(f"[RL Daily Trade] Failed logging daily trade history: {exc}")


def load_daily_trade_lessons(lessons_file: Path, limit: int = 10) -> List[Dict[str, Any]]:
    """Read the latest distilled corrective lessons from bounded JSONL storage."""
    if not lessons_file.exists():
        return []
    lessons: List[Dict[str, Any]] = []
    try:
        with open(lessons_file, "r", encoding="utf-8") as f:
            for line in deque(f, maxlen=max(limit * 3, 50)):
                stripped = line.strip()
                if stripped:
                    try:
                        lessons.append(json.loads(stripped))
                    except Exception:
                        continue
    except Exception as exc:
        logger.warning(f"[RL Daily Trade] Failed loading lessons: {exc}")
    return lessons[-limit:]
