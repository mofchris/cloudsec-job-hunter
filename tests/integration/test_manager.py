from scrapers.manager import run_all_scrapers


class _FailScraper:
    name = "failing"
    is_enabled = True
    def search(self, q, l, **kw):
        raise ConnectionError("simulated failure")


class _OKScraper:
    name = "working"
    is_enabled = True
    def search(self, q, l, **kw):
        return [{"title": "Test Job", "company": "TestCo", "url": "https://x.com"}]


class _DisabledScraper:
    name = "disabled"
    is_enabled = False
    def search(self, q, l, **kw):
        return [{"title": "Should not appear"}]


def test_manager_handles_failure():
    results, status = run_all_scrapers("test", "", [_FailScraper(), _OKScraper()])
    assert len(results) >= 1
    assert any(s["status"] == "error" for s in status)
    assert any(s["status"] == "ok" for s in status)


def test_manager_skips_disabled():
    results, status = run_all_scrapers("test", "", [_DisabledScraper(), _OKScraper()])
    assert len(status) == 1  # Only the enabled one
    assert status[0]["name"] == "working"


def test_manager_empty_scraper_list():
    results, status = run_all_scrapers("test", "", [])
    assert results == []
    assert status == []
