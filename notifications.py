"""Push notifications via ntfy.sh for new job alerts."""

import logging

import httpx

logger = logging.getLogger(__name__)


def send_ntfy_notification(
    server: str,
    topic: str,
    preset_name: str,
    new_count: int,
    results: list[dict],
    min_relevance_score: int = 0,
) -> bool:
    """Send a push notification via ntfy.sh summarizing new jobs.

    Args:
        server: The ntfy server URL (e.g. "https://ntfy.sh").
        topic: The ntfy topic to publish to. Empty string disables notifications.
        preset_name: Name of the search preset that found these jobs.
        new_count: Total number of new jobs found.
        results: List of job dicts from the pipeline.
        min_relevance_score: Only include jobs above this score in the notification body.

    Returns:
        True if notification was sent successfully, False otherwise.
    """
    if not topic:
        return False

    if new_count == 0:
        return False

    # Filter to high-relevance jobs for the notification body
    top_jobs = [j for j in results if j.get("relevance_score", 0) >= min_relevance_score]
    top_jobs.sort(key=lambda j: j.get("relevance_score", 0), reverse=True)

    # Build notification body
    lines = []
    for job in top_jobs[:5]:
        score = job.get("relevance_score", 0)
        lines.append(f"[{score}] {job.get('title', '?')} @ {job.get('company', '?')}")

    if len(top_jobs) > 5:
        lines.append(f"...and {len(top_jobs) - 5} more")

    body = "\n".join(lines) if lines else f"{new_count} new jobs found"

    url = f"{server.rstrip('/')}/{topic}"
    title = f"{preset_name}: {new_count} new job(s)"

    try:
        resp = httpx.post(
            url,
            content=body,
            headers={
                "Title": title,
                "Priority": "default",
                "Tags": "briefcase",
            },
            timeout=10,
        )
        resp.raise_for_status()
        logger.info("Notification sent to %s: %s", topic, title)
        return True
    except Exception:
        logger.exception("Failed to send ntfy notification to %s", topic)
        return False
