"""Tests for Phase 5 API endpoints: visit tracking, what's new, scheduler status."""

import json
import os
import time
from datetime import datetime, timedelta

import pytest


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create a test Flask client with a temp database and scheduler disabled."""
    db_path = str(tmp_path / "test.db")
    monkeypatch.setenv("DB_PATH", db_path)
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")

    # Must import app AFTER setting env vars
    import importlib
    import app as app_module
    importlib.reload(app_module)

    # Re-init with temp DB
    from database.db import get_connection, init_database
    app_module.conn = get_connection(db_path)
    init_database(app_module.conn)

    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as c:
        yield c, app_module.conn

    app_module.conn.close()


def _insert_job(conn, job_id, title="Test Job", company="Acme", first_seen=None):
    """Helper to insert a job directly into the DB."""
    if first_seen is None:
        first_seen = datetime.utcnow().isoformat()
    now = datetime.utcnow().isoformat()
    conn.execute(
        """INSERT INTO jobs (id, title, company, location, description, url, source,
           date_posted, relevance_score, is_saved, is_applied, first_seen, last_seen)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)""",
        (job_id, title, company, "Remote", "desc", "https://test.com", "test",
         "2026-01-01", 75, first_seen, now),
    )
    conn.commit()


class TestNewCount:
    """Tests for GET /api/new-count."""

    def test_new_count_no_visit(self, client):
        c, conn = client
        resp = c.get("/api/new-count")
        data = resp.get_json()
        assert resp.status_code == 200
        assert data["count"] == 0
        assert data["since"] is None

    def test_new_count_after_visit(self, client):
        c, conn = client
        # Record a visit
        c.post("/api/visit")
        # No new jobs yet
        resp = c.get("/api/new-count")
        data = resp.get_json()
        assert data["count"] == 0


class TestVisit:
    """Tests for POST /api/visit."""

    def test_visit_records_time(self, client):
        c, conn = client
        resp = c.post("/api/visit")
        data = resp.get_json()
        assert data["ok"] is True
        assert data["previous_visit"] is None
        assert data["current_visit"] is not None

    def test_visit_returns_previous(self, client):
        c, conn = client
        # First visit
        resp1 = c.post("/api/visit")
        first_visit = resp1.get_json()["current_visit"]

        # Second visit
        resp2 = c.post("/api/visit")
        data2 = resp2.get_json()
        assert data2["previous_visit"] == first_visit


class TestWhatsNew:
    """Tests for GET /api/whats-new."""

    def test_whats_new_empty(self, client):
        c, conn = client
        resp = c.get("/api/whats-new")
        data = resp.get_json()
        assert data["results"] == []
        assert data["since"] is None

    def test_whats_new_returns_new_jobs(self, client):
        c, conn = client
        # Record a visit in the past
        past = (datetime.utcnow() - timedelta(hours=1)).isoformat()
        from database.db import set_app_state
        set_app_state(conn, "last_visit", past)

        # Insert a job with first_seen in the present
        _insert_job(conn, "new-job-1", first_seen=datetime.utcnow().isoformat())

        resp = c.get("/api/whats-new")
        data = resp.get_json()
        assert len(data["results"]) == 1
        assert data["results"][0]["id"] == "new-job-1"

    def test_new_count_increases_after_new_job(self, client):
        c, conn = client
        # Record visit
        past = (datetime.utcnow() - timedelta(hours=1)).isoformat()
        from database.db import set_app_state
        set_app_state(conn, "last_visit", past)

        # Insert new job
        _insert_job(conn, "new-job-2", first_seen=datetime.utcnow().isoformat())

        resp = c.get("/api/new-count")
        data = resp.get_json()
        assert data["count"] == 1


class TestSchedulerStatus:
    """Tests for GET /api/scheduler-status."""

    def test_scheduler_status_returns_valid(self, client):
        c, conn = client
        resp = c.get("/api/scheduler-status")
        data = resp.get_json()
        assert "is_running" in data
        assert "scheduled_jobs" in data
        assert "recent_runs" in data
        assert isinstance(data["recent_runs"], list)
