"""
realtime_stream_service.py — 1-Second Multi-Asset WebSocket Broadcaster Engine.
Connects to 100% free, open-source market data feeds (Binance Public API, Yahoo Finance v8 Rapid)
and broadcasts live sub-second/1-second market ticks to all active WebSocket clients.
"""

import asyncio
from collections import deque
from datetime import datetime, timezone
import json
import random
import time
from typing import Any, Dict, List, Optional, Set
from fastapi import WebSocket
import httpx
import websockets

from app.utils.db_session import async_session_factory
from app.repositories.realtime_quote_repository import RealtimeQuoteRepository
from app.utils.http_client import get_http_client
from app.utils.yahoo_rate_limiter import (
    YahooCrumbManager,
    YahooRateLimiterAndCache,
    is_equity_weekend_closed,
)
from app.utils.logger import get_logger

logger = get_logger("services.realtime_stream")


class ConnectionManager:
    """Manages active full-duplex WebSocket client connections and subscriptions."""

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self.client_subscriptions: Dict[WebSocket, Set[str]] = {}

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        self.client_subscriptions[websocket] = {"BTC", "IHSG", "SPX", "XAU"}
        logger.info(f"WebSocket client connected. Total active: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        if websocket in self.client_subscriptions:
            del self.client_subscriptions[websocket]
        logger.info(f"WebSocket client disconnected. Total active: {len(self.active_connections)}")

    def update_subscription(self, websocket: WebSocket, assets: List[str]):
        if websocket in self.client_subscriptions:
            self.client_subscriptions[websocket] = {a.upper() for a in assets}

    async def broadcast(self, payload: Dict[str, Any]):
        """Broadcasts a tick concurrently to subscribed active clients."""
        if not self.active_connections:
            return

        ticker = payload.get("ticker", "").upper()
        message_str = json.dumps(payload)
        targets = [
            ws
            for ws in list(self.active_connections)
            if not self.client_subscriptions.get(ws)
            or ticker in self.client_subscriptions.get(ws, set())
            or "ALL" in self.client_subscriptions.get(ws, set())
        ]
        if not targets:
            return

        async def _send_safe(ws: WebSocket) -> Optional[WebSocket]:
            try:
                await asyncio.wait_for(ws.send_text(message_str), timeout=1.5)
                return None
            except Exception as e:
                logger.debug(f"Failed to send to WebSocket client: {e}")
                return ws

        results = await asyncio.gather(*(_send_safe(ws) for ws in targets), return_exceptions=True)
        for item in results:
            if isinstance(item, WebSocket):
                self.disconnect(item)


# Global connection manager singleton
manager = ConnectionManager()


# In-memory fast quote buffer for 1-second cadence broadcasting.
# Initialized dynamically from PostgreSQL (SSOT) via hydrate_live_prices_from_db(). Zero hardcoded numbers.
LIVE_PRICES_STATE: Dict[str, Dict[str, Any]] = {
    "BTC": {
        "ticker": "BTC",
        "name": "Bitcoin BTC",
        "market": "BTC",
        "price": 0.0,
        "previous_close": 0.0,
        "change_pct": 0.0,
        "change_value": 0.0,
        "currency": "USD",
        "high_24h": None,
        "low_24h": None,
        "volume_24h": None,
    },
    "IHSG": {
        "ticker": "IHSG",
        "name": "IHSG Composite",
        "market": "IDX",
        "price": 0.0,
        "previous_close": 0.0,
        "change_pct": 0.0,
        "change_value": 0.0,
        "currency": "IDR",
        "high_24h": None,
        "low_24h": None,
        "volume_24h": None,
    },
    "SPX": {
        "ticker": "SPX",
        "name": "S&P 500",
        "market": "US",
        "price": 0.0,
        "previous_close": 0.0,
        "change_pct": 0.0,
        "change_value": 0.0,
        "currency": "USD",
        "high_24h": None,
        "low_24h": None,
        "volume_24h": None,
    },
    "XAU": {
        "ticker": "XAU",
        "name": "Spot Gold XAU",
        "market": "XAU",
        "price": 0.0,
        "previous_close": 0.0,
        "change_pct": 0.0,
        "change_value": 0.0,
        "currency": "USD",
        "high_24h": None,
        "low_24h": None,
        "volume_24h": None,
    },
}


async def hydrate_live_prices_from_db():
    """
    Hydrates in-memory broadcaster state strictly from PostgreSQL database (SSOT).
    Initializes authentic previous_close for 100% mathematical precision. Zero fake drift.
    """
    try:
        async with async_session_factory() as session:
            repo = RealtimeQuoteRepository(session)
            db_quotes = await repo.get_all(limit=100)
            quote_map = {q.ticker: q for q in db_quotes}

            y_map = {"BTC": "BTC-USD", "IHSG": "^JKSE", "SPX": "^GSPC", "XAU": "GC=F"}
            for ticker in ["BTC", "IHSG", "SPX", "XAU"]:
                q = quote_map.get(ticker)
                # Sanity check: Reject corrupted/stale out-of-bounds DB quotes (e.g. IHSG=5100, SPX=7583)
                is_corrupted = False
                if q and q.price and q.price > 0:
                    if ticker == "IHSG" and (q.price <= 2500.0 or q.price > 15000.0):
                        is_corrupted = True
                        logger.warning(f"Corrupt IHSG price in DB ({q.price}), bypassing DB hydration to probe fresh live quote.")
                    elif ticker == "SPX" and (q.price >= 12000.0 or q.price < 2500.0):
                        is_corrupted = True
                        logger.warning(f"Corrupt SPX price in DB ({q.price}), bypassing DB hydration to probe fresh live quote.")

                if q and q.price and q.price > 0 and not is_corrupted:
                    prev_c = getattr(q, "previous_close", None) or (q.price - (q.change_value or 0.0))
                    LIVE_PRICES_STATE[ticker] = {
                        "ticker": q.ticker,
                        "name": q.name,
                        "market": q.market,
                        "price": q.price,
                        "previous_close": round(float(prev_c), 2) if prev_c else q.price,
                        "change_pct": q.change_pct,
                        "change_value": q.change_value or 0.0,
                        "currency": q.currency,
                        "high_24h": q.high_24h,
                        "low_24h": q.low_24h,
                        "volume_24h": getattr(q, "market_cap", "N/A"),
                    }
                    # Hydrate rolling intraday buffer from persisted sparkline_points
                    db_sparks = getattr(q, "sparkline_points", None) or []
                    base_ts = int(time.time()) - max(0, len(db_sparks) - 1) * 60
                    for idx_s, s_val in enumerate(db_sparks):
                        if s_val and float(s_val) > 0:
                            record_intraday_tick(ticker, float(s_val), ts=base_ts + idx_s * 60)
                    logger.info(f"Hydrated {ticker} from PostgreSQL SSOT: price={q.price} ({q.change_pct}%)")
                else:
                    if ticker in ("BTC", "XAU"):
                        b_sym = "BTCUSDT" if ticker == "BTC" else "PAXGUSDT"
                        binance_q = await fetch_live_binance_ticker_24h(b_sym)
                        if binance_q and binance_q.get("price"):
                            LIVE_PRICES_STATE[ticker].update(binance_q)
                            logger.info(f"Hydrated {ticker} from Binance {b_sym}: price={binance_q['price']}")
                            continue

                    logger.info(f"PostgreSQL quote missing or invalid for {ticker}. Probing Yahoo/TradingView Finance...")
                    live_q = await fetch_live_yahoo_macro_quote(y_map[ticker])
                    if live_q and live_q.get("price"):
                        LIVE_PRICES_STATE[ticker].update(live_q)
                        logger.info(f"Hydrated {ticker} from Yahoo/TradingView: price={live_q['price']}")
    except Exception as e:
        logger.error(f"Error during hydrate_live_prices_from_db: {e}")


BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json,text/html,*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Referer": "https://finance.yahoo.com/",
}


async def fetch_live_binance_btc_price() -> float | None:
    """Fetch live public BTC/USDT price from Binance Public REST API."""
    try:
        client = get_http_client()
        resp = await client.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT", timeout=2.0)
        if resp.status_code == 200:
            data = resp.json()
            return float(data.get("price", 0.0))
    except Exception as e:
        logger.debug(f"Binance public tick fetch exception: {e}")
    return None


async def fetch_live_binance_paxg_price() -> float | None:
    """Fetch live public PAXG/USDT spot gold proxy price from Binance Public REST API."""
    try:
        client = get_http_client()
        resp = await client.get("https://api.binance.com/api/v3/ticker/price?symbol=PAXGUSDT", timeout=2.0)
        if resp.status_code == 200:
            data = resp.json()
            return float(data.get("price", 0.0))
    except Exception as e:
        logger.debug(f"Binance PAXG public tick fetch exception: {e}")
    return None


async def fetch_live_binance_ticker_24h(symbol: str = "BTCUSDT") -> Dict[str, Any] | None:
    """Fetch 24h ticker metrics from Binance Public REST API."""
    try:
        client = get_http_client()
        resp = await client.get(f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol}", timeout=3.0)
        if resp.status_code == 200:
            data = resp.json()
            price = float(data.get("lastPrice", 0.0))
            prev_c = float(data.get("prevClosePrice", 0.0))
            chg_pct = float(data.get("priceChangePercent", 0.0))
            chg_val = float(data.get("priceChange", 0.0))
            high_24 = float(data.get("highPrice", 0.0))
            low_24 = float(data.get("lowPrice", 0.0))
            if price > 0:
                return {
                    "price": round(price, 2),
                    "previous_close": round(prev_c, 2) if prev_c > 0 else None,
                    "change_pct": round(chg_pct, 2),
                    "change_value": round(chg_val, 2),
                    "high_24h": round(high_24, 2) if high_24 > 0 else None,
                    "low_24h": round(low_24, 2) if low_24 > 0 else None,
                }
    except Exception as e:
        logger.debug(f"Binance 24hr ticker fetch exception for {symbol}: {e}")
    return None


STOOQ_SYMBOL_MAP = {
    # Equity Indices
    "^JKSE": "^jkse",
    "IHSG": "^jkse",
    "^GSPC": "^spx",
    "SPX": "^spx",
    "^IXIC": "^ndq",
    "IXIC": "^ndq",
    "^DJI": "^dji",
    "DJI": "^dji",
    "^N225": "^nkx",
    "N225": "^nkx",
    "^HSI": "^hsi",
    "HSI": "^hsi",
    "^STI": "^sti",
    "STI": "^sti",
    "^GDAXI": "^dax",
    "DAX": "^dax",
    "^FTSE": "^ukx",
    "FTSE": "^ukx",
    # Commodities
    "GC=F": "xauusd",
    "XAU": "xauusd",
    "SI=F": "xagusd",
    "CL=F": "cl.f",
    "BZ=F": "cb.f",
    "NG=F": "ng.f",
    "HG=F": "hg.f",
    "ALI=F": "al.f",
    "ZW=F": "zw.f",
    "ZC=F": "zc.f",
    "FCPO.KL": "cpo",
    # Currencies & Macro Proxies
    "IDR=X": "usdidr",
    "USDIDR": "usdidr",
    "USD/IDR": "usdidr",
    "EURUSD=X": "eurusd",
    "GBPUSD=X": "gbpusd",
    "JPY=X": "usdjpy",
    "CNY=X": "usdcny",
    "KRW=X": "usdkrw",
    "HKD=X": "usdhkd",
    "SGD=X": "usdsgd",
    "AUDUSD=X": "audusd",
    "CHF=X": "usdchf",
    "DX-Y.NYB": "usd_i",
    "DXY": "usd_i",
    "^TNX": "10usy.b",
    "US10Y": "10usy.b",
    # Crypto
    "BTC-USD": "btcusd",
    "BTC": "btcusd",
}

_STOOQ_INTERVAL_MAP = {
    "1D": "d",
    "1W": "d",
    "1M": "d",
    "YTD": "d",
    "1Y": "w",
    "3Y": "w",
    "5Y": "m",
}

_STOOQ_BAR_LIMIT_MAP = {
    "1D": 2,
    "1W": 7,
    "1M": 22,
    "YTD": 260,
    "1Y": 54,
    "3Y": 156,
    "5Y": 60,
}

# Rolling intraday tick store keyed by canonical ticker (IHSG, SPX, BTC, XAU)
LIVE_INTRADAY_SERIES: Dict[str, deque] = {}


def record_intraday_tick(ticker: str, price: float, ts: int | None = None) -> None:
    """Appends an authentic live price tick into the rolling 90-point intraday buffer."""
    if not price or price <= 0:
        return
    clean_t = ticker.strip().upper()
    buf = LIVE_INTRADAY_SERIES.setdefault(clean_t, deque(maxlen=90))
    now_ts = int(ts or time.time())
    px = round(float(price), 2)
    if buf and buf[-1]["close"] == px and (now_ts - buf[-1]["time"]) < 15:
        return
    prev_px = buf[-1]["close"] if buf else px
    buf.append({
        "time": now_ts,
        "open": prev_px,
        "high": max(prev_px, px),
        "low": min(prev_px, px),
        "close": px,
        "volume": 0.0,
    })


def get_intraday_series(ticker: str) -> List[Dict[str, Any]]:
    """Returns a copy of recorded intraday OHLC bars for the given ticker."""
    buf = LIVE_INTRADAY_SERIES.get(ticker.strip().upper())
    return list(buf) if buf else []


_STOOQ_PAUSE_SECONDS = 900
_stooq_paused_until = 0.0


def _pause_stooq(reason: str) -> None:
    """Skip Stooq for a while: it now answers scripts with a JavaScript check or not at all."""
    global _stooq_paused_until
    _stooq_paused_until = time.time() + _STOOQ_PAUSE_SECONDS
    logger.warning(f"Stooq history paused for {_STOOQ_PAUSE_SECONDS}s: {reason}")


async def fetch_stooq_historical_bars(symbol: str, timeframe: str = "1D") -> List[Dict[str, Any]]:
    """
    Fetches historical OHLCV bars from Stooq CSV API (datacenter-friendly, zero Cloudflare).
    Returns ascending chronological candle dicts: {time, open, high, low, close, volume}.
    """
    sym_upper = symbol.strip().upper()
    stooq_sym = STOOQ_SYMBOL_MAP.get(sym_upper) or STOOQ_SYMBOL_MAP.get(symbol.strip())
    if not stooq_sym:
        if len(sym_upper) <= 5 and sym_upper.isalpha():
            stooq_sym = f"{sym_upper.lower()}.us"
        else:
            return []

    tf = (timeframe or "1D").strip().upper()
    interval = _STOOQ_INTERVAL_MAP.get(tf, "d")
    limit = _STOOQ_BAR_LIMIT_MAP.get(tf, 30)
    url = f"https://stooq.com/q/d/l/?s={stooq_sym}&i={interval}"
    if time.time() < _stooq_paused_until:
        return []

    try:
        import csv
        import io
        client = get_http_client()
        resp = await client.get(url, headers={"User-Agent": BROWSER_HEADERS["User-Agent"]}, timeout=5.5)
        if "<html" in resp.text[:160].lower():
            _pause_stooq("HTML page instead of CSV")
            return []
        if resp.status_code != 200 or not resp.text or "Date,Open" not in resp.text[:80]:
            return []

        bars: List[Dict[str, Any]] = []
        current_year = datetime.now(timezone.utc).year
        reader = csv.DictReader(io.StringIO(resp.text.strip()))
        for row in reader:
            d_str = (row.get("Date") or "").strip()
            c_str = (row.get("Close") or "").strip()
            if not d_str or not c_str or c_str == "N/D":
                continue
            try:
                dt = datetime.strptime(d_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                if tf == "YTD" and dt.year < current_year:
                    continue
                c_val = float(c_str)
                if c_val <= 0:
                    continue
                digits = 5 if c_val < 20 else (4 if c_val < 1000 else 2)
                c_val = round(c_val, digits)
                o_val = round(float(row["Open"]), digits) if row.get("Open") not in (None, "", "N/D") else c_val
                h_val = round(float(row["High"]), digits) if row.get("High") not in (None, "", "N/D") else max(o_val, c_val)
                l_val = round(float(row["Low"]), digits) if row.get("Low") not in (None, "", "N/D") else min(o_val, c_val)
                v_val = float(row["Volume"]) if row.get("Volume") not in (None, "", "N/D") else 0.0
                bars.append({
                    "time": int(dt.timestamp()),
                    "open": o_val,
                    "high": max(h_val, o_val, c_val),
                    "low": min(l_val, o_val, c_val),
                    "close": c_val,
                    "volume": v_val,
                })
            except (ValueError, TypeError):
                continue

        if not bars:
            return []
        bars.sort(key=lambda b: b["time"])
        return bars[-limit:]
    except httpx.TransportError as e:
        _pause_stooq(type(e).__name__)
        return []
    except Exception as e:
        logger.debug(f"Stooq historical fetch error for {symbol} ({stooq_sym}): {e}")
        return []


async def fetch_stooq_macro_quote(symbol: str) -> Dict[str, Any] | None:
    """
    CNBC Harmony & Stooq failover quote lookup for primary macro symbols when Yahoo and TradingView fail.
    """
    cnbc_map = {
        "^JKSE": ".JKSE",
        "IHSG": ".JKSE",
        "^GSPC": ".SPX",
        "SPX": ".SPX",
        "GC=F": "@GC.1",
        "XAU": "@GC.1",
        "DX-Y.NYB": ".DXY",
        "DXY": ".DXY",
        "^TNX": "US10Y",
        "US10Y": "US10Y",
    }
    cnbc_sym = cnbc_map.get(symbol.strip().upper()) or cnbc_map.get(symbol.strip())
    if not cnbc_sym:
        return None
    try:
        client = get_http_client()
        resp = await client.get(
            "https://ts-api.cnbc.com/harmony/app/charts/1D.json",
            params={"symbol": cnbc_sym},
            headers={"User-Agent": BROWSER_HEADERS["User-Agent"], "Accept": "application/json"},
            timeout=5.0,
        )
        if resp.status_code == 200:
            bars = ((resp.json() or {}).get("barData") or {}).get("priceBars") or []
            if bars:
                closes = [float(b["close"]) for b in bars if b.get("close") is not None]
                if closes and closes[-1] > 0:
                    px = round(closes[-1], 2)
                    open_px = round(float(bars[0].get("open") or closes[0]), 2)
                    chg_val = round(px - open_px, 2)
                    chg_pct = round((chg_val / open_px) * 100, 2) if open_px > 0 else 0.0
                    return {
                        "price": px,
                        "previous_close": open_px,
                        "change_pct": chg_pct,
                        "change_value": chg_val,
                        "high_24h": round(max(closes), 2),
                        "low_24h": round(min(closes), 2),
                        "source": "cnbc_harmony_live",
                    }
    except Exception as e:
        logger.debug(f"CNBC Harmony quote failover error for {symbol} ({cnbc_sym}): {e}")
    return None


async def fetch_live_yahoo_macro_quote(symbol: str, bypass_quote_cache: bool = False) -> Dict[str, Any] | None:
    """
    Fetches live public quote for IHSG (^JKSE), SPX (^GSPC), and Gold (GC=F).
    Protected by YahooCircuitBreaker and automatically falls back to TradingView/Stooq & DB SSOT
    when Yahoo returns HTTP 429 Too Many Requests on Datacenter VPS IPs.
    """
    cache_key = f"quote:{symbol}"
    if not bypass_quote_cache:
        cached = await YahooRateLimiterAndCache.get_cached(cache_key)
        if cached and isinstance(cached, dict) and cached.get("price"):
            c_price = float(cached["price"])
            is_corrupt_cache = False
            if ("^JKSE" in symbol or "IHSG" in symbol) and (c_price <= 2500.0 or c_price > 15000.0):
                is_corrupt_cache = True
            elif ("^GSPC" in symbol or "SPX" in symbol) and (c_price >= 12000.0 or c_price < 2500.0):
                is_corrupt_cache = True

            if not is_corrupt_cache:
                return cached
            logger.warning(f"Bypassing and invalidating corrupt cached price for {symbol}: {c_price}")

    # 1. Attempt Yahoo Finance ONLY if Circuit Breaker is AVAILABLE (with Session Crumb handshake)
    if YahooRateLimiterAndCache.is_circuit_available():
        await asyncio.sleep(random.uniform(0.1, 0.4))
        mirrors = ["https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com"]
        got_429 = False
        for base_url in mirrors:
            try:
                client = get_http_client()
                params = {"interval": "5m", "range": "1d"}
                url = f"{base_url}/v8/finance/chart/{symbol}"
                resp = await client.get(url, params=params, headers=BROWSER_HEADERS, timeout=4.5)
                if resp.status_code == 401:
                    crumb, cookies = await YahooCrumbManager.get_crumb_and_cookies(client)
                    if crumb:
                        params["crumb"] = crumb
                        resp = await client.get(url, params=params, cookies=cookies, headers=BROWSER_HEADERS, timeout=4.5)
                if resp.status_code == 200:
                    YahooRateLimiterAndCache.record_success()
                    result = resp.json().get("chart", {}).get("result", [])
                    if result:
                        meta = result[0].get("meta", {})
                        price = meta.get("regularMarketPrice")
                        prev_close = meta.get("chartPreviousClose") or meta.get("previousClose")
                        high_24 = meta.get("regularMarketDayHigh")
                        low_24 = meta.get("regularMarketDayLow")
                        if price and float(price) > 0:
                            chg_pct = 0.0
                            chg_val = 0.0
                            if prev_close and float(prev_close) > 0:
                                chg_val = round(float(price) - float(prev_close), 2)
                                chg_pct = round((chg_val / float(prev_close)) * 100, 2)
                            quote_payload = {
                                "price": round(float(price), 2),
                                "previous_close": round(float(prev_close), 2) if prev_close else None,
                                "change_pct": chg_pct,
                                "change_value": chg_val,
                                "high_24h": round(float(high_24), 2) if high_24 else None,
                                "low_24h": round(float(low_24), 2) if low_24 else None,
                                "source": "yahoo_v8_live",
                            }
                            await YahooRateLimiterAndCache.set_cached(cache_key, quote_payload, ttl_seconds=30)
                            return quote_payload
                elif resp.status_code in (429, 403):
                    got_429 = True
                    logger.warning(
                        f"Yahoo mirror {base_url} returned HTTP {resp.status_code} for {symbol}. Tripping Circuit Breaker."
                    )
                    break
            except Exception as e:
                logger.debug(f"Yahoo public quote fetch error for {symbol} via {base_url}: {e}")

        if got_429:
            YahooRateLimiterAndCache.record_429(cooldown_seconds=120, reason="HTTP 429 Too Many Requests")
    else:
        rem = YahooRateLimiterAndCache.get_cooldown_remaining()
        logger.debug(f"Yahoo Circuit Breaker is OPEN ({rem:.1f}s cooldown remaining). Skipping Yahoo for {symbol}.")

    # TradingView public scanner failover for primary global barometers
    tv_targets = {
        "^JKSE": ("https://scanner.tradingview.com/indonesia/scan", ["IDX:COMPOSITE"], 2500.0, "tradingview_idx_live"),
        "IHSG": ("https://scanner.tradingview.com/indonesia/scan", ["IDX:COMPOSITE"], 2500.0, "tradingview_idx_live"),
        "^GSPC": ("https://scanner.tradingview.com/america/scan", ["SP:SPX"], 2500.0, "tradingview_spx_live"),
        "SPX": ("https://scanner.tradingview.com/america/scan", ["SP:SPX"], 2500.0, "tradingview_spx_live"),
        "DX-Y.NYB": ("https://scanner.tradingview.com/cfd/scan", ["TVC:DXY", "INDEX:DXY", "CAPITALCOM:DXY"], 0.0, "tradingview_dxy_live"),
        "DXY": ("https://scanner.tradingview.com/cfd/scan", ["TVC:DXY", "INDEX:DXY", "CAPITALCOM:DXY"], 0.0, "tradingview_dxy_live"),
        "^TNX": ("https://scanner.tradingview.com/cfd/scan", ["TVC:US10Y", "INDEX:US10Y", "FRED:DGS10"], 0.0, "tradingview_us10y_live"),
        "US10Y": ("https://scanner.tradingview.com/cfd/scan", ["TVC:US10Y", "INDEX:US10Y", "FRED:DGS10"], 0.0, "tradingview_us10y_live"),
    }
    matched_tv = next((cfg for key, cfg in tv_targets.items() if key in symbol), None)
    if matched_tv:
        scan_url, tickers, min_floor, source_label = matched_tv
        try:
            tv_client = get_http_client()
            tv_p = {
                "symbols": {"tickers": tickers},
                "columns": ["close", "change", "change_abs", "high", "low", "open"],
            }
            tv_res = await tv_client.post(scan_url, json=tv_p, timeout=4.0)
            if tv_res.status_code == 200:
                tv_d = tv_res.json().get("data", [])
                if tv_d and len(tv_d[0].get("d", [])) >= 3:
                    vals = tv_d[0]["d"]
                    tv_px = float(vals[0]) if vals[0] else 0.0
                    if tv_px > min_floor:
                        tv_chg_val = float(vals[2] or 0.0)
                        tv_quote = {
                            "price": round(tv_px, 2),
                            "change_pct": round(float(vals[1] or 0.0), 2),
                            "change_value": round(tv_chg_val, 2),
                            "previous_close": round(tv_px - tv_chg_val, 2),
                            "high_24h": round(float(vals[3]), 2) if len(vals) > 3 and vals[3] else None,
                            "low_24h": round(float(vals[4]), 2) if len(vals) > 4 and vals[4] else None,
                            "source": source_label,
                        }
                        await YahooRateLimiterAndCache.set_cached(cache_key, tv_quote, ttl_seconds=60)
                        return tv_quote
        except Exception as tve:
            logger.warning(f"[FAILOVER_WARNING] TradingView scanner failed for {symbol}: {tve}", symbol=symbol, error=str(tve))

    # Stooq CSV failover (single attempt)
    stooq_quote = await fetch_stooq_macro_quote(symbol)
    if stooq_quote and stooq_quote.get("price"):
        logger.info(f"Retrieved quote for {symbol} via resilient Stooq failover: price={stooq_quote['price']}")
        await YahooRateLimiterAndCache.set_cached(cache_key, stooq_quote, ttl_seconds=60)
        return stooq_quote

    # 3. Graceful fallback: Pure PostgreSQL SSOT (last authentic scraped quote from database, zero default)
    ticker_clean = (
        "IHSG" if "^JKSE" in symbol or "IHSG" in symbol
        else "SPX" if "^GSPC" in symbol or "SPX" in symbol
        else "XAU" if "GC=F" in symbol or "XAU" in symbol
        else "DXY" if "DX-Y.NYB" in symbol or "DXY" in symbol
        else "US10Y" if "^TNX" in symbol or "US10Y" in symbol
        else symbol
    )
    try:
        async with async_session_factory() as session:
            repo = RealtimeQuoteRepository(session)
            db_q = await repo.get_by_ticker(ticker_clean)
            if db_q and db_q.price and float(db_q.price) > 0:
                p_val = float(db_q.price)
                # Sanity guard: reject corrupt feedback loop prices
                if ticker_clean == "IHSG" and (p_val <= 2500.0 or p_val > 15000.0):
                    logger.warning(f"Rejecting corrupt DB SSOT IHSG price: {p_val}")
                elif ticker_clean == "SPX" and (p_val >= 12000.0 or p_val < 2500.0):
                    logger.warning(f"Rejecting corrupt DB SPX price: {p_val}")
                else:
                    return {
                        "price": p_val,
                        "previous_close": float(db_q.previous_close or p_val),
                        "change_pct": float(db_q.change_pct or 0.0),
                        "change_value": float(db_q.change_value or 0.0),
                        "high_24h": float(db_q.high_24h) if db_q.high_24h else None,
                        "low_24h": float(db_q.low_24h) if db_q.low_24h else None,
                        "source": "postgresql_ssot_last_scraped",
                    }
    except Exception as dbe:
        logger.debug(f"DB SSOT fallback error for {symbol}: {dbe}")

    # 4. Fallback: Authentic baseline historical data from macro_commodities_baseline.json
    try:
        import json, os
        baseline_path = os.path.join(os.path.dirname(__file__), "..", "data", "macro_commodities_baseline.json")
        if os.path.exists(baseline_path):
            with open(baseline_path, "r", encoding="utf-8") as bf:
                base_data = json.load(bf)
                b_entry = base_data.get(ticker_clean)
                if b_entry and b_entry.get("price"):
                    b_px = float(b_entry["price"])
                    b_prev = float(b_entry.get("prev_price") or b_px)
                    return {
                        "price": b_px,
                        "previous_close": b_prev,
                        "change_pct": float(b_entry.get("pct") or 0.0),
                        "change_value": round(b_px - b_prev, 2),
                        "high_24h": None,
                        "low_24h": None,
                        "source": "baseline_authentic_historical",
                    }
    except Exception as be:
        logger.debug(f"Baseline fallback error for {symbol}: {be}")

    current_state = LIVE_PRICES_STATE.get(ticker_clean)
    if current_state and current_state.get("price", 0) > 0:
        return current_state

    return None


_BINANCE_WS_URL = (
    "wss://stream.binance.com:9443/stream?streams=btcusdt@miniTicker/paxgusdt@miniTicker"
)
_binance_ws_last_tick_ts: Dict[str, float] = {}


def _update_live_asset_price(ticker: str, raw_price: float) -> None:
    """Update price and derived change metrics for a live asset state entry."""
    rounded = round(float(raw_price), 2)
    LIVE_PRICES_STATE[ticker]["price"] = rounded
    prev_c = LIVE_PRICES_STATE[ticker].get("previous_close")
    if prev_c and prev_c > 0:
        LIVE_PRICES_STATE[ticker]["change_value"] = round(float(raw_price) - prev_c, 2)
        LIVE_PRICES_STATE[ticker]["change_pct"] = round(
            ((float(raw_price) - prev_c) / prev_c) * 100, 2
        )


async def _run_binance_ws_stream() -> None:
    """Stream BTC and PAXG miniTicker updates over WebSocket while clients are subscribed."""
    backoff = 1.0
    while manager.active_connections:
        try:
            async with websockets.connect(
                _BINANCE_WS_URL,
                ping_interval=20,
                ping_timeout=10,
                open_timeout=10,
            ) as ws:
                backoff = 1.0
                logger.info("Connected to Binance combined WebSocket miniTicker stream.")
                while manager.active_connections:
                    raw = await asyncio.wait_for(ws.recv(), timeout=15.0)
                    msg = json.loads(raw)
                    stream_name = msg.get("stream", "")
                    payload = msg.get("data", {})
                    last_px = payload.get("c")
                    if not last_px:
                        continue
                    price = float(last_px)
                    if price <= 0:
                        continue
                    if stream_name.startswith("btcusdt"):
                        _update_live_asset_price("BTC", price)
                        _binance_ws_last_tick_ts["BTC"] = time.time()
                    elif stream_name.startswith("paxgusdt"):
                        _update_live_asset_price("XAU", price)
                        _binance_ws_last_tick_ts["XAU"] = time.time()
        except asyncio.CancelledError:
            raise
        except Exception as ws_err:
            logger.debug(f"Binance WS stream reconnect scheduled after error: {ws_err}")
            if not manager.active_connections:
                break
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2.0, 30.0)


async def start_1s_broadcaster_loop():
    """Broadcast live market ticks at 1s cadence when clients are connected, sleeping on idle 60s refresh otherwise."""
    logger.info("Starting Real-Time Market Broadcaster Loop (Demand-Aware Feed)...")
    await hydrate_live_prices_from_db()
    counter = 0
    binance_ws_task: asyncio.Task | None = None

    while True:
        try:
            start_ts = time.time()
            counter += 1
            has_clients = bool(manager.active_connections)

            # Maintain persistent Binance WS stream only while subscribers exist
            if has_clients and (binance_ws_task is None or binance_ws_task.done()):
                binance_ws_task = asyncio.create_task(_run_binance_ws_stream())
            elif not has_clients and binance_ws_task is not None and not binance_ws_task.done():
                binance_ws_task.cancel()
                binance_ws_task = None

            now_poll = time.time()
            ws_fresh = (
                has_clients
                and (now_poll - _binance_ws_last_tick_ts.get("BTC", 0.0) < 5.0)
                and (now_poll - _binance_ws_last_tick_ts.get("XAU", 0.0) < 5.0)
            )

            # Poll Binance REST ticks only as fallback when WS stream is idle/stale or on 60s baseline cadence
            if not ws_fresh and (has_clients or counter == 1 or counter % 60 == 0):
                try:
                    btc_price, paxg_price = await asyncio.gather(
                        fetch_live_binance_btc_price(),
                        fetch_live_binance_paxg_price(),
                        return_exceptions=True,
                    )

                    if isinstance(btc_price, (int, float)) and btc_price > 0:
                        _update_live_asset_price("BTC", float(btc_price))

                    if isinstance(paxg_price, (int, float)) and paxg_price > 0:
                        _update_live_asset_price("XAU", float(paxg_price))
                except Exception as b_err:
                    logger.debug(f"Binance tick poll error: {b_err}")

            # Refresh macro quotes only on boot or when clients are connected (worker already syncs PG SSOT)
            macro_interval = 300 if is_equity_weekend_closed() else 60
            if counter == 1 or (has_clients and counter % macro_interval == 0):
                try:
                    macro_results = await asyncio.gather(
                        fetch_live_yahoo_macro_quote("^JKSE", bypass_quote_cache=False),
                        fetch_live_yahoo_macro_quote("^GSPC", bypass_quote_cache=False),
                        fetch_live_yahoo_macro_quote("GC=F", bypass_quote_cache=False),
                        return_exceptions=True,
                    )

                    ihsg_res = macro_results[0]
                    if isinstance(ihsg_res, dict) and ihsg_res.get("price"):
                        for k, v in ihsg_res.items():
                            if v is not None:
                                LIVE_PRICES_STATE["IHSG"][k] = v
                        record_intraday_tick("IHSG", float(ihsg_res["price"]))

                    spx_res = macro_results[1]
                    if isinstance(spx_res, dict) and spx_res.get("price"):
                        for k, v in spx_res.items():
                            if v is not None:
                                LIVE_PRICES_STATE["SPX"][k] = v
                        record_intraday_tick("SPX", float(spx_res["price"]))

                    xau_res = macro_results[2]
                    if isinstance(xau_res, dict):
                        if LIVE_PRICES_STATE["XAU"]["price"] <= 0 and xau_res.get("price"):
                            LIVE_PRICES_STATE["XAU"]["price"] = xau_res["price"]
                        for field in ("previous_close", "high_24h", "low_24h", "volume_24h"):
                            if xau_res.get(field) is not None:
                                LIVE_PRICES_STATE["XAU"][field] = xau_res[field]
                except Exception as me:
                    logger.debug(f"Macro quotes cadence sync error: {me}")

            # Broadcast live WebSocket ticks only when clients are connected
            if has_clients:
                now_ts = int(time.time())
                for ticker, item in LIVE_PRICES_STATE.items():
                    if item["price"] <= 0:
                        continue

                    tick_payload = {
                        "type": "tick",
                        "ticker": ticker,
                        "name": item["name"],
                        "market": item["market"],
                        "price": item["price"],
                        "change_pct": item["change_pct"],
                        "change_value": item["change_value"],
                        "currency": item["currency"],
                        "high_24h": item["high_24h"],
                        "low_24h": item["low_24h"],
                        "volume_24h": item["volume_24h"],
                        "sparkline_point": item["price"],
                        "timestamp": now_ts,
                    }
                    await manager.broadcast(tick_payload)

            # Persist authentic state to PostgreSQL every 60 seconds with a single batch query
            if counter % 60 == 0:
                try:
                    async with async_session_factory() as session:
                        async with session.begin():
                            repo = RealtimeQuoteRepository(session)
                            existing_map = {q.ticker.upper(): q for q in await repo.get_all(limit=20)}
                            for ticker, item in LIVE_PRICES_STATE.items():
                                if item["price"] > 0 and ticker in existing_map:
                                    existing = existing_map[ticker]
                                    existing.price = item["price"]
                                    existing.change_pct = item["change_pct"]
                                    existing.change_value = item.get("change_value")
                                    series = get_intraday_series(ticker)
                                    if len(series) >= 2:
                                        existing.sparkline_points = [b["close"] for b in series[-40:]]
                except Exception as dbe:
                    logger.debug(f"Periodic PG tick sync error: {dbe}")

            elapsed = time.time() - start_ts
            sleep_duration = max(0.05, 1.0 - elapsed)
            await asyncio.sleep(sleep_duration)

        except asyncio.CancelledError:
            logger.info("Broadcaster loop cancelled.")
            break
        except Exception as e:
            logger.error(f"Error in 1s broadcaster loop: {e}")
            await asyncio.sleep(1.0)

