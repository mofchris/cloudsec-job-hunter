import os
import sqlite3
import sys

import pytest

# Ensure project root is on sys.path so imports like `from filters.x import y` work
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture
def temp_db(tmp_path):
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    conn.row_factory = sqlite3.Row
    from database.db import init_database
    init_database(conn)
    yield conn
    conn.close()


@pytest.fixture
def blocklist():
    from filters.company_filter import load_blocklist
    return load_blocklist()


@pytest.fixture
def industries():
    from filters.industry_classifier import load_industries
    return load_industries()


@pytest.fixture
def sample_raw_jobs():
    return [
        {
            "title": "Cloud  Security   Engineer",
            "company": "SHELL",
            "location": "Remote (US)",
            "description": "<p>cloud security role</p>",
            "url": "https://test.com/1",
            "date_posted": "2026-02-07",
            "salary_min": 130000,
            "salary_max": 170000,
        },
        {
            "title": "Sr. Cloud Security Architect",
            "company": "Goldman Sachs, Inc.",
            "location": "New York, New York",
            "description": "Banking cybersecurity team",
            "url": "https://test.com/2",
            "date_posted": "2026-02-06",
            "salary_min": 160000,
            "salary_max": 200000,
        },
        {
            "title": "Cloud Security Engineer",
            "company": "CrowdStrike Holdings, Inc.",
            "location": "Austin, Texas",
            "description": "Cybersecurity vendor role",
            "url": "https://test.com/3",
            "date_posted": "2026-02-06",
            "salary_min": 140000,
            "salary_max": 175000,
        },
    ]
