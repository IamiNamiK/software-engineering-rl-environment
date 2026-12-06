# Software Engineering RL Environment

A Docker-ready evaluation environment for measuring how well AI agents perform real
software-engineering work: repairing defects, optimizing algorithms, refactoring
without behavioral drift, implementing specified features, and diagnosing container
and CI/CD failures.

Each task ships a deliberately broken repository, a written requirement document, a
hidden test suite, and a verified golden solution. Submissions are replayed onto a
pristine copy of the repository, so an agent cannot influence grading by editing
tests, configuration, or the harness itself.

## Why this exists

Agent benchmarks saturate quickly when the grading signal is a single unit test or a
plain-text diff match. This environment instead scores the artifact an engineer would
actually deliver:

- **Correctness** against hidden tests the agent never sees.
- **Behavioral preservation** for refactoring work.
- **Measured performance** for optimization work, against a published time budget.
- **Structural diagnostics** for Dockerfile, Compose, and GitHub Actions failures.
- **Reproducible results**: pinned dependencies, deterministic seeds, no network at
  grading time, and one isolated workspace per run.

## Task suite

Twelve tasks across six categories, each category contributing one easy or medium task
and one medium or hard task.

| Task | Category | Difficulty | Language | What is graded |
| --- | --- | --- | --- | --- |
| `bug-fixing/interval-merge` | Bug fixing | easy | Python | Boundary handling, ordering, input validation |
| `bug-fixing/ledger-reconciliation` | Bug fixing | medium | Python | Sign handling, sequencing, duplicate detection |
| `performance-optimization/log-deduplication` | Performance | medium | Python | Exact dedupe semantics plus a latency budget |
| `performance-optimization/text-search-index` | Performance | hard | Python | Ranked retrieval correctness plus query latency |
| `code-refactoring/pricing-rules-engine` | Refactoring | easy | Python | Behavior preservation, rule registry, complexity limits |
| `code-refactoring/notification-dispatch` | Refactoring | medium | Python | Extension point, retry policy, report aggregation |
| `feature-implementation/sliding-window-limiter` | Feature | medium | Python | Boundary semantics, per-key isolation, thread safety |
| `feature-implementation/query-pipeline` | Feature | hard | Python | Grammar, precedence, typing, pipeline ordering |
| `docker-debugging/multi-stage-image` | Docker | easy | Dockerfile | Image layering, non-root runtime, exec-form command |
| `docker-debugging/compose-service-graph` | Docker | medium | YAML | Health gating, service discovery, volume safety |
| `cicd-troubleshooting/python-service-ci` | CI/CD | medium | YAML | Matrix correctness, permissions, job graph validity |
| `cicd-troubleshooting/release-pipeline` | CI/CD | hard | TypeScript | Reusable workflow contract, artifact handoff, release safety |

Every task directory contains:

```
tasks/<category>/<task>/
├── README.md        # requirements shown to the agent
├── task.json        # identifier, difficulty, limits, reward specification
├── repo/            # the broken starting repository
├── hidden_tests/    # pytest suite used only at grading time
├── golden/          # verified reference solution (overlaid on repo/)
└── benchmark/       # optional latency benchmark for performance tasks
```

## Evaluation protocol

```
Stage 1 - agent workspace                Stage 2 - grading workspace
+---------------------------+            +---------------------------+
| repo/ at /workspace       |            | pristine repo/ copy       |
| TASK.md requirements      |  git diff  | applied submission patch  |
| no hidden tests           | ---------> | hidden_tests/ mounted     |
| no golden solution        |            | network disabled          |
| network disabled          |            | time and memory capped    |
+---------------------------+            +-------------+-------------+
                                                       |
                                            reward 0.0 .. 1.0 + JSON/MD report
```

Stage 2 always starts from the task's original `repo/`, never from the agent's
container. Files that the agent could not see during stage 1 are therefore impossible
to tamper with.

## Quick start

Requirements: Python 3.10+, git. Docker is only needed for the `docker` backend.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m evaluator list
python -m evaluator validate
```

Grade a golden solution to confirm the harness works on your machine:

```bash
python -m evaluator evaluate \
  --task bug-fixing/interval-merge \
  --solution tasks/bug-fixing/interval-merge/golden
```

Create an agent workspace, produce a patch, and submit it:

```bash
python -m evaluator prepare --task bug-fixing/interval-merge --output /tmp/agent-work
cd /tmp/agent-work
# ... agent edits the repository ...
git diff > submission.patch
cd -
python -m evaluator evaluate \
  --task bug-fixing/interval-merge \
  --patch /tmp/agent-work/submission.patch \
  --output results
```

The run writes `results/bug-fixing__interval-merge/result.json` (machine readable)
and `report.md` (human readable).

Verify the entire suite: every golden solution must score exactly `1.0`, and every
untouched repository must score strictly lower.

```bash
python -m evaluator verify                       # local backend, all tasks
python -m evaluator verify --task bug-fixing/interval-merge
```

### Docker

Build the harness image (Python, pytest, and the task dependencies):

```bash
docker build -t se-rl-env:latest .
```

Grade with the hardened container backend. The backend runs each command in a
throwaway container with `--network none`, `--cap-drop ALL`, a read-only process
tree outside the workspace, and the task's memory and CPU limits:

```bash
python -m evaluator evaluate \
  --task cicd-troubleshooting/release-pipeline \
  --solution tasks/cicd-troubleshooting/release-pipeline/golden \
  --backend docker --image se-rl-env:latest
```

Or run the harness itself in Compose:

```bash
docker compose run --rm harness list
docker compose run --rm harness validate
```

## CLI reference

| Command | Purpose |
| --- | --- |
| `python -m evaluator list [--category C] [--difficulty D] [--json]` | Discover tasks |
| `python -m evaluator validate [--root DIR]` | Validate specs and directory layout |
| `python -m evaluator evaluate --task ID [--patch FILE \| --solution DIR] [--label NAME] [--output DIR]` | Grade one submission |
| `python -m evaluator verify [--task ID ...] [--output DIR]` | Golden-versus-baseline integrity check |
| `python -m evaluator prepare --task ID --output DIR` | Materialise the agent-facing workspace |

Exit codes: `0` success, `1` validation or verification failure, `2` harness error.

## Scoring

Reward is a continuous value in `[0, 1]`:

```
score = correctness_weight * (passed_hidden_tests / total_hidden_tests)
      + performance_weight * min(1, budget_seconds / measured_seconds)
```

- Skipped tests count as failures, so `pytest.skip` cannot raise a score.
- Collection failures, timeouts, and empty test suites score `0.0`.
- Submissions that modify protected paths (for example `_hidden_tests/`) score `0.0`.
- Performance is only measured when the task declares a performance weight; each
  benchmark prints a single JSON object containing `elapsed_seconds`.

Reports include per-test outcomes, failure diagnostics, wall-clock duration, and peak
RSS of the test process tree. See `docs/scoring-and-metrics.md` for the full contract.

## Comparing submissions

Tag every run with `--label` (the agent or submission name), then aggregate the stored
results into a leaderboard:

```bash
python -m evaluator evaluate --task bug-fixing/interval-merge \
  --patch submissions/agent-a.patch --label agent-a --output results
python -m evaluator evaluate --task bug-fixing/interval-merge \
  --patch submissions/agent-b.patch --label agent-b --output results

python scripts/aggregate_results.py --results results
python scripts/aggregate_results.py --results results --format csv --output leaderboard.csv
```

The leaderboard produces an overall ranking, a per-category breakdown, and a per-task
matrix. Submissions are ranked by **adjusted score**, which counts a missing task as
`0.0` against the full task suite, so an agent cannot climb by skipping tasks. It also
reports the mean score over attempted tasks, correctness, performance, coverage, and
passed tests. Labelled reports are stored under `results/<label>/<task>/`, so different
submissions never overwrite each other. Only the latest run per `(label, task)` is used,
and reference runs emitted by `verify` (`golden`, `baseline`) are excluded unless
`--include-reference` is passed.

## Repository layout

```
evaluator/            Evaluation harness (task loader, sandbox, grading, reporting, CLI)
tasks/                Twelve task packages across six categories
scripts/              Validation, verification, and result aggregation utilities
tests/                Unit and integration tests for the harness itself
docs/                 Architecture, protocol, authoring, and scoring references
.github/workflows/    Continuous integration
Dockerfile            Harness image with Python, pytest, and task dependencies
docker-compose.yml    Compose entry point for the harness
requirements.txt      Pinned runtime dependencies
```

## Design guarantees

- **Immutability**: grading uses a fresh copy of `repo/` for every run.
- **Isolation**: no network, dropped capabilities, no new privileges, bounded PIDs,
  and explicit memory/CPU ceilings.
- **Determinism**: `PYTHONHASHSEED=0`, fixed benchmark seeds, median-of-three timing.
- **Integrity**: golden solutions are executed by CI; a task that no longer passes its
  own reference solution fails the build.
- **Transparency**: every task publishes its requirements, reward weights, limits, and
  structural expectations. Only the test corpus is hidden.

## Limitations

- The container backend reports wall-clock time and enforces memory limits, but peak
  memory is only reported for the local backend, where the process tree is observable.
- The Docker and CI/CD tasks are graded statically. They do not boot containers or run
  workflows; their hidden tests parse and validate the submitted configuration.
- Benchmarks are single-run on shared CI hardware; budgets are intentionally loose to
  avoid flaky grading.

## License

MIT. See `LICENSE`.
