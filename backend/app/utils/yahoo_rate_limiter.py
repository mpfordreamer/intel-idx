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
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import sqlite3
import time
from typing import Any, Dict, Optional

from app.utils.logger import get_logger
from app.utils.redis import get_redis_client

logger = get_logger("utils.yahoo_limiter")


def is_equity_weekend_closed(now_utc: Optional[datetime] = None) -> bool:
    """True on Saturday/Sunday UTC when IDX, US, and European cash equity markets are closed."""
    ts = now_utc or datetime.now(timezone.utc)
    return ts.weekday() in (5, 6)


class YahooCrumbManager:
    """Shared Yahoo Finance cookie and crumb session cache with failure cooldown."""
    _cached_crumb: Optional[str] = None
    _cached_cookies: Optional[dict] = None
    _crumb_lock: asyncio.Lock = asyncio.Lock()
    _last_fetched: float = 0.0
    _last_failure: float = 0.0
    _FAILURE_COOLDOWN_SECONDS: float = 900.0

    @classmethod
    async def get_crumb_and_cookies(cls, client: Any) -> tuple[Optional[str], Optional[dict]]:
        async with cls._crumb_lock:
            now = time.time()
            if cls._cached_crumb and (now - cls._last_fetched < 3600):
                return cls._cached_crumb, cls._cached_cookies
            if now - cls._last_failure < cls._FAILURE_COOLDOWN_SECONDS:
                return cls._cached_crumb, cls._cached_cookies
            try:
                r1 = await client.get("https://fc.yahoo.com", timeout=5.0)
                cookies_dict = dict(r1.cookies)
                r2 = await client.get("https://query2.finance.yahoo.com/v1/test/getcrumb", timeout=5.0, cookies=cookies_dict)
                if r2.status_code == 200:
                    token = r2.text.strip()
                    if token and "<html" not in token.lower() and "error" not in token.lower():
                        cls._cached_crumb = token
                        cls._cached_cookies = dict(client.cookies)
                        cls._last_fetched = now
                        cls._last_failure = 0.0
                        logger.info(f"Acquired Yahoo Finance session crumb: {token}")
                        return cls._cached_crumb, cls._cached_cookies
                cls._last_failure = now
            except Exception as ce:
                cls._last_failure = now
                logger.debug(f"Yahoo crumb handshake skipped: {ce}")
            return cls._cached_crumb, cls._cached_cookies


# Cache TTL Presets (in seconds)
TTL_1D_CHART = 120            # 2 minutes for intraday candles
TTL_HISTORICAL_CHART = 14400  # 4 hours for 1W, 1M, YTD, 1Y
TTL_FUNDAMENTAL = 86400 * 7   # 7 days for corporate ratios & balance sheet
TTL_NEWS_SEARCH = 600         # 10 minutes for news feeds

CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = CACHE_DIR / "yahoo_cache.sqlite"


class YahooCircuitBreaker:
    """
    Stateful Circuit Breaker for Yahoo Finance outbound requests.
    Prevents thundering herd retry storms when Yahoo Finance returns HTTP 429 / 403 on Datacenter VPS IPs.
    States:
      - CLOSED: Normal operation, outgoing requests allowed.
      - OPEN: Rate limit tripped, ALL outbound requests halted, immediate failover to Stooq/SSOT.
      - HALF_OPEN: Cooldown expired, allows a single probe request to check recovery.
    """

    def __init__(self):
        self._state: str = "CLOSED"
        self._cooldown_until: float = 0.0
        self._consecutive_429: int = 0
        self._last_reason: str = ""
        self._lock = asyncio.Lock()

    def is_open(self) -> bool:
        """Returns True if Circuit Breaker is active and blocking outbound requests."""
        now = time.time()
        if self._state == "OPEN":
            if now < self._cooldown_until:
                return True
            # Cooldown expired -> transition to HALF_OPEN
            self._state = "HALF_OPEN"
            logger.info("YahooCircuitBreaker cooldown expired. State transitioned to HALF_OPEN (probing allowed).")
            return False
        return False

    def is_available(self) -> bool:
        """Convenience method: returns True if requests are permitted."""
        return not self.is_open()

    def record_429(self, cooldown_seconds: int = 120, reason: str = "HTTP 429 Too Many Requests", **kwargs) -> int:
        """
        Trips circuit breaker to OPEN upon receiving HTTP 429 or anti-scraping challenge.
        Debounces concurrent infractions while already OPEN so Semaphore batches do not
        immediately inflate cooldown to 600s, and caps consecutive steps at 4.
        """
        now = time.time()
        if self._state == "OPEN" and now < self._cooldown_until:
            self._last_reason = reason
            return max(1, int(self._cooldown_until - now))
        base_cd = kwargs.get("base_cooldown_seconds", cooldown_seconds)
        self._consecutive_429 += 1
        backoff_multiplier = min(4, 2 ** (self._consecutive_429 - 1))
        actual_cooldown = min(600, base_cd * backoff_multiplier)
        self._cooldown_until = now + actual_cooldown
        self._state = "OPEN"
        self._last_reason = reason
        logger.warning(
            f"[CIRCUIT_BREAKER] Yahoo Finance {reason} detected (infraction #{self._consecutive_429}). "
            f"Breaker tripped to OPEN for {actual_cooldown}s. All outbound Yahoo requests halted until cooldown expires."
        )
        return int(actual_cooldown)

    def record_success(self):
        """Resets circuit breaker to CLOSED upon successful HTTP 200 response."""
        if self._state != "CLOSED" or self._consecutive_429 > 0:
            logger.info(
                f"[CIRCUIT_BREAKER] Yahoo Finance request succeeded. Resetting breaker from {self._state} to CLOSED."
            )
        self._state = "CLOSED"
        self._consecutive_429 = 0
        self._cooldown_until = 0.0
        self._last_reason = ""

    def get_remaining_cooldown(self) -> float:
        """Returns remaining cooldown time in seconds."""
        return max(0.0, self._cooldown_until - time.time())


class YahooRateLimiterAndCache:
    """
    Centralized Yahoo Finance Pacer & Persistent Cache with integrated Circuit Breaker.
    Ensures human mimicry pacing, eliminates duplicate HTTP downloads, and protects
    against thundering herd retry storms when Yahoo Finance rate-limits datacenter VPS IPs.
    Maintains isolated circuit breakers for market data (charts/quotes) and news search.
    """

    circuit_breaker: YahooCircuitBreaker = YahooCircuitBreaker()  # Market data quotes
    chart_circuit_breaker: YahooCircuitBreaker = YahooCircuitBreaker()  # Isolated OHLCV chart feeds
    news_circuit_breaker: YahooCircuitBreaker = YahooCircuitBreaker()  # News search feeds
    _last_request_time: float = 0.0
    _pacing_lock: asyncio.Lock = asyncio.Lock()
    _db_initialized: bool = False
    _shared_chart_cooldown_until: float = 0.0
    _shared_chart_last_sync: float = 0.0
    _SHARED_CHART_BREAKER_KEY: str = "breaker:yahoo_chart:open"

    @classmethod
    def is_circuit_open(cls) -> bool:
        """Returns True if the market data circuit breaker is currently OPEN (blocking requests)."""
        return cls.circuit_breaker.is_open()

    @classmethod
    def is_circuit_available(cls) -> bool:
        """Returns True if Yahoo market data requests are permitted."""
        return cls.circuit_breaker.is_available()

    @classmethod
    def record_429(cls, cooldown_seconds: int = 120, reason: str = "HTTP 429 Too Many Requests"):
        """Records a 429 rate limit violation for market data and opens the breaker."""
        cls.circuit_breaker.record_429(base_cooldown_seconds=cooldown_seconds, reason=reason)

    @classmethod
    def record_success(cls):
        """Records a successful market data response and closes the breaker."""
        cls.circuit_breaker.record_success()

    @classmethod
    def get_cooldown_remaining(cls) -> float:
        """Returns remaining market data cooldown in seconds."""
        return cls.circuit_breaker.get_remaining_cooldown()

    @classmethod
    def _schedule_chart_breaker_redis(cls, open_ttl: int | None) -> None:
        """Best-effort async sync of chart breaker state to Redis across backend and worker."""
        async def _sync() -> None:
            try:
                redis = await get_redis_client()
                if not redis:
                    return
                if open_ttl is not None and open_ttl > 0:
                    await redis.setex(cls._SHARED_CHART_BREAKER_KEY, open_ttl, str(int(time.time()) + open_ttl))
                else:
                    await redis.delete(cls._SHARED_CHART_BREAKER_KEY)
            except Exception:
                pass

        try:
            asyncio.get_running_loop().create_task(_sync())
        except RuntimeError:
            pass

    @classmethod
    async def is_chart_circuit_available_shared(cls) -> bool:
        """Async check reading shared Redis chart cooldown written by sibling containers."""
        if not cls.is_chart_circuit_available():
            return False
        now = time.time()
        if now - cls._shared_chart_last_sync >= 2.0:
            cls._shared_chart_last_sync = now
            try:
                async def _read_shared() -> Optional[str]:
                    redis = await get_redis_client()
                    return await redis.get(cls._SHARED_CHART_BREAKER_KEY) if redis else None

                raw = await asyncio.wait_for(_read_shared(), timeout=0.6)
                if raw:
                    until_ts = float(raw)
                    if until_ts > now:
                        cls._shared_chart_cooldown_until = until_ts
                        return False
            except Exception:
                pass
        return now >= cls._shared_chart_cooldown_until

    @classmethod
    def is_chart_circuit_open(cls) -> bool:
        """Returns True if the isolated chart circuit breaker is OPEN."""
        return cls.chart_circuit_breaker.is_open() or time.time() < cls._shared_chart_cooldown_until

    @classmethod
    def is_chart_circuit_available(cls) -> bool:
        """Returns True if Yahoo chart requests are permitted."""
        return not cls.is_chart_circuit_open()

    @classmethod
    def record_chart_429(cls, cooldown_seconds: int = 60, reason: str = "HTTP 429 Too Many Requests on Chart"):
        """Records a 429 violation specifically for Yahoo chart endpoints without tripping quote/news."""
        ttl = cls.chart_circuit_breaker.record_429(base_cooldown_seconds=cooldown_seconds, reason=reason)
        cls._shared_chart_cooldown_until = max(cls._shared_chart_cooldown_until, time.time() + ttl)
        cls._schedule_chart_breaker_redis(ttl)

    @classmethod
    def record_chart_success(cls):
        """Records a successful Yahoo chart response and resets the chart breaker."""
        cls.chart_circuit_breaker.record_success()
        cls._shared_chart_cooldown_until = 0.0
        cls._schedule_chart_breaker_redis(None)

    # Isolated News Search Circuit Breaker APIs
    @classmethod
    def is_news_circuit_open(cls) -> bool:
        """Returns True if the news search circuit breaker is currently OPEN."""
        return cls.news_circuit_breaker.is_open()

    @classmethod
    def is_news_circuit_available(cls) -> bool:
        """Returns True if Yahoo news search requests are permitted."""
        return cls.news_circuit_breaker.is_available()

    @classmethod
    def record_news_429(cls, cooldown_seconds: int = 180, reason: str = "HTTP 429 Too Many Requests on News"):
        """Records a 429 rate limit violation on news search without impacting market data."""
        cls.news_circuit_breaker.record_429(base_cooldown_seconds=cooldown_seconds, reason=reason)

    @classmethod
    def record_news_success(cls):
        """Records a successful news search response."""
        cls.news_circuit_breaker.record_success()

    @classmethod
    def _init_sqlite_db(cls):
        """Initialize SQLite WAL schema for persistent L2 caching."""
        if cls._db_initialized:
            return
        try:
            with sqlite3.connect(str(DB_PATH), timeout=10.0) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("PRAGMA synchronous=NORMAL;")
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
    def _sqlite_get_sync(cls, cache_key: str, now_sec: int) -> tuple[Optional[Any], Optional[str], int]:
        cls._init_sqlite_db()
        with sqlite3.connect(str(DB_PATH), timeout=5.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT payload, expires_at FROM yahoo_http_cache WHERE cache_key = ?",
                (cache_key,),
            )
            row = cursor.fetchone()
            if not row:
                return None, None, 0
            payload_str, expires_at = row
            if expires_at <= now_sec:
                cursor.execute("DELETE FROM yahoo_http_cache WHERE cache_key = ?", (cache_key,))
                conn.commit()
                return None, None, 0
            data = json.loads(payload_str)
            if cls._is_corrupt_cache_data(cache_key, data):
                cursor.execute("DELETE FROM yahoo_http_cache WHERE cache_key = ?", (cache_key,))
                conn.commit()
                return None, "__CORRUPT__", 0
            return data, payload_str, expires_at

    @classmethod
    def _sqlite_set_sync(cls, cache_key: str, payload_str: str, expires_at: int, now_sec: int) -> None:
        cls._init_sqlite_db()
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
    def _is_corrupt_cache_data(cls, cache_key: str, data: Any) -> bool:
        """
        Sanitizes cache payloads to permanently eliminate legacy corrupt entries
        such as IHSG=5100 or SPX=7583.
        """
        if not isinstance(data, dict):
            return False
        if "IHSG" in cache_key or "^JKSE" in cache_key:
            px = float(data.get("price") or data.get("current_price") or 0.0)
            if 0 < px <= 2500.0 or px > 15000.0:
                return True
            pts = data.get("points")
            if isinstance(pts, list) and len(pts) > 0 and (pts[-1] <= 2500.0 or pts[-1] > 15000.0):
                return True
        elif "SPX" in cache_key or "^GSPC" in cache_key:
            px = float(data.get("price") or data.get("current_price") or 0.0)
            if px >= 12000.0 or (0 < px < 2500.0):
                return True
            pts = data.get("points")
            if isinstance(pts, list) and len(pts) > 0 and (pts[-1] >= 12000.0 or pts[-1] < 2500.0):
                return True
        return False

    @classmethod
    async def get_cached(cls, cache_key: str) -> Optional[Any]:
        """
        Retrieves cached payload from Tier 1 (Redis) or Tier 2 (SQLite).
        Returns None if cache is expired, missing, or corrupted.
        """
        # Tier 1: Redis L1 Cache
        try:
            redis = await get_redis_client()
            if redis:
                val = await redis.get(f"cache:yahoo:{cache_key}")
                if val:
                    data = json.loads(val)
                    if cls._is_corrupt_cache_data(cache_key, data):
                        logger.warning(f"Purging corrupt cache entry from Redis L1: {cache_key}")
                        await redis.delete(f"cache:yahoo:{cache_key}")
                    else:
                        logger.debug(f"Yahoo cache L1 HIT (Redis): {cache_key}")
                        return data
        except Exception as re:
            logger.debug(f"Redis get cache exception for {cache_key}: {re}")

        # Tier 2: SQLite L2 Persistent Cache (offloaded off the event loop)
        try:
            now_sec = int(time.time())
            data, payload_str, expires_at = await asyncio.to_thread(
                cls._sqlite_get_sync, cache_key, now_sec
            )
            if payload_str == "__CORRUPT__":
                logger.warning(f"Purging corrupt cache entry from SQLite L2: {cache_key}")
                return None
            if data is not None and payload_str is not None:
                logger.debug(f"Yahoo cache L2 HIT (SQLite): {cache_key}")
                try:
                    redis = await get_redis_client()
                    if redis:
                        remaining_ttl = max(10, expires_at - now_sec)
                        await redis.setex(f"cache:yahoo:{cache_key}", remaining_ttl, payload_str)
                except Exception:
                    pass
                return data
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

        # Tier 2: SQLite L2 (offloaded off the event loop)
        try:
            await asyncio.to_thread(
                cls._sqlite_set_sync, cache_key, payload_str, expires_at, now_sec
            )
            logger.debug(f"Yahoo cache L2 STORED (SQLite, TTL={ttl_seconds}s): {cache_key}")
        except Exception as se:
            logger.debug(f"SQLite set cache exception for {cache_key}: {se}")

