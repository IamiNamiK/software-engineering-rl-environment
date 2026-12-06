"""Reference solution: postings-based retrieval."""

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
    """A collection of documents backed by an inverted index."""

    def __init__(self) -> None:
        self._documents: dict[str, Document] = {}
        self._postings: dict[str, dict[str, int]] = {}

    @property
    def document_count(self) -> int:
        return len(self._documents)

    def index(self, documents: Iterable[Document]) -> None:
        staged_documents: dict[str, Document] = {}
        postings: dict[str, dict[str, int]] = {}

        for document in documents:
            self._validate(document, staged_documents)
            staged_documents[document.doc_id] = document
            for term, frequency in Counter(tokenize(document.text)).items():
                postings.setdefault(term, {})[document.doc_id] = frequency

        self._documents = staged_documents
        self._postings = postings

    @staticmethod
    def _validate(document: Document, staged: dict[str, Document]) -> None:
        if not isinstance(document, Document):
            raise TypeError(f"expected Document, received {type(document).__name__}")
        if not isinstance(document.doc_id, str) or not document.doc_id.strip():
            raise ValueError("document id must be a non-empty string")
        if not isinstance(document.text, str):
            raise TypeError("document text must be a string")
        if document.doc_id in staged:
            raise ValueError(f"duplicate document id: {document.doc_id!r}")

    def search(self, query: str, limit: int = 10) -> list[SearchHit]:
        if not isinstance(query, str):
            raise TypeError("query must be a string")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")

        terms = sorted(set(tokenize(query)))
        if not terms:
            return []

        candidates = set(self._documents)
        for term in terms:
            postings = self._postings.get(term)
            if not postings:
                return []
            candidates.intersection_update(postings)

        hits = [
            SearchHit(
                doc_id=doc_id,
                score=sum(self._postings[term][doc_id] for term in terms),
            )
            for doc_id in candidates
        ]
        hits.sort(key=lambda hit: (-hit.score, hit.doc_id))
        return hits[:limit]
