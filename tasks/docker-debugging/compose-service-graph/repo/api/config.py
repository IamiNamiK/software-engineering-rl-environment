"""Runtime configuration for the API service."""

from __future__ import annotations

import os
from collections.abc import Mapping

REQUIRED_ENV = ("DATABASE_URL", "REDIS_URL")


def load_config(environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return validated configuration or fail with a precise message."""
    source = os.environ if environ is None else environ
    missing = [name for name in REQUIRED_ENV if not source.get(name)]
    if missing:
        raise RuntimeError(
            "missing required environment variables: " + ", ".join(missing)
        )
    return {
        "database_url": source["DATABASE_URL"],
        "redis_url": source["REDIS_URL"],
    }
