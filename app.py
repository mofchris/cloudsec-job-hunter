import json
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from database.db import (
    get_connection,
    get_all_jobs,
    get_job,
    get_saved_jobs,
    init_database,
    log_search,
    toggle_applied,
    toggle_saved,
    update_notes,
    upsert_job,
)
from filters.normalizer import normalize_job
from scrapers.remoteok import RemoteOKScraper

load_dotenv()

app = Flask(__name__)

# Initialize database on startup
DB_PATH = os.getenv("DB_PATH", "./data/jobs.db")
conn = get_connection(DB_PATH)
init_database(conn)

# Available scrapers (Phase 1: just RemoteOK)
SCRAPERS = [RemoteOKScraper()]


@app.route("/")
def index():
    """Serve the main UI."""
    return render_template("index.html")


@app.route("/api/search", methods=["POST"])
def api_search():
    """Trigger a new scrape across enabled sources."""
    data = request.get_json(force=True)
    query = data.get("query", "").strip()
    location = data.get("location", "").strip()

    if not query:
        return jsonify({"error": "Query is required"}), 400

    all_results = []
    sources_status = []

    for scraper in SCRAPERS:
        if not scraper.is_enabled:
            continue
        try:
            raw_jobs = scraper.search(query, location)
            normalized = [normalize_job(job, scraper.name) for job in raw_jobs]
            all_results.extend(normalized)
            sources_status.append({"name": scraper.name, "status": "ok", "count": len(normalized)})
        except Exception as e:
            sources_status.append({"name": scraper.name, "status": "error", "error": str(e)})

    # Store in database
    for job in all_results:
        upsert_job(conn, job)

    # Log the search
    log_search(conn, query, location, json.dumps({}), len(all_results))

    # Return results sorted by relevance then date
    stored = get_all_jobs(conn, sort="first_seen", order="desc", limit=200)

    return jsonify({
        "results": stored,
        "total": len(stored),
        "sources": sources_status,
        "filters_applied": {"blocked_companies": 0, "duplicates_removed": 0},
    })


@app.route("/api/results")
def api_results():
    """Get stored results with pagination."""
    page = request.args.get("page", 1, type=int)
    sort = request.args.get("sort", "first_seen")
    order = request.args.get("order", "desc")
    per_page = 50
    offset = (page - 1) * per_page

    results = get_all_jobs(conn, sort=sort, order=order, limit=per_page, offset=offset)
    total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    total_pages = max(1, (total + per_page - 1) // per_page)

    return jsonify({
        "results": results,
        "page": page,
        "total_pages": total_pages,
        "total_results": total,
    })


@app.route("/api/job/<job_id>")
def api_job_detail(job_id: str):
    """Get full details for one job."""
    job = get_job(conn, job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(job)


@app.route("/api/job/<job_id>/save", methods=["POST"])
def api_toggle_save(job_id: str):
    """Toggle bookmark on a job."""
    job = get_job(conn, job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    new_state = toggle_saved(conn, job_id)
    return jsonify({"ok": True, "is_saved": new_state})


@app.route("/api/job/<job_id>/apply", methods=["POST"])
def api_toggle_apply(job_id: str):
    """Mark a job as applied."""
    job = get_job(conn, job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    new_state = toggle_applied(conn, job_id)
    return jsonify({"ok": True, "is_applied": new_state})


@app.route("/api/job/<job_id>/notes", methods=["POST"])
def api_update_notes(job_id: str):
    """Add or update notes for a job."""
    data = request.get_json(force=True)
    notes = data.get("notes", "")
    success = update_notes(conn, job_id, notes)
    if not success:
        return jsonify({"error": "Job not found"}), 404
    return jsonify({"ok": True})


@app.route("/api/saved")
def api_saved():
    """Get all bookmarked jobs."""
    results = get_saved_jobs(conn)
    return jsonify({"results": results, "total": len(results)})


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    print(f"Starting CloudSec Job Hunter on http://localhost:{port}")
    app.run(debug=True, port=port)
