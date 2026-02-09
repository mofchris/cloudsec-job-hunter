# 01-OVERVIEW.md — Project Overview & Architecture

> **When to read**: Before writing any code. This is the "what" and "why" doc.

---

## The Problem

You search "cloud security engineer" on any job board. You get 200 results. 150 are at AWS, Google, CrowdStrike, Palo Alto Networks. You want the 50 at JPMorgan, Shell, Pfizer, and Lockheed Martin. No job board lets you filter by "not a tech company."

This tool does.

---

## What It Does

- Scrapes job listings from multiple free sources (Adzuna, Jooble, RemoteOK, Indeed RSS)
- Filters OUT tech/FAANG companies automatically using a configurable blocklist
- Filters IN target industries: finance, energy, manufacturing, healthcare, defense, logistics, government
- Scores each job 0-100 based on title match, industry relevance, recency, and data completeness
- Deduplicates across sources
- Lets you save, track applications, and add notes
- Presents everything in a clean local web UI
- Optionally auto-scrapes on a schedule so new jobs find you

**Total cost: $0.** No paid APIs, no hosting, no subscriptions.

---

## Architecture

```
┌──────────────────────────────────────────────────┐
│                Browser (localhost:5000)            │
│  ┌──────────┐  ┌──────────┐  ┌───────────────┐  │
│  │ Search   │  │ Results  │  │ Saved / Track  │  │
│  └────┬─────┘  └────▲─────┘  └──────▲────────┘  │
└───────┼──────────────┼───────────────┼───────────┘
        │              │               │
        ▼              │               │
┌──────────────────────────────────────────────────┐
│                Flask Backend                      │
│                                                   │
│  Scraper Manager ──▶ Normalizer ──▶ Filters ──▶ SQLite │
│       │                                           │
│  [Adzuna] [Jooble] [RemoteOK] [Indeed] [Google]  │
└──────────────────────────────────────────────────┘
```

### Data Flow

```
Raw API responses (5 different formats)
  → Normalizer (clean text, standardize all fields to one schema)
    → Deduplicator (hash title+company+location, keep best version)
      → Company Filter (remove blocklisted tech companies)
        → Industry Classifier (tag: finance, energy, manufacturing, etc.)
          → Relevance Scorer (0-100 score)
            → SQLite (upsert: insert new, update existing)
              → Flask JSON API → Browser UI
```

---

## Tech Stack

| Layer       | Tool              | Why                                         |
|-------------|-------------------|---------------------------------------------|
| Language    | Python 3.10+      | Widely installed, rich ecosystem             |
| Web Server  | Flask 3.1         | Lightweight, minimal boilerplate             |
| HTTP Client | httpx 0.28        | Modern, clean API for hitting external APIs  |
| HTML Parser | BeautifulSoup 4   | Needed for Google Jobs scraper only          |
| Env Config  | python-dotenv     | Load API keys from .env file                 |
| Scheduler   | APScheduler 3.10  | Background auto-scrape (Phase 5)             |
| Database    | SQLite3 (built-in)| Zero setup, file-based, ships with Python    |
| Frontend    | Vanilla HTML/CSS/JS| No build step, no npm, no framework overhead|
| Testing     | pytest            | Standard Python test runner                  |

**5 pip dependencies. No npm. No Docker. No compiled extensions.**

---

## Database Schema

```sql
CREATE TABLE jobs (
    id TEXT PRIMARY KEY,            -- SHA256 hash of title+company+location
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT,
    description TEXT,
    url TEXT NOT NULL,
    source TEXT NOT NULL,            -- adzuna, jooble, remoteok, indeed_rss, google_jobs
    date_posted TEXT,                -- YYYY-MM-DD or NULL
    salary_min INTEGER,              -- Annual, integer, or NULL
    salary_max INTEGER,
    job_type TEXT,                   -- remote, hybrid, onsite, contract, full-time, part-time
    experience_level TEXT,           -- junior, mid, senior, lead, principal
    industry_tag TEXT,               -- finance, energy, manufacturing, etc.
    relevance_score INTEGER DEFAULT 0,
    is_saved INTEGER DEFAULT 0,
    is_applied INTEGER DEFAULT 0,
    first_seen TEXT NOT NULL,        -- ISO datetime
    last_seen TEXT NOT NULL,
    notes TEXT
);

CREATE TABLE search_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT NOT NULL,
    location TEXT,
    filters TEXT,                    -- JSON blob
    result_count INTEGER,
    searched_at TEXT NOT NULL
);

CREATE TABLE blocklist (
    company_pattern TEXT PRIMARY KEY,
    added_at TEXT NOT NULL,
    reason TEXT
);
```

---

## API Endpoints (Summary)

Full details in `07-API.md`.

| Method | Endpoint               | Purpose                              |
|--------|------------------------|--------------------------------------|
| GET    | `/`                    | Serve the UI                         |
| POST   | `/api/search`          | Trigger a new scrape                 |
| GET    | `/api/results`         | Get stored results (paginated, filtered) |
| GET    | `/api/job/<id>`        | Full details for one job             |
| POST   | `/api/job/<id>/save`   | Toggle bookmark                      |
| POST   | `/api/job/<id>/apply`  | Mark as applied                      |
| POST   | `/api/job/<id>/notes`  | Add/update notes                     |
| GET    | `/api/saved`           | Get all bookmarked jobs              |
| GET    | `/api/stats`           | Dashboard stats                      |
| GET    | `/api/blocklist`       | View blocklist                       |
| POST   | `/api/blocklist`       | Add to blocklist                     |
| DELETE | `/api/blocklist`       | Remove from blocklist                |

---

## Data Sources

| Source    | Method        | Auth      | Quality  | Coverage             |
|-----------|---------------|-----------|----------|----------------------|
| Adzuna    | REST API      | Free key  | Best     | US, UK, EU, AU       |
| Jooble    | REST API      | Free key  | Good     | Wide, global         |
| RemoteOK  | Public JSON   | None      | Decent   | Remote-only jobs     |
| Indeed    | RSS feed      | None      | Limited  | ~25 results/query    |
| Google    | HTML scraping | None      | Variable | Fragile, use sparingly|

Priority: Adzuna > Jooble > RemoteOK > Indeed RSS > Google Jobs (last resort).

---

## Industry Filter System

Two layers working together:

**Layer 1 — Blocklist** (`config/blocklist.txt`): Substring matching against company names. Blocks FAANG, cloud providers, cybersecurity vendors, SaaS companies.

**Layer 2 — Industry Classifier** (`config/industries.json`): Tags each non-blocked job with an industry using known company lists + description keyword matching. Industries: finance, energy, manufacturing, aerospace/defense, healthcare/pharma, logistics, government, retail/consumer.

**Layer 3 — Relevance Scorer**: Combines title match (0-40), industry match (0-30), recency (0-15), salary data (0-5), description quality (0-10) into a 0-100 score.

Full details in `05-FILTERS.md`.

---

## Key Design Decisions

| Decision                  | Choice      | Rationale                                   |
|---------------------------|-------------|---------------------------------------------|
| Database                  | SQLite      | Zero setup, file-based, built into Python   |
| Web framework             | Flask       | Simplest option for a local tool            |
| Frontend                  | Vanilla JS  | Search form + table doesn't need React      |
| Scraper architecture      | Pluggable   | Each source is its own module, easy add/remove |
| Hosting model             | Local-first | No cloud, no accounts, no subscriptions     |
| Classification method     | Keywords    | Works well enough, zero ML dependencies     |
| Concurrency               | ThreadPool  | Scrapers are I/O-bound, threads are fine    |
