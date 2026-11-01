import asyncio
from datetime import datetime, timezone
import re
from typing import Any
from bs4 import BeautifulSoup
from app.schemas.event_schema import ScrapedRawDocument
from app.scrapers.base_scraper import BaseRSSScraper
from app.utils.logger import get_logger

logger = get_logger("scraper.crypto_news")


class CryptoNewsScraper(BaseRSSScraper):
    """
    Dedicated scraper for global cryptocurrency, Bitcoin, and digital asset headlines.
    Aggregates official RSS feeds from CoinDesk and CoinTelegraph.
    Caches historical documents strictly to backend/cache/btc/crypto_news_history.jsonl.
    Zero cross-domain contamination with Indonesian equity or foreign noise.
    """

    RSS_ENDPOINTS = [
        ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
        ("CoinTelegraph", "https://cointelegraph.com/rss"),
    ]

    def __init__(self):
        super().__init__(
            source_name="CRYPTO_NEWS",
            endpoint=self.RSS_ENDPOINTS[0][1],
            category="btc",
        )

    def _extract_crypto_symbol(self, text: str) -> str:
        """
        Extracts dominant cryptocurrency symbol from headline / summary.
        """
        text_upper = text.upper()
        if re.search(r"\b(BTC|BITCOIN)\b", text_upper):
            return "BTC"
        elif re.search(r"\b(ETH|ETHEREUM|ETHER)\b", text_upper):
            return "ETH"
        elif re.search(r"\b(SOL|SOLANA)\b", text_upper):
            return "SOL"
        elif re.search(r"\b(XRP|RIPPLE)\b", text_upper):
            return "XRP"
        elif re.search(r"\b(ETF|FED|SEC|REGULATION|TREASURY|STABLECOIN)\b", text_upper):
            return "CRYPTO_MACRO"
        return "BTC"

    def _parse_feed(self, feed: Any, max_items: int = 25) -> list[ScrapedRawDocument]:
        documents: list[ScrapedRawDocument] = []
        for entry in getattr(feed, "entries", [])[:max_items]:
            title = getattr(entry, "title", "").strip()
            link = getattr(entry, "link", "")
            summary_html = getattr(entry, "summary", "") or getattr(entry, "description", "")
            summary = BeautifulSoup(summary_html, "html.parser").get_text().strip()

            if not title or not link:
                continue

            ticker = self._extract_crypto_symbol(f"{title} {summary}")

            pub_parsed = getattr(entry, "published_parsed", None)
            if pub_parsed:
                pub_date = datetime(*pub_parsed[:6], tzinfo=timezone.utc)
            else:
                pub_date = datetime.now(timezone.utc)

            raw_text = f"{title}\n\n{summary}\n\nSumber: Global Crypto RSS ({self.source_name})"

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
        Scrapes concurrent global crypto RSS feeds.
        Deduplicates by title and persists strictly into backend/cache/btc/.
        """
        all_docs: list[ScrapedRawDocument] = []
        try:
            tasks = [self._fetch_rss(url) for _, url in self.RSS_ENDPOINTS]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for res in results:
                if not isinstance(res, Exception) and hasattr(res, "entries"):
                    all_docs.extend(self._parse_feed(res))
                elif isinstance(res, Exception):
                    logger.warning(f"Crypto RSS feed fetch failed: {res}")

        except Exception as e:
            logger.error("Failed to scrape global crypto feeds", error=str(e))

        seen_titles = set()
        unique_docs: list[ScrapedRawDocument] = []
        for doc in all_docs:
            norm_title = re.sub(r"[^\w\s]", "", doc.title.lower()).strip()
            if norm_title and norm_title not in seen_titles:
                seen_titles.add(norm_title)
                unique_docs.append(doc)

        self.save_to_cache(unique_docs)
        logger.info(f"Crypto news scrape completed: {len(unique_docs)} unique articles cached in cache/btc/")
        return unique_docs

