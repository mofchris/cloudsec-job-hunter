from scrapers.adzuna import AdzunaScraper
from scrapers.indeed_rss import IndeedRSSScraper
from scrapers.remoteok import RemoteOKScraper

AVAILABLE_SCRAPERS = [
    AdzunaScraper(),
    RemoteOKScraper(),
    IndeedRSSScraper(),
]
