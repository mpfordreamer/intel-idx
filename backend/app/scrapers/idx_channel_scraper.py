import asyncio
from datetime import datetime, timezone, timedelta
import re
from typing import Any
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

from app.schemas.event_schema import ScrapedRawDocument
from app.scrapers.base_scraper import BaseScraper
from app.services.sector_mapping import extract_idx_ticker_from_text
from app.utils.logger import get_logger

logger = get_logger("scraper.idxchannel")

WIB_TIMEZONE = timezone(timedelta(hours=7))


class IDXChannelScraper(BaseScraper):
    """
    Scraper for IDXChannel Market News (https://www.idxchannel.com/market-news).
    Extracts market disclosures and corporate actions, leveraging lightweight
    AMP pages (https://www.idxchannel.com/amp/market-news/{slug}) for clean,
    ad-free article body hydration.
    """

    SOURCE_NAME = "IDXCHANNEL_MARKET_NEWS"
    LISTING_URL = "https://www.idxchannel.com/market-news"
    AMP_BASE_URL = "https://www.idxchannel.com/amp/market-news"

    def __init__(self):
        super().__init__(source_name=self.SOURCE_NAME)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def _fetch_html(self, url: str) -> str:
        """
        Asynchronously fetches HTML content using httpx with desktop User-Agent.
        """
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "id,en-US;q=0.9,en;q=0.8",
            }
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.text

    def _parse_wib_datetime(self, raw_date: str) -> datetime:
        """
        Parses Indonesian format 'DD/MM/YYYY HH:MM WIB' and converts to UTC datetime.
        Example: '22/10/2026 18:48 WIB' -> 2026-10-22 11:48:00+00:00
        """
        if not raw_date:
            return datetime.now(timezone.utc)
        try:
            clean = raw_date.replace("WIB", "").strip()
            dt = datetime.strptime(clean, "%d/%m/%Y %H:%M").replace(tzinfo=WIB_TIMEZONE)
            return dt.astimezone(timezone.utc)
        except Exception:
            return datetime.now(timezone.utc)

    def _extract_slug_from_url(self, url: str) -> str:
        """
        Extracts clean slug from canonical URL.
        Example: 'https://www.idxchannel.com/market-news/bbri-buyback' -> 'bbri-buyback'
        """
        parsed = urlparse(url)
        path = parsed.path.strip("/")
        if "market-news/" in path:
            return path.split("market-news/")[-1].strip("/")
        parts = path.split("/")
        return parts[-1] if parts else ""

    def _parse_listing(self, html: str) -> list[dict[str, Any]]:
        """
        Parses listing cards from https://www.idxchannel.com/market-news.
        Extracts title, link, slug, and timestamp from div.bt-con and hero elements.
        """
        soup = BeautifulSoup(html, "html.parser")
        items: list[dict[str, Any]] = []
        seen_urls: set[str] = set()

        # 1. Parse standard listing cards in div.bt-con
        cards = soup.find_all("div", class_="bt-con")
        for card in cards:
            title_el = card.find("h2", class_="list-berita-baru") or card.find("h2") or card.find("h3")
            link_el = title_el.find("a", href=True) if title_el else card.find("a", href=True)
            if not link_el:
                continue

            link = link_el["href"].strip()
            title = link_el.get_text(strip=True)
            if not title or not link or link in seen_urls:
                continue

            slug = self._extract_slug_from_url(link)
            if not slug or slug.startswith("page"):
                continue

            date_el = card.find("span", class_="mh-clock") or card.find("div", class_="headline-date")
            raw_date = date_el.get_text(strip=True) if date_el else ""
            pub_date = self._parse_wib_datetime(raw_date)

            seen_urls.add(link)
            items.append({
                "title": title,
                "url": link,
                "slug": slug,
                "publication_date": pub_date,
            })

        # 2. Check for any additional hero/top market news items
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"].strip()
            if "/market-news/" in href and href not in seen_urls and not href.endswith("/market-news"):
                slug = self._extract_slug_from_url(href)
                if not slug or slug.startswith("page"):
                    continue
                title = a_tag.get_text(strip=True)
                if len(title) > 15:  # Valid title string
                    seen_urls.add(href)
                    items.append({
                        "title": title,
                        "url": href,
                        "slug": slug,
                        "publication_date": datetime.now(timezone.utc),
                    })

        return items

    async def _hydrate_amp_article(
        self, client: httpx.AsyncClient, slug: str, fallback_title: str
    ) -> str:
        """
        Fetches AMP version of article for clean paragraph extraction without ads or JS scripts.
        """
        amp_url = f"{self.AMP_BASE_URL}/{slug}"
        try:
            response = await client.get(amp_url, timeout=10.0)
            if response.status_code != 200:
                logger.warning(f"AMP returned status {response.status_code} for slug {slug}")
                return fallback_title

            soup = BeautifulSoup(response.text, "html.parser")
            article_div = soup.find("div", class_="article")
            if not article_div:
                return fallback_title

            paragraphs = [
                p.get_text(strip=True)
                for p in article_div.find_all("p")
                if p.get_text(strip=True)
            ]

            if paragraphs:
                return f"{fallback_title}\n\n" + "\n\n".join(paragraphs)
            return fallback_title
        except Exception as e:
            logger.debug(f"Failed to hydrate AMP article for {slug}: {e}")
            return fallback_title

    async def scrape(self) -> list[ScrapedRawDocument]:
        """
        Asynchronously fetches market-news listing, hydrates clean AMP article bodies,
        extracts official BEI tickers, caches results, and returns list of ScrapedRawDocument.
        """
        documents: list[ScrapedRawDocument] = []
        try:
            logger.info("Fetching IDXChannel Market News listing", url=self.LISTING_URL)
            listing_html = await self._fetch_html(self.LISTING_URL)
            items = self._parse_listing(listing_html)
            logger.info(f"Discovered {len(items)} market news items from IDXChannel")

            if not items:
                return []

            # Bounded concurrency for hydrating AMP article details
            semaphore = asyncio.Semaphore(5)
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }

            async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
                async def _hydrate_item(it: dict[str, Any]) -> ScrapedRawDocument:
                    async with semaphore:
                        raw_text = await self._hydrate_amp_article(
                            client, it["slug"], it["title"]
                        )
                        ticker = extract_idx_ticker_from_text(title=it["title"], text=raw_text)
                        return ScrapedRawDocument(
                            ticker=ticker,
                            title=it["title"],
                            source_url=it["url"],
                            publication_date=it["publication_date"],
                            raw_text=raw_text,
                            source_name=self.SOURCE_NAME,
                        )

                tasks = [_hydrate_item(it) for it in items]
                documents = await asyncio.gather(*tasks)

            # Persist scraped results to cache
            self.save_to_cache(documents)
            logger.info(f"Successfully scraped & cached {len(documents)} documents from IDXChannel")

        except Exception as e:
            logger.error("Failed to scrape IDXChannel Market News", error=str(e))

        return documents

    async def scrape_by_ticker(self, ticker: str) -> list[ScrapedRawDocument]:
        """
        Scrapes IDXChannel articles and filters those matching the specified ticker.
        """
        all_docs = await self.scrape()
        target = ticker.upper().strip()
        filtered: list[ScrapedRawDocument] = []
        for doc in all_docs:
            if doc.ticker == target or target in doc.title.upper() or target in doc.raw_text.upper():
                filtered.append(doc)
        return filtered
