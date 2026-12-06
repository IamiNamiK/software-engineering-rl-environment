"""Query pipeline entry point."""

from __future__ import annotations

from typing import Any, Iterable, Mapping


def run_query(records: Iterable[Mapping[str, Any]], query: str) -> list[Mapping[str, Any]]:
    """Run ``query`` over ``records`` and return the matching records."""
    raise NotImplementedError("querydsl.run_query is not implemented")
