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


# --- Last known good history: survives provider outages, never invents data ---

DAY = 86400


def provider_history(env, bars=60, step=7 * DAY, last=None, source='cnbc_harmony_live', close=5000.0):
    last = last or int(time.time()) - 3 * DAY
    return env.schema.DailyHistoryResult(
        provider_symbol='^JKSE', source=source, fetched_at=time.time(), currency='IDR',
        timezone='Asia/Jakarta', availability='available', session_status='open',
        quote_price=close, quote_time=last,
        bars=[env.schema.DailyHistoryBar(time=last - step * (bars - 1 - i), open=close, high=close + 1,
                                         low=close - 1, close=close, completed=True) for i in range(bars)])


def outage(env, monkeypatch, postgres=None):
    """Both providers fail; returns the Yahoo mock so calls can be counted."""
    cls = env.data.MarketDataService
    failed = env.schema.DailyHistoryResult(provider_symbol='^JKSE', fetched_at=time.time(),
                                           reason='provider_rate_limited')
    yahoo = AsyncMock(return_value=failed)
    monkeypatch.setattr(cls, '_fetch_strict_yahoo', yahoo)
    monkeypatch.setattr(cls, '_fetch_secondary_strict_history', AsyncMock(return_value=None))
    monkeypatch.setattr(cls, '_build_pg_ssot_strict_history', AsyncMock(return_value=postgres))
    return yahoo


def forget_short_cache(env):
    """What an hour of outage plus a restart leaves behind: only the long-lived copy."""
    env.data.MarketDataService._strict_last.clear()
    env.data.MarketDataService._strict_miss.clear()
    for key in [k for k in env.storage if not k.startswith('market_history_lkg:')]:
        del env.storage[key]


async def save_from_provider(env, monkeypatch, result, interval='1wk', lookback='1y'):
    cls = env.data.MarketDataService
    monkeypatch.setattr(cls, '_fetch_strict_yahoo', AsyncMock(return_value=result))
    await cls._strict_history('IHSG', 'index', interval, lookback, force_refresh=True)


@pytest.mark.asyncio
async def test_saved_history_keeps_chart_during_outage(market_backend, monkeypatch):
    env = market_backend
    good = provider_history(env)
    await save_from_provider(env, monkeypatch, good)
    forget_short_cache(env)
    outage(env, monkeypatch)
    monkeypatch.setattr(env.data.MarketDataService, '_resolve_market_session_status',
                        staticmethod(lambda *args: 'closed'))
    chart = await env.data.MarketDataService.get_chart_data('IHSG', '1Y', interval='1W', strict_data=True)
    assert len(chart['points']) >= 40 and len(chart['candles']) == len(chart['points'])
    assert chart['availability'] == 'stale' and chart['reason'] == 'stale_cached_daily'
    assert chart['source'] == 'cnbc_harmony_live' and chart['as_of'] == good.quote_time
    assert chart['session_status'] == 'closed'


@pytest.mark.asyncio
async def test_saved_daily_history_serves_shorter_ranges(market_backend, monkeypatch):
    env = market_backend
    await save_from_provider(env, monkeypatch, provider_history(env, bars=500, step=DAY), '1d', '2y')
    forget_short_cache(env)
    outage(env, monkeypatch)
    chart = await env.data.MarketDataService.get_chart_data('IHSG', '1M', interval='1D', strict_data=True)
    assert 25 <= len(chart['points']) <= 40 and chart['availability'] == 'stale'


@pytest.mark.asyncio
async def test_condensed_daily_cache_does_not_hide_fuller_saved_history(market_backend, monkeypatch):
    env = market_backend
    cls = env.data.MarketDataService
    await save_from_provider(env, monkeypatch, provider_history(env))
    forget_short_cache(env)
    cls._strict_last['market_history:v1:index:^JKSE:1d:2y'] = provider_history(env, bars=35, step=21 * DAY)
    outage(env, monkeypatch)
    result = await cls._strict_history('IHSG', 'index', '1wk', '1y')
    assert len(result.bars) == 60 and result.availability == 'stale'


@pytest.mark.asyncio
async def test_outage_without_saved_history_keeps_postgres_fallback(market_backend, monkeypatch):
    env = market_backend
    quote = provider_history(env, bars=30, source='postgresql_ssot_last_scraped')
    outage(env, monkeypatch, postgres=quote)
    result = await env.data.MarketDataService._strict_history('IHSG', 'index', '1wk', '1y')
    assert result.source == 'postgresql_ssot_last_scraped'
    assert not [k for k in env.storage if k.startswith('market_history_lkg:')]


@pytest.mark.asyncio
async def test_intraday_outage_does_not_use_saved_daily_bars(market_backend, monkeypatch):
    env = market_backend
    await save_from_provider(env, monkeypatch, provider_history(env, bars=500, step=DAY), '1d', '2y')
    forget_short_cache(env)
    quote = provider_history(env, bars=1, source='postgresql_ssot_last_scraped')
    outage(env, monkeypatch, postgres=quote)
    result = await env.data.MarketDataService._strict_history('IHSG', 'index', '5m', '1d')
    assert result.source == 'postgresql_ssot_last_scraped'


@pytest.mark.asyncio
async def test_saved_history_rejects_short_older_or_unsourced_results(market_backend):
    env = market_backend
    save = env.data.MarketDataService._save_last_known_good
    args = ('index', '^JKSE', '1wk', '1y')
    now = int(time.time())
    assert not await save(*args, provider_history(env, bars=5))
    assert not await save(*args, provider_history(env, source='postgresql_ssot_last_scraped'))
    assert not await save('index', '^JKSE', '5m', '1d', provider_history(env))
    # CNBC condenses two years into ~35 bars; that must not replace real daily bars.
    assert not await save('index', '^JKSE', '1d', '2y', provider_history(env, bars=35))
    assert await save(*args, provider_history(env, last=now - DAY))
    assert not await save(*args, provider_history(env, last=now - 9 * DAY, close=4000.0))
    kept = await env.data.MarketDataService._load_last_known_good(*args)
    assert kept.bars[-1].close == 5000.0


@pytest.mark.asyncio
async def test_provider_recovery_replaces_saved_history(market_backend, monkeypatch):
    env = market_backend
    cls = env.data.MarketDataService
    await save_from_provider(env, monkeypatch, provider_history(env))
    forget_short_cache(env)
    outage(env, monkeypatch)
    assert (await cls._strict_history('IHSG', 'index', '1wk', '1y')).availability == 'stale'
    cls._strict_miss.clear()
    fresh = provider_history(env, last=int(time.time()) - DAY, close=5100.0)
    monkeypatch.setattr(cls, '_fetch_strict_yahoo', AsyncMock(return_value=fresh))
    result = await cls._strict_history('IHSG', 'index', '1wk', '1y')
    assert result.availability == 'available' and result.bars[-1].close == 5100.0
    saved = await cls._load_last_known_good('index', '^JKSE', '1wk', '1y')
    assert saved.bars[-1].close == 5100.0


@pytest.mark.asyncio
async def test_outage_is_remembered_so_providers_are_tried_once(market_backend, monkeypatch):
    import asyncio
    env = market_backend
    cls = env.data.MarketDataService
    yahoo = outage(env, monkeypatch)
    call = lambda **kw: cls._strict_history('IHSG', 'index', '1wk', '1y', **kw)
    await asyncio.gather(call(), call(), call())
    await call()
    assert yahoo.await_count == 1
    await call(force_refresh=True)
    assert yahoo.await_count == 2
    key, (at, result) = next(iter(cls._strict_miss.items()))
    cls._strict_miss[key] = (at - 61, result)
    await call()
    assert yahoo.await_count == 3


@pytest.mark.asyncio
async def test_hero_refresh_skips_recent_history_and_reports_failures(market_backend, monkeypatch):
    env = market_backend
    cls = env.data.MarketDataService
    sets = len(cls._HERO_HISTORY_SETS)
    await cls._save_last_known_good('index', '^JKSE', '1wk', '1y', provider_history(env))
    yahoo = outage(env, monkeypatch)
    summary = await cls.refresh_hero_history()
    assert summary == {'refreshed': 0, 'recent': 1, 'failed': 2 * sets - 1}
    assert yahoo.await_count == 2 * sets - 1


@pytest.mark.asyncio
async def test_cnbc_refusal_is_logged(market_backend, monkeypatch):
    import httpx
    env = market_backend
    client = AsyncMock()
    client.get.return_value = httpx.Response(403, request=httpx.Request('GET', 'https://fixture.invalid'))
    monkeypatch.setattr(env.data, 'get_http_client', lambda: client)
    log = Mock()
    monkeypatch.setattr(env.data, 'logger', log)
    assert await env.data.MarketDataService._fetch_cnbc_chart('IHSG', '1Y') is None
    assert '403' in log.warning.call_args.args[0] and 'IHSG' in log.warning.call_args.args[0]


@pytest.mark.asyncio
@pytest.mark.parametrize('failure', ['html', 'timeout'])
async def test_stooq_pauses_after_challenge_or_timeout(market_backend, monkeypatch, failure):
    import importlib.util
    from pathlib import Path
    import httpx
    path = Path(__file__).resolve().parents[1] / 'app/services/realtime_stream_service.py'
    spec = importlib.util.spec_from_file_location('stooq_under_test', path)
    stream = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stream)
    client = AsyncMock()
    if failure == 'html':
        client.get.return_value = httpx.Response(
            200, text='<!DOCTYPE html><html><body>This site requires JavaScript</body></html>',
            request=httpx.Request('GET', 'https://fixture.invalid'))
    else:
        client.get.side_effect = httpx.ReadTimeout('slow')
    monkeypatch.setattr(stream, 'get_http_client', lambda: client)
    assert await stream.fetch_stooq_historical_bars('SPX', '1Y') == []
    assert await stream.fetch_stooq_historical_bars('IHSG', '1Y') == []
    assert client.get.await_count == 1


def load_seed_script():
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / 'scripts/chart_history_seed.py'
    spec = importlib.util.spec_from_file_location('chart_history_seed', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def seed_entry(env, **overrides):
    result = provider_history(env, **overrides).model_dump()
    return {'symbol': 'IHSG', 'market': 'index', 'interval': '1wk', 'lookback': '1y', 'result': result}


def test_seed_accepts_real_provider_history(market_backend):
    entry = seed_entry(market_backend)
    assert len(load_seed_script().validate_entry(entry).bars) == 60


@pytest.mark.parametrize('damage', ['symbol', 'range', 'source', 'provider', 'price', 'order', 'short', 'future'])
def test_seed_rejects_bad_history(market_backend, damage):
    seed = load_seed_script()
    entry = seed_entry(market_backend)
    result = entry['result']
    if damage == 'symbol':
        entry['symbol'] = 'BBCA'
    elif damage == 'range':
        entry['lookback'] = '9y'
    elif damage == 'source':
        result['source'] = 'postgresql_ssot_last_scraped'
    elif damage == 'provider':
        result['provider_symbol'] = '^GSPC'
    elif damage == 'price':
        result['bars'][3]['close'] = 99999.0
    elif damage == 'order':
        result['bars'].reverse()
    elif damage == 'short':
        result['bars'] = result['bars'][-3:]
    elif damage == 'future':
        result['bars'][-1]['time'] = int(time.time()) + 10 * DAY
    with pytest.raises(ValueError):
        seed.validate_entry(entry)


@pytest.mark.asyncio
async def test_seed_import_writes_nothing_when_one_entry_is_bad(market_backend, tmp_path):
    import json
    env = market_backend
    bad = seed_entry(env)
    bad['result']['bars'][0]['close'] = 1.0
    path = tmp_path / 'seed.json'
    path.write_text(json.dumps({'version': 1, 'entries': [seed_entry(env), bad]}), encoding='utf-8')
    with pytest.raises(ValueError):
        await load_seed_script().import_history(path)
    assert env.storage == {}
