# Build an inverted index for ranked search

`searchengine.SearchEngine` stores documents and answers term queries. The shipped
implementation re-tokenizes every document on every query, so query latency grows
linearly with corpus size. The public behavior is already correct; please make it
fast without changing what it returns.

## Requirements

```python
from searchengine import Document, SearchEngine, SearchHit, tokenize

engine = SearchEngine()
engine.index([Document("doc-1", "deploy the service")])
engine.search("deploy service", limit=5)  # -> [SearchHit("doc-1", 2)]
```

### Tokenization

- Lowercase the text and split on any character that is not an ASCII letter or digit.
- Keep numeric tokens (`v2.1` becomes `v2`, `1`).
- No stemming, no stop words, no synonym expansion.
- `tokenize` raises `TypeError` for non-string input.

### Indexing

- `index(documents)` replaces the corpus. It accepts any iterable of `Document`.
- `Document` has `doc_id: str` and `text: str`.
- Raise `TypeError` for non-`Document` values or non-string `text`.
- Raise `ValueError` for an empty/blank `doc_id` or a duplicate `doc_id` within the
  same batch. A failed `index()` call must leave the previous corpus searchable.
- `document_count` returns the number of indexed documents.

### Search

- `search(query, limit=10)` returns up to `limit` `SearchHit(doc_id, score)` objects.
- A document matches only when it contains **every distinct query term** (AND).
- `score` is the sum of the occurrence counts of each **distinct** query term. A term
  repeated in the query is counted once.
- Order results by score descending, then `doc_id` ascending.
- An empty or punctuation-only query returns `[]`.
- Return `[]` when no document matches.
- Raise `TypeError` for non-string queries and `ValueError` when `limit` is not a
  positive integer. Booleans are not valid limits.
- Repeated `search` calls must not mutate the index or its results.

## Performance requirement

The grading benchmark indexes 8,000 documents and runs 10 queries. The median total
runtime for the queries must stay within the task budget of 150 ms. The hidden suite
also enforces a median per-query latency below 100 ms on the same corpus. The reference
implementation answers each query in roughly one millisecond.

## Constraints

- Python 3.10+ standard library only.
- Keep `from searchengine import Document, SearchEngine, SearchHit, tokenize` working.
- Ranking and matching semantics are fixed; only the execution strategy may change.
