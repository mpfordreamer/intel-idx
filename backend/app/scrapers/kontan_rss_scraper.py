from app.scrapers.base_scraper import BaseRSSScraper


class KontanRSSScraper(BaseRSSScraper):
    """
    Scraper for Kontan Investasi RSS Feed (detailed quantitative corporate actions: Right Issue, Stock Split, Private Placement, Warrant).
    Inherits robust HTTP fetching, HTML parsing, and ticker extraction from BaseRSSScraper.
    """

    RSS_ENDPOINT = "https://investasi.kontan.co.id/rss"

    def __init__(self):
        super().__init__(source_name="KONTAN_INVESTASI_RSS", endpoint=self.RSS_ENDPOINT)
