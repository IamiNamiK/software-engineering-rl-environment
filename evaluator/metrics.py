"""Benchmark contract: a script prints one JSON object with ``elapsed_seconds``."""

from __future__ import annotations

import json
import shlex
from pathlib import Path
from typing import Any, Mapping

from evaluator.errors import BenchmarkError
from evaluator.models import BenchmarkResult
from evaluator.sandbox import CommandRunner


def parse_benchmark_output(stdout: str) -> Mapping[str, Any]:
    """Return the last JSON object printed on stdout."""
    for line in reversed(stdout.splitlines()):
        candidate = line.strip()
        if not candidate.startswith("{") or not candidate.endswith("}"):
            continue
        try:
            payload = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            return payload
    raise BenchmarkError("benchmark output did not contain a JSON object")


def run_benchmark(
    runner: CommandRunner,
    *,
    command: str,
    cwd: str | Path,
    environment: Mapping[str, str],
    timeout_seconds: int,
    budget_seconds: float,
    memory_mb: int | None = None,
    cpus: float | None = None,
) -> BenchmarkResult:
    """Execute the benchmark command and validate the measured metric."""
    result = runner.run(
        command,
        cwd=Path(cwd),
        env=dict(environment),
        timeout_seconds=timeout_seconds,
        memory_mb=memory_mb,
        cpus=cpus,
    )
    if result.timed_out:
        raise BenchmarkError(
            f"benchmark {shlex.quote(command)} timed out after {timeout_seconds}s"
        )
    if result.exit_code != 0:
        tail = (result.stderr or result.stdout).strip().splitlines()
        hint = tail[-1][:300] if tail else "no diagnostic output"
        raise BenchmarkError(f"benchmark exited with code {result.exit_code}: {hint}")

    payload = parse_benchmark_output(result.stdout)
    raw_elapsed = payload.get("elapsed_seconds")
    if not isinstance(raw_elapsed, (int, float)) or isinstance(raw_elapsed, bool):
        raise BenchmarkError("benchmark output must include a numeric 'elapsed_seconds' field")
    elapsed = float(raw_elapsed)
    if elapsed <= 0:
        raise BenchmarkError(f"benchmark reported a non-positive elapsed time: {elapsed}")

    return BenchmarkResult(
        command=command,
        elapsed_seconds=elapsed,
        budget_seconds=budget_seconds,
        metrics={key: value for key, value in payload.items() if key != "elapsed_seconds"},
        stdout_tail=result.stdout[-4000:],
    )
