"""Scheduler module for automated job searches using APScheduler."""

import json
import logging
import os
import re
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


def load_presets() -> dict:
    """Load search presets from config/search_presets.json.

    Returns:
        The parsed JSON config, or a dict with empty lists/defaults on error.
    """
    config_path = os.path.join(os.path.dirname(__file__), "config", "search_presets.json")
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        logger.exception("Failed to load search presets from %s", config_path)
        return {"scheduled_searches": [], "notifications": {}}


def parse_schedule(schedule_str: str) -> Optional[dict]:
    """Parse a human-readable schedule string into APScheduler trigger kwargs.

    Supported formats:
        - "every N hours"
        - "every N minutes"
        - "daily at HH:MM"

    Returns:
        Dict with 'trigger' key and trigger-specific kwargs, or None if unparseable.
    """
    s = schedule_str.strip().lower()

    # "every N hours" or "every N minutes"
    match = re.match(r"every\s+(\d+)\s+(hours?|minutes?)", s)
    if match:
        value = int(match.group(1))
        unit = match.group(2)
        if unit.startswith("hour"):
            return {"trigger": "interval", "hours": value}
        else:
            return {"trigger": "interval", "minutes": value}

    # "daily at HH:MM"
    match = re.match(r"daily\s+at\s+(\d{1,2}):(\d{2})", s)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2))
        return {"trigger": "cron", "hour": hour, "minute": minute}

    logger.warning("Could not parse schedule string: %r", schedule_str)
    return None


def run_scheduled_search(
    preset: dict,
    conn: Any,
    blocklist: list[str],
    industries: dict,
    target_industries: list[str],
    run_pipeline_fn: Callable,
    notify_fn: Optional[Callable] = None,
) -> None:
    """Execute a single scheduled search preset.

    Args:
        preset: Dict with 'name', 'query', 'location' keys.
        conn: SQLite connection.
        blocklist: Loaded blocklist.
        industries: Loaded industries config.
        target_industries: List of target industry keys.
        run_pipeline_fn: The search pipeline function to call.
        notify_fn: Optional callback(preset_name, new_count, results) for notifications.
    """
    from database.db import complete_scheduler_run, log_scheduler_run

    preset_name = preset.get("name", "unnamed")
    query = preset.get("query", "")
    location = preset.get("location", "")

    if not query:
        logger.warning("Skipping preset %r: empty query", preset_name)
        return

    run_id = log_scheduler_run(conn, preset_name, query, location)
    logger.info("Scheduler run #%d started: %s (query=%r, location=%r)",
                run_id, preset_name, query, location)

    try:
        result = run_pipeline_fn(query, location, conn, blocklist, industries, target_industries)
        new_count = result.get("new_count", 0)
        total = len(result.get("results", []))

        complete_scheduler_run(conn, run_id, new_count, total, "completed")
        logger.info("Scheduler run #%d completed: %d new, %d total", run_id, new_count, total)

        if new_count > 0 and notify_fn:
            notify_fn(preset_name, new_count, result.get("results", []))

    except Exception:
        logger.exception("Scheduler run #%d failed for preset %r", run_id, preset_name)
        complete_scheduler_run(conn, run_id, 0, 0, "failed")
