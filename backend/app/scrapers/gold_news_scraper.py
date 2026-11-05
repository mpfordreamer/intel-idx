import asyncio
from datetime import datetime, timezone
import re
from typing import Any
from bs4 import BeautifulSoup
from app.schemas.event_schema import ScrapedRawDocument
from app.scrapers.base_scraper import BaseRSSScraper
from app.utils.logger import get_logger

logger = get_logger("scraper.gold_news")


class GoldNewsScraper(BaseRSSScraper):
    """
    Dedicated scraper for Spot Gold (XAU/USD), Silver, Central Bank reserves,
    and precious metals headlines.
    Aggregates official RSS feeds from Kitco News (Gold category).
    Caches historical documents strictly to backend/cache/macro/gold_news_history.jsonl.
    Zero cross-domain contamination with Indonesian equity or foreign noise.
    """

    RSS_ENDPOINTS = [
        (
            "Google News Gold & XAU",
            "https://news.google.com/rss/search?q=gold+spot+price+OR+xauusd&hl=en-US&gl=US&ceid=US:en",
        ),
        (
            "Google News Precious Metals & Bullion",
            "https://news.google.com/rss/search?q=precious+metals+gold+silver+bullion&hl=en-US&gl=US&ceid=US:en",
        ),
        (
            "Google News Central Bank Gold Reserves",
            "https://news.google.com/rss/search?q=central+bank+gold+reserves&hl=en-US&gl=US&ceid=US:en",
        ),
    ]

    def __init__(self):
        super().__init__(
            source_name="GOLD_NEWS",
            endpoint=self.RSS_ENDPOINTS[0][1],
            category="macro",
        )

    def _extract_metal_symbol(self, text: str) -> str:
        """
        Extracts dominant precious metal symbol from headline / summary.
        """
        text_upper = text.upper()
        if re.search(r"\b(SILVER|PERAK|XAG)\b", text_upper):
            return "SILVER"
        elif re.search(r"\b(PLATINUM|PALLADIUM)\b", text_upper):
            return "PGM"
        return "XAUUSD"

    def _parse_feed(self, feed: Any, max_items: int = 25) -> list[ScrapedRawDocument]:
        documents: list[ScrapedRawDocument] = []
        for entry in getattr(feed, "entries", [])[:max_items]:
            title = getattr(entry, "title", "").strip()
            link = getattr(entry, "link", "")
            summary_html = getattr(entry, "summary", "") or getattr(entry, "description", "")
            summary = BeautifulSoup(summary_html, "html.parser").get_text().strip()

            if not title or not link:
                continue

            ticker = self._extract_metal_symbol(f"{title} {summary}")

            pub_parsed = getattr(entry, "published_parsed", None)
            if pub_parsed:
                pub_date = datetime(*pub_parsed[:6], tzinfo=timezone.utc)
            else:
                pub_date = datetime.now(timezone.utc)

            raw_text = f"{title}\n\n{summary}\n\nSumber: Global Precious Metals RSS ({self.source_name})"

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
        Scrapes concurrent global precious metals RSS feeds.
        Deduplicates by title and persists strictly into backend/cache/macro/.
        """
        all_docs: list[ScrapedRawDocument] = []
        try:
            tasks = [self._fetch_rss(url) for _, url in self.RSS_ENDPOINTS]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for res in results:
                if not isinstance(res, Exception) and hasattr(res, "entries"):
                    all_docs.extend(self._parse_feed(res))
                elif isinstance(res, Exception):
                    logger.warning(f"Gold RSS feed fetch failed: {res}")

        except Exception as e:
            logger.error("Failed to scrape global gold feeds", error=str(e))

        seen_titles = set()
        unique_docs: list[ScrapedRawDocument] = []
        for doc in all_docs:
            norm_title = re.sub(r"[^\w\s]", "", doc.title.lower()).strip()
            if norm_title and norm_title not in seen_titles:
                seen_titles.add(norm_title)
                unique_docs.append(doc)

        self.save_to_cache(unique_docs)
        logger.info(f"Gold news scrape completed: {len(unique_docs)} unique articles cached in cache/macro/")
        return unique_docs

