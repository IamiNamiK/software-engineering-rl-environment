"""Deterministic evaluation harness for software-engineering agents.

The harness treats every task as an immutable specification plus a deliberately
broken repository. Submissions are replayed against a pristine copy of that
repository and graded with hidden tests that the agent never sees.
"""

from evaluator.errors import (
    BenchmarkError,
    EvaluatorError,
    PatchError,
    SandboxError,
    TaskNotFoundError,
    TaskValidationError,
)
from evaluator.grading import grade
from evaluator.models import (
    BenchmarkResult,
    Category,
    Difficulty,
    EvaluationResult,
    Grade,
    ResourceLimits,
    RewardSpec,
    RewardStrategy,
    TaskSpec,
    TestCaseResult,
    TestSuiteResult,
    TimeoutSpec,
)
from evaluator.runner import Evaluator, VerificationOutcome

__version__ = "1.0.0"

__all__ = [
    "BenchmarkError",
    "BenchmarkResult",
    "Category",
    "Difficulty",
    "EvaluationResult",
    "Evaluator",
    "EvaluatorError",
    "Grade",
    "PatchError",
    "ResourceLimits",
    "RewardSpec",
    "RewardStrategy",
    "SandboxError",
    "TaskNotFoundError",
    "TaskSpec",
    "TaskValidationError",
    "TestCaseResult",
    "TestSuiteResult",
    "TimeoutSpec",
    "VerificationOutcome",
    "__version__",
    "grade",
]
