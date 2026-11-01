import asyncio
from datetime import datetime, timezone
import re
from typing import Any
import feedparser
import httpx
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential
from app.schemas.event_schema import ScrapedRawDocument
from app.scrapers.base_scraper import BaseRSSScraper
from app.services.sector_mapping import (
    is_indonesian_market_content,
    is_non_us_global_market,
    is_valid_us_or_global_macro,
)
from app.utils.logger import get_logger

logger = get_logger("scraper.marketwatch")


class MarketWatchRSSScraper(BaseRSSScraper):
    """
    Scraper for official MarketWatch RSS Feeds (Dow Jones & Company).
    Covers Wall Street Top Stories, MarketPulse breaking updates, Bulletins, and Stocks to Watch.
    Caches historical documents to backend/cache/us/marketwatch_history.jsonl.
    Strictly isolated for pure US Capital Markets; drops Indonesian, European, Asian, and other foreign markets.
    """

    RSS_ENDPOINTS = [
        ("Top Stories", "https://feeds.content.marketwatch.com/marketwatch/topstories/"),
        ("MarketPulse", "https://feeds.content.marketwatch.com/marketwatch/marketpulse/"),
        ("Stocks to Watch", "https://feeds.content.marketwatch.com/marketwatch/StockstoWatch/"),
        ("Bulletins", "https://feeds.content.marketwatch.com/marketwatch/bulletins/"),
    ]

    def __init__(self):
        super().__init__(source_name="MARKETWATCH", category="us")

    def _extract_us_ticker(self, text: str) -> str | None:
        """
        Extracts prominent US stock and ETF tickers from title and description.
        Prioritizes $TICKER format, then known mega-tech, S&P 500, and ETF symbols.
        Strictly excludes Indonesian and foreign non-US corporate content.
        """
        if is_indonesian_market_content(title=text):
            return None

        if is_non_us_global_market(title=text, text=text):
            return None

        match_dollar = re.search(r"\$([A-Z]{1,5})\b", text)
        if match_dollar:
            return match_dollar.group(1).upper()

        common_us_tickers = [
            "NVDA", "AAPL", "MSFT", "AMZN", "GOOGL", "GOOG", "META", "TSLA",
            "AVGO", "AMD", "INTC", "QCOM", "ASML", "TSM", "ARM", "MU",
            "JPM", "BAC", "WFC", "GS", "MS", "C", "BRK", "V", "MA",
            "XOM", "CVX", "COP", "LMT", "RTX", "BA", "CAT", "GE",
            "LLY", "UNH", "PFE", "JNJ", "PLTR", "NFLX", "DIS", "COIN",
            "SPY", "VOO", "QQQ", "DIA", "IWM", "XLK", "SMH", "SOXX", "XLF", "XLE", "TLT", "UUP", "GLD", "SLV", "USO",
        ]
        for t in common_us_tickers:
            if re.search(r"\b" + re.escape(t) + r"\b", text):
                return t

        us_name_to_ticker = {
            "apple": "AAPL",
            "microsoft": "MSFT",
            "nvidia": "NVDA",
            "tesla": "TSLA",
            "amazon": "AMZN",
            "alphabet": "GOOGL",
            "google": "GOOGL",
            "meta": "META",
            "facebook": "META",
            "netflix": "NFLX",
            "broadcom": "AVGO",
            "amd": "AMD",
            "intel": "INTC",
            "qualcomm": "QCOM",
            "berkshire": "BRK",
            "jpmorgan": "JPM",
            "goldman sachs": "GS",
            "boeing": "BA",
            "palantir": "PLTR",
        }
        for name, sym in us_name_to_ticker.items():
            if re.search(r"\b" + re.escape(name) + r"\b", text, re.IGNORECASE):
                return sym

        if is_valid_us_or_global_macro(title=text):
            return "GLOBAL_MACRO"

        return None

    def _parse_feed(self, feed: Any, max_items: int = 20) -> list[ScrapedRawDocument]:
        documents: list[ScrapedRawDocument] = []
        for entry in getattr(feed, "entries", [])[:max_items]:
            title = getattr(entry, "title", "").strip()
            link = getattr(entry, "link", "")
            summary_html = getattr(entry, "summary", "")
            summary = BeautifulSoup(summary_html, "html.parser").get_text().strip()

            if not title or not link:
                continue

            ticker = self._extract_us_ticker(f"{title} {summary}")
            if not ticker:
                continue

            pub_parsed = getattr(entry, "published_parsed", None)
            if pub_parsed:
                pub_date = datetime(*pub_parsed[:6], tzinfo=timezone.utc)
            else:
                pub_date = datetime.now(timezone.utc)

            raw_text = f"{title}\n\n{summary}\n\nSumber: MarketWatch (Wall Street & US Markets)"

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
        """
        Scrapes concurrent feeds across MarketWatch Top Stories, MarketPulse, Stocks to Watch, and Bulletins.
        Deduplicates by normalized title and persists to backend/cache/us/marketwatch_history.jsonl.
        """
        all_docs: list[ScrapedRawDocument] = []
        try:
            tasks = [self._fetch_rss(url) for _, url in self.RSS_ENDPOINTS]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for res in results:
                if not isinstance(res, Exception) and hasattr(res, "entries"):
                    all_docs.extend(self._parse_feed(res))
                elif isinstance(res, Exception):
                    logger.warning(f"MarketWatch RSS feed fetch failed: {res}")

        except Exception as e:
            logger.error("Failed to scrape MarketWatch feeds", error=str(e))

        seen_titles = set()
        unique_docs: list[ScrapedRawDocument] = []
        for doc in all_docs:
            norm_title = re.sub(r"[^\w\s]", "", doc.title.lower()).strip()
            if norm_title and norm_title not in seen_titles:
                seen_titles.add(norm_title)
                unique_docs.append(doc)

        self.save_to_cache(unique_docs)
        logger.info(f"MarketWatch scrape completed: {len(unique_docs)} unique US market articles cached")
        return unique_docs

    async def scrape_by_ticker(self, ticker: str) -> list[ScrapedRawDocument]:
        """Scrapes and filters specifically for a single US stock ticker."""
        all_docs = await self.scrape()
        return [doc for doc in all_docs if doc.ticker.upper() == ticker.upper()]

