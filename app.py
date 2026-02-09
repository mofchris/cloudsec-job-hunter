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
from filters.normalizer import deduplicate, normalize_job
from filters.company_filter import is_blocked, load_blocklist
from filters.industry_classifier import classify_industry, load_industries
from filters.scorer import calculate_relevance
from scrapers import AVAILABLE_SCRAPERS
from scrapers.manager import run_all_scrapers

load_dotenv()

app = Flask(__name__)

# Initialize database on startup
DB_PATH = os.getenv("DB_PATH", "./data/jobs.db")
conn = get_connection(DB_PATH)
init_database(conn)

# Load filter configs once at startup
BLOCKLIST = load_blocklist()
INDUSTRIES = load_industries()
TARGET_INDUSTRIES = list(INDUSTRIES.keys())


@app.route("/")
def index():
    """Serve the main UI."""
    return render_template("index.html")


@app.route("/api/search", methods=["POST"])
def api_search():
    """Trigger a new scrape across all enabled sources in parallel."""
    data = request.get_json(force=True)
    query = data.get("query", "").strip()
    location = data.get("location", "").strip()

    if not query:
        return jsonify({"error": "Query is required"}), 400

    # Run all scrapers in parallel
    raw_results, sources_status = run_all_scrapers(query, location, AVAILABLE_SCRAPERS)

    # Normalize all results
    normalized = [normalize_job(job, job.get("_source", "unknown")) for job in raw_results]

    # Deduplicate
    before_dedup = len(normalized)
    normalized = deduplicate(normalized)
    dupes_removed = before_dedup - len(normalized)

    # Filter out blocked companies
    before_filter = len(normalized)
    normalized = [job for job in normalized if not is_blocked(job.get("company", ""), BLOCKLIST)]
    blocked_count = before_filter - len(normalized)

    # Classify industry and score relevance for each job
    for job in normalized:
        industry_tag, confidence = classify_industry(
            job.get("company", ""), job.get("description", ""), INDUSTRIES
        )
        job["industry_tag"] = industry_tag
        job["relevance_score"] = calculate_relevance(job, query, TARGET_INDUSTRIES)

    # Sort by relevance score (highest first)
    normalized.sort(key=lambda j: j.get("relevance_score", 0), reverse=True)

    # Store in database
    for job in normalized:
        upsert_job(conn, job)

    # Log the search
    log_search(conn, query, location, json.dumps({}), len(normalized))

    # Return results sorted by relevance
    stored = get_all_jobs(conn, sort="relevance_score", order="desc", limit=200)

    return jsonify({
        "results": stored,
        "total": len(stored),
        "sources": sources_status,
        "filters_applied": {"blocked_companies": blocked_count, "duplicates_removed": dupes_removed},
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
