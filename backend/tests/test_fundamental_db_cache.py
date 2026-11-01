import pytest
from unittest.mock import patch, AsyncMock
from sqlalchemy import select, func
from app.services.fundamental_service import FundamentalAIService
from app.services.fundamental_scraper import FundamentalScraperService
from app.repositories.fundamental_repository import FundamentalRepository
from app.models.fundamental_model import FundamentalSnapshot
from app.utils.db_session import async_session_factory
from app.utils.redis import get_redis_client


@pytest.mark.asyncio
async def test_fundamental_db_initial_save_and_redis():
    """
    1. Verifies that querying fundamental analysis persists the verified
       bursa metrics into PostgreSQL table fundamental_snapshots.
    2. Verifies that peg_ratio, fundamental_hash, and full_response_json are recorded.
    """
    svc = FundamentalAIService()
    r = await get_redis_client()
    ticker = "ASII"
    market = "IDX"

    # Evict cache to ensure fresh scraping and DB persistence
    if r:
        await r.delete(f"cache:fundamental:idx:{ticker}")

    # Fetch fundamental intelligence
    res = await svc.get_idx_fundamental(ticker)
    assert res.ticker == ticker
    assert res.current_price > 0

    # Query PostgreSQL
    async with async_session_factory() as session:
        repo = FundamentalRepository(session)
        latest = await repo.get_latest_snapshot(ticker, market)
        assert latest is not None
        assert latest.ticker == ticker
        assert latest.market == market
        assert len(latest.fundamental_hash) == 64  # Valid SHA-256
        assert latest.price > 0
        assert latest.full_response_json is not None
        assert latest.recommendation is not None


@pytest.mark.asyncio
async def test_fundamental_identical_data_deduplication():
    """
    Verifies that when live scraping yields the same financial metrics:
    1. Smart change detection recognizes hash equality.
    2. No duplicate row is inserted into PostgreSQL fundamental_snapshots.
    3. L1 Redis cache is re-populated / refreshed.
    """
    svc = FundamentalAIService()
    r = await get_redis_client()
    ticker = "BMRI"
    market = "IDX"

    mock_base = {
        "price": 3870.0,
        "eps": 665.0,
        "bvps": 3140.0,
        "pe": 5.8,
        "pbv": 1.23,
        "roe": 22.58,
        "der": 0.85,
        "npm": 28.5,
        "fcf": 25000000000000.0,
        "peg": 0.95,
        "f_score": 8,
        "z_score": 3.45,
        "source": "deterministic_test",
    }

    # Step 1: Evict Redis and do an initial fetch so a snapshot with the live hash exists in DB
    if r:
        await r.delete(f"cache:fundamental:idx:{ticker}")
    with patch.object(FundamentalScraperService, "fetch_idx_live_fundamental", new_callable=AsyncMock, return_value=mock_base):
        res1 = await svc.get_idx_fundamental(ticker)
    assert res1.ticker == ticker

    # Record snapshot count after initial live scrape is in DB
    async with async_session_factory() as session:
        count_stmt = select(func.count(FundamentalSnapshot.id)).where(
            FundamentalSnapshot.ticker == ticker,
            FundamentalSnapshot.market == market,
        )
        count_before = (await session.execute(count_stmt)).scalar() or 0
        assert count_before >= 1

    # Step 2: Evict L1 Redis cache to force the service to inspect L2 DB
    if r:
        await r.delete(f"cache:fundamental:idx:{ticker}")

    # Step 3: Re-call fundamental service with identical metrics (hash matches, deduplication triggers)
    with patch.object(FundamentalScraperService, "fetch_idx_live_fundamental", new_callable=AsyncMock, return_value=mock_base):
        res_second = await svc.get_idx_fundamental(ticker)
    assert res_second.ticker == ticker

    # Verify count did NOT increase
    async with async_session_factory() as session:
        count_after = (await session.execute(count_stmt)).scalar() or 0
        assert count_after == count_before  # Deduplication confirmed: zero duplicate rows!

    # Verify L1 Redis cache was re-populated
    if r:
        cached_val = await r.get(f"cache:fundamental:idx:{ticker}")
        assert cached_val is not None


@pytest.mark.asyncio
async def test_us_fundamental_db_persistence_with_peg():
    """
    Verifies that US equities (e.g. NVDA) snapshot is saved to PostgreSQL
    with peg_ratio properly stored.
    """
    svc = FundamentalAIService()
    r = await get_redis_client()
    ticker = "NVDA"
    market = "US"

    # Evict cache to ensure fresh scraping and DB persistence
    if r:
        await r.delete(f"cache:fundamental:us:{ticker}")

    res = await svc.get_us_fundamental(ticker)
    assert res.ticker == ticker
    assert res.peg_ratio > 0

    # Query PostgreSQL
    async with async_session_factory() as session:
        repo = FundamentalRepository(session)
        latest = await repo.get_latest_snapshot(ticker, market)
        assert latest is not None
        assert latest.ticker == ticker
        assert latest.market == market
        assert latest.peg_ratio is not None
        assert latest.peg_ratio > 0
        assert latest.recommendation in ["STRONG BUY AKUMULASI", "BUY", "HOLD WATCH", "AVOID"]


@pytest.mark.asyncio
async def test_offline_fallback_to_postgres_snapshot():
    """
    Simulates a complete network scraper failure and verifies that
    FundamentalScraperService loads the last-known verified snapshot
    from PostgreSQL instead of generic baseline.
    """
    svc = FundamentalAIService()
    r = await get_redis_client()
    ticker = "ASII"

    # Ensure ASII has a snapshot in DB first
    if r:
        await r.delete(f"cache:fundamental:idx:{ticker}")
    await svc.get_idx_fundamental(ticker)

    # Now mock network requests to fail
    with patch("httpx.AsyncClient.post", side_effect=Exception("Network Timeout")):
        with patch("httpx.AsyncClient.get", side_effect=Exception("Network Timeout")):
            fallback_data = await FundamentalScraperService.fetch_idx_live_fundamental(ticker)
            assert fallback_data is not None
            assert fallback_data["price"] > 0
            assert "PostgreSQL" in fallback_data.get("data_source", "")
