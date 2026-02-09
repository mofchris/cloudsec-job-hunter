# 09-ROADMAP.md — Future Features & Non-Goals

> **When to read**: For planning and prioritization after the core 5 phases.

---

## Phase Checklist

| Phase | Status | Description                    |
|-------|--------|--------------------------------|
| 1     | [x]    | Walking Skeleton (1 scraper + UI) |
| 2     | [ ]    | Multiple Sources + Dedup       |
| 3     | [ ]    | Blocklist + Industry Tags + Scoring |
| 4     | [ ]    | Save, Apply, Notes, Export     |
| 5     | [ ]    | Scheduled Scraping + New Alerts |

---

## Future Features (Post-MVP)

### Resume Keyword Matcher
Upload your resume → extract keywords → compare against job descriptions → show match % per job → highlight missing keywords to add to your resume.

### Kanban Application Tracker
Drag-and-drop columns: Interested → Applied → Phone Screen → Interview → Offer → Rejected. Use SortableJS (no framework needed).

### Salary Intelligence
Aggregate Adzuna salary data → median salary by industry for your role → "is this offer competitive?" comparison.

### Email Alerts
Python `smtplib` with Gmail app password, or ntfy.sh (free push notifications). Daily digest of new high-scoring jobs.

### Company Research
Click a job → auto-fetch company summary (Wikipedia API) → show company size, industry, recent news inline.

### AI Description Analysis (Local LLM)
Ollama + Llama → flag red flags ("rockstar ninja"), summarize long descriptions, estimate true seniority level.

---

## Tech Debt

- [ ] Replace print statements with proper logging
- [ ] Add retry logic for flaky API calls
- [ ] Input validation on search endpoint
- [ ] Sanitize HTML in descriptions before rendering
- [ ] Add type hints everywhere

---

## Non-Goals

Things we're intentionally NOT building:

- **User auth** — local tool, one user
- **Docker** — 5 pip deps, venv is enough
- **ML classifier** — keyword matching works
- **LinkedIn scraper** — will get your IP banned, legally risky
- **Mobile app** — responsive web UI works on phones
- **WebSockets** — polling is fine at this scale
- **Multi-user** — it's your personal tool
