"""Search implementation that scans the whole corpus per query."""

from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

from searchengine.documents import Document, SearchHit

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Split text into lowercase alphanumeric tokens."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return _TOKEN_PATTERN.findall(text.lower())


class SearchEngine:
    """A collection of documents with term-frequency ranking."""

    def __init__(self) -> None:
        self._documents: list[Document] = []

    @property
    def document_count(self) -> int:
        return len(self._documents)

    def index(self, documents: Iterable[Document]) -> None:
        staged: list[Document] = []
        seen: set[str] = set()
        for document in documents:
            if not isinstance(document, Document):
                raise TypeError(f"expected Document, received {type(document).__name__}")
            if not isinstance(document.doc_id, str) or not document.doc_id.strip():
                raise ValueError("document id must be a non-empty string")
            if not isinstance(document.text, str):
                raise TypeError("document text must be a string")
            if document.doc_id in seen:
                raise ValueError(f"duplicate document id: {document.doc_id!r}")
            seen.add(document.doc_id)
            staged.append(document)
        self._documents = staged

    def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        if not isinstance(query, str):
            raise TypeError("query must be a string")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")

        terms = sorted(set(tokenize(query)))
        if not terms:
            return []

        hits: list[SearchHit] = []
        for document in self._documents:
            counts = Counter(tokenize(document.text))
            if not all(term in counts for term in terms):
                continue
            score = sum(counts[term] for term in terms)
            hits.append(SearchHit(doc_id=document.doc_id, score=score))

        hits.sort(key=lambda hit: (-hit.score, hit.doc_id))
        return hits[:limit]
