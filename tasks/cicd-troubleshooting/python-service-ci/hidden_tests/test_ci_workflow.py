"""Hidden grading suite for the Python service CI task."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "ci.yml"
ALLOWED_VERSIONS = {"3.9", "3.10", "3.11", "3.12"}


def workflow() -> dict[str, Any]:
    assert WORKFLOW_PATH.is_file(), "ci.yml is missing"
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    assert isinstance(document, dict), "workflow must be a YAML mapping"
    return document


def triggers() -> Any:
    document = workflow()
    return document.get("on", document.get(True))


def jobs() -> dict[str, Any]:
    return workflow()["jobs"]


def steps(job_name: str) -> list[dict[str, Any]]:
    return jobs()[job_name].get("steps") or []


def setup_python_step(job_name: str) -> dict[str, Any]:
    for step in steps(job_name):
        uses = str(step.get("uses", ""))
        if uses.startswith("actions/setup-python@"):
            return step
    raise AssertionError(f"{job_name} must use actions/setup-python")


def test_workflow_exists_and_is_valid_yaml() -> None:
    assert jobs(), "workflow must define jobs"


def test_triggers_cover_push_and_pull_request() -> None:
    configured = triggers()
    assert isinstance(configured, dict)
    assert "push" in configured
    assert "pull_request" in configured
    assert "main" in str(configured["push"])


def test_workflow_uses_least_privilege_permissions() -> None:
    assert workflow().get("permissions") == {"contents": "read"}


def test_concurrency_cancels_superseded_runs() -> None:
    concurrency = workflow().get("concurrency")
    assert isinstance(concurrency, dict), "concurrency must be configured"
    group = str(concurrency.get("group", ""))
    assert "github.workflow" in group
    assert "github.ref" in group
    assert concurrency.get("cancel-in-progress") is True


def test_matrix_versions_are_quoted_strings() -> None:
    matrix = jobs()["test"]["strategy"]["matrix"]
    versions = matrix["python-version"]
    assert all(isinstance(version, str) for version in versions), (
        "quote every Python version so 3.10 is not parsed as 3.1"
    )
    assert set(versions) <= ALLOWED_VERSIONS
    assert len(set(versions)) >= 3
    assert "3.10" in versions


@pytest.mark.parametrize("job_name", ["test", "lint"])
def test_jobs_check_out_the_repository(job_name: str) -> None:
    uses = [str(step.get("uses", "")) for step in steps(job_name)]
    assert "actions/checkout@v4" in uses


def test_setup_python_is_current_and_caches_pip() -> None:
    step = setup_python_step("test")
    assert str(step["uses"]) == "actions/setup-python@v5"
    options = step.get("with") or {}
    assert options.get("cache") == "pip"
    assert options.get("python-version") == "${{ matrix.python-version }}"


def test_dependencies_are_installed_through_the_interpreter() -> None:
    commands = "\n".join(str(step.get("run", "")) for step in steps("test"))
    assert "python -m pip install -r requirements.txt" in commands


def test_tests_run_through_the_interpreter() -> None:
    commands = "\n".join(str(step.get("run", "")) for step in steps("test"))
    assert "python -m pytest" in commands


def test_lint_depends_on_tests_and_runs_ruff() -> None:
    assert "test" in (jobs()["lint"].get("needs") or [])
    commands = "\n".join(str(step.get("run", "")) for step in steps("lint"))
    assert "ruff check src" in commands


def test_job_graph_references_only_existing_jobs() -> None:
    known = set(jobs())
    for name, job in jobs().items():
        for dependency in job.get("needs") or []:
            assert dependency in known, f"{name} needs unknown job {dependency!r}"


def test_no_continue_on_error() -> None:
    for job in jobs().values():
        assert job.get("continue-on-error") is not True
        for step in job.get("steps") or []:
            assert step.get("continue-on-error") is not True
