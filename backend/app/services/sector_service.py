import asyncio
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import re
from typing import Any
import httpx
from langchain_core.messages import SystemMessage, HumanMessage
from app.utils.redis import get_redis_client
from app.config import get_settings
from app.schemas.event_schema import ScrapedRawDocument
from app.schemas.sector_schema import (
    SectorNewsItem,
    SectorRecommendationItem,
    SectorRecommendationsResponse,
    SectorDetailResponse,
    SectorScrapeAndAnalyzeResponse,
)
from app.scrapers.cnbc_global_scraper import CNBCGlobalScraper
from app.scrapers.tradingview_news_scraper import TradingViewNewsScraper
from app.scrapers.yahoo_finance_scraper import YahooFinanceScraper
from app.services.sector_mapping import (
    COMMODITY_TAXONOMY,
    COMMODITY_BENCHMARK_US_ETFS,
    SP500_TAXONOMY,
    IDX_TAXONOMY,
    classify_document_to_sectors,
)
from app.services.waha import WAHAClient
from app.services.llm_factory import LLMFactory
from app.utils.http_client import get_http_client
from app.utils.logger import get_logger
from app.utils.yahoo_rate_limiter import YahooRateLimiterAndCache

logger = get_logger("services.sector_service")
settings = get_settings()

MACRO_CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "cache" / "macro"
MACRO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
STATE_FILE_PATH = MACRO_CACHE_DIR / "daily_ternak_news_state.json"
LIVE_COMMODITIES_FILE = MACRO_CACHE_DIR / "live_commodities_prices.json"
BASELINE_COMMODITIES_FILE = Path(__file__).resolve().parent.parent / "data" / "macro_commodities_baseline.json"
# Backwards compatibility check
if not STATE_FILE_PATH.exists():
    _legacy_state = Path(__file__).resolve().parent.parent.parent / "cache" / "daily_ternak_news_state.json"
    if _legacy_state.exists():
        STATE_FILE_PATH = _legacy_state
RE_NORMALIZE_TITLE = re.compile(r"[^\w\s]")

SECTOR_SYSTEM_PROMPT = """

You are a Principal Global Macro & Sector Strategist specializing in Indonesian Equities (IDX), Wall Street (S&P 500), and Global Commodities.
Your task is to analyze real-time news headlines from today (Hari H) and sector movements to produce an authoritative, multi-market sector recommendation.

Stance Class Options (MUST PRESERVE EXACT UNDERSCORE NOTATION):
- "OVERWEIGHT": Strong institutional tailwind, sector-wide multiple expansion, strong supply-demand deficit.
- "NEUTRAL": Balanced fundamentals, fair valuation, sideways consolidation.
- "UNDERWEIGHT": Structural headwinds, inventory overhang, decelerating growth.
- "ACCUMULATE_ON_WEAKNESS": High long-term upside, but short-term pullback presents buying opportunity.
- "HOLD_WATCH": Pending regulatory clarity, commodity price testing critical support.
- "AVOID": High risk of disruption, acute margin contraction, or macroeconomic deterioration.

Return a valid JSON object matching this schema:
{
  "recommendation": "BUY",
  "stance": "OVERWEIGHT",
  "score": 0.85,
  "conviction_score": 88,
  "ai_analysis": "Analisis kontekstual 1-2 kalimat dalam bahasa Indonesia mengenai katalis atau sentimen riil penggerak sektor ini berdasarkan berita terkini hari ini (Hari H).",
  "detected_tickers": ["$BBCA", "$BMRI"],
  "catalysts": ["Catalyst 1", "Catalyst 2"],
  "risk_factors": ["Risk 1", "Risk 2"]
}

Guidelines:
1. recommendation MUST be one of: "BUY", "HOLD", or "AVOID", evaluated directly by your AI brain based on real-time evidence strength, catalyst impact, and momentum from today's headlines.
2. conviction_score MUST be an integer between 50 and 98 calculated directly by your mind/reasoning based on evidence strength from today's headlines.
3. detected_tickers MUST be an array of actual stock tickers (e.g. ["$BBCA", "$BMRI"]) or ETF/stock tickers (e.g. ["$NVDA", "$SMH"]) explicitly discussed in the provided news headlines for today. If no tickers are mentioned, return an empty array [].
4. All calculations, stances, conviction scores, and outlooks MUST be evaluated dynamically by your AI intellect based on real-time news data and forward-looking momentum for the next trading session.
5. When referring to commodity prices or valuation levels, ALWAYS specify currency values explicitly in USD (e.g. 109.86 USD, 4,181.10 USD).
""".strip()


def _clean_stance(stance: str) -> str:
    """Removes underscores from stance and returns clean uppercase English."""
    return stance.replace("_", " ").strip().upper()


def _conviction_label(score: int) -> str:
    """Returns conviction label: High (>=80), Medium (>=65), else Low."""
    if score >= 80:
        return "High"
    elif score >= 65:
        return "Medium"
    else:
        return "Low"


def _resolve_action_recommendation(rec_item: SectorRecommendationItem) -> str:
    """Returns BUY, HOLD, or AVOID from recommendation field or derived from stance."""
    rec = getattr(rec_item, "recommendation", None)
    if rec and rec.upper() in {"BUY", "HOLD", "AVOID"}:
        return rec.upper()
    stance = rec_item.stance.upper().strip()
    if stance in {"OVERWEIGHT", "ACCUMULATE_ON_WEAKNESS", "STRONG_BUY_AKUMULASI", "BUY"}:
        return "BUY"
    elif stance in {"UNDERWEIGHT", "AVOID"}:
        return "AVOID"
    return "HOLD"


def _format_tickers_with_action(tickers: list[str], action: str = "") -> str:
    """Formats detected tickers cleanly and naturally without repetitive parentheses."""
    if not tickers:
        return "-"
    formatted = []
    for t in tickers[:5]:
        t_clean = t.strip()
        t_clean = re.sub(r"\s*\([^)]*\)", "", t_clean).strip()
        if t_clean:
            formatted.append(t_clean)
    return ", ".join(formatted) if formatted else "-"


class SectorIntelligenceService:
    """
    Coordinates multi-source scrapers (TradingView, Yahoo Finance, CNBC),
    maps news into 3-pillar taxonomy (IDX, S&P 500, Expanded Commodities),
    synthesizes sector recommendations using AI, and routes alerts to dedicated WAHA groups.
    """

    _cached_recommendations: list[SectorRecommendationItem] = []
    _cached_articles: dict[str, list[SectorNewsItem]] = {}
    _last_run_timestamp: datetime | None = None

    def __init__(self):
        self.tv_scraper = TradingViewNewsScraper()
        self.yf_scraper = YahooFinanceScraper()
        self.cnbc_scraper = CNBCGlobalScraper()
        self.waha_client = WAHAClient()
        self._redis: aioredis.Redis | None = None

    async def scrape_all_sources(self) -> list[ScrapedRawDocument]:
        """Runs real-time scrapers across TradingView and CNBC concurrently (Zero-Yahoo)."""
        results = await asyncio.gather(
            self.tv_scraper.scrape(),
            self.cnbc_scraper.scrape(),
            return_exceptions=True,
        )

        all_docs: list[ScrapedRawDocument] = []
        for r in results:
            if isinstance(r, list):
                all_docs.extend(r)
            elif isinstance(r, Exception):
                logger.warning(f"Sector scraper sub-task exception: {r}")

        # Deduplicate across scrapers by normalized title
        seen_titles = set()
        unique_docs: list[ScrapedRawDocument] = []
        for d in all_docs:
            norm = RE_NORMALIZE_TITLE.sub("", d.title.lower()).strip()
            if norm and norm not in seen_titles:
                seen_titles.add(norm)
                unique_docs.append(d)


        logger.info(f"Sector real-time scrape collected {len(unique_docs)} unique articles")
        return unique_docs

    def group_articles_by_sector(
        self, docs: list[ScrapedRawDocument]
    ) -> dict[str, dict[str, list[SectorNewsItem]]]:
        """
        Classifies and maps each document into (category, sector_key) buckets.
        Returns: { category: { sector_key: [SectorNewsItem] } }
        """
        category_map: dict[str, dict[str, list[SectorNewsItem]]] = {
            "commodity": {k: [] for k in COMMODITY_TAXONOMY},
            "sp500": {k: [] for k in SP500_TAXONOMY},
            "idx": {k: [] for k in IDX_TAXONOMY},
        }

        for d in docs:
            matches = classify_document_to_sectors(d.title, d.raw_text, d.ticker, d.source_name)
            item = SectorNewsItem(
                title=d.title,
                source_name=d.source_name,
                source_url=d.source_url,
                publication_date=d.publication_date,
                ticker=d.ticker,
                summary_snippet=d.raw_text[:200] if d.raw_text else None,
            )

            for cat, key, _ in matches:
                if cat in category_map and key in category_map[cat]:
                    category_map[cat][key].append(item)

        return category_map

    def _fallback_sector_analysis(
        self, category: str, sector_key: str, sector_name: str, articles: list[SectorNewsItem]
    ) -> SectorRecommendationItem:
        """Deterministic keyword-based sentiment and momentum scoring for fallback."""
        default_tickers: list[str] = []
        if category == "commodity" and sector_key in COMMODITY_TAXONOMY:
            default_tickers = COMMODITY_TAXONOMY[sector_key]["tickers"][:4]
        elif category == "sp500" and sector_key in SP500_TAXONOMY:
            default_tickers = SP500_TAXONOMY[sector_key]["tickers"][:4]
        elif category == "idx" and sector_key in IDX_TAXONOMY:
            default_tickers = IDX_TAXONOMY[sector_key]["tickers"][:4]

        pos_words = {"naik", "lonjak", "rekor", "bullish", "rally", "surplus", "ekspansi", "laba", "dividen", "surge", "gain"}
        neg_words = {"turun", "anjlok", "rugi", "bearish", "defisit", "tekanan", "resesi", "drop", "slump", "fall"}

        combined_text = " ".join([a.title for a in articles]).lower()
        pos_count = sum(1 for w in pos_words if w in combined_text)
        neg_count = sum(1 for w in neg_words if w in combined_text)

        diff = pos_count - neg_count
        clean_name = sector_name.split("(")[0].strip() if "(" in sector_name else sector_name
        if diff >= 2:
            stance = "OVERWEIGHT"
            action_rec = "BUY"
            score = 0.75
            analysis = f"Sentimen pasar pada sektor {clean_name} menunjukkan dorongan beli kuat didukung dinamika harga dan katalis ekspansi industri."
        elif diff <= -2:
            stance = "UNDERWEIGHT"
            action_rec = "AVOID"
            score = -0.60
            analysis = f"Sektor {clean_name} menghadapi tekanan jangka pendek akibat pelemahan harga acuan atau kekhawatiran permintaan global."
        elif len(articles) > 0:
            stance = "ACCUMULATE_ON_WEAKNESS"
            action_rec = "BUY"
            score = 0.40
            analysis = f"Dinamika sektor {clean_name} bergerak konsolidatif dengan peluang akumulasi bertahap pada area support kritis."
        else:
            stance = "NEUTRAL"
            action_rec = "HOLD"
            score = 0.05
            analysis = f"Perkembangan sektor {clean_name} relatif stabil tanpa perubahan tren material dalam sesi berjalan."

        # Extract real tickers detected from news of Hari H
        detected = []
        for a in articles:
            if a.ticker and a.ticker not in ("GLOBAL_MACRO", "MACRO", "COMMODITY"):
                t = a.ticker if a.ticker.startswith("$") else f"${a.ticker}"
                if t not in detected:
                    detected.append(t)

        conviction = 85 if stance == "OVERWEIGHT" else 80 if stance == "ACCUMULATE_ON_WEAKNESS" else 72

        # Format top picks nicely with $ prefix for equities
        formatted_picks = [f"${t}" if not t.startswith("^") and not t.endswith("USD") and not t.startswith("LME") and not t.startswith("$") else t for t in default_tickers]

        return SectorRecommendationItem(
            sector_key=sector_key,
            sector_name=clean_name,
            category=category,  # type: ignore
            stance=stance,  # type: ignore
            recommendation=action_rec,  # type: ignore
            score=score,
            conviction_score=conviction,
            ai_analysis=analysis,
            detected_tickers=detected[:5],
            top_picks=formatted_picks,
            catalysts=[f"Pergerakan harga acuan dan volume transaksi sektor {clean_name}"],
            risk_factors=["Volatilitas pasar makro dan fluktuasi nilai tukar"],
            news_count=len(articles),
        )

    async def _analyze_single_sector(
        self, category: str, sector_key: str, sector_name: str, articles: list[SectorNewsItem]
    ) -> SectorRecommendationItem:
        """Analyzes a specific sector via LLM with fallback guardrail."""
        if not articles:
            return self._fallback_sector_analysis(category, sector_key, sector_name, articles)

        try:
            article_snippets = "\n".join([f"- {a.title} ({a.source_name})" for a in articles[:6]])
            user_msg = (
                f"Kategori: {category.upper()}\n"
                f"Sektor: {sector_name} (Key: {sector_key})\n"
                f"Jumlah Berita Terkait: {len(articles)}\n\n"
                f"Headlines Berita Terkini Hari Ini (Hari H):\n{article_snippets}"
            )

            if "11434" in settings.LLM_MODEL_URL or "11.20.2.201" in settings.LLM_MODEL_URL:
                ollama_base = settings.LLM_MODEL_URL.replace("/v1", "")
                payload = {
                    "model": settings.LLM_MODEL,
                    "messages": [
                        {"role": "system", "content": SECTOR_SYSTEM_PROMPT},
                        {"role": "user", "content": user_msg},
                    ],
                    "stream": False,
                    "options": {"num_gpu": 0, "temperature": 0.1},
                }
                client = get_http_client()
                r = await client.post(f"{ollama_base}/api/chat", json=payload, timeout=45.0)
                r.raise_for_status()
                data = r.json()
                content = data.get("message", {}).get("content", "").strip()
            else:
                content = (
                    await LLMFactory.invoke_for_broadcast(
                        [
                            SystemMessage(content=SECTOR_SYSTEM_PROMPT),
                            HumanMessage(content=user_msg),
                        ],
                        temperature=0.1,
                        max_tokens=700,
                    )
                ).strip()
            match = re.search(r"\{.*\}", content, re.DOTALL)
            if match:
                data = json.loads(match.group(0))
                stance = data.get("stance", "NEUTRAL").strip()
                valid_stances = {"OVERWEIGHT", "NEUTRAL", "UNDERWEIGHT", "ACCUMULATE_ON_WEAKNESS", "HOLD_WATCH", "AVOID"}
                if stance not in valid_stances:
                    stance = "NEUTRAL"

                score = float(data.get("score", 0.0))
                score = max(-1.0, min(1.0, score))

                raw_conv = data.get("conviction_score")
                if raw_conv is not None:
                    try:
                        conviction_score = int(raw_conv)
                        conviction_score = max(50, min(98, conviction_score))
                    except Exception:
                        conviction_score = int(min(95, max(60, 60 + abs(score) * 35)))
                else:
                    conviction_score = int(min(95, max(60, 60 + abs(score) * 35)))

                analysis = data.get("ai_analysis", "").strip() or f"Analisis AI untuk sektor {sector_name}."

                detected_tickers = data.get("detected_tickers", [])
                if not detected_tickers:
                    found = []
                    for a in articles:
                        if a.ticker and a.ticker not in ("GLOBAL_MACRO", "MACRO", "COMMODITY"):
                            t = a.ticker if a.ticker.startswith("$") else f"${a.ticker}"
                            if t not in found:
                                found.append(t)
                    detected_tickers = found

                top_picks = data.get("top_picks", [])
                if not top_picks:
                    fb = self._fallback_sector_analysis(category, sector_key, sector_name, articles)
                    top_picks = fb.top_picks

                raw_rec = data.get("recommendation", "").strip().upper()
                if raw_rec not in {"BUY", "HOLD", "AVOID"}:
                    raw_rec = "BUY" if stance in {"OVERWEIGHT", "ACCUMULATE_ON_WEAKNESS"} else "AVOID" if stance in {"UNDERWEIGHT", "AVOID"} else "HOLD"

                clean_sec_name = sector_name.split("(")[0].strip() if "(" in sector_name else sector_name

                return SectorRecommendationItem(
                    sector_key=sector_key,
                    sector_name=clean_sec_name,
                    category=category,  # type: ignore
                    stance=stance,  # type: ignore
                    recommendation=raw_rec,  # type: ignore
                    score=score,
                    conviction_score=conviction_score,
                    ai_analysis=analysis,
                    detected_tickers=detected_tickers[:5],
                    top_picks=top_picks,
                    catalysts=data.get("catalysts", []),
                    risk_factors=data.get("risk_factors", []),
                    news_count=len(articles),
                )
        except Exception as e:
            logger.debug(f"LLM sector analysis fallback for {sector_key}: {e}")

        return self._fallback_sector_analysis(category, sector_key, sector_name, articles)

    async def run_full_sector_pipeline(self, broadcast: bool = False) -> SectorScrapeAndAnalyzeResponse:
        """
        Executes end-to-end sector intelligence workflow:
        1. Scrapes real-time headlines (TradingView, Yahoo Finance, CNBC).
        2. Maps and organizes articles into taxonomy sectors.
        3. Analyzes each sector concurrently via LLM.
        4. Optionally broadcasts to dedicated WAHA groups (IDX vs S&P 500).
        """
        docs = await self.scrape_all_sources()
        grouped = self.group_articles_by_sector(docs)

        # Cache raw articles
        flat_article_cache: dict[str, list[SectorNewsItem]] = {}
        analysis_tasks = []

        # Analyze active/relevant sectors across all 3 pillars
        for category, sectors in grouped.items():
            for key, articles in sectors.items():
                name = key
                if category == "commodity" and key in COMMODITY_TAXONOMY:
                    name = COMMODITY_TAXONOMY[key]["name"]
                elif category == "sp500" and key in SP500_TAXONOMY:
                    name = SP500_TAXONOMY[key]["name"]
                elif category == "idx" and key in IDX_TAXONOMY:
                    name = IDX_TAXONOMY[key]["name"]

                cache_key = f"{category}:{key}"
                flat_article_cache[cache_key] = articles
                analysis_tasks.append(self._analyze_single_sector(category, key, name, articles))

        recommendations = await asyncio.gather(*analysis_tasks, return_exceptions=True)
        recommendations_list = [r for r in recommendations if isinstance(r, SectorRecommendationItem)]

        # Sort recommendations by absolute sentiment score descending
        recommendations_list.sort(key=lambda r: abs(r.score), reverse=True)


        idx_count = sum(1 for r in recommendations_list if r.category == "idx")
        us_count = sum(1 for r in recommendations_list if r.category == "sp500")
        macro_count = sum(1 for r in recommendations_list if r.category == "commodity")
        logger.info(f"[CLASSIFY:IDX] Analyzed {idx_count} domestic sectors")
        logger.info(f"[CLASSIFY:US] Analyzed {us_count} Wall Street sectors")
        logger.info(f"[CLASSIFY:MACRO GLOBAL] Analyzed {macro_count} global commodity sectors")

        # Update cache in service
        SectorIntelligenceService._cached_recommendations = recommendations_list
        SectorIntelligenceService._cached_articles = flat_article_cache
        SectorIntelligenceService._last_run_timestamp = datetime.now(timezone.utc)

        # Handle WhatsApp broadcast with 3 dedicated group channels
        broadcast_status: dict[str, Any] = {"idx_sent": False, "us_sent": False, "ternak_news_sent": False}
        if broadcast:
            idx_recs = [r for r in recommendations_list if r.category == "idx"]
            us_recs = [r for r in recommendations_list if r.category == "sp500"]
            macro_comm_recs = [r for r in recommendations_list if r.category == "commodity"]

            broadcast_status = await self.dispatch_waha_sector_alerts(idx_recs, us_recs, macro_comm_recs)

        return SectorScrapeAndAnalyzeResponse(
            status="success",
            articles_scraped=len(docs),
            sectors_analyzed=len(recommendations_list),
            broadcast_sent=broadcast_status,
            recommendations=recommendations_list,
        )

    def format_idx_wa_message(self, recs: list[SectorRecommendationItem]) -> str:
        """Formats the official IDX Sector Intelligence WhatsApp alert."""
        today_str = datetime.now().strftime("%d %B %Y")
        top_recs = recs[:5] if recs else []

        items_text = []
        for r in top_recs:
            label = _conviction_label(r.conviction_score)
            sec_name = r.sector_name.split("(")[0].strip() if "(" in r.sector_name else r.sector_name
            action = _resolve_action_recommendation(r)
            header_line = f"• {sec_name} : {action} | Conviction: {r.conviction_score}% {label}"
            tickers_str = _format_tickers_with_action(r.detected_tickers, action)
            items_text.append(
                f"{header_line}\n"
                f"  - Analisis: {r.ai_analysis}\n"
                f"  - Saham Terdeteksi: {tickers_str}"
            )

        body = "\n".join(items_text) if items_text else "• Sektor domestik BEI berkonsolidasi wajar."
        return f"""🇮🇩 [ALTERAI MARKET ID] 🌐
Tanggal: {today_str} | Sesi: Real-Time Market Update
------------------------------------------------

⚡ TOP MOMENTUM SEKTOR BURSA EFEK INDONESIA:
{body}

💡 Rekomendasi Rotasi Sektor:
Alokasikan portofolio secara terukur pada sektor yang mencatatkan rekomendasi BUY dengan conviction tinggi sebagai langkah mitigasi volatilitas IHSG.

━━━━━━━━━━━━━━━━━━━━
⚡ Powered by © Ternak Automation

Disclaimer: Analisis berbasis data bursa & kecerdasan buatan. Bukan ajakan transaksi mengikat. Do Your Own Research (DYOR).""".strip()

    def format_us_wa_message(self, recs: list[SectorRecommendationItem]) -> str:
        """Formats the official US Intel AI (S&P 500, NASDAQ & US ETFs) WhatsApp alert."""
        today_str = datetime.now().strftime("%d %B %Y")
        sp_items = [r for r in recs if r.category == "sp500"][:5]

        sp_text = []
        for r in sp_items:
            label = _conviction_label(r.conviction_score)
            sec_name = r.sector_name.split("(")[0].strip() if "(" in r.sector_name else r.sector_name
            action = _resolve_action_recommendation(r)
            header_line = f"• {sec_name} : {action} | Conviction: {r.conviction_score}% {label}"
            tickers_str = _format_tickers_with_action(r.detected_tickers, action)
            sp_text.append(
                f"{header_line}\n"
                f"  - Analisis: {r.ai_analysis}\n"
                f"  - Ticker/ETF Terdeteksi: {tickers_str}"
            )

        sp_body = "\n".join(sp_text) if sp_text else "• Wall Street bergerak netral tanpa pergeseran sektor ekstrem."

        return f"""🇺🇸 [US-INTEL AI - WALL STREET & US ETFS] 🌐
Tanggal: {today_str} | Sesi: US Market Outlook
------------------------------------------------

⚡ S&P 500, NASDAQ & SEKTOR UTAMA:
{sp_body}

💡 Rekomendasi Portofolio & Alokasi ETF:
Fokus pada konstituen sektor berfundamental kuat dengan rekomendasi BUY seperti SPY, QQQ, XLK, SMH dan pertahankan diversifikasi terukur.

━━━━━━━━━━━━━━━━━━━━
⚡ Powered by © Ternak Automation

Disclaimer: Analisis berbasis data bursa & kecerdasan buatan. Bukan ajakan transaksi mengikat. Do Your Own Research (DYOR).""".strip()

    def format_sp500_wa_message(self, recs: list[SectorRecommendationItem]) -> str:
        """Alias for backward compatibility."""
        return self.format_us_wa_message(recs)

    def format_ternak_news_wa_message(
        self,
        recs: list[SectorRecommendationItem],
        live_comm_body: str | None = None,
        session_name: str = "Morning Commodity Briefing",
    ) -> str:
        """Formats the official Ternak Saham News (Global Macro, The Fed, & 12 Commodities) alert."""
        today_str = datetime.now().strftime("%d %B %Y")

        # Define comprehensive commodity proxy mapping (Top 1 Ticker Stock / ETF per commodity)
        commodity_proxies = {
            "Minyak Mentah Brent": {"etf": "$USO $XLE", "us_stock": "$XOM", "idx": "$MEDC", "sector": "Energi & Minyak Mentah"},
            "Minyak Mentah WTI": {"etf": "$USO $XLE", "us_stock": "$XOM", "idx": "$MEDC", "sector": "Energi & Minyak Mentah"},
            "Emas": {"etf": "$GLD $GDX", "us_stock": "$NEM", "idx": "$ANTM", "sector": "Logam Mulia (Safe Haven)"},
            "Perak": {"etf": "$SLV $SIL", "us_stock": "$PAAS", "idx": "$ANTM", "sector": "Logam Mulia & Industri"},
            "Tembaga": {"etf": "$CPER $COPX", "us_stock": "$FCX", "idx": "$MDKA", "sector": "Logam Industri & Tembaga"},
            "Timah": {"etf": "$DBB", "us_stock": "$BHP", "idx": "$TINS", "sector": "Logam Industri & Timah"},
            "Nikel": {"etf": "$VALE", "us_stock": "$BHP", "idx": "$INCO", "sector": "Bahan Baku Baterai & Nikel"},
            "Batubara": {"etf": "$KOL", "us_stock": "$BTU", "idx": "$ADRO", "sector": "Energi & Batubara"},
            "Gas Alam": {"etf": "$UNG", "us_stock": "$EQT", "idx": "$PGAS", "sector": "Energi & Gas Alam"},
            "Aluminium": {"etf": "$DBB", "us_stock": "$AA", "idx": "$INAI", "sector": "Logam Industri & Aluminium"},
            "Gandum": {"etf": "$WEAT", "us_stock": "$ADM", "idx": "$INDF", "sector": "Agrikultur & Pangan"},
            "Jagung": {"etf": "$CORN", "us_stock": "$ADM", "idx": "$CPIN", "sector": "Agrikultur & Pangan"},
            "CPO": {"etf": "$DBA", "us_stock": "$ADM", "idx": "$AALI", "sector": "Agrikultur & Kelapa Sawit"},
        }

        # Dynamically extract the #1 Top Upside Commodity from live_comm_body
        top_name = None
        top_pct = None
        if live_comm_body:
            # Parse top gainers section
            top_section = live_comm_body.split("🔻")[0] if "🔻" in live_comm_body else live_comm_body
            gainers = re.findall(r"([^,\(\n]+?)\s*\(([\+\-0-9\.]+%)\)", top_section)
            for g_name, g_pct in gainers:
                g_clean = g_name.replace("🔥", "").replace("Top Kenaikan:", "").strip()
                if g_clean in commodity_proxies:
                    try:
                        numeric_pct = float(g_pct.replace("+", "").replace("%", ""))
                    except Exception:
                        numeric_pct = 0.0
                    # Circuit breaker guard: only pick genuine macro commodities with <= 8.0% daily move
                    if 0.0 < numeric_pct <= 8.0:
                        top_name = g_clean
                        top_pct = g_pct
                        break

        if top_name and top_name in commodity_proxies:
            proxy = commodity_proxies[top_name]
            try:
                numeric_pct = float(top_pct.replace("+", "").replace("%", ""))
            except Exception:
                numeric_pct = 0.0
            action = "BUY" if numeric_pct >= 0.5 else "HOLD WATCH"
            conviction = "High" if numeric_pct >= 1.0 else "Medium"
            comm_body = (
                f"🏆 Top 1 Pick Hari Ini: {top_name} {top_pct}\n"
                f"Conviction: {conviction}\n"
                f"📌 Rekomendasi Investasi:\n"
                f"- US ETF: {proxy['etf']} - {action}\n"
                f"- Saham US: {proxy['us_stock']} - {action}\n"
                f"- Saham IDX: {proxy['idx']} - {action}"
            )
        else:
            # Genuine defensive / consolidation stance based on authentic market state (Zero synthetic dummy pick)
            comm_body = (
                "⚖️ Rotasi Komoditas: Mayoritas Komoditas Dalam Rentang Konsolidasi Wajar\n"
                "Conviction: Neutral / Defensive\n"
                "📌 Rekomendasi Investasi:\n"
                "- US ETF: $GLD $USO - HOLD WATCH\n"
                "- Saham US: $NEM $XOM - HOLD WATCH\n"
                "- Saham IDX: $ANTM $MEDC - HOLD WATCH"
            )

        live_section = f"\n{live_comm_body}\n" if live_comm_body else ""

        return f"""📈 [GLOBAL MACRO & COMMODITIES INTELLIGENCE] 🌐
Tanggal: {today_str} | Sesi: {session_name}
------------------------------------------------

🏛️ GLOBAL MACRO, INFLASI & THE FED:
* Kebijakan The Fed & Suku Bunga: Arah moneter The Fed era Kevin Warsh menjaga yield Treasury 10-tahun stabil di tengah evaluasi data inflasi terbaru.
* DXY & Geopolitik: Indeks Dolar AS DXY bertahan di area konsolidasi seiring respon pasar terhadap wacana tarif perdagangan global.
{live_section}
⚡ TOP MOMENTUM SEKTOR KOMODITAS:
{comm_body}

💡 Outlook Makro:
Pantau rilis data tenaga kerja AS, risalah FOMC The Fed, serta rotasi harga energi dan logam industri.

━━━━━━━━━━━━━━━━━━━━
⚡ Powered by © Ternak Automation

Disclaimer: Analisis berbasis data bursa & kecerdasan buatan. Bukan ajakan transaksi mengikat. Do Your Own Research (DYOR).""".strip()

    def format_weekly_sector_radar(
        self,
        date_range_str: str,
        macro_text: str,
        bullish_sectors: list[dict[str, str]],
        cautious_sectors: list[dict[str, str]],
        top_pick: dict[str, str],
        calendar_items: list[str],
        tactical_note: str,
        source_url: str = "https://finance.yahoo.com/commodities",
    ) -> str:
        """Formats the official Ternak Saham News Weekly Sector Radar alert (Sunday only)."""
        bullish_lines = []
        for s in bullish_sectors:
            bullish_lines.append(f"• {s['name']}: {s['desc']}")
        bullish_str = "\n".join(bullish_lines) if bullish_lines else "• Energi dan Tambang Logam: Didorong penguatan harga minyak mentah dan tembaga dunia.\n• Perbankan: Aliran dana asing mulai masuk kembali mengakumulasi saham bank besar."

        cautious_lines = []
        for s in cautious_sectors:
            cautious_lines.append(f"• {s['name']}: {s['desc']}")
        cautious_str = "\n".join(cautious_lines) if cautious_lines else "• Teknologi dan Properti: Masih menghadapi tekanan dari suku bunga acuan dan volatilitas kurs."

        cal_lines = [f"• {item}" for item in calendar_items]
        cal_str = "\n".join(cal_lines) if cal_lines else "• Rabu: Keputusan Suku Bunga Acuan Bank Indonesia\n• Kamis: RUPS Luar Biasa Emiten Terkait Aksi Korporasi\n• Jumat: Rilis Data Inflasi dan Tenaga Kerja AS"

        return f"""🧭 *[GLOBAL MACRO & SECTOR RADAR]* 🌐
Edisi: Prospek Pasar Mingguan ({date_range_str})

🏛 *1. GLOBAL MACRO & THE FED*
{macro_text}

⚡ *2. PETA ROTASI SEKTOR MINGGU INI*
🟢 *Sektor Berpotensi Naik:*
{bullish_str}

🔴 *Sektor Diwaspadai:*
{cautious_str}

🏆 *3. TOP 1 PICK MINGGU INI*
Katalis Utama: {top_pick.get('catalyst', 'Minyak Mentah Brent dan Sektor Energi')}
📌 Rekomendasi:
• US ETF: {top_pick.get('etf', '$XLE $USO')} (BUY)
• Saham US: {top_pick.get('us_stock', '$XOM')} (BUY)
• Saham IDX: {top_pick.get('idx', '$MEDC')} (BUY)

📅 *4. KALENDER KATALIS SEPEKAN*
{cal_str}

💡 *Catatan Taktis:*
{tactical_note}

Sumber Data & Berita: {source_url}

━━━━━━━━━━━━━━━━━━━━
⚡ Powered by © Ternak Automation

Disclaimer: Analisis berbasis data bursa & kecerdasan buatan. Bukan ajakan transaksi mengikat. Do Your Own Research (DYOR).""".strip()

    async def generate_weekly_sector_radar(self) -> str:
        """
        Synthesizes the Sunday Weekly Sector Radar using the currently configured LLM model.
        Evaluates 12 commodities and macro drivers to produce a clean, punchy forecast.
        """
        now = datetime.now()
        # Compute next Monday to Friday dates
        days_to_monday = (7 - now.weekday()) % 7
        if days_to_monday == 0 and now.weekday() != 0:
            days_to_monday = 7
        monday = now + timedelta(days=days_to_monday)
        friday = monday + timedelta(days=4)
        date_range_str = f"{monday.strftime('%d')} – {friday.strftime('%d %B %Y')}"

        live_comm_body = await self.get_live_commodities_movement_id()

        top_name = None
        top_pct = None
        if live_comm_body:
            m = re.search(r"🔥 Top Kenaikan:\s*([^,\(\n]+?)\s*\(([\+\-0-9\.]+%)\)", live_comm_body)
            if m:
                top_name = m.group(1).strip()
                top_pct = m.group(2).strip()

        commodity_proxies = {
            "Minyak Mentah Brent": {"etf": "$XLE $USO", "us_stock": "$XOM", "idx": "$MEDC", "catalyst": "Minyak Mentah Brent dan Sektor Energi"},
            "Minyak Mentah WTI": {"etf": "$XLE $USO", "us_stock": "$XOM", "idx": "$MEDC", "catalyst": "Minyak Mentah WTI dan Sektor Energi"},
            "Emas": {"etf": "$GLD $GDX", "us_stock": "$NEM", "idx": "$ANTM", "catalyst": "Emas dan Logam Mulia (Safe Haven)"},
            "Perak": {"etf": "$SLV $SIL", "us_stock": "$PAAS", "idx": "$ANTM", "catalyst": "Perak dan Logam Industri"},
            "Tembaga": {"etf": "$CPER $COPX", "us_stock": "$FCX", "idx": "$MDKA", "catalyst": "Tembaga dan Logam Industri"},
            "Timah": {"etf": "$DBB", "us_stock": "$BHP", "idx": "$TINS", "catalyst": "Timah dan Mineral Strategis"},
            "Nikel": {"etf": "$VALE", "us_stock": "$BHP", "idx": "$INCO", "catalyst": "Nikel dan Ekosistem Baterai"},
            "Batubara": {"etf": "$KOL", "us_stock": "$BTU", "idx": "$ADRO", "catalyst": "Batubara Termal dan Energi"},
            "Gas Alam": {"etf": "$UNG", "us_stock": "$EQT", "idx": "$PGAS", "catalyst": "Gas Alam dan Utilitas Energi"},
            "Aluminium": {"etf": "$DBB", "us_stock": "$AA", "idx": "$INAI", "catalyst": "Aluminium dan Logam Manufaktur"},
            "Gandum": {"etf": "$WEAT", "us_stock": "$ADM", "idx": "$INDF", "catalyst": "Gandum dan Pangan Konsumer"},
            "Jagung": {"etf": "$CORN", "us_stock": "$ADM", "idx": "$CPIN", "catalyst": "Jagung dan Agrikultur Unggas"},
            "CPO": {"etf": "$DBA", "us_stock": "$ADM", "idx": "$AALI", "catalyst": "Mandatori Biodiesel B40 & Permintaan Ekspor CPO"},
            "Bitcoin": {"etf": "$IBIT $FBTC", "us_stock": "$MSTR", "idx": "-", "catalyst": "Bitcoin dan Likuiditas Global"},
        }

        top_pick = commodity_proxies.get(top_name, {
            "etf": "$XLE $USO",
            "us_stock": "$XOM",
            "idx": "$MEDC",
            "catalyst": f"{top_name or 'Minyak Mentah Brent'} dan Sektor Terkait",
        })

        macro_text = "Pasar global berfokus pada arah kebijakan suku bunga The Fed dan rilis data inflasi AS. Penguatan harga komoditas energi serta stabilitas nilai tukar Rupiah memberikan katalis positif bagi pasar saham domestik menjelang pembukaan pekan ini."
        bullish_sectors = [
            {"name": "Energi dan Tambang Logam", "desc": "Didorong lonjakan harga minyak mentah dan tembaga dunia."},
            {"name": "Perbankan", "desc": "Aliran dana asing mulai masuk kembali mengakumulasi saham bank besar."},
        ]
        cautious_sectors = [
            {"name": "Teknologi dan Properti", "desc": "Masih menghadapi tekanan dari suku bunga acuan dan volatilitas kurs."},
        ]
        calendar_items = [
            "Rabu: Keputusan Suku Bunga Acuan Bank Indonesia",
            "Kamis: RUPS Luar Biasa Emiten Energi Terkait Aksi Korporasi",
            "Jumat: Rilis Data Inflasi dan Tenaga Kerja AS",
        ]
        tactical_note = "Fokuskan modal pada saham energi dan perbankan yang memiliki momentum likuiditas terkuat pada awal pekan perdagangan."

        try:
            system_prompt = (
                "Anda adalah Senior Chief Macro Strategist. "
                "Tugas Anda adalah merumuskan sintesis prospek pasar mingguan yang tajam, elegan, dan profesional dalam Bahasa Indonesia. "
                "Aturan Mutlak: Dilarang menyebut kata 'AI', 'kecerdasan buatan', 'WAHA', atau tanda kurung berlebihan. "
                "Output harus berformat JSON valid dengan key:\n"
                "- macro_text (string 2-3 kalimat penjelasan makro global & The Fed)\n"
                "- bullish_sectors (list 2 dict: {'name': 'Nama Sektor', 'desc': 'Alasan/Katalis'}) (HANYA 2 SEKTOR)\n"
                "- cautious_sectors (list 1 dict: {'name': 'Nama Sektor', 'desc': 'Alasan/Katalis'}) (HANYA 1 SEKTOR)\n"
                "- calendar_items (list 3 string jadwal hari & agenda ekonomi)\n"
                "- tactical_note (string 1-2 kalimat saran taktis investor)"
            )
            user_prompt = f"Data Komoditas Terkini:\n{live_comm_body or 'Minyak Brent menguat, Emas stabil'}\nTop Mover Komoditas: {top_name or 'Minyak Mentah Brent'} ({top_pct or '+2.5%'})"

            raw_text = await LLMFactory.invoke_for_broadcast(
                [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ],
                temperature=0.2,
                max_tokens=900,
            )
            parsed = LLMFactory.extract_json_dict(raw_text)
            if parsed.get("macro_text"):
                macro_text = parsed["macro_text"]
            if parsed.get("bullish_sectors"):
                bullish_sectors = parsed["bullish_sectors"][:2]
            if parsed.get("cautious_sectors"):
                cautious_sectors = parsed["cautious_sectors"][:2]
            if parsed.get("calendar_items"):
                calendar_items = parsed["calendar_items"][:3]
            if parsed.get("tactical_note"):
                tactical_note = parsed["tactical_note"]
        except Exception as e:
            logger.warning(f"Using rule-based fallback for weekly sector radar: {e}")

        return self.format_weekly_sector_radar(
            date_range_str=date_range_str,
            macro_text=macro_text,
            bullish_sectors=bullish_sectors,
            cautious_sectors=cautious_sectors,
            top_pick=top_pick,
            calendar_items=calendar_items,
            tactical_note=tactical_note,
            source_url="https://finance.yahoo.com/commodities",
        )

    async def dispatch_waha_sector_alerts(
        self,
        idx_recs: list[SectorRecommendationItem],
        us_recs: list[SectorRecommendationItem],
        macro_comm_recs: list[SectorRecommendationItem] | None = None,
    ) -> dict[str, Any]:
        """
        Dispatches sector intelligence messages to the 3 designated WhatsApp channels:
        - 1. IDX alert -> settings.BROADCAST_CHAT_ID (IDX Intel AI)
        - 2. US Equities alert -> settings.BROADCAST_CHAT_ID_SP500 (US Intel AI)
        - 3. Global Macro & Commodities -> settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS (Ternak Saham News)
        """
        status: dict[str, Any] = {"idx_sent": False, "us_sent": False, "ternak_news_sent": False}

        # 1. Dispatch IDX Report to IDX Intel AI Group
        if idx_recs and settings.BROADCAST_CHAT_ID:
            idx_msg = self.format_idx_wa_message(idx_recs)
            try:
                res = await self.waha_client.send_text(settings.BROADCAST_CHAT_ID, idx_msg)
                status["idx_sent"] = res
                logger.info("[OUTPUT:IDX] Dispatched IDX sector report to IDX Intel AI group", chat_id=settings.BROADCAST_CHAT_ID, ok=res)
            except Exception as e:
                logger.error("Failed to send IDX sector WAHA alert", error=str(e))

        # 2. Dispatch US Equities Report to US Intel AI Group
        us_chat_id = settings.BROADCAST_CHAT_ID_SP500 or settings.BROADCAST_CHAT_ID
        if us_recs and us_chat_id:
            us_msg = self.format_us_wa_message(us_recs)
            try:
                res = await self.waha_client.send_text(us_chat_id, us_msg)
                status["us_sent"] = res
                logger.info("[OUTPUT:US] Dispatched US sector report to US Intel AI group", chat_id=us_chat_id, ok=res)
            except Exception as e:
                logger.error("Failed to send US sector WAHA alert", error=str(e))

        # 3. Dispatch Global Macro & Commodities to Ternak Saham News Group
        ternak_chat_id = settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS or settings.BROADCAST_CHAT_ID
        if macro_comm_recs and ternak_chat_id:
            live_body = await self.get_live_commodities_movement_id(force_refresh=True)
            ternak_msg = self.format_ternak_news_wa_message(macro_comm_recs, live_comm_body=live_body)
            try:
                res = await self.waha_client.send_text(ternak_chat_id, ternak_msg)
                status["ternak_news_sent"] = res
                logger.info("[OUTPUT:MACRO GLOBAL] Dispatched Macro & Commodities report to Ternak Saham News group", chat_id=ternak_chat_id, ok=res)
            except Exception as e:
                logger.error("Failed to send Ternak Saham News WAHA alert", error=str(e))

        return status

    async def dispatch_idx_report(self, target_chat_id: str | None = None) -> bool:
        """Sends IDX Intel AI report to target chat ID or default group."""
        chat_id = target_chat_id or settings.BROADCAST_CHAT_ID
        if not chat_id:
            return False
        recs = [r for r in self.get_latest_recommendations().recommendations if r.category == "idx"]
        msg = self.format_idx_wa_message(recs)
        return await self.waha_client.send_text(chat_id, msg)

    async def dispatch_us_report(self, target_chat_id: str | None = None) -> bool:
        """Sends US Intel AI report to target chat ID or default group."""
        chat_id = target_chat_id or settings.BROADCAST_CHAT_ID_SP500 or settings.BROADCAST_CHAT_ID
        if not chat_id:
            return False
        recs = [r for r in self.get_latest_recommendations().recommendations if r.category == "sp500"]
        msg = self.format_us_wa_message(recs)
        return await self.waha_client.send_text(chat_id, msg)

    async def dispatch_ternak_news_report(self, target_chat_id: str | None = None) -> bool:
        """Sends Ternak Saham News macro & commodities report to target chat ID or default group."""
        chat_id = target_chat_id or settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS or settings.BROADCAST_CHAT_ID
        if not chat_id:
            return False
        recs = [r for r in self.get_latest_recommendations().recommendations if r.category == "commodity"]
        live_body = await self.get_live_commodities_movement_id(force_refresh=True)
        msg = self.format_ternak_news_wa_message(recs, live_comm_body=live_body)
        return await self.waha_client.send_text(chat_id, msg)

    async def dispatch_weekly_sector_radar(self, target_chat_id: str | None = None) -> bool:
        """Sends Ternak Saham News Weekly Sector Radar to target chat ID or default group."""
        chat_id = target_chat_id or settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS or settings.BROADCAST_CHAT_ID
        if not chat_id:
            return False
        msg = await self.generate_weekly_sector_radar()
        return await self.waha_client.send_text(chat_id, msg)

    async def _get_redis(self):
        try:
            return await get_redis_client()
        except Exception as e:
            logger.warning(f"Failed to connect to Redis for Ternak News state: {e}")
            return None

    async def get_daily_news_state(self) -> dict[str, Any]:
        """Reads daily Ternak Saham News dispatch state from Redis with disk cache fallback."""
        # 1. Try Redis
        try:
            r = await self._get_redis()
            if r:
                raw = await r.get("ternak_news:daily_last_sent")
                if raw:
                    return json.loads(raw)
        except Exception as e:
            logger.debug(f"Redis get state failed, checking disk cache: {e}")

        # 2. Try Disk Cache
        try:
            if STATE_FILE_PATH.exists():
                return json.loads(STATE_FILE_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning(f"Failed to read disk state cache: {e}")

        return {"last_sent_date": None, "delivered": False}

    async def is_daily_news_already_sent_today(self) -> bool:
        """Checks if today's daily Ternak Saham News has already been sent (WIB date)."""
        wib_today = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d")
        state = await self.get_daily_news_state()
        return state.get("last_sent_date") == wib_today and bool(state.get("delivered"))

    async def mark_daily_news_sent_today(
        self,
        session_name: str = "Morning Commodity Briefing",
        delivered: bool = True,
    ) -> None:
        """Records daily dispatch state to Redis and persistent disk cache."""
        wib_now = datetime.now(timezone(timedelta(hours=7)))
        state = {
            "last_sent_date": wib_now.strftime("%Y-%m-%d"),
            "last_sent_timestamp": wib_now.isoformat(),
            "session_name": session_name,
            "delivered": delivered,
        }
        state_str = json.dumps(state)

        # 1. Save to Redis
        try:
            r = await self._get_redis()
            if r:
                await r.set("ternak_news:daily_last_sent", state_str)
        except Exception as e:
            logger.warning(f"Failed to write daily news state to Redis: {e}")

        # 2. Save to Disk
        try:
            STATE_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
            STATE_FILE_PATH.write_text(state_str, encoding="utf-8")
        except Exception as e:
            logger.warning(f"Failed to write daily news state to disk: {e}")

    async def generate_and_dispatch_daily_ternak_news(
        self,
        session_name: str = "Morning Commodity Briefing",
        target_chat_id: str | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        """
        Executes daily automated pipeline for Ternak Saham News:
        1. Checks idempotency guard (skips if already sent today unless force=True).
        2. Refreshes live commodity price movements from global exchanges.
        3. Retrieves latest commodity sector recommendations.
        4. Dispatches formatted report to BROADCAST_CHAT_ID_ANNOUNCEMENTS with retry.
        5. Records successful state to Redis & disk cache.
        """
        wib_today = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d")

        # Idempotency guard: prevent duplicate broadcasts on local machine
        if not force and await self.is_daily_news_already_sent_today():
            logger.info(f"Daily Ternak Saham News has already been sent today ({wib_today}). Skipping duplicate dispatch.")
            return {
                "delivered": False,
                "reason": f"Already sent today ({wib_today})",
                "session": session_name,
                "idempotent_skip": True,
            }

        chat_id = target_chat_id or settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS or settings.BROADCAST_CHAT_ID
        if not chat_id:
            logger.warning("No chat_id configured for Ternak Saham News broadcast.")
            return {"delivered": False, "reason": "No chat_id configured"}

        logger.info(f"Generating daily Ternak Saham News ({session_name})...")

        # 1. Fetch live commodity price movements with force live scraping
        live_body = await self.get_live_commodities_movement_id(force_refresh=True)

        # 2. Get latest commodity recommendations (uses cached or fallback)
        recs = [r for r in self.get_latest_recommendations().recommendations if r.category == "commodity"]

        # 3. Format message
        msg = self.format_ternak_news_wa_message(recs, live_comm_body=live_body, session_name=session_name)

        # 4. Dispatch with resilient retry (up to 3 attempts)
        delivered = False
        last_error = None
        for attempt in range(1, 4):
            try:
                delivered = await self.waha_client.send_text(chat_id, msg)
                if delivered:
                    logger.info(
                        f"✅ [DAILY TERNAK NEWS DELIVERED] Attempt {attempt} successful",
                        chat_id=chat_id,
                        session=session_name,
                    )
                    break
                else:
                    logger.warning(f"Attempt {attempt} returned False from WAHA send_text. Retrying...")
                    await asyncio.sleep(2 * attempt)
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Attempt {attempt} failed to dispatch Ternak News: {e}. Retrying...")
                await asyncio.sleep(2 * attempt)

        # 5. Record successful state if delivered
        if delivered:
            await self.mark_daily_news_sent_today(session_name=session_name, delivered=True)

        return {
            "delivered": delivered,
            "session": session_name,
            "chat_id": chat_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "date_wib": wib_today,
            "error": last_error if not delivered else None,
        }

    async def generate_and_dispatch_weekly_sector_radar(
        self,
        target_chat_id: str | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        """
        Executes Sunday weekly pipeline for Ternak Saham News Sector Radar:
        1. Checks idempotency guard (skips if already sent this week unless force=True).
        2. Generates weekly briefing via current LLM model with fallback.
        3. Dispatches formatted report to BROADCAST_CHAT_ID_ANNOUNCEMENTS with retry.
        4. Records state in Redis.
        """
        wib_week = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-W%W")
        redis = await self._get_redis()
        cache_key = f"ternak_weekly_radar_sent:{wib_week}"

        if not force and redis:
            try:
                if await redis.get(cache_key):
                    logger.info(f"Weekly Sector Radar has already been sent this week ({wib_week}). Skipping.")
                    return {
                        "delivered": False,
                        "reason": f"Already sent for week ({wib_week})",
                        "idempotent_skip": True,
                    }
            except Exception as e:
                logger.debug(f"Redis weekly check skipped: {e}")

        chat_id = target_chat_id or settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS or settings.BROADCAST_CHAT_ID
        if not chat_id:
            return {"delivered": False, "reason": "No chat_id configured"}

        msg = await self.generate_weekly_sector_radar()

        delivered = False
        last_error = None
        for attempt in range(1, 4):
            try:
                delivered = await self.waha_client.send_text(chat_id, msg)
                if delivered:
                    logger.info(f"✅ [WEEKLY SECTOR RADAR DELIVERED] Attempt {attempt} successful", chat_id=chat_id)
                    break
                await asyncio.sleep(2 * attempt)
            except Exception as e:
                last_error = str(e)
                await asyncio.sleep(2 * attempt)

        if delivered and redis:
            try:
                await redis.set(cache_key, "1", ex=604800)  # 7 days
            except Exception:
                pass

        return {
            "delivered": delivered,
            "chat_id": chat_id,
            "week": wib_week,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": last_error if not delivered else None,
        }

    async def check_and_run_daily_ternak_news_catchup(self) -> dict[str, Any]:
        """
        Self-healing catch-up hook for Local Devices:
        Triggered on backend boot. If Docker was offline at 07:00 WIB and today's
        broadcast was missed, dispatches the commodity update immediately.
        """
        if not getattr(settings, "TERNAK_NEWS_DAILY_CATCHUP_ENABLED", True):
            return {"status": "disabled"}

        wib_now = datetime.now(timezone(timedelta(hours=7)))
        cron_hour = getattr(settings, "TERNAK_NEWS_CRON_HOUR_WIB", 7)
        cron_min = getattr(settings, "TERNAK_NEWS_CRON_MINUTE_WIB", 0)

        # If current time is earlier than the scheduled cron time, wait for normal cron
        if (wib_now.hour, wib_now.minute) < (cron_hour, cron_min):
            logger.info(
                f"Local startup: Current time {wib_now.strftime('%H:%M')} WIB is before "
                f"scheduled time {cron_hour:02d}:{cron_min:02d} WIB. Waiting for normal cron."
            )
            return {"status": "before_scheduled_time", "current_time_wib": wib_now.strftime("%H:%M")}

        # Check if today has already been sent
        if await self.is_daily_news_already_sent_today():
            logger.info(f"Local startup: Daily Ternak News already sent for today ({wib_now.strftime('%Y-%m-%d')}). Checking Mon/Wed/Fri promo catch-up...")
            from app.scheduler import dispatch_post_commodity_promo_if_due
            promo_res = await dispatch_post_commodity_promo_if_due(
                {"delivered": True},
                delay_seconds=0,
                require_redis_check=True,
            )
            return {
                "status": "already_sent_today",
                "date": wib_now.strftime("%Y-%m-%d"),
                "promo_result": promo_res,
            }

        logger.info(
            f"🚀 [LOCAL STARTUP CATCH-UP] Detected missed daily broadcast for {wib_now.strftime('%Y-%m-%d')}. "
            f"Initiating catch-up dispatch..."
        )
        res = await self.generate_and_dispatch_daily_ternak_news(
            session_name="Morning Commodity Briefing (Catch-Up)",
            force=True,
        )
        from app.scheduler import dispatch_post_commodity_promo_if_due
        promo_res = await dispatch_post_commodity_promo_if_due(res)
        return {"status": "catchup_executed", "result": res, "promo_result": promo_res}

    def get_latest_recommendations(self, category: str | None = None) -> SectorRecommendationsResponse:
        """Retrieves cached recommendations with optional category filter."""
        recs = SectorIntelligenceService._cached_recommendations
        if not recs:
            # Generate instant fallback recommendations from taxonomy if cache is uninitialized
            recs = []
            for k, info in COMMODITY_TAXONOMY.items():
                recs.append(self._fallback_sector_analysis("commodity", k, info["name"], []))
            for k, info in SP500_TAXONOMY.items():
                recs.append(self._fallback_sector_analysis("sp500", k, info["name"], []))
            for k, info in IDX_TAXONOMY.items():
                recs.append(self._fallback_sector_analysis("idx", k, info["name"], []))
            SectorIntelligenceService._cached_recommendations = recs

        filtered = recs
        if category:
            cat_clean = category.lower().strip()
            filtered = [r for r in recs if r.category.lower() == cat_clean]

        return SectorRecommendationsResponse(
            timestamp=SectorIntelligenceService._last_run_timestamp or datetime.now(timezone.utc),
            total_sectors=len(filtered),
            recommendations=filtered,
            executive_summary="Sektor intelijen real-time multi-market mencakup BEI, Wall Street (S&P 500), dan komoditas global lengkap.",
        )

    def get_sector_detail(self, category: str, sector_key: str) -> SectorDetailResponse | None:
        """Retrieves specific sector deep-dive with underlying mapped articles."""
        cat_clean = category.lower().strip()
        key_clean = sector_key.lower().strip()

        all_recs = SectorIntelligenceService._cached_recommendations
        matched_rec = next((r for r in all_recs if r.category == cat_clean and r.sector_key == key_clean), None)

        # Fallback if not in active recs
        if not matched_rec:
            name = key_clean
            if cat_clean == "commodity" and key_clean in COMMODITY_TAXONOMY:
                name = COMMODITY_TAXONOMY[key_clean]["name"]
            elif cat_clean == "sp500" and key_clean in SP500_TAXONOMY:
                name = SP500_TAXONOMY[key_clean]["name"]
            elif cat_clean == "idx" and key_clean in IDX_TAXONOMY:
                name = IDX_TAXONOMY[key_clean]["name"]
            else:
                return None
            matched_rec = self._fallback_sector_analysis(cat_clean, key_clean, name, [])

        cache_key = f"{cat_clean}:{key_clean}"
        articles = SectorIntelligenceService._cached_articles.get(cache_key, [])

        return SectorDetailResponse(
            sector_key=matched_rec.sector_key,
            sector_name=matched_rec.sector_name,
            category=matched_rec.category,
            recommendation=matched_rec,
            articles=articles,
        )

    def get_realtime_news(self) -> dict[str, list[SectorNewsItem]]:
        """Returns all real-time news articles partitioned by sector."""
        return SectorIntelligenceService._cached_articles

    @classmethod
    async def fetch_trading_economics_commodities(cls, force_refresh: bool = False) -> dict[str, dict[str, float]]:
        """
        Fetches live physical prices and % daily changes for all global benchmark commodities
        using a resilient multi-source pipeline:
        1. Yahoo Finance Real-Time API (Gold, Silver, WTI, Brent, Natural Gas, Copper, Aluminium, Wheat, Corn, Bitcoin)
        2. Business Insider / Markets Insider & Trading Economics scraping (Coal Newcastle, Nickel, Tin)
        3. Double-Cache: Redis (TTL 10 mins) and persistent local disk (live_commodities_prices.json).
        """
        redis_key = "cache:commodities:trading_economics"
        
        # 1. Check Redis unless force_refresh is requested
        if not force_refresh:
            try:
                r_client = await get_redis_client()
                if r_client:
                    cached = await r_client.get(redis_key)
                    if cached:
                        cached_dict = json.loads(cached)
                        for c_k, c_v in cached_dict.items():
                            if isinstance(c_v, dict) and "prev_price" not in c_v:
                                p = float(c_v.get("price", 0.0))
                                pc = float(c_v.get("pct", 0.0))
                                c_v["prev_price"] = round(p / (1.0 + pc / 100.0), 2) if (pc != 0 and (1.0 + pc / 100.0) != 0) else p
                        return cached_dict
            except Exception as e:
                logger.debug(f"Redis commodities cache read error: {e}")

        # 0. Live scraping dictionary initialized clean (Zero Dummy / Dynamic Market Invariant)
        results: dict[str, dict[str, float]] = {}
        prev_snap = cls.get_previous_daily_snapshot()

        # Yahoo Finance real-time ticker mapping
        yahoo_symbols = {
            "Emas": "GC=F",
            "Perak": "SI=F",
            "Minyak Mentah WTI": "CL=F",
            "Minyak Mentah Brent": "BZ=F",
            "Gas Alam": "NG=F",
            "Tembaga": "HG=F",
            "Aluminium": "ALI=F",
            "Gandum": "ZW=F",
            "Jagung": "ZC=F",
            "CPO": "FCPO.KL",
            "Bitcoin": "BTC-USD",
        }

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json",
        }

        try:
            from app.utils.yahoo_rate_limiter import YahooCrumbManager
            from app.utils.scraper_guard import UniversalScraperGuard
            client = get_http_client()
            # 1. Tier-1 Primary Engine: TradingView Futures Scanner (guarded)
            try:
                tv_endpoints = [
                    "https://scanner.tradingview.com/futures/scan",
                    "https://scanner.tradingview.com/america/scan",
                ]
                tv_payload = {
                    "symbols": {
                        "tickers": [
                            "COMEX:GC1!", "COMEX:SI1!", "NYMEX:CL1!", "NYMEX:BZ1!", "NYMEX:NG1!",
                            "ICEEUR:NCF1!", "LME:NI1!", "LME:SN1!", "COMEX:HG1!", "LME:AH1!",
                            "CBOT:ZW1!", "CBOT:ZC1!", "MYX:FCPO1!", "NYMEX:ALI1!"
                        ],
                        "query": {"types": []}
                    },
                    "columns": ["name", "close", "change", "change_abs", "description"],
                    "sort": {"sortBy": "name", "sortOrder": "asc"}
                }
                for tv_url in tv_endpoints:
                    try:
                        tv_resp = await UniversalScraperGuard.guarded_post(
                            tv_url, client=client, json_body=tv_payload, extra_headers=headers, timeout=5.5
                        )
                        if tv_resp is not None and tv_resp.status_code == 200:
                            tv_json = tv_resp.json()
                            for row in tv_json.get("data", []):
                                sym = str(row.get("s", "")).upper()
                                vals = row.get("d", [])
                                desc = str(vals[4] if len(vals) >= 5 else "").upper()
                                name_col = str(vals[0] if len(vals) >= 1 else "").upper()
                                if len(vals) >= 4:
                                    c_price = float(vals[1]) if vals[1] is not None else 0.0
                                    c_pct = float(vals[2]) if vals[2] is not None else 0.0
                                    if c_price > 0:
                                        prev_val = round(c_price / (1.0 + c_pct / 100.0), 2) if (c_pct != 0 and (1.0 + c_pct / 100.0) != 0) else c_price
                                        if ("GC1!" in sym or "GOLD" in sym or "GOLD" in desc) and "Emas" not in results:
                                            results["Emas"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("SI1!" in sym or "SILVER" in sym or "SILVER" in desc) and "Perak" not in results:
                                            results["Perak"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("CL1!" in sym or "USOIL" in sym or "WTI" in desc) and "Minyak Mentah WTI" not in results:
                                            results["Minyak Mentah WTI"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("BZ1!" in sym or "UKOIL" in sym or "BRENT" in desc) and "Minyak Mentah Brent" not in results:
                                            results["Minyak Mentah Brent"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("NG1!" in sym or "NATGAS" in sym or "GAS" in desc) and "Gas Alam" not in results:
                                            results["Gas Alam"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("NCF1!" in sym or "ATW1!" in sym or "COAL" in sym or "COAL" in desc) and "Batubara" not in results:
                                            results["Batubara"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("NI1!" in sym or "NICKEL" in sym or "NICKEL" in desc) and "Nikel" not in results:
                                            results["Nikel"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("SN1!" in sym or "TIN" in sym or "TIN" in name_col or "TIN" in desc) and "Timah" not in results:
                                            results["Timah"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("HG1!" in sym or "CA1!" in sym or "COPPER" in sym or "COPPER" in desc) and "Tembaga" not in results:
                                            results["Tembaga"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("AH1!" in sym or "ALI1!" in sym or "ALUMIN" in sym or "ALUMIN" in desc) and "Aluminium" not in results:
                                            results["Aluminium"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("ZW1!" in sym or "WHEAT" in sym or "WHEAT" in desc) and "Gandum" not in results:
                                            results["Gandum"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("ZC1!" in sym or "CORN" in sym or "CORN" in desc) and "Jagung" not in results:
                                            results["Jagung"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                                        elif ("FCPO" in sym or "PALM" in desc or "CPO" in desc) and "CPO" not in results:
                                            results["CPO"] = {"price": c_price, "prev_price": prev_val, "pct": round(c_pct, 2)}
                            break
                    except Exception:
                        continue
            except Exception as tv_err:
                logger.debug(f"TradingView commodity scanner skipped: {tv_err}")

            # 2. Tier-2 Engine: Yahoo Finance Multi-Host Scraping with crumb handshake
            crumb, cookies = await YahooCrumbManager.get_crumb_and_cookies(client)

            async def _fetch_yf(name: str, sym: str):
                if not YahooRateLimiterAndCache.is_circuit_available():
                    return None
                for host in ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]:
                    try:
                        params = {"range": "2d", "interval": "1d"}
                        if crumb:
                            params["crumb"] = crumb
                        url = f"https://{host}/v8/finance/chart/{sym}"
                        resp = await UniversalScraperGuard.guarded_get(
                            url, client=client, params=params, cookies=cookies, extra_headers=headers, accept_json=True
                        )
                        if resp is not None and resp.status_code == 200:
                            YahooRateLimiterAndCache.record_success()
                            data = resp.json()
                            meta = data["chart"]["result"][0]["meta"]
                            price = float(meta.get("regularMarketPrice", 0.0))
                            prev = float(meta.get("chartPreviousClose") or meta.get("previousClose") or price)
                            pct = round(((price - prev) / prev * 100.0), 2) if prev > 0 else 0.0
                            if price > 0:
                                return name, {"price": price, "prev_price": prev, "pct": pct}
                        elif resp is not None and resp.status_code in (429, 403):
                            logger.debug(f"Yahoo Finance returned HTTP {resp.status_code} for {sym} on {host}.")
                    except Exception as err:
                        logger.debug(f"Yahoo Finance fetch error for {sym} on {host}: {err}")
                return None

            # Query Yahoo Finance only for commodities still missing or to enrich
            missing_yf = {k: v for k, v in yahoo_symbols.items() if k not in results or float(results[k].get("price", 0.0)) <= 0}
            if missing_yf:
                yf_tasks = [_fetch_yf(name, sym) for name, sym in missing_yf.items()]
                yf_results = await asyncio.gather(*yf_tasks, return_exceptions=True)
                for r in yf_results:
                    if isinstance(r, tuple) and r is not None:
                        name, data = r
                        results[name] = data

            # Query Stooq Failover for key energy and precious metals
            stooq_commodities = {
                "Perak": "si.f",
                "Minyak Mentah WTI": "cl.f",
                "Minyak Mentah Brent": "cb.f",
                "Gas Alam": "ng.f",
                "Tembaga": "hg.f",
            }
            for c_name, stooq_sym in stooq_commodities.items():
                if c_name not in results or float(results[c_name].get("price", 0.0)) <= 0:
                    try:
                        stooq_url = f"https://stooq.com/q/l/?s={stooq_sym}&f=sd2t2ohlcv&h&e=csv"
                        s_resp = await UniversalScraperGuard.guarded_get(stooq_url, client=client, extra_headers=headers, timeout=3.5)
                        if s_resp is not None and s_resp.status_code == 200 and "Date" in s_resp.text:
                            lines = [line.strip() for line in s_resp.text.strip().split("\n") if line.strip()]
                            if len(lines) >= 2:
                                parts = lines[1].split(",")
                                # Symbol,Date,Time,Open,High,Low,Close,Volume
                                if len(parts) >= 7 and parts[6] != "N/D":
                                    p_close = float(parts[6])
                                    p_open = float(parts[3]) if parts[3] != "N/D" else p_close
                                    p_pct = round(((p_close - p_open) / p_open) * 100, 2) if p_open > 0 else 0.0
                                    if p_close > 0:
                                        results[c_name] = {"price": p_close, "prev_price": p_open, "pct": p_pct}
                    except Exception as se:
                        logger.debug(f"Stooq commodity fallback skipped for {c_name}: {se}")

            # Query Trading Economics table for live physical commodity quotes (Secondary Free Fallback)
            try:
                te_url = "https://tradingeconomics.com/commodities"
                te_resp = await UniversalScraperGuard.guarded_get(te_url, client=client, extra_headers=headers, timeout=5.0)
                if te_resp is not None and te_resp.status_code == 200:
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(te_resp.text, "html.parser")
                    for tr in soup.find_all("tr"):
                        line = tr.get_text(" ", strip=True).lower()
                        tds = tr.find_all("td")
                        if len(tds) >= 4:
                            p_text = tds[1].get_text(strip=True).replace(",", "")
                            pct_text = tds[3].get_text(strip=True).replace("%", "").replace(",", "")
                            try:
                                p_val = float(p_text)
                                pct_val = float(pct_text)
                                if "tin" in line and "platinum" not in line and "Timah" not in results:
                                    results["Timah"] = {"price": p_val, "pct": round(pct_val, 2)}
                                elif "nickel" in line and "Nikel" not in results:
                                    results["Nikel"] = {"price": p_val, "pct": round(pct_val, 2)}
                                elif "coal" in line and "coking" not in line and "Batubara" not in results:
                                    results["Batubara"] = {"price": p_val, "pct": round(pct_val, 2)}
                            except Exception:
                                pass
            except Exception as te_err:
                logger.debug(f"Trading Economics scraper skipped: {te_err}")

            # Query Markets Insider for physical metals / coal if available
            try:
                mi_url = "https://markets.insider.com/commodities"
                mi_resp = await UniversalScraperGuard.guarded_get(mi_url, client=client, extra_headers=headers, timeout=5.0)
                if mi_resp is not None and mi_resp.status_code == 200:
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(mi_resp.text, "html.parser")
                    for tr in soup.find_all("tr"):
                        tds = tr.find_all("td")
                        if len(tds) >= 4:
                            line_text = tr.get_text(" ", strip=True).lower()
                            p_raw = tds[1].get_text(strip=True).replace(",", "")
                            pct_raw = tds[3].get_text(strip=True).replace("%", "").replace(",", "")
                            try:
                                p_val = float(p_raw)
                                pct_val = float(pct_raw)
                                prev_val = round(p_val / (1.0 + pct_val / 100.0), 2) if (1.0 + pct_val / 100.0) != 0 else p_val
                                if "coal" in line_text and "coking" not in line_text and "Batubara" not in results:
                                    results["Batubara"] = {"price": p_val, "prev_price": prev_val, "pct": round(pct_val, 2)}
                                elif "nickel" in line_text and "Nikel" not in results:
                                    results["Nikel"] = {"price": p_val, "prev_price": prev_val, "pct": round(pct_val, 2)}
                                elif "tin" in line_text and "platinum" not in line_text and "Timah" not in results:
                                    results["Timah"] = {"price": p_val, "prev_price": prev_val, "pct": round(pct_val, 2)}
                            except Exception:
                                pass
            except Exception as mi_err:
                logger.debug(f"Markets Insider fallback skipped: {mi_err}")
        except Exception as e:
            logger.warning(f"Error executing live commodity price scraping: {e}")

        # Only persist genuinely scraped live quotes (never write baseline constants into daily snapshots)
        scraped_results = {k: dict(v) for k, v in results.items() if isinstance(v, dict) and float(v.get("price", 0.0)) > 0}
        fresh_scraped_count = len(scraped_results)

        # Resilient Backfill from Historical Snapshots for any commodity that failed outbound scraping
        benchmark_commodities = [
            "Perak", "Minyak Mentah WTI", "Minyak Mentah Brent", "Gas Alam",
            "Batubara", "Nikel", "Timah", "Tembaga", "Aluminium", "Gandum", "Jagung", "CPO", "Emas", "Bitcoin"
        ]

        # 1. Check PostgreSQL realtime_market_quotes for any commodity still missing (Zero Dummy SSOT)
        ticker_map = {
            "Emas": "GC=F",
            "Perak": "SI=F",
            "Minyak Mentah WTI": "CL=F",
            "Minyak Mentah Brent": "BZ=F",
            "Gas Alam": "NG=F",
            "Tembaga": "HG=F",
            "Aluminium": "ALI=F",
            "Gandum": "ZW=F",
            "Jagung": "ZC=F",
            "CPO": "FCPO.KL",
            "Bitcoin": "BTC-USD",
        }
        missing_commodities = [b for b in benchmark_commodities if b not in results or float(results[b].get("price", 0.0)) <= 0]
        if missing_commodities:
            try:
                from app.utils.db_session import async_session_factory
                from app.repositories.realtime_quote_repository import RealtimeQuoteRepository
                async with async_session_factory() as session:
                    repo = RealtimeQuoteRepository(session)
                    all_lookup_keys: List[str] = []
                    for m_name in missing_commodities:
                        all_lookup_keys.append(m_name)
                        if m_name in ticker_map:
                            all_lookup_keys.append(ticker_map[m_name])
                    quotes_by_ticker = await repo.get_by_tickers(all_lookup_keys)
                    for m_name in missing_commodities:
                        lookup_keys = [m_name]
                        if m_name in ticker_map:
                            lookup_keys.append(ticker_map[m_name])
                        for l_key in lookup_keys:
                            db_q = quotes_by_ticker.get(l_key.upper())
                            if db_q and db_q.price and float(db_q.price) > 0:
                                p_float = float(db_q.price)
                                c_float = float(db_q.change_pct or 0.0)
                                prev_float = round(p_float / (1.0 + c_float / 100.0), 2) if (c_float != 0 and (1.0 + c_float / 100.0) != 0) else p_float
                                results[m_name] = {
                                    "price": p_float,
                                    "prev_price": prev_float,
                                    "pct": c_float,
                                }
                                break
            except Exception as dbe:
                logger.debug(f"PostgreSQL realtime_market_quotes fallback for commodities error: {dbe}")

        # 2. Backfill from Historical Snapshots
        if prev_snap and isinstance(prev_snap, dict):
            for b_name in benchmark_commodities:
                if (b_name not in results or float(results[b_name].get("price", 0.0)) <= 0) and b_name in prev_snap:
                    if float(prev_snap[b_name].get("price", 0.0)) > 0:
                        results[b_name] = {
                            "price": float(prev_snap[b_name]["price"]),
                            "prev_price": float(prev_snap[b_name].get("prev_price") or prev_snap[b_name]["price"]),
                            "pct": float(prev_snap[b_name].get("pct", 0.0)),
                        }

        # 3. Backfill from Git-tracked official closing baseline for fresh VPS environments
        if BASELINE_COMMODITIES_FILE.exists():
            try:
                base_data = json.loads(BASELINE_COMMODITIES_FILE.read_text(encoding="utf-8"))
                for b_name in benchmark_commodities:
                    if (b_name not in results or float(results[b_name].get("price", 0.0)) <= 0) and b_name in base_data:
                        results[b_name] = dict(base_data[b_name])
            except Exception:
                pass

        # Ensure all entries have prev_price
        for c_k, c_v in results.items():
            if isinstance(c_v, dict) and "prev_price" not in c_v:
                p = float(c_v.get("price", 0.0))
                pc = float(c_v.get("pct", 0.0))
                c_v["prev_price"] = round(p / (1.0 + pc / 100.0), 2) if (pc != 0 and (1.0 + pc / 100.0) != 0) else p

        for c_v in scraped_results.values():
            if "prev_price" not in c_v:
                p = float(c_v.get("price", 0.0))
                pc = float(c_v.get("pct", 0.0))
                c_v["prev_price"] = round(p / (1.0 + pc / 100.0), 2) if (pc != 0 and (1.0 + pc / 100.0) != 0) else p

        # Persist ONLY genuine live scraped entries so stale baseline constants never pollute daily snapshots
        if fresh_scraped_count >= 5:
            try:
                LIVE_COMMODITIES_FILE.parent.mkdir(parents=True, exist_ok=True)
                LIVE_COMMODITIES_FILE.write_text(json.dumps(scraped_results, indent=2), encoding="utf-8")

                today_ymd = datetime.now().strftime("%Y-%m-%d")
                snapshot_dir = MACRO_CACHE_DIR / "snapshots"
                snapshot_dir.mkdir(parents=True, exist_ok=True)
                snapshot_file = snapshot_dir / f"{today_ymd}.json"
                snapshot_file.write_text(json.dumps(scraped_results, indent=2), encoding="utf-8")
            except Exception as e:
                logger.debug(f"Failed to write disk commodities cache/snapshot: {e}")

            try:
                r_client = await get_redis_client()
                if r_client:
                    await r_client.set(redis_key, json.dumps(results), ex=300)
                    await r_client.set("cache:commodities:live_quotes", json.dumps(scraped_results), ex=300)
            except Exception as e:
                logger.debug(f"Failed to write Redis commodities cache: {e}")
        else:
            logger.warning(
                f"Skipped overwriting daily commodity snapshot because fresh scraped count ({fresh_scraped_count}) < 5."
            )

        return results

    @classmethod
    def get_previous_daily_snapshot(cls, target_date_str: str | None = None) -> dict[str, dict[str, float]]:
        """
        Reads the most recent daily closing snapshot before target_date (searching up to 7 days back).
        Snapshots are stored in backend/cache/macro/snapshots/{YYYY-MM-DD}.json.
        """
        try:
            snapshot_dir = MACRO_CACHE_DIR / "snapshots"
            if not snapshot_dir.exists():
                return {}

            if target_date_str:
                base_dt = datetime.strptime(target_date_str, "%Y-%m-%d")
            else:
                base_dt = datetime.now()

            # Search backwards from yesterday up to 7 days to account for weekends or market holidays
            for days_back in range(1, 8):
                prev_date = (base_dt - timedelta(days=days_back)).strftime("%Y-%m-%d")
                snap_path = snapshot_dir / f"{prev_date}.json"
                if snap_path.exists():
                    try:
                        data = json.loads(snap_path.read_text(encoding="utf-8"))
                        if isinstance(data, dict) and len(data) >= 5:
                            logger.info(f"Loaded previous daily macro snapshot from {snap_path.name}")
                            return data
                    except Exception as err:
                        logger.debug(f"Error parsing snapshot {snap_path}: {err}")
        except Exception as e:
            logger.debug(f"get_previous_daily_snapshot error: {e}")
        return {}

    @classmethod
    def get_historical_snapshot_points(cls, commodity_name: str, limit: int = 20) -> list[float]:
        """
        Extracts historical closing prices from daily snapshots while filtering out
        unit-mismatched outliers (>2.5x jump vs latest) and flat baseline runs.
        """
        try:
            snapshot_dir = MACRO_CACHE_DIR / "snapshots"
            if not snapshot_dir.exists():
                return []
            snap_files = sorted(snapshot_dir.glob("*.json"))
            raw_points: list[float] = []
            for f in snap_files[-limit:]:
                try:
                    data = json.loads(f.read_text(encoding="utf-8"))
                    if isinstance(data, dict) and commodity_name in data:
                        val = float(data[commodity_name].get("price", 0.0))
                        if val > 0:
                            raw_points.append(round(val, 2))
                except Exception:
                    continue
            if not raw_points:
                return []
            anchor = raw_points[-1]
            return [p for p in raw_points if 0.4 <= (p / anchor) <= 2.5]
        except Exception as e:
            logger.debug(f"Error fetching snapshot points for {commodity_name}: {e}")
            return []

    @classmethod
    async def fetch_newcastle_coal_price(cls) -> tuple[float, float]:
        """Backward-compatible helper returning Newcastle Coal (price, pct)."""
        data = await cls.fetch_trading_economics_commodities()
        coal = data.get("Batubara", {"price": 151.15, "pct": 0.40})
        return float(coal["price"]), float(coal["pct"])

    _COMMODITY_CATALOG: list[tuple[str, str, str, str]] = [
        ("Emas", "GC=F", "Logam Mulia", "USD/oz"),
        ("Perak", "SI=F", "Logam Mulia", "USD/oz"),
        ("Minyak Mentah WTI", "CL=F", "Energi", "USD/bbl"),
        ("Minyak Mentah Brent", "BZ=F", "Energi", "USD/bbl"),
        ("Gas Alam", "NG=F", "Energi", "USD/MMBtu"),
        ("Batubara", "MTF=F", "Energi", "USD/ton"),
        ("Nikel", "NI=F", "Logam Industri", "USD/ton"),
        ("Timah", "TIN", "Logam Industri", "USD/ton"),
        ("Tembaga", "HG=F", "Logam Industri", "USD/lb"),
        ("Aluminium", "ALI=F", "Logam Industri", "USD/ton"),
        ("Gandum", "ZW=F", "Agrikultur", "USD/bu"),
        ("Jagung", "ZC=F", "Agrikultur", "USD/bu"),
        ("CPO", "FCPO.KL", "Agrikultur", "USD/ton"),
    ]

    _MOMENTUM_TIERS: list[tuple[float, str, str]] = [
        (1.0, "📈", "Strong Buyer Momentum"),
        (0.2, "📈", "Moderate Buying Interest"),
        (-0.2, "↔️", "Consolidation Range"),
        (-1.0, "📉", "Minor Seller Pressure"),
        (-float("inf"), "📉", "Sellers In Control"),
    ]

    @classmethod
    async def get_live_commodities_movement_data(cls, force_refresh: bool = False) -> dict[str, Any]:
        """
        Single Source of Truth for benchmark commodity movements used by both
        WhatsApp broadcasts and Web Market Top Gainers & Losers.
        """
        import math
        import time as _time

        te_data = await cls.fetch_trading_economics_commodities(force_refresh=force_refresh)
        yesterday_snapshot = cls.get_previous_daily_snapshot()

        base_data: dict[str, Any] = {}
        if BASELINE_COMMODITIES_FILE.exists():
            try:
                base_data = json.loads(BASELINE_COMMODITIES_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass

        items: list[dict[str, Any]] = []
        for name, symbol, category, unit in cls._COMMODITY_CATALOG:
            info = (te_data.get(name) if isinstance(te_data, dict) else None) or {}
            raw_price = info.get("price", 0.0) if isinstance(info, dict) else 0.0
            try:
                price_now = float(raw_price)
            except (TypeError, ValueError):
                price_now = 0.0
            if not math.isfinite(price_now) or price_now <= 0:
                if name in yesterday_snapshot and float(yesterday_snapshot[name].get("price", 0.0)) > 0:
                    info = yesterday_snapshot[name]
                    price_now = float(info.get("price", 0.0))
                elif name in base_data:
                    info = base_data[name]
                    price_now = float(info.get("price", 0.0))

            if "prev_price" in info and float(info["prev_price"]) > 0 and "pct" in info:
                price_yesterday = float(info["prev_price"])
                pct = float(info["pct"])
                delta = price_now - price_yesterday
            elif name in yesterday_snapshot and float(yesterday_snapshot[name].get("price", 0.0)) > 0:
                price_yesterday = float(yesterday_snapshot[name]["price"])
                delta = price_now - price_yesterday
                pct = round((delta / price_yesterday) * 100.0, 2) if price_yesterday > 0 else 0.0
            else:
                pct = float(info.get("pct", 0.0) or 0.0)
                price_yesterday = (
                    round(price_now / (1.0 + pct / 100.0), 2)
                    if (pct != 0 and (1.0 + pct / 100.0) != 0)
                    else price_now
                )
                delta = price_now - price_yesterday

            if not math.isfinite(pct):
                pct = 0.0

            if abs(delta) < 0.0001:
                feed_pct = float(info.get("pct", 0.0) or 0.0)
                if math.isfinite(feed_pct) and abs(feed_pct) >= 0.01:
                    pct = feed_pct
                    if "prev_price" in info and float(info["prev_price"]) > 0:
                        price_yesterday = float(info["prev_price"])
                    else:
                        price_yesterday = (
                            round(price_now / (1.0 + pct / 100.0), 2)
                            if (pct != 0 and (1.0 + pct / 100.0) != 0)
                            else price_now
                        )
                    delta = price_now - price_yesterday
                    is_zero = False
                else:
                    is_zero = True
                    pct = 0.0
            else:
                is_zero = round(pct, 2) == 0.0
                if is_zero:
                    pct = 0.0

            emoji, trend = ("↔️", "Consolidation Range") if is_zero else next(
                (e, t) for threshold, e, t in cls._MOMENTUM_TIERS if pct >= threshold
            )

            items.append({
                "name": name,
                "symbol": symbol,
                "category": category,
                "unit": unit,
                "price": price_now if (math.isfinite(price_now) and price_now > 0) else 0.0,
                "prev_price": price_yesterday,
                "delta": delta,
                "pct": pct,
                "is_zero": is_zero,
                "emoji": emoji,
                "trend": trend,
            })

        valid_items = [c for c in items if c["price"] > 0]
        top_gainers = sorted(
            [c for c in valid_items if c["pct"] > 0 and not c["is_zero"]],
            key=lambda x: (-x["pct"], x["symbol"]),
        )
        top_losers = sorted(
            [c for c in valid_items if c["pct"] < 0 and not c["is_zero"]],
            key=lambda x: (x["pct"], x["symbol"]),
        )
        return {
            "items": items,
            "expected": len(cls._COMMODITY_CATALOG),
            "top_gainers": top_gainers,
            "top_losers": top_losers,
            "fetched_at": int(_time.time()),
        }

    @classmethod
    async def get_live_commodities_movement_id(cls, force_refresh: bool = False) -> str:
        """
        Formats live physical benchmark commodities movement + Top Kenaikan/Penurunan
        in Indonesian directly from get_live_commodities_movement_data().
        """
        snapshot = await cls.get_live_commodities_movement_data(force_refresh=force_refresh)
        line_items: list[str] = []
        for c in snapshot["items"]:
            pct_str = "0%" if c["is_zero"] else f"{c['pct']:+.2f}%"
            line_items.append(f"{c['emoji']} {c['name']}: {c['price']:,.2f} USD ({pct_str}) - {c['trend']}")

        top_gainers = snapshot["top_gainers"][:3]
        top_losers = snapshot["top_losers"][:3]
        gainers_str = ", ".join([f"{c['name']} ({c['pct']:+.2f}%)" for c in top_gainers]) if top_gainers else "-"
        losers_str = ", ".join([f"{c['name']} ({c['pct']:+.2f}%)" for c in top_losers]) if top_losers else "-"

        body = "\n".join(line_items)
        return (
            "🛢️ LIVE PERGERAKAN HARGA KOMODITAS DUNIA:\n"
            f"{body}\n\n"
            f"🔥 Top Kenaikan: {gainers_str}\n"
            f"🔻 Top Penurunan: {losers_str}"
        )

    @classmethod
    async def generate_market_synthesis(
        cls,
        doc: ScrapedRawDocument,
        commodity_summary: str = "",
        is_global: bool = True
    ) -> str:
        """
        Dynamically synthesizes professional market insights from news headlines,
        underlying article context, and commodity price movements.
        Strict rule: Absolutely NO mentions of 'AI', 'kecerdasan buatan', or 'WAHA'.
        Language: Fluent, executive-level Indonesian. Flexible output (not strict JSON).
        """
        market_type = "Pasar Global, Wall Street (S&P 500) & Komoditas Global" if is_global else "Bursa Efek Indonesia (IHSG & Sektor Domestik)"

        system_prompt = f"""
Anda adalah Senior Global Macro & Sector Investment Strategist independen.
Tugas Anda adalah menulis sintesis analisis dan prospek pasar secara profesional, tajam, dan mengalir bebas dalam Bahasa Indonesia (2 hingga 3 paragraf padat).

Konteks Pasar: {market_type}.

Panduan Penulisan:
1. Hubungkan katalis berita utama dan dinamika komoditas ke sentimen pasar secara logis.
2. Jelaskan transmisi dampaknya ke sektor-sektor terkait (seperti energi, perbankan, teknologi, tambang/mineral, atau manufaktur).
3. Berikan panduan taktis yang berimbang dan actionable bagi investor institusi maupun ritel.
4. GAYA PENULISAN: Bersifat alami, berbobot seperti laporan riset sekuritas/ekuitas papan atas.
5. ATURAN MUTLAK: DILARANG KERAS menggunakan kata "AI", "kecerdasan buatan", "WAHA", atau format cetak kaku/robotik. Tulis murni sebagai catatan analisis strategis.
""".strip()

        user_prompt = f"""
Judul Berita Terkini: {doc.title}
Aset/Emiten: ${doc.ticker}
Sumber: {doc.source_name}
Ringkasan Isi Berita:
{doc.raw_text[:600]}

Data Pergerakan Komoditas Terkini (USD):
{commodity_summary}

Tolong berikan sintesis dan prospek pasarnya sekarang dalam Bahasa Indonesia tanpa menyebut kata AI. Jika mengutip harga acuan komoditas, selalu sertakan satuan USD.
""".strip()

        try:
            if "11434" in settings.LLM_MODEL_URL or "11.20.2.201" in settings.LLM_MODEL_URL:
                ollama_base = settings.LLM_MODEL_URL.replace("/v1", "")
                payload = {
                    "model": settings.LLM_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "stream": False,
                    "options": {"num_gpu": 0, "temperature": 0.3, "num_predict": 280},
                }
                client = get_http_client()
                r = await client.post(f"{ollama_base}/api/chat", json=payload, timeout=75.0)
                r.raise_for_status()
                data = r.json()
                text = data.get("message", {}).get("content", "").strip()
            else:
                text = (
                    await LLMFactory.invoke_for_broadcast(
                        [
                            SystemMessage(content=system_prompt),
                            HumanMessage(content=user_prompt),
                        ],
                        temperature=0.3,
                        max_tokens=700,
                    )
                ).strip()

            text = re.sub(r"\b(AI|Kecerdasan Buatan|WAHA)\b", "analis pasar", text, flags=re.IGNORECASE)
            return text
        except Exception as e:
            logger.warning(f"Fallback synthesis due to LLM exception: {e}")
            if is_global:
                return (
                    f"Perkembangan terkini seputar {doc.title} memberikan sinyal penting bagi transmisi risiko pasar modal global. "
                    "Kenaikan volatilitas dan penyesuaian ekspektasi suku bunga global cenderung menekan valuasi saham-saham ber-multiple tinggi di Wall Street, "
                    "sementara ketahanan harga komoditas energi dan tambang (seperti minyak mentah dan nikel) membuka ruang mitigasi selektif bagi emiten berbasis sumber daya alam. "
                    "Pelaku pasar disarankan mempertahankan disiplin alokasi pada aset berfundamental defensif dan mencermati konfirmasi likuiditas sebelum menambah eksposur risiko."
                )
            else:
                return (
                    f"Aksi korporasi dan informasi material terkait ${doc.ticker} ({doc.title}) menjadi katalis penggerak likuiditas di Bursa Efek Indonesia. "
                    "Sentimen ini berpotensi memberikan dorongan sektoral jangka pendek, khususnya pada rantai pasok dan entitas terafiliasi. "
                    "Investor diimbau mengamati volume akumulasi serta konfirmasi jadwal pelaksanaan untuk mengoptimalkan momentum rotasi portofolio IHSG."
                )

