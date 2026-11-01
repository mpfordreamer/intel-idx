from app.scrapers.base_scraper import BaseRSSScraper


class CNBCRSSScraper(BaseRSSScraper):
    """
    Scraper for CNBC Indonesia Market RSS Feed (breaking real-time news, konglomerat moves, UMA/suspension).
    Inherits robust HTTP fetching, HTML parsing, and ticker extraction from BaseRSSScraper.
    Caches historical documents to backend/cache/cnbc_id_history.jsonl.
    """

    RSS_ENDPOINT = "https://www.cnbcindonesia.com/market/rss"

    def __init__(self):
        super().__init__(source_name="CNBC_ID", endpoint=self.RSS_ENDPOINT)
