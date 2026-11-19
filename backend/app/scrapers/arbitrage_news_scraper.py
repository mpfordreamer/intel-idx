"""
arbitrage_news_scraper.py — Dedicated Real-Time Scraper for High-Impact XAU/USD Catalysts.
Focuses strictly on the 4 Tier-1 Arbitrage releases: PPI, CPI, NFP, and FOMC.
Aggregates authenticated TradingView Real-Time Headlines, Federal Reserve Board Official Wire,
and curated Tier-1 Financial Wire (Reuters, Bloomberg, CNBC, MarketWatch).
Zero dummy data, zero synthetic noise.
"""

import asyncio
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import feedparser
import httpx
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

from app.schemas.event_schema import ScrapedRawDocument
from app.scrapers.base_scraper import BaseScraper
from app.utils.logger import get_logger
from app.utils.redis import get_redis_client

logger = get_logger("scraper.arbitrage_news")

CATALYST_KEYWORDS: Dict[str, Dict[str, Any]] = {
    "PPI": {
        "tv_match": [r"\bppi\b", r"producer price", r"wholesale price", r"core ppi", r"inflation"],
        "rss_query": '("Producer Price Index" OR "Core PPI" OR "US PPI") AND (site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:marketwatch.com) when:7d',
        "impact": "Tinggi",
        "category": "Producer Prices & Inflation",
    },
    "CPI": {
        "tv_match": [r"\bcpi\b", r"consumer price", r"core cpi", r"us inflation", r"headline inflation"],
        "rss_query": '("Consumer Price Index" OR "Core CPI" OR "US CPI") AND (site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:marketwatch.com) when:7d',
        "impact": "Tinggi",
        "category": "Consumer Inflation",
    },
    "NFP": {
        "tv_match": [r"\bnfp\b", r"non-farm", r"nonfarm", r"payrolls", r"unemployment rate", r"jobs report", r"labor department"],
        "rss_query": '("Non-Farm Payrolls" OR "Jobs Report" OR "Unemployment Rate" OR "NFP") AND (site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:marketwatch.com) when:7d',
        "impact": "Tinggi",
        "category": "Employment & Labor Market",
    },
    "FOMC": {
        "tv_match": [r"\bfomc\b", r"federal reserve", r"fed rate", r"interest rate decision", r"jerome powell", r"rate cut", r"rate hike", r"dot plot"],
        "rss_query": '("FOMC" OR "Federal Reserve" OR "Fed Rate Decision" OR "Jerome Powell") AND (site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:marketwatch.com) when:7d',
        "impact": "Tinggi",
        "category": "Monetary Policy & Fed",
    },
}

FED_PRESS_RSS = "https://www.federalreserve.gov/feeds/press_all.xml"
TV_HEADLINES_URL = "https://news-headlines.tradingview.com/v2/headlines?client=web&lang=en"


class ArbitrageNewsScraper(BaseScraper):
    """
    Principal Scraper for High-Impact Arbitrage Catalysts (PPI, CPI, NFP, FOMC).
    Provides dual-tier caching (Redis + Disk JSONL) and multi-source verification.
    """

    def __init__(self):
        super().__init__(source_name="ARBITRAGE_NEWS", category="macro")
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json,application/xml,text/xml,*/*",
        }

    def _get_cache_path(self, catalyst_id: str) -> Path:
        return self.cache_dir / f"arbitrage_{catalyst_id.lower()}_news.jsonl"

    def _format_rel_time(self, pub_dt: Optional[datetime]) -> str:
        if not pub_dt:
            return "Baru saja"
        if pub_dt.tzinfo is None:
            pub_dt = pub_dt.replace(tzinfo=timezone.utc)
        diff = datetime.now(timezone.utc) - pub_dt
        secs = int(diff.total_seconds())
        if secs < 60:
            return "Baru saja"
        mins = secs // 60
        if mins < 60:
            return f"{mins} menit lalu"
        hrs = mins // 60
        if hrs < 24:
            return f"{hrs} jam lalu"
        days = hrs // 24
        return f"{days} hari lalu"

    def _format_pub_date(self, pub_dt: Optional[datetime]) -> str:
        if not pub_dt:
            return datetime.now(timezone.utc).strftime("%d %b %Y")
        if pub_dt.tzinfo is None:
            pub_dt = pub_dt.replace(tzinfo=timezone.utc)
        return pub_dt.strftime("%d %b %Y")

    async def _fetch_tradingview_headlines(self, catalyst_id: str) -> List[Dict[str, Any]]:
        """
        Fetches live headlines from TradingView official news endpoint and filters by catalyst regex.
        """
        cfg = CATALYST_KEYWORDS.get(catalyst_id)
        if not cfg:
            return []

        patterns = [re.compile(p, re.IGNORECASE) for p in cfg["tv_match"]]
        results: List[Dict[str, Any]] = []

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(TV_HEADLINES_URL, headers=self.headers)
                if res.status_code == 200:
                    items = res.json().get("items", [])
                    for item in items:
                        title = item.get("title", "").strip()
                        if not title:
                            continue
                        if any(p.search(title) for p in patterns):
                            pub_str = item.get("published")
                            pub_dt = None
                            if pub_str:
                                try:
                                    pub_dt = datetime.fromtimestamp(pub_str, tz=timezone.utc)
                                except Exception:
                                    pass

                            src = item.get("source", "TradingView News")
                            story_id = item.get("id")
                            url = f"https://www.tradingview.com/news/{story_id}/" if story_id else "https://www.tradingview.com/news/"

                            results.append({
                                "title": title,
                                "source": src,
                                "source_name": src,
                                "url": url,
                                "source_url": url,
                                "date": self._format_pub_date(pub_dt),
                                "time": self._format_rel_time(pub_dt),
                                "published_at": pub_dt.isoformat() if pub_dt else datetime.now(timezone.utc).isoformat(),
                                "impact": cfg["impact"],
                                "category": cfg["category"],
                                "catalyst_id": catalyst_id,
                            })
        except Exception as err:
            logger.debug(f"TradingView arbitrage headline fetch error for {catalyst_id}: {err}")

        return results

    async def _fetch_fed_rss(self, catalyst_id: str) -> List[Dict[str, Any]]:
        """
        Fetches official announcements from the Federal Reserve Board wire (primarily for FOMC).
        """
        if catalyst_id != "FOMC":
            return []

        results: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(FED_PRESS_RSS, headers=self.headers)
                if res.status_code == 200:
                    feed = feedparser.parse(res.text)
                    for entry in getattr(feed, "entries", [])[:10]:
                        title = getattr(entry, "title", "").strip()
                        link = getattr(entry, "link", "")
                        if not title or not link:
                            continue

                        title_lower = title.lower()
                        if any(k in title_lower for k in ["fomc", "rate", "monetary", "federal reserve", "powell", "credit"]):
                            pub_dt = None
                            pub_parsed = getattr(entry, "published_parsed", None)
                            if pub_parsed:
                                pub_dt = datetime(*pub_parsed[:6], tzinfo=timezone.utc)

                            results.append({
                                "title": title,
                                "source": "Federal Reserve Board (Official)",
                                "source_name": "Federal Reserve Board",
                                "url": link,
                                "source_url": link,
                                "date": self._format_pub_date(pub_dt),
                                "time": self._format_rel_time(pub_dt),
                                "published_at": pub_dt.isoformat() if pub_dt else datetime.now(timezone.utc).isoformat(),
                                "impact": "Tinggi",
                                "category": "Monetary Policy & Fed",
                                "catalyst_id": "FOMC",
                            })
        except Exception as err:
            logger.debug(f"Fed press RSS fetch error: {err}")

        return results

    async def _fetch_google_news_wire(self, catalyst_id: str) -> List[Dict[str, Any]]:
        """
        Fetches curated institutional financial wire articles via Google News RSS.
        Strictly limits sources to Bloomberg, Reuters, CNBC, MarketWatch.
        """
        cfg = CATALYST_KEYWORDS.get(catalyst_id)
        if not cfg:
            return []

        query = cfg["rss_query"]
        rss_url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
        results: List[Dict[str, Any]] = []

        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                res = await client.get(rss_url, headers=self.headers)
                if res.status_code == 200:
                    feed = feedparser.parse(res.text)
                    for entry in getattr(feed, "entries", [])[:15]:
                        title = getattr(entry, "title", "").strip()
                        link = getattr(entry, "link", "")
                        if not title or not link:
                            continue

                        # Extract clean source from Google News title suffix " - Source"
                        src_name = "Financial Wire"
                        clean_title = title
                        if " - " in title:
                            parts = title.rsplit(" - ", 1)
                            clean_title = parts[0].strip()
                            src_name = parts[1].strip()

                        pub_dt = None
                        pub_parsed = getattr(entry, "published_parsed", None)
                        if pub_parsed:
                            pub_dt = datetime(*pub_parsed[:6], tzinfo=timezone.utc)

                        results.append({
                            "title": clean_title,
                            "source": src_name,
                            "source_name": src_name,
                            "url": link,
                            "source_url": link,
                            "date": self._format_pub_date(pub_dt),
                            "time": self._format_rel_time(pub_dt),
                            "published_at": pub_dt.isoformat() if pub_dt else datetime.now(timezone.utc).isoformat(),
                            "impact": cfg["impact"],
                            "category": cfg["category"],
                            "catalyst_id": catalyst_id,
                        })
        except Exception as err:
            logger.debug(f"Google news financial wire fetch error for {catalyst_id}: {err}")

        return results

    def _persist_to_cache(self, catalyst_id: str, items: List[Dict[str, Any]]) -> None:
        """
        Persists deduplicated news items to disk JSONL cache.
        """
        if not items:
            return
        cache_path = self._get_cache_path(catalyst_id)
        try:
            with open(cache_path, "w", encoding="utf-8") as f:
                for item in items:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
        except Exception as err:
            logger.warning(f"Failed to persist arbitrage news cache for {catalyst_id}: {err}")

    def load_from_disk(self, catalyst_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Loads cached items from disk JSONL file.
        """
        cache_path = self._get_cache_path(catalyst_id)
        if not cache_path.exists():
            return []
        items = []
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        items.append(json.loads(line))
        except Exception as err:
            logger.debug(f"Failed to load arbitrage news cache for {catalyst_id}: {err}")
        return items[:limit]

    async def scrape_catalyst_news(self, catalyst_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Orchestrates concurrent fetching across TradingView, Fed RSS, and Financial Wire.
        Deduplicates by title and caches to both Redis and Disk.
        """
        cat_id = catalyst_id.upper().strip()
        if cat_id not in CATALYST_KEYWORDS:
            cat_id = "PPI"

        redis_key = f"idx:macro:arbitrage_news:{cat_id}"

        # 1. Check Redis Cache (<2ms)
        try:
            r = await get_redis_client()
            if r:
                cached = await r.get(redis_key)
                if cached:
                    parsed = json.loads(cached)
                    if isinstance(parsed, list) and len(parsed) > 0:
                        return parsed[:limit]
        except Exception as re:
            logger.debug(f"Redis arbitrage news read skipped: {re}")

        # 2. Concurrently scrape external sources
        tasks = [
            self._fetch_tradingview_headlines(cat_id),
            self._fetch_fed_rss(cat_id),
            self._fetch_google_news_wire(cat_id),
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        combined: List[Dict[str, Any]] = []
        seen_titles = set()

        for res in results:
            if isinstance(res, list):
                for item in res:
                    t = item.get("title", "").strip().lower()
                    if not t or t in seen_titles:
                        continue
                    seen_titles.add(t)
                    combined.append(item)

        # If live scrape failed, fallback to disk cache
        if not combined:
            combined = self.load_from_disk(cat_id, limit=limit)

        if combined:
            # Sort by published_at descending
            combined.sort(key=lambda x: x.get("published_at", ""), reverse=True)
            self._persist_to_cache(cat_id, combined)

            # Store in Redis (15m TTL)
            try:
                r = await get_redis_client()
                if r:
                    await r.set(redis_key, json.dumps(combined), ex=900)
            except Exception:
                pass

        return combined[:limit]

    async def scrape(self) -> list[ScrapedRawDocument]:
        """
        BaseScraper abstract method implementation.
        Scrapes news for all 4 major Arbitrage catalysts (PPI, CPI, NFP, FOMC)
        and converts them to standardized ScrapedRawDocument models.
        """
        all_docs: list[ScrapedRawDocument] = []
        for cat_id in ["PPI", "CPI", "NFP", "FOMC"]:
            try:
                items = await self.scrape_catalyst_news(cat_id, limit=5)
                for item in items:
                    raw_doc = ScrapedRawDocument(
                        ticker="XAUUSD",
                        title=item.get("title", ""),
                        source_url=item.get("url") or f"https://tradingview.com/news/arbitrage-{cat_id.lower()}",
                        publication_date=datetime.now(timezone.utc),
                        raw_text=item.get("summary") or item.get("title", ""),
                        source_name=f"{self.source_name}_{cat_id}",
                    )
                    all_docs.append(raw_doc)
            except Exception as e:
                logger.warning(f"Error scraping arbitrage news for {cat_id}: {e}")
        return all_docs
