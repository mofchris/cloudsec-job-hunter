# 06-TESTING.md — Testing Strategy & Phase Gate Tests

> **When to read**: After completing each phase. All smoke tests must pass before starting the next phase.

---

## Setup

```bash
pip install pytest pytest-cov freezegun
```

## Test Structure

```
tests/
├── conftest.py                     # Shared fixtures
├── unit/
│   ├── test_normalizer.py          # clean_text, normalize_company, parse_date, parse_salary
│   ├── test_company_filter.py      # Blocklist matching
│   ├── test_industry_classifier.py # Industry tagging
│   ├── test_scorer.py              # Relevance scoring
│   └── test_dedup.py               # Deduplication
├── integration/
│   ├── test_scrapers.py            # Each scraper returns valid structure
│   ├── test_pipeline.py            # Raw → normalize → filter → score → store
│   └── test_database.py            # CRUD, upsert logic
├── api/
│   ├── test_search.py              # POST /api/search
│   ├── test_results.py             # GET /api/results with filters
│   └── test_save.py                # Save, apply, notes endpoints
└── fixtures/
    ├── mock_adzuna_response.json   # Saved real response for offline testing
    ├── mock_remoteok_response.json
    └── mock_indeed_rss.xml
```

---

## Shared Fixtures (`conftest.py`)

```python
import pytest, sqlite3

@pytest.fixture
def temp_db(tmp_path):
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    conn.row_factory = sqlite3.Row
    from database.db import init_database
    init_database(conn)
    yield conn
    conn.close()

@pytest.fixture
def blocklist():
    return ["google", "meta", "amazon", "microsoft", "crowdstrike",
            "palo alto networks", "salesforce", "aws", "datadog"]

@pytest.fixture
def sample_raw_jobs():
    return [
        {"title": "Cloud  Security   Engineer", "company": "SHELL",
         "location": "Remote (US)", "description": "<p>cloud security role</p>",
         "url": "https://test.com/1", "date_posted": "2026-02-07", "salary_min": 130000, "salary_max": 170000},
        {"title": "Sr. Cloud Security Architect", "company": "Goldman Sachs, Inc.",
         "location": "New York, New York", "description": "Banking cybersecurity team",
         "url": "https://test.com/2", "date_posted": "2026-02-06", "salary_min": 160000, "salary_max": 200000},
        {"title": "Cloud Security Engineer", "company": "CrowdStrike Holdings, Inc.",
         "location": "Austin, Texas", "description": "Cybersecurity vendor role",
         "url": "https://test.com/3", "date_posted": "2026-02-06", "salary_min": 140000, "salary_max": 175000},
    ]
```

---

## Phase 1 Gate Tests

**All must pass before starting Phase 2.**

### Unit: Normalizer

```python
def test_clean_text_strips_html():
    from filters.normalizer import clean_text
    assert clean_text("<p>Hello <b>world</b></p>") == "Hello world"

def test_clean_text_collapses_whitespace():
    from filters.normalizer import clean_text
    assert clean_text("Cloud  Security   Engineer") == "Cloud Security Engineer"

def test_normalize_job_produces_id():
    from filters.normalizer import normalize_job
    result = normalize_job({"title": "Test", "company": "Co", "url": "https://x.com"}, "test")
    assert result["id"] is not None
    assert len(result["id"]) == 16
```

### Integration: Scraper returns valid data

```python
def test_remoteok_returns_list():
    from scrapers.remoteok import RemoteOKScraper
    results = RemoteOKScraper().search("engineer", "")
    assert isinstance(results, list)

def test_remoteok_results_have_required_fields():
    from scrapers.remoteok import RemoteOKScraper
    results = RemoteOKScraper().search("engineer", "")
    for job in results[:3]:
        assert "title" in job and job["title"]
        assert "company" in job
        assert "url" in job and job["url"]
```

### Integration: Database CRUD

```python
def test_insert_and_retrieve(temp_db):
    from database.db import upsert_job
    job = {"id": "test123", "title": "Cloud Security Engineer", "company": "Shell",
           "url": "https://x.com", "source": "test", "location": "Houston, TX",
           "description": "test", "date_posted": "2026-02-07",
           "salary_min": 150000, "salary_max": 180000,
           "job_type": None, "experience_level": None,
           "industry_tag": None, "relevance_score": 0}
    upsert_job(temp_db, job)
    row = temp_db.execute("SELECT * FROM jobs WHERE id = 'test123'").fetchone()
    assert row is not None
    assert row["company"] == "Shell"
```

### Manual Smoke Test

```
1. python app.py
2. Open http://localhost:5000
3. Search "security"

PASS: Page loads, results appear with title + company + link, no crashes.
FAIL: Stack trace, hang > 30s, empty titles, or broken links.
```

---

## Phase 2 Gate Tests

### Scraper manager survives failures

```python
def test_manager_handles_failure():
    from scrapers.manager import run_all_scrapers

    class FailScraper:
        name = "failing"
        is_enabled = True
        def search(self, q, l, **kw): raise ConnectionError("fail")

    class OKScraper:
        name = "working"
        is_enabled = True
        def search(self, q, l, **kw): return [{"title": "T", "company": "C", "url": "u"}]

    results, status = run_all_scrapers("test", "", [FailScraper(), OKScraper()])
    assert len(results) >= 1
    assert any(s["status"] == "error" for s in status)
    assert any(s["status"] == "ok" for s in status)
```

### Deduplication

```python
def test_dedup_keeps_best():
    from filters.normalizer import deduplicate, normalize_job
    j1 = normalize_job({"title": "Cloud Security", "company": "Shell", "location": "TX",
        "description": "Short", "url": "u1"}, "adzuna")
    j2 = normalize_job({"title": "Cloud Security", "company": "Shell", "location": "TX",
        "description": "Much longer description with more detail", "url": "u2"}, "jooble")
    result = deduplicate([j1, j2])
    assert len(result) == 1
    assert "longer" in result[0]["description"]
```

### Manual Smoke Test

```
Search "cloud security engineer". PASS if:
- Multiple source badges visible (Adzuna, Jooble, RemoteOK)
- No exact duplicate rows (same title + company)
- Completes in < 15 seconds
```

---

## Phase 3 Gate Tests

### Blocklist

```python
def test_blocks_tech(blocklist):
    from filters.company_filter import is_blocked
    assert is_blocked("Google LLC", blocklist) is True
    assert is_blocked("CrowdStrike Holdings", blocklist) is True

def test_allows_non_tech(blocklist):
    from filters.company_filter import is_blocked
    assert is_blocked("Goldman Sachs", blocklist) is False
    assert is_blocked("Shell", blocklist) is False
    assert is_blocked("Pfizer", blocklist) is False
```

### Industry classification

```python
def test_classify_known_company():
    from filters.industry_classifier import classify_industry
    ind, conf = classify_industry("Goldman Sachs", "security role", load_industries())
    assert ind == "finance" and conf >= 80

def test_classify_by_keywords():
    from filters.industry_classifier import classify_industry
    ind, conf = classify_industry("Acme Corp", "oil gas pipeline drilling upstream", load_industries())
    assert ind == "energy" and conf >= 60
```

### Scoring

```python
def test_strong_match_scores_high():
    from filters.scorer import calculate_relevance
    job = {"title": "Cloud Security Engineer", "industry_tag": "finance",
           "date_posted": date.today(), "salary_min": 150000, "salary_max": 180000,
           "description": "x" * 600}
    assert calculate_relevance(job, "cloud security engineer", ["finance"]) >= 80

def test_weak_match_scores_low():
    from filters.scorer import calculate_relevance
    job = {"title": "Office Admin", "industry_tag": "other",
           "date_posted": None, "salary_min": None, "salary_max": None, "description": ""}
    assert calculate_relevance(job, "cloud security engineer", ["finance"]) <= 30
```

### Manual Smoke Test

```
Search "cloud security engineer". PASS if:
- No CrowdStrike / Google / AWS in results
- Every job shows industry tag + score badge
- Top results are relevant (cloud sec at non-tech companies)
- Filter sidebar works (industry checkboxes change results)
```

---

## Phase 4 & 5 Gate Tests

See `02-BUILD.md` for the manual smoke test checklists. Key automated tests:

```python
# Save/unsave
def test_toggle_save(temp_db):
    from database.db import upsert_job, toggle_saved
    upsert_job(temp_db, make_job(id="j1"))
    toggle_saved(temp_db, "j1")
    assert temp_db.execute("SELECT is_saved FROM jobs WHERE id='j1'").fetchone()[0] == 1
    toggle_saved(temp_db, "j1")
    assert temp_db.execute("SELECT is_saved FROM jobs WHERE id='j1'").fetchone()[0] == 0
```

---

## Running Tests

```bash
pytest -v                           # All tests
pytest tests/unit/ -v               # Unit only (fast, no network)
pytest tests/integration/ -v        # Integration (hits APIs)
pytest --cov=. --cov-report=html    # Coverage report → htmlcov/index.html
pytest -k "blocklist" -v            # Pattern match
```

## Mocking External APIs

Save a real response once, then mock in tests:

```python
from unittest.mock import patch, MagicMock

def test_adzuna_parses_response(mock_adzuna_response):
    mock_resp = MagicMock()
    mock_resp.json.return_value = mock_adzuna_response
    mock_resp.raise_for_status = lambda: None
    with patch("httpx.get", return_value=mock_resp):
        from scrapers.adzuna import AdzunaScraper
        results = AdzunaScraper().search("security", "us")
        assert len(results) > 0
```

## Debugging

```bash
# Test one scraper
python -c "from scrapers.remoteok import RemoteOKScraper; print(RemoteOKScraper().search('security','')[:2])"

# Inspect database
sqlite3 data/jobs.db "SELECT title, company, industry_tag, relevance_score FROM jobs ORDER BY relevance_score DESC LIMIT 10"

# Check filter behavior
python -c "
from filters.company_filter import is_blocked, load_blocklist
bl = load_blocklist()
for c in ['Goldman Sachs','AWS','Shell','CrowdStrike','JPMorgan']:
    print(f'  {c}: {\"BLOCKED\" if is_blocked(c,bl) else \"ALLOWED\"}')
"
```
