"""Task discovery and layout verification."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from evaluator.errors import TaskNotFoundError, TaskValidationError
from evaluator.models import Category, Difficulty, TaskSpec
from evaluator.schema import load_document, validate_task_document

TASK_SPEC_FILE = "task.json"
REPO_DIRECTORY = "repo"
HIDDEN_TESTS_DIRECTORY = "hidden_tests"
GOLDEN_DIRECTORY = "golden"
REQUIREMENT_FILE = "README.md"


@dataclass(frozen=True)
class ValidationReport:
    """Result of validating one task directory."""

    task_id: str
    path: Path
    errors: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.errors


class TaskRepository:
    """Filesystem-backed registry of evaluation tasks."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        if not self.root.is_dir():
            raise TaskValidationError(f"task root {self.root} is not a directory")

    # ------------------------------------------------------------------ discovery
    def spec_paths(self) -> list[Path]:
        return sorted(self.root.glob(f"*/*/{TASK_SPEC_FILE}"))

    def discover(self) -> list[TaskSpec]:
        specs: list[TaskSpec] = []
        for path in self.spec_paths():
            try:
                specs.append(self._load_from_directory(path.parent))
            except TaskValidationError:
                continue
        return sorted(specs, key=lambda spec: spec.id)

    def get(self, task_id: str) -> TaskSpec:
        directory = self.root / task_id
        spec_path = directory / TASK_SPEC_FILE
        if not spec_path.is_file():
            raise TaskNotFoundError(f"unknown task {task_id!r} below {self.root}")
        return self._load_from_directory(directory)

    def task_dir(self, task_id: str) -> Path:
        directory = self.root / task_id
        if not (directory / TASK_SPEC_FILE).is_file():
            raise TaskNotFoundError(f"unknown task {task_id!r} below {self.root}")
        return directory

    def filter(
        self,
        *,
        category: Category | str | None = None,
        difficulty: Difficulty | str | None = None,
    ) -> list[TaskSpec]:
        selected = self.discover()
        if category is not None:
            wanted_category = category.value if isinstance(category, Category) else str(category)
            selected = [spec for spec in selected if spec.category.value == wanted_category]
        if difficulty is not None:
            wanted_difficulty = (
                difficulty.value if isinstance(difficulty, Difficulty) else str(difficulty)
            )
            selected = [spec for spec in selected if spec.difficulty.value == wanted_difficulty]
        return selected

    # ------------------------------------------------------------------ validation
    def validate(self, task_ids: Iterable[str] | None = None) -> list[ValidationReport]:
        reports: list[ValidationReport] = []
        if task_ids is None:
            directories = [path.parent for path in self.spec_paths()]
        else:
            directories = [self.root / task_id for task_id in task_ids]
        for directory in directories:
            reports.append(self._validate_directory(directory))
        return reports

    def _validate_directory(self, directory: Path) -> ValidationReport:
        spec_path = directory / TASK_SPEC_FILE
        fallback_id = f"{directory.parent.name}/{directory.name}"
        if not spec_path.is_file():
            return ValidationReport(
                task_id=fallback_id,
                path=directory,
                errors=(f"missing {TASK_SPEC_FILE}",),
            )
        errors: list[str] = []
        try:
            document = load_document(spec_path)
            validate_task_document(document, source=spec_path)
        except TaskValidationError as exc:
            return ValidationReport(task_id=fallback_id, path=directory, errors=(str(exc),))

        task_id = str(document["id"])
        if task_id != fallback_id:
            errors.append(f"id {task_id!r} does not match directory path {fallback_id!r}")
        for relative, kind in (
            (REPO_DIRECTORY, "directory"),
            (HIDDEN_TESTS_DIRECTORY, "directory"),
            (GOLDEN_DIRECTORY, "directory"),
        ):
            candidate = directory / relative
            if not candidate.is_dir():
                errors.append(f"missing {relative}/ {kind}")
        if not (directory / REQUIREMENT_FILE).is_file():
            errors.append(f"missing {REQUIREMENT_FILE}")

        hidden_tests = directory / HIDDEN_TESTS_DIRECTORY
        if hidden_tests.is_dir() and not any(hidden_tests.rglob("test_*.py")):
            errors.append("hidden_tests/ contains no test modules")

        repo = directory / REPO_DIRECTORY
        if repo.is_dir() and not any(repo.iterdir()):
            errors.append("repo/ is empty")

        if not errors and document["reward"]["strategy"] == "correctness_and_performance":
            benchmark = directory / "benchmark"
            if not benchmark.is_dir():
                errors.append("performance strategy requires a benchmark/ directory")

        return ValidationReport(task_id=task_id, path=directory, errors=tuple(errors))

    # ------------------------------------------------------------------ internals
    def _load_from_directory(self, directory: Path) -> TaskSpec:
        spec_path = directory / TASK_SPEC_FILE
        if not spec_path.is_file():
            raise TaskNotFoundError(f"{directory} has no {TASK_SPEC_FILE}")
        document = load_document(spec_path)
        validate_task_document(document, source=spec_path)

        expected_id = f"{directory.parent.name}/{directory.name}"
        if document["id"] != expected_id:
            raise TaskValidationError(
                f"{spec_path}: id {document['id']!r} does not match directory {expected_id!r}"
            )
        for required in (REPO_DIRECTORY, HIDDEN_TESTS_DIRECTORY, GOLDEN_DIRECTORY):
            if not (directory / required).is_dir():
                raise TaskValidationError(f"{spec_path}: missing required {required}/ directory")
        return TaskSpec.from_mapping(document)


def group_by_category(specs: Sequence[TaskSpec]) -> dict[str, list[TaskSpec]]:
    grouped: dict[str, list[TaskSpec]] = {}
    for spec in specs:
        grouped.setdefault(spec.category.value, []).append(spec)
    return grouped
