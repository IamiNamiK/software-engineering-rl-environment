"""Report rendering tests."""

from __future__ import annotations

import json
from pathlib import Path

from evaluator.models import (
    BenchmarkResult,
    EvaluationResult,
    TestCaseResult,
)
from evaluator.report import render_markdown_report


def make_result(label: str | None = None) -> EvaluationResult:
    return EvaluationResult(
        task_id="bug-fixing/sample",
        label=label,
        category="bug-fixing",
        difficulty="easy",
        score=0.5,
        correctness=0.5,
        performance=None,
        tests=(
            TestCaseResult("test_mod::test_pass", "passed", 0.01),
            TestCaseResult("test_mod::test_fail", "failed", 0.02, "AssertionError: boom"),
        ),
        reasons=("1 test case(s) raised an error while executing",),
        duration_seconds=1.5,
        benchmark=BenchmarkResult("python bench.py", 0.2, 0.1),
        peak_memory_mb=42.5,
        spec_version=1,
        generated_at="2026-01-01T00:00:00+00:00",
    )


def test_default_label_is_unlabeled() -> None:
    assert make_result().to_dict()["label"] == "unlabeled"


def test_label_is_persisted_in_json_and_markdown(tmp_path: Path) -> None:
    json_path, markdown_path = make_result("agent-a").save(tmp_path)
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["label"] == "agent-a"
    assert "| Submission | agent-a |" in markdown_path.read_text(encoding="utf-8")


def test_labelled_results_do_not_collide(tmp_path: Path) -> None:
    json_a, _ = make_result("agent-a").save(tmp_path)
    json_b, _ = make_result("agent-b").save(tmp_path)
    assert json_a != json_b
    assert json_a.parent.name == json_b.parent.name == "bug-fixing__sample"
    assert {json_a.parent.parent.name, json_b.parent.parent.name} == {"agent-a", "agent-b"}


def test_markdown_contains_scores_and_failures() -> None:
    report = render_markdown_report(make_result())
    assert "# Evaluation Report - bug-fixing/sample" in report
    assert "0.5000" in report
    assert "test_mod::test_fail" in report
    assert "AssertionError: boom" in report
    assert "---" in report


def test_markdown_handles_missing_benchmark_and_tests() -> None:
    result = EvaluationResult(
        task_id="docker-debugging/sample",
        category="docker-debugging",
        difficulty="easy",
        score=0.0,
        correctness=0.0,
        performance=None,
        tests=(),
        reasons=("hidden tests collected no cases (exit code 2)",),
        duration_seconds=0.2,
    )
    report = render_markdown_report(result)
    assert "No test cases were collected." in report
    assert "hidden tests collected no cases" in report


def test_save_writes_json_and_markdown(tmp_path: Path) -> None:
    result = make_result()
    json_path, markdown_path = result.save(tmp_path)
    assert json_path.name == "result.json"
    assert markdown_path.name == "report.md"
    assert json_path.parent.name == "bug-fixing__sample"

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["task_id"] == "bug-fixing/sample"
    assert payload["score"] == 0.5
    assert payload["benchmark"]["ratio"] == 0.5
    assert len(payload["tests"]) == 2
    assert "Evaluation Report" in markdown_path.read_text(encoding="utf-8")
