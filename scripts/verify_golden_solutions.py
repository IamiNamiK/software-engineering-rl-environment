#!/usr/bin/env python3
"""Verify golden solutions and untouched baselines for one or more tasks.

Every golden solution must score exactly 1.0. Every baseline must score strictly
lower, otherwise the task is not discriminating and the check fails.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from evaluator.errors import EvaluatorError  # noqa: E402
from evaluator.runner import Evaluator  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", action="append", default=None, help="limit to a task id")
    parser.add_argument("--root", default=None, help="task repository root")
    parser.add_argument("--backend", choices=("local", "docker"), default="local")
    parser.add_argument("--image", default="se-rl-env:latest")
    parser.add_argument("--output", default=None, help="directory for generated reports")
    args = parser.parse_args(argv)

    try:
        evaluator = Evaluator(
            project_root=PROJECT_ROOT,
            tasks_root=args.root,
            backend=args.backend,
            image=args.image,
        )
        outcomes = evaluator.verify(args.task or None, save_to=args.output)
    except EvaluatorError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    failures = 0
    for outcome in outcomes:
        status = "PASS" if outcome.passed else "FAIL"
        if not outcome.passed:
            failures += 1
        print(
            f"{status}  {outcome.task_id:<46} "
            f"golden={outcome.golden_score:.4f} baseline={outcome.baseline_score:.4f}"
        )
        for reason in outcome.reasons:
            print(f"      - {reason}")

    print(f"\n{len(outcomes) - failures}/{len(outcomes)} task(s) verified")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
