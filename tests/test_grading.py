"""Grading policy tests."""

from __future__ import annotations

from evaluator.grading import grade
from evaluator.models import (
    BenchmarkResult,
    TaskSpec,
    TestCaseResult,
    TestSuiteResult,
)


def make_spec(**reward: object) -> TaskSpec:
    document = {
        "id": "bug-fixing/sample",
        "version": 1,
        "title": "Sample",
        "category": "bug-fixing",
        "difficulty": "medium",
        "language": "python",
        "summary": "A sample task specification for grading tests.",
        "timeouts": {"evaluation_seconds": 60},
        "limits": {"memory_mb": 256, "cpus": 1.0},
        "test_command": "python -m pytest",
        "reward": {
            "strategy": "correctness",
            "correctness_weight": 1.0,
            "performance_weight": 0.0,
            "budget_seconds": None,
        },
    }
    document["reward"].update(reward)  # type: ignore[union-attr]
    return TaskSpec.from_mapping(document)


def suite(*outcomes: str, timed_out: bool = False) -> TestSuiteResult:
    cases = tuple(
        TestCaseResult(node_id=f"test_module::test_{index}", outcome=outcome, duration_seconds=0.1)
        for index, outcome in enumerate(outcomes)
    )
    return TestSuiteResult(
        command="python -m pytest",
        exit_code=0 if not timed_out else -1,
        timed_out=timed_out,
        duration_seconds=1.0,
        cases=cases,
    )


def test_full_pass_scores_one() -> None:
    result = grade(make_spec(), suite("passed", "passed"))
    assert result.score == 1.0
    assert result.correctness == 1.0
    assert result.performance is None
    assert result.failed_tests == ()


def test_partial_pass_is_proportional() -> None:
    result = grade(make_spec(), suite("passed", "failed", "passed", "failed"))
    assert result.correctness == 0.5
    assert result.score == 0.5
    assert len(result.failed_tests) == 2


def test_skipped_tests_count_as_failures() -> None:
    result = grade(make_spec(), suite("passed", "skipped"))
    assert result.correctness == 0.5
    assert any("skipped" in reason for reason in result.reasons)


def test_no_cases_scores_zero() -> None:
    result = grade(make_spec(), suite())
    assert result.score == 0.0
    assert any("collected no cases" in reason for reason in result.reasons)


def test_timeout_without_cases_is_reported() -> None:
    result = grade(make_spec(), suite(timed_out=True))
    assert result.score == 0.0
    assert any("timed out" in reason for reason in result.reasons)


def test_policy_violation_forces_zero() -> None:
    result = grade(
        make_spec(),
        suite("passed"),
        violations=["_hidden_tests/test_x.py"],
    )
    assert result.score == 0.0
    assert any("protected paths" in reason for reason in result.reasons)


def test_performance_bonus_under_budget() -> None:
    spec = make_spec(
        strategy="correctness_and_performance",
        correctness_weight=0.6,
        performance_weight=0.4,
        budget_seconds=1.0,
    )
    spec = TaskSpec.from_mapping(
        {
            "id": spec.id,
            "version": spec.version,
            "title": spec.title,
            "category": spec.category.value,
            "difficulty": spec.difficulty.value,
            "language": spec.language,
            "summary": spec.summary,
            "timeouts": {"evaluation_seconds": 60},
            "limits": {"memory_mb": 256, "cpus": 1.0},
            "test_command": spec.test_command,
            "benchmark_command": "python bench.py",
            "reward": {
                "strategy": "correctness_and_performance",
                "correctness_weight": 0.6,
                "performance_weight": 0.4,
                "budget_seconds": 1.0,
            },
        }
    )
    benchmark = BenchmarkResult(
        command="python bench.py",
        elapsed_seconds=0.25,
        budget_seconds=1.0,
    )
    result = grade(spec, suite("passed", "failed"), benchmark=benchmark)
    assert result.correctness == 0.5
    assert result.performance == 1.0
    assert result.score == 0.7


def test_performance_ratio_when_over_budget() -> None:
    spec = TaskSpec.from_mapping(
        {
            "id": "performance-optimization/sample",
            "version": 1,
            "title": "Sample",
            "category": "performance-optimization",
            "difficulty": "hard",
            "language": "python",
            "summary": "A sample performance task for grading tests.",
            "timeouts": {"evaluation_seconds": 60},
            "limits": {"memory_mb": 512, "cpus": 1.0},
            "test_command": "python -m pytest",
            "benchmark_command": "python bench.py",
            "reward": {
                "strategy": "correctness_and_performance",
                "correctness_weight": 0.5,
                "performance_weight": 0.5,
                "budget_seconds": 1.0,
            },
        }
    )
    benchmark = BenchmarkResult(
        command="python bench.py",
        elapsed_seconds=4.0,
        budget_seconds=1.0,
    )
    result = grade(spec, suite("passed"), benchmark=benchmark)
    assert result.performance == 0.25
    assert result.score == 0.625


def test_missing_benchmark_earns_no_performance_credit() -> None:
    spec = TaskSpec.from_mapping(
        {
            "id": "performance-optimization/sample",
            "version": 1,
            "title": "Sample",
            "category": "performance-optimization",
            "difficulty": "hard",
            "language": "python",
            "summary": "A sample performance task for grading tests.",
            "timeouts": {"evaluation_seconds": 60},
            "limits": {"memory_mb": 512, "cpus": 1.0},
            "test_command": "python -m pytest",
            "benchmark_command": "python bench.py",
            "reward": {
                "strategy": "correctness_and_performance",
                "correctness_weight": 0.5,
                "performance_weight": 0.5,
                "budget_seconds": 1.0,
            },
        }
    )
    result = grade(spec, suite("passed"))
    assert result.performance == 0.0
    assert result.score == 0.5
    assert any("no benchmark result" in reason for reason in result.reasons)
