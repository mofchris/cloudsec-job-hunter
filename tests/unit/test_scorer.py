"""Tests for relevance scorer."""

from datetime import date, timedelta

from filters.scorer import calculate_relevance


TARGET_INDUSTRIES = [
    "finance", "energy", "manufacturing", "aerospace_defense",
    "healthcare_pharma", "logistics_transport", "government_public",
    "retail_consumer",
]


class TestCalculateRelevance:
    def test_strong_match(self):
        """Exact title + target industry + recent + salary + long description → high score."""
        job = {
            "title": "Cloud Security Engineer",
            "industry_tag": "finance",
            "date_posted": date.today().isoformat(),
            "salary_min": 150000,
            "salary_max": 190000,
            "description": "x" * 600,
        }
        score = calculate_relevance(job, "cloud security engineer", TARGET_INDUSTRIES)
        assert score >= 80

    def test_weak_match(self):
        """Unrelated title + other industry + no date + no salary + empty desc → low score."""
        job = {
            "title": "Office Administrator",
            "industry_tag": "other",
            "date_posted": None,
            "salary_min": None,
            "salary_max": None,
            "description": "",
        }
        score = calculate_relevance(job, "cloud security engineer", TARGET_INDUSTRIES)
        assert score <= 30

    def test_partial_title_match(self):
        """Some query words match the title."""
        job = {
            "title": "Security Analyst",
            "industry_tag": "other",
            "date_posted": None,
            "salary_min": None,
            "salary_max": None,
            "description": "",
        }
        score = calculate_relevance(job, "cloud security engineer", TARGET_INDUSTRIES)
        # 'security' matches (1/3 words → 10 pts) + 'other' industry (10 pts) = 20
        assert 10 <= score <= 40

    def test_industry_boost(self):
        """Target industry adds 30 points vs 'other' which adds 10."""
        base = {
            "title": "IT Manager",
            "date_posted": None,
            "salary_min": None,
            "salary_max": None,
            "description": "",
        }
        job_target = {**base, "industry_tag": "energy"}
        job_other = {**base, "industry_tag": "other"}
        score_target = calculate_relevance(job_target, "IT Manager", TARGET_INDUSTRIES)
        score_other = calculate_relevance(job_other, "IT Manager", TARGET_INDUSTRIES)
        assert score_target - score_other == 20  # 30 - 10

    def test_recency_boost(self):
        """Recent jobs score higher than old ones."""
        base = {
            "title": "Cloud Engineer",
            "industry_tag": "other",
            "salary_min": None,
            "salary_max": None,
            "description": "",
        }
        today = {**base, "date_posted": date.today().isoformat()}
        old = {**base, "date_posted": (date.today() - timedelta(days=60)).isoformat()}
        score_today = calculate_relevance(today, "cloud engineer", TARGET_INDUSTRIES)
        score_old = calculate_relevance(old, "cloud engineer", TARGET_INDUSTRIES)
        assert score_today > score_old

    def test_max_score_capped_at_100(self):
        """Score never exceeds 100."""
        job = {
            "title": "Cloud Security Engineer",
            "industry_tag": "finance",
            "date_posted": date.today().isoformat(),
            "salary_min": 200000,
            "salary_max": 300000,
            "description": "x" * 1000,
        }
        score = calculate_relevance(job, "cloud security engineer", TARGET_INDUSTRIES)
        assert score <= 100
