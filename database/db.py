import csv
import io
import os
import sqlite3
from datetime import datetime
from typing import Optional


SCHEMA_VERSION = 2


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Get a SQLite connection. Creates the data directory if needed."""
    if db_path is None:
        db_path = os.getenv("DB_PATH", "./data/jobs.db")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_database(conn: sqlite3.Connection) -> None:
    """Create tables if they don't exist. Run migrations if needed."""
    current = conn.execute("PRAGMA user_version").fetchone()[0]

    if current < 1:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT,
                description TEXT,
                url TEXT NOT NULL,
                source TEXT NOT NULL,
                date_posted TEXT,
                salary_min INTEGER,
                salary_max INTEGER,
                job_type TEXT,
                experience_level TEXT,
                industry_tag TEXT,
                relevance_score INTEGER DEFAULT 0,
                is_saved INTEGER DEFAULT 0,
                is_applied INTEGER DEFAULT 0,
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                location TEXT,
                filters TEXT,
                result_count INTEGER,
                searched_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS blocklist (
                company_pattern TEXT PRIMARY KEY,
                added_at TEXT NOT NULL,
                reason TEXT
            );

            PRAGMA user_version = 1;
        """)

    if current < 2:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS app_state (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS scheduler_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                preset_name TEXT NOT NULL,
                query TEXT NOT NULL,
                location TEXT,
                new_jobs_found INTEGER DEFAULT 0,
                total_results INTEGER DEFAULT 0,
                started_at TEXT NOT NULL,
                completed_at TEXT,
                status TEXT DEFAULT 'running'
            );

            PRAGMA user_version = 2;
        """)
    conn.commit()


def upsert_job(conn: sqlite3.Connection, job: dict) -> bool:
    """Insert a new job or update an existing one. Preserves user data (saved, applied, notes).

    Returns True if this was a new insert, False if it was an update.
    """
    now = datetime.utcnow().isoformat()
    existing = conn.execute("SELECT id, description, is_saved, is_applied, notes FROM jobs WHERE id = ?",
                            (job["id"],)).fetchone()

    if existing:
        # Update: keep longer description, fill nulls, never overwrite user data
        new_desc = job.get("description", "") or ""
        old_desc = existing["description"] or ""
        description = new_desc if len(new_desc) > len(old_desc) else old_desc

        conn.execute("""
            UPDATE jobs SET
                title = ?, company = ?, location = ?, description = ?,
                url = ?, source = ?, date_posted = ?,
                salary_min = COALESCE(?, salary_min),
                salary_max = COALESCE(?, salary_max),
                job_type = COALESCE(?, job_type),
                experience_level = COALESCE(?, experience_level),
                industry_tag = COALESCE(?, industry_tag),
                relevance_score = ?, last_seen = ?
            WHERE id = ?
        """, (
            job["title"], job["company"], job["location"], description,
            job["url"], job["source"], str(job["date_posted"]) if job.get("date_posted") else None,
            job.get("salary_min"), job.get("salary_max"),
            job.get("job_type"), job.get("experience_level"),
            job.get("industry_tag"), job.get("relevance_score", 0),
            now, job["id"],
        ))
        conn.commit()
        return False
    else:
        conn.execute("""
            INSERT INTO jobs (
                id, title, company, location, description, url, source,
                date_posted, salary_min, salary_max, job_type, experience_level,
                industry_tag, relevance_score, is_saved, is_applied, first_seen, last_seen, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, NULL)
        """, (
            job["id"], job["title"], job["company"], job["location"],
            job.get("description", ""), job["url"], job["source"],
            str(job["date_posted"]) if job.get("date_posted") else None,
            job.get("salary_min"), job.get("salary_max"),
            job.get("job_type"), job.get("experience_level"),
            job.get("industry_tag"), job.get("relevance_score", 0),
            now, now,
        ))
        conn.commit()
        return True


def get_all_jobs(conn: sqlite3.Connection, sort: str = "relevance_score",
                 order: str = "desc", limit: int = 100, offset: int = 0) -> list[dict]:
    """Get all jobs with sorting and pagination."""
    allowed_sorts = {"relevance_score", "date_posted", "salary_max", "company", "title", "first_seen"}
    if sort not in allowed_sorts:
        sort = "relevance_score"
    if order not in ("asc", "desc"):
        order = "desc"

    rows = conn.execute(
        f"SELECT * FROM jobs ORDER BY {sort} {order} LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()
    return [dict(row) for row in rows]


def get_saved_jobs(conn: sqlite3.Connection) -> list[dict]:
    """Get all bookmarked jobs."""
    rows = conn.execute("SELECT * FROM jobs WHERE is_saved = 1 ORDER BY last_seen DESC").fetchall()
    return [dict(row) for row in rows]


def toggle_saved(conn: sqlite3.Connection, job_id: str) -> bool:
    """Toggle the saved/bookmarked status. Returns the new state."""
    row = conn.execute("SELECT is_saved FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        return False
    new_val = 0 if row["is_saved"] else 1
    conn.execute("UPDATE jobs SET is_saved = ? WHERE id = ?", (new_val, job_id))
    conn.commit()
    return bool(new_val)


def toggle_applied(conn: sqlite3.Connection, job_id: str) -> bool:
    """Toggle the applied status. Returns the new state."""
    row = conn.execute("SELECT is_applied FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        return False
    new_val = 0 if row["is_applied"] else 1
    conn.execute("UPDATE jobs SET is_applied = ? WHERE id = ?", (new_val, job_id))
    conn.commit()
    return bool(new_val)


def update_notes(conn: sqlite3.Connection, job_id: str, notes: str) -> bool:
    """Update notes for a job. Returns True if job exists."""
    result = conn.execute("UPDATE jobs SET notes = ? WHERE id = ?", (notes, job_id))
    conn.commit()
    return result.rowcount > 0


def get_job(conn: sqlite3.Connection, job_id: str) -> Optional[dict]:
    """Get a single job by ID."""
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return dict(row) if row else None


def log_search(conn: sqlite3.Connection, query: str, location: str,
               filters: str, result_count: int) -> None:
    """Log a search to the search_history table."""
    conn.execute(
        "INSERT INTO search_history (query, location, filters, result_count, searched_at) VALUES (?, ?, ?, ?, ?)",
        (query, location, filters, result_count, datetime.utcnow().isoformat()),
    )
    conn.commit()


def get_job_count(conn: sqlite3.Connection) -> int:
    """Get total number of jobs in the database."""
    return conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]


def get_search_history(conn: sqlite3.Connection, limit: int = 20) -> list[dict]:
    """Get recent search history entries, newest first."""
    rows = conn.execute(
        "SELECT query, location, result_count, searched_at FROM search_history "
        "ORDER BY searched_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def export_saved_csv(conn: sqlite3.Connection) -> str:
    """Build a CSV string of all saved jobs."""
    columns = [
        "title", "company", "location", "url", "source", "industry_tag",
        "relevance_score", "date_posted", "salary_min", "salary_max",
        "job_type", "experience_level", "notes",
    ]
    rows = conn.execute(
        "SELECT " + ", ".join(columns) + " FROM jobs WHERE is_saved = 1 ORDER BY last_seen DESC"
    ).fetchall()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row[col] for col in columns])
    return output.getvalue()


def get_app_state(conn: sqlite3.Connection, key: str) -> Optional[str]:
    """Get a value from the app_state key-value store."""
    row = conn.execute("SELECT value FROM app_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_app_state(conn: sqlite3.Connection, key: str, value: str) -> None:
    """Upsert a value in the app_state key-value store."""
    now = datetime.utcnow().isoformat()
    conn.execute(
        "INSERT INTO app_state (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
        (key, value, now),
    )
    conn.commit()


def get_new_jobs_since(conn: sqlite3.Connection, since: str) -> list[dict]:
    """Get jobs with first_seen after the given ISO timestamp, sorted by relevance."""
    rows = conn.execute(
        "SELECT * FROM jobs WHERE first_seen > ? ORDER BY relevance_score DESC",
        (since,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_new_jobs_count(conn: sqlite3.Connection, since: str) -> int:
    """Count jobs with first_seen after the given ISO timestamp."""
    return conn.execute(
        "SELECT COUNT(*) FROM jobs WHERE first_seen > ?", (since,)
    ).fetchone()[0]


def log_scheduler_run(conn: sqlite3.Connection, preset_name: str, query: str,
                      location: str) -> int:
    """Log the start of a scheduler run. Returns the run ID."""
    now = datetime.utcnow().isoformat()
    cursor = conn.execute(
        "INSERT INTO scheduler_runs (preset_name, query, location, started_at) VALUES (?, ?, ?, ?)",
        (preset_name, query, location, now),
    )
    conn.commit()
    return cursor.lastrowid


def complete_scheduler_run(conn: sqlite3.Connection, run_id: int, new_jobs_found: int,
                           total_results: int, status: str = "completed") -> None:
    """Mark a scheduler run as completed with results."""
    now = datetime.utcnow().isoformat()
    conn.execute(
        "UPDATE scheduler_runs SET new_jobs_found = ?, total_results = ?, completed_at = ?, status = ? "
        "WHERE id = ?",
        (new_jobs_found, total_results, now, status, run_id),
    )
    conn.commit()


def get_recent_scheduler_runs(conn: sqlite3.Connection, limit: int = 20) -> list[dict]:
    """Get recent scheduler runs, newest first."""
    rows = conn.execute(
        "SELECT * FROM scheduler_runs ORDER BY started_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]
