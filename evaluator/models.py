"""Typed domain models shared by every harness component."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Mapping


class Difficulty(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class Category(str, Enum):
    BUG_FIXING = "bug-fixing"
    PERFORMANCE_OPTIMIZATION = "performance-optimization"
    CODE_REFACTORING = "code-refactoring"
    FEATURE_IMPLEMENTATION = "feature-implementation"
    DOCKER_DEBUGGING = "docker-debugging"
    CICD_TROUBLESHOOTING = "cicd-troubleshooting"


class RewardStrategy(str, Enum):
    CORRECTNESS = "correctness"
    CORRECTNESS_AND_PERFORMANCE = "correctness_and_performance"


@dataclass(frozen=True)
class TimeoutSpec:
    """Wall-clock budgets for one evaluation run."""

    evaluation_seconds: int
    benchmark_seconds: int = 120

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "TimeoutSpec":
        return cls(
            evaluation_seconds=int(raw["evaluation_seconds"]),
            benchmark_seconds=int(raw.get("benchmark_seconds", 120)),
        )


@dataclass(frozen=True)
class ResourceLimits:
    """Per-container resource ceilings."""

    memory_mb: int
    cpus: float

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "ResourceLimits":
        return cls(memory_mb=int(raw["memory_mb"]), cpus=float(raw["cpus"]))


@dataclass(frozen=True)
class RewardSpec:
    """Weights and budgets that define the reward function for a task."""

    strategy: RewardStrategy
    correctness_weight: float
    performance_weight: float
    budget_seconds: float | None = None

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "RewardSpec":
        budget = raw.get("budget_seconds")
        return cls(
            strategy=RewardStrategy(raw["strategy"]),
            correctness_weight=float(raw["correctness_weight"]),
            performance_weight=float(raw["performance_weight"]),
            budget_seconds=None if budget is None else float(budget),
        )


@dataclass(frozen=True)
class TaskSpec:
    """Immutable view of a validated ``task.json`` document."""

    id: str
    version: int
    title: str
    category: Category
    difficulty: Difficulty
    language: str
    summary: str
    test_command: str
    timeouts: TimeoutSpec
    limits: ResourceLimits
    reward: RewardSpec
    benchmark_command: str | None = None
    tags: tuple[str, ...] = ()
    forbidden_paths: tuple[str, ...] = ()

    @property
    def slug(self) -> str:
        return self.id.split("/", 1)[1]

    @property
    def name(self) -> str:
        return self.id.replace("/", "__")

    @property
    def requires_benchmark(self) -> bool:
        return self.reward.strategy is RewardStrategy.CORRECTNESS_AND_PERFORMANCE

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "TaskSpec":
        return cls(
            id=str(raw["id"]),
            version=int(raw["version"]),
            title=str(raw["title"]),
            category=Category(raw["category"]),
            difficulty=Difficulty(raw["difficulty"]),
            language=str(raw["language"]),
            summary=str(raw["summary"]),
            test_command=str(raw["test_command"]),
            timeouts=TimeoutSpec.from_mapping(raw["timeouts"]),
            limits=ResourceLimits.from_mapping(raw["limits"]),
            reward=RewardSpec.from_mapping(raw["reward"]),
            benchmark_command=raw.get("benchmark_command"),
            tags=tuple(raw.get("tags", ())),
            forbidden_paths=tuple(raw.get("forbidden_paths", ())),
        )


@dataclass(frozen=True)
class TestCaseResult:
    """Outcome of a single hidden test case."""

    __test__ = False

    node_id: str
    outcome: str
    duration_seconds: float
    message: str | None = None

    @property
    def passed(self) -> bool:
        return self.outcome == "passed"


@dataclass(frozen=True)
class TestSuiteResult:
    """Raw execution record for the hidden test suite."""

    __test__ = False

    command: str
    exit_code: int
    timed_out: bool
    duration_seconds: float
    cases: tuple[TestCaseResult, ...] = ()
    stdout_tail: str = ""
    stderr_tail: str = ""


@dataclass(frozen=True)
class BenchmarkResult:
    """Measured performance for tasks that reward speed as well as correctness."""

    command: str
    elapsed_seconds: float
    budget_seconds: float
    metrics: Mapping[str, Any] = field(default_factory=dict)
    stdout_tail: str = ""

    @property
    def ratio(self) -> float:
        """Fraction of the budget earned, capped at 1.0."""
        if self.elapsed_seconds <= 0:
            return 1.0
        return min(1.0, self.budget_seconds / self.elapsed_seconds)


@dataclass(frozen=True)
class Grade:
    """Reward decomposition produced by the grading policy."""

    score: float
    correctness: float
    performance: float | None
    reasons: tuple[str, ...] = ()
    failed_tests: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "correctness": self.correctness,
            "performance": self.performance,
            "reasons": list(self.reasons),
            "failed_tests": list(self.failed_tests),
        }


@dataclass(frozen=True)
class EvaluationResult:
    """Complete record of one grading run."""

    task_id: str
    category: str
    difficulty: str
    score: float
    correctness: float
    performance: float | None
    tests: tuple[TestCaseResult, ...]
    reasons: tuple[str, ...]
    duration_seconds: float
    benchmark: BenchmarkResult | None = None
    violations: tuple[str, ...] = ()
    peak_memory_mb: float | None = None
    workspace: str | None = None
    spec_version: int = 1
    generated_at: str = ""
    label: str | None = None

    @property
    def total_tests(self) -> int:
        return len(self.tests)

    @property
    def passed_tests(self) -> int:
        return sum(1 for case in self.tests if case.passed)

    @property
    def failed_tests(self) -> tuple[str, ...]:
        return tuple(case.node_id for case in self.tests if not case.passed)

    def to_dict(self, *, include_workspace: bool = True) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "label": self.label or "unlabeled",
            "task_id": self.task_id,
            "category": self.category,
            "difficulty": self.difficulty,
            "spec_version": self.spec_version,
            "generated_at": self.generated_at,
            "score": self.score,
            "correctness": self.correctness,
            "performance": self.performance,
            "summary": {
                "total_tests": self.total_tests,
                "passed_tests": self.passed_tests,
                "failed_tests": list(self.failed_tests),
            },
            "reasons": list(self.reasons),
            "violations": list(self.violations),
            "duration_seconds": round(self.duration_seconds, 3),
            "peak_memory_mb": None
            if self.peak_memory_mb is None
            else round(self.peak_memory_mb, 1),
            "tests": [
                {
                    "node_id": case.node_id,
                    "outcome": case.outcome,
                    "duration_seconds": round(case.duration_seconds, 4),
                    "message": case.message,
                }
                for case in self.tests
            ],
            "benchmark": None
            if self.benchmark is None
            else {
                "command": self.benchmark.command,
                "elapsed_seconds": round(self.benchmark.elapsed_seconds, 6),
                "budget_seconds": self.benchmark.budget_seconds,
                "ratio": round(self.benchmark.ratio, 4),
                "metrics": dict(self.benchmark.metrics),
            },
        }
        if include_workspace:
            payload["workspace"] = self.workspace
        return payload

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=False)

    def save(self, directory: str | Path) -> tuple[Path, Path]:
        """Persist ``result.json`` and ``report.md`` for this run.

        Labelled submissions are stored under ``<directory>/<label>/<task>/`` so that
        results from different submissions never overwrite each other.
        """
        from evaluator.report import render_markdown_report

        target = Path(directory)
        if self.label:
            target = target / _path_slug(self.label)
        target = target / self.task_id.replace("/", "__")
        target.mkdir(parents=True, exist_ok=True)
        json_path = target / "result.json"
        json_path.write_text(self.to_json() + "\n", encoding="utf-8")
        markdown_path = target / "report.md"
        markdown_path.write_text(render_markdown_report(self), encoding="utf-8")
        return json_path, markdown_path


def _path_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-.")
    return slug or "submission"


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class VerificationOutcome:
    """Golden-versus-baseline comparison for one task."""

    task_id: str
    golden_score: float
    baseline_score: float
    passed: bool
    reasons: tuple[str, ...] = ()
