import asyncio
from collections import deque
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from abc import ABC, abstractmethod
from typing import Any
import feedparser
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

from app.schemas.event_schema import ScrapedRawDocument
from app.services.sector_mapping import extract_idx_ticker_from_text
from app.utils.http_client import get_http_client
from app.utils.logger import get_logger

import time

logger = get_logger("scrapers.base")

_MAX_CACHE_ENTRIES = 1500
_COMPACT_TRIGGER_BYTES = 4 * 1024 * 1024

# Filters out sensational retail broker stock-pick lists before caching or analysis.
_RETAIL_BROKER_NOISE_PATTERNS = (
    "simak analisa",
    "perhatikan saham",
    "cek analisa",
    "rekomendasi saham",
    "menu saham",
    "ide trading",
    "saham pilihan sekuritas",
    "saham potensi cuan",
    "saham berpeluang cuan",
    "rekomendasi teknikal",
    "analisa teknikal",
    "analisis teknikal",
    "saham layak cermati",
    "saham untuk trading",
    "saham pilihan hari ini",
    "rekomendasi broker",
    "menu trading",
    "pilihan saham hari ini",
    "cermati saham pilihan",
    "pantau saham",
    "koleksi saham ini",
    "saham potensial cuan",
    "rekomendasi analis",
    "saham jagoan sekuritas",
    "saham-saham pilihan sekuritas",
    "ide trading harian",
    "rekomendasi beli sekuritas",
    "rekomendasi beli analis",
    "saham pilihan analis",
    "saham potensial profit",
    "cermati saham-saham ini",
    "saham pilihan:",
    "menu saham hari ini",
    "rekomendasi saham hari ini",
    "saham yang patut dicermati",
    "daftar saham pilihan",
    "saham pilihan bursa",
)


def is_retail_broker_noise(title: str) -> bool:
    """
    Evaluates whether an article title is a retail broker call noise pattern.
    Returns True if title should be skipped/dropped before caching or cognitive analysis.
    """
    if not title:
        return False
    t_clean = title.lower().strip()
    return any(pat in t_clean for pat in _RETAIL_BROKER_NOISE_PATTERNS)


class CircuitBreaker:
    """
    Enterprise Circuit Breaker pattern to protect against external downstream failures.
    States:
      - CLOSED: Normal operation. Requests pass through.
      - OPEN: Tripped. Requests immediately rejected (fast-fail) during cooldown.
      - HALF_OPEN: Cooldown expired. Allows a trial execution to test recovery.
    """

    def __init__(self, failure_threshold: int = 4, recovery_cooldown_seconds: float = 600.0):
        self.failure_threshold = failure_threshold
        self.recovery_cooldown_seconds = recovery_cooldown_seconds
        self.failure_count = 0
        self.state = "CLOSED"
        self.last_state_change = time.time()

    def is_available(self) -> bool:
        now = time.time()
        if self.state == "OPEN":
            if now - self.last_state_change >= self.recovery_cooldown_seconds:
                self.state = "HALF_OPEN"
                self.last_state_change = now
                return True
            return False
        return True

    def record_success(self):
        self.failure_count = 0
        self.state = "CLOSED"
        self.last_state_change = time.time()

    def record_failure(self):
        self.failure_count += 1
        self.last_state_change = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"


class BaseScraper(ABC):
    """
    Abstract base scraper class following Open/Closed Principle (OCP).
    New data sources can be integrated by implementing this async interface.
    Organizes cache directories by domain: idx, us, macro, btc, xau.
    """

    def __init__(
        self,
        source_name: str,
        category: str = "idx",
        failure_threshold: int = 4,
        recovery_cooldown_seconds: float = 600.0,
    ):
        self.source_name = source_name
        cat = category.lower().strip()
        self.category = "macro" if cat == "xau" else cat
        self.root_cache_dir = Path(__file__).resolve().parent.parent.parent / "cache"
        self.cache_dir = self.root_cache_dir / self.category
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=failure_threshold,
            recovery_cooldown_seconds=recovery_cooldown_seconds,
        )

    @staticmethod
    def _doc_cache_key(doc_dict: dict[str, Any]) -> tuple[str, str]:
        raw_url = str(doc_dict.get("source_url") or "").split("?")[0].strip().lower()
        title = str(doc_dict.get("title") or "").strip().lower()
        return raw_url, title

    def save_to_cache(self, documents: list[ScrapedRawDocument], category: str | None = None):
        """Save deduplicated documents to a bounded JSON Lines ring file."""
        if not documents:
            return

        clean_docs = [doc for doc in documents if not is_retail_broker_noise(doc.title)]
        if not clean_docs:
            return

        cat = (category.lower().strip() if category else self.category)
        cat = "macro" if cat == "xau" else cat
        target_dir = self.root_cache_dir / cat
        target_dir.mkdir(parents=True, exist_ok=True)
        file_path = target_dir / f"{self.source_name.lower()}_history.jsonl"

        existing_lines: list[str] = []
        seen_keys: set[tuple[str, str]] = set()
        needs_compaction = False

        if file_path.exists():
            try:
                file_size = file_path.stat().st_size
                needs_compaction = file_size >= _COMPACT_TRIGGER_BYTES
                with open(file_path, "r", encoding="utf-8") as f:
                    tail_lines = list(deque(f, maxlen=_MAX_CACHE_ENTRIES))
                for raw_line in tail_lines:
                    stripped = raw_line.strip()
                    if not stripped:
                        continue
                    try:
                        parsed = json.loads(stripped)
                        k = self._doc_cache_key(parsed)
                        if k not in seen_keys:
                            seen_keys.add(k)
                            existing_lines.append(stripped)
                    except Exception:
                        continue
                if len(tail_lines) >= _MAX_CACHE_ENTRIES:
                    needs_compaction = True
            except Exception as exc:
                logger.warning(f"Failed inspecting cache {file_path}: {exc}")

        new_serialized: list[str] = []
        for doc in clean_docs:
            doc_dict = doc.model_dump(mode="json")
            k = self._doc_cache_key(doc_dict)
            if k in seen_keys:
                continue
            seen_keys.add(k)
            new_serialized.append(json.dumps(doc_dict, ensure_ascii=False))

        if not new_serialized and not needs_compaction:
            return

        if needs_compaction or (len(existing_lines) + len(new_serialized) > _MAX_CACHE_ENTRIES):
            merged = (existing_lines + new_serialized)[-_MAX_CACHE_ENTRIES:]
            tmp_path = file_path.with_suffix(".jsonl.tmp")
            with open(tmp_path, "w", encoding="utf-8") as f:
                for line in merged:
                    f.write(line + "\n")
            os.replace(tmp_path, file_path)
            return

        with open(file_path, "a", encoding="utf-8") as f:
            for line in new_serialized:
                f.write(line + "\n")

    def load_from_cache(self, category: str | None = None, limit: int | None = 100) -> list[ScrapedRawDocument]:
        """
        Loads cached documents from JSON Lines history file with dual-path fallback.
        Uses tail-reading via collections.deque(maxlen=limit) to prevent memory spikes
        and event-loop starvation when history files grow into tens of megabytes.
        """
        cat = (category.lower().strip() if category else self.category)
        cat = "macro" if cat == "xau" else cat
        target_dir = self.root_cache_dir / cat
        file_path = target_dir / f"{self.source_name.lower()}_history.jsonl"

        # Fallback to root cache if not found in category folder
        if not file_path.exists():
            root_fallback = self.root_cache_dir / f"{self.source_name.lower()}_history.jsonl"
            if root_fallback.exists():
                file_path = root_fallback
            else:
                return []

        lines_to_parse = []
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                if limit and limit > 0:
                    from collections import deque
                    lines_to_parse = list(deque(f, maxlen=limit))
                else:
                    lines_to_parse = f.readlines()
        except Exception as e:
            logger.warning(f"Error reading cache file {file_path}: {e}")
            return []

        docs = []
        for line in lines_to_parse:
            line = line.strip()
            if line:
                try:
                    docs.append(ScrapedRawDocument.model_validate_json(line))
                except Exception:
                    pass
        return docs

    @abstractmethod
    async def scrape(self) -> list[ScrapedRawDocument]:
        """
        Asynchronously fetches and parses documents from target source.
        Returns a list of standardized ScrapedRawDocument DTOs.
        """
        pass


class BaseRSSScraper(BaseScraper):
    """
    Reusable Base RSS Scraper handling HTTP fetch with retry, XML parsing,
    HTML summary sanitization, and BEI ticker extraction.
    Eliminates duplicate boilerplate across CNBC, Kontan, Google News scrapers.
    """

    RSS_ENDPOINT: str = ""
    _http_cache: dict[str, dict[str, Any]] = {}

    def __init__(self, source_name: str, endpoint: str | None = None, category: str = "idx"):
        super().__init__(source_name=source_name, category=category)
        if endpoint:
            self.RSS_ENDPOINT = endpoint

    def _get_conditional_headers(self, target: str) -> dict[str, str]:
        """Builds stealth HTTP headers with conditional ETag and If-Modified-Since if cached."""
        from app.utils.scraper_guard import UniversalScraperGuard
        headers = UniversalScraperGuard.get_stealth_headers(target)
        cached_meta = self._http_cache.get(target, {})
        if cached_meta.get("etag"):
            headers["If-None-Match"] = cached_meta["etag"]
        if cached_meta.get("last_modified"):
            headers["If-Modified-Since"] = cached_meta["last_modified"]
        return headers

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def _fetch_rss(self, endpoint: str | None = None) -> Any:
        from app.utils.scraper_guard import UniversalScraperGuard
        target = endpoint or self.RSS_ENDPOINT
        if not UniversalScraperGuard.is_domain_available(target):
            logger.debug(f"ScraperGuard circuit OPEN for {target}; returning empty feed.")
            return feedparser.parse("")

        headers = self._get_conditional_headers(target)
        cached_meta = self._http_cache.get(target, {})

        await UniversalScraperGuard.pace(target)
        client = get_http_client()
        response = await client.get(target, headers=headers, timeout=15.0)
        UniversalScraperGuard.record_response(target, response.status_code, response.text if response.status_code != 200 else "")

        if response.status_code == 304 and cached_meta.get("content"):
            logger.debug(f"HTTP 304 Not Modified for {self.source_name} ({target}). Serving from memory cache.")
            return await asyncio.to_thread(feedparser.parse, cached_meta["content"])

        response.raise_for_status()

        etag = response.headers.get("etag")
        last_modified = response.headers.get("last-modified")
        self._http_cache[target] = {
            "etag": etag,
            "last_modified": last_modified,
            "content": response.text,
        }

        return await asyncio.to_thread(feedparser.parse, response.text)

    def _extract_ticker(self, title: str, text: str = "") -> str:
        return extract_idx_ticker_from_text(title=title, text=text)

    def _parse_feed(
        self, feed: Any, max_items: int = 25, forced_ticker: str | None = None
    ) -> list[ScrapedRawDocument]:
        documents: list[ScrapedRawDocument] = []
        for entry in getattr(feed, "entries", [])[:max_items]:
            title = getattr(entry, "title", "").strip()
            if is_retail_broker_noise(title):
                logger.debug(f"Skipping retail broker call noise in feed: {title}")
                continue
            link = getattr(entry, "link", "")
            summary_html = getattr(entry, "summary", "")
            summary = BeautifulSoup(summary_html, "html.parser").get_text().strip()

            if forced_ticker:
                search_text = f"{title} {summary}".lower()
                ticker = self._extract_ticker(title=title, text=summary)
                if forced_ticker.lower() not in search_text and ticker != forced_ticker:
                    continue
                ticker = forced_ticker
            else:
                ticker = self._extract_ticker(title=title, text=summary)

            published_parsed = getattr(entry, "published_parsed", None)
            if published_parsed:
                pub_date = datetime(*published_parsed[:6], tzinfo=timezone.utc)
            else:
                pub_date = datetime.now(timezone.utc)

            doc = ScrapedRawDocument(
                ticker=ticker,
                title=title,
                source_url=link,
                publication_date=pub_date,
                raw_text=f"{title}\n\n{summary}",
                source_name=self.source_name,
            )
            documents.append(doc)
        return documents

    async def scrape(self) -> list[ScrapedRawDocument]:
        if not self.circuit_breaker.is_available():
            logger.warning(f"Circuit breaker is OPEN for {self.source_name}. Bypassing network fetch and serving from cache.")
            return self.load_from_cache()

        documents: list[ScrapedRawDocument] = []
        try:
            feed = await self._fetch_rss()
            documents = self._parse_feed(feed, max_items=25)
            self.circuit_breaker.record_success()
        except Exception as e:
            self.circuit_breaker.record_failure()
            logger.error(f"Failed to scrape {self.source_name} (failures={self.circuit_breaker.failure_count}, state={self.circuit_breaker.state})", error=str(e))
        self.save_to_cache(documents)
        return documents

    async def scrape_by_ticker(self, ticker: str) -> list[ScrapedRawDocument]:
        if not self.circuit_breaker.is_available():
            logger.warning(f"Circuit breaker is OPEN for {self.source_name}. Skipping scrape_by_ticker for {ticker}.")
            return []

        documents: list[ScrapedRawDocument] = []
        try:
            feed = await self._fetch_rss()
            documents = self._parse_feed(feed, max_items=50, forced_ticker=ticker)
            self.circuit_breaker.record_success()
        except Exception as e:
            self.circuit_breaker.record_failure()
            logger.error(f"Failed to scrape_by_ticker for {ticker} from {self.source_name} (failures={self.circuit_breaker.failure_count})", error=str(e))
        return documents

