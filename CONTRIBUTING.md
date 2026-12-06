# Contributing

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest tests
python scripts/validate_tasks.py
```

## Adding or changing a task

1. Create or edit the package under `tasks/<category>/<slug>/`.
2. Follow `docs/task-authoring.md`.
3. Run:

   ```bash
   python scripts/validate_tasks.py
   python -m evaluator verify --task <category>/<slug>
   ```

4. Confirm the baseline fails at least one hidden test and the golden solution scores
   exactly `1.0`.
5. If the task changes semantically, increment `version` in `task.json`.

## Changing the harness

- Keep `evaluator/` free of task identifiers.
- Add unit tests under `tests/` for parsing, grading, patch handling, and reporting.
- Preserve the JUnit-based result channel; do not add pytest plugins.
- Document behavioral changes in `docs/`.

## Continuous integration

The CI workflow runs the harness tests on Python 3.10-3.12, validates every task
specification, verifies golden and baseline scores for the whole suite, and builds the
container image. A task that fails its own verification fails the build.
