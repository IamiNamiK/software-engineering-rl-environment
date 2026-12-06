"""Task loader and schema tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import build_task
from evaluator.errors import TaskNotFoundError, TaskValidationError
from evaluator.loader import TaskRepository
from evaluator.models import Category, Difficulty, RewardStrategy

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_discover_reads_task_specifications(task_root: Path) -> None:
    specs = TaskRepository(task_root).discover()
    assert [spec.id for spec in specs] == ["bug-fixing/sample-task"]
    spec = specs[0]
    assert spec.category is Category.BUG_FIXING
    assert spec.difficulty is Difficulty.EASY
    assert spec.reward.strategy is RewardStrategy.CORRECTNESS
    assert spec.slug == "sample-task"
    assert spec.name == "bug-fixing__sample-task"


def test_get_unknown_task_raises(task_root: Path) -> None:
    with pytest.raises(TaskNotFoundError):
        TaskRepository(task_root).get("bug-fixing/missing")


def test_validate_reports_a_clean_task(task_root: Path) -> None:
    reports = TaskRepository(task_root).validate()
    assert len(reports) == 1
    assert reports[0].ok


def test_validate_reports_missing_readme(task_root: Path) -> None:
    (task_root / "bug-fixing" / "sample-task" / "README.md").unlink()
    reports = TaskRepository(task_root).validate()
    assert not reports[0].ok
    assert any("README.md" in error for error in reports[0].errors)


def test_id_must_match_directory(task_root: Path) -> None:
    spec_path = task_root / "bug-fixing" / "sample-task" / "task.json"
    document = json.loads(spec_path.read_text(encoding="utf-8"))
    document["id"] = "bug-fixing/other-task"
    spec_path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(TaskValidationError):
        TaskRepository(task_root).get("bug-fixing/sample-task")


def test_id_category_must_match(task_root: Path) -> None:
    spec_path = task_root / "bug-fixing" / "sample-task" / "task.json"
    document = json.loads(spec_path.read_text(encoding="utf-8"))
    document["category"] = "code-refactoring"
    spec_path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(TaskValidationError):
        TaskRepository(task_root).get("bug-fixing/sample-task")


def test_reward_weights_must_sum_to_one(task_root: Path) -> None:
    spec_path = task_root / "bug-fixing" / "sample-task" / "task.json"
    document = json.loads(spec_path.read_text(encoding="utf-8"))
    document["reward"]["correctness_weight"] = 0.5
    spec_path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(TaskValidationError):
        TaskRepository(task_root).get("bug-fixing/sample-task")


def test_performance_strategy_requires_budget_and_benchmark(tmp_path: Path) -> None:
    root = tmp_path / "tasks"
    build_task(
        root,
        reward={
            "strategy": "correctness_and_performance",
            "correctness_weight": 0.6,
            "performance_weight": 0.4,
            "budget_seconds": None,
        },
    )
    with pytest.raises(TaskValidationError):
        TaskRepository(root).get("bug-fixing/sample-task")


def test_malformed_json_is_rejected(task_root: Path) -> None:
    spec_path = task_root / "bug-fixing" / "sample-task" / "task.json"
    spec_path.write_text("{not json", encoding="utf-8")
    with pytest.raises(TaskValidationError):
        TaskRepository(task_root).get("bug-fixing/sample-task")


def test_unknown_top_level_key_is_rejected(task_root: Path) -> None:
    spec_path = task_root / "bug-fixing" / "sample-task" / "task.json"
    document = json.loads(spec_path.read_text(encoding="utf-8"))
    document["custom_field"] = True
    spec_path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(TaskValidationError):
        TaskRepository(task_root).get("bug-fixing/sample-task")


def test_all_repository_tasks_are_valid() -> None:
    reports = TaskRepository(PROJECT_ROOT / "tasks").validate()
    assert len(reports) == 12
    failures = {report.task_id: report.errors for report in reports if not report.ok}
    assert failures == {}


def test_repository_covers_every_category_and_difficulty() -> None:
    specs = TaskRepository(PROJECT_ROOT / "tasks").discover()
    assert len(specs) == 12
    for category in Category:
        assert sum(1 for spec in specs if spec.category is category) == 2
    assert {spec.difficulty for spec in specs} == {
        Difficulty.EASY,
        Difficulty.MEDIUM,
        Difficulty.HARD,
    }
