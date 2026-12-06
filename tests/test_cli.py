"""CLI tests."""

from __future__ import annotations

import json
from pathlib import Path

from evaluator.cli import main

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TASKS = PROJECT_ROOT / "tasks"


def test_list_prints_every_task(capsys) -> None:
    assert main(["list", "--root", str(TASKS)]) == 0
    output = capsys.readouterr().out
    assert "bug-fixing/interval-merge" in output
    assert "12 task(s)" in output


def test_list_json_is_machine_readable(capsys) -> None:
    assert main(["list", "--root", str(TASKS), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 12
    assert {"id", "title", "category", "difficulty", "language", "reward"} <= set(payload[0])


def test_list_filters_by_category_and_difficulty(capsys) -> None:
    assert main(["list", "--root", str(TASKS), "--difficulty", "hard", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 3
    assert all(item["difficulty"] == "hard" for item in payload)


def test_validate_repository_tasks(capsys) -> None:
    assert main(["validate", "--root", str(TASKS)]) == 0
    output = capsys.readouterr().out
    assert "12/12 task(s) valid" in output


def test_unknown_task_returns_harness_error(tmp_path: Path, capsys) -> None:
    assert main(["evaluate", "--task", "bug-fixing/missing", "--root", str(TASKS)]) == 2
    assert "unknown task" in capsys.readouterr().err


def test_mutually_exclusive_sources_are_rejected() -> None:
    try:
        main([
            "evaluate",
            "--task",
            "bug-fixing/interval-merge",
            "--patch",
            "a.patch",
            "--solution",
            "b",
        ])
    except SystemExit as exc:
        assert exc.code == 2
    else:  # pragma: no cover - argparse always exits
        raise AssertionError("argparse should reject two submission sources")
