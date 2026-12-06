"""Health check aggregation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HealthStatus:
    """Aggregated health of every dependency."""

    status: str
    failed: tuple[str, ...]


def evaluate(checks: dict[str, bool]) -> HealthStatus:
    """Collapse dependency checks into a single status."""
    failed = tuple(sorted(name for name, healthy in checks.items() if not healthy))
    return HealthStatus(status="unhealthy" if failed else "healthy", failed=failed)
