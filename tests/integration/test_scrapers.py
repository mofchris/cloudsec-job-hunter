import pytest
from scrapers.remoteok import RemoteOKScraper


class TestRemoteOK:
    def test_returns_list(self):
        results = RemoteOKScraper().search("engineer", "")
        assert isinstance(results, list)

    def test_results_have_required_fields(self):
        results = RemoteOKScraper().search("engineer", "")
        for job in results[:3]:
            assert "title" in job and job["title"]
            assert "company" in job
            assert "url" in job and job["url"]

    def test_handles_empty_query(self):
        results = RemoteOKScraper().search("xyznonexistent99999", "")
        assert isinstance(results, list)


class TestAdzuna:
    def test_returns_list(self):
        from scrapers.adzuna import AdzunaScraper
        s = AdzunaScraper()
        if not s.is_enabled:
            pytest.skip("Adzuna API keys not configured")
        results = s.search("security", "")
        assert isinstance(results, list)
        assert len(results) > 0

    def test_results_have_required_fields(self):
        from scrapers.adzuna import AdzunaScraper
        s = AdzunaScraper()
        if not s.is_enabled:
            pytest.skip("Adzuna API keys not configured")
        results = s.search("security", "")
        for job in results[:3]:
            assert "title" in job and job["title"]
            assert "company" in job
            assert "url" in job and job["url"]


class TestIndeedRSS:
    def test_returns_list_on_failure(self):
        """Indeed RSS is currently dead, but scraper should return [] not crash."""
        from scrapers.indeed_rss import IndeedRSSScraper
        results = IndeedRSSScraper().search("security", "")
        assert isinstance(results, list)
