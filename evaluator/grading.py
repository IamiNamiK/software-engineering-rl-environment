"""Reward policy.

Correctness is the weighted pass rate over hidden test cases. Skipped tests are
counted as failures so that disabling tests can never improve a score. Tasks
that declare a performance weight additionally earn a capped fraction of
``budget_seconds / measured_seconds`` from the benchmark.
"""

from __future__ import annotations

from typing import Sequence

from evaluator.models import (
    BenchmarkResult,
    Grade,
    RewardStrategy,
    TaskSpec,
    TestCaseResult,
    TestSuiteResult,
)


def _normalized(value: float) -> float:
    return max(0.0, min(1.0, value))


def grade(
    spec: TaskSpec,
    suite: TestSuiteResult,
    *,
    benchmark: BenchmarkResult | None = None,
    violations: Sequence[str] = (),
) -> Grade:
    """Compute the reward decomposition for a single evaluation run."""
    cases: Sequence[TestCaseResult] = suite.cases
    reasons: list[str] = []

    if violations:
        reason = "submission modified protected paths: " + ", ".join(sorted(set(violations)))
        return Grade(score=0.0, correctness=0.0, performance=0.0, reasons=(reason,))

    if not cases:
        if suite.timed_out:
            detail = f"hidden tests timed out after {suite.duration_seconds:.1f}s"
        else:
            detail = f"hidden tests collected no cases (exit code {suite.exit_code})"
        stderr = suite.stderr_tail.strip()
        if stderr:
            detail = f"{detail}: {stderr.splitlines()[-1][:300]}"
        return Grade(
            score=0.0,
            correctness=0.0,
            performance=0.0 if spec.requires_benchmark else None,
            reasons=(detail,),
        )

    passed = sum(1 for case in cases if case.passed)
    correctness = passed / len(cases)
    failed_tests = tuple(case.node_id for case in cases if not case.passed)

    if failures := [case for case in cases if case.outcome == "error"]:
        reasons.append(f"{len(failures)} test case(s) raised an error while executing")
    if failures := [case for case in cases if case.outcome == "skipped"]:
        reasons.append(f"{len(failures)} test case(s) were skipped and count as failures")

    performance: float | None = None
    if spec.reward.strategy is RewardStrategy.CORRECTNESS_AND_PERFORMANCE:
        budget = spec.reward.budget_seconds or 0.0
        if benchmark is None:
            performance = 0.0
            reasons.append("performance weight is configured but no benchmark result exists")
        else:
            performance = _normalized(benchmark.ratio)
            reasons.append(
                f"benchmark {benchmark.elapsed_seconds:.4f}s against budget {budget:.4f}s"
            )
            if benchmark.elapsed_seconds > budget * 50:
                reasons.append("benchmark exceeded the budget by more than 50x")

    if suite.timed_out:
        performance = 0.0 if spec.requires_benchmark else None
        reasons.append("hidden test execution timed out; remaining cases were not graded")

    score = (
        spec.reward.correctness_weight * correctness
        + spec.reward.performance_weight * (performance or 0.0)
    )
    return Grade(
        score=round(_normalized(score), 4),
        correctness=round(correctness, 4),
        performance=None if performance is None else round(performance, 4),
        reasons=tuple(reasons),
        failed_tests=failed_tests,
    )
