"""
yahoo_rate_limiter.py — Yahoo Finance Human Mimicry Rate Limiter & Two-Tier Persistent Cache.
Inspired by yfinance-cache principles:
1. Pacing Limiter: Enforces a minimum ~2.0s human-like delay (with natural micro-jitter)
   between outgoing requests to Yahoo Finance using non-blocking `await asyncio.sleep()`.
2. Two-Tier Persistent Cache:
   - Tier 1: Redis In-Memory L1 Cache for sub-millisecond retrieval.
   - Tier 2: SQLite Local Persistent L2 Cache (`backend/cache/yahoo_cache.sqlite`)
     surviving process and container restarts.
Zero redundant downloads, zero event-loop blocking, and maximum anti-bot immunity.
"""

import asyncio
import json
from pathlib import Path
import random
import sqlite3
import time
from typing import Any, Dict, Optional

from app.utils.logger import get_logger
from app.utils.redis import get_redis_client

logger = get_logger("utils.yahoo_limiter")

# Cache TTL Presets (in seconds)
TTL_1D_CHART = 120            # 2 minutes for intraday candles
TTL_HISTORICAL_CHART = 14400  # 4 hours for 1W, 1M, YTD, 1Y
TTL_FUNDAMENTAL = 86400 * 7   # 7 days for corporate ratios & balance sheet
TTL_NEWS_SEARCH = 600         # 10 minutes for news feeds

CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = CACHE_DIR / "yahoo_cache.sqlite"


class YahooRateLimiterAndCache:
    """
    Centralized Yahoo Finance Pacer & Persistent Cache.
    Ensures human mimicry pacing and eliminates duplicate HTTP downloads.
    """

    _last_request_time: float = 0.0
    _pacing_lock: asyncio.Lock = asyncio.Lock()
    _db_initialized: bool = False

    @classmethod
    def _init_sqlite_db(cls):
        """Initializes SQLite schema for persistent L2 caching."""
        if cls._db_initialized:
            return
        try:
            with sqlite3.connect(str(DB_PATH), timeout=10.0) as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS yahoo_http_cache (
                        cache_key TEXT PRIMARY KEY,
                        payload TEXT NOT NULL,
                        expires_at INTEGER NOT NULL,
                        created_at INTEGER NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_yahoo_cache_expires ON yahoo_http_cache (expires_at)"
                )
                conn.commit()
            cls._db_initialized = True
        except Exception as e:
            logger.debug(f"SQLite cache initialization exception: {e}")

    @classmethod
    async def acquire_pacing(cls, min_delay_seconds: float = 2.0):
        """
        Pacing Limiter: Enforces ~2.0s human delay between successive requests to Yahoo Finance.
        Applies natural human jitter (1.8s - 2.4s) without blocking Python event loop.
        """
        async with cls._pacing_lock:
            now = time.time()
            elapsed = now - cls._last_request_time
            # Target delay with natural human variability (e.g. 2.0s ± 0.3s)
            target_delay = min_delay_seconds + random.uniform(-0.15, 0.35)
            if elapsed < target_delay:
                sleep_duration = target_delay - elapsed
                logger.debug(f"Yahoo Finance human pacing delay: sleeping {sleep_duration:.2f}s...")
                await asyncio.sleep(sleep_duration)
            cls._last_request_time = time.time()

    @classmethod
    async def get_cached(cls, cache_key: str) -> Optional[Any]:
        """
        Retrieves cached payload from Tier 1 (Redis) or Tier 2 (SQLite).
        Returns None if cache is expired or missing.
        """
        # Tier 1: Redis L1 Cache
        try:
            redis = await get_redis_client()
            if redis:
                val = await redis.get(f"cache:yahoo:{cache_key}")
                if val:
                    logger.debug(f"Yahoo cache L1 HIT (Redis): {cache_key}")
                    return json.loads(val)
        except Exception as re:
            logger.debug(f"Redis get cache exception for {cache_key}: {re}")

        # Tier 2: SQLite L2 Persistent Cache
        cls._init_sqlite_db()
        try:
            now_sec = int(time.time())
            with sqlite3.connect(str(DB_PATH), timeout=5.0) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT payload, expires_at FROM yahoo_http_cache WHERE cache_key = ?",
                    (cache_key,),
                )
                row = cursor.fetchone()
                if row:
                    payload_str, expires_at = row
                    if expires_at > now_sec:
                        logger.debug(f"Yahoo cache L2 HIT (SQLite): {cache_key}")
                        data = json.loads(payload_str)
                        # Backfill Tier 1 Redis
                        try:
                            redis = await get_redis_client()
                            if redis:
                                remaining_ttl = max(10, expires_at - now_sec)
                                await redis.setex(f"cache:yahoo:{cache_key}", remaining_ttl, payload_str)
                        except Exception:
                            pass
                        return data
                    else:
                        # Clean up expired entry
                        cursor.execute("DELETE FROM yahoo_http_cache WHERE cache_key = ?", (cache_key,))
                        conn.commit()
        except Exception as se:
            logger.debug(f"SQLite get cache exception for {cache_key}: {se}")

        return None

    @classmethod
    async def set_cached(cls, cache_key: str, data: Any, ttl_seconds: int = TTL_1D_CHART):
        """
        Persists data into Tier 1 (Redis) and Tier 2 (SQLite).
        """
        now_sec = int(time.time())
        expires_at = now_sec + ttl_seconds
        payload_str = json.dumps(data)

        # Tier 1: Redis L1
        try:
            redis = await get_redis_client()
            if redis:
                await redis.setex(f"cache:yahoo:{cache_key}", ttl_seconds, payload_str)
        except Exception as re:
            logger.debug(f"Redis set cache exception for {cache_key}: {re}")

        # Tier 2: SQLite L2
        cls._init_sqlite_db()
        try:
            with sqlite3.connect(str(DB_PATH), timeout=5.0) as conn:
                conn.execute(
                    """
                    INSERT INTO yahoo_http_cache (cache_key, payload, expires_at, created_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        payload = excluded.payload,
                        expires_at = excluded.expires_at,
                        created_at = excluded.created_at
                    """,
                    (cache_key, payload_str, expires_at, now_sec),
                )
                conn.commit()
                logger.debug(f"Yahoo cache L2 STORED (SQLite, TTL={ttl_seconds}s): {cache_key}")
        except Exception as se:
            logger.debug(f"SQLite set cache exception for {cache_key}: {se}")

