# 02-BUILD.md — Step-by-Step Build & Development Guide

> **When to read**: When implementing any feature. Follow phase by phase, step by step.
> **Rule**: Every step has a verify command. Run it. If it fails, fix before continuing.

---

## Prerequisites

- Python 3.10+ installed
- A terminal
- A text editor
- (Optional) Free API keys from Adzuna and Jooble

---

## Phase 1: Walking Skeleton (1-2 days)

**Goal**: Search box → one scraper → results in browser.

### Step 1.1: Create Project Structure

```bash
mkdir cloudsec-job-hunter && cd cloudsec-job-hunter
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

mkdir -p scrapers filters database config static templates tests/{unit,integration,api,fixtures} data
touch scrapers/__init__.py filters/__init__.py database/__init__.py

cat > requirements.txt << 'EOF'
flask==3.1.*
httpx==0.28.*
beautifulsoup4==4.12.*
python-dotenv==1.0.*
apscheduler==3.10.*
EOF

pip install -r requirements.txt

cat > .env.example << 'EOF'
ADZUNA_APP_ID=
ADZUNA_APP_KEY=
JOOBLE_API_KEY=
PORT=5000
ENABLED_SCRAPERS=remoteok
DB_PATH=./data/jobs.db
EOF

cp .env.example .env
git init && git add -A && git commit -m "Step 1.1: Project structure"
```

**Verify**: `python -c "import flask, httpx; print('OK')"` → prints `OK`

### Step 1.2: Base Scraper Interface

Create `scrapers/base.py` — the abstract class every scraper implements.

```python
from abc import ABC, abstractmethod
from typing import List

class BaseScraper(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    def search(self, query: str, location: str, **kwargs) -> List[dict]:
        pass

    @property
    def requires_api_key(self) -> bool:
        return False

    @property
    def is_enabled(self) -> bool:
        return True
```

**Verify**: `python -c "from scrapers.base import BaseScraper; print('OK')"`

```bash
git add -A && git commit -m "Step 1.2: Base scraper interface"
```

### Step 1.3: RemoteOK Scraper

Create `scrapers/remoteok.py` — first scraper, no API key needed.

See `04-SCRAPERS.md` for the full implementation. The scraper:
- Hits `https://remoteok.com/api` with a User-Agent header
- Filters results client-side by keyword matching against title and tags
- Returns a list of dicts with: title, company, location, description, url, date_posted, salary_min, salary_max

**Verify** (hits real API):
```bash
python -c "
from scrapers.remoteok import RemoteOKScraper
s = RemoteOKScraper()
results = s.search('security', '')
print(f'Found {len(results)} jobs')
if results: print(f'First: {results[0][\"title\"]} @ {results[0][\"company\"]}')
"
```

Should print a count and a real job. If 0 results for "security", try "engineer".

```bash
git add -A && git commit -m "Step 1.3: RemoteOK scraper"
```

### Step 1.4: Database Layer

Create `database/db.py` — SQLite connection, schema init, CRUD operations.

Must include: `get_connection()`, `init_database()`, `upsert_job()`, `get_all_jobs()`, `get_saved_jobs()`, `toggle_saved()`.

Schema matches `01-OVERVIEW.md` § Database Schema.

**Verify**:
```bash
python -c "
from database.db import get_connection, init_database
conn = get_connection('./data/test.db')
init_database(conn)
tables = conn.execute(\"SELECT name FROM sqlite_master WHERE type='table'\").fetchall()
print(f'Tables: {[t[0] for t in tables]}')
conn.close()
import os; os.remove('./data/test.db')
"
```

Should print `Tables: ['jobs', ...]`

```bash
git add -A && git commit -m "Step 1.4: Database layer"
```

### Step 1.5: Basic Normalizer

Create `filters/normalizer.py` — text cleaning, job ID generation, basic field mapping.

Must include: `clean_text()` (strip HTML, collapse whitespace, decode entities), `generate_job_id()` (SHA256 hash of normalized title+company+location), `normalize_job()` (transform raw scraper dict into standard schema).

Full implementation in `03-DATA-PIPELINE.md` § Stage 2.

**Verify**:
```bash
python -c "
from filters.normalizer import normalize_job
result = normalize_job({
    'title': '<b>Cloud  Security</b>', 'company': 'SHELL',
    'location': 'Remote', 'description': '&lt;p&gt;Test&lt;/p&gt;',
    'url': 'https://test.com',
}, source='test')
print(f'Title: {result[\"title\"]}')  # Should be 'Cloud Security'
print(f'ID: {result[\"id\"]}')        # Should be a hex string
"
```

```bash
git add -A && git commit -m "Step 1.5: Basic normalizer"
```

### Step 1.6: Flask App

Create `app.py` — entry point with routes: `GET /` (serve UI), `POST /api/search` (scrape + normalize + store + return), `GET /api/results`, `POST /api/job/<id>/save`, `GET /api/saved`.

**Verify**: `python -c "from app import app; print('Flask app created OK')"`

```bash
git add -A && git commit -m "Step 1.6: Flask app"
```

### Step 1.7: Frontend

Create three files:
- `templates/index.html` — Search form, results container, minimal layout
- `static/style.css` — Clean card-based design, responsive
- `static/app.js` — `doSearch()` fetches `/api/search`, renders job cards with `renderJob()`

**Verify**: `python app.py` → open http://localhost:5000 → type "security" → click Search.

```bash
git add -A && git commit -m "Step 1.7: Frontend UI"
```

### Phase 1 Gate: Smoke Test

Run all checks from `06-TESTING.md` § Phase 1. Must pass:
- Page loads without errors
- Search returns results (even if 0, no crash)
- Results show title + company + clickable link
- Save button works

```bash
git add -A && git commit -m "Phase 1 complete"
```

---

## Phase 2: Multiple Sources (2-3 days)

**Goal**: 4+ scrapers running in parallel, deduplicated results.

### Steps

1. **Sign up for API keys**: Adzuna (https://developer.adzuna.com), Jooble (https://jooble.org/api/about). Add to `.env`.
2. **Build Adzuna scraper** (`scrapers/adzuna.py`). See `04-SCRAPERS.md`. Test in isolation.
3. **Build Jooble scraper** (`scrapers/jooble.py`). See `04-SCRAPERS.md`. Test in isolation.
4. **Build Indeed RSS scraper** (`scrapers/indeed_rss.py`). See `04-SCRAPERS.md`. Test in isolation.
5. **Build scraper manager** (`scrapers/manager.py`). Uses `ThreadPoolExecutor` to run all scrapers in parallel. Each scraper gets 30s timeout. Failures are logged, not thrown.
6. **Add deduplication** to `filters/normalizer.py` — `deduplicate()` function. Keeps the version with longer description when duplicates found.
7. **Update `app.py`** — replace single scraper with scraper manager, add source badges to response.
8. **Update frontend** — show source badges per result, add scraper status panel.

### Phase 2 Gate: Smoke Test

- Results show multiple source badges (Adzuna, Jooble, RemoteOK, etc.)
- No exact duplicates visible (same title + company)
- Search completes in under 15 seconds
- If one scraper fails, others still return results

---

## Phase 3: Filter Engine (2-3 days)

**Goal**: Blocklist tech companies, tag industries, score relevance.

### Steps

1. **Create `config/blocklist.txt`** — full list in `05-FILTERS.md`.
2. **Build `filters/company_filter.py`** — `is_blocked()`, `load_blocklist()`. Substring matching, case-insensitive.
3. **Create `config/industries.json`** — full JSON in `05-FILTERS.md`. Keywords + known companies per industry.
4. **Build `filters/industry_classifier.py`** — `classify_industry()`. Check known companies first (high confidence), then keyword count in description.
5. **Build `filters/scorer.py`** — `calculate_relevance()`. Title match (0-40) + industry (0-30) + recency (0-15) + salary data (0-5) + description quality (0-10).
6. **Wire into `app.py`** — after normalize+dedup, run each job through filter → classify → score.
7. **Update frontend** — score badges (green/yellow/orange/gray), industry tags, filter sidebar (industry checkboxes, min score slider, experience level dropdown, job type filter, salary range), "show blocked" toggle.

### Phase 3 Gate: Smoke Test

- No CrowdStrike, Google, AWS, Palo Alto Networks in results
- Every job shows an industry tag
- Top results are actually relevant cloud security jobs at non-tech companies
- Filters work (checking/unchecking industries changes results)

---

## Phase 4: Job Tracking (2-3 days)

**Goal**: Save, track applications, add notes, export.

### Steps

1. **Save button** — already wired in Phase 1, verify it toggles `is_saved`
2. **Applied button** — new endpoint `POST /api/job/<id>/apply`, update frontend
3. **Notes field** — new endpoint `POST /api/job/<id>/notes`, expandable text area in UI
4. **Saved Jobs view** — new tab/section, filtered query `WHERE is_saved = 1`
5. **Search history** — log each search to `search_history` table, show in UI
6. **Pagination** — `?page=1` parameter on `/api/results`, prev/next buttons
7. **CSV export** — `GET /api/export` returns CSV of saved jobs
8. **UI polish** — loading spinners, empty states, responsive layout, keyboard shortcuts (optional)

### Phase 4 Gate: Smoke Test

- Save a job → appears in Saved tab → persists after page refresh
- Mark as applied → status persists
- Add notes → notes persist
- Export to CSV → valid file with correct data

---

## Phase 5: Automation (1-2 days)

**Goal**: Background scheduled scraping, "what's new" alerts.

### Steps

1. **Create `config/search_presets.json`** — saved searches with schedules
2. **Set up APScheduler** in `app.py` — background scheduler running presets on cron
3. **"New since last visit" badges** — track last visit timestamp, flag new jobs
4. **"What's New" view** — filter to jobs first_seen since last visit
5. **(Optional) Email digest** — Python `smtplib` + Gmail app password, or ntfy.sh push notification

### Phase 5 Gate: Smoke Test

- App runs with scheduler enabled, no crashes
- After waiting for a scheduled run, new jobs appear with "New" badges
- Opening the app shows count of new jobs since last visit

---

## Development Conventions

### Code Style
- **Formatter**: `black --line-length 100 .`
- **Linter**: `flake8 --max-line-length 100`
- **Type hints**: On all function signatures
- **Docstrings**: Google style on all public functions

### Git Workflow
- `main` branch always runnable
- Feature branches: `feature/add-adzuna-scraper`
- Bug fixes: `fix/dedup-crash-on-empty-company`
- One commit per build step (Step 1.1, Step 1.2, etc.)

### Database Migrations
```python
SCHEMA_VERSION = 2
def migrate(conn):
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    if current < 1:
        conn.execute("CREATE TABLE IF NOT EXISTS jobs (...)")
        conn.execute("PRAGMA user_version = 1")
    if current < 2:
        conn.execute("ALTER TABLE jobs ADD COLUMN experience_level TEXT")
        conn.execute("PRAGMA user_version = 2")
```

---

## Changelog

Update this section after completing each phase.

### [Unreleased]
- Phase 1: Walking Skeleton — [x]
- Phase 2: Multiple Sources — [ ]
- Phase 3: Filter Engine — [ ]
- Phase 4: Job Tracking — [ ]
- Phase 5: Automation — [ ]

## [2026-02-09] — Phase 1 Complete
### Added
- scrapers/base.py — Abstract base class for all scrapers
- scrapers/remoteok.py — RemoteOK public JSON API scraper (no key required)
- filters/normalizer.py — Text cleaning, company/date/salary/location normalization, job ID generation
- database/db.py — SQLite connection, schema init, CRUD (upsert, get, toggle save/apply, notes)
- app.py — Flask entry point with routes: GET /, POST /api/search, GET /api/results, POST /api/job/<id>/save, GET /api/saved
- templates/index.html — Search form + results UI with hero section and tabs
- static/style.css — Swiss SaaS-inspired design with Instrument Serif + DM Sans
- static/app.js — Search, render, save toggle, tab switching, status display
### Fixed
- SQLite threading error in Flask debug mode (check_same_thread=False)

### Template
```
## [YYYY-MM-DD] — Phase X Complete
### Added
- file.py — what it does
### Changed
- file.py — what changed and why
### Fixed
- bug description — how fixed
```
