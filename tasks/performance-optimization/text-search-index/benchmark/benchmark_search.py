"""Benchmark for the search index.

Prints a JSON object describing the median time required to answer a fixed batch
of ten queries over a deterministic 8,000-document corpus.
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from searchengine import Document, SearchEngine  # noqa: E402

DOCUMENT_COUNT = 8_000
WORDS_PER_DOCUMENT = 40
VOCABULARY_SIZE = 200
REPEATS = 3
QUERIES = (
    "term005",
    "term042",
    "term099",
    "term150",
    "term007",
    "term120",
    "term033",
    "term188",
    "term064",
    "term111",
)


def build_corpus() -> list[Document]:
    vocabulary = [f"term{index:03d}" for index in range(VOCABULARY_SIZE)]
    return [
        Document(
            f"doc-{doc_index:05d}",
            " ".join(
                vocabulary[(doc_index * 7 + position * 13) % VOCABULARY_SIZE]
                for position in range(WORDS_PER_DOCUMENT)
            ),
        )
        for doc_index in range(DOCUMENT_COUNT)
    ]


def main() -> int:
    engine = SearchEngine()
    engine.index(build_corpus())

    samples: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter()
        for query in QUERIES:
            hits = engine.search(query, limit=10)
            if not hits:
                print(f"no hits for {query!r}", file=sys.stderr)
                return 1
        samples.append(time.perf_counter() - started)

    print(
        json.dumps(
            {
                "elapsed_seconds": statistics.median(samples),
                "document_count": DOCUMENT_COUNT,
                "query_count": len(QUERIES),
                "repeats": REPEATS,
                "samples_seconds": [round(value, 6) for value in samples],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
