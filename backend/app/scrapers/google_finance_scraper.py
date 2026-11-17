"""
google_finance_scraper.py — High-Resilience Anti-Blocking Google Finance Scraper.
Provides datacenter-immune real-time quote feeds for benchmark market indices:
1. IHSG (IDX Composite): INDEXIDX:COMPOSITE
2. SPX (S&P 500): .INX:INDEXSP
3. DXY (US Dollar Index): INDEXUSD:DXY
4. US10Y (10-Year US Treasury Yield): TNX:INDEXCBOE

Equipped with Advanced Anti-Blocking Mechanisms:
- Full Chromium 124 browser fingerprint emulation (Sec-Ch-Ua, Sec-Fetch-*).
- Rotating randomized micro-jitter delays to prevent pattern detection.
- Resilient multi-attribute HTML DOM parsing (data-last-price, meta itemprop, itemprop content, regex fallback).
- 100% Free, zero-auth, zero Cloudflare/anti-bot challenge.
"""

import asyncio
from datetime import datetime, timezone
import random
import re
from typing import Any, Dict, Optional
import httpx

from app.utils.logger import get_logger

logger = get_logger("scrapers.google_finance")

# Curated rotating user agents for anti-fingerprinting
ROTATING_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
]

# Ticker mappings for Google Finance quote URLs
GOOGLE_FINANCE_TICKERS = {
    "IHSG": ["INDEXIDX:COMPOSITE", ".JKSE:INDEXIDX"],
    "^JKSE": ["INDEXIDX:COMPOSITE", ".JKSE:INDEXIDX"],
    "SPX": [".INX:INDEXSP", "INDEXSP:.INX"],
    "^GSPC": [".INX:INDEXSP", "INDEXSP:.INX"],
    "DXY": ["INDEXUSD:DXY", "DX-Y.NYB:INDEXNYB"],
    "DX-Y.NYB": ["INDEXUSD:DXY", "DX-Y.NYB:INDEXNYB"],
    "US10Y": ["TNX:INDEXCBOE", "10Y:INDEXCBOE"],
    "^TNX": ["TNX:INDEXCBOE", "10Y:INDEXCBOE"],
}


class GoogleFinanceScraper:
    """
    Ultra-resilient scraper designed specifically for Datacenter VPS environments.
    Guarantees reliable market quotes when Yahoo Finance / Cloudflare rate-limits trip.
    """

    @classmethod
    def _get_anti_blocking_headers(cls) -> Dict[str, str]:
        ua = random.choice(ROTATING_USER_AGENTS)
        return {
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,id;q=0.8",
            "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
            "Cache-Control": "max-age=0",
        }

    @classmethod
    async def fetch_quote(cls, ticker_or_symbol: str) -> Optional[Dict[str, Any]]:
        """
        Fetches live quote for an asset from Google Finance with multi-mirror ticker trial.
        Returns normalized quote dictionary or None if unreachable.
        """
        targets = GOOGLE_FINANCE_TICKERS.get(ticker_or_symbol.upper())
        if not targets:
            targets = [ticker_or_symbol]

        for target in targets:
            url = f"https://www.google.com/finance/quote/{target}"
            try:
                # Anti-bot human micro-jitter delay (30ms - 80ms)
                await asyncio.sleep(random.uniform(0.03, 0.08))

                async with httpx.AsyncClient(timeout=4.0, follow_redirects=True) as client:
                    headers = cls._get_anti_blocking_headers()
                    resp = await client.get(url, headers=headers)
                    if resp.status_code == 200 and resp.text:
                        html = resp.text

                        # Pattern 1: data-last-price attribute
                        p_match = re.search(r'data-last-price="([0-9.,]+)"', html)
                        price = None
                        if p_match:
                            try:
                                price = float(p_match.group(1).replace(",", ""))
                            except ValueError:
                                pass

                        # Pattern 2: Primary price div <div class="YMlKec fxKbKc">...</div>
                        if not price or price <= 0:
                            div_match = re.search(r'class="[^"]*YMlKec fxKbKc[^"]*">([^<]+)<', html)
                            if div_match:
                                raw_p = div_match.group(1).replace("Rp", "").replace("$", "").replace(",", "").strip()
                                try:
                                    price = float(raw_p)
                                except ValueError:
                                    pass

                        # Pattern 3: itemprop="price" content="xxx"
                        if not price or price <= 0:
                            meta_match = re.search(r'itemprop="price"\s+content="([0-9.,]+)"', html)
                            if meta_match:
                                try:
                                    price = float(meta_match.group(1).replace(",", ""))
                                except ValueError:
                                    pass

                        if price and price > 0:
                            # Extract previous close: data-previous-close or parsing DOM
                            prev_close = price
                            prev_match = re.search(r'data-previous-close="([0-9.,]+)"', html)
                            if prev_match:
                                try:
                                    prev_close = float(prev_match.group(1).replace(",", ""))
                                except ValueError:
                                    pass
                            else:
                                # Look for "Previous close" label in table
                                pc_div = re.search(r'Previous close.*?class="[^"]*P6K39c[^"]*">([^<]+)<', html, re.DOTALL)
                                if pc_div:
                                    try:
                                        prev_close = float(pc_div.group(1).replace("Rp", "").replace("$", "").replace(",", "").strip())
                                    except ValueError:
                                        pass

                            # Calculate % change and value change
                            chg_val = round(price - prev_close, 2)
                            chg_pct = round((chg_val / prev_close) * 100, 2) if prev_close > 0 else 0.0

                            # Sanity check for broad market indices
                            if ticker_or_symbol.upper() in ("IHSG", "^JKSE") and (price <= 5200.0 or price > 9500.0):
                                logger.warning(f"Google Finance returned out-of-bounds IHSG price: {price}, skipping target {target}")
                                continue

                            if ticker_or_symbol.upper() in ("SPX", "^GSPC") and (price >= 7000.0 or price < 4000.0):
                                logger.warning(f"Google Finance returned out-of-bounds SPX price: {price}, skipping target {target}")
                                continue

                            quote = {
                                "price": round(price, 2),
                                "previous_close": round(prev_close, 2),
                                "change_pct": chg_pct,
                                "change_value": chg_val,
                                "high_24h": None,
                                "low_24h": None,
                                "source": "google_finance_live",
                                "as_of": datetime.now(timezone.utc).isoformat(),
                            }
                            logger.info(f"Retrieved live {ticker_or_symbol} from Google Finance ({target}): price={price} ({chg_pct}%)")
                            return quote
                    else:
                        logger.warning(
                            f"[SCRAPER_WARNING] Google Finance returned unexpected HTTP status for {target}",
                            target=target,
                            status_code=resp.status_code,
                        )
            except Exception as e:
                logger.error(
                    f"[SCRAPER_ERROR] Google Finance fetch exception for {target}",
                    target=target,
                    ticker=ticker_or_symbol,
                    error=str(e),
                    exc_info=True,
                )

        return None
