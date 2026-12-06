# Repair a Python service CI workflow

`.github/workflows/ci.yml` is supposed to test `src/service` on every push and pull
request, then lint it. The workflow currently has a broken job graph, silently
misparsed matrix versions, stale actions, and no least-privilege or cancellation setup.

Fix `.github/workflows/ci.yml` only. Do not change application code or dependency pins.

## Requirements

1. **Triggers**: `push` to `main` and `pull_request`.
2. **Least privilege**: workflow-level `permissions` with `contents: read`.
3. **Concurrency**: a workflow-level `concurrency` block whose `group` contains both
   `${{ github.workflow }}` and `${{ github.ref }}`, with `cancel-in-progress: true`.
4. **Test matrix**: at least three Python versions, written as **quoted strings**
   (`"3.9"`, `"3.10"`, `"3.11"`, `"3.12"`). Unquoted `3.10` is parsed as the number 3.1
   and is invalid.
5. **Actions**: `actions/checkout@v4`, `actions/setup-python@v5`. The test job enables
   pip caching for `requirements.txt`.
6. **Installation**: the test job upgrades pip and installs dependencies with
   `python -m pip install -r requirements.txt`.
7. **Test command**: `python -m pytest`.
8. **Lint job**: depends on the test job, checks out the repository, and runs
   `ruff check src`.
9. **Job graph**: every `needs` entry must reference an existing job. No cycles.
10. **No masking**: no job or step may set `continue-on-error: true`.

## Verification

The hidden suite parses the YAML and checks its structure. It does not execute the
workflow, so step names and formatting are free-form.
