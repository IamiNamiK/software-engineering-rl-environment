"""Leaderboard aggregation tests."""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "aggregate_results.py"
SPEC = importlib.util.spec_from_file_location("aggregate_results", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
aggregate = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = aggregate
SPEC.loader.exec_module(aggregate)


def write_result(
    root: Path,
    label: str,
    task_id: str,
    score: float,
    *,
    category: str = "bug-fixing",
    difficulty: str = "easy",
    generated_at: str = "2026-01-01T00:00:00+00:00",
    suffix: str = "",
    passed: int = 1,
    total: int = 1,
    performance: float | None = None,
) -> None:
    directory = root / f"{label}__{task_id.replace('/', '__')}{suffix}"
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "label": label,
        "task_id": task_id,
        "category": category,
        "difficulty": difficulty,
        "score": score,
        "correctness": score,
        "performance": performance,
        "summary": {"total_tests": total, "passed_tests": passed, "failed_tests": []},
        "generated_at": generated_at,
    }
    (directory / "result.json").write_text(json.dumps(payload), encoding="utf-8")


def summaries_for(root: Path):
    results = aggregate.load_results(root)
    latest = aggregate.latest_results(results)
    metadata = aggregate.task_metadata(latest)
    return aggregate.build_leaderboard(latest, metadata.keys(), metadata), metadata


def test_missing_tasks_are_penalized(tmp_path: Path) -> None:
    write_result(tmp_path, "thorough", "bug-fixing/a", 1.0)
    write_result(tmp_path, "thorough", "bug-fixing/b", 0.8, difficulty="hard")
    write_result(tmp_path, "cherry-picker", "bug-fixing/a", 1.0)

    summaries, _ = summaries_for(tmp_path)
    assert [summary.label for summary in summaries] == ["thorough", "cherry-picker"]
    assert summaries[0].adjusted_score == pytest.approx(0.9)
    assert summaries[0].coverage == pytest.approx(1.0)
    assert summaries[1].adjusted_score == pytest.approx(0.5)
    assert summaries[1].mean_score == pytest.approx(1.0)
    assert summaries[1].coverage == pytest.approx(0.5)


def test_latest_run_per_label_and_task_wins(tmp_path: Path) -> None:
    write_result(
        tmp_path,
        "agent-a",
        "bug-fixing/a",
        0.2,
        generated_at="2026-01-01T00:00:00+00:00",
        suffix="-old",
    )
    write_result(
        tmp_path,
        "agent-a",
        "bug-fixing/a",
        0.9,
        generated_at="2026-01-02T00:00:00+00:00",
        suffix="-new",
    )

    summaries, _ = summaries_for(tmp_path)
    assert len(summaries) == 1
    assert summaries[0].mean_score == pytest.approx(0.9)


def test_ties_share_a_rank(tmp_path: Path) -> None:
    write_result(tmp_path, "alpha", "bug-fixing/a", 1.0)
    write_result(tmp_path, "beta", "bug-fixing/a", 1.0)
    write_result(tmp_path, "gamma", "bug-fixing/a", 0.5)

    summaries, _ = summaries_for(tmp_path)
    assert [summary.rank for summary in summaries] == [1, 1, 3]


def test_category_scores_use_the_full_task_suite(tmp_path: Path) -> None:
    write_result(tmp_path, "agent-a", "bug-fixing/a", 1.0)
    write_result(
        tmp_path,
        "agent-a",
        "docker-debugging/b",
        0.0,
        category="docker-debugging",
        difficulty="medium",
    )
    write_result(
        tmp_path,
        "agent-b",
        "bug-fixing/a",
        1.0,
        category="bug-fixing",
    )

    summaries, _ = summaries_for(tmp_path)
    agent_b = next(summary for summary in summaries if summary.label == "agent-b")
    assert agent_b.category_scores["bug-fixing"] == pytest.approx(1.0)
    assert agent_b.category_scores["docker-debugging"] == pytest.approx(0.0)


def test_markdown_contains_ranking_matrix_and_definitions(tmp_path: Path, capsys) -> None:
    write_result(tmp_path, "agent-a", "bug-fixing/a", 1.0)
    write_result(tmp_path, "agent-b", "bug-fixing/a", 0.5)

    assert aggregate.main(["--results", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "# Agent Leaderboard" in output
    assert "## Overall ranking" in output
    assert "## Category scores" in output
    assert "## Per-task results" in output
    assert "| 1 | agent-a |" in output
    assert "Adjusted score counts a missing task" in output


def test_csv_output_has_ranked_rows(tmp_path: Path, capsys) -> None:
    write_result(tmp_path, "agent-a", "bug-fixing/a", 1.0, performance=0.5)
    write_result(tmp_path, "agent-b", "bug-fixing/a", 0.25)

    assert aggregate.main(["--results", str(tmp_path), "--format", "csv"]) == 0
    rows = list(csv.reader(io.StringIO(capsys.readouterr().out)))
    assert rows[0][:4] == ["rank", "label", "adjusted_score", "mean_score"]
    assert rows[1][0] == "1"
    assert rows[1][1] == "agent-a"
    assert rows[1][5] == "0.5000"
    assert rows[2][5] == ""


def test_reference_runs_are_excluded_by_default(tmp_path: Path, capsys) -> None:
    write_result(tmp_path, "golden", "bug-fixing/a", 1.0)
    write_result(tmp_path, "baseline", "bug-fixing/a", 0.1)
    write_result(tmp_path, "agent-a", "bug-fixing/a", 0.7)

    assert aggregate.main(["--results", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "agent-a" in output
    assert "| golden |" not in output
    assert "| baseline |" not in output


def test_include_reference_adds_them_back(tmp_path: Path, capsys) -> None:
    write_result(tmp_path, "golden", "bug-fixing/a", 1.0)
    write_result(tmp_path, "baseline", "bug-fixing/a", 0.1)

    assert aggregate.main(["--results", str(tmp_path), "--include-reference"]) == 0
    output = capsys.readouterr().out
    assert "| golden |" in output
    assert "| baseline |" in output


def test_only_reference_runs_without_the_flag_is_an_error(tmp_path: Path, capsys) -> None:
    write_result(tmp_path, "golden", "bug-fixing/a", 1.0)
    assert aggregate.main(["--results", str(tmp_path)]) == 1
    assert "--include-reference" in capsys.readouterr().err


def test_empty_results_directory_reports_an_error(tmp_path: Path) -> None:
    assert aggregate.main(["--results", str(tmp_path)]) == 1


def test_missing_directory_reports_a_usage_error(tmp_path: Path) -> None:
    assert aggregate.main(["--results", str(tmp_path / "absent")]) == 2


def test_legacy_results_without_label_are_grouped_as_unlabeled(tmp_path: Path) -> None:
    write_result(tmp_path, "unlabeled", "bug-fixing/a", 1.0)
    payload_path = next(tmp_path.rglob("result.json"))
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    payload.pop("label")
    payload_path.write_text(json.dumps(payload), encoding="utf-8")

    summaries, _ = summaries_for(tmp_path)
    assert [summary.label for summary in summaries] == ["unlabeled"]
