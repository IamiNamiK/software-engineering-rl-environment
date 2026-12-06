"""Hidden grading suite for the search index task."""

from __future__ import annotations

import statistics
import time

import pytest

from searchengine import Document, SearchEngine, SearchHit, tokenize

CORPUS = [
    Document("doc-a", "Deploy the service to production"),
    Document("doc-b", "Production deploy failed during rollout"),
    Document("doc-c", "Service rollout completed"),
    Document("doc-d", "Unrelated maintenance entry"),
]


def engine_with(documents) -> SearchEngine:
    engine = SearchEngine()
    engine.index(documents)
    return engine


def ids(hits: list[SearchHit]) -> list[str]:
    return [hit.doc_id for hit in hits]


def test_tokenize_lowercases_and_splits_on_punctuation() -> None:
    assert tokenize("Hello, WORLD!") == ["hello", "world"]


def test_tokenize_keeps_alphanumeric_tokens() -> None:
    assert tokenize("v2.1 build-42") == ["v2", "1", "build", "42"]


def test_tokenize_rejects_non_strings() -> None:
    with pytest.raises(TypeError):
        tokenize(None)  # type: ignore[arg-type]


def test_empty_engine_returns_no_hits() -> None:
    engine = SearchEngine()
    assert engine.document_count == 0
    assert engine.search("service") == []


def test_single_term_matches_with_term_frequency() -> None:
    assert engine_with(CORPUS).search("deploy") == [
        SearchHit("doc-a", 1),
        SearchHit("doc-b", 1),
    ]


def test_query_terms_are_combined_with_and() -> None:
    assert ids(engine_with(CORPUS).search("service rollout")) == ["doc-c"]
    assert ids(engine_with(CORPUS).search("production service")) == ["doc-a"]


def test_ranking_orders_by_score_then_identifier() -> None:
    engine = engine_with(
        [
            Document("d1", "cache miss cache"),
            Document("d2", "cache"),
            Document("d3", "cache cache cache"),
        ]
    )
    assert engine.search("cache") == [
        SearchHit("d3", 3),
        SearchHit("d1", 2),
        SearchHit("d2", 1),
    ]


def test_repeated_query_terms_are_counted_once() -> None:
    engine = engine_with([Document("d1", "cache cache")])
    assert engine.search("cache cache") == [SearchHit("d1", 2)]


def test_limit_truncates_ranked_results() -> None:
    engine = engine_with(
        [
            Document("d1", "cache cache cache"),
            Document("d2", "cache cache"),
            Document("d3", "cache"),
        ]
    )
    assert ids(engine.search("cache", limit=2)) == ["d1", "d2"]


def test_limit_validation() -> None:
    engine = engine_with(CORPUS)
    for invalid in (0, -1, True, "5"):
        with pytest.raises(ValueError):
            engine.search("deploy", limit=invalid)  # type: ignore[arg-type]


def test_query_validation() -> None:
    with pytest.raises(TypeError):
        engine_with(CORPUS).search(None)  # type: ignore[arg-type]


def test_empty_and_punctuation_only_queries() -> None:
    engine = engine_with(CORPUS)
    assert engine.search("") == []
    assert engine.search("   ") == []
    assert engine.search("!!! ---") == []


def test_unknown_terms_return_no_hits() -> None:
    assert engine_with(CORPUS).search("kubernetes") == []


def test_matching_is_case_insensitive() -> None:
    assert ids(engine_with(CORPUS).search("DEPLOY")) == ["doc-a", "doc-b"]


def test_no_stemming_is_applied() -> None:
    assert engine_with(CORPUS).search("deploys") == []


def test_duplicate_document_ids_are_rejected_and_state_is_preserved() -> None:
    engine = engine_with(CORPUS)
    with pytest.raises(ValueError):
        engine.index([Document("dup", "first"), Document("dup", "second")])
    assert engine.document_count == 4
    assert ids(engine.search("deploy")) == ["doc-a", "doc-b"]


def test_invalid_documents_are_rejected() -> None:
    engine = SearchEngine()
    with pytest.raises(TypeError):
        engine.index([{"doc_id": "x", "text": "y"}])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        engine.index([Document("   ", "blank identifier")])
    with pytest.raises(TypeError):
        engine.index([Document("x", None)])  # type: ignore[arg-type]


def test_reindexing_replaces_the_corpus() -> None:
    engine = engine_with(CORPUS)
    engine.index([Document("only", "deploy deploy")])
    assert engine.document_count == 1
    assert engine.search("service") == []
    assert engine.search("deploy") == [SearchHit("only", 2)]


def test_index_accepts_generators() -> None:
    engine = engine_with(iter(CORPUS))
    assert engine.document_count == 4


def test_repeated_searches_are_stable() -> None:
    engine = engine_with(CORPUS)
    first = engine.search("service")
    for _ in range(5):
        assert engine.search("service") == first


def test_query_latency_on_large_corpus() -> None:
    vocabulary = [f"term{index:03d}" for index in range(200)]
    documents = [
        Document(
            f"doc-{doc_index:05d}",
            " ".join(
                vocabulary[(doc_index * 7 + position * 13) % len(vocabulary)]
                for position in range(40)
            ),
        )
        for doc_index in range(8_000)
    ]

    engine = SearchEngine()
    started = time.perf_counter()
    engine.index(documents)
    build_seconds = time.perf_counter() - started
    assert build_seconds < 8.0, f"index build took {build_seconds:.2f}s"

    queries = (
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
    engine.search(queries[0])
    timings: list[float] = []
    for term in queries:
        started = time.perf_counter()
        hits = engine.search(term)
        timings.append(time.perf_counter() - started)
        assert hits, f"expected matches for {term!r}"

    median = statistics.median(timings)
    assert median < 0.1, f"median query latency {median * 1000:.1f} ms exceeds 100 ms"
