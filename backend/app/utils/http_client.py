"""Shared lifespan-managed async HTTP client pool."""

import asyncio
from typing import Optional
import httpx

from app.utils.logger import get_logger

logger = get_logger("utils.http_client")

_http_client: Optional[httpx.AsyncClient] = None
_http_loop: Optional[asyncio.AbstractEventLoop] = None


def get_http_client() -> httpx.AsyncClient:
    """Return a shared async HTTP client bound to the active event loop."""
    global _http_client, _http_loop
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    if _http_client is not None:
        if (
            _http_client.is_closed
            or _http_loop is None
            or _http_loop.is_closed()
            or _http_loop is not current_loop
        ):
            _http_client = None
            _http_loop = None

    if _http_client is None:
        _http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=5.0),
            limits=httpx.Limits(
                max_keepalive_connections=40,
                max_connections=120,
                keepalive_expiry=30.0,
            ),
            follow_redirects=True,
        )
        _http_loop = current_loop
    return _http_client


async def init_http_client() -> httpx.AsyncClient:
    """Initialize the shared HTTP connection pool at startup."""
    return get_http_client()


async def close_http_client() -> None:
    """Close the shared HTTP connection pool cleanly during shutdown."""
    global _http_client, _http_loop
    if _http_client is not None:
        try:
            if not _http_client.is_closed:
                await _http_client.aclose()
        except Exception as exc:
            logger.debug(f"HTTP pool shutdown warning: {exc}")
        finally:
            _http_client = None
            _http_loop = None
