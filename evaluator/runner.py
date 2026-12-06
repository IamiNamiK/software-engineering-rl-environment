"""High-level evaluation workflow.

The evaluator never grades a workspace in place: each run is staged into a
throwaway directory, the submission is replayed on a pristine copy of the task
repository, and hidden tests are injected only at grading time.
"""

from __future__ import annotations

import shutil
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from typing import Iterable, Sequence

from evaluator.errors import BenchmarkError, EvaluatorError, TaskValidationError
from evaluator.grading import grade
from evaluator.junit import parse_junit_xml
from evaluator.loader import TaskRepository
from evaluator.metrics import run_benchmark
from evaluator.models import (
    EvaluationResult,
    TaskSpec,
    TestSuiteResult,
    VerificationOutcome,
    utc_timestamp,
)
from evaluator.patch import (
    apply_patch,
    find_violations,
    init_repository,
    overlay_tree,
    read_patch,
    touched_paths,
)
from evaluator.sandbox import build_backend

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HIDDEN_TESTS_DIRECTORY = "hidden_tests"
HIDDEN_TESTS_STAGE = "_hidden_tests"
BENCHMARK_DIRECTORY = "benchmark"
BENCHMARK_STAGE = "_benchmark"
ARTIFACT_DIRECTORY = ".eval"
COPY_IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".mypy_cache")


class Evaluator:
    """Runs and verifies tasks from a task repository."""

    def __init__(
        self,
        project_root: str | Path | None = None,
        *,
        tasks_root: str | Path | None = None,
        backend: str = "local",
        image: str = "se-rl-env:latest",
        work_root: str | Path | None = None,
    ) -> None:
        self.project_root = Path(project_root) if project_root else PROJECT_ROOT
        self.tasks_root = Path(tasks_root) if tasks_root else self.project_root / "tasks"
        self.repository = TaskRepository(self.tasks_root)
        self.backend_name = backend
        self.runner = build_backend(backend, image=image)
        self.work_root = Path(work_root) if work_root else None
        if self.work_root is not None:
            self.work_root.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ evaluation
    def evaluate(
        self,
        task_id: str,
        *,
        patch_path: str | Path | None = None,
        solution_dir: str | Path | None = None,
        keep_workspace: bool = False,
        save_to: str | Path | None = None,
        label: str | None = None,
    ) -> EvaluationResult:
        """Grade one submission and return the full evaluation record."""
        spec = self.repository.get(task_id)
        task_dir = self.repository.task_dir(task_id)
        workspace = self._stage_workspace(spec, task_dir)
        touched: list[str] = []
        violations: list[str] = []
        benchmark_error: str | None = None
        benchmark = None
        started = time.perf_counter()

        try:
            if patch_path is not None:
                patch_text = read_patch(patch_path)
                touched = apply_patch(workspace, patch_text)
                violations = find_violations(touched, spec.forbidden_paths)
            if solution_dir is not None:
                overlay_tree(solution_dir, workspace)

            self._stage_hidden_tests(task_dir, workspace)
            self._stage_benchmark(task_dir, workspace)

            environment = self._environment(workspace)
            artifacts = workspace / ARTIFACT_DIRECTORY
            artifacts.mkdir(exist_ok=True)
            junit_relative = f"{ARTIFACT_DIRECTORY}/junit.xml"
            test_command = f"{spec.test_command} --junitxml={junit_relative}"

            run = self.runner.run(
                test_command,
                cwd=workspace,
                env=environment,
                timeout_seconds=spec.timeouts.evaluation_seconds,
                memory_mb=spec.limits.memory_mb,
                cpus=spec.limits.cpus,
            )
            cases = tuple(parse_junit_xml(workspace / junit_relative))
            suite = TestSuiteResult(
                command=test_command,
                exit_code=run.exit_code,
                timed_out=run.timed_out,
                duration_seconds=run.duration_seconds,
                cases=cases,
                stdout_tail=run.stdout[-4000:],
                stderr_tail=run.stderr[-4000:],
            )

            if spec.benchmark_command and not violations:
                budget = spec.reward.budget_seconds or 0.0
                try:
                    benchmark = run_benchmark(
                        self.runner,
                        command=spec.benchmark_command,
                        cwd=workspace,
                        environment=environment,
                        timeout_seconds=spec.timeouts.benchmark_seconds,
                        budget_seconds=budget,
                        memory_mb=spec.limits.memory_mb,
                        cpus=spec.limits.cpus,
                    )
                except BenchmarkError as exc:
                    benchmark_error = str(exc)

            grade_result = grade(spec, suite, benchmark=benchmark, violations=violations)
            if benchmark_error:
                grade_result = replace(
                    grade_result,
                    reasons=grade_result.reasons + (f"benchmark failed: {benchmark_error}",),
                )

            duration = time.perf_counter() - started
            result = EvaluationResult(
                task_id=spec.id,
                category=spec.category.value,
                difficulty=spec.difficulty.value,
                score=grade_result.score,
                correctness=grade_result.correctness,
                performance=grade_result.performance,
                tests=cases,
                reasons=grade_result.reasons,
                duration_seconds=duration,
                benchmark=benchmark,
                violations=tuple(violations),
                peak_memory_mb=run.peak_memory_mb,
                workspace=str(workspace) if keep_workspace else None,
                spec_version=spec.version,
                generated_at=utc_timestamp(),
                label=label,
            )
        except Exception:
            shutil.rmtree(workspace, ignore_errors=True)
            raise

        if save_to is not None:
            result.save(save_to)
        if not keep_workspace:
            shutil.rmtree(workspace, ignore_errors=True)
        return result

    # ------------------------------------------------------------------ preparation
    def prepare(self, task_id: str, destination: str | Path) -> Path:
        """Materialise the agent-facing workspace for a task.

        The destination contains the broken repository, the requirement document
        as ``TASK.md``, and an initialised git repository so that ``git diff``
        captures the submission exactly.
        """
        spec = self.repository.get(task_id)
        task_dir = self.repository.task_dir(task_id)
        target = Path(destination)
        if target.exists():
            if any(target.iterdir()):
                raise TaskValidationError(f"destination {target} is not empty")
        target.mkdir(parents=True, exist_ok=True)
        shutil.copytree(task_dir / "repo", target, dirs_exist_ok=True, ignore=COPY_IGNORE)
        requirement = task_dir / "README.md"
        shutil.copy2(requirement, target / "TASK.md")
        init_repository(target, message=f"Initial state for {spec.id}")
        return target

    # ------------------------------------------------------------------ verification
    def verify(
        self,
        task_ids: Iterable[str] | None = None,
        *,
        save_to: str | Path | None = None,
    ) -> list[VerificationOutcome]:
        """Check that golden solutions score 1.0 and broken baselines do not."""
        specs: Sequence[TaskSpec]
        if task_ids is None:
            specs = self.repository.discover()
        else:
            specs = [self.repository.get(task_id) for task_id in task_ids]

        outcomes: list[VerificationOutcome] = []
        for spec in specs:
            task_dir = self.repository.task_dir(spec.id)
            golden = self.evaluate(
                spec.id,
                solution_dir=task_dir / "golden",
                save_to=save_to,
                label="golden",
            )
            baseline = self.evaluate(
                spec.id,
                save_to=save_to,
                label="baseline",
            )
            reasons: list[str] = []
            if golden.score < 1.0:
                reasons.append(
                    f"golden solution scored {golden.score:.4f} instead of 1.0"
                )
            if baseline.score >= golden.score:
                reasons.append(
                    f"baseline scored {baseline.score:.4f}, not lower than golden {golden.score:.4f}"
                )
            if baseline.score >= 1.0:
                reasons.append("baseline already satisfies every hidden test")
            outcomes.append(
                VerificationOutcome(
                    task_id=spec.id,
                    golden_score=golden.score,
                    baseline_score=baseline.score,
                    passed=not reasons,
                    reasons=tuple(reasons),
                )
            )
        return outcomes

    # ------------------------------------------------------------------ internals
    def _stage_workspace(self, spec: TaskSpec, task_dir: Path) -> Path:
        try:
            workspace = Path(
                tempfile.mkdtemp(prefix=f"se-rl-{spec.slug}-", dir=self.work_root)
            )
        except OSError as exc:
            raise EvaluatorError(f"cannot create a temporary workspace: {exc}") from exc
        shutil.copytree(
            task_dir / "repo",
            workspace,
            dirs_exist_ok=True,
            ignore=COPY_IGNORE,
        )
        return workspace

    def _stage_hidden_tests(self, task_dir: Path, workspace: Path) -> None:
        source = task_dir / HIDDEN_TESTS_DIRECTORY
        if not source.is_dir():
            raise TaskValidationError(f"{task_dir} has no hidden test directory")
        shutil.copytree(
            source,
            workspace / HIDDEN_TESTS_STAGE,
            dirs_exist_ok=True,
            ignore=COPY_IGNORE,
        )

    def _stage_benchmark(self, task_dir: Path, workspace: Path) -> None:
        source = task_dir / BENCHMARK_DIRECTORY
        if not source.is_dir():
            return
        shutil.copytree(
            source,
            workspace / BENCHMARK_STAGE,
            dirs_exist_ok=True,
            ignore=COPY_IGNORE,
        )

    @staticmethod
    def _environment(workspace: Path) -> dict[str, str]:
        import os

        environment = os.environ.copy()
        environment.update(
            {
                "PYTHONPATH": str(workspace),
                "PYTHONHASHSEED": "0",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONUNBUFFERED": "1",
                "NO_COLOR": "1",
            }
        )
        environment.pop("PYTEST_ADDOPTS", None)
        environment.pop("PYTHONSTARTUP", None)
        return environment


def summarize_touched(diff_text: str) -> list[str]:
    """Public helper used by scripts that inspect a submission before grading."""
    return touched_paths(diff_text)
