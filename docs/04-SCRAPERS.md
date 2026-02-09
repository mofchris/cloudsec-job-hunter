# 04-SCRAPERS.md — Data Sources & Scraper Implementations

> **When to read**: When adding or debugging a scraper.

---

## BaseScraper Interface

Every scraper implements this (defined in `scrapers/base.py`):

```python
class BaseScraper(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def search(self, query: str, location: str, **kwargs) -> List[dict]: ...

    @property
    def requires_api_key(self) -> bool: return False

    @property
    def is_enabled(self) -> bool: return True
```

Every `search()` returns `list[dict]` with at minimum: `title`, `company`, `location`, `description`, `url`. Additional fields: `date_posted`, `salary_min`, `salary_max`, `salary_raw`.

---

## Source 1: RemoteOK (No Key — Build First)

```python
# scrapers/remoteok.py
import httpx
from scrapers.base import BaseScraper

class RemoteOKScraper(BaseScraper):
    @property
    def name(self): return "remoteok"

    def search(self, query: str, location: str = "", **kwargs) -> list:
        try:
            resp = httpx.get("https://remoteok.com/api",
                headers={"User-Agent": "CloudSecJobHunter/1.0"}, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"[RemoteOK] Error: {e}")
            return []

        q = query.lower()
        jobs = []
        for job in data[1:]:  # First item is metadata
            title = job.get("position", "")
            tags = " ".join(job.get("tags", []))
            if q in title.lower() or q in tags.lower():
                jobs.append({
                    "title": title, "company": job.get("company", "Unknown"),
                    "location": "Remote",
                    "description": job.get("description", ""),
                    "url": f"https://remoteok.com/remote-jobs/{job.get('slug', '')}",
                    "date_posted": job.get("date", ""),
                    "salary_min": job.get("salary_min"),
                    "salary_max": job.get("salary_max"),
                })
        return jobs
```

**Test**: `python -c "from scrapers.remoteok import RemoteOKScraper; print(len(RemoteOKScraper().search('security', '')))"`

---

## Source 2: Adzuna API (Free Key — Best Quality)

**Setup**: Sign up at https://developer.adzuna.com → get `app_id` + `app_key` → add to `.env`.

```python
# scrapers/adzuna.py
import os, httpx
from scrapers.base import BaseScraper

class AdzunaScraper(BaseScraper):
    @property
    def name(self): return "adzuna"

    @property
    def requires_api_key(self): return True

    @property
    def is_enabled(self):
        return bool(os.getenv("ADZUNA_APP_ID") and os.getenv("ADZUNA_APP_KEY"))

    def search(self, query: str, location: str = "us", **kwargs) -> list:
        country = kwargs.get("country_code", "us")
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
        params = {
            "app_id": os.getenv("ADZUNA_APP_ID"),
            "app_key": os.getenv("ADZUNA_APP_KEY"),
            "results_per_page": 50, "what": query,
            "content-type": "application/json",
        }
        if location: params["where"] = location

        try:
            resp = httpx.get(url, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"[Adzuna] Error: {e}")
            return []

        return [{
            "title": r.get("title", ""),
            "company": r.get("company", {}).get("display_name", "Unknown"),
            "location": r.get("location", {}).get("display_name", ""),
            "description": r.get("description", ""),
            "url": r.get("redirect_url", ""),
            "date_posted": r.get("created", ""),
            "salary_min": r.get("salary_min"),
            "salary_max": r.get("salary_max"),
        } for r in data.get("results", [])]
```

**Rate limit**: 250 requests/day. Resets midnight UTC.

---

## Source 3: Jooble API (Free Key)

**Setup**: Request key at https://jooble.org/api/about → add `JOOBLE_API_KEY` to `.env`.

```python
# scrapers/jooble.py
import os, httpx
from scrapers.base import BaseScraper

class JoobleScraper(BaseScraper):
    @property
    def name(self): return "jooble"

    @property
    def requires_api_key(self): return True

    @property
    def is_enabled(self): return bool(os.getenv("JOOBLE_API_KEY"))

    def search(self, query: str, location: str = "", **kwargs) -> list:
        url = f"https://jooble.org/api/{os.getenv('JOOBLE_API_KEY')}"
        try:
            resp = httpx.post(url, json={"keywords": query, "location": location}, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"[Jooble] Error: {e}")
            return []

        return [{
            "title": j.get("title", ""), "company": j.get("company", "Unknown"),
            "location": j.get("location", ""), "description": j.get("snippet", ""),
            "url": j.get("link", ""), "date_posted": j.get("updated", ""),
            "salary_raw": j.get("salary", ""),
        } for j in data.get("jobs", [])]
```

---

## Source 4: Indeed RSS (No Key)

```python
# scrapers/indeed_rss.py
import httpx
from xml.etree import ElementTree
from scrapers.base import BaseScraper

class IndeedRSSScraper(BaseScraper):
    @property
    def name(self): return "indeed_rss"

    def search(self, query: str, location: str = "", **kwargs) -> list:
        q = query.replace(" ", "+")
        loc = location.replace(" ", "+")
        url = f"https://www.indeed.com/rss?q={q}&l={loc}"
        try:
            resp = httpx.get(url, headers={"User-Agent": "CloudSecJobHunter/1.0"}, timeout=15)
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
```

**Limit**: ~25 results per query. No pagination.

---

## Source 5: Google Jobs (Fragile — Last Resort)

Google Jobs requires scraping Google search HTML, which changes frequently. Use a polite delay (2-5s between requests), limit to 1-2 requests per session, and treat this scraper as "best effort." When it breaks, disable it in `.env` and keep using the other 4 sources.

Implementation is more complex (BeautifulSoup parsing of Google's HTML). See the code comments in `scrapers/google_jobs.py` for the current selectors.

---

## Scraper Manager

```python
# scrapers/manager.py
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

logger = logging.getLogger(__name__)

def run_all_scrapers(query: str, location: str, scrapers: list) -> tuple[list, list]:
    all_results = []
    status = []

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {
            executor.submit(s.search, query, location): s
            for s in scrapers if s.is_enabled
        }
        for future in as_completed(futures, timeout=45):
            scraper = futures[future]
            try:
                results = future.result(timeout=30)
                all_results.extend(results)
                status.append({"name": scraper.name, "status": "ok", "count": len(results)})
            except Exception as e:
                logger.warning(f"{scraper.name} failed: {e}")
                status.append({"name": scraper.name, "status": "error", "error": str(e)})

    return all_results, status
```

---

## Adding a New Scraper

1. Create `scrapers/newsource.py` implementing `BaseScraper`
2. Test in isolation: `python -c "from scrapers.newsource import ...; print(...)"`
3. Register in `scrapers/__init__.py`: `AVAILABLE_SCRAPERS.append(NewSourceScraper())`
4. Restart app → search → verify new source badge appears

**Pattern**: Copy `remoteok.py` as a template. Replace the URL, response parsing, and field mapping. Keep the try/except wrapper. Return `list[dict]` with the standard fields.
