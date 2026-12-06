# Evaluation protocol

## Stage 1: agent workspace

`python -m evaluator prepare --task <id> --output <dir>` produces the only view of the
task the agent receives:

```
<dir>/
├── TASK.md          # copy of the requirement document
├── .git/            # initial commit of the broken state
└── ...              # contents of repo/
```

The workspace contains no hidden tests, no golden solution, and no benchmark. The agent
is expected to modify the repository in place. Submissions are captured as a unified
diff:

```bash
git diff > submission.patch
```

Because the workspace is a git repository with exactly one commit, `git diff` captures
modified files only. Agents that create new files must stage them (`git add -N`) before
diffing, or the caller can submit a directory overlay instead (see below).

## Stage 2: grading workspace

`evaluate` performs the following, in order:

1. Create a temporary directory and copy `tasks/<id>/repo/` into it.
2. Apply the submission:
   - `--patch FILE`: `git apply -p1` inside the workspace. A rejected patch fails the run
     with `PatchError` and no score is produced.
   - `--solution DIR`: copy every file from `DIR` over the workspace, used for golden
     verification.
3. Check the diff's touched paths against `forbidden_paths`. A match records a policy
   violation and forces the score to `0.0`.
4. Copy `hidden_tests/` to `_hidden_tests/` and, when present, `benchmark/` to
   `_benchmark/`.
5. Run `<test_command> --junitxml=.eval/junit.xml` with `PYTHONPATH=<workspace>`,
   `PYTHONHASHSEED=0`, and the task's timeout, memory, and CPU limits.
6. Run the benchmark when the reward strategy requires one.
7. Parse the JUnit report, compute the reward, and emit `result.json` and `report.md`.

The workspace is deleted afterwards unless `--keep-workspace` is passed.

## Isolation

| Control | Local backend | Docker backend |
| --- | --- | --- |
| Network | host network (development only) | `--network none` |
| Filesystem | temporary directory | bind-mounted temporary directory |
| User | host user | image user |
| Capabilities | host user | `--cap-drop ALL` |
| Privilege escalation | n/a | `no-new-privileges` |
| Process limit | none | `--pids-limit 512` |
| Memory | observed | enforced (`--memory`, `--memory-swap`) |
| CPU | observed | enforced (`--cpus`) |
| Timeout | process group kill | container kill |

Use the local backend for development and the Docker backend for evaluation runs.

## Determinism

- `PYTHONHASHSEED=0` and `PYTHONDONTWRITEBYTECODE=1` are set for every run.
- `PYTEST_ADDOPTS` is removed so the host environment cannot change test selection.
- Benchmarks use fixed seeds and report a median over repeated runs.
- Task dependencies are pinned in `requirements.txt`; the container image pins its base.

Wall-clock performance on shared hardware is inherently noisy, so performance budgets are
set with at least a 10x margin over the reference solution.

## Failure semantics

| Situation | Outcome |
| --- | --- |
| Patch does not apply | `PatchError`, no result |
| Patch touches a protected path | result with `score = 0.0` and a violation |
| Hidden tests collect no cases | `score = 0.0`, reason recorded |
| Hidden tests time out | graded on collected cases, performance forced to `0.0` |
| Benchmark fails or times out | correctness-only score, benchmark error recorded |
| Benchmark metric missing | `BenchmarkError`, correctness-only score |
| Invalid task specification | `TaskValidationError`, task is not run |

## Submission formats

- **Patch** (preferred): unified diff produced by `git diff`. Paths are interpreted
  relative to the repository root. New files are supported.
- **Overlay directory**: a tree that replaces files in the repository. Used by
  `verify` for golden solutions and by callers that cannot produce diffs. Overlays are
  not subject to diff path parsing.

## Verification mode

`python -m evaluator verify` runs each task twice: once with `golden/` overlaid and once
untouched. The check passes when the golden run scores exactly `1.0` and the baseline
scores strictly lower. This is the guard against tasks that are trivially solved, tasks
whose tests do not discriminate, and regressions in the harness itself.
