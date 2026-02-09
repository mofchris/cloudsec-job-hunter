# 05-FILTERS.md — Blocklist, Industry Classification & Scoring

> **When to read**: When building the filter engine (Phase 3).

---

## Filter Pipeline

```
Normalized jobs → Deduplication → Company Blocklist → Industry Classifier → Relevance Scorer → UI
```

---

## 1. Company Blocklist

### The List (`config/blocklist.txt`)

One pattern per line, lowercase, substring match. Lines starting with `#` are comments.

```text
# FAANG / Big Tech
google
alphabet
meta
facebook
amazon
apple
microsoft
netflix

# Cloud Providers
aws
amazon web services
azure
google cloud
digitalocean
cloudflare
akamai

# Cybersecurity Vendors
crowdstrike
palo alto networks
fortinet
zscaler
sentinelone
rapid7
tenable
qualys
checkpoint
datadog
splunk
elastic

# SaaS / Major Tech
salesforce
servicenow
workday
snowflake
databricks
hashicorp
vmware
broadcom
cisco
oracle
ibm
sap
adobe
intuit
```

### Matching Logic (`filters/company_filter.py`)

```python
def load_blocklist(path: str = "config/blocklist.txt") -> list[str]:
    with open(path) as f:
        return [line.strip().lower() for line in f
                if line.strip() and not line.startswith("#")]

def is_blocked(company_name: str, blocklist: list[str]) -> bool:
    normalized = company_name.lower().strip()
    return any(pattern in normalized for pattern in blocklist)
```

**Key tests**:
- `is_blocked("CrowdStrike Holdings", bl)` → `True`
- `is_blocked("Goldman Sachs", bl)` → `False`
- `is_blocked("Amazon Web Services", bl)` → `True` (matches "amazon")

---

## 2. Industry Classification

### Config (`config/industries.json`)

```json
{
  "finance": {
    "keywords": ["bank", "banking", "capital", "asset management", "investment",
      "insurance", "hedge fund", "trading", "securities", "wealth", "financial services"],
    "known_companies": ["jpmorgan", "goldman sachs", "morgan stanley", "citigroup",
      "bank of america", "wells fargo", "barclays", "hsbc", "blackrock", "fidelity"]
  },
  "energy": {
    "keywords": ["oil", "gas", "petroleum", "energy", "pipeline", "utilities",
      "renewable", "solar", "wind", "nuclear energy", "drilling", "refinery"],
    "known_companies": ["shell", "bp", "exxonmobil", "chevron", "totalenergies",
      "conocophillips", "schlumberger", "halliburton", "duke energy", "nextera"]
  },
  "manufacturing": {
    "keywords": ["manufacturing", "industrial", "automotive", "factory", "production",
      "assembly", "machinery", "steel", "chemicals"],
    "known_companies": ["siemens", "general electric", "honeywell", "3m", "caterpillar",
      "toyota", "ford", "volkswagen", "basf", "dow"]
  },
  "aerospace_defense": {
    "keywords": ["aerospace", "defense", "military", "aviation", "satellite", "dod",
      "security clearance", "top secret", "cleared"],
    "known_companies": ["lockheed martin", "northrop grumman", "raytheon", "boeing",
      "general dynamics", "l3harris", "bae systems", "leidos"]
  },
  "healthcare_pharma": {
    "keywords": ["hospital", "healthcare", "medical", "pharmaceutical", "pharma",
      "biotech", "clinical", "patient", "drug", "diagnostics"],
    "known_companies": ["pfizer", "johnson & johnson", "merck", "abbvie", "novartis",
      "unitedhealth", "kaiser", "mayo clinic", "cvs health"]
  },
  "logistics_transport": {
    "keywords": ["logistics", "shipping", "freight", "transport", "warehouse", "cargo"],
    "known_companies": ["fedex", "ups", "maersk", "dhl", "xpo logistics"]
  },
  "government_public": {
    "keywords": ["government", "federal", "public sector", "municipality", "department of"],
    "known_companies": ["usda", "fbi", "nsa", "dhs"]
  },
  "retail_consumer": {
    "keywords": ["retail", "consumer goods", "grocery", "e-commerce", "fmcg", "cpg"],
    "known_companies": ["walmart", "target", "costco", "procter & gamble", "coca-cola",
      "nike", "unilever"]
  }
}
```

### Classification Algorithm (`filters/industry_classifier.py`)

```python
def classify_industry(company: str, description: str, industries: dict) -> tuple[str, int]:
    """Returns (industry_tag, confidence 0-100)."""
    company_lower = company.lower()
    desc_lower = description.lower()

    # Priority 1: Known company match (confidence 90)
    for industry, config in industries.items():
        for known in config.get("known_companies", []):
            if known in company_lower:
                return (industry, 90)

    # Priority 2: Description keyword count
    best_industry, best_score = "other", 0
    for industry, config in industries.items():
        matches = sum(1 for kw in config["keywords"] if kw in desc_lower)
        if matches > best_score:
            best_score = matches
            best_industry = industry

    if best_score >= 3: return (best_industry, 80)
    elif best_score >= 2: return (best_industry, 60)
    elif best_score >= 1: return (best_industry, 40)
    return ("other", 0)
```

---

## 3. Relevance Scoring (`filters/scorer.py`)

```python
def calculate_relevance(job: dict, query: str, target_industries: list[str]) -> int:
    """Score 0-100. Higher = better match for the user."""
    score = 0
    title_lower = job["title"].lower()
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
    if industry in target_industries: score += 30
    elif industry == "other": score += 10

    # Recency (0-15)
    if job.get("date_posted"):
        try:
            from datetime import date
            days = (date.today() - job["date_posted"]).days if isinstance(job["date_posted"], date) else 999
            if days <= 1: score += 15
            elif days <= 3: score += 12
            elif days <= 7: score += 8
            elif days <= 14: score += 4
            elif days <= 30: score += 1
        except: pass

    # Salary data present (0-5)
    if job.get("salary_min") or job.get("salary_max"): score += 5

    # Description quality (0-10)
    desc_len = len(job.get("description", ""))
    if desc_len > 500: score += 10
    elif desc_len > 200: score += 5
    elif desc_len > 50: score += 2

    return min(score, 100)
```

### Score Display

| Score | Color  | Meaning              |
|-------|--------|----------------------|
| 80+   | Green  | Strong match — apply |
| 60-79 | Yellow | Good — worth a look  |
| 40-59 | Orange | Partial match        |
| 0-39  | Gray   | Weak — probably skip |

---

## Tuning Guide

**Too few results?** → Check blocklist for false positives, broaden search query, lower min score threshold.

**Irrelevant results?** → Add companies to blocklist, narrow target industries, use more specific search terms.

**Wrong industry tags?** → Add the company to `known_companies` in the right industry, add more keywords.

The UI should include a "show blocked" toggle so users can audit what's being filtered out.
