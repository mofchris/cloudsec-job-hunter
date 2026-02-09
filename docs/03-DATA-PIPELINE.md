# 03-DATA-PIPELINE.md — Data Collection, Cleanup & Normalization

> **When to read**: When building scrapers or the normalizer. Explains how raw data becomes clean data.

---

## Pipeline

```
Raw API response → clean_text → normalize_company → parse_date → parse_salary → normalize_location → infer_job_type → infer_experience_level → generate_job_id → JobListing dict
```

Every function below is in `filters/normalizer.py`.

---

## Raw Data Formats (What Comes In)

Each source returns different field names, formats, and quality levels. See `04-SCRAPERS.md` for full API response examples. Key problems to solve:

| Problem                          | Source(s) Affected | Solution                    |
|----------------------------------|--------------------|-----------------------------|
| HTML tags in descriptions         | RemoteOK, Indeed  | `clean_text()` strips tags  |
| ALL CAPS company names            | RemoteOK          | `normalize_company()` fixes casing |
| Legal suffixes ("Inc.", "AG")     | Adzuna, Indeed    | `normalize_company()` strips them |
| Different date formats            | All               | `parse_date()` handles 6+ formats |
| Salary as string ("$150k/yr")     | Jooble            | `parse_salary()` parses to int |
| Hourly rates mixed with annual    | Various           | `parse_salary()` converts hourly × 2080 |
| Full state names ("Georgia")      | Google Jobs       | `normalize_location()` abbreviates |
| "Remote" expressed 5 different ways| All              | `normalize_location()` standardizes |
| Extra whitespace                  | RemoteOK          | `clean_text()` collapses spaces |

---

## Normalization Functions

### clean_text(text) → str

Strips HTML, decodes entities, collapses whitespace.

```python
import re
from html import unescape

def clean_text(text: str) -> str:
    if not text:
        return ""
    text = unescape(text)                    # &amp; → &
    text = re.sub(r'<[^>]+>', ' ', text)     # <b>bold</b> → bold
    text = re.sub(r'\s+', ' ', text)         # multiple spaces → one
    return text.strip()
```

| Input                                    | Output                    |
|------------------------------------------|---------------------------|
| `"<p>Hello <b>world</b></p>"`          | `"Hello world"`           |
| `"AT&amp;T &lt;Corp&gt;"`              | `"AT&T Corp"`             |
| `"Cloud  Security   Engineer  "`        | `"Cloud Security Engineer"`|
| `""` or `None`                           | `""`                      |

---

### normalize_company(name) → str

Strips legal suffixes, fixes casing, handles known brands.

```python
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
    if not name:
        return "Unknown"
    name = clean_text(name)
    name_lower = name.lower()
    for suffix in COMPANY_SUFFIXES:
        if name_lower.endswith(suffix):
            name = name[:len(name) - len(suffix)]
            name_lower = name.lower()
    if name.isupper() or name.islower():
        name = name.title()
    if name.lower().strip() in SPECIAL_CASES:
        name = SPECIAL_CASES[name.lower().strip()]
    return name.strip()
```

| Input                         | Output              |
|-------------------------------|----------------------|
| `"JPMorgan Chase & Co."`    | `"JPMorgan Chase"`   |
| `"SHELL"`                    | `"Shell"`            |
| `"Goldman Sachs, Inc."`     | `"Goldman Sachs"`    |
| `"siemens AG"`              | `"Siemens"`          |
| `"bp"`                       | `"BP"`               |
| `""`                         | `"Unknown"`          |

---

### parse_date(date_str) → date | None

Handles ISO 8601, RFC 2822, slash formats, relative strings ("3 days ago").

```python
from datetime import date, datetime, timedelta
import re

FORMATS = [
    "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d", "%a, %d %b %Y %H:%M:%S %Z", "%m/%d/%Y", "%B %d, %Y",
]

def parse_date(date_str: str) -> date | None:
    if not date_str:
        return None
    date_str = date_str.strip()
    # Relative dates
    lower = date_str.lower()
    if lower == "today": return date.today()
    if lower == "yesterday": return date.today() - timedelta(days=1)
    match = re.match(r'(\d+)\s*(day|week|month)s?\s*ago', lower)
    if match:
        n, unit = int(match.group(1)), match.group(2)
        delta = {"day": n, "week": n*7, "month": n*30}[unit]
        return date.today() - timedelta(days=delta)
    # Absolute dates
    for fmt in FORMATS:
        try: return datetime.strptime(date_str, fmt).date()
        except ValueError: continue
    return None
```

| Input                               | Output          |
|--------------------------------------|-----------------|
| `"2026-02-07T10:30:00Z"`           | `2026-02-07`    |
| `"Thu, 06 Feb 2026 00:00:00 GMT"`  | `2026-02-06`    |
| `"3 days ago"` (if today is Feb 9) | `2026-02-06`    |
| `"not a date"`                      | `None`          |

---

### parse_salary(salary_min, salary_max, salary_raw) → tuple[int|None, int|None]

Normalizes to annual integers. Converts hourly (×2080) and monthly (×12).

| Input                                    | Output              |
|------------------------------------------|----------------------|
| `min=140000, max=180000`                | `(140000, 180000)`  |
| `raw="$150,000 - $190,000/year"`        | `(150000, 190000)`  |
| `raw="$75/hr"`                           | `(156000, 156000)`  |
| `raw="€12,000/month"`                   | `(144000, 144000)`  |
| `min=None, max=None, raw=None`          | `(None, None)`      |

---

### normalize_location(location) → str

Standardizes "Remote" variants, abbreviates US state names, strips "United States".

| Input                                    | Output            |
|------------------------------------------|-------------------|
| `"New York, New York, United States"`   | `"New York, NY"`  |
| `"Remote (US)"`                          | `"Remote - US"`   |
| `"Work from home - anywhere"`           | `"Remote"`        |
| `"Atlanta, Georgia"`                     | `"Atlanta, GA"`   |
| `""`                                     | `"Unknown"`       |

---

### infer_job_type(title, description) → str | None

Scans for keywords: "remote", "hybrid", "on-site", "contract", "full-time", "part-time".

### infer_experience_level(title) → str | None

Title-only scan (avoids false positives from description text like "reports to Senior Director"):
- principal/staff/distinguished → `"principal"`
- lead/head of/director → `"lead"`
- senior/sr. → `"senior"`
- junior/jr./entry/associate → `"junior"`
- No indicator → `"mid"`

---

## Full Normalization Function

```python
def normalize_job(raw: dict, source: str) -> dict:
    title = clean_text(raw.get("title", ""))
    company = normalize_company(raw.get("company", ""))
    location = normalize_location(raw.get("location", ""))
    description = clean_text(raw.get("description", ""))
    salary_min, salary_max = parse_salary(
        raw.get("salary_min"), raw.get("salary_max"), raw.get("salary_raw"))
    return {
        "id": generate_job_id(title, company, location),
        "title": title, "company": company, "location": location,
        "description": description, "url": raw.get("url", ""),
        "source": source, "date_posted": parse_date(raw.get("date_posted", "")),
        "salary_min": salary_min, "salary_max": salary_max,
        "job_type": infer_job_type(title, description),
        "experience_level": infer_experience_level(title),
        "industry_tag": None, "relevance_score": 0,  # Set by filter engine later
    }
```

---

## Deduplication

```python
def generate_job_id(title: str, company: str, location: str) -> str:
    def norm(t):
        t = t.lower().strip()
        t = re.sub(r'[^a-z0-9\s]', '', t)
        t = re.sub(r'\s+', ' ', t)
        t = t.replace("sr ", "senior ").replace("jr ", "junior ")
        return t
    combined = f"{norm(title)}|{norm(company)}|{norm(location)}"
    return hashlib.sha256(combined.encode()).hexdigest()[:16]

def deduplicate(jobs: list[dict]) -> list[dict]:
    seen = {}
    for job in jobs:
        jid = job["id"]
        if jid not in seen or len(job.get("description","")) > len(seen[jid].get("description","")):
            seen[jid] = job  # Keep version with longest description
    return list(seen.values())
```

---

## Storage (Upsert)

When the same job is found again on a later scrape:
- `last_seen` timestamp is updated
- Description is replaced if the new version is longer
- Salary fields are filled if previously NULL
- User data (`is_saved`, `is_applied`, `notes`) is never overwritten

See `database/db.py` `upsert_job()` implementation.
