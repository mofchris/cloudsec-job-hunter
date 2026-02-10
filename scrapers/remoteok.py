import httpx
from scrapers.base import BaseScraper


class RemoteOKScraper(BaseScraper):
    """Scraper for RemoteOK.com public JSON API. No API key required."""

    @property
    def name(self) -> str:
        return "remoteok"

    def search(self, query: str, location: str = "", **kwargs) -> list:
        """Search RemoteOK jobs by keyword matching against title and tags."""
        try:
            resp = httpx.get(
                "https://remoteok.com/api",
                headers={"User-Agent": "CloudSecJobHunter/1.0"},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"[RemoteOK] Error: {e}")
            return []

        words = query.lower().split()
        jobs = []
        for job in data[1:]:  # First item is metadata
            title = job.get("position", "")
            tags = " ".join(job.get("tags", []))
            if any(w in title.lower() or w in tags.lower() for w in words):
                jobs.append({
                    "title": title,
                    "company": job.get("company", "Unknown"),
                    "location": "Remote",
                    "description": job.get("description", ""),
                    "url": f"https://remoteok.com/remote-jobs/{job.get('slug', '')}",
                    "date_posted": job.get("date", ""),
                    "salary_min": job.get("salary_min"),
                    "salary_max": job.get("salary_max"),
                })
        return jobs
