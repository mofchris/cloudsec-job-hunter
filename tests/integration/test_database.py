from database.db import upsert_job, get_all_jobs, get_saved_jobs, toggle_saved, get_job


def _make_job(**overrides):
    base = {
        "id": "test123",
        "title": "Cloud Security Engineer",
        "company": "Shell",
        "location": "Houston, TX",
        "description": "A test job",
        "url": "https://x.com",
        "source": "test",
        "date_posted": "2026-02-07",
        "salary_min": 150000,
        "salary_max": 180000,
        "job_type": "remote",
        "experience_level": "senior",
        "industry_tag": None,
        "relevance_score": 0,
    }
    base.update(overrides)
    return base


def test_insert_and_retrieve(temp_db):
    upsert_job(temp_db, _make_job())
    row = temp_db.execute("SELECT * FROM jobs WHERE id = 'test123'").fetchone()
    assert row is not None
    assert row["company"] == "Shell"
    assert row["title"] == "Cloud Security Engineer"


def test_upsert_updates_existing(temp_db):
    upsert_job(temp_db, _make_job(description="Short"))
    upsert_job(temp_db, _make_job(description="A much longer description with more info"))
    row = temp_db.execute("SELECT description FROM jobs WHERE id = 'test123'").fetchone()
    assert "longer" in row["description"]


def test_upsert_preserves_user_data(temp_db):
    upsert_job(temp_db, _make_job())
    toggle_saved(temp_db, "test123")
    upsert_job(temp_db, _make_job(description="Updated"))
    row = temp_db.execute("SELECT is_saved FROM jobs WHERE id = 'test123'").fetchone()
    assert row["is_saved"] == 1


def test_toggle_saved(temp_db):
    upsert_job(temp_db, _make_job())
    result = toggle_saved(temp_db, "test123")
    assert result is True
    row = temp_db.execute("SELECT is_saved FROM jobs WHERE id = 'test123'").fetchone()
    assert row["is_saved"] == 1
    result = toggle_saved(temp_db, "test123")
    assert result is False


def test_get_saved_jobs(temp_db):
    upsert_job(temp_db, _make_job(id="j1"))
    upsert_job(temp_db, _make_job(id="j2"))
    toggle_saved(temp_db, "j1")
    saved = get_saved_jobs(temp_db)
    assert len(saved) == 1
    assert saved[0]["id"] == "j1"


def test_get_all_jobs_pagination(temp_db):
    for i in range(5):
        upsert_job(temp_db, _make_job(id=f"job{i}"))
    page1 = get_all_jobs(temp_db, limit=2, offset=0)
    page2 = get_all_jobs(temp_db, limit=2, offset=2)
    assert len(page1) == 2
    assert len(page2) == 2
    assert page1[0]["id"] != page2[0]["id"]


def test_get_job_not_found(temp_db):
    assert get_job(temp_db, "nonexistent") is None
