"""Tests for the notifications module: ntfy.sh push notifications."""

from unittest.mock import MagicMock, patch

import pytest

from notifications import send_ntfy_notification


SAMPLE_RESULTS = [
    {"title": "Cloud Security Engineer", "company": "Shell", "relevance_score": 85},
    {"title": "Security Analyst", "company": "JPMorgan", "relevance_score": 72},
    {"title": "IT Support", "company": "Acme Corp", "relevance_score": 30},
]


class TestSendNtfyNotification:
    """Tests for send_ntfy_notification()."""

    def test_empty_topic_returns_false(self):
        result = send_ntfy_notification(
            server="https://ntfy.sh",
            topic="",
            preset_name="Test",
            new_count=5,
            results=SAMPLE_RESULTS,
        )
        assert result is False

    def test_zero_new_count_returns_false(self):
        result = send_ntfy_notification(
            server="https://ntfy.sh",
            topic="my-topic",
            preset_name="Test",
            new_count=0,
            results=SAMPLE_RESULTS,
        )
        assert result is False

    @patch("notifications.httpx.post")
    def test_successful_send_returns_true(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_post.return_value = mock_resp

        result = send_ntfy_notification(
            server="https://ntfy.sh",
            topic="my-topic",
            preset_name="Cloud Sec",
            new_count=3,
            results=SAMPLE_RESULTS,
        )
        assert result is True
        mock_post.assert_called_once()
        call_kwargs = mock_post.call_args
        assert "my-topic" in call_kwargs.args[0]

    @patch("notifications.httpx.post", side_effect=Exception("Connection refused"))
    def test_network_error_returns_false(self, mock_post):
        result = send_ntfy_notification(
            server="https://ntfy.sh",
            topic="my-topic",
            preset_name="Cloud Sec",
            new_count=3,
            results=SAMPLE_RESULTS,
        )
        assert result is False

    @patch("notifications.httpx.post")
    def test_min_relevance_score_filtering(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_post.return_value = mock_resp

        result = send_ntfy_notification(
            server="https://ntfy.sh",
            topic="my-topic",
            preset_name="Cloud Sec",
            new_count=3,
            results=SAMPLE_RESULTS,
            min_relevance_score=70,
        )
        assert result is True
        # Check notification body only contains jobs with score >= 70
        body = mock_post.call_args.kwargs.get("content", mock_post.call_args[1].get("content", ""))
        assert "Shell" in body
        assert "JPMorgan" in body
        assert "Acme Corp" not in body
