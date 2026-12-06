"""Schema validation for ``task.json`` documents.

The schema is the contract every task must satisfy; the loader refuses to run a
task whose specification drifts from it. Cross-field invariants that JSON Schema
cannot express (identifier/category agreement, weight normalisation, benchmark
availability) are enforced separately.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import jsonschema

from evaluator.errors import TaskValidationError
from evaluator.models import Category, Difficulty

CATEGORIES = tuple(category.value for category in Category)
DIFFICULTIES = tuple(difficulty.value for difficulty in Difficulty)
LANGUAGES = ("python", "dockerfile", "yaml", "typescript")
STRATEGIES = ("correctness", "correctness_and_performance")

TASK_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://example.org/schemas/task.json",
    "title": "Task specification",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "id",
        "version",
        "title",
        "category",
        "difficulty",
        "language",
        "summary",
        "timeouts",
        "limits",
        "test_command",
        "reward",
    ],
    "properties": {
        "id": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]*/[a-z0-9][a-z0-9-]*$"},
        "version": {"type": "integer", "minimum": 1},
        "title": {"type": "string", "minLength": 3, "maxLength": 120},
        "category": {"enum": list(CATEGORIES)},
        "difficulty": {"enum": list(DIFFICULTIES)},
        "language": {"enum": list(LANGUAGES)},
        "summary": {"type": "string", "minLength": 10, "maxLength": 500},
        "tags": {
            "type": "array",
            "items": {"type": "string", "minLength": 1, "maxLength": 40},
            "maxItems": 12,
            "uniqueItems": True,
        },
        "timeouts": {
            "type": "object",
            "additionalProperties": False,
            "required": ["evaluation_seconds"],
            "properties": {
                "evaluation_seconds": {"type": "integer", "minimum": 30, "maximum": 3600},
                "benchmark_seconds": {"type": "integer", "minimum": 15, "maximum": 3600},
            },
        },
        "limits": {
            "type": "object",
            "additionalProperties": False,
            "required": ["memory_mb", "cpus"],
            "properties": {
                "memory_mb": {"type": "integer", "minimum": 128, "maximum": 8192},
                "cpus": {"type": "number", "exclusiveMinimum": 0, "maximum": 8},
            },
        },
        "test_command": {"type": "string", "minLength": 1, "maxLength": 400},
        "benchmark_command": {"type": ["string", "null"], "minLength": 1, "maxLength": 400},
        "reward": {
            "type": "object",
            "additionalProperties": False,
            "required": ["strategy", "correctness_weight", "performance_weight"],
            "properties": {
                "strategy": {"enum": list(STRATEGIES)},
                "correctness_weight": {"type": "number", "minimum": 0, "maximum": 1},
                "performance_weight": {"type": "number", "minimum": 0, "maximum": 1},
                "budget_seconds": {"type": ["number", "null"], "exclusiveMinimum": 0},
            },
        },
        "forbidden_paths": {
            "type": "array",
            "items": {"type": "string", "minLength": 1, "maxLength": 200},
            "uniqueItems": True,
        },
    },
}

_WEIGHT_TOLERANCE = 1e-6


def load_document(path: str | Path) -> dict[str, Any]:
    """Read a JSON document, raising ``TaskValidationError`` on parse failures."""
    document_path = Path(path)
    try:
        raw = document_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise TaskValidationError(f"cannot read task specification {document_path}: {exc}") from exc
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TaskValidationError(
            f"{document_path} is not valid JSON: line {exc.lineno} column {exc.colno}: {exc.msg}"
        ) from exc
    if not isinstance(parsed, dict):
        raise TaskValidationError(f"{document_path} must contain a JSON object")
    return parsed


def validate_task_document(document: Mapping[str, Any], *, source: str | Path = "<memory>") -> None:
    """Validate a task document against the schema and the cross-field rules."""
    validator = jsonschema.Draft202012Validator(TASK_SCHEMA)
    errors = sorted(validator.iter_errors(document), key=lambda error: list(error.path))
    if errors:
        rendered = "; ".join(
            f"{'/'.join(str(part) for part in error.path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise TaskValidationError(f"{source}: invalid task specification: {rendered}")

    task_id = str(document["id"])
    category, _, slug = task_id.partition("/")
    if category != document["category"]:
        raise TaskValidationError(
            f"{source}: id {task_id!r} must start with its category {document['category']!r}"
        )
    if not slug:
        raise TaskValidationError(f"{source}: id {task_id!r} is missing a task slug")

    reward = document["reward"]
    total = float(reward["correctness_weight"]) + float(reward["performance_weight"])
    if abs(total - 1.0) > _WEIGHT_TOLERANCE:
        raise TaskValidationError(
            f"{source}: reward weights must sum to 1.0, found {total:.4f}"
        )

    strategy = reward["strategy"]
    if strategy == "correctness":
        if float(reward["performance_weight"]) != 0.0:
            raise TaskValidationError(
                f"{source}: strategy 'correctness' requires performance_weight == 0"
            )
    else:
        budget = reward.get("budget_seconds")
        if budget is None:
            raise TaskValidationError(
                f"{source}: strategy {strategy!r} requires reward.budget_seconds"
            )
        if not document.get("benchmark_command"):
            raise TaskValidationError(
                f"{source}: strategy {strategy!r} requires benchmark_command"
            )
