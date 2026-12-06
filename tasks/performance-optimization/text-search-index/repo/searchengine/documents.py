"""Search data structures."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Document:
    """A unit of searchable text."""

    doc_id: str
    text: str


@dataclass(frozen=True, slots=True)
class SearchHit:
    """A scored search result."""

    doc_id: str
    score: int
