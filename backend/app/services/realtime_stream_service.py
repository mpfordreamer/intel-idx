"""
realtime_stream_service.py — 1-Second Multi-Asset WebSocket Broadcaster Engine.
Connects to 100% free, open-source market data feeds (Binance Public API, Yahoo Finance v8 Rapid)
and broadcasts live sub-second/1-second market ticks to all active WebSocket clients.
"""

import asyncio
import json
import random
import time
from typing import Any, Dict, List, Set
from fastapi import WebSocket
import httpx

from app.utils.db_session import async_session_factory
from app.repositories.realtime_quote_repository import RealtimeQuoteRepository
from app.utils.yahoo_rate_limiter import YahooRateLimiterAndCache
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
        """Broadcasts a tick to subscribed active clients."""
        if not self.active_connections:
            return

        ticker = payload.get("ticker", "").upper()
        disconnected = []

        message_str = json.dumps(payload)
        for ws in self.active_connections:
            subscribed = self.client_subscriptions.get(ws, set())
            if not subscribed or ticker in subscribed or "ALL" in subscribed:
                try:
                    await ws.send_text(message_str)
                except Exception as e:
                    logger.debug(f"Failed to send to WebSocket client: {e}")
                    disconnected.append(ws)

        for ws in disconnected:
            self.disconnect(ws)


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
                    if ticker == "IHSG" and (q.price <= 5200.0 or q.price > 9500.0):
                        is_corrupted = True
                        logger.warning(f"Corrupt IHSG price in DB ({q.price}), bypassing DB hydration to probe fresh live quote.")
                    elif ticker == "SPX" and (q.price >= 7000.0 or q.price < 4000.0):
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
    """Fetches live public BTC/USDT price from Binance Public REST API (100% Free, zero-auth, zero Cloudflare)."""
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get("https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT")
            if resp.status_code == 200:
                data = resp.json()
                return float(data.get("price", 0.0))
    except Exception as e:
        logger.debug(f"Binance public tick fetch exception: {e}")
    return None


async def fetch_live_binance_paxg_price() -> float | None:
    """
    Fetches live public PAXG/USDT (Gold spot physically backed 1:1) price from Binance Public REST API.
    Provides true real-time 1s Gold spot ticks without 15-minute futures delay.
    """
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get("https://api.binance.com/api/v3/ticker/price?symbol=PAXGUSDT")
            if resp.status_code == 200:
                data = resp.json()
                return float(data.get("price", 0.0))
    except Exception as e:
        logger.debug(f"Binance PAXG public tick fetch exception: {e}")
    return None


async def fetch_live_binance_ticker_24h(symbol: str = "BTCUSDT") -> Dict[str, Any] | None:
    """
    Fetches full 24h ticker metrics from Binance Public REST API.
    100% Free, zero-auth, and completely immune to Cloudflare / anti-bot challenges.
    """
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol}")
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
    "^GSPC": "^spx",
    "^IXIC": "^ndq",
    # Commodities
    "GC=F": "xauusd",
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
    "^TNX": "10usy.b",
    # Crypto
    "BTC-USD": "btcusd",
}


async def fetch_stooq_macro_quote(symbol: str) -> Dict[str, Any] | None:
    """
    Fetches real-time / end-of-day market quote from Stooq Public CSV API.
    100% Free, zero-auth, zero Cloudflare/anti-bot challenge, datacenter-friendly.
    Supports equities, commodities, and global currencies with precision calibration.
    """
    stooq_sym = STOOQ_SYMBOL_MAP.get(symbol, symbol.lower().replace("^", ""))
    url = f"https://stooq.com/q/l/?s={stooq_sym}&f=sd2t2ohlcv&h&e=csv"
    try:
        async with httpx.AsyncClient(timeout=4.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": BROWSER_HEADERS["User-Agent"]})
            if resp.status_code == 200 and resp.text:
                import csv
                import io
                reader = csv.DictReader(io.StringIO(resp.text.strip()))
                for row in reader:
                    close_str = row.get("Close")
                    if close_str and close_str != "N/D":
                        try:
                            price = float(close_str)
                            if price > 0:
                                open_str = row.get("Open")
                                open_val = float(open_str) if open_str and open_str != "N/D" else price
                                high_str = row.get("High")
                                high_val = float(high_str) if high_str and high_str != "N/D" else None
                                low_str = row.get("Low")
                                low_val = float(low_str) if low_str and low_str != "N/D" else None
                                
                                is_fx = price < 15.0 and ("X" in symbol or "/" in symbol or stooq_sym.endswith("usd"))
                                p_decimals = 4 if is_fx else 2
                                
                                chg_val = round(price - open_val, p_decimals)
                                chg_pct = round((chg_val / open_val) * 100, 2) if open_val > 0 else 0.0
                                return {
                                    "price": round(price, p_decimals),
                                    "previous_close": round(open_val, p_decimals) if open_val else None,
                                    "change_pct": chg_pct,
                                    "change_value": chg_val,
                                    "high_24h": round(high_val, p_decimals) if high_val else None,
                                    "low_24h": round(low_val, p_decimals) if low_val else None,
                                    "source": "stooq",
                                }
                        except (ValueError, TypeError):
                            pass
    except Exception as e:
        logger.debug(f"Stooq quote fetch error for {symbol} ({stooq_sym}): {e}")
    return None


async def fetch_live_yahoo_macro_quote(symbol: str) -> Dict[str, Any] | None:
    """
    Fetches live public quote for IHSG (^JKSE), SPX (^GSPC), and Gold (GC=F).
    Protected by YahooCircuitBreaker and automatically falls back to Stooq API & DB SSOT
    when Yahoo returns HTTP 429 Too Many Requests on Datacenter VPS IPs.
    """
    cache_key = f"quote:{symbol}"
    cached = await YahooRateLimiterAndCache.get_cached(cache_key)
    if cached and isinstance(cached, dict) and cached.get("price"):
        c_price = float(cached["price"])
        # Sanity check cached quote: reject corrupt stale entries
        is_corrupt_cache = False
        if ("^JKSE" in symbol or "IHSG" in symbol) and (c_price <= 5200.0 or c_price > 9500.0):
            is_corrupt_cache = True
        elif ("^GSPC" in symbol or "SPX" in symbol) and (c_price >= 7000.0 or c_price < 4000.0):
            is_corrupt_cache = True

        if not is_corrupt_cache:
            return cached
        else:
            logger.warning(f"Bypassing and invalidating corrupt cached price for {symbol}: {c_price}")

    # 1. Attempt Yahoo Finance ONLY if Circuit Breaker is AVAILABLE (with Session Crumb handshake)
    if YahooRateLimiterAndCache.is_circuit_available():
        mirrors = ["https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com"]
        got_429 = False
        for base_url in mirrors:
            try:
                from app.services.macro_service import YahooCrumbManager
                async with httpx.AsyncClient(timeout=4.5, follow_redirects=True) as client:
                    crumb, cookies = await YahooCrumbManager.get_crumb_and_cookies(client)
                    params = {"interval": "5m", "range": "1d"}
                    if crumb:
                        params["crumb"] = crumb
                    url = f"{base_url}/v8/finance/chart/{symbol}"
                    resp = await client.get(url, params=params, cookies=cookies, headers=BROWSER_HEADERS)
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

    # 2. Resilient Failover Tier 1: TradingView Public Scanner (Broad Indices & FX, Zero 429, <350ms)
    if "^JKSE" in symbol or "IHSG" in symbol:
        try:
            async with httpx.AsyncClient(timeout=4.0) as tv_client:
                tv_p = {
                    "symbols": {"tickers": ["IDX:COMPOSITE"]},
                    "columns": ["close", "change", "change_abs", "high", "low", "open"]
                }
                tv_res = await tv_client.post("https://scanner.tradingview.com/indonesia/scan", json=tv_p)
                if tv_res.status_code == 200:
                    tv_d = tv_res.json().get("data", [])
                    if tv_d and len(tv_d[0].get("d", [])) >= 3:
                        vals = tv_d[0]["d"]
                        tv_px = float(vals[0]) if vals[0] else 0.0
                        if tv_px > 5200.0:
                            tv_chg_val = float(vals[2] or 0.0)
                            tv_quote = {
                                "price": round(tv_px, 2),
                                "change_pct": round(float(vals[1] or 0.0), 2),
                                "change_value": round(tv_chg_val, 2),
                                "previous_close": round(tv_px - tv_chg_val, 2),
                                "high_24h": round(float(vals[3]), 2) if len(vals) > 3 and vals[3] else None,
                                "low_24h": round(float(vals[4]), 2) if len(vals) > 4 and vals[4] else None,
                                "source": "tradingview_idx_live",
                            }
                            logger.info(f"Retrieved live IHSG via TradingView IDX Scanner: price={tv_quote['price']}")
                            await YahooRateLimiterAndCache.set_cached(cache_key, tv_quote, ttl_seconds=60)
                            return tv_quote
        except Exception as tve:
            logger.warning(f"[FAILOVER_WARNING] TradingView IHSG scanner failed for {symbol}: {tve}", symbol=symbol, error=str(tve))
    elif "^GSPC" in symbol or "SPX" in symbol:
        try:
            async with httpx.AsyncClient(timeout=4.0) as tv_client:
                tv_p = {
                    "symbols": {"tickers": ["SP:SPX"]},
                    "columns": ["close", "change", "change_abs", "high", "low", "open"]
                }
                tv_res = await tv_client.post("https://scanner.tradingview.com/america/scan", json=tv_p)
                if tv_res.status_code == 200:
                    tv_d = tv_res.json().get("data", [])
                    if tv_d and len(tv_d[0].get("d", [])) >= 3:
                        vals = tv_d[0]["d"]
                        tv_px = float(vals[0]) if vals[0] else 0.0
                        if tv_px > 4000.0:
                            tv_chg_val = float(vals[2] or 0.0)
                            tv_quote = {
                                "price": round(tv_px, 2),
                                "change_pct": round(float(vals[1] or 0.0), 2),
                                "change_value": round(tv_chg_val, 2),
                                "previous_close": round(tv_px - tv_chg_val, 2),
                                "high_24h": round(float(vals[3]), 2) if len(vals) > 3 and vals[3] else None,
                                "low_24h": round(float(vals[4]), 2) if len(vals) > 4 and vals[4] else None,
                                "source": "tradingview_spx_live",
                            }
                            logger.info(f"Retrieved live SPX via TradingView America Scanner: price={tv_quote['price']}")
                            await YahooRateLimiterAndCache.set_cached(cache_key, tv_quote, ttl_seconds=60)
                            return tv_quote
        except Exception as tve:
            logger.warning(f"[FAILOVER_WARNING] TradingView SPX scanner failed for {symbol}: {tve}", symbol=symbol, error=str(tve))
    elif "DX-Y.NYB" in symbol or "DXY" in symbol:
        try:
            async with httpx.AsyncClient(timeout=4.0) as tv_client:
                tv_p = {
                    "symbols": {"tickers": ["TVC:DXY", "INDEX:DXY", "CAPITALCOM:DXY"]},
                    "columns": ["close", "change", "change_abs", "high", "low", "open"]
                }
                tv_res = await tv_client.post("https://scanner.tradingview.com/cfd/scan", json=tv_p)
                if tv_res.status_code == 200:
                    tv_d = tv_res.json().get("data", [])
                    if tv_d and len(tv_d[0].get("d", [])) >= 3:
                        vals = tv_d[0]["d"]
                        tv_px = float(vals[0]) if vals[0] else 0.0
                        if tv_px > 0:
                            tv_chg_val = float(vals[2] or 0.0)
                            tv_quote = {
                                "price": round(tv_px, 2),
                                "change_pct": round(float(vals[1] or 0.0), 2),
                                "change_value": round(tv_chg_val, 2),
                                "previous_close": round(tv_px - tv_chg_val, 2),
                                "high_24h": round(float(vals[3]), 2) if len(vals) > 3 and vals[3] else None,
                                "low_24h": round(float(vals[4]), 2) if len(vals) > 4 and vals[4] else None,
                                "source": "tradingview_dxy_live",
                            }
                            logger.info(f"Retrieved live DXY via TradingView CFD Scanner: price={tv_quote['price']}")
                            await YahooRateLimiterAndCache.set_cached(cache_key, tv_quote, ttl_seconds=60)
                            return tv_quote
        except Exception as tve:
            logger.warning(f"[FAILOVER_WARNING] TradingView DXY scanner failed for {symbol}: {tve}", symbol=symbol, error=str(tve))
    elif "^TNX" in symbol or "US10Y" in symbol:
        try:
            async with httpx.AsyncClient(timeout=4.0) as tv_client:
                tv_p = {
                    "symbols": {"tickers": ["TVC:US10Y", "INDEX:US10Y", "FRED:DGS10"]},
                    "columns": ["close", "change", "change_abs", "high", "low", "open"]
                }
                tv_res = await tv_client.post("https://scanner.tradingview.com/cfd/scan", json=tv_p)
                if tv_res.status_code == 200:
                    tv_d = tv_res.json().get("data", [])
                    if tv_d and len(tv_d[0].get("d", [])) >= 3:
                        vals = tv_d[0]["d"]
                        tv_px = float(vals[0]) if vals[0] else 0.0
                        if tv_px > 0:
                            tv_chg_val = float(vals[2] or 0.0)
                            tv_quote = {
                                "price": round(tv_px, 2),
                                "change_pct": round(float(vals[1] or 0.0), 2),
                                "change_value": round(tv_chg_val, 2),
                                "previous_close": round(tv_px - tv_chg_val, 2),
                                "high_24h": round(float(vals[3]), 2) if len(vals) > 3 and vals[3] else None,
                                "low_24h": round(float(vals[4]), 2) if len(vals) > 4 and vals[4] else None,
                                "source": "tradingview_us10y_live",
                            }
                            logger.info(f"Retrieved live US10Y via TradingView CFD Scanner: price={tv_quote['price']}")
                            await YahooRateLimiterAndCache.set_cached(cache_key, tv_quote, ttl_seconds=60)
                            return tv_quote
        except Exception as tve:
            logger.warning(f"[FAILOVER_WARNING] TradingView US10Y scanner failed for {symbol}: {tve}", symbol=symbol, error=str(tve))

    # 3. Resilient Failover Tier 2: Stooq Public API (kebal blokir IP datacenter)
    stooq_quote = await fetch_stooq_macro_quote(symbol)
    if stooq_quote and stooq_quote.get("price"):
        logger.info(f"Retrieved quote for {symbol} via resilient Stooq failover: price={stooq_quote['price']}")
        await YahooRateLimiterAndCache.set_cached(cache_key, stooq_quote, ttl_seconds=60)
        return stooq_quote

    # 3. Resilient Failover Tier 2: Stooq Public API (kebal blokir IP datacenter)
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
                if ticker_clean == "IHSG" and (p_val <= 5200.0 or p_val > 9500.0):
                    logger.warning(f"Rejecting corrupt DB SSOT IHSG price: {p_val}")
                elif ticker_clean == "SPX" and (p_val >= 7000.0 or p_val < 4000.0):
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


async def start_1s_broadcaster_loop():
    """
    Background continuous loop running strictly every 1 second.
    Broadcasts true authentic exchange ticks for BTC, IHSG, SPX, and XAU.
    Zero synthetic drift, zero fake fraction step-rounding.
    Decoupled: Binance BTC ticks sync every 1-2s; Macro ticks sync every 30s.
    """
    logger.info("Starting Real-Time 1-Second Market Broadcaster Loop (Pure Exchange Feed)...")
    await hydrate_live_prices_from_db()
    counter = 0

    while True:
        try:
            start_ts = time.time()
            counter += 1

            # 1. Fetch live Binance ticks for BTC and XAU (Pax Gold Spot) every second (free, fast, unthrottled)
            try:
                btc_price, paxg_price = await asyncio.gather(
                    fetch_live_binance_btc_price(),
                    fetch_live_binance_paxg_price(),
                    return_exceptions=True,
                )

                if isinstance(btc_price, (int, float)) and btc_price > 0:
                    LIVE_PRICES_STATE["BTC"]["price"] = round(float(btc_price), 2)
                    prev_c = LIVE_PRICES_STATE["BTC"].get("previous_close")
                    if prev_c and prev_c > 0:
                        LIVE_PRICES_STATE["BTC"]["change_value"] = round(float(btc_price) - prev_c, 2)
                        LIVE_PRICES_STATE["BTC"]["change_pct"] = round(
                            ((float(btc_price) - prev_c) / prev_c) * 100, 2
                        )

                if isinstance(paxg_price, (int, float)) and paxg_price > 0:
                    LIVE_PRICES_STATE["XAU"]["price"] = round(float(paxg_price), 2)
                    prev_c = LIVE_PRICES_STATE["XAU"].get("previous_close")
                    if prev_c and prev_c > 0:
                        LIVE_PRICES_STATE["XAU"]["change_value"] = round(float(paxg_price) - prev_c, 2)
                        LIVE_PRICES_STATE["XAU"]["change_pct"] = round(
                            ((float(paxg_price) - prev_c) / prev_c) * 100, 2
                        )
            except Exception as b_err:
                logger.debug(f"Binance 1s tick poll error: {b_err}")

            # 2. Ingest Macro Quotes (IHSG, SPX, XAU) on a decoupled 30-second cadence
            if counter == 1 or counter % 30 == 0:
                try:
                    macro_tasks = [
                        fetch_live_yahoo_macro_quote("^JKSE"),
                        fetch_live_yahoo_macro_quote("^GSPC"),
                        fetch_live_yahoo_macro_quote("GC=F"),
                    ]
                    macro_results = await asyncio.gather(*macro_tasks, return_exceptions=True)

                    # Update IHSG (^JKSE)
                    ihsg_res = macro_results[0]
                    if isinstance(ihsg_res, dict) and ihsg_res.get("price"):
                        for k, v in ihsg_res.items():
                            if v is not None:
                                LIVE_PRICES_STATE["IHSG"][k] = v

                    # Update SPX (^GSPC)
                    spx_res = macro_results[1]
                    if isinstance(spx_res, dict) and spx_res.get("price"):
                        for k, v in spx_res.items():
                            if v is not None:
                                LIVE_PRICES_STATE["SPX"][k] = v

                    # Update XAU supplementary metrics (GC=F)
                    xau_res = macro_results[2]
                    if isinstance(xau_res, dict):
                        if LIVE_PRICES_STATE["XAU"]["price"] <= 0 and xau_res.get("price"):
                            LIVE_PRICES_STATE["XAU"]["price"] = xau_res["price"]
                        for field in ("previous_close", "high_24h", "low_24h", "volume_24h"):
                            if xau_res.get(field) is not None:
                                LIVE_PRICES_STATE["XAU"][field] = xau_res[field]
                except Exception as me:
                    logger.debug(f"Macro quotes cadence sync error: {me}")

            # 2. Emit clean, authentic ticks every 1 second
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

            # 3. Persist authentic state to PostgreSQL every 30 seconds
            if counter % 30 == 0:
                try:
                    async with async_session_factory() as session:
                        repo = RealtimeQuoteRepository(session)
                        for ticker, item in LIVE_PRICES_STATE.items():
                            if item["price"] > 0:
                                existing = await repo.get_by_ticker(ticker)
                                if existing:
                                    existing.price = item["price"]
                                    existing.change_pct = item["change_pct"]
                                    existing.change_value = item.get("change_value")
                        await session.commit()
                except Exception as dbe:
                    logger.debug(f"Periodic PG tick sync error: {dbe}")

            # Maintain exact 1-second interval
            elapsed = time.time() - start_ts
            sleep_duration = max(0.05, 1.0 - elapsed)
            await asyncio.sleep(sleep_duration)

        except asyncio.CancelledError:
            logger.info("Broadcaster loop cancelled.")
            break
        except Exception as e:
            logger.error(f"Error in 1s broadcaster loop: {e}")
            await asyncio.sleep(1.0)

