#!/usr/bin/env python3
"""Build a leaderboard from stored evaluation results.

Results are grouped by their ``label`` (the submission name passed to
``evaluate --label``). Only the latest run per submission and task is used.
Submissions are ranked by an adjusted score that counts a missing task as 0.0
against the full task suite, so skipping tasks cannot improve a rank.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

REFERENCE_LABELS = ("golden", "baseline")


@dataclass(frozen=True)
class AgentSummary:
    """Aggregated metrics for one submission label."""

    label: str
    adjusted_score: float
    mean_score: float
    correctness: float
    performance: float | None
    attempted_tasks: int
    total_tasks: int
    passed_tests: int
    total_tests: int
    category_scores: Mapping[str, float]
    rank: int = 0

    @property
    def coverage(self) -> float:
        return self.attempted_tasks / self.total_tasks if self.total_tasks else 0.0


def load_results(root: Path) -> list[dict[str, Any]]:
    """Load every ``result.json`` below ``root``, skipping malformed files."""
    results: list[dict[str, Any]] = []
    for path in sorted(root.rglob("result.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"warning: skipping {path}: {exc}", file=sys.stderr)
            continue
        if not isinstance(payload, dict) or "task_id" not in payload:
            print(f"warning: skipping {path}: not an evaluation result", file=sys.stderr)
            continue
        payload["_source"] = str(path)
        results.append(payload)
    return results


def label_of(result: Mapping[str, Any]) -> str:
    return str(result.get("label") or "unlabeled")


def _recency(result: Mapping[str, Any]) -> str:
    return str(result.get("generated_at") or "")


def latest_results(results: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Keep the newest result for every ``(label, task)`` pair."""
    chosen: dict[tuple[str, str], Mapping[str, Any]] = {}
    for result in results:
        key = (label_of(result), str(result["task_id"]))
        current = chosen.get(key)
        if current is None or _recency(result) >= _recency(current):
            chosen[key] = result
    return list(chosen.values())


def task_metadata(results: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, str]]:
    """Collect category and difficulty for every task seen in the results."""
    metadata: dict[str, dict[str, str]] = {}
    for result in results:
        task = str(result["task_id"])
        entry = metadata.setdefault(task, {"category": "unknown", "difficulty": "unknown"})
        if entry["category"] == "unknown" and result.get("category"):
            entry["category"] = str(result["category"])
        if entry["difficulty"] == "unknown" and result.get("difficulty"):
            entry["difficulty"] = str(result["difficulty"])
    return metadata


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def build_leaderboard(
    results: Iterable[Mapping[str, Any]],
    task_ids: Iterable[str],
    metadata: Mapping[str, Mapping[str, str]],
) -> list[AgentSummary]:
    """Aggregate results per label and rank them with competition ranking."""
    latest = latest_results(results)
    tasks = sorted(set(task_ids))
    categories = sorted({str(metadata[task]["category"]) for task in tasks if task in metadata})

    by_label: dict[str, dict[str, Mapping[str, Any]]] = {}
    for result in latest:
        by_label.setdefault(label_of(result), {})[str(result["task_id"])] = result

    summaries: list[AgentSummary] = []
    for label, entries in by_label.items():
        scores = {task: float(entry.get("score") or 0.0) for task, entry in entries.items()}
        performance_values = [
            float(entry["performance"])
            for entry in entries.values()
            if entry.get("performance") is not None
        ]
        passed = sum(
            int((entry.get("summary") or {}).get("passed_tests") or 0)
            for entry in entries.values()
        )
        total = sum(
            int((entry.get("summary") or {}).get("total_tests") or 0)
            for entry in entries.values()
        )
        category_scores = {
            category: _mean(
                [
                    scores.get(task, 0.0)
                    for task in tasks
                    if str(metadata.get(task, {}).get("category")) == category
                ]
            )
            for category in categories
        }
        summaries.append(
            AgentSummary(
                label=label,
                adjusted_score=round(_mean([scores.get(task, 0.0) for task in tasks]), 4),
                mean_score=round(_mean(list(scores.values())), 4),
                correctness=round(
                    _mean(
                        [float(entry.get("correctness") or 0.0) for entry in entries.values()]
                    ),
                    4,
                ),
                performance=None
                if not performance_values
                else round(_mean(performance_values), 4),
                attempted_tasks=len(scores),
                total_tasks=len(tasks),
                passed_tests=passed,
                total_tests=total,
                category_scores={key: round(value, 4) for key, value in category_scores.items()},
            )
        )

    summaries.sort(key=lambda summary: (-summary.adjusted_score, -summary.mean_score, summary.label))

    ranked: list[AgentSummary] = []
    rank = 0
    previous: float | None = None
    for position, summary in enumerate(summaries, start=1):
        if previous is None or abs(summary.adjusted_score - previous) > 1e-9:
            rank = position
        ranked.append(replace(summary, rank=rank))
        previous = summary.adjusted_score
    return ranked


def _escape(value: object) -> str:
    return str(value).replace("|", "\\|")


def render_markdown_leaderboard(
    summaries: Sequence[AgentSummary],
    metadata: Mapping[str, Mapping[str, str]],
    results: Iterable[Mapping[str, Any]],
) -> str:
    """Render the overall ranking, category breakdown, and per-task matrix."""
    latest = latest_results(results)
    scores = {
        (label_of(result), str(result["task_id"])): float(result.get("score") or 0.0)
        for result in latest
    }
    tasks = sorted(metadata)
    categories = sorted({str(meta["category"]) for meta in metadata.values()})

    lines: list[str] = ["# Agent Leaderboard", ""]
    lines.append(f"- Submissions: {len(summaries)}")
    lines.append(f"- Tasks in suite: {len(tasks)}")
    timestamps = [str(result.get("generated_at")) for result in latest if result.get("generated_at")]
    if timestamps:
        lines.append(f"- Latest run: {max(timestamps)}")

    lines += ["", "## Overall ranking", ""]
    lines.append(
        "| Rank | Submission | Adjusted score | Mean score | Correctness | Performance | "
        "Coverage | Tests passed |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for summary in summaries:
        performance = "n/a" if summary.performance is None else f"{summary.performance:.4f}"
        lines.append(
            f"| {summary.rank} | {_escape(summary.label)} | {summary.adjusted_score:.4f} | "
            f"{summary.mean_score:.4f} | {summary.correctness:.4f} | {performance} | "
            f"{summary.attempted_tasks}/{summary.total_tasks} | "
            f"{summary.passed_tests}/{summary.total_tests} |"
        )

    if categories:
        lines += ["", "## Category scores", ""]
        lines.append("| Submission | " + " | ".join(_escape(c) for c in categories) + " |")
        lines.append("| --- |" + " --- |" * len(categories))
        for summary in summaries:
            cells = [f"{summary.category_scores.get(c, 0.0):.4f}" for c in categories]
            lines.append(f"| {_escape(summary.label)} | " + " | ".join(cells) + " |")

    if tasks and summaries:
        lines += ["", "## Per-task results", ""]
        lines.append(
            "| Task | Difficulty | "
            + " | ".join(_escape(summary.label) for summary in summaries)
            + " |"
        )
        lines.append("| --- | --- |" + " --- |" * len(summaries))
        for task in tasks:
            difficulty = str(metadata[task].get("difficulty", "unknown"))
            cells = []
            for summary in summaries:
                value = scores.get((summary.label, task))
                cells.append("n/a" if value is None else f"{value:.4f}")
            lines.append(f"| {_escape(task)} | {_escape(difficulty)} | " + " | ".join(cells) + " |")

    lines += [
        "",
        "Adjusted score counts a missing task as 0.0 against the full task suite; mean "
        "score covers attempted tasks only. Coverage is attempted tasks over the suite "
        "size. The latest run per submission and task is used.",
        "",
    ]
    return "\n".join(lines)


def render_leaderboard_csv(
    summaries: Sequence[AgentSummary],
    metadata: Mapping[str, Mapping[str, str]],
) -> str:
    categories = sorted({str(meta["category"]) for meta in metadata.values()})
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "rank",
            "label",
            "adjusted_score",
            "mean_score",
            "correctness",
            "performance",
            "attempted_tasks",
            "total_tasks",
            "coverage",
            "passed_tests",
            "total_tests",
            *categories,
        ]
    )
    for summary in summaries:
        writer.writerow(
            [
                summary.rank,
                summary.label,
                f"{summary.adjusted_score:.4f}",
                f"{summary.mean_score:.4f}",
                f"{summary.correctness:.4f}",
                "" if summary.performance is None else f"{summary.performance:.4f}",
                summary.attempted_tasks,
                summary.total_tasks,
                f"{summary.coverage:.4f}",
                summary.passed_tests,
                summary.total_tests,
                *[f"{summary.category_scores.get(c, 0.0):.4f}" for c in categories],
            ]
        )
    return buffer.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default="results", help="directory containing result.json files")
    parser.add_argument("--format", choices=("markdown", "csv"), default="markdown")
    parser.add_argument("--output", default=None, help="write to a file instead of stdout")
    parser.add_argument(
        "--include-reference",
        action="store_true",
        help="include the golden and baseline runs produced by 'evaluator verify'",
    )
    args = parser.parse_args(argv)

    root = Path(args.results)
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 2

    results = load_results(root)
    if not results:
        print(f"error: no result.json files found below {root}", file=sys.stderr)
        return 1

    latest = latest_results(results)
    metadata = task_metadata(latest)
    selected = (
        latest
        if args.include_reference
        else [result for result in latest if label_of(result) not in REFERENCE_LABELS]
    )
    if not selected:
        print(
            "error: no non-reference submissions found; "
            "label runs with 'evaluate --label NAME' or pass --include-reference",
            file=sys.stderr,
        )
        return 1

    summaries = build_leaderboard(selected, metadata.keys(), metadata)
    if args.format == "markdown":
        rendered = render_markdown_leaderboard(summaries, metadata, latest)
    else:
        rendered = render_leaderboard_csv(summaries, metadata)

    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
