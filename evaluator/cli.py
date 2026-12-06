"""Command-line interface for the evaluation harness."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from evaluator.errors import EvaluatorError
from evaluator.loader import TaskRepository
from evaluator.models import TaskSpec
from evaluator.runner import Evaluator


def _repository(root: str | None) -> TaskRepository:
    base = Path(root) if root else Path(__file__).resolve().parent.parent / "tasks"
    return TaskRepository(base)


def _format_task_row(spec: TaskSpec) -> str:
    reward = spec.reward.strategy.value
    return (
        f"{spec.id:<46} {spec.difficulty.value:<7} {spec.category.value:<26} "
        f"{spec.language:<11} {reward}"
    )


def _cmd_list(args: argparse.Namespace) -> int:
    repository = _repository(args.root)
    specs = repository.filter(category=args.category, difficulty=args.difficulty)
    if args.json:
        payload = [
            {
                "id": spec.id,
                "title": spec.title,
                "category": spec.category.value,
                "difficulty": spec.difficulty.value,
                "language": spec.language,
                "tags": list(spec.tags),
                "reward": spec.reward.strategy.value,
            }
            for spec in specs
        ]
        print(json.dumps(payload, indent=2))
        return 0
    if not specs:
        print("No tasks matched the given filters.")
        return 0
    print(f"{'TASK':<46} {'LEVEL':<7} {'CATEGORY':<26} {'LANGUAGE':<11} REWARD")
    print("-" * 110)
    for spec in specs:
        print(_format_task_row(spec))
    print(f"\n{len(specs)} task(s)")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    repository = _repository(args.root)
    reports = repository.validate()
    failures = 0
    for report in reports:
        if report.ok:
            print(f"OK    {report.task_id}")
        else:
            failures += 1
            print(f"FAIL  {report.task_id}")
            for error in report.errors:
                print(f"      - {error}")
    print(f"\n{len(reports) - failures}/{len(reports)} task(s) valid")
    return 0 if failures == 0 else 1


def _cmd_evaluate(args: argparse.Namespace) -> int:
    evaluator = Evaluator(
        tasks_root=args.root,
        backend=args.backend,
        image=args.image,
    )
    result = evaluator.evaluate(
        args.task,
        patch_path=args.patch,
        solution_dir=args.solution,
        keep_workspace=args.keep_workspace,
        save_to=args.output,
        label=args.label,
    )
    if args.json:
        print(result.to_json())
    else:
        print(f"label           {result.label or 'unlabeled'}")
        print(f"task            {result.task_id}")
        print(f"score           {result.score:.4f}")
        print(f"correctness     {result.correctness:.4f}")
        print(
            "performance     "
            + ("n/a" if result.performance is None else f"{result.performance:.4f}")
        )
        print(f"tests           {result.passed_tests}/{result.total_tests} passed")
        for reason in result.reasons:
            print(f"note            {reason}")
        for node in result.failed_tests:
            print(f"failed          {node}")
        print(f"duration        {result.duration_seconds:.2f}s")
        if result.workspace:
            print(f"workspace       {result.workspace}")
    if args.output:
        print(f"reports written to {Path(args.output).resolve()}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    evaluator = Evaluator(
        tasks_root=args.root,
        backend=args.backend,
        image=args.image,
    )
    task_ids = args.task or None
    outcomes = evaluator.verify(task_ids, save_to=args.output)
    failures = 0
    for outcome in outcomes:
        status = "PASS" if outcome.passed else "FAIL"
        if not outcome.passed:
            failures += 1
        print(
            f"{status}  {outcome.task_id:<46} golden={outcome.golden_score:.4f} "
            f"baseline={outcome.baseline_score:.4f}"
        )
        for reason in outcome.reasons:
            print(f"      - {reason}")
    print(f"\n{len(outcomes) - failures}/{len(outcomes)} task(s) verified")
    return 0 if failures == 0 else 1


def _cmd_prepare(args: argparse.Namespace) -> int:
    evaluator = Evaluator(tasks_root=args.root, backend=args.backend, image=args.image)
    destination = evaluator.prepare(args.task, args.output)
    print(f"agent workspace ready at {destination}")
    print("submit with: git diff > submission.patch")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m evaluator",
        description="Deterministic grading harness for software-engineering tasks.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list", help="list available tasks")
    list_parser.add_argument("--root", default=None, help="task repository root")
    list_parser.add_argument("--category", default=None)
    list_parser.add_argument("--difficulty", default=None)
    list_parser.add_argument("--json", action="store_true")
    list_parser.set_defaults(handler=_cmd_list)

    validate_parser = subparsers.add_parser("validate", help="validate task specifications")
    validate_parser.add_argument("--root", default=None)
    validate_parser.set_defaults(handler=_cmd_validate)

    evaluate_parser = subparsers.add_parser("evaluate", help="grade one submission")
    evaluate_parser.add_argument("--task", required=True)
    evaluate_parser.add_argument("--root", default=None)
    source = evaluate_parser.add_mutually_exclusive_group()
    source.add_argument("--patch", default=None, help="unified diff produced by git diff")
    source.add_argument("--solution", default=None, help="directory overlaid onto the repository")
    evaluate_parser.add_argument("--backend", choices=("local", "docker"), default="local")
    evaluate_parser.add_argument("--image", default="se-rl-env:latest")
    evaluate_parser.add_argument("--output", default=None, help="directory for result.json/report.md")
    evaluate_parser.add_argument(
        "--label",
        default=None,
        help="submission name recorded in result.json and used by the leaderboard",
    )
    evaluate_parser.add_argument("--keep-workspace", action="store_true")
    evaluate_parser.add_argument("--json", action="store_true")
    evaluate_parser.set_defaults(handler=_cmd_evaluate)

    verify_parser = subparsers.add_parser(
        "verify", help="check golden solutions score 1.0 and baselines do not"
    )
    verify_parser.add_argument("--task", action="append", default=None)
    verify_parser.add_argument("--root", default=None)
    verify_parser.add_argument("--backend", choices=("local", "docker"), default="local")
    verify_parser.add_argument("--image", default="se-rl-env:latest")
    verify_parser.add_argument("--output", default=None)
    verify_parser.set_defaults(handler=_cmd_verify)

    prepare_parser = subparsers.add_parser("prepare", help="materialise an agent workspace")
    prepare_parser.add_argument("--task", required=True)
    prepare_parser.add_argument("--root", default=None)
    prepare_parser.add_argument("--backend", choices=("local", "docker"), default="local")
    prepare_parser.add_argument("--image", default="se-rl-env:latest")
    prepare_parser.add_argument("--output", required=True)
    prepare_parser.set_defaults(handler=_cmd_prepare)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except EvaluatorError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
