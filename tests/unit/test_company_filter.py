"""Tests for company blocklist filter."""

from filters.company_filter import is_blocked, load_blocklist


class TestLoadBlocklist:
    def test_loads_non_empty(self, blocklist):
        assert len(blocklist) > 0

    def test_all_lowercase(self, blocklist):
        for pattern in blocklist:
            assert pattern == pattern.lower()

    def test_no_comments(self, blocklist):
        for pattern in blocklist:
            assert not pattern.startswith("#")

    def test_no_blank_lines(self, blocklist):
        for pattern in blocklist:
            assert pattern.strip() != ""


class TestIsBlocked:
    def test_blocks_google(self, blocklist):
        assert is_blocked("Google LLC", blocklist) is True

    def test_blocks_crowdstrike(self, blocklist):
        assert is_blocked("CrowdStrike Holdings", blocklist) is True

    def test_blocks_amazon_web_services(self, blocklist):
        assert is_blocked("Amazon Web Services", blocklist) is True

    def test_blocks_palo_alto(self, blocklist):
        assert is_blocked("Palo Alto Networks, Inc.", blocklist) is True

    def test_allows_goldman_sachs(self, blocklist):
        assert is_blocked("Goldman Sachs", blocklist) is False

    def test_allows_shell(self, blocklist):
        assert is_blocked("Shell", blocklist) is False

    def test_allows_pfizer(self, blocklist):
        assert is_blocked("Pfizer", blocklist) is False

    def test_empty_string(self, blocklist):
        assert is_blocked("", blocklist) is False

    def test_none_company(self, blocklist):
        assert is_blocked(None, blocklist) is False
