"""
Centralized Redis Connection Pool & Client Provider.
Provides thread-safe, non-blocking connection pooling across all services and nodes.
Prevents socket descriptor leaks and ad-hoc connection churn.
"""

import asyncio
import time
from typing import Optional
import redis.asyncio as aioredis
from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger("utils.redis")
settings = get_settings()

_redis_client: Optional[aioredis.Redis] = None
_redis_loop: Optional[asyncio.AbstractEventLoop] = None
_last_failed_attempt: float = 0.0
_COOLDOWN_SECONDS: float = 20.0


async def get_redis_client() -> Optional[aioredis.Redis]:
    """
    Returns singleton async Redis client instance with connection pool.
    Supports automatic port fallback between Docker container network (6379) and host port (6380).
    Uses a reconnect cooldown when Redis is unreachable to avoid blocking concurrent I/O.
    Automatically resets connection pool when event loop is recreated or closed.
    """
    global _redis_client, _redis_loop, _last_failed_attempt
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    if _redis_client is not None:
        if _redis_loop is None or _redis_loop.is_closed() or _redis_loop is not current_loop:
            _redis_client = None
            _redis_loop = None

    if _redis_client is None:
        now = time.monotonic()
        if now - _last_failed_attempt < _COOLDOWN_SECONDS:
            return None

        candidate_urls = [settings.REDIS_URL]
        if "6379" in settings.REDIS_URL:
            candidate_urls.append("redis://localhost:6380/0")

        for u in candidate_urls:
            candidate_client = None
            try:
                candidate_client = aioredis.from_url(
                    u,
                    encoding="utf-8",
                    decode_responses=True,
                    max_connections=50,
                    socket_connect_timeout=0.8,
                    socket_timeout=0.8,
                )
                await asyncio.wait_for(candidate_client.ping(), timeout=1.5)
                _redis_client = candidate_client
                _redis_loop = current_loop
                logger.info(f"Shared Redis connection pool established successfully at {u}")
                break
            except Exception as e:
                logger.debug(f"Could not connect to Redis at {u}: {e}")
                if candidate_client is not None:
                    try:
                        await candidate_client.aclose()
                    except Exception:
                        pass
                _redis_client = None
                _redis_loop = None

        if _redis_client is None:
            _last_failed_attempt = time.monotonic()
            logger.warning(f"Failed to connect to shared Redis pool (tried {candidate_urls})")
    return _redis_client


async def close_redis_pool() -> None:
    """Gracefully closes all connections in the Redis connection pool."""
    global _redis_client, _redis_loop
    if _redis_client is not None:
        try:
            await _redis_client.aclose()
            logger.info("Shared Redis connection pool closed gracefully")
        except Exception as e:
            logger.debug(f"Error closing Redis connection pool: {e}")
        finally:
            _redis_client = None
            _redis_loop = None
