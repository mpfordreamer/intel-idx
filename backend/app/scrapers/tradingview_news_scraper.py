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
    NON_US_EXCHANGE_PREFIXES,
)
from app.utils.logger import get_logger

logger = get_logger("scraper.tradingview_news")


class TradingViewNewsScraper(BaseScraper):
    """
    Scraper for TradingView real-time financial headlines feed.
    Aggregates multi-market news (S&P 500, NASDAQ, Commodities: Gold, Silver, Tin, Aluminium, Oil, etc.).
    Fast, real-time, non-blocking, and free of CAPTCHA.
    Strictly isolated for pure US Capital Markets; drops Indonesian, European, Canadian, Asian, and other foreign markets.
    """

    HEADLINES_ENDPOINT_EN = "https://news-headlines.tradingview.com/v2/headlines?client=web&lang=en"
    STORY_ENDPOINT_EN = "https://news-headlines.tradingview.com/v2/story?id={story_id}&client=web&lang=en"

    def __init__(self):
        super().__init__(source_name="TRADINGVIEW_REALTIME", category="us")

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=0.5, min=1, max=2),
        reraise=True,
    )
    async def _fetch_headlines(self, url: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=4.0) as client:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "Accept": "application/json",
            }
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.json()

    @staticmethod
    def _extract_ast_text(node: Any) -> str:
        """
        Recursively extracts human-readable text from TradingView astDescription nodes.
        Preserves paragraph and heading structures.
        """
        if isinstance(node, str):
            return node
        if isinstance(node, list):
            return "".join(TradingViewNewsScraper._extract_ast_text(child) for child in node)
        if isinstance(node, dict):
            text = ""
            if "value" in node and isinstance(node["value"], str):
                text += node["value"]
            if "text" in node and isinstance(node["text"], str):
                text += node["text"]
            if "children" in node and isinstance(node["children"], list):
                child_text = "".join(TradingViewNewsScraper._extract_ast_text(c) for c in node["children"])
                node_type = node.get("type", "")
                if node_type in {"p", "h1", "h2", "h3", "h4", "li", "blockquote"}:
                    text += child_text + "\n\n"
                else:
                    text += child_text
            return text
        return ""

    async def _fetch_story_detail(self, client: httpx.AsyncClient, story_id: str) -> str:
        """
        Fetches full story text from TradingView story endpoint.
        Returns combined shortDescription and parsed astDescription.
        """
        url = self.STORY_ENDPOINT_EN.format(story_id=story_id)
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json",
        }
        try:
            resp = await client.get(url, headers=headers, timeout=3.0)
            if resp.status_code == 200:
                story_data = resp.json()
                short_desc = story_data.get("shortDescription", "").strip()
                ast_desc = story_data.get("astDescription")
                ast_text = self._extract_ast_text(ast_desc).strip() if ast_desc else ""

                parts = []
                if short_desc:
                    parts.append(short_desc)
                if ast_text and ast_text != short_desc:
                    parts.append(ast_text)
                return "\n\n".join(parts).strip()
        except Exception as e:
            logger.debug(f"Failed to fetch story detail for {story_id}: {e}")
        return ""

    def _extract_ticker_and_symbols(self, item: dict[str, Any]) -> tuple[str | None, list[str]]:
        """
        Extracts primary US equity ticker and symbols from TradingView payload.
        Strictly limits to US equities (NASDAQ, NYSE, AMEX, CBOE, BATS).
        Rejects Indonesian, European, Canadian (TSX:), Asian, and other foreign markets.
        """
        title = item.get("title", "")
        raw_symbols = []
        related = item.get("relatedSymbols", [])
        if isinstance(related, list):
            for s in related:
                sym = s.get("symbol", "")
                if sym:
                    raw_symbols.append(sym)

        # 1. Strictly drop any Indonesian domestic stocks or corporate disclosures
        if is_indonesian_market_content(title=title, symbols=raw_symbols):
            return None, []

        # 2. Strictly drop any non-US global markets (European, Canadian TSX, Asian, foreign currency grants, etc.)
        if is_non_us_global_market(title=title, symbols=raw_symbols):
            return None, []

        # 3. Check if any symbol contains foreign non-US exchange prefix (e.g. TSX:NEO, LSE:MTLN, KRX:SKHY)
        for sym in raw_symbols:
            parts = sym.upper().split(":")
            if len(parts) == 2 and parts[0] in NON_US_EXCHANGE_PREFIXES:
                return None, []

        # Filter symbols for US only
        symbols = [s for s in raw_symbols if not s.startswith("IDX:")]

        # 4. Check for US equity exchange prefixes in symbols (strictly equities/ETFs from US exchanges)
        us_equity_exchanges = {"NASDAQ", "NYSE", "AMEX", "CBOE", "BATS"}
        for sym in symbols:
            parts = sym.split(":")
            if len(parts) == 2 and parts[0].upper() in us_equity_exchanges:
                candidate = parts[1].upper()
                if is_valid_single_stock_ticker(candidate):
                    return candidate, symbols

        # 5. Check title for $TICKER (1-5 chars for valid US stocks / ETFs)
        match_dollar = re.search(r"\$([A-Z]{1,5})\b", title)
        if match_dollar and is_valid_single_stock_ticker(match_dollar.group(1)):
            return match_dollar.group(1).upper(), symbols

        # 6. Only assign "GLOBAL_MACRO" if it matches genuine US macro or US commodities
        if is_valid_us_or_global_macro(title=title, symbols=symbols):
            return "GLOBAL_MACRO", symbols

        # Otherwise drop non-US / noise
        return None, []

    def _parse_items(
        self,
        data: dict[str, Any],
        max_items: int = 50,
        forced_ticker: str | None = None,
        story_details: dict[str, str] | None = None,
    ) -> list[ScrapedRawDocument]:
        story_details = story_details or {}
        documents: list[ScrapedRawDocument] = []
        items = data.get("items", [])
        for item in items[:max_items]:
            title = item.get("title", "").strip()
            if not title:
                continue

            ticker, symbols = self._extract_ticker_and_symbols(item)
            if not ticker:
                continue

            story_path = item.get("storyPath", "")
            source_url = f"https://www.tradingview.com{story_path}" if story_path.startswith("/") else item.get("link", story_path)
            if not source_url:
                source_url = "https://www.tradingview.com/news/"

            pub_timestamp = item.get("published")
            if pub_timestamp:
                pub_date = datetime.fromtimestamp(pub_timestamp, tz=timezone.utc)
            else:
                pub_date = datetime.now(timezone.utc)

            source_provider = item.get("source", "TradingView")

            if forced_ticker:
                search_text = f"{title} {' '.join(symbols)}".lower()
                if forced_ticker.lower() not in search_text and ticker != forced_ticker:
                    continue
                ticker = forced_ticker

            sym_str = ", ".join(symbols) if symbols else "General Market"
            story_id = item.get("id", "")
            full_body = story_details.get(story_id, "").strip()

            if full_body:
                raw_text = f"{title}\n\n{full_body}\n\nPenerbit: {source_provider}\nSimbol Terkait: {sym_str}"
            else:
                raw_text = f"{title}\n\nPenerbit: {source_provider}\nSimbol Terkait: {sym_str}"

            doc = ScrapedRawDocument(
                ticker=ticker,
                title=title,
                source_url=source_url,
                publication_date=pub_date,
                raw_text=raw_text,
                source_name=self.source_name,
            )
            documents.append(doc)
        return documents

    async def scrape(self, max_items: int = 15) -> list[ScrapedRawDocument]:
        """
        Fetches real-time US and Global financial market headlines and deep story details.
        Standardizes to ScrapedRawDocument DTOs. Strictly excludes Indonesian local feeds.
        Default max_items=15 ensures lightning-fast execution (<2s) and prevents connection timeouts.
        """
        documents: list[ScrapedRawDocument] = []
        try:
            res_en = await self._fetch_headlines(self.HEADLINES_ENDPOINT_EN)
            if isinstance(res_en, dict):
                items = res_en.get("items", [])

                # Pre-filter candidate items to fetch full story details concurrently
                candidate_items = []
                for item in items[:max_items]:
                    ticker, _ = self._extract_ticker_and_symbols(item)
                    if ticker and item.get("id"):
                        candidate_items.append(item)

                story_details: dict[str, str] = {}
                if candidate_items:
                    async with httpx.AsyncClient(timeout=4.0) as client:
                        tasks = [self._fetch_story_detail(client, item["id"]) for item in candidate_items]
                        results = await asyncio.gather(*tasks, return_exceptions=True)
                        for item, res in zip(candidate_items, results):
                            if isinstance(res, str) and res:
                                story_details[item["id"]] = res

                documents.extend(self._parse_items(res_en, max_items=max_items, story_details=story_details))
        except Exception as e:
            logger.error("Failed to scrape TradingView US headlines with details", error=str(e))

        # Deduplicate documents in memory by title
        seen_titles = set()
        unique_docs: list[ScrapedRawDocument] = []
        for doc in documents:
            if doc.title not in seen_titles:
                seen_titles.add(doc.title)
                unique_docs.append(doc)

        self.save_to_cache(unique_docs)
        return unique_docs

    async def scrape_by_ticker(self, ticker: str) -> list[ScrapedRawDocument]:
        """On-demand scrape for a specific stock ticker."""
        all_docs = await self.scrape()
        return [d for d in all_docs if d.ticker.upper() == ticker.upper() or ticker.lower() in d.title.lower()]
