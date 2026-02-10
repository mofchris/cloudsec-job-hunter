import csv
import io

import pytest
from unittest.mock import patch


@pytest.fixture
def client(tmp_path):
    import os

    os.environ["DB_PATH"] = str(tmp_path / "test.db")
    import importlib
    import app as app_module

    importlib.reload(app_module)
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as c:
        yield c


def _insert_and_save_job(client):
    """Helper: insert a job via mock search, then save it."""
    mock_results = [
        {
            "title": "Cloud Security Engineer",
            "company": "Shell",
            "url": "https://example.com/1",
            "location": "Houston, TX",
            "description": "A great role in energy",
            "_source": "test",
            "date_posted": "2026-02-07",
            "salary_min": 130000,
            "salary_max": 170000,
        }
    ]
    with patch(
        "app.run_all_scrapers",
        return_value=(mock_results, [{"name": "test", "status": "ok", "count": 1}]),
    ):
        resp = client.post("/api/search", json={"query": "cloud security"})
        data = resp.get_json()
        job_id = data["results"][0]["id"]

    # Save the job
    client.post(f"/api/job/{job_id}/save")
    return job_id


# --- Search History ---

def test_search_history_empty(client):
    resp = client.get("/api/search-history")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["searches"] == []
    assert data["total"] == 0


def test_search_history_after_search(client):
    mock_results = [
        {
            "title": "Test Job",
            "company": "TestCo",
            "url": "https://x.com",
            "location": "Remote",
            "description": "A test",
            "_source": "test",
        }
    ]
    with patch(
        "app.run_all_scrapers",
        return_value=(mock_results, [{"name": "test", "status": "ok", "count": 1}]),
    ):
        client.post("/api/search", json={"query": "security", "location": "New York"})

    resp = client.get("/api/search-history")
    data = resp.get_json()
    assert data["total"] >= 1
    assert data["searches"][0]["query"] == "security"
    assert data["searches"][0]["location"] == "New York"


# --- CSV Export ---

def test_export_empty(client):
    resp = client.get("/api/export")
    assert resp.status_code == 200
    assert resp.content_type == "text/csv; charset=utf-8"

    text = resp.data.decode("utf-8")
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    # Should have header row only
    assert len(rows) == 1
    assert "title" in rows[0]
    assert "company" in rows[0]


def test_export_with_saved_job(client):
    _insert_and_save_job(client)

    resp = client.get("/api/export")
    assert resp.status_code == 200
    assert "attachment" in resp.headers.get("Content-Disposition", "")

    text = resp.data.decode("utf-8")
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    assert len(rows) == 2  # header + 1 job
    assert "Cloud Security Engineer" in rows[1]
    assert "Shell" in rows[1]


# --- Pagination ---

def test_pagination_page1(client):
    resp = client.get("/api/results?page=1")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["page"] == 1
    assert data["total_pages"] >= 1
    assert "results" in data


def test_pagination_page_param(client):
    # With an empty DB, page 2 should return empty results
    resp = client.get("/api/results?page=2")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["page"] == 2
    assert data["results"] == []
