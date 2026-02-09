import pytest
from unittest.mock import patch


@pytest.fixture
def client(tmp_path):
    import os
    os.environ["DB_PATH"] = str(tmp_path / "test.db")
    # Re-import to pick up test DB
    import importlib
    import app as app_module
    importlib.reload(app_module)
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as c:
        yield c


def test_index_loads(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"CloudSec" in resp.data


def test_search_requires_query(client):
    resp = client.post("/api/search", json={})
    assert resp.status_code == 400


def test_search_with_query(client):
    # Mock the scraper to avoid hitting real APIs in tests
    mock_results = [
        {"title": "Test Job", "company": "TestCo", "url": "https://x.com",
         "location": "Remote", "description": "A test", "_source": "test"}
    ]
    with patch("app.run_all_scrapers", return_value=(mock_results, [{"name": "test", "status": "ok", "count": 1}])):
        resp = client.post("/api/search", json={"query": "security"})
        assert resp.status_code == 200
        data = resp.get_json()
        assert "results" in data
        assert "sources" in data


def test_saved_empty(client):
    resp = client.get("/api/saved")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["total"] == 0


def test_results_empty(client):
    resp = client.get("/api/results")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "results" in data
    assert data["total_results"] == 0
