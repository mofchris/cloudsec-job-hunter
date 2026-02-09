# 07-API.md — Endpoint Reference

> **When to read**: When building Flask routes or frontend fetch calls.

Base URL: `http://localhost:5000`

---

## POST /api/search

Trigger a new scrape across all enabled sources.

**Request**:
```json
{
    "query": "cloud security engineer",     // required
    "location": "United States",            // optional
    "industries": ["finance", "energy"],    // optional, filter results
    "experience_level": "senior",           // optional: junior|mid|senior|lead|principal
    "job_type": "remote",                   // optional: remote|hybrid|onsite|contract|full-time
    "min_salary": 130000                    // optional: annual minimum
}
```

**Response** `200`:
```json
{
    "results": [{ "id": "...", "title": "...", "company": "...", ... }],
    "total": 47,
    "sources": [
        {"name": "adzuna", "status": "ok", "count": 23},
        {"name": "remoteok", "status": "error", "error": "Timeout"}
    ],
    "filters_applied": {"blocked_companies": 31, "duplicates_removed": 12}
}
```

---

## GET /api/results

Retrieve stored results with filtering and pagination.

**Params**: `page` (int, default 1), `sort` (relevance_score|date_posted|salary_max|company), `order` (asc|desc), `industry`, `min_score`, `experience`, `job_type`, `q` (text search).

**Response** `200`: `{"results": [...], "page": 1, "total_pages": 3, "total_results": 142}`

---

## GET /api/job/\<id\>

Full details for one job including `is_saved`, `is_applied`, `notes`, `first_seen`, `last_seen`.

**Response** `200`: Full job object. `404`: `{"error": "Job not found"}`

---

## POST /api/job/\<id\>/save

Toggle bookmark. No body. **Response** `200`: `{"ok": true, "is_saved": true}`

## POST /api/job/\<id\>/apply

Mark as applied. No body. **Response** `200`: `{"ok": true, "is_applied": true}`

## POST /api/job/\<id\>/notes

**Request**: `{"notes": "Interview Feb 15. Contact: Sarah Chen."}` **Response** `200`: `{"ok": true}`

---

## GET /api/saved

All bookmarked jobs. **Response** `200`: `{"results": [...], "total": 8}`

## GET /api/stats

Counts by source, industry, saved, applied. **Response** `200`:
```json
{"total_jobs": 342, "new_today": 23, "by_source": {...}, "by_industry": {...}, "saved_count": 8, "applied_count": 3}
```

---

## GET/POST/DELETE /api/blocklist

- `GET`: `{"companies": [{"pattern": "google", "reason": "Big Tech"}], "total": 45}`
- `POST`: `{"pattern": "snowflake", "reason": "Cloud data platform"}` → `{"ok": true}`
- `DELETE`: `{"pattern": "snowflake"}` → `{"ok": true}`

---

## Errors

All errors: `{"error": "message", "status": 400|404|500}`
