import hashlib
import re
from datetime import date, datetime, timedelta
from html import unescape
from typing import Optional


# --- Text Cleaning ---

def clean_text(text: str) -> str:
    """Strip HTML tags, decode entities, collapse whitespace."""
    if not text:
        return ""
    text = unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# --- Company Normalization ---

COMPANY_SUFFIXES = [
    ", inc.", ", inc", " inc.", " inc", ", llc", " llc",
    ", ltd.", ", ltd", " ltd.", " ltd", ", corp.", ", corp",
    " corp.", " corporation", " holdings", " group",
    " & co.", " & co", " plc", " ag", " se", " n.v.", " s.a.",
]

SPECIAL_CASES = {
    "jpmorgan chase": "JPMorgan Chase", "jpmorgan": "JPMorgan",
    "hsbc": "HSBC", "bmw": "BMW", "bp": "BP", "ubs": "UBS",
    "dhl": "DHL", "ibm": "IBM", "exxonmobil": "ExxonMobil",
}


def normalize_company(name: str) -> str:
    """Strip legal suffixes, fix casing, handle known brands."""
    if not name:
        return "Unknown"
    name = clean_text(name)
    name_lower = name.lower()
    for suffix in COMPANY_SUFFIXES:
        if name_lower.endswith(suffix):
            name = name[: len(name) - len(suffix)]
            name_lower = name.lower()
    if name.isupper() or name.islower():
        name = name.title()
    if name.lower().strip() in SPECIAL_CASES:
        name = SPECIAL_CASES[name.lower().strip()]
    return name.strip()


# --- Date Parsing ---

DATE_FORMATS = [
    "%Y-%m-%dT%H:%M:%S%z",
    "%Y-%m-%dT%H:%M:%SZ",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d",
    "%a, %d %b %Y %H:%M:%S %Z",
    "%a, %d %b %Y %H:%M:%S %z",
    "%m/%d/%Y",
    "%B %d, %Y",
]


def parse_date(date_str: str) -> Optional[date]:
    """Parse various date formats into a date object."""
    if not date_str:
        return None
    date_str = date_str.strip()

    # Relative dates
    lower = date_str.lower()
    if lower == "today":
        return date.today()
    if lower == "yesterday":
        return date.today() - timedelta(days=1)
    match = re.match(r"(\d+)\s*(day|week|month)s?\s*ago", lower)
    if match:
        n, unit = int(match.group(1)), match.group(2)
        delta = {"day": n, "week": n * 7, "month": n * 30}[unit]
        return date.today() - timedelta(days=delta)

    # Absolute dates
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    return None


# --- Salary Parsing ---

def parse_salary(
    salary_min: Optional[int] = None,
    salary_max: Optional[int] = None,
    salary_raw: Optional[str] = None,
) -> tuple[Optional[int], Optional[int]]:
    """Normalize salary to annual integers. Converts hourly (*2080) and monthly (*12)."""
    if salary_min and salary_max:
        return int(salary_min), int(salary_max)

    if not salary_raw:
        return (int(salary_min) if salary_min else None, int(salary_max) if salary_max else None)

    # Parse salary string
    raw = salary_raw.lower().replace(",", "").replace("$", "").replace("€", "").replace("£", "")
    numbers = re.findall(r"[\d.]+", raw)
    if not numbers:
        return (int(salary_min) if salary_min else None, int(salary_max) if salary_max else None)

    values = [float(n) for n in numbers]

    # Detect period
    multiplier = 1
    if "/hr" in raw or "per hour" in raw or "hourly" in raw:
        multiplier = 2080
    elif "/mo" in raw or "per month" in raw or "monthly" in raw:
        multiplier = 12
    elif any(v < 1000 for v in values):
        # Small numbers are likely hourly
        multiplier = 2080

    # Handle k notation (e.g. "150k")
    if "k" in raw:
        values = [v * 1000 if v < 1000 else v for v in values]

    results = [int(v * multiplier) for v in values]
    if len(results) >= 2:
        return results[0], results[1]
    if len(results) == 1:
        return results[0], results[0]
    return None, None


# --- Location Normalization ---

US_STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR",
    "california": "CA", "colorado": "CO", "connecticut": "CT", "delaware": "DE",
    "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD",
    "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS",
    "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
    "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK",
    "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC",
    "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT",
    "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY",
}

REMOTE_PATTERNS = [
    "remote", "work from home", "wfh", "anywhere", "distributed", "telecommute",
]


def normalize_location(location: str) -> str:
    """Standardize remote variants, abbreviate US states, strip 'United States'."""
    if not location:
        return "Unknown"
    location = clean_text(location)
    lower = location.lower()

    # Check for remote
    for pattern in REMOTE_PATTERNS:
        if pattern in lower:
            # Extract country/region qualifier if present
            parens = re.search(r"\(([^)]+)\)", location)
            dash = re.search(r"-\s*(.+)", location)
            qualifier = parens.group(1) if parens else (dash.group(1).strip() if dash else "")
            if qualifier:
                return f"Remote - {qualifier}"
            return "Remote"

    # Strip "United States" / "USA"
    location = re.sub(r",?\s*(United States|USA|US)$", "", location, flags=re.IGNORECASE).strip()
    location = location.rstrip(",").strip()

    # Abbreviate US state names
    parts = [p.strip() for p in location.split(",")]
    if len(parts) >= 2:
        last = parts[-1].strip().lower()
        if last in US_STATES:
            parts[-1] = US_STATES[last]
        location = ", ".join(parts)

    return location if location else "Unknown"


# --- Job Type & Experience Level Inference ---

def infer_job_type(title: str, description: str) -> Optional[str]:
    """Infer job type from title and description keywords."""
    text = f"{title} {description}".lower()
    if "remote" in text:
        return "remote"
    if "hybrid" in text:
        return "hybrid"
    if "on-site" in text or "onsite" in text or "in-office" in text:
        return "onsite"
    if "contract" in text or "contractor" in text:
        return "contract"
    if "part-time" in text or "part time" in text:
        return "part-time"
    if "full-time" in text or "full time" in text:
        return "full-time"
    return None


def infer_experience_level(title: str) -> Optional[str]:
    """Infer experience level from job title only."""
    t = title.lower()
    if any(kw in t for kw in ["principal", "staff", "distinguished"]):
        return "principal"
    if any(kw in t for kw in ["lead", "head of", "director"]):
        return "lead"
    if any(kw in t for kw in ["senior", "sr.", "sr "]):
        return "senior"
    if any(kw in t for kw in ["junior", "jr.", "jr ", "entry", "associate"]):
        return "junior"
    return "mid"


# --- Job ID Generation ---

def generate_job_id(title: str, company: str, location: str) -> str:
    """Generate a deterministic ID from normalized title+company+location."""
    def norm(t: str) -> str:
        t = t.lower().strip()
        t = re.sub(r"[^a-z0-9\s]", "", t)
        t = re.sub(r"\s+", " ", t)
        t = t.replace("sr ", "senior ").replace("jr ", "junior ")
        return t

    combined = f"{norm(title)}|{norm(company)}|{norm(location)}"
    return hashlib.sha256(combined.encode()).hexdigest()[:16]


# --- Full Normalization ---

def normalize_job(raw: dict, source: str) -> dict:
    """Transform a raw scraper dict into the standard job schema."""
    title = clean_text(raw.get("title", ""))
    company = normalize_company(raw.get("company", ""))
    location = normalize_location(raw.get("location", ""))
    description = clean_text(raw.get("description", ""))
    salary_min, salary_max = parse_salary(
        raw.get("salary_min"), raw.get("salary_max"), raw.get("salary_raw"),
    )

    return {
        "id": generate_job_id(title, company, location),
        "title": title,
        "company": company,
        "location": location,
        "description": description,
        "url": raw.get("url", ""),
        "source": source,
        "date_posted": parse_date(raw.get("date_posted", "")),
        "salary_min": salary_min,
        "salary_max": salary_max,
        "job_type": infer_job_type(title, description),
        "experience_level": infer_experience_level(title),
        "industry_tag": None,
        "relevance_score": 0,
    }


# --- Deduplication ---

def deduplicate(jobs: list[dict]) -> list[dict]:
    """Remove duplicate jobs, keeping the version with the longest description."""
    seen: dict[str, dict] = {}
    for job in jobs:
        jid = job["id"]
        if jid not in seen or len(job.get("description", "")) > len(
            seen[jid].get("description", "")
        ):
            seen[jid] = job
    return list(seen.values())
