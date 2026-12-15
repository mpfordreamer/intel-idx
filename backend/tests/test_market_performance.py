"""Regression examples are fixture observations, not production market values."""

import time
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock

import pytest


def stamp(year, month, day, hour=12):
    return int(datetime(year, month, day, hour, tzinfo=timezone.utc).timestamp())


def history(env, bars, quote_price, quote_time, zone='UTC'):
    return env.schema.DailyHistoryResult(
        provider_symbol='FIXTURE', fetched_at=time.time(), timezone=zone,
        bars=[env.schema.DailyHistoryBar(time=t, close=c, open=c, high=c, low=c,
                                         completed=True) for t, c in bars],
        quote_price=quote_price, quote_time=quote_time, availability='available',
    )


def test_closed_quote_uses_previous_session_not_itself(market_backend):
    env = market_backend
    data = history(env, [(stamp(2026, 3, 27), 100), (stamp(2026, 3, 30), 110)],
                   110, stamp(2026, 3, 30, 20))
    result = env.overview.MarketOverviewService.build_performance(data)
    assert result['returns'].d1 == pytest.approx(10)
    assert result['sma50'] is None and result['sma200'] is None


def test_calendar_month_end_and_leap_year(market_backend):
    service = market_backend.overview.MarketOverviewService
    assert service._calendar_shift(date(2024, 3, 31), months=1) == date(2024, 2, 29)
    assert service._calendar_shift(date(2024, 2, 29), years=1) == date(2023, 2, 28)
    data = history(market_backend,
        [(stamp(2026, 2, 27), 80), (stamp(2026, 3, 24), 100), (stamp(2026, 3, 30), 110)],
        120, stamp(2026, 3, 31))
    values = service.build_performance(data)['returns']
    assert values.m1 == pytest.approx(50)
    assert values.w1 == pytest.approx(20)
    assert values.y1 is None


def test_session_timezone_not_utc_day(market_backend):
    data = history(market_backend,
        [(stamp(2026, 3, 27, 0), 90), (stamp(2026, 3, 30, 0), 100)],
        110, stamp(2026, 3, 30, 16), 'Asia/Tokyo')
    result = market_backend.overview.MarketOverviewService.build_performance(data)
    assert result['returns'].d1 == pytest.approx(10)


def test_missing_price_and_short_history_are_not_zero(market_backend):
    env = market_backend
    data = env.schema.DailyHistoryResult(provider_symbol='FIXTURE', fetched_at=time.time())
    values = env.overview.MarketOverviewService.build_performance(data)
    assert values['price'] is None
    assert all(v is None for v in values['returns'].model_dump().values())
    assert values['availability'] == 'unavailable'
    assert values['trend'] == 'unavailable'


def test_sma_counts_unique_completed_sessions(market_backend):
    data = history(market_backend,
                   [(stamp(2026, 3, 1), 100), (stamp(2026, 3, 1, 20), 101)] * 30,
                   110, stamp(2026, 3, 2))
    result = market_backend.overview.MarketOverviewService.build_performance(data)
    assert result['sma50'] is None


def test_return_overflow_is_missing_not_infinity(market_backend):
    data = history(market_backend, [(stamp(2026, 3, 27), 1e-308)],
                   1e308, stamp(2026, 3, 30))
    result = market_backend.overview.MarketOverviewService.build_performance(data)
    assert result['returns'].d1 is None
    assert result['missing_periods']['d1'] == 'nonfinite_return'


def test_nonfinite_schema_inputs_rejected(market_backend):
    with pytest.raises(ValueError):
        market_backend.schema.DailyHistoryBar(time=1, close=float('nan'))


@pytest.mark.asyncio
async def test_provider_unavailable_returns_nullable_forex_rows(market_backend, monkeypatch):
    env = market_backend
    monkeypatch.setattr(env.cache, 'is_chart_circuit_available', lambda: False)
    monkeypatch.setattr(env.data.MarketDataService, '_fetch_secondary_strict_history', AsyncMock(return_value=None))
    result = await env.overview.MarketOverviewService.get_forex_overview()
    assert result.availability == 'unavailable'
    assert len(result.rows) == len(env.overview.FOREX_INSTRUMENTS)
    assert all(row.price is None and row.range52w is None for row in result.rows)
    assert result.as_of is None


@pytest.mark.asyncio
async def test_index_cache_shared_and_return_copies(market_backend, monkeypatch):
    env = market_backend
    item = history(env, [(stamp(2026, 3, 27), 100)], 110, stamp(2026, 3, 30))
    fetch = AsyncMock(return_value={symbol: item for symbol, *_ in env.overview.INDEX_INSTRUMENTS})
    monkeypatch.setattr(env.overview.MarketOverviewService, '_histories', fetch)
    first = await env.overview.MarketOverviewService.get_indices_overview()
    first.rows[0].price = 999
    second = await env.overview.MarketOverviewService.get_indices_overview()
    assert second.rows[0].price == 110
    assert fetch.await_count == 1


@pytest.mark.asyncio
async def test_stale_history_preserves_fetch_and_quote_times(market_backend, monkeypatch):
    env = market_backend
    service = env.data.MarketDataService
    original = history(env, [(stamp(2025, 1, 2), 1.123456)], 1.123456, stamp(2025, 1, 2))
    original.fetched_at = 1
    key = 'market_history:v1:forex:EURUSD=X:1d:2y'
    service._strict_last[key] = original
    failed = env.schema.DailyHistoryResult(provider_symbol='EURUSD=X', fetched_at=time.time(),
                                          reason='provider_rate_limited')
    monkeypatch.setattr(service, '_fetch_strict_yahoo', AsyncMock(return_value=failed))
    monkeypatch.setattr(service, '_fetch_secondary_strict_history', AsyncMock(return_value=None))
    result = await service.get_daily_market_history('EUR/USD', 'forex', force_refresh=True)
    assert result.availability == 'stale'
    assert result.fetched_at == 1 and result.quote_time == original.quote_time
    assert original.availability == 'available'


@pytest.mark.asyncio
async def test_history_deadline_cancels_and_drains_tasks(market_backend, monkeypatch):
    import asyncio
    env = market_backend
    drained = []
    async def blocked(symbol, *args):
        try:
            await asyncio.Event().wait()
        finally:
            drained.append(symbol)
    async def immediate_deadline(tasks, timeout):
        await asyncio.sleep(0)
        return set(), set(tasks)
    monkeypatch.setattr(env.data.MarketDataService, 'get_daily_market_history', blocked)
    monkeypatch.setattr(env.overview.asyncio, 'wait', immediate_deadline)
    results = await env.overview.MarketOverviewService._histories(['A', 'B'], 'us', '3mo', False)
    assert set(drained) == {'A', 'B'}
    assert all(h.reason == 'history_deadline_exceeded' for h in results.values())


def empty_response(env, kind, market=None):
    common = dict(source='fixture', fetched_at=int(time.time()), availability='unavailable',
                  coverage=env.schema.MarketUniverseCoverage(universe='fixture'))
    if kind == 'indices':
        return env.schema.IndexOverviewResponse(rows=[], **common)
    if kind == 'forex':
        return env.schema.ForexOverviewResponse(rows=[], **common)
    return env.schema.StockMoversResponse(market=market, gainers=[], losers=[], **common)


@pytest.mark.asyncio
@pytest.mark.parametrize('path,kind,market', [
    ('/api/v1/idx/indices', 'indices', None), ('/api/v1/us/indices', 'indices', None),
    ('/api/v1/macro/forex', 'forex', None), ('/api/v1/idx/stocks/movers', 'movers', 'idx'),
    ('/api/v1/us/stocks/movers', 'movers', 'us'),
])
async def test_domain_routes_and_invalid_boolean(market_backend, monkeypatch, path, kind, market):
    import httpx
    env = market_backend
    method = {'indices': 'get_indices_overview', 'forex': 'get_forex_overview',
              'movers': 'get_stock_movers'}[kind]
    fetch = AsyncMock(return_value=empty_response(env, kind, market))
    monkeypatch.setattr(env.overview.MarketOverviewService, method, fetch)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=env.app), base_url='http://test') as client:
        response = await client.get(path)
        assert response.status_code == 200
        assert response.json()['availability'] == 'unavailable'
        assert fetch.await_count == 1
        if market:
            assert fetch.await_args.args == (market,)
        invalid = await client.get(path + '?force_refresh=not-a-boolean')
        assert invalid.status_code == 422
        assert fetch.await_count == 1


@pytest.mark.asyncio
async def test_unknown_namespace_and_invalid_chart_market(market_backend, monkeypatch):
    import httpx
    env = market_backend
    fetch = AsyncMock(side_effect=AssertionError('Chart service must not run'))
    monkeypatch.setattr(env.data.MarketDataService, 'get_chart_data', fetch)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=env.app), base_url='http://test') as client:
        assert (await client.get('/api/v1/not-a-market/stocks/movers')).status_code == 404
        assert (await client.get('/api/v1/macro/charts/EUR%2FUSD?market=bad&strict_data=true')).status_code == 422
    fetch.assert_not_awaited()


@pytest.mark.asyncio
async def test_unexpected_exception_is_sanitized(market_backend, monkeypatch):
    import httpx
    env = market_backend
    monkeypatch.setattr(env.overview.MarketOverviewService, 'get_indices_overview',
                        AsyncMock(side_effect=RuntimeError('internal diagnostic')))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=env.app), base_url='http://test') as client:
        response = await client.get('/api/v1/idx/indices')
        assert response.status_code == 500
        assert response.json() == {'detail': 'Market overview unavailable'}


def test_quote_without_history_is_partial_not_fabricated(market_backend):
    env = market_backend
    timestamp = stamp(2025, 1, 2)
    source = env.schema.DailyHistoryResult(
        provider_symbol='EURUSD=X', fetched_at=time.time(), quote_price=1.12345,
        quote_time=timestamp, timezone='UTC', availability='unavailable',
        reason='no_valid_source_bars',
    )
    result = env.overview.MarketOverviewService.build_performance(source)
    assert result['price'] == 1.12345 and result['as_of'] == timestamp
    assert result['availability'] == 'partial'
    assert result['returns'].d1 is None and result['sma50'] is None


@pytest.mark.asyncio
async def test_stale_envelope_updates_coalescing_version_without_renewing_time(market_backend):
    env = market_backend
    service = env.overview.MarketOverviewService
    row = env.schema.IndexPerformanceRow(
        symbol='SPX', provider_symbol='^GSPC', name='Fixture index', region='Americas',
        currency='USD', price=1.25, trend='unavailable', source='fixture',
        availability='available', as_of=1000,
    )
    original = env.schema.IndexOverviewResponse(
        rows=[row], source='fixture', fetched_at=1, as_of=1000, availability='available',
        coverage=env.schema.MarketUniverseCoverage(universe='fixture', expected=1,
                                                  received=1, complete=True),
    )
    service._cache['indices'] = original
    service._versions['indices'] = 3
    builder = AsyncMock(return_value=empty_response(env, 'indices'))
    result = await service._cached('indices', builder, True)
    assert result.availability == 'stale' and result.fetched_at == 1 and result.as_of == 1000
    assert service._versions['indices'] == 4
    assert service._cache['indices'].availability == 'stale'
    assert original.availability == 'available' and original.rows[0].availability == 'available'
