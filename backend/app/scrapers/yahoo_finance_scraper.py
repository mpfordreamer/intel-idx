import asyncio
from datetime import datetime, timezone
import re
from typing import Any
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
from app.schemas.event_schema import ScrapedRawDocument
from app.scrapers.base_scraper import BaseScraper
from app.services.sector_mapping import (
    is_indonesian_market_content,
    is_non_us_global_market,
    is_valid_us_or_global_macro,
    is_valid_single_stock_ticker,
    FOREIGN_EXCHANGE_SUFFIXES,
    NON_US_EXCHANGE_PREFIXES,
)
from app.utils.http_client import get_http_client
from app.utils.yahoo_rate_limiter import YahooRateLimiterAndCache, TTL_NEWS_SEARCH
from app.utils.logger import get_logger

logger = get_logger("scraper.yahoo_finance")


class DynamicQueryManager:
    """Manages modular, flexible, and adaptive search queries across US Equities, Macro, and Commodities."""

    EQUITY_QUERIES = [
        "SPY",
        "Wall Street",
        "NYSE",
        "NASDAQ",
        "S&P 500",
        "US Tech Stocks",
    ]

    MACRO_QUERIES = [
        "CPI",
        "Inflation",
        "Fed",
        "Kevin Warsh",
        "Trump",
        "Treasury Yield",
        "DXY",
    ]

    COMMODITY_QUERIES = [
        "Gold",
        "Silver",
        "Copper",
        "Aluminum",
        "Nickel",
        "Tin",
        "Coal",
        "CPO",
        "Crude Oil",
        "Natural Gas",
        "Commodities",
    ]

    @classmethod
    def get_active_queries(cls, topic: str | None = None) -> list[str]:
        if topic == "macro":
            return cls.MACRO_QUERIES
        if topic == "equities":
            return cls.EQUITY_QUERIES
        if topic == "commodities":
            return cls.COMMODITY_QUERIES
        return cls.EQUITY_QUERIES + cls.MACRO_QUERIES + cls.COMMODITY_QUERIES


class YahooFinanceScraper(BaseScraper):
    """
    Scraper for Yahoo Finance real-time news search and feeds.
    Provides structured US macroeconomic, S&P 500, NASDAQ, and expanded commodity coverage.
    Free, high speed, structured JSON responses. Strictly isolated for pure US Capital Markets.
    """

    SEARCH_ENDPOINT = "https://query2.finance.yahoo.com/v1/finance/search"
    _ROTATION_TOPICS = ("macro", "equities", "commodities")
    _cycle_index = 0

    def __init__(self):
        super().__init__(source_name="YAHOO_FINANCE_REALTIME", category="macro")

    @property
    def SEARCH_QUERIES(self) -> list[str]:
        return DynamicQueryManager.get_active_queries()

    async def _fetch_search(self, query: str, client: httpx.AsyncClient) -> dict[str, Any]:
        cache_key = f"news_search:{query.strip().lower()}"
        cached = await YahooRateLimiterAndCache.get_cached(cache_key)
        if cached and isinstance(cached, dict):
            return cached

        # Check News Circuit Breaker before making outbound request
        if YahooRateLimiterAndCache.is_news_circuit_open():
            logger.debug(f"Yahoo News Circuit Breaker is OPEN. Skipping Yahoo news search for '{query}'.")
            return {"news": []}

        from app.utils.scraper_guard import UniversalScraperGuard
        if not UniversalScraperGuard.is_domain_available(self.SEARCH_ENDPOINT):
            return {"news": []}

        # Enforce human-like pacing delay (~2.0s with natural jitter) before Yahoo request
        await YahooRateLimiterAndCache.acquire_pacing(min_delay_seconds=2.0)

        params = {
            "q": query,
            "quotesCount": 0,
            "newsCount": 15,
        }
        headers = UniversalScraperGuard.get_stealth_headers(self.SEARCH_ENDPOINT, accept_json=True)
        try:
            response = await client.get(self.SEARCH_ENDPOINT, params=params, headers=headers)
            UniversalScraperGuard.record_response(self.SEARCH_ENDPOINT, response.status_code)
            if response.status_code == 200:
                YahooRateLimiterAndCache.record_news_success()
                data = response.json()
                await YahooRateLimiterAndCache.set_cached(cache_key, data, ttl_seconds=TTL_NEWS_SEARCH)
                return data
            elif response.status_code in (429, 403):
                logger.warning(f"Yahoo news search returned HTTP {response.status_code} for query '{query}'. Tripping News Circuit Breaker.")
                YahooRateLimiterAndCache.record_news_429(cooldown_seconds=180, reason="HTTP 429 News Search")
                return {"news": []}
            response.raise_for_status()
        except httpx.HTTPStatusError as hse:
            if hse.response.status_code in (429, 403):
                YahooRateLimiterAndCache.record_news_429(cooldown_seconds=180, reason="HTTP 429 News Search")
                return {"news": []}
            raise
        return {"news": []}

    def _extract_ticker(self, title: str, related_tickers: list[str]) -> str | None:
        # 1. Strictly drop any Indonesian domestic stocks or corporate disclosures
        if is_indonesian_market_content(title=title, symbols=related_tickers):
            return None

        # 2. Strictly drop any non-US global markets (European, Canadian, Asian, foreign currency grants, etc.)
        if is_non_us_global_market(title=title, symbols=related_tickers):
            return None

        # 3. Check title for $TICKER (1-5 chars for US stocks / ETFs)
        match = re.search(r"\$([A-Z]{1,5})\b", title)
        if match and is_valid_single_stock_ticker(match.group(1)):
            return match.group(1).upper()

        # 4. Check related_tickers for valid US stock symbols (strictly reject any with foreign suffixes or prefixes)
        for t in related_tickers:
            t_upper = t.upper().strip()
            # Skip if it has any foreign exchange suffix (e.g. MTLN.L, NEO.TO, 005930.KS)
            if t_upper.endswith(FOREIGN_EXCHANGE_SUFFIXES):
                continue
            # Skip if it has any foreign exchange prefix (e.g. TSX:NEO)
            if ":" in t_upper:
                prefix = t_upper.split(":")[0]
                if prefix in NON_US_EXCHANGE_PREFIXES:
                    continue
                clean_t = t_upper.split(":")[-1]
            else:
                clean_t = t_upper

            if is_valid_single_stock_ticker(clean_t):
                return clean_t

        # 5. Only allow GLOBAL_MACRO if it matches genuine US macro or commodities
        if is_valid_us_or_global_macro(title=title, symbols=related_tickers):
            return "GLOBAL_MACRO"

        return None

    def _parse_news(self, data: dict[str, Any], forced_ticker: str | None = None) -> list[ScrapedRawDocument]:
        documents: list[ScrapedRawDocument] = []
        news_items = data.get("news", [])
        for item in news_items:
            title = item.get("title", "").strip()
            link = item.get("link", "")
            if not title or not link:
                continue

            related = item.get("relatedTickers", [])
            ticker = self._extract_ticker(title, related)
            if not ticker:
                continue

            pub_timestamp = item.get("providerPublishTime")
            if pub_timestamp:
                pub_date = datetime.fromtimestamp(pub_timestamp, tz=timezone.utc)
            else:
                pub_date = datetime.now(timezone.utc)

            publisher = item.get("publisher", "Yahoo Finance")
            related = item.get("relatedTickers", [])
            ticker = self._extract_ticker(title, related)

            if forced_ticker:
                search_text = f"{title} {' '.join(related)}".lower()
                if forced_ticker.lower() not in search_text and ticker != forced_ticker:
                    continue
                ticker = forced_ticker

            related_str = ", ".join(related) if related else "Macro / Commodity"
            raw_text = f"{title}\n\nPenerbit: {publisher}\nSimbol Terkait: {related_str}"

            doc = ScrapedRawDocument(
                ticker=ticker,
                title=title,
                source_url=link,
                publication_date=pub_date,
                raw_text=raw_text,
                source_name=self.source_name,
            )
            documents.append(doc)
        return documents

    async def scrape(self) -> list[ScrapedRawDocument]:
        """Rotate across macro, equities, and commodity query batches to bound cron cycle duration."""
        topic = self._ROTATION_TOPICS[YahooFinanceScraper._cycle_index % len(self._ROTATION_TOPICS)]
        YahooFinanceScraper._cycle_index += 1
        queries = DynamicQueryManager.get_active_queries(topic=topic)

        all_docs: list[ScrapedRawDocument] = []
        try:
            client = get_http_client()
            for q in queries:
                try:
                    res = await self._fetch_search(q, client)
                    if isinstance(res, dict):
                        all_docs.extend(self._parse_news(res))
                except Exception as qe:
                    logger.warning(f"Yahoo Finance search failed for query '{q}': {qe}")

        except Exception as e:
            logger.error("Failed to scrape Yahoo Finance", error=str(e))

        seen_titles = set()
        unique_docs: list[ScrapedRawDocument] = []
        for doc in all_docs:
            if doc.title not in seen_titles:
                seen_titles.add(doc.title)
                unique_docs.append(doc)

        self.save_to_cache(unique_docs)
        return unique_docs

    async def scrape_by_ticker(self, ticker: str) -> list[ScrapedRawDocument]:
        """Targeted scrape for a specific symbol or topic."""
        query = ticker
        try:
            client = get_http_client()
            data = await self._fetch_search(query, client)
            return self._parse_news(data, forced_ticker=ticker)
        except Exception as e:
            logger.error(f"Yahoo Finance scrape_by_ticker failed for {ticker}", error=str(e))
            return []
