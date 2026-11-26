from datetime import datetime, timezone
import sys
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.routers.health import router as health_router
from app.schemas.event_schema import ScrapedRawDocument
from app.services.realtime_stream_service import LIVE_PRICES_STATE, _update_live_asset_price
from app.utils.async_file_cache import read_json_async, write_json_atomic_async
from app.utils.redis_stream import (
    STREAM_DLQ_MAXLEN,
    STREAM_INGEST_MAXLEN,
    enqueue_document_to_stream,
    move_to_dlq,
)
from app.utils.yahoo_rate_limiter import YahooCrumbManager, YahooRateLimiterAndCache


def test_health_routes_serve_both_paths():
    test_app = FastAPI()
    test_app.include_router(health_router)
    client = TestClient(test_app)

    fake_session = MagicMock()
    fake_session.execute = AsyncMock(return_value=1)
    fake_session_cm = MagicMock()
    fake_session_cm.__aenter__ = AsyncMock(return_value=fake_session)
    fake_session_cm.__aexit__ = AsyncMock(return_value=None)

    fake_redis_stats = {"status": "connected", "queue_length": 0, "dlq_length": 0}

    with patch("app.routers.health.async_session_factory", return_value=fake_session_cm):
        with patch("app.utils.redis_stream.get_stream_stats", AsyncMock(return_value=fake_redis_stats)):
            res_root = client.get("/health")
            res_v1 = client.get("/api/v1/health")

    assert res_root.status_code == 200
    assert res_v1.status_code == 200
    assert res_root.json()["success"] is True
    assert res_v1.json()["success"] is True
    assert res_root.json()["data"]["status"] == "healthy"
    assert res_v1.json()["data"]["status"] == "healthy"


def test_corrupt_cache_guard_accepts_2026_spx_and_ihsg_ranges():
    assert YahooRateLimiterAndCache._is_corrupt_cache_data("quote:^GSPC", {"price": 7182.78}) is False
    assert YahooRateLimiterAndCache._is_corrupt_cache_data("quote:SPX", {"price": 6850.0}) is False
    assert YahooRateLimiterAndCache._is_corrupt_cache_data("quote:^JKSE", {"price": 5238.85}) is False
    assert YahooRateLimiterAndCache._is_corrupt_cache_data("quote:IHSG", {"price": 7500.0}) is False

    assert YahooRateLimiterAndCache._is_corrupt_cache_data("quote:^GSPC", {"price": 1500.0}) is True
    assert YahooRateLimiterAndCache._is_corrupt_cache_data("quote:^GSPC", {"price": 15000.0}) is True
    assert YahooRateLimiterAndCache._is_corrupt_cache_data("quote:^JKSE", {"price": 500.0}) is True
    assert YahooRateLimiterAndCache._is_corrupt_cache_data("quote:^JKSE", {"price": 20000.0}) is True


@pytest.mark.asyncio
async def test_redis_stream_xadd_uses_approximate_maxlen():
    mock_redis = MagicMock()
    mock_redis.xadd = AsyncMock(return_value="1-0")
    mock_redis.xack = AsyncMock(return_value=1)

    sample_doc = ScrapedRawDocument(
        ticker="BBCA",
        title="Test Corporate Action",
        source_url="https://example.com/bbca",
        publication_date=datetime.now(timezone.utc),
        raw_text="Sample disclosed text body.",
        source_name="IDX",
    )

    with patch("app.utils.redis_stream.get_redis_client", AsyncMock(return_value=mock_redis)):
        doc_id = await enqueue_document_to_stream(sample_doc)
        assert doc_id == "1-0"
        _, ingest_kwargs = mock_redis.xadd.call_args
        assert ingest_kwargs["maxlen"] == STREAM_INGEST_MAXLEN
        assert ingest_kwargs["approximate"] is True

        moved = await move_to_dlq("1-0", sample_doc, "test error")
        assert moved is True
        _, dlq_kwargs = mock_redis.xadd.call_args
        assert dlq_kwargs["maxlen"] == STREAM_DLQ_MAXLEN
        assert dlq_kwargs["approximate"] is True


@pytest.mark.asyncio
async def test_yahoo_crumb_failure_cooldown_skips_immediate_retry():
    orig_crumb = YahooCrumbManager._cached_crumb
    orig_cookies = YahooCrumbManager._cached_cookies
    orig_fetched = YahooCrumbManager._last_fetched
    orig_failure = YahooCrumbManager._last_failure

    try:
        YahooCrumbManager._cached_crumb = None
        YahooCrumbManager._cached_cookies = None
        YahooCrumbManager._last_fetched = 0.0
        YahooCrumbManager._last_failure = time.time()

        mock_client = MagicMock()
        mock_client.get = AsyncMock()

        crumb, cookies = await YahooCrumbManager.get_crumb_and_cookies(mock_client)
        assert crumb is None
        assert cookies is None
        mock_client.get.assert_not_awaited()
    finally:
        YahooCrumbManager._cached_crumb = orig_crumb
        YahooCrumbManager._cached_cookies = orig_cookies
        YahooCrumbManager._last_fetched = orig_fetched
        YahooCrumbManager._last_failure = orig_failure


@pytest.mark.asyncio
async def test_async_file_cache_atomic_roundtrip(tmp_path: Path):
    target = tmp_path / "nested" / "cache.json"
    assert await read_json_async(target) is None

    payload = {"ticker": "IHSG", "score": 94}
    await write_json_atomic_async(target, payload)

    loaded = await read_json_async(target)
    assert loaded == payload
    assert not target.with_suffix(".json.tmp").exists()


def test_update_live_asset_price_derives_deltas():
    original = dict(LIVE_PRICES_STATE["BTC"])
    try:
        LIVE_PRICES_STATE["BTC"]["previous_close"] = 100000.0
        _update_live_asset_price("BTC", 102500.0)
        assert LIVE_PRICES_STATE["BTC"]["price"] == 102500.0
        assert LIVE_PRICES_STATE["BTC"]["change_value"] == 2500.0
        assert LIVE_PRICES_STATE["BTC"]["change_pct"] == 2.5
    finally:
        LIVE_PRICES_STATE["BTC"].clear()
        LIVE_PRICES_STATE["BTC"].update(original)


def test_create_app_serves_static_frontend_and_api_fallback(tmp_path: Path):
    from app.main import create_app

    # Case 1: unbuilt frontend directory falls back cleanly to JSON API root
    empty_fe = tmp_path / "empty_fe"
    empty_fe.mkdir()
    app_no_build = create_app(frontend_dir=empty_fe)
    client_no_build = TestClient(app_no_build)
    res_json = client_no_build.get("/")
    assert res_json.status_code == 200
    assert res_json.json()["docs_url"] == "/docs"
    assert client_no_build.get("/gold-analysis").status_code == 404

    # Case 2: built SvelteKit out/ directory serves HTML pages and static assets on port 8045
    built_fe = tmp_path / "built_fe"
    out_dir = built_fe / "out"
    (out_dir / "articles").mkdir(parents=True)
    (out_dir / "_app" / "immutable").mkdir(parents=True)
    (out_dir / "assets").mkdir(parents=True)

    (out_dir / "index.html").write_text("<html><body>Home Page</body></html>", encoding="utf-8")
    (out_dir / "gold-analysis.html").write_text("<html><body>Gold Analysis</body></html>", encoding="utf-8")
    (out_dir / "articles" / "idx-intel-ai.html").write_text("<html><body>Article Page</body></html>", encoding="utf-8")
    (out_dir / "_app" / "immutable" / "app.js").write_text("console.log('ok');", encoding="utf-8")
    (out_dir / "assets" / "logo.webp").write_bytes(b"RIFFmockwebp")

    app_built = create_app(frontend_dir=built_fe)
    client_built = TestClient(app_built)

    home_res = client_built.get("/")
    assert home_res.status_code == 200
    assert "Home Page" in home_res.text

    gold_res = client_built.get("/gold-analysis")
    assert gold_res.status_code == 200
    assert "Gold Analysis" in gold_res.text

    article_res = client_built.get("/articles/idx-intel-ai")
    assert article_res.status_code == 200
    assert "Article Page" in article_res.text

    assert client_built.get("/articles/bad_slug!").status_code == 404
    assert client_built.get("/_app/immutable/app.js").status_code == 200
    assert client_built.get("/assets/logo.webp").status_code == 200
    assert client_built.get("/docs").status_code == 200
