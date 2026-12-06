#!/usr/bin/env python3
"""Validate task specifications and directory layouts.

Exit code 0 means every task is well formed; 1 means at least one task failed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from evaluator.loader import TaskRepository  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=None, help="task repository root (default: ./tasks)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable output")
    args = parser.parse_args(argv)

    root = Path(args.root) if args.root else PROJECT_ROOT / "tasks"
    reports = TaskRepository(root).validate()

    if args.json:
        payload = [
            {
                "task_id": report.task_id,
                "path": str(report.path),
                "ok": report.ok,
                "errors": list(report.errors),
            }
            for report in reports
        ]
        print(json.dumps(payload, indent=2))
    else:
        for report in reports:
            marker = "OK  " if report.ok else "FAIL"
            print(f"{marker} {report.task_id}")
            for error in report.errors:
                print(f"     - {error}")

    failures = sum(1 for report in reports if not report.ok)
    print(f"\n{len(reports) - failures}/{len(reports)} task(s) valid", file=sys.stderr)
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
