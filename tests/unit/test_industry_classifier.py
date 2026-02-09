"""Tests for industry classifier."""

from filters.industry_classifier import classify_industry, load_industries


class TestLoadIndustries:
    def test_loads_all_industries(self, industries):
        expected = {
            "finance", "energy", "manufacturing", "aerospace_defense",
            "healthcare_pharma", "logistics_transport", "government_public",
            "retail_consumer",
        }
        assert set(industries.keys()) == expected

    def test_each_industry_has_keywords(self, industries):
        for name, config in industries.items():
            assert len(config["keywords"]) > 0, f"{name} has no keywords"

    def test_each_industry_has_known_companies(self, industries):
        for name, config in industries.items():
            assert len(config["known_companies"]) > 0, f"{name} has no known companies"


class TestClassifyIndustry:
    def test_known_company_goldman_sachs(self, industries):
        tag, confidence = classify_industry("Goldman Sachs", "", industries)
        assert tag == "finance"
        assert confidence >= 80

    def test_known_company_shell(self, industries):
        tag, confidence = classify_industry("Shell Energy", "", industries)
        assert tag == "energy"
        assert confidence >= 80

    def test_known_company_boeing(self, industries):
        tag, confidence = classify_industry("Boeing Corporation", "", industries)
        assert tag == "aerospace_defense"
        assert confidence >= 80

    def test_description_keywords_energy(self, industries):
        desc = "We operate oil gas pipeline drilling operations across the Gulf."
        tag, confidence = classify_industry("Unknown Corp", desc, industries)
        assert tag == "energy"
        assert confidence >= 60

    def test_description_single_keyword(self, industries):
        desc = "Join our trading team for an exciting role."
        tag, confidence = classify_industry("Unknown Corp", desc, industries)
        assert tag == "finance"
        assert confidence == 40

    def test_unknown_company_no_keywords(self, industries):
        tag, confidence = classify_industry("Acme Widgets", "A great place to work.", industries)
        assert tag == "other"
        assert confidence == 0

    def test_empty_inputs(self, industries):
        tag, confidence = classify_industry("", "", industries)
        assert tag == "other"
        assert confidence == 0
