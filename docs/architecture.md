# Architecture

The environment separates three concerns that are usually entangled in agent
benchmarks: the **task package**, the **sandbox**, and the **reward policy**.

```
                    +-----------------------------+
                    |        Task package         |
                    | task.json  README.md        |
                    | repo/  hidden_tests/        |
                    | golden/  benchmark/         |
                    +--------------+--------------+
                                   |
                         TaskRepository (loader.py)
                                   |
                                   v
+--------------+          +--------+---------+          +------------------+
|  CLI / API   | -------> |    Evaluator     | -------> |  Sandbox backend |
| cli.py       |          |    runner.py     |          |  sandbox.py      |
+--------------+          +----+--------+----+          +---------+--------+
                               |        |                        |
             patch.py ---------+        +--------- metrics.py    |
          (diff, overlay)                     report.py          |
                               |                                   |
                               v                                   v
                        grading.py  <---- junit.py         local process
                        (reward)          (test results)   or Docker
```

## Components

| Module | Responsibility |
| --- | --- |
| `evaluator/schema.py` | JSON Schema plus cross-field invariants for `task.json` |
| `evaluator/loader.py` | Discovery, layout verification, immutable `TaskSpec` construction |
| `evaluator/patch.py` | Unified-diff parsing, `git apply`, golden overlays, repository bootstrap |
| `evaluator/sandbox.py` | `local` and `docker` command backends with timeouts and limits |
| `evaluator/junit.py` | JUnit XML ingestion, independent of pytest plugins |
| `evaluator/metrics.py` | Benchmark execution and `elapsed_seconds` extraction |
| `evaluator/grading.py` | Correctness/performance reward decomposition |
| `evaluator/report.py` | Markdown report rendering |
| `evaluator/runner.py` | Staging, execution, verification, agent workspace preparation |
| `evaluator/cli.py` | `list`, `validate`, `evaluate`, `verify`, `prepare` commands |

## Run lifecycle

1. **Resolve** the task through `TaskRepository`, which validates the document and the
   directory layout before any code executes.
2. **Stage** a temporary directory from `repo/`. The agent's container is never reused.
3. **Replay** the submission: either a unified diff (`git apply`) or a golden overlay
   (file copy).
4. **Inject** `hidden_tests/` as `_hidden_tests/` and, for performance tasks,
   `benchmark/` as `_benchmark/`. Neither directory exists in the agent workspace.
5. **Execute** `test_command` with `--junitxml=.eval/junit.xml`, then the optional
   benchmark command, both with the task's timeout, memory, and CPU limits.
6. **Grade** from the JUnit records, the benchmark metric, and any policy violations.
7. **Report** a JSON record and a Markdown summary; delete the workspace unless the
   caller asked to keep it.

## Backends

`LocalBackend` runs commands with `shell=True` in the staged directory, resolves a
leading `python` token to the current interpreter, samples peak RSS of the whole process
tree through `psutil`, and kills the process group on timeout.

`DockerBackend` runs every command in a throwaway container:

```
docker run --rm --network none --cap-drop ALL --security-opt no-new-privileges \
  --pids-limit 512 --tmpfs /tmp:rw,size=256m \
  --memory <limit> --memory-swap <limit> --cpus <limit> \
  -v <workspace>:/workspace -w /workspace se-rl-env:latest bash -lc <command>
```

The image must already contain every runtime dependency, because the container has no
network access.

## Design decisions

- **Grading starts from `repo/`, not from the agent container.** Hidden tests and the
  harness are therefore immutable from the agent's point of view.
- **Tests are reported through JUnit XML.** That avoids parsing terminal output and
  removes any dependency on pytest plugins.
- **Reward is computed from records, not from the exit code.** A non-zero exit code with
  partial passing tests still earns partial credit; collection failures score zero.
- **Performance is opt-in.** Only tasks that declare a performance weight carry a
  benchmark, which keeps the rest of the suite deterministic and fast.
- **Static tasks are first-class.** Dockerfile, Compose, and workflow tasks are graded by
  parsing their artifacts, so they need no container runtime or network.
