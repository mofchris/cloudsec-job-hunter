"""Industry classification — tags jobs by target industry using keywords and known companies."""

import json


def load_industries(path: str = "config/industries.json") -> dict:
    """Read industry config from JSON file."""
    with open(path) as f:
        return json.load(f)


def classify_industry(company: str, description: str, industries: dict) -> tuple[str, int]:
    """Classify a job into an industry.

    Returns (industry_tag, confidence 0-100).

    Priority 1: Known company substring match (confidence 90).
    Priority 2: Description keyword count (3+ = 80, 2 = 60, 1 = 40).
    Default: ("other", 0).
    """
    company_lower = company.lower() if company else ""
    desc_lower = description.lower() if description else ""

    # Priority 1: Known company match
    for industry, config in industries.items():
        for known in config.get("known_companies", []):
            if known in company_lower:
                return (industry, 90)

    # Priority 2: Description keyword count
    best_industry = "other"
    best_score = 0
    for industry, config in industries.items():
        matches = sum(1 for kw in config["keywords"] if kw in desc_lower)
        if matches > best_score:
            best_score = matches
            best_industry = industry

    if best_score >= 3:
        return (best_industry, 80)
    elif best_score >= 2:
        return (best_industry, 60)
    elif best_score >= 1:
        return (best_industry, 40)
    return ("other", 0)
