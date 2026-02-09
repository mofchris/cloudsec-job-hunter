import os

import httpx

from scrapers.base import BaseScraper


class AdzunaScraper(BaseScraper):
    """Scraper for Adzuna REST API. Requires free API key."""

    @property
    def name(self) -> str:
        return "adzuna"

    @property
    def requires_api_key(self) -> bool:
        return True

    @property
    def is_enabled(self) -> bool:
        return bool(os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY"))

    def search(self, query: str, location: str = "us", **kwargs) -> list:
        """Search Adzuna jobs. Returns up to 50 results per call."""
        country = kwargs.get("country_code", "us")
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
        params = {
            "app_id": os.getenv("ADZUNA_APP_ID"),
            "app_key": os.getenv("ADZUNA_APP_KEY"),
            "results_per_page": 50,
            "what": query,
            "content-type": "application/json",
        }
        if location:
            params["where"] = location

        try:
            resp = httpx.get(url, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"[Adzuna] Error: {e}")
            return []

        return [
            {
                "title": r.get("title", ""),
                "company": r.get("company", {}).get("display_name", "Unknown"),
                "location": r.get("location", {}).get("display_name", ""),
                "description": r.get("description", ""),
                "url": r.get("redirect_url", ""),
                "date_posted": r.get("created", ""),
                "salary_min": r.get("salary_min"),
                "salary_max": r.get("salary_max"),
            }
            for r in data.get("results", [])
        ]
