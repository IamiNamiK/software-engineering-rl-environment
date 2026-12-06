# Scoring and metrics

## Reward

```
correctness = passed_hidden_tests / total_hidden_tests
performance = min(1, budget_seconds / measured_seconds)        # performance tasks only
score       = correctness_weight * correctness
            + performance_weight * performance
```

- `score` is clamped to `[0, 1]` and rounded to four decimals.
- `correctness_weight + performance_weight == 1.0` is enforced by the schema.
- Tasks with the `correctness` strategy always report `performance = null`.

### Counterexamples and edge cases

| Case | Correctness | Performance | Score |
| --- | --- | --- | --- |
| 10/10 tests, no benchmark | 1.0 | null | 1.0 |
| 7/10 tests, benchmark at budget | 0.7 | 1.0 | 0.7 × cw + 1.0 × pw |
| 10/10 tests, 4x over budget | 1.0 | 0.25 | cw + 0.25 × pw |
| 1 skipped test out of 10 | 0.9 | — | 0.9 |
| Hidden tests collect nothing | 0.0 | 0.0 | 0.0 |
| Protected path modified | 0.0 | 0.0 | 0.0 |

Skipped tests count as failures. This is deliberate: otherwise an agent could disable a
failing test and improve its reward.

A non-zero pytest exit code does not zero the score by itself. A test run that collects
some tests and fails others is graded on the collected cases, which allows partial
credit. Only "no cases collected" is a hard zero.

## Benchmark contract

The benchmark command runs after the hidden tests, with the same environment and limits.
It must print a single JSON object on stdout:

```json
{"elapsed_seconds": 0.0042, "entry_count": 2000, "repeats": 3}
```

`elapsed_seconds` must be a positive number. The last valid JSON object on stdout wins,
so progress output before the result is allowed. Any additional keys are preserved under
`benchmark.metrics` in the report.

If the benchmark fails, times out, or omits the metric, the run still produces a result:
correctness is graded normally, performance is `0.0`, and the failure reason is recorded.

## Timing methodology

- Hidden test duration is the wall-clock time of the pytest process.
- Benchmark duration is whatever the benchmark script measures internally, usually a
  median over repeated runs with fixed seeds.
- Budgets should have at least a 10x margin over the reference solution to absorb CI
  noise. The shipped reference solutions run well under their budgets, typically by an
  order of magnitude or more.

## Memory

- The local backend samples resident memory of the test process tree every 50 ms and
  reports the peak in `peak_memory_mb`.
- The Docker backend enforces the memory limit (`--memory`, `--memory-swap`) but does not
  report a peak, because the container's cgroup peak is not read back. Reports show
  `peak_memory_mb: null` for Docker runs.
- Exceeding the limit in Docker usually appears as a non-zero exit code with no JUnit
  report, which scores `0.0`.

## Report schema

`result.json`:

```json
{
  "label": "agent-a",
  "task_id": "bug-fixing/interval-merge",
  "category": "bug-fixing",
  "difficulty": "easy",
  "spec_version": 1,
  "generated_at": "2026-01-01T00:00:00+00:00",
  "score": 1.0,
  "correctness": 1.0,
  "performance": null,
  "summary": {"total_tests": 14, "passed_tests": 14, "failed_tests": []},
  "reasons": [],
  "violations": [],
  "duration_seconds": 2.31,
  "peak_memory_mb": null,
  "tests": [
    {"node_id": "test_interval_merge.py::test_tidy_input", "outcome": "passed",
     "duration_seconds": 0.001, "message": null}
  ],
  "benchmark": null,
  "workspace": null
}
```

`report.md` contains the same data as tables plus failure diagnostics, and is intended for
human review. `label` defaults to `"unlabeled"` when `evaluate` is called without
`--label`.

## Leaderboard

`scripts/aggregate_results.py` groups stored results by `label` and ranks submissions:

- Only the latest run per `(label, task)` is used, ordered by `generated_at`.
- The task suite is every task id present in the results directory. This includes
  reference runs, so the denominator stays stable even when an agent skips a task.
- **Adjusted score** treats a missing task as `0.0` and averages over the whole suite.
  This is the ranking key, so skipping tasks cannot improve a rank.
- **Mean score** averages over attempted tasks only, and is reported alongside coverage
  (`attempted / suite size`).
- Category scores use the same missing-as-zero rule within each category.
- Ties share a rank (competition ranking: `1, 1, 3`).
- `golden` and `baseline` labels produced by `verify` are excluded unless
  `--include-reference` is passed.

Markdown output contains the overall ranking, category scores, and a submission-by-task
matrix (`n/a` marks a missing task). CSV output contains one row per submission with the
same metrics plus one column per category.

## Comparing runs

Only compare runs produced with the same task versions, backend, and image digest. The
`spec_version` field exists so that results can be invalidated when a task changes.
