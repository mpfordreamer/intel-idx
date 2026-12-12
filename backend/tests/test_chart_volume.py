"""Source semantics and aggregation are tested without starting the application."""

import time
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest


def yahoo_payload(symbol='FIXT', volume=0, instrument='EQUITY'):
    ts = int(datetime(2025, 1, 2, 12, tzinfo=timezone.utc).timestamp())
    return {'meta': {'symbol': symbol, 'instrumentType': instrument, 'currency': 'USD',
                    'exchangeTimezoneName': 'UTC', 'regularMarketPrice': 1.123456789,
                    'regularMarketTime': ts + 3600,
                    'currentTradingPeriod': {'regular': {'start': ts, 'end': ts + 7200}}},
            'timestamp': [ts], 'indicators': {'quote': [{'open': [1.1], 'high': [1.2],
                'low': [1.0], 'close': [1.123456789], 'volume': [volume]}]}}


def test_source_precision_zero_and_missing_volume(market_backend):
    cls = market_backend.data.MarketDataService
    zero = cls._parse_strict_yahoo(yahoo_payload(), 'FIXT', 'us')
    missing = cls._parse_strict_yahoo(yahoo_payload(volume=None), 'FIXT', 'us')
    assert zero.bars[0].close == 1.123456789
    assert zero.bars[0].volume == 0 and missing.bars[0].volume is None
    assert zero.volume_kind == 'traded' and zero.volume_unit == 'shares'


def test_forex_zero_does_not_establish_tick_volume(market_backend):
    cls = market_backend.data.MarketDataService
    result = cls._parse_strict_yahoo(yahoo_payload('EURUSD=X', 0, 'CURRENCY'),
                                     'EURUSD=X', 'forex')
    assert result.bars[0].volume is None
    assert result.volume_kind == 'unavailable' and result.volume_unit is None


def test_index_volume_unavailable_and_futures_contracts(market_backend):
    cls = market_backend.data.MarketDataService
    index = cls._parse_strict_yahoo(yahoo_payload('^GSPC', 100, 'INDEX'), '^GSPC', 'index')
    future = cls._parse_strict_yahoo(yahoo_payload('GC=F', 100, 'FUTURE'), 'GC=F', 'us')
    assert index.volume_kind == 'unavailable' and index.bars[0].volume is None
    assert future.volume_unit == 'contracts'


def test_missing_ohlc_not_reconstructed_and_symbol_mismatch(market_backend):
    cls = market_backend.data.MarketDataService
    payload = yahoo_payload()
    payload['indicators']['quote'][0]['high'] = [None]
    result = cls._parse_strict_yahoo(payload, 'FIXT', 'us')
    assert result.bars[0].high is None
    mismatch = cls._parse_strict_yahoo(payload, 'OTHER', 'us')
    assert not mismatch.bars and mismatch.reason == 'provider_symbol_mismatch'


def test_incomplete_daily_bar_not_used_as_completed(market_backend, monkeypatch):
    cls = market_backend.data.MarketDataService
    payload = yahoo_payload()
    ts = payload['timestamp'][0]
    monkeypatch.setattr(market_backend.data, 'time', SimpleNamespace(time=lambda: ts + 1800))
    result = cls._parse_strict_yahoo(payload, 'FIXT', 'us')
    assert result.session_status == 'open' and not result.bars[0].completed


def bars(count=8):
    return [{'time': 1700000000 + i * 60, 'open': 100 + i, 'high': 102 + i,
             'low': 99 + i, 'close': 101 + i, 'volume': i + 1} for i in range(count)]


def test_cap_contiguous_bars_preserves_full_volume_and_window(market_backend):
    original = bars()
    result = market_backend.data.MarketDataService._bucket_and_cap_candles(original, max_bars=2)
    assert len(result) == 2
    assert sum(b['volume'] for b in result) == sum(b['volume'] for b in original)
    assert sum(b['source_bar_count'] for b in result) == len(original)
    assert result[0]['time'] == original[0]['time']
    assert result[-1]['end_time'] == original[-1]['time']
    assert result[0]['open'] == original[0]['open']
    assert result[-1]['close'] == original[-1]['close']


def test_missing_volume_propagates_and_zero_is_real(market_backend):
    original = bars(3)
    original[0]['volume'], original[1]['volume'] = 0, None
    result = market_backend.data.MarketDataService._bucket_and_cap_candles(original, max_bars=1)
    assert result[0]['volume'] is None
    original[1]['volume'] = 0
    result = market_backend.data.MarketDataService._bucket_and_cap_candles(original, max_bars=1)
    assert result[0]['volume'] == original[2]['volume']


def test_volume_points_validate_values_and_preserve_windows(market_backend):
    cls = market_backend.data.MarketDataService
    volumes = [0, None, -1, float('nan'), float('inf'), float('-inf'),
               True, False, 'invalid', 12.5, '7.5']
    original = [{'time': 1000 + i, 'volume': volume, 'end_time': 2000 + i,
                 'source_bar_count': 3} for i, volume in enumerate(volumes)]
    result = cls._build_volume_points(original)
    assert [p['volume'] for p in result] == [0, None, None, None, None, None,
                                           None, None, None, 12.5, 7.5]
    assert [p['time'] for p in result] == [b['time'] for b in original]
    assert [p['end_time'] for p in result] == [b['end_time'] for b in original]
    assert all(p['source_bar_count'] == 3 for p in result)
    assert all(set(p) == {'time', 'volume', 'end_time', 'source_bar_count'} for p in result)
    assert original[2]['volume'] == -1
    assert cls._build_volume_points([]) == []


def test_volume_points_reject_invalid_times_and_window_metadata(market_backend):
    cls = market_backend.data.MarketDataService
    invalid_times = [None, 0, -1, float('nan'), float('inf'), True, False, 'invalid']
    assert cls._build_volume_points([{'time': ts, 'volume': 10} for ts in invalid_times]) == []
    invalid_ends = [None, 0, -1, 999, float('nan'), float('inf'), True, 'invalid']
    invalid_counts = [None, 0, -1, 1.5, float('nan'), float('inf'), True, 'invalid']
    result = cls._build_volume_points([
        {'time': 1000, 'end_time': end, 'source_bar_count': count}
        for end, count in zip(invalid_ends, invalid_counts)
    ])
    assert result == [{'time': 1000, 'volume': None}] * len(invalid_ends)
    assert cls._build_volume_points([{'time': 1.5, 'volume': 0}]) == [
        {'time': 1.5, 'volume': 0},
    ]


@pytest.mark.asyncio
async def test_strict_empty_skips_all_legacy_fallbacks(market_backend, monkeypatch):
    env = market_backend
    cls = env.data.MarketDataService
    empty = env.schema.DailyHistoryResult(provider_symbol='^JKSE', fetched_at=time.time())
    monkeypatch.setattr(cls, '_strict_history', AsyncMock(return_value=empty))
    legacy = AsyncMock(side_effect=AssertionError('Legacy fallback must not run'))
    monkeypatch.setattr(cls, '_get_raw_chart_data', legacy)
    result = await cls.get_chart_data('IHSG', '1M', market='index', strict_data=True)
    assert result['points'] == result['candles'] == result['volume_points'] == []
    assert result['current_price'] is result['min_val'] is result['max_val'] is None
    assert result['volume_kind'] == 'unavailable' and result['as_of'] is None
    legacy.assert_not_awaited()


@pytest.mark.asyncio
async def test_default_chart_contract_unchanged(market_backend, monkeypatch):
    cls = market_backend.data.MarketDataService
    payload = {'status': 'success', 'source': 'legacy-fixture', 'points': [1, 2]}
    fetch = AsyncMock(return_value=payload)
    monkeypatch.setattr(cls, '_get_raw_chart_data', fetch)
    monkeypatch.setattr(cls, 'compute_fear_greed_badge', AsyncMock(return_value=None))
    strict = AsyncMock(side_effect=AssertionError('Strict path must not run'))
    monkeypatch.setattr(cls, '_get_strict_chart_data', strict)
    result = await cls.get_chart_data('SPX', '1M')
    assert result is payload
    assert 'volume_points' not in result
    fetch.assert_awaited_once_with(ticker='SPX', timeframe='1M', interval=None)
    strict.assert_not_awaited()


@pytest.mark.asyncio
async def test_close_only_strict_chart_no_fake_candles(market_backend, monkeypatch):
    env = market_backend
    data = env.schema.DailyHistoryResult(provider_symbol='EURUSD=X', fetched_at=time.time(),
        currency='USD', availability='available',
        bars=[env.schema.DailyHistoryBar(time=1000, close=1.123456789)])
    monkeypatch.setattr(env.data.MarketDataService, '_strict_history', AsyncMock(return_value=data))
    result = await env.data.MarketDataService.get_chart_data('EUR/USD', '1M',
                                                           market='forex', strict_data=True)
    assert result['points'] == [1.123456789] and result['candles'] == []
    assert result['current_price'] == 1.123456789
    assert result['volume_points'] == [{'time': 1000, 'volume': None}]
    assert result['volume_kind'] == 'unavailable' and result['volume_unit'] is None


@pytest.mark.asyncio
@pytest.mark.parametrize('missing_ohlc', ['all', 'one'])
async def test_close_only_stock_retains_real_volume_without_synthetic_ohlc(
    market_backend, monkeypatch, missing_ohlc,
):
    cls = market_backend.data.MarketDataService
    payload = yahoo_payload(volume=125.25)
    ts = payload['timestamp'][0]
    payload['timestamp'] = [ts, ts + 60]
    fields = payload['indicators']['quote'][0]
    fields.update(open=[1.1, 1.1], high=[1.2, 1.2], low=[1.0, 1.0],
                  close=[1.123456789, 1.15], volume=[125.25, 0])
    if missing_ohlc == 'all':
        fields.update(open=[None, None], high=[None, None], low=[None, None])
    else:
        fields['high'][1] = None
    history = cls._parse_strict_yahoo(payload, 'FIXT', 'us')
    monkeypatch.setattr(cls, '_strict_history', AsyncMock(return_value=history))
    result = await cls.get_chart_data('FIXT', '1M', interval='5m', market='us', strict_data=True)
    assert result['candles'] == []
    assert result['points'] == fields['close'] and result['timestamps'] == payload['timestamp']
    assert result['volume_points'] == [{'time': ts, 'volume': 125.25},
                                       {'time': ts + 60, 'volume': 0}]
    assert result['volume_kind'] == 'traded' and result['volume_unit'] == 'shares'
    assert result['volume_source'] == 'FIXT' and result['source'] == history.source
    assert result['volume_reason'] is None and result['availability'] == history.availability
    assert result['aggregated_for_display'] is False
    assert result['current_price'] == history.quote_price
    assert result['min_val'] == min(fields['close']) and result['max_val'] == max(fields['close'])


@pytest.mark.asyncio
@pytest.mark.parametrize('volumes,expected,kind,reason', [
    ([0, None], [0, None], 'traded', 'partial_volume_coverage'),
    ([0, 0], [0, 0], 'traded', None),
    ([None, None], [None, None], 'unavailable', 'source_volume_unavailable'),
    ([25, -1, float('nan'), float('inf'), True, 'invalid'],
     [25, None, None, None, None, None], 'traded', 'partial_volume_coverage'),
    ([-1, float('nan')], [None, None], 'unavailable', 'source_volume_unavailable'),
])
async def test_close_only_stock_reports_partial_or_unavailable_volume(
    market_backend, monkeypatch, volumes, expected, kind, reason,
):
    cls = market_backend.data.MarketDataService
    payload = yahoo_payload(symbol='FIXT.JK')
    ts = payload['timestamp'][0]
    payload['timestamp'] = [ts + i * 60 for i in range(len(volumes))]
    payload['indicators']['quote'][0] = {'close': [1.123456789] * len(volumes), 'volume': volumes}
    history = cls._parse_strict_yahoo(payload, 'FIXT.JK', 'idx')
    monkeypatch.setattr(cls, '_strict_history', AsyncMock(return_value=history))
    result = await cls.get_chart_data('FIXT', '1M', market='idx', strict_data=True)
    assert result['candles'] == []
    assert [p['volume'] for p in result['volume_points']] == expected
    assert [p['time'] for p in result['volume_points']] == result['timestamps']
    assert result['points'] == [b.close for b in history.bars]
    assert result['volume_kind'] == kind and result['volume_reason'] == reason
    assert result['volume_unit'] == 'shares' and result['volume_source'] == 'FIXT.JK'


@pytest.mark.asyncio
@pytest.mark.parametrize('symbol,provider,market,instrument', [
    ('EUR/USD', 'EURUSD=X', 'forex', 'CURRENCY'),
    ('SPX', '^GSPC', 'index', 'INDEX'),
])
async def test_strict_unknown_units_never_promote_yahoo_volume(
    market_backend, monkeypatch, symbol, provider, market, instrument,
):
    cls = market_backend.data.MarketDataService
    history = cls._parse_strict_yahoo(yahoo_payload(provider, 100, instrument), provider, market)
    monkeypatch.setattr(cls, '_strict_history', AsyncMock(return_value=history))
    result = await cls.get_chart_data(symbol, '1M', market=market, strict_data=True)
    assert result['candles'] and result['volume_points']
    assert all(p['volume'] is None for p in result['volume_points'])
    assert result['volume_kind'] == 'unavailable' and result['volume_unit'] is None
    assert result['volume_source'] == provider
    assert result['volume_reason'] == 'source_volume_unavailable'


@pytest.mark.asyncio
@pytest.mark.parametrize('symbol,unit,pair', [('BTC', 'BTC', 'BTCUSDT'), ('XAU', 'PAXG', 'PAXGUSDT')])
async def test_binance_volume_uses_actual_base_asset(market_backend, monkeypatch, symbol, unit, pair):
    cls = market_backend.data.MarketDataService
    fetch = AsyncMock(return_value={'source': 'binance_klines', 'candles': bars(5)})
    monkeypatch.setattr(cls, '_fetch_binance_klines', fetch)
    result = await cls.get_chart_data(symbol, '1D', strict_data=True)
    assert result['volume_unit'] == unit and result['volume_source'] == pair
    assert result['volume_kind'] == 'traded'
    assert sum(c['volume'] for c in result['candles']) == 15
    assert result['volume_points'] == [
        {key: c[key] for key in ('time', 'volume', 'end_time', 'source_bar_count')}
        for c in result['candles']
    ]


@pytest.mark.asyncio
async def test_binance_preserves_preaggregated_metadata_and_quote_unit(market_backend, monkeypatch):
    cls = market_backend.data.MarketDataService
    bar = {**bars(1)[0], 'end_time': 1700000120, 'source_bar_count': 3}
    monkeypatch.setattr(cls, '_fetch_binance_klines', AsyncMock(return_value={
        'source': 'binance_klines', 'candles': [bar],
    }))
    result = await cls.get_chart_data('XAU', '1M', strict_data=True)
    assert result['currency'] == 'USDT'
    assert result['aggregated_for_display'] is True
    assert result['as_of'] == bar['end_time']
    assert result['candles'][0]['source_bar_count'] == 3
    assert result['candles'][0]['end_time'] == bar['end_time']
    assert result['volume_points'] == [{key: bar[key] for key in (
        'time', 'volume', 'end_time', 'source_bar_count',
    )}]


@pytest.mark.asyncio
@pytest.mark.parametrize('source', ['yahoo', 'binance'])
@pytest.mark.parametrize('count,interval,expected_count', [(10, '5m', 2), (361, None, 121)])
async def test_strict_volume_points_follow_final_aggregated_candles(
    market_backend, monkeypatch, source, count, interval, expected_count,
):
    env = market_backend
    cls = env.data.MarketDataService
    original = [{**bar, 'time': 1700000100 + i * 60} for i, bar in enumerate(bars(count))]
    if source == 'binance':
        monkeypatch.setattr(cls, '_fetch_binance_klines', AsyncMock(return_value={
            'source': 'binance_klines', 'candles': original,
        }))
        result = await cls.get_chart_data('BTC', '1M', interval=interval, strict_data=True)
    else:
        history = env.schema.DailyHistoryResult(provider_symbol='FIXT', fetched_at=time.time(),
            bars=[env.schema.DailyHistoryBar(**bar) for bar in original],
            availability='available', volume_kind='traded', volume_unit='shares')
        monkeypatch.setattr(cls, '_strict_history', AsyncMock(return_value=history))
        result = await cls.get_chart_data('FIXT', '1M', interval=interval,
                                          market='us', strict_data=True)
    volume_points = result['volume_points']
    assert len(volume_points) == len(result['candles']) == expected_count
    assert volume_points == [{key: c[key] for key in (
        'time', 'volume', 'end_time', 'source_bar_count',
    )} for c in result['candles']]
    assert [p['time'] for p in volume_points] == result['timestamps']
    assert result['points'] == [c['close'] for c in result['candles']]
    assert sum(p['volume'] for p in volume_points) == sum(b['volume'] for b in original)
    assert sum(p['source_bar_count'] for p in volume_points) == count
    assert volume_points[0]['time'] == original[0]['time']
    assert volume_points[-1]['end_time'] == original[-1]['time']
    assert result['aggregated_for_display'] is True
    assert result['volume_kind'] == 'traded' and result['volume_reason'] is None


@pytest.mark.asyncio
@pytest.mark.parametrize('volumes,expected,kind,reason', [
    ([0, None, -1, float('nan')], [0, None, None, None], 'traded', 'partial_volume_coverage'),
    ([0, 0], [0, 0], 'traded', None),
    ([None, -1], [None, None], 'unavailable', 'source_volume_unavailable'),
])
async def test_binance_volume_points_report_partial_or_unavailable_coverage(
    market_backend, monkeypatch, volumes, expected, kind, reason,
):
    cls = market_backend.data.MarketDataService
    original = [{**bar, 'volume': volume} for bar, volume in zip(bars(len(volumes)), volumes)]
    monkeypatch.setattr(cls, '_fetch_binance_klines', AsyncMock(return_value={
        'source': 'binance_klines', 'candles': original,
    }))
    result = await cls.get_chart_data('BTC', '1M', strict_data=True)
    assert [p['volume'] for p in result['volume_points']] == expected
    assert [p['time'] for p in result['volume_points']] == result['timestamps']
    assert result['volume_kind'] == kind and result['volume_reason'] == reason
    assert result['volume_unit'] == 'BTC' and result['volume_source'] == 'BTCUSDT'
    assert result['availability'] == 'available' and result['reason'] is None


@pytest.mark.asyncio
async def test_us_four_character_symbol_never_idx_suffix(market_backend, monkeypatch):
    env = market_backend
    data = env.schema.DailyHistoryResult(provider_symbol='NVDA', fetched_at=time.time(),
        bars=[env.schema.DailyHistoryBar(time=1, close=100)], availability='available')
    fetch = AsyncMock(return_value=data)
    monkeypatch.setattr(env.data.MarketDataService, '_fetch_strict_yahoo', fetch)
    await env.data.MarketDataService.get_daily_market_history('NVDA', 'us')
    assert fetch.await_args.args[0] == 'NVDA'
    assert 'market_history:v1:us:NVDA:1d:2y' in env.storage
    assert env.data.MarketDataService._strict_symbol('BRK.B', 'us') == 'BRK-B'


@pytest.mark.asyncio
async def test_rate_limit_stops_mirror_attempts(market_backend, monkeypatch):
    import httpx
    env = market_backend
    client = AsyncMock()
    client.get.return_value = httpx.Response(429, request=httpx.Request('GET', 'https://fixture.invalid'))
    monkeypatch.setattr(env.data, 'get_http_client', lambda: client)
    breaker = Mock()
    monkeypatch.setattr(env.cache, 'record_chart_429', breaker)
    result = await env.data.MarketDataService._fetch_strict_yahoo('EURUSD=X', 'forex', '1d', '2y')
    assert result.availability == 'unavailable' and result.reason == 'provider_rate_limited'
    assert client.get.await_count == breaker.call_count == 1
