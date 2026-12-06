"""Tests for the health aggregation."""

from service import evaluate


def test_healthy_when_every_check_passes() -> None:
    status = evaluate({"db": True, "cache": True})
    assert status.status == "healthy"
    assert status.failed == ()


def test_unhealthy_reports_sorted_failures() -> None:
    status = evaluate({"db": False, "cache": False, "queue": True})
    assert status.status == "unhealthy"
    assert status.failed == ("cache", "db")
