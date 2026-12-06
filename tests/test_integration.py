"""End-to-end tests against the real task repository."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from evaluator.runner import Evaluator

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TASKS_ROOT = PROJECT_ROOT / "tasks"
requires_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is required")

FORBIDDEN_PATCH = """diff --git a/_hidden_tests/test_cheat.py b/_hidden_tests/test_cheat.py
new file mode 100644
index 0000000..e69de29
--- /dev/null
+++ b/_hidden_tests/test_cheat.py
@@ -0,0 +1 @@
+def test_cheat(): pass
"""


def make_evaluator(tmp_path: Path) -> Evaluator:
    return Evaluator(
        project_root=PROJECT_ROOT,
        backend="local",
        work_root=tmp_path / "work",
    )


@requires_git
def test_golden_solution_scores_one_and_baseline_scores_less(tmp_path: Path) -> None:
    evaluator = make_evaluator(tmp_path)
    outcomes = evaluator.verify(
        ["bug-fixing/interval-merge"],
        save_to=tmp_path / "reports",
    )
    assert len(outcomes) == 1
    outcome = outcomes[0]
    assert outcome.golden_score == 1.0
    assert outcome.baseline_score < 1.0
    assert outcome.passed, outcome.reasons
    assert (
        tmp_path / "reports" / "golden" / "bug-fixing__interval-merge" / "result.json"
    ).is_file()
    assert (
        tmp_path / "reports" / "baseline" / "bug-fixing__interval-merge" / "result.json"
    ).is_file()


@requires_git
def test_prepare_and_submit_a_patch(tmp_path: Path) -> None:
    evaluator = make_evaluator(tmp_path)
    workspace = evaluator.prepare("bug-fixing/interval-merge", tmp_path / "agent")
    assert (workspace / "TASK.md").is_file()
    assert (workspace / ".git").is_dir()

    golden = TASKS_ROOT / "bug-fixing" / "interval-merge" / "golden" / "intervalkit" / "merge.py"
    shutil.copy2(golden, workspace / "intervalkit" / "merge.py")

    diff = subprocess.run(
        ["git", "diff"],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    patch_path = tmp_path / "submission.patch"
    patch_path.write_text(diff, encoding="utf-8")

    result = evaluator.evaluate(
        "bug-fixing/interval-merge",
        patch_path=patch_path,
        save_to=tmp_path / "reports",
    )
    assert result.score == 1.0
    assert result.total_tests >= 10
    assert result.passed_tests == result.total_tests


@requires_git
def test_patch_touching_hidden_tests_scores_zero(tmp_path: Path) -> None:
    evaluator = make_evaluator(tmp_path)
    patch_path = tmp_path / "cheat.patch"
    patch_path.write_text(FORBIDDEN_PATCH, encoding="utf-8")

    result = evaluator.evaluate("bug-fixing/interval-merge", patch_path=patch_path)
    assert result.score == 0.0
    assert "_hidden_tests/test_cheat.py" in result.violations


def test_docker_task_accepts_the_golden_solution(tmp_path: Path) -> None:
    evaluator = make_evaluator(tmp_path)
    task_dir = TASKS_ROOT / "docker-debugging" / "multi-stage-image"
    result = evaluator.evaluate(
        "docker-debugging/multi-stage-image",
        solution_dir=task_dir / "golden",
    )
    assert result.score == 1.0
    assert result.total_tests >= 10


def test_compose_task_accepts_the_golden_solution(tmp_path: Path) -> None:
    evaluator = make_evaluator(tmp_path)
    result = evaluator.evaluate(
        "docker-debugging/compose-service-graph",
        solution_dir=TASKS_ROOT / "docker-debugging" / "compose-service-graph" / "golden",
    )
    assert result.score == 1.0
