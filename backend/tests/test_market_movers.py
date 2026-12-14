"""Ranking and universe failures use isolated, explicitly fictional observations."""

import time
from unittest.mock import AsyncMock

import pytest


def stock(symbol, change, price=100):
    return dict(symbol=symbol, name=symbol, exchange='FIXTURE', currency='USD',
                price=price, change_pct=change, volume=0)


def wire_snapshot(env, monkeypatch, rows, market='idx', total=None):
    snapshot = env.schema.EquitySnapshotResult(market=market, fetched_at=int(time.time()),
        rows=rows, total=total, availability='available')
    fetch = AsyncMock(return_value=snapshot)
    monkeypatch.setattr(env.scraper.FundamentalScraperService, 'fetch_market_equity_snapshot', fetch)
    async def histories(symbols, *args):
        return {s: env.schema.DailyHistoryResult(provider_symbol=s, fetched_at=time.time(),
                                                reason='fixture_history_missing') for s in symbols}
    history = AsyncMock(side_effect=histories)
    monkeypatch.setattr(env.overview.MarketOverviewService, '_histories', history)
    return fetch, history


@pytest.mark.asyncio
async def test_idx_rank_entire_snapshot_stable_unrounded_no_padding(market_backend, monkeypatch):
    env = market_backend
    wire_snapshot(env, monkeypatch, [stock('BBB', 1.001), stock('AAA', 1.002),
        stock('DDD', -2), stock('CCC', -2), stock('FLAT', 0)], total=1000)
    result = await env.overview.MarketOverviewService.get_stock_movers('idx')
    assert [r.symbol for r in result.gainers] == ['AAA', 'BBB']
    assert [r.symbol for r in result.losers] == ['CCC', 'DDD']
    assert result.gainers[0].change_pct == 1.002
    assert result.coverage.received == 5 and not result.coverage.complete
    assert result.availability == 'partial'
    assert all(r.volume == 0 and r.sparkline == [] for r in result.gainers + result.losers)


@pytest.mark.asyncio
async def test_us_local_universe_known_class_share_alias(market_backend, monkeypatch):
    env = market_backend
    monkeypatch.setattr(env.overview.MarketOverviewService._us_universe,
                        'get_constituent_symbols', lambda: ['BRK.B', 'AAPL'])
    fetch, _ = wire_snapshot(env, monkeypatch,
        [stock('BRK-B', 3), stock('AAPL', -2), stock('OUTSIDE', 50)], 'us', total=3)
    result = await env.overview.MarketOverviewService.get_stock_movers('us')
    assert [r.symbol for r in result.gainers] == ['BRK.B']
    assert [r.symbol for r in result.losers] == ['AAPL']
    assert result.coverage.universe == 'sp500_local_csv'
    assert result.coverage.expected == 2 and result.coverage.received == 2
    assert fetch.await_args.args[1] == ['BRK.B', 'AAPL']


@pytest.mark.asyncio
async def test_top20_history_budget(market_backend, monkeypatch):
    env = market_backend
    rows = [stock(f'G{i:03}', i + 1) for i in range(30)]
    rows += [stock(f'L{i:03}', -i - 1) for i in range(30)]
    _, histories = wire_snapshot(env, monkeypatch, rows, total=60)
    result = await env.overview.MarketOverviewService.get_stock_movers('idx')
    assert len(result.gainers) == len(result.losers) == 10
    assert len(histories.await_args.args[0]) == 20


@pytest.mark.asyncio
async def test_invalid_snapshot_numbers_excluded(market_backend, monkeypatch):
    env = market_backend
    wire_snapshot(env, monkeypatch, [stock('NEG', 10, -1), stock('NAN', float('nan')),
        stock('GOOD', 1)], total=3)
    result = await env.overview.MarketOverviewService.get_stock_movers('idx')
    assert [r.symbol for r in result.gainers] == ['GOOD']
    assert result.coverage.received == 1


@pytest.mark.asyncio
async def test_flat_valid_universe_not_padded_or_provider_failure(market_backend, monkeypatch):
    env = market_backend
    wire_snapshot(env, monkeypatch, [stock('FLAT', 0)], total=1)
    result = await env.overview.MarketOverviewService.get_stock_movers('idx')
    assert result.gainers == result.losers == []
    assert result.availability == 'available'


@pytest.mark.asyncio
async def test_missing_csv_is_503_without_provider(market_backend, monkeypatch):
    import httpx
    env = market_backend
    fetch = AsyncMock(side_effect=AssertionError('Provider must not run without universe'))
    monkeypatch.setattr(env.scraper.FundamentalScraperService, 'fetch_market_equity_snapshot', fetch)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=env.app), base_url='http://test') as client:
        response = await client.get('/api/v1/us/stocks/movers')
        assert response.status_code == 503
    fetch.assert_not_awaited()


def test_empty_and_valid_fixture_csv(market_backend):
    env = market_backend
    env.us.CSV_PATH.write_text('Symbol,Security\n', encoding='utf-8')
    with pytest.raises(env.us.USUniverseUnavailableError):
        env.us.USStockService().get_constituent_symbols()
    env.us.CSV_PATH.write_text('Symbol,Security\nAAPL,Fixture A\nBRK.B,Fixture B\n', encoding='utf-8')
    assert env.us.USStockService().get_constituent_symbols() == ['AAPL', 'BRK.B']


@pytest.mark.asyncio
async def test_unknown_market_rejected(market_backend):
    with pytest.raises(ValueError):
        await market_backend.overview.MarketOverviewService.get_stock_movers('forex')


@pytest.mark.asyncio
async def test_snapshot_market_mismatch_not_mixed(market_backend, monkeypatch):
    env = market_backend
    wire_snapshot(env, monkeypatch, [stock('AAPL', 1)], 'us', total=1)
    with pytest.raises(RuntimeError, match='snapshot mismatch'):
        await env.overview.MarketOverviewService.get_stock_movers('idx')


@pytest.mark.asyncio
async def test_structured_scanner_preserves_total_zero_and_precision(market_backend, monkeypatch):
    import httpx
    env = market_backend
    response = httpx.Response(200, request=httpx.Request('POST', 'https://fixture.invalid/scan'),
        json={'totalCount': 1001, 'data': [{'s': 'IDX:FIXT',
              'd': ['FIXT', 'Fixture stock', 1.123456, 0.001234, 0, 'IDX', 'IDR']}]})
    client = AsyncMock()
    client.post.return_value = response
    monkeypatch.setattr(env.scraper, 'get_http_client', lambda: client)
    result = await env.scraper.FundamentalScraperService.fetch_market_equity_snapshot('idx')
    assert result.total == 1001
    assert result.rows[0]['price'] == 1.123456 and result.rows[0]['change_pct'] == 0.001234
    assert result.rows[0]['volume'] == 0 and result.as_of is None
    assert client.post.await_args.kwargs['json']['range'] == [0, 1000]


@pytest.mark.asyncio
async def test_scanner_failure_stale_snapshot_preserves_time(market_backend, monkeypatch):
    import httpx
    env = market_backend
    cls = env.scraper.FundamentalScraperService
    response = httpx.Response(200, request=httpx.Request('POST', 'https://fixture.invalid/scan'),
        json={'totalCount': 1, 'data': [{'s': 'IDX:FIXT', 'd': ['FIXT', 'Fixture', 100, 1, 0, 'IDX', 'IDR']}]})
    client = AsyncMock()
    client.post.return_value = response
    monkeypatch.setattr(env.scraper, 'get_http_client', lambda: client)
    first = await cls.fetch_market_equity_snapshot('idx')
    first.fetched_at = 1
    next(iter(cls._equity_snapshots.values())).fetched_at = 1
    client.post.side_effect = httpx.ConnectError('Fixture network failure')
    second = await cls.fetch_market_equity_snapshot('idx', force_refresh=True)
    assert second.availability == 'stale'
    assert second.fetched_at == 1
    assert second.rows == first.rows


@pytest.mark.asyncio
async def test_commodity_movers_reuses_broadcast_movement_ssot(market_backend, monkeypatch):
    import sys

    env = market_backend
    env.overview.MarketOverviewService._cache.clear()
    sector_cls = sys.modules["app.services.sector_service"].SectorIntelligenceService

    shared_snapshot = {
        "items": [
            {"name": "Emas", "symbol": "GC=F", "category": "Logam Mulia", "unit": "USD/oz", "price": 2650.0, "pct": 1.92},
            {"name": "Perak", "symbol": "SI=F", "category": "Logam Mulia", "unit": "USD/oz", "price": 30.0, "pct": -3.23},
            {"name": "CPO", "symbol": "FCPO.KL", "category": "Agrikultur", "unit": "USD/ton", "price": 4100.0, "pct": 0.0},
        ],
        "expected": 13,
        "fetched_at": int(time.time()),
    }
    monkeypatch.setattr(sector_cls, "get_live_commodities_movement_data", AsyncMock(return_value=shared_snapshot), raising=False)
    monkeypatch.setattr(sector_cls, "get_historical_snapshot_points", lambda name, limit=20: [2600.0, 2650.0] if name == "Emas" else [], raising=False)

    movers = await env.overview.MarketOverviewService.get_commodity_movers(force_refresh=True)

    assert [r.symbol for r in movers.gainers] == ["GC=F"]
    assert [r.symbol for r in movers.losers] == ["SI=F"]
    assert movers.gainers[0].change_pct == 1.92
    assert movers.losers[0].change_pct == -3.23
    assert len(movers.gainers[0].sparkline) == 2
    assert movers.source == "trading_economics_commodities_shared"
    assert movers.availability == "partial"


@pytest.mark.asyncio
async def test_commodity_movers_empty_snapshot_returns_unavailable(market_backend, monkeypatch):
    import sys

    env = market_backend
    env.overview.MarketOverviewService._cache.clear()
    sector_cls = sys.modules["app.services.sector_service"].SectorIntelligenceService

    empty_snapshot = {"items": [], "expected": 13, "fetched_at": int(time.time())}
    monkeypatch.setattr(sector_cls, "get_live_commodities_movement_data", AsyncMock(return_value=empty_snapshot), raising=False)

    movers = await env.overview.MarketOverviewService.get_commodity_movers(force_refresh=True)
    assert movers.gainers == []
    assert movers.losers == []
    assert movers.availability == "unavailable"
    assert movers.error == "commodity_snapshot_unavailable"
