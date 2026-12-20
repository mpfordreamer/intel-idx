"""Market comparisons computed from dated provider observations, never seeds."""

import asyncio
import calendar
import time
from datetime import date, datetime, timedelta
from typing import Any, Callable, Coroutine
from zoneinfo import ZoneInfo

from app.schemas.market_data_schema import (
    DailyHistoryResult, ForexOverviewResponse, ForexPerformanceRow, IndexOverviewResponse,
    IndexPerformanceRow, MarketMoverRow, MarketSeriesPoint, MarketUniverseCoverage,
    PerformanceReturns, Range52w, StockMoversResponse,
)
from app.services.fundamental_scraper import FundamentalScraperService
from app.services.market_data_service import MarketDataService, SYMBOL_MAP
from app.services.us_stock_service import USStockService
from app.utils.yahoo_rate_limiter import YahooRateLimiterAndCache, is_equity_weekend_closed

INDEX_INSTRUMENTS = (
    ('IHSG', 'Jakarta Composite', 'Asia', 'IDR'),
    ('SPX', 'S&P 500', 'Americas', 'USD'),
    ('IXIC', 'Nasdaq Composite', 'Americas', 'USD'),
    ('DJI', 'Dow Jones Industrial Average', 'Americas', 'USD'),
    ('RUT', 'Russell 2000', 'Americas', 'USD'),
    ('N225', 'Nikkei 225', 'Asia', 'JPY'),
    ('HSI', 'Hang Seng', 'Asia', 'HKD'),
    ('STI', 'Straits Times', 'Asia', 'SGD'),
    ('DAX', 'DAX', 'Europe', 'EUR'),
    ('FTSE', 'FTSE 100', 'Europe', 'GBP'),
    ('VIX', 'CBOE Volatility Index', 'Americas', 'USD'),
)
FOREX_INSTRUMENTS = (
    ('USD/IDR', 2), ('EUR/USD', 5), ('GBP/USD', 5), ('USD/JPY', 3),
    ('USD/CNY', 4), ('USD/KRW', 2), ('USD/HKD', 5), ('USD/SGD', 5),
    ('AUD/USD', 5), ('USD/CHF', 5),
)


class MarketOverviewService:
    _loop: asyncio.AbstractEventLoop | None = None
    _locks: dict[str, asyncio.Lock] = {}
    _cache: dict[str, Any] = {}
    _versions: dict[str, int] = {}
    _us_universe = USStockService()

    @staticmethod
    def _calendar_shift(day: date, months: int = 0, years: int = 0) -> date:
        month_index = day.year * 12 + day.month - 1 - months - years * 12
        year, month = divmod(month_index, 12)
        month += 1
        return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))

    @classmethod
    def build_performance(cls, history: DailyHistoryResult) -> dict[str, Any]:
        bars = sorted(history.bars, key=lambda b: b.time)
        completed = [b for b in bars if b.completed]
        if history.timezone:
            tz = ZoneInfo(history.timezone)
            by_session = {datetime.fromtimestamp(b.time, tz).date(): b for b in completed}
            completed = [by_session[d] for d in sorted(by_session)]
        quote_price, as_of = history.quote_price, history.quote_time
        if quote_price is None or as_of is None:
            quote_price = completed[-1].close if completed else None
            as_of = completed[-1].time if completed else None
        returns = PerformanceReturns()
        missing: dict[str, str] = {}
        sma50 = (MarketDataService._market_number(sum(b.close / 50 for b in completed[-50:]))
                 if len(completed) >= 50 else None)
        sma200 = (MarketDataService._market_number(sum(b.close / 200 for b in completed[-200:]))
                  if len(completed) >= 200 else None)
        if quote_price is not None and as_of is not None and history.timezone:
            tz = ZoneInfo(history.timezone)
            day = datetime.fromtimestamp(as_of, tz).date()
            sessions = {datetime.fromtimestamp(b.time, tz).date(): b.close for b in completed}
            anchors = {
                'w1': day - timedelta(days=7), 'm1': cls._calendar_shift(day, months=1),
                'm3': cls._calendar_shift(day, months=3), 'ytd': date(day.year, 1, 1) - timedelta(days=1),
                'y1': cls._calendar_shift(day, years=1),
            }
            previous_days = [d for d in sessions if d < day]
            baseline = sessions[max(previous_days)] if previous_days else None
            for period in ('d1', 'w1', 'm1', 'm3', 'ytd', 'y1'):
                if period != 'd1':
                    eligible = [d for d in sessions if d <= anchors[period]]
                    baseline = sessions[max(eligible)] if eligible else None
                if baseline is not None and baseline > 0:
                    value = MarketDataService._market_number(100 * (quote_price / baseline - 1))
                    setattr(returns, period, value)
                    if value is None:
                        missing[period] = 'nonfinite_return'
                else:
                    missing[period] = 'insufficient_completed_history'
        else:
            missing = {p: 'price_or_source_timezone_unavailable'
                       for p in ('d1', 'w1', 'm1', 'm3', 'ytd', 'y1')}
        trend = 'unavailable'
        if quote_price is not None and sma50 is not None and sma200 is not None and returns.m3 is not None:
            if quote_price > sma50 > sma200 and returns.m3 > 0:
                trend = 'strong_up'
            elif quote_price < sma50 < sma200 and returns.m3 < 0:
                trend = 'strong_down'
            elif quote_price > sma50 and returns.m3 > 0:
                trend = 'up'
            elif quote_price < sma50 and returns.m3 < 0:
                trend = 'down'
            else:
                trend = 'sideways'
        availability = history.availability
        if quote_price is None:
            availability = 'unavailable'
        elif availability == 'unavailable' or (availability == 'available' and missing):
            availability = 'partial'
        return {
            'price': quote_price, 'returns': returns, 'missing_periods': missing,
            'sma50': sma50, 'sma200': sma200, 'trend': trend, 'as_of': as_of,
            'history_as_of': bars[-1].time if bars else None, 'source': history.source,
            'availability': availability, 'session_status': history.session_status,
            'reason': history.reason, 'timezone': history.timezone,
        }

    @staticmethod
    def _sparkline(history: DailyHistoryResult, as_of: int | None) -> list[MarketSeriesPoint]:
        if not history.bars or as_of is None:
            return []
        cutoff = as_of - 30 * 86400
        return [MarketSeriesPoint(time=b.time, close=b.close)
                for b in history.bars if cutoff <= b.time <= as_of]

    @staticmethod
    def _range52w(history: DailyHistoryResult, price: float | None, as_of: int | None) -> Range52w | None:
        if not history.bars or as_of is None or price is None:
            return None
        cutoff = as_of - 52 * 7 * 86400
        if history.bars[0].time > cutoff:
            return None
        window = [b for b in history.bars if cutoff <= b.time <= as_of]
        if not window or any(b.high is None or b.low is None for b in window):
            return None
        low, high = min(b.low for b in window), max(b.high for b in window)
        position = max(0, min(100, 100 * ((price - low) / (high - low)))) if high > low else None
        return Range52w(low=low, high=high, position_pct=position)

    @classmethod
    async def _histories(cls, symbols: list[str], market: str, lookback: str,
                         force_refresh: bool) -> dict[str, DailyHistoryResult]:
        async def fetch(symbol: str) -> DailyHistoryResult:
            try:
                return await MarketDataService.get_daily_market_history(
                    symbol, market, lookback, force_refresh,
                )
            except (ValueError, RuntimeError):
                return DailyHistoryResult(provider_symbol=SYMBOL_MAP.get(symbol, symbol),
                                          fetched_at=time.time(), reason='history_unavailable')
        tasks = {symbol: asyncio.create_task(fetch(symbol)) for symbol in symbols}
        if not tasks:
            return {}
        results = {}
        try:
            _, pending = await asyncio.wait(tasks.values(), timeout=30)
            for symbol, task in tasks.items():
                if task.done() and not task.cancelled() and task.exception() is None:
                    results[symbol] = task.result()
                else:
                    results[symbol] = DailyHistoryResult(
                        provider_symbol=SYMBOL_MAP.get(symbol, symbol), fetched_at=time.time(),
                        reason='history_unavailable' if task.done() else 'history_deadline_exceeded',
                    )
            for task in pending:
                task.cancel()
        finally:
            for task in tasks.values():
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks.values(), return_exceptions=True)
        return results

    @staticmethod
    def _availability(rows: list[Any], complete: bool) -> str:
        good = [r for r in rows if r.availability != 'unavailable']
        if not good:
            return 'unavailable'
        if all(r.availability == 'stale' for r in good):
            return 'stale'
        if not complete or any(r.availability != 'available' for r in rows):
            return 'partial'
        return 'available'

    @staticmethod
    def _overview_model_for_key(key: str):
        if key == 'indices':
            return IndexOverviewResponse
        if key == 'forex':
            return ForexOverviewResponse
        return StockMoversResponse

    @classmethod
    async def _cached(cls, key: str, builder: Callable[[], Coroutine[Any, Any, Any]],
                      force_refresh: bool) -> Any:
        loop = asyncio.get_running_loop()
        if cls._loop is not loop:
            cls._loop, cls._locks = loop, {}
        model_cls = cls._overview_model_for_key(key)
        cache_key = f'overview:{key}'
        previous = cls._cache.get(key)
        stale_persisted = None
        version = cls._versions.get(key, 0)
        weekend_closed = is_equity_weekend_closed()
        ttl = (1800 if weekend_closed else 300) if previous and previous.availability == 'available' else (300 if weekend_closed else 60)
        if previous and not force_refresh and 0 <= time.time() - previous.fetched_at < ttl:
            return previous.model_copy(deep=True)
        if not force_refresh and previous is None:
            try:
                persisted = await YahooRateLimiterAndCache.get_cached(cache_key)
                if isinstance(persisted, dict):
                    restored = model_cls.model_validate(persisted)
                    restored_ttl = (1800 if weekend_closed else 300) if restored.availability == 'available' else (300 if weekend_closed else 60)
                    if 0 <= time.time() - restored.fetched_at < restored_ttl:
                        cls._cache[key] = restored
                        return restored.model_copy(deep=True)
                    stale_persisted = restored
            except Exception:
                stale_persisted = None
        async with cls._locks.setdefault(key, asyncio.Lock()):
            previous = cls._cache.get(key) or stale_persisted
            ttl = (1800 if weekend_closed else 300) if previous and previous.availability == 'available' else (300 if weekend_closed else 60)
            if previous and previous is cls._cache.get(key) and (cls._versions.get(key, 0) != version or (
                not force_refresh and 0 <= time.time() - previous.fetched_at < ttl
            )):
                return previous.model_copy(deep=True)
            response = await builder()
            if response.availability == 'unavailable' and previous and previous.availability != 'unavailable':
                response = previous.model_copy(deep=True, update={
                    'availability': 'stale', 'error': 'provider_unavailable',
                })
                rows = (response.rows if hasattr(response, 'rows')
                        else response.gainers + response.losers)
                for row in rows:
                    if row.availability != 'unavailable':
                        row.availability = 'stale'
                        row.reason = 'provider_unavailable'
            if response.availability != 'unavailable':
                cls._cache[key] = response
                cls._versions[key] = cls._versions.get(key, 0) + 1
                try:
                    await YahooRateLimiterAndCache.set_cached(cache_key, response.model_dump(), ttl_seconds=900)
                except Exception:
                    pass
            return response.model_copy(deep=True)

    @classmethod
    async def warmup_all_overviews(cls, force_refresh: bool = False) -> dict[str, str]:
        """Pre-warm market overview panels sequentially into Redis & SQLite to avoid burst rate limits."""
        targets = (
            ('indices', lambda: cls.get_indices_overview(force_refresh=force_refresh)),
            ('forex', lambda: cls.get_forex_overview(force_refresh=force_refresh)),
            ('movers:idx', lambda: cls.get_stock_movers('idx', force_refresh=force_refresh)),
            ('movers:us', lambda: cls.get_stock_movers('us', force_refresh=force_refresh)),
            ('movers:all', lambda: cls.get_commodity_movers(force_refresh=force_refresh)),
        )
        summary: dict[str, str] = {}
        for idx, (name, fn) in enumerate(targets):
            try:
                res = await fn()
                summary[name] = str(getattr(res, 'availability', 'unknown'))
            except Exception:
                summary[name] = 'error'
            if idx < len(targets) - 1:
                await asyncio.sleep(0.4)
        return summary

    @classmethod
    async def get_indices_overview(cls, force_refresh: bool = False) -> IndexOverviewResponse:
        async def build() -> IndexOverviewResponse:
            histories = await cls._histories([i[0] for i in INDEX_INSTRUMENTS], 'index', '2y', force_refresh)
            rows = []
            for symbol, name, region, currency in INDEX_INSTRUMENTS:
                history = histories[symbol]
                values = cls.build_performance(history)
                rows.append(IndexPerformanceRow(symbol=symbol, provider_symbol=SYMBOL_MAP[symbol],
                                                name=name, region=region, currency=history.currency or currency,
                                                **values))
            received = sum(row.price is not None for row in rows)
            coverage = MarketUniverseCoverage(universe='global_indices', expected=len(rows),
                received=received, complete=received == len(rows),
                missing_symbols=[r.symbol for r in rows if r.price is None])
            availability = cls._availability(rows, coverage.complete)
            return IndexOverviewResponse(rows=rows, source='yahoo_finance_v8',
                fetched_at=int(max(h.fetched_at for h in histories.values())),
                as_of=max((r.as_of for r in rows if r.as_of is not None), default=None),
                availability=availability, error='provider_unavailable' if not received else None,
                coverage=coverage)
        return await cls._cached('indices', build, force_refresh)

    @classmethod
    async def get_forex_overview(cls, force_refresh: bool = False) -> ForexOverviewResponse:
        async def build() -> ForexOverviewResponse:
            histories = await cls._histories([i[0] for i in FOREX_INSTRUMENTS], 'forex', '2y', force_refresh)
            rows = []
            for symbol, precision in FOREX_INSTRUMENTS:
                base, currency = symbol.split('/')
                history = histories[symbol]
                values = cls.build_performance(history)
                for unused in ('sma50', 'sma200', 'trend'):
                    values.pop(unused)
                rows.append(ForexPerformanceRow(symbol=symbol, provider_symbol=SYMBOL_MAP[symbol],
                    name=symbol, currency=currency, base_currency=base, quote_currency=currency,
                    precision=precision, sparkline=cls._sparkline(history, values['as_of']),
                    range52w=cls._range52w(history, values['price'], values['as_of']), **values))
            received = sum(row.price is not None for row in rows)
            coverage = MarketUniverseCoverage(universe='forex_pairs', expected=len(rows),
                received=received, complete=received == len(rows),
                missing_symbols=[r.symbol for r in rows if r.price is None])
            return ForexOverviewResponse(rows=rows, source='yahoo_finance_v8',
                fetched_at=int(max(h.fetched_at for h in histories.values())),
                as_of=max((r.as_of for r in rows if r.as_of is not None), default=None),
                availability=cls._availability(rows, coverage.complete),
                error='provider_unavailable' if not received else None, coverage=coverage)
        return await cls._cached('forex', build, force_refresh)

    @staticmethod
    def _rank_movers(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Sort verified positive gainers and negative losers into bounded top-10 lists."""
        gainers = sorted((v for v in rows if v['change_pct'] > 0), key=lambda v: (-v['change_pct'], v['symbol']))[:10]
        losers = sorted((v for v in rows if v['change_pct'] < 0), key=lambda v: (v['change_pct'], v['symbol']))[:10]
        return gainers, losers

    @classmethod
    def _assemble_movers_response(
        cls,
        *,
        market: str,
        gains: list[MarketMoverRow],
        losses: list[MarketMoverRow],
        coverage: MarketUniverseCoverage,
        eligible_count: int,
        source: str,
        fetched_at: int,
        as_of: int | None,
        error: str | None,
    ) -> StockMoversResponse:
        """Assemble StockMoversResponse consistently across equity and commodity markets."""
        quality = (
            cls._availability(gains + losses, coverage.complete) if gains or losses
            else 'available' if eligible_count and coverage.complete
            else 'partial' if eligible_count else 'unavailable'
        )
        return StockMoversResponse(
            market=market,
            gainers=gains,
            losers=losses,
            source=source,
            fetched_at=fetched_at,
            as_of=as_of,
            availability=quality,
            error=error,
            coverage=coverage,
        )

    @classmethod
    async def get_stock_movers(cls, market: str, force_refresh: bool = False) -> StockMoversResponse:
        if market not in ('idx', 'us'):
            raise ValueError('Unsupported equity market')
        symbols = cls._us_universe.get_constituent_symbols() if market == 'us' else None
        async def build() -> StockMoversResponse:
            snapshot = await FundamentalScraperService.fetch_market_equity_snapshot(
                market, symbols, force_refresh,
            )
            if snapshot.market != market:
                raise RuntimeError('Market snapshot mismatch')
            aliases = {alias: symbol for symbol in symbols or []
                       for alias in FundamentalScraperService._equity_aliases(symbol)}
            eligible: dict[str, dict] = {}
            for item in snapshot.rows:
                raw = str(item.get('symbol') or '').upper()
                price = MarketDataService._market_number(item.get('price'), positive=True)
                change = MarketDataService._market_number(item.get('change_pct'))
                symbol = aliases.get(raw) if market == 'us' else raw.removesuffix('.JK')
                if symbol and price is not None and change is not None:
                    volume = MarketDataService._market_number(item.get('volume'))
                    eligible.setdefault(symbol, {
                        'symbol': symbol, 'name': str(item.get('name') or symbol),
                        'exchange': str(item.get('exchange') or ''),
                        'currency': str(item.get('currency') or ('IDR' if market == 'idx' else 'USD')),
                        'price': price, 'change_pct': change,
                        'volume': volume if volume is not None and volume >= 0 else None,
                    })
            expected = len(symbols) if symbols is not None else snapshot.total
            coverage = MarketUniverseCoverage(
                universe='sp500_local_csv' if market == 'us' else 'idx_common_stocks',
                expected=expected, received=len(eligible),
                complete=expected is not None and len(eligible) >= expected,
                missing_symbols=sorted(set(symbols or []) - set(eligible)),
            )
            gainers, losers = cls._rank_movers(list(eligible.values()))
            histories = await cls._histories([v['symbol'] for v in gainers + losers], market,
                                            '3mo', force_refresh)
            def row(item: dict) -> MarketMoverRow:
                history = histories[item['symbol']]
                hist_as_of = history.bars[-1].time if history.bars else None
                quality = snapshot.availability
                if quality == 'available' and (not history.bars or snapshot.as_of is None):
                    quality = 'partial'
                return MarketMoverRow(**item, market=market, source=snapshot.source,
                    as_of=snapshot.as_of, history_as_of=hist_as_of,
                    availability=quality, reason=snapshot.reason or history.reason,
                    session_status='unknown',
                    sparkline=cls._sparkline(history, history.quote_time or hist_as_of))
            gains, losses = [row(v) for v in gainers], [row(v) for v in losers]
            return cls._assemble_movers_response(
                market=market,
                gains=gains,
                losses=losses,
                coverage=coverage,
                eligible_count=len(eligible),
                source=snapshot.source,
                fetched_at=snapshot.fetched_at,
                as_of=snapshot.as_of,
                error=snapshot.reason if not eligible else None,
            )
        return await cls._cached(f'movers:{market}', build, force_refresh)

    @classmethod
    async def get_commodity_movers(cls, force_refresh: bool = False) -> StockMoversResponse:
        """Build commodity Top Gainers & Losers from the same pipeline as Broadcast."""
        async def build() -> StockMoversResponse:
            from app.services.sector_service import SectorIntelligenceService

            snapshot = await SectorIntelligenceService.get_live_commodities_movement_data(
                force_refresh=force_refresh,
            )
            now = int(snapshot.get('fetched_at') or time.time())
            raw_items = snapshot.get('items', [])
            eligible: dict[str, dict] = {}
            missing_names: list[str] = []
            for item in raw_items:
                if not isinstance(item, dict):
                    continue
                sym = str(item.get('symbol') or '').upper().strip()
                name = str(item.get('name') or sym)
                price = MarketDataService._market_number(item.get('price'), positive=True)
                change = MarketDataService._market_number(item.get('pct'))
                if not sym or price is None or change is None:
                    if sym:
                        missing_names.append(sym)
                    continue
                hist_pts = SectorIntelligenceService.get_historical_snapshot_points(name, limit=20)
                if len(hist_pts) >= 2:
                    spark = [
                        MarketSeriesPoint(
                            time=now - ((len(hist_pts) - 1 - idx) * 86400),
                            close=float(val),
                        )
                        for idx, val in enumerate(hist_pts)
                        if MarketDataService._market_number(val, positive=True) is not None
                    ]
                else:
                    spark = []
                eligible[sym] = {
                    'symbol': sym,
                    'name': name,
                    'market': 'all',
                    'exchange': str(item.get('category') or 'Commodities'),
                    'currency': str(item.get('unit') or 'USD'),
                    'precision': 2 if price < 1000 else 1,
                    'price': round(price, 2) if price < 1000 else round(price, 1),
                    'change_pct': round(change, 2),
                    'volume': None,
                    'source': 'trading_economics_commodities_shared',
                    'as_of': now,
                    'history_as_of': spark[-1].time if spark else None,
                    'availability': 'available' if spark else 'partial',
                    'session_status': 'unknown',
                    'sparkline': spark,
                }
            expected = int(snapshot.get('expected') or len(raw_items))
            coverage = MarketUniverseCoverage(
                universe='benchmark_commodities',
                expected=expected,
                received=len(eligible),
                complete=expected > 0 and len(eligible) >= expected,
                missing_symbols=sorted(missing_names),
            )
            gainers, losers = cls._rank_movers(list(eligible.values()))
            gains = [MarketMoverRow(**v) for v in gainers]
            losses = [MarketMoverRow(**v) for v in losers]
            as_of = max((r.as_of for r in gains + losses if r.as_of is not None), default=now if eligible else None)
            return cls._assemble_movers_response(
                market='all',
                gains=gains,
                losses=losses,
                coverage=coverage,
                eligible_count=len(eligible),
                source='trading_economics_commodities_shared',
                fetched_at=now,
                as_of=as_of,
                error=None if eligible else 'commodity_snapshot_unavailable',
            )
        return await cls._cached('movers:all', build, force_refresh)
