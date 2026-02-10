"""Tests for the scheduler module: preset loading and schedule parsing."""

import json
import os

import pytest

from scheduler import load_presets, parse_schedule


class TestParseSchedule:
    """Tests for parse_schedule()."""

    def test_every_n_hours(self):
        result = parse_schedule("every 6 hours")
        assert result == {"trigger": "interval", "hours": 6}

    def test_every_1_hour(self):
        result = parse_schedule("every 1 hour")
        assert result == {"trigger": "interval", "hours": 1}

    def test_every_n_minutes(self):
        result = parse_schedule("every 30 minutes")
        assert result == {"trigger": "interval", "minutes": 30}

    def test_every_1_minute(self):
        result = parse_schedule("every 1 minute")
        assert result == {"trigger": "interval", "minutes": 1}

    def test_daily_at_time(self):
        result = parse_schedule("daily at 09:00")
        assert result == {"trigger": "cron", "hour": 9, "minute": 0}

    def test_case_insensitive(self):
        result = parse_schedule("Every 12 Hours")
        assert result == {"trigger": "interval", "hours": 12}

    def test_unparseable_returns_none(self):
        assert parse_schedule("weekly on mondays") is None
        assert parse_schedule("") is None
        assert parse_schedule("gibberish") is None


class TestLoadPresets:
    """Tests for load_presets()."""

    def test_missing_file_returns_empty(self, tmp_path, monkeypatch):
        # Point to a non-existent config directory
        monkeypatch.setattr("scheduler.os.path.dirname", lambda _: str(tmp_path))
        result = load_presets()
        assert result == {"scheduled_searches": [], "notifications": {}}

    def test_valid_file_loads(self, tmp_path, monkeypatch):
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        preset_file = config_dir / "search_presets.json"
        preset_data = {
            "scheduled_searches": [
                {"name": "Test", "query": "test", "location": "", "schedule": "every 1 hour", "enabled": True}
            ],
            "notifications": {"ntfy_topic": "test-topic"},
        }
        preset_file.write_text(json.dumps(preset_data), encoding="utf-8")

        # Monkeypatch dirname to return tmp_path so it looks for tmp_path/config/search_presets.json
        monkeypatch.setattr("scheduler.os.path.dirname", lambda _: str(tmp_path))
        result = load_presets()
        assert len(result["scheduled_searches"]) == 1
        assert result["scheduled_searches"][0]["name"] == "Test"
        assert result["notifications"]["ntfy_topic"] == "test-topic"
