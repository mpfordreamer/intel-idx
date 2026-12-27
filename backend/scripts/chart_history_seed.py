"""
chart_history_seed.py: move real IHSG and S&P 500 history from a PC to a server the providers block.

Run from backend/:
  python -m scripts.chart_history_seed export --out FILE   (where Yahoo Finance answers)
  python -m scripts.chart_history_seed import --in FILE    (inside the backend container)
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

SOURCES = ('yahoo_finance_v8', 'cnbc_harmony_live')


def validate_entry(entry: dict[str, Any]):
    """Return the parsed history, or raise ValueError when it is not usable provider data."""
    from app.schemas.market_data_schema import DailyHistoryResult
    from app.services.market_data_service import MarketDataService as Market

    symbol, market = entry.get('symbol'), entry.get('market')
    interval, lookback = entry.get('interval'), entry.get('lookback')
    label = f'{symbol} {interval}:{lookback}'
    if (symbol, market) not in Market._HERO_HISTORY_SYMBOLS:
        raise ValueError(f'{label}: symbol not allowed')
    if (interval, lookback) not in Market._HERO_HISTORY_SETS:
        raise ValueError(f'{label}: range not allowed')
    result = DailyHistoryResult.model_validate(entry.get('result'))
    if result.source not in SOURCES:
        raise ValueError(f'{label}: source {result.source!r} not allowed')
    if result.provider_symbol != Market._strict_symbol(symbol, market):
        raise ValueError(f'{label}: history belongs to {result.provider_symbol!r}')
    if len(result.bars) < Market._lkg_min_bars(interval, lookback):
        raise ValueError(f'{label}: only {len(result.bars)} bars')
    times = [bar.time for bar in result.bars]
    if any(later <= earlier for earlier, later in zip(times, times[1:])):
        raise ValueError(f'{label}: dates out of order')
    if times[-1] > time.time() + 60:
        raise ValueError(f'{label}: date in the future')
    for bar in result.bars:
        for price in (bar.open, bar.high, bar.low, bar.close):
            if price is not None and not Market._is_within_price_bounds(symbol, price):
                raise ValueError(f'{label}: price {price} out of bounds')
    return result


async def export_history(path: Path) -> None:
    from app.services.market_data_service import MarketDataService as Market

    entries = []
    for symbol, market in Market._HERO_HISTORY_SYMBOLS:
        provider_symbol = Market._strict_symbol(symbol, market)
        for interval, lookback in Market._HERO_HISTORY_SETS:
            result = await Market._fetch_strict_yahoo(provider_symbol, market, interval, lookback)
            if not result.bars:
                result = await Market._fetch_secondary_strict_history(
                    symbol, provider_symbol, market, interval, lookback) or result
            entry = {'symbol': symbol, 'market': market, 'interval': interval, 'lookback': lookback,
                     'result': result.model_dump()}
            # Early January has too few year-to-date bars; the server cuts them from 1d:2y instead.
            if lookback == 'ytd' and 0 < len(result.bars) < Market._lkg_min_bars(interval, lookback):
                print(f'{symbol} {interval}:{lookback}: skipped, only {len(result.bars)} bars')
                continue
            validate_entry(entry)
            entries.append(entry)
            last = time.strftime('%Y-%m-%d', time.gmtime(result.bars[-1].time))
            print(f'{symbol} {interval}:{lookback}: {len(result.bars)} bars to {last} from {result.source}')
    path.write_text(json.dumps({'version': 1, 'entries': entries}), encoding='utf-8')
    print(f'Wrote {len(entries)} histories to {path}')


async def import_history(path: Path) -> None:
    from app.services.market_data_service import MarketDataService as Market
    from app.utils.yahoo_rate_limiter import YahooRateLimiterAndCache as Cache

    entries = json.loads(path.read_text(encoding='utf-8')).get('entries') or []
    if not entries:
        raise ValueError('No histories in file')
    checked = [(entry, validate_entry(entry)) for entry in entries]
    for entry, result in checked:
        args = (entry['market'], result.provider_symbol, entry['interval'], entry['lookback'])
        label = f"{entry['symbol']} {entry['interval']}:{entry['lookback']}"
        if not await Market._save_last_known_good(*args, result):
            print(f'{label}: kept newer saved history')
            continue
        # The cache hides write errors, so confirm the copy that survives a restart.
        stored, _, _ = await asyncio.to_thread(
            Cache._sqlite_get_sync, Market._lkg_key(*args), int(time.time()))
        if not stored or len(stored['bars']) != len(result.bars):
            raise RuntimeError(f'{label}: not saved to disk')
        print(f'{label}: saved {len(result.bars)} bars')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('export').add_argument('--out', type=Path, required=True)
    commands.add_parser('import').add_argument('--in', dest='source', type=Path, required=True)
    args = parser.parse_args()
    try:
        asyncio.run(export_history(args.out) if args.command == 'export' else import_history(args.source))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'Failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
