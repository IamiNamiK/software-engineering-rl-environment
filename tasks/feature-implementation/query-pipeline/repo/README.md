# querydsl

A small query language for in-memory reporting over mapping records.

```python
from querydsl import run_query

rows = run_query(records, "team == 'platform' | sort score desc | limit 5")
```

The package exposes three clause types: filter expressions joined with `and`/`or`,
`sort <field> [asc|desc]`, and `limit <n>`. Clauses are separated by `|` and evaluated
left to right. The parser and evaluator are not implemented yet.
