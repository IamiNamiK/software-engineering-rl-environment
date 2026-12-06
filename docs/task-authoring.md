# Authoring a task

## Layout

```
tasks/<category>/<slug>/
├── task.json
├── README.md            # requirements the agent reads
├── repo/                # broken starting state
├── hidden_tests/        # pytest modules, never shown to the agent
├── golden/              # files that replace repo/ files to reach score 1.0
└── benchmark/           # required when the reward strategy includes performance
```

`slug` is lower-kebab-case. The identifier must be exactly `<category>/<slug>`.

## `task.json` reference

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | `<category>/<slug>`, must match the directory |
| `version` | integer | increment when the task changes semantically |
| `title` | string | 3-120 characters |
| `category` | enum | one of the six categories |
| `difficulty` | enum | `easy`, `medium`, `hard` |
| `language` | enum | `python`, `dockerfile`, `yaml`, `typescript` |
| `summary` | string | 10-500 characters, describes the defect |
| `tags` | string[] | up to 12 unique tags |
| `timeouts.evaluation_seconds` | integer | 30-3600 |
| `timeouts.benchmark_seconds` | integer | optional, 15-3600 |
| `limits.memory_mb` | integer | 128-8192 |
| `limits.cpus` | number | 0-8 |
| `test_command` | string | must not include `--junitxml`; the runner appends it |
| `benchmark_command` | string or null | required for performance rewards |
| `reward.strategy` | enum | `correctness` or `correctness_and_performance` |
| `reward.correctness_weight` | number | weights must sum to 1.0 |
| `reward.performance_weight` | number | must be 0 for the correctness strategy |
| `reward.budget_seconds` | number or null | required for performance rewards |
| `forbidden_paths` | string[] | glob patterns that invalidate a submission |

## Requirement document

`README.md` is the contract. State the observable behavior, the error types, the exact
API, and any structural requirements the hidden suite enforces. Never mention hidden
test file names. Keep constraints explicit (language version, allowed dependencies,
public import paths).

## Hidden tests

- Put everything in `hidden_tests/`; the runner copies it to `_hidden_tests/`.
- Include a `conftest.py` that prepends the workspace root to `sys.path`:

  ```python
  REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
  ```

  The repository is one directory above `_hidden_tests/`.
- Test the artifact, not the implementation: public imports, observable behavior,
  configuration semantics. Structural checks are acceptable only when the requirement
  document names them (for example, a rule registry or a maximum function length).
- Do not rely on the network, wall-clock time, hostname, or files outside the workspace.
- Avoid flaky timing assertions except where the task is explicitly about latency, and
  keep at least a 10x margin over the reference solution.
- Skipped tests count as failures, so never use `pytest.skip` to express "not applicable".
- Give each test a descriptive name; node IDs appear in the report.

## Golden solution

`golden/` contains only the files that differ from `repo/`. Overlaying it must produce a
score of exactly `1.0`. Keep it readable: it is the reference an engineer would compare
against.

## Benchmarks

When `reward.strategy` is `correctness_and_performance`:

- `benchmark/` must exist in the task package.
- The benchmark script prints **one JSON object** whose `elapsed_seconds` field is a
  positive number. Additional metrics are allowed.
- Use fixed seeds, build inputs outside the timed region, and report a median of at least
  three runs.
- Choose a budget with a wide margin over the reference solution.

## Author checklist

1. `python scripts/validate_tasks.py` reports `OK` for the new task.
2. `python -m evaluator verify --task <id>` reports `PASS`.
3. The untouched repository fails at least one hidden test.
4. Every hidden test fails for a specific, documented requirement rather than an
   accident of implementation.
5. `repo/` contains no reference solution, no hidden test content, and no benchmark.

## Difficulty guidance

- **easy**: one localized defect or a single structural change; under 100 hidden test
  cases, no performance budget.
- **medium**: several interacting rules, validation, ordering, or an extension point;
  may include a benchmark.
- **hard**: a parser, a concurrency contract, a reusable workflow contract, or a
  performance target that requires an algorithmic change.
