# Implement a query pipeline over record mappings

The reporting service needs to filter, order, and truncate in-memory records without a
database. `querydsl.run_query` is declared but not implemented. Implement the language
below exactly; the hidden suite treats this document as the specification.

## Entry point

```python
from querydsl import run_query

rows = run_query(records, "status == 'open' | sort amount desc | limit 2")
```

`records` is any iterable of mapping objects. `run_query` returns a new `list` whose
elements are the original mapping objects, in the order produced by the pipeline. The
input iterable and its records must not be mutated.

## Grammar

```
pipeline     := clause ("|" clause)*
clause       := expression | sort_clause | limit_clause
sort_clause  := "sort" field ("asc" | "desc")?
limit_clause := "limit" non_negative_integer
expression   := term (("and" | "or") term)*
term         := field operator literal
operator     := "==" | "!=" | ">" | ">=" | "<" | "<=" | "contains"
field        := identifier ("." identifier)*
literal      := integer | decimal | quoted string | "true" | "false" | "null"
```

- Fields, operators, and literals are separated by whitespace.
- String literals use single or double quotes. Interior backslashes escape the next
  character. Quoted text is always a string: `name == "null"` compares to the string
  `"null"`, not to the null literal.
- Numbers are integers (`-3`, `42`) or decimals with a fractional part (`80.5`).
  Exponents and thousands separators are not supported.
- `and` binds tighter than `or`. Both are left-associative. Parentheses are not part of
  the language.
- Reserved words (`and`, `or`, `sort`, `limit`, `asc`, `desc`, `true`, `false`, `null`)
  cannot be used as field names or as unquoted string values.
- Clauses are separated by `|` and applied left to right. Multiple filter clauses are
  combined with AND.

## Field resolution

- A dotted field walks nested mappings: `owner.team` reads `record["owner"]["team"]`.
- A missing field, a missing intermediate mapping, or a non-mapping intermediate value
  resolves to a **missing** value. Missing values behave like `null` for equality.

## Comparison semantics

- `==` / `!=` compare equality. `null` matches only missing or `None` values; a missing
  value is not equal to any non-null literal, and `!=` against a non-null literal is
  `True` for a missing value.
- Ordering operators (`>`, `>=`, `<`, `<=`) support two numbers (integers and decimals
  compare numerically) or two strings (lexicographic). A missing or `None` value never
  matches an ordering comparison; it is filtered out rather than raising.
- `contains` requires a quoted string literal and a string field value; it performs a
  case-sensitive substring test. A missing field returns `False`.
- Booleans support only `==` and `!=`.
- Comparing incompatible types raises `QueryTypeError`: a number field against a string
  literal, a string field against a number literal, ordering a boolean, calling
  `contains` on a non-string field, and so on.

## Sorting

- `sort field` sorts ascending; `sort field desc` sorts descending. Ascending is the
  default.
- The sort is stable: equal keys keep their relative input order.
- Missing and `None` values always come last, for both directions.
- All non-null values must be either all numbers or all strings. Mixed or unsupported
  types raise `QueryTypeError`.

## Limits

- `limit n` keeps the first `n` records; `limit 0` returns an empty list.
- `n` must be a non-negative integer written without a sign.

## Errors

- `QuerySyntaxError` for a non-string query, an empty or whitespace-only query, empty
  clauses, unterminated strings, unknown or missing operators, missing literals,
  invalid field names, invalid literals, malformed `sort`/`limit` clauses, and negative
  limits.
- `QueryTypeError` for incompatible comparisons, invalid `contains` usage, sorting
  mixed types, and non-mapping records.

Error messages must name the failing clause index when the problem is inside a clause
(for example `clause 1: unsupported operator '=~'`).

## Examples

```python
rows = [
    {"id": 1, "name": "alpha", "amount": 120, "status": "open", "owner": {"team": "platform"}},
    {"id": 2, "name": "beta", "amount": 80.5, "status": "closed", "owner": {"team": "platform"}},
]

run_query(rows, "amount > 100")                        # [row 1]
run_query(rows, "status == 'closed' or amount > 100")  # [row 1, row 2]
run_query(rows, "owner.team == 'platform'")            # [row 1, row 2]
run_query(rows, "sort amount desc | limit 1")          # [row 1]
```

## Constraints

- Python 3.10+ standard library only.
- `from querydsl import run_query` must keep working.
- Exception classes live in `querydsl/errors.py` and must not be renamed.
