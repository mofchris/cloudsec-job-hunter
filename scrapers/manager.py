import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from scrapers.base import BaseScraper

logger = logging.getLogger(__name__)


def run_all_scrapers(
    query: str, location: str, scrapers: list[BaseScraper]
) -> tuple[list, list]:
    """Run all enabled scrapers in parallel. Returns (results, status_list)."""
    all_results = []
    status = []

    enabled = [s for s in scrapers if s.is_enabled]
    if not enabled:
        logger.warning("No scrapers enabled")
        return [], []

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {
            executor.submit(s.search, query, location): s for s in enabled
        }
        for future in as_completed(futures, timeout=45):
            scraper = futures[future]
            try:
                results = future.result(timeout=30)
                # Tag each raw result with its source
                for r in results:
                    r["_source"] = scraper.name
                all_results.extend(results)
                status.append({
                    "name": scraper.name,
                    "status": "ok",
                    "count": len(results),
                })
                logger.info(f"{scraper.name}: {len(results)} results")
            except Exception as e:
                logger.warning(f"{scraper.name} failed: {e}")
                status.append({
                    "name": scraper.name,
                    "status": "error",
                    "error": str(e),
                })

    return all_results, status
