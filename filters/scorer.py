"""Relevance scoring — scores jobs 0-100 based on title match, industry, recency, and data quality."""

from datetime import date, datetime


def calculate_relevance(job: dict, query: str, target_industries: list[str]) -> int:
    """Score a job 0-100. Higher = better match for the user.

    Components:
        Title match:         0-40 points
        Industry match:      0-30 points
        Recency:             0-15 points
        Salary data present: 0-5 points
        Description quality: 0-10 points
    """
    score = 0
    title_lower = (job.get("title") or "").lower()
    query_lower = query.lower()
    query_words = query_lower.split()

    # Title match (0-40)
    if query_lower in title_lower:
        score += 40
    else:
        matched = sum(1 for w in query_words if w in title_lower)
        score += int((matched / len(query_words)) * 30) if query_words else 0

    # Industry match (0-30)
    industry = job.get("industry_tag", "other")
    if industry in target_industries:
        score += 30
    elif industry == "other":
        score += 10

    # Recency (0-15)
    if job.get("date_posted"):
        try:
            posted = job["date_posted"]
            if isinstance(posted, str):
                posted = datetime.strptime(posted, "%Y-%m-%d").date()
            elif isinstance(posted, datetime):
                posted = posted.date()
            days = (date.today() - posted).days
            if days <= 1:
                score += 15
            elif days <= 3:
                score += 12
            elif days <= 7:
                score += 8
            elif days <= 14:
                score += 4
            elif days <= 30:
                score += 1
        except (ValueError, TypeError):
            pass

    # Salary data present (0-5)
    if job.get("salary_min") or job.get("salary_max"):
        score += 5

    # Description quality (0-10)
    desc_len = len(job.get("description") or "")
    if desc_len > 500:
        score += 10
    elif desc_len > 200:
        score += 5
    elif desc_len > 50:
        score += 2

    return min(score, 100)
