"""Tests for database schema migration from v1 to v2."""

import sqlite3

import pytest

from database.db import init_database


class TestSchemaMigration:
    """Test that v1 databases are properly migrated to v2."""

    def test_v1_to_v2_migration_preserves_data(self, tmp_path):
        db_path = str(tmp_path / "migration_test.db")
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row

        # Manually create a v1 schema
        conn.executescript("""
            CREATE TABLE jobs (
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

            CREATE TABLE search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                location TEXT,
                filters TEXT,
                result_count INTEGER,
                searched_at TEXT NOT NULL
            );

            CREATE TABLE blocklist (
                company_pattern TEXT PRIMARY KEY,
                added_at TEXT NOT NULL,
                reason TEXT
            );

            PRAGMA user_version = 1;
        """)

        # Insert some v1 data
        conn.execute(
            """INSERT INTO jobs (id, title, company, location, description, url, source,
               relevance_score, is_saved, is_applied, first_seen, last_seen)
               VALUES ('abc123', 'Cloud Eng', 'Shell', 'Remote', 'desc', 'https://x.com',
               'adzuna', 80, 1, 0, '2026-01-01', '2026-01-02')"""
        )
        conn.execute(
            "INSERT INTO search_history (query, location, filters, result_count, searched_at) "
            "VALUES ('cloud security', 'US', '{}', 10, '2026-01-01')"
        )
        conn.commit()

        # Verify it's v1
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        assert version == 1

        # Run init_database (should migrate to v2)
        init_database(conn)

        # Verify v2
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        assert version == 2

        # Verify new tables exist
        tables = [
            row[0] for row in
            conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        ]
        assert "app_state" in tables
        assert "scheduler_runs" in tables

        # Verify existing data preserved
        job = conn.execute("SELECT * FROM jobs WHERE id = 'abc123'").fetchone()
        assert job is not None
        assert job["title"] == "Cloud Eng"
        assert job["is_saved"] == 1

        search = conn.execute("SELECT * FROM search_history").fetchone()
        assert search is not None
        assert search["query"] == "cloud security"

        conn.close()
