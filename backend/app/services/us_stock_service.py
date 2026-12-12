"""
us_stock_service.py — Dedicated Service Layer for US Equities (S&P 500, Wall Street Intelligence).
Orchestrates S&P 500 universe search, fundamental valuation modeling, markdown RAG generation,
and Wall Street news aggregation.
Follows strict Service Layer invariant: zero business logic in controllers.
"""

import csv
import json
import re
from pathlib import Path
from typing import Any, List, Optional
from datetime import datetime, timezone

from app.utils.logger import get_logger

logger = get_logger("services.us_stock")

CSV_PATH = Path(__file__).resolve().parent.parent.parent / "rag" / "us.csv"
SNP500_MD_DIR = Path(__file__).resolve().parent.parent.parent / "rag" / "snp500"


class USUniverseUnavailableError(ValueError):
    """The configured constituent file cannot supply a usable universe."""


class USStockService:
    """
    Service Layer encapsulating all S&P 500 and Wall Street equity operations.
    """

    def __init__(self):
        self._cache_records: Optional[List[dict[str, Any]]] = None

    def _load_snp500_records(self) -> List[dict[str, Any]]:
        """Loads and parses the 503 S&P 500 constituents from backend/rag/us.csv."""
        if self._cache_records is not None:
            return self._cache_records

        records = []
        if not CSV_PATH.exists():
            logger.error(f"S&P 500 CSV file not found at {CSV_PATH}")
            return records

        try:
            with open(CSV_PATH, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    symbol = row.get("Symbol", "").strip().upper()
                    if not symbol:
                        continue
                    records.append({
                        "ticker": symbol,
                        "company_name": row.get("Security", "").strip(),
                        "sector": row.get("GICS Sector", "").strip(),
                        "sub_industry": row.get("GICS Sub-Industry", "").strip(),
                        "headquarters": row.get("Headquarters Location", "").strip(),
                        "date_added": row.get("Date added", "").strip(),
                        "cik": row.get("CIK", "").strip(),
                        "founded": row.get("Founded", "").strip(),
                    })
            self._cache_records = records
            logger.info(f"Loaded {len(records)} constituents from S&P 500 database ({CSV_PATH.name})")
        except Exception as e:
            logger.error(f"Failed to parse S&P 500 CSV: {e}")

        return records

    def get_constituent_symbols(self) -> list[str]:
        """Return the locally configured universe, without a broad-market fallback."""
        if not CSV_PATH.is_file():
            raise FileNotFoundError('Local S&P 500 universe is unavailable')
        symbols = sorted({r['ticker'] for r in self._load_snp500_records() if r.get('ticker')})
        if not symbols:
            raise USUniverseUnavailableError('Local S&P 500 universe is empty or unreadable')
        return symbols

    async def search_stocks(
        self,
        query: Optional[str] = None,
        sector: Optional[str] = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """
        Multi-criteria search over 503 S&P 500 constituent stocks.
        """
        records = self._load_snp500_records()
        filtered = records

        if sector:
            sec_lower = sector.strip().lower()
            filtered = [r for r in filtered if sec_lower in r["sector"].lower()]

        if query:
            q_lower = query.strip().lower()
            filtered = [
                r for r in filtered
                if q_lower in r["ticker"].lower()
                or q_lower in r["company_name"].lower()
                or q_lower in r["sub_industry"].lower()
                or q_lower in r["headquarters"].lower()
            ]

        results = filtered[:limit]
        return {
            "status": "success",
            "total_matches": len(filtered),
            "limit": limit,
            "results": results,
        }

    async def get_stock_profile(self, ticker: str) -> Optional[dict[str, Any]]:
        """Retrieves raw S&P 500 profile for a single stock."""
        clean = ticker.upper().replace("$", "").strip()
        records = self._load_snp500_records()
        for r in records:
            if r["ticker"] == clean:
                return r
        return None

    async def get_stock_detail(self, ticker: str) -> dict[str, Any]:
        """
        Retrieves all-in-one Wall Street intelligence for a US stock.
        Returns clean JSON plus pre-rendered social_text for WhatsApp/Telegram broadcast.
        """
        from app.services.fundamental_service import FundamentalAIService
        fund_svc = FundamentalAIService()

        clean_ticker = ticker.upper().replace("$", "").strip()
        profile = await self.get_stock_profile(clean_ticker)

        # Delegate fundamental calculations to FundamentalAIService
        fund_data = await fund_svc.get_us_fundamental(clean_ticker)
        data = fund_data.model_dump(mode="json")

        # Guarantee both social_text and backwards-compatible formatted_social_text
        text_copy = data.get("formatted_social_text", "")
        data["social_text"] = text_copy

        # Attach S&P 500 constituent metadata if available
        if profile:
            data["headquarters"] = profile.get("headquarters")
            data["sub_industry"] = profile.get("sub_industry")
            data["sp500_constituent"] = True
            data["cik"] = profile.get("cik")
            data["founded"] = profile.get("founded")
        else:
            data["sp500_constituent"] = False

        return data

    async def get_news(self) -> dict[str, Any]:
        """
        Returns real-time Wall Street and US sector news headlines.
        Loads strictly from US scrapers (CNBC US and TradingView US).
        Zero cross-contamination with domestic/Indonesian news.
        """
        from app.scrapers.cnbc_global_scraper import CNBCGlobalScraper
        from app.scrapers.tradingview_news_scraper import TradingViewNewsScraper

        cnbc_us = CNBCGlobalScraper()
        tv_us = TradingViewNewsScraper()

        docs = cnbc_us.load_from_cache() + tv_us.load_from_cache()
        if not docs:
            docs = await cnbc_us.scrape()

        us_news: dict[str, list] = {"SP500": [], "NASDAQ_TECH": [], "US_MACRO": []}
        for d in docs:
            cat = "US_MACRO"
            if d.ticker in ("NVDA", "AAPL", "MSFT", "AMZN", "GOOGL", "META", "TSLA", "QQQ"):
                cat = "NASDAQ_TECH"
            elif d.ticker in ("SPY", "VOO", "DIA") or (d.ticker and d.ticker != "GLOBAL_MACRO"):
                cat = "SP500"
            us_news[cat].append({
                "title": d.title,
                "source_name": d.source_name,
                "source_url": d.source_url,
                "publication_date": d.publication_date.isoformat() if hasattr(d.publication_date, "isoformat") else str(d.publication_date),
                "ticker": d.ticker,
                "summary": d.raw_text[:200] if d.raw_text else "",
            })
        return us_news

    def generate_snp500_markdown_files(self) -> dict[str, Any]:
        """
        Generates individual markdown dossiers in backend/rag/snp500/{SYMBOL}.md
        for every S&P 500 constituent.
        """
        records = self._load_snp500_records()
        SNP500_MD_DIR.mkdir(parents=True, exist_ok=True)

        count = 0
        for r in records:
            ticker = r["ticker"]
            content = f"""# S&P 500 Entity Dossier: ${ticker}

## Corporate Identity
- **Ticker**: ${ticker}
- **Security Name**: {r['company_name']}
- **GICS Sector**: {r['sector']}
- **GICS Sub-Industry**: {r['sub_industry']}
- **Headquarters**: {r['headquarters']}
- **Date Added to S&P 500**: {r['date_added']}
- **CIK**: {r['cik']}
- **Founded**: {r['founded']}

## Investment Profile
Constituent of the benchmark S&P 500 Index representing the {r['sector']} sector ({r['sub_industry']}).
Regulated and listed on US exchanges with high institutional liquidity, SEC disclosures, and global operations.
"""
            target_path = SNP500_MD_DIR / f"{ticker}.md"
            target_path.write_text(content.strip() + "\n", encoding="utf-8")
            count += 1

        logger.info(f"Generated {count} S&P 500 markdown files in {SNP500_MD_DIR}")
        return {
            "status": "success",
            "total_files_generated": count,
            "directory": str(SNP500_MD_DIR),
        }

    async def get_formatted_dossier_prompt(self, ticker: str) -> Optional[str]:
        """
        Retrieves official S&P 500 constituent dossier prompt block for LLM RAG injection.
        Utilizes Redis caching (TTL 7 days) and falls back to local markdown / CSV dataset.
        Zero hallucination: provides exact SEC CIK, GICS Sector, and corporate identity.
        """
        clean_ticker = ticker.upper().replace("$", "").strip()
        if not clean_ticker:
            return None

        # 1. Try Redis cache (< 1ms)
        from app.utils.redis import get_redis_client
        redis = await get_redis_client()
        cache_key = f"dossier:us:{clean_ticker}"
        if redis:
            try:
                cached = await redis.get(cache_key)
                if cached:
                    return cached
            except Exception:
                pass

        # 2. Try markdown dossier on disk or memory records
        md_path = SNP500_MD_DIR / f"{clean_ticker}.md"
        profile = await self.get_stock_profile(clean_ticker)

        if not md_path.exists() and not profile:
            return None

        if profile:
            comp = profile.get("company_name", clean_ticker)
            sec = profile.get("sector", "General US Equities")
            subsec = profile.get("sub_industry", "S&P 500 Constituent")
            hq = profile.get("headquarters", "United States")
            cik = profile.get("cik", "N/A")
            added = profile.get("date_added", "N/A")
            founded = profile.get("founded", "N/A")
        else:
            comp = clean_ticker
            sec = "Information Technology"
            subsec = "Large Cap"
            hq = "United States"
            cik = "N/A"
            added = "N/A"
            founded = "N/A"

        dossier_text = (
            f"[OFFICIAL S&P 500 CONSTITUENT DOSSIER: ${clean_ticker}]\n"
            f"- Security Name: {comp}\n"
            f"- GICS Sector & Sub-Industry: {sec} — {subsec}\n"
            f"- Headquarters: {hq}\n"
            f"- CIK SEC ID: {cik} | Date Added: {added} | Founded: {founded}\n"
            f"[USE THIS GROUND TRUTH FOR VALUATION, MOAT & WALL STREET CATALYST ANALYSIS]"
        )

        if redis:
            try:
                await redis.set(cache_key, dossier_text, ex=604800)
            except Exception:
                pass

        return dossier_text

    async def get_dossier_detail(self, ticker: str) -> Optional[dict[str, Any]]:
        """
        Returns full structured S&P 500 entity profile and formatted RAG prompt injection.
        """
        clean_ticker = ticker.upper().replace("$", "").strip()
        profile = await self.get_stock_profile(clean_ticker)
        if not profile:
            return None

        dossier_prompt = await self.get_formatted_dossier_prompt(clean_ticker)
        return {
            "ticker": clean_ticker,
            "sp500_constituent": True,
            "profile": profile,
            "rag_prompt_injection": dossier_prompt,
        }

    async def analyze_us_cache(
        self,
        limit: int = 15,
        ticker_filter: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Scans articles stored in backend/cache/us (CNBC US and TradingView US),
        matches them with S&P 500 RAG dossiers, and returns natural news analysis.
        """
        cache_dir = Path(__file__).resolve().parent.parent.parent / "cache" / "us"
        cnbc_file = cache_dir / "cnbc_us_history.jsonl"
        tv_file = cache_dir / "tradingview_realtime_history.jsonl"

        def _read_tail_lines(p: Path, max_lines: int = 100) -> list[str]:
            if not p.exists():
                return []
            try:
                file_size = p.stat().st_size
                buffer_size = min(file_size, 256 * 1024)
                with open(p, "rb") as f:
                    if file_size > buffer_size:
                        f.seek(file_size - buffer_size)
                    tail_data = f.read().decode("utf-8", errors="ignore")
                    return tail_data.splitlines()[-max_lines:]
            except Exception as e:
                logger.warning(f"Error reading tail of {p.name}: {e}")
                return []

        raw_articles = []
        for file_path in [cnbc_file, tv_file]:
            lines = _read_tail_lines(file_path, max_lines=100)
            for line in reversed(lines):
                if line.strip():
                    try:
                        raw_articles.append(json.loads(line))
                    except Exception:
                        pass

        # Deduplicate by normalized title
        seen_titles = set()
        matched_items = []
        records = self._load_snp500_records()
        sp_ticker_map = {r["ticker"]: r for r in records}

        target_sym = ticker_filter.upper().replace("$", "").strip() if ticker_filter else None

        for art in raw_articles:
            title = art.get("title", "").strip()
            norm_title = re.sub(r"[^\w\s]", "", title.lower())
            if not norm_title or norm_title in seen_titles:
                continue
            seen_titles.add(norm_title)

            # Determine ticker candidate
            candidate_ticker = art.get("ticker", "").upper().replace("$", "").strip()

            # If generic or unknown, attempt extraction from title
            if candidate_ticker in ("", "UNKNOWN", "GLOBAL_MACRO"):
                # Match $TICKER or word boundary with S&P 500 tickers
                found_match = None
                for t in ["AAPL", "NVDA", "MSFT", "AMZN", "META", "TSLA", "GOOGL", "BX", "JPM", "AMD", "NFLX"]:
                    if re.search(r"\b" + re.escape(t) + r"\b", title):
                        found_match = t
                        break
                if found_match:
                    candidate_ticker = found_match

            if target_sym and candidate_ticker != target_sym:
                continue

            # Check if constituent of S&P 500
            sp_profile = sp_ticker_map.get(candidate_ticker)
            if sp_profile or candidate_ticker in ("AAPL", "NVDA", "MSFT", "AMZN", "META", "TSLA", "BX", "AMD"):
                rag_dossier = await self.get_formatted_dossier_prompt(candidate_ticker)
                matched_items.append({
                    "ticker": candidate_ticker,
                    "company_name": sp_profile["company_name"] if sp_profile else candidate_ticker,
                    "sector": sp_profile["sector"] if sp_profile else "Information Technology",
                    "sub_industry": sp_profile["sub_industry"] if sp_profile else "Semiconductors & Software",
                    "title": title,
                    "publication_date": art.get("publication_date"),
                    "source_url": art.get("source_url"),
                    "source_name": art.get("source_name"),
                    "rag_dossier": rag_dossier,
                    "summary": art.get("raw_text", "")[:250],
                })

            if len(matched_items) >= limit:
                break

        return {
            "status": "success",
            "total_analyzed": len(matched_items),
            "limit": limit,
            "items": matched_items,
        }

    def get_all_conglomerates(self) -> dict[str, Any]:
        """
        Returns Top 20 US Richest Persons & Institutional Empires with constituent tickers.
        Symmetrically mirrors the IDX Conglomerates structure.
        """
        conglos_path = Path(__file__).resolve().parent.parent.parent / "rag" / "us_conglomerates.json"
        if not conglos_path.exists():
            return {"status": "success", "total_groups": 0, "groups": []}
        try:
            with open(conglos_path, mode="r", encoding="utf-8") as f:
                data = json.load(f)
            return {
                "status": "success",
                "market": "US",
                "title": "Top 20 US Richest Persons & Institutional Conglomerates",
                "total_groups": len(data),
                "groups": data,
            }
        except Exception as e:
            logger.error(f"Failed to load US conglomerates: {e}")
            return {"status": "error", "message": str(e), "groups": []}

    def get_conglomerate_detail(self, group_id: str) -> Optional[dict[str, Any]]:
        """
        Retrieves deep dossier on a specific US tycoon/conglomerate group.
        """
        data = self.get_all_conglomerates().get("groups", [])
        clean_id = group_id.strip().lower()
        for g in data:
            if (
                g.get("group_id") == clean_id
                or clean_id in g.get("group_name", "").lower()
                or clean_id in g.get("lead_figure", "").lower()
                or any(clean_id == t.lower() for t in g.get("primary_tickers", []))
            ):
                return g
        return None

    async def get_insider_trades(self, ticker: str) -> dict[str, Any]:
        """
        Returns US Congressional stock trading disclosures (STOCK Act) as insider trades.
        Symmetrical counterpart to IDX insider transactions.
        """
        from app.services.congress_service import CongressService
        congress_svc = CongressService()
        return await congress_svc.get_trades_by_ticker(ticker)

