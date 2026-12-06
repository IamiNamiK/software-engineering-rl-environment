"""Shared fixtures for the harness test suite."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pytest


def build_task(
    root: Path,
    task_id: str = "bug-fixing/sample-task",
    **overrides: object,
) -> Path:
    """Create a minimal but valid task directory below ``root``."""
    category, slug = task_id.split("/")
    directory = root / category / slug
    (directory / "repo").mkdir(parents=True, exist_ok=True)
    (directory / "repo" / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
    (directory / "hidden_tests").mkdir(exist_ok=True)
    (directory / "hidden_tests" / "test_sample.py").write_text(
        "def test_ok():\n    assert True\n", encoding="utf-8"
    )
    (directory / "golden").mkdir(exist_ok=True)
    (directory / "golden" / "module.py").write_text("VALUE = 2\n", encoding="utf-8")
    (directory / "README.md").write_text("# Sample task\n", encoding="utf-8")

    document = {
        "id": task_id,
        "version": 1,
        "title": "Sample task",
        "category": category,
        "difficulty": "easy",
        "language": "python",
        "summary": "A sample task used by the harness test suite.",
        "timeouts": {"evaluation_seconds": 60},
        "limits": {"memory_mb": 256, "cpus": 1.0},
        "test_command": "python -m pytest -q _hidden_tests",
        "benchmark_command": None,
        "reward": {
            "strategy": "correctness",
            "correctness_weight": 1.0,
            "performance_weight": 0.0,
            "budget_seconds": None,
        },
        "forbidden_paths": ["_hidden_tests/**"],
    }
    document.update(overrides)
    (directory / "task.json").write_text(json.dumps(document), encoding="utf-8")
    return directory


@pytest.fixture()
def task_root(tmp_path: Path) -> Path:
    root = tmp_path / "tasks"
    build_task(root)
    return root
