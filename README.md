# CloudSec Job Hunter

A free, self-hosted job search tool that finds cloud security roles at **non-tech companies** — banks, energy firms, manufacturers, defense contractors, and more. Skip the CrowdStrikes and Palo Altos. Find the JPMorgans and Shells.

![Python](https://img.shields.io/badge/Python-3.10+-3776ab?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?style=flat-square&logo=flask)
![SQLite](https://img.shields.io/badge/SQLite-built--in-003B57?style=flat-square&logo=sqlite)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

---

## The Problem

Search "cloud security engineer" on any job board. You get 200 results — 150 are at AWS, Google, CrowdStrike, and Palo Alto Networks. You want the 50 at JPMorgan, Shell, Pfizer, and Lockheed Martin. No job board lets you filter by "not a tech company."

**This tool does.**

---

## Features

- **Multi-source scraping** — Pulls jobs from RemoteOK, Adzuna, Jooble, and Indeed RSS
- **Tech company blocklist** — Automatically filters out FAANG, cloud providers, and cybersecurity vendors
- **Industry tagging** — Tags every job: finance, energy, manufacturing, aerospace/defense, healthcare, etc.
- **Relevance scoring** — 0–100 score based on title match, industry, recency, and data quality
- **Deduplication** — Same job from multiple sources? Kept once, with the best data
- **Save & track** — Bookmark jobs, mark as applied, add notes
- **CSV export** — Export saved jobs for spreadsheets
- **Scheduled scraping** — Auto-search on a schedule so new jobs find you
- **Clean local UI** — Responsive web interface, no framework bloat

**Total cost: $0.** No paid APIs. No hosting fees. No subscriptions.

---

## Tech Stack

| Layer | Tool | Why |
|-------|------|-----|
| Language | Python 3.10+ | Widely installed, rich ecosystem |
| Web Server | Flask 3.1 | Lightweight, minimal boilerplate |
| HTTP Client | httpx 0.28 | Modern API for external requests |
| HTML Parser | BeautifulSoup 4 | For scraping Google Jobs |
| Env Config | python-dotenv | Load API keys from .env |
| Scheduler | APScheduler 3.10 | Background auto-scrape |
| Database | SQLite3 (built-in) | Zero setup, ships with Python |
| Frontend | Vanilla HTML/CSS/JS | No build step, no npm |

**5 pip dependencies. No npm. No Docker. No compiled extensions.**

---

## Quick Start

### 1. Clone and set up

```bash
git clone https://github.com/mofchris/cloudsec-job-hunter.git
cd cloudsec-job-hunter
python -m venv venv
```

Activate the virtual environment:

```bash
# macOS/Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure (optional)

```bash
cp .env.example .env
```

The app works out of the box with **zero API keys** (RemoteOK + Indeed). For better results, add free keys:

| API | Sign up | Env variable |
|-----|---------|-------------|
| Adzuna | [developer.adzuna.com](https://developer.adzuna.com) | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` |
| Jooble | [jooble.org/api/about](https://jooble.org/api/about) | `JOOBLE_API_KEY` |

### 4. Run

```bash
python app.py
```

Open **http://localhost:5000** in your browser. Type a job title, hit search.

---

## Project Structure

```
cloudsec-job-hunter/
├── app.py                  # Flask entry point + API routes
├── requirements.txt        # 5 dependencies
├── .env.example            # API key template
├── scrapers/
│   ├── base.py             # BaseScraper abstract class
│   └── remoteok.py         # RemoteOK public JSON scraper
├── filters/
│   └── normalizer.py       # Text cleaning, field normalization, dedup
├── database/
│   └── db.py               # SQLite schema, CRUD, migrations
├── static/
│   ├── style.css           # UI styles
│   └── app.js              # Search, render, save functionality
├── templates/
│   └── index.html          # Main page template
├── config/                 # Blocklist, industry mappings, search presets
├── data/                   # SQLite database (auto-created)
├── tests/                  # Unit, integration, API tests
└── docs/                   # Project documentation
```

---

## How It Works

```
User searches "cloud security engineer"
        │
        ▼
Scraper Manager → [RemoteOK, Adzuna, Jooble, Indeed] in parallel
        │
        ▼
Normalizer → clean text, standardize fields, generate IDs
        │
        ▼
Deduplicator → hash title+company+location, keep best version
        │
        ▼
Company Filter → blocklist removes tech companies
        │
        ▼
Industry Classifier → tag: finance, energy, manufacturing, etc.
        │
        ▼
Relevance Scorer → 0–100 score
        │
        ▼
SQLite → upsert (new jobs inserted, existing updated)
        │
        ▼
Flask JSON API → Browser UI
```

---

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/` | Serve the UI |
| POST | `/api/search` | Trigger a new scrape |
| GET | `/api/results` | Get stored results (paginated) |
| GET | `/api/job/<id>` | Full details for one job |
| POST | `/api/job/<id>/save` | Toggle bookmark |
| POST | `/api/job/<id>/apply` | Mark as applied |
| POST | `/api/job/<id>/notes` | Add/update notes |
| GET | `/api/saved` | Get all bookmarked jobs |

See [docs/07-API.md](docs/07-API.md) for full request/response examples.

---

## Roadmap

| Phase | Status | Description |
|-------|--------|-------------|
| 1 | Done | Walking Skeleton — 1 scraper + UI |
| 2 | Planned | Multiple Sources + Deduplication |
| 3 | Planned | Blocklist + Industry Tags + Scoring |
| 4 | Planned | Save, Apply, Notes, CSV Export |
| 5 | Planned | Scheduled Scraping + New Alerts |

Future ideas: resume keyword matcher, kanban application tracker, salary intelligence, email alerts, company research panel. See [docs/09-ROADMAP.md](docs/09-ROADMAP.md).

---

## Data Sources

| Source | Auth | Rate Limit | Coverage |
|--------|------|-----------|----------|
| RemoteOK | None | Be polite | Remote-only jobs |
| Adzuna | Free key | 250/day | US, UK, EU, AU |
| Jooble | Free key | Generous | Global |
| Indeed RSS | None | ~25/query | Limited |

---

## Design Decisions

- **SQLite over Postgres** — Zero setup, dataset is small, no server process
- **Flask over FastAPI** — Simpler for a local tool, no async needed
- **Vanilla JS over React** — It's a search form and a table, no build step
- **Pluggable scrapers** — Each source is its own file, add/remove without touching anything else
- **Local-first** — Runs on your machine, no accounts, no cloud
- **Keywords over ML** — For industry classification and scoring, works well enough with zero dependencies

---

## License

MIT
