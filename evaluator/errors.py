"""Exception hierarchy for the evaluation harness."""

from __future__ import annotations


class EvaluatorError(Exception):
    """Base class for every recoverable harness failure."""


class TaskNotFoundError(EvaluatorError):
    """Raised when a task identifier does not resolve to a task directory."""


class TaskValidationError(EvaluatorError):
    """Raised when a task specification violates the published schema."""


class PatchError(EvaluatorError):
    """Raised when a submission patch cannot be parsed or applied."""


class SandboxError(EvaluatorError):
    """Raised when the sandbox backend fails to execute a command."""


class BenchmarkError(EvaluatorError):
    """Raised when a benchmark command fails or returns malformed metrics."""
