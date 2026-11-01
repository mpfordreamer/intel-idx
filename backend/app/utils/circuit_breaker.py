"""
Redis-Backed Enterprise Circuit Breaker Pattern.
Protects scrapers, external financial APIs, and LLM endpoints from cascading failures.
Provides CLOSED, OPEN, and HALF_OPEN states synchronized across multiple worker processes.
"""

import functools
import time
from typing import Any, Callable, Dict, Optional
from app.utils.logger import get_logger
from app.utils.redis import get_redis_client

logger = get_logger("utils.circuit_breaker")

STATE_CLOSED = "CLOSED"
STATE_OPEN = "OPEN"
STATE_HALF_OPEN = "HALF_OPEN"

# Default registered circuit breaker names
REGISTERED_CIRCUITS = [
    "scraper:idx_announcement",
    "scraper:google_news",
    "scraper:cnbc_rss",
    "scraper:kontan",
    "scraper:tradingview",
    "scraper:yahoo_finance",
    "scraper:idx_channel",
    "scraper:cnbc_global",
    "scraper:crypto_news",
    "scraper:gold_news",
    "client:waha_socket",
    "client:llm_inference",
]


class CircuitBreaker:
    """
    Asynchronous Circuit Breaker backed by Redis for multi-worker distributed state.
    """

    @classmethod
    async def can_execute(cls, name: str, cooldown_seconds: float = 300.0) -> bool:
        """
        Determines whether an action can proceed through the circuit.
        Returns True if CLOSED or if OPEN period has expired (transitioning to HALF_OPEN).
        """
        redis = await get_redis_client()
        if not redis:
            # If Redis is unavailable, fail-open to avoid blocking application functionality
            return True

        try:
            state_key = f"cb:{name}:state"
            state = await redis.get(state_key) or STATE_CLOSED

            if state == STATE_CLOSED:
                return True

            if state == STATE_OPEN:
                last_fail_key = f"cb:{name}:last_failure"
                last_fail = await redis.get(last_fail_key)
                if last_fail:
                    elapsed = time.time() - float(last_fail)
                    if elapsed >= cooldown_seconds:
                        await redis.set(state_key, STATE_HALF_OPEN)
                        logger.info(f"Circuit '{name}' entered HALF_OPEN state (cooldown of {cooldown_seconds}s elapsed).")
                        return True
                return False

            if state == STATE_HALF_OPEN:
                return True

            return True
        except Exception as e:
            logger.debug(f"Circuit breaker check error for '{name}': {e}")
            return True

    @classmethod
    async def record_success(cls, name: str) -> None:
        """
        Records a successful invocation, resetting failure counts and restoring CLOSED state.
        """
        redis = await get_redis_client()
        if not redis:
            return

        try:
            state_key = f"cb:{name}:state"
            fail_key = f"cb:{name}:failures"
            pipe = redis.pipeline()
            pipe.set(state_key, STATE_CLOSED)
            pipe.delete(fail_key)
            await pipe.execute()
        except Exception as e:
            logger.debug(f"Circuit breaker record success error: {e}")

    @classmethod
    async def record_failure(
        cls,
        name: str,
        threshold: int = 3,
        cooldown_seconds: float = 300.0,
    ) -> str:
        """
        Records a failed invocation. If failures >= threshold, trips circuit to OPEN state.
        """
        redis = await get_redis_client()
        if not redis:
            return STATE_CLOSED

        try:
            state_key = f"cb:{name}:state"
            fail_key = f"cb:{name}:failures"
            last_fail_key = f"cb:{name}:last_failure"

            now = time.time()
            fails = await redis.incr(fail_key)
            await redis.set(last_fail_key, str(now))

            if fails >= threshold:
                await redis.set(state_key, STATE_OPEN)
                logger.warning(
                    f"⚠️ Circuit Breaker '{name}' TRIPPED to OPEN state! "
                    f"({fails}/{threshold} consecutive failures). "
                    f"Cooling down for {cooldown_seconds}s."
                )
                return STATE_OPEN

            return STATE_CLOSED
        except Exception as e:
            logger.debug(f"Circuit breaker record failure error: {e}")
            return STATE_CLOSED

    @classmethod
    async def get_all_statuses(cls) -> Dict[str, Any]:
        """
        Returns status dictionary for all monitored system circuits.
        Used by /api/v1/monitor/circuit-breakers.
        """
        redis = await get_redis_client()
        statuses = {}

        if not redis:
            for c in REGISTERED_CIRCUITS:
                statuses[c] = {"state": "CLOSED (Redis offline)", "failures": 0}
            return statuses

        try:
            for c in REGISTERED_CIRCUITS:
                st = await redis.get(f"cb:{c}:state") or STATE_CLOSED
                fails = await redis.get(f"cb:{c}:failures") or "0"
                last_fail = await redis.get(f"cb:{c}:last_failure")
                statuses[c] = {
                    "state": st,
                    "consecutive_failures": int(fails),
                    "last_failure_timestamp": float(last_fail) if last_fail else None,
                }
        except Exception as e:
            logger.debug(f"Error fetching circuit breaker statuses: {e}")

        return statuses


def circuit_breaker_protected(name: str, threshold: int = 3, cooldown_seconds: float = 300.0):
    """
    Decorator to wrap async functions with circuit breaker protection.
    If circuit is OPEN, immediately returns an empty list or None without executing the body.
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            can_run = await CircuitBreaker.can_execute(name, cooldown_seconds=cooldown_seconds)
            if not can_run:
                logger.info(f"Skipping execution of {name}: Circuit is OPEN (cooling down).")
                # Return empty list for scrapers or None for clients
                return []

            try:
                result = await func(*args, **kwargs)
                await CircuitBreaker.record_success(name)
                return result
            except Exception as e:
                await CircuitBreaker.record_failure(name, threshold=threshold, cooldown_seconds=cooldown_seconds)
                raise e

        return wrapper
    return decorator

