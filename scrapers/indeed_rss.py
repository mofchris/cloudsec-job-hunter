import httpx
from xml.etree import ElementTree

from scrapers.base import BaseScraper


class IndeedRSSScraper(BaseScraper):
    """Scraper for Indeed RSS feed. No API key required."""

    @property
    def name(self) -> str:
        return "indeed_rss"

    @property
    def is_enabled(self) -> bool:
        # Disabled: Indeed RSS feed consistently returns 404/429 as of Feb 2026.
        # Re-enable if Indeed restores RSS support.
        return False

    def search(self, query: str, location: str = "", **kwargs) -> list:
        """Search Indeed via RSS feed. Returns ~25 results per query."""
        q = query.replace(" ", "+")
        loc = location.replace(" ", "+")
        url = f"https://www.indeed.com/rss?q={q}&l={loc}"

        try:
            resp = httpx.get(
                url,
                headers={"User-Agent": "CloudSecJobHunter/1.0"},
                timeout=15,
            )
            resp.raise_for_status()
            root = ElementTree.fromstring(resp.content)
        except Exception as e:
            print(f"[Indeed RSS] Error: {e}")
            return []

        jobs = []
        for item in root.findall(".//item"):
            title_text = item.findtext("title", "")
            parts = title_text.rsplit(" - ", 2)  # "Title - Company - Location"
            jobs.append({
                "title": parts[0] if len(parts) >= 1 else title_text,
                "company": parts[1] if len(parts) >= 2 else "Unknown",
                "location": parts[2] if len(parts) >= 3 else "",
                "description": item.findtext("description", ""),
                "url": item.findtext("link", ""),
                "date_posted": item.findtext("pubDate", ""),
            })
        return jobs
