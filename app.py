import atexit
import json
import logging
import os
import sqlite3
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request

from database.db import (
    export_saved_csv,
    get_app_state,
    get_connection,
    get_all_jobs,
    get_job,
    get_new_jobs_count,
    get_new_jobs_since,
    get_recent_scheduler_runs,
    get_saved_jobs,
    get_search_history,
    init_database,
    log_search,
    set_app_state,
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

logger = logging.getLogger(__name__)

app = Flask(__name__)

# Initialize database on startup
DB_PATH = os.getenv("DB_PATH", "./data/jobs.db")
conn = get_connection(DB_PATH)
init_database(conn)

# Load filter configs once at startup
BLOCKLIST = load_blocklist()
INDUSTRIES = load_industries()
TARGET_INDUSTRIES = list(INDUSTRIES.keys())


# --- Shared search pipeline ---

def run_search_pipeline(
    query: str,
    location: str,
    db_conn: sqlite3.Connection,
    blocklist: list[str],
    industries: dict,
    target_industries: list[str],
) -> dict:
    """Run the full search pipeline: scrape, normalize, dedup, filter, score, store.

    Returns:
        Dict with 'results', 'sources', 'filters_applied', and 'new_count'.
    """
    raw_results, sources_status = run_all_scrapers(query, location, AVAILABLE_SCRAPERS)

    normalized = [normalize_job(job, job.get("_source", "unknown")) for job in raw_results]

    before_dedup = len(normalized)
    normalized = deduplicate(normalized)
    dupes_removed = before_dedup - len(normalized)

    before_filter = len(normalized)
    normalized = [job for job in normalized if not is_blocked(job.get("company", ""), blocklist)]
    blocked_count = before_filter - len(normalized)

    for job in normalized:
        industry_tag, confidence = classify_industry(
            job.get("company", ""), job.get("description", ""), industries
        )
        job["industry_tag"] = industry_tag
        job["relevance_score"] = calculate_relevance(job, query, target_industries)

    normalized.sort(key=lambda j: j.get("relevance_score", 0), reverse=True)

    new_count = 0
    for job in normalized:
        is_new = upsert_job(db_conn, job)
        if is_new:
            new_count += 1

    log_search(db_conn, query, location, json.dumps({}), len(normalized))

    stored = get_all_jobs(db_conn, sort="relevance_score", order="desc", limit=200)

    return {
        "results": stored,
        "sources": sources_status,
        "filters_applied": {"blocked_companies": blocked_count, "duplicates_removed": dupes_removed},
        "new_count": new_count,
    }


# --- Routes ---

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

    result = run_search_pipeline(query, location, conn, BLOCKLIST, INDUSTRIES, TARGET_INDUSTRIES)

    return jsonify({
        "results": result["results"],
        "total": len(result["results"]),
        "sources": result["sources"],
        "filters_applied": result["filters_applied"],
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


@app.route("/api/search-history")
def api_search_history():
    """Get recent search history."""
    limit = request.args.get("limit", 20, type=int)
    searches = get_search_history(conn, limit=limit)
    return jsonify({"searches": searches, "total": len(searches)})


@app.route("/api/export")
def api_export():
    """Export saved jobs as a CSV download."""
    csv_data = export_saved_csv(conn)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=saved-jobs.csv"},
    )


# --- Phase 5: What's New + Scheduler endpoints ---

@app.route("/api/visit", methods=["POST"])
def api_visit():
    """Record the current time as 'last_visit' in app_state. Returns previous visit time."""
    previous = get_app_state(conn, "last_visit")
    now = datetime.utcnow().isoformat()
    set_app_state(conn, "last_visit", now)
    return jsonify({"ok": True, "previous_visit": previous, "current_visit": now})


@app.route("/api/new-count")
def api_new_count():
    """Count jobs discovered since last visit."""
    last_visit = get_app_state(conn, "last_visit")
    if not last_visit:
        return jsonify({"count": 0, "since": None})
    count = get_new_jobs_count(conn, last_visit)
    return jsonify({"count": count, "since": last_visit})


@app.route("/api/whats-new")
def api_whats_new():
    """Get jobs discovered since last visit, sorted by relevance."""
    last_visit = get_app_state(conn, "last_visit")
    if not last_visit:
        return jsonify({"results": [], "since": None})
    jobs = get_new_jobs_since(conn, last_visit)
    return jsonify({"results": jobs, "since": last_visit})


@app.route("/api/scheduler-status")
def api_scheduler_status():
    """Return scheduler run history and whether the scheduler is running."""
    runs = get_recent_scheduler_runs(conn, limit=20)
    is_running = hasattr(app, "_scheduler") and app._scheduler is not None
    scheduled_jobs = []
    if is_running:
        for job in app._scheduler.get_jobs():
            scheduled_jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run_time": str(job.next_run_time) if job.next_run_time else None,
            })
    return jsonify({
        "is_running": is_running,
        "scheduled_jobs": scheduled_jobs,
        "recent_runs": runs,
    })


# --- Scheduler initialization ---

def init_scheduler() -> None:
    """Initialize APScheduler with search presets if enabled."""
    if os.getenv("SCHEDULER_ENABLED", "true").lower() != "true":
        logger.info("Scheduler disabled via SCHEDULER_ENABLED env var")
        return

    from apscheduler.schedulers.background import BackgroundScheduler
    from notifications import send_ntfy_notification
    from scheduler import load_presets, parse_schedule, run_scheduled_search

    presets_config = load_presets()
    searches = presets_config.get("scheduled_searches", [])
    notif_config = presets_config.get("notifications", {})

    enabled_searches = [s for s in searches if s.get("enabled", False)]
    if not enabled_searches:
        logger.info("No enabled scheduled searches found")
        return

    # Build notification callback if ntfy topic is configured
    ntfy_topic = os.getenv("NTFY_TOPIC", notif_config.get("ntfy_topic", ""))
    ntfy_server = notif_config.get("ntfy_server", "https://ntfy.sh")
    min_score = notif_config.get("min_relevance_score", 0)

    notify_fn = None
    if ntfy_topic:
        def notify_fn(preset_name, new_count, results):
            send_ntfy_notification(ntfy_server, ntfy_topic, preset_name, new_count, results,
                                   min_score)

    scheduler = BackgroundScheduler()

    for preset in enabled_searches:
        schedule_str = preset.get("schedule", "")
        trigger_kwargs = parse_schedule(schedule_str)
        if not trigger_kwargs:
            logger.warning("Skipping preset %r: unparseable schedule %r",
                           preset.get("name"), schedule_str)
            continue

        trigger_type = trigger_kwargs.pop("trigger")
        scheduler.add_job(
            run_scheduled_search,
            trigger=trigger_type,
            kwargs={
                "preset": preset,
                "conn": conn,
                "blocklist": BLOCKLIST,
                "industries": INDUSTRIES,
                "target_industries": TARGET_INDUSTRIES,
                "run_pipeline_fn": run_search_pipeline,
                "notify_fn": notify_fn,
            },
            id=f"preset_{preset.get('name', 'unnamed')}",
            name=preset.get("name", "unnamed"),
            **trigger_kwargs,
        )
        logger.info("Scheduled: %s (%s)", preset.get("name"), schedule_str)

    scheduler.start()
    app._scheduler = scheduler
    atexit.register(scheduler.shutdown)
    logger.info("Scheduler started with %d job(s)", len(scheduler.get_jobs()))


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))

    # Guard against Flask debug reloader starting scheduler twice
    is_reloader = os.getenv("WERKZEUG_RUN_MAIN") == "true"
    debug = os.getenv("FLASK_DEBUG", "1") == "1"
    if not debug or is_reloader:
        init_scheduler()

    print(f"Starting CloudSec Job Hunter on http://localhost:{port}")
    app.run(debug=debug, port=port)
