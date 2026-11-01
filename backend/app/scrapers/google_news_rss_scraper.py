from app.schemas.event_schema import ScrapedRawDocument
from app.scrapers.base_scraper import BaseRSSScraper
from app.utils.logger import get_logger

logger = get_logger("scraper.google_news_rss")


class GoogleNewsRSSScraper(BaseRSSScraper):
    """
    Scraper for Google News RSS Engine aggregating CNBC, Kontan, Bisnis.com, and Investor Daily.
    100% free, real-time indexation, zero Cloudflare/Akamai/CAPTCHA restrictions.
    Inherits robust HTTP fetching, HTML parsing, and ticker extraction from BaseRSSScraper.
    """

    RSS_ENDPOINT = (
        "https://news.google.com/rss/search?q="
        "site:kontan.co.id+OR+site:cnbcindonesia.com+OR+site:bisnis.com+OR+site:investor.id+"
        "%28%22stock+split%22+OR+%22rights+issue%22+OR+%22akuisisi%22+OR+%22backdoor+listing%22+OR+%22private+placement%22%29"
        "&hl=id-ID&gl=ID&ceid=ID:id"
    )

    def __init__(self):
        super().__init__(source_name="GOOGLE_NEWS_RSS", endpoint=self.RSS_ENDPOINT)

    async def scrape_by_ticker(self, ticker: str) -> list[ScrapedRawDocument]:
        """On-demand targeted scrape by querying Google News search for ticker."""
        clean_ticker = ticker.upper().replace("$", "").strip()
        url = (
            f"https://news.google.com/rss/search?q={clean_ticker}+saham+OR+emiten"
            f"+site:kontan.co.id+OR+site:cnbcindonesia.com+OR+site:bisnis.com"
            f"&hl=id-ID&gl=ID&ceid=ID:id"
        )
        documents: list[ScrapedRawDocument] = []
        try:
            feed = await self._fetch_rss(url)
            documents = self._parse_feed(feed, max_items=15, forced_ticker=clean_ticker)
        except Exception as e:
            logger.error(f"Failed to scrape_by_ticker for {ticker} from Google News", error=str(e))
        return documents
