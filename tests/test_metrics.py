"""Benchmark contract tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from evaluator.errors import BenchmarkError
from evaluator.metrics import parse_benchmark_output, run_benchmark
from evaluator.sandbox import LocalBackend

BENCHMARK_SCRIPT = """
import json

print("warming up")
print(json.dumps({"elapsed_seconds": 0.125, "iterations": 3}))
"""


def test_parse_benchmark_output_uses_the_last_json_line() -> None:
    payload = parse_benchmark_output('noise\n{"elapsed_seconds": 1}\n{"elapsed_seconds": 2}\n')
    assert payload["elapsed_seconds"] == 2


def test_parse_benchmark_output_rejects_non_json() -> None:
    with pytest.raises(BenchmarkError):
        parse_benchmark_output("elapsed: 1.0\n")


def test_run_benchmark_reads_the_metric(tmp_path: Path) -> None:
    script = tmp_path / "bench.py"
    script.write_text(BENCHMARK_SCRIPT, encoding="utf-8")

    result = run_benchmark(
        LocalBackend(),
        command="python bench.py",
        cwd=tmp_path,
        environment=os.environ,
        timeout_seconds=30,
        budget_seconds=0.5,
    )
    assert result.elapsed_seconds == 0.125
    assert result.ratio == 1.0
    assert result.metrics["iterations"] == 3


def test_run_benchmark_reports_failures(tmp_path: Path) -> None:
    script = tmp_path / "bench.py"
    script.write_text("raise SystemExit('benchmark exploded')\n", encoding="utf-8")
    with pytest.raises(BenchmarkError) as excinfo:
        run_benchmark(
            LocalBackend(),
            command="python bench.py",
            cwd=tmp_path,
            environment=os.environ,
            timeout_seconds=30,
            budget_seconds=1.0,
        )
    assert "benchmark exploded" in str(excinfo.value)


def test_run_benchmark_rejects_missing_metric(tmp_path: Path) -> None:
    script = tmp_path / "bench.py"
    script.write_text('print(\'{"iterations": 1}\')\n', encoding="utf-8")
    with pytest.raises(BenchmarkError) as excinfo:
        run_benchmark(
            LocalBackend(),
            command="python bench.py",
            cwd=tmp_path,
            environment=os.environ,
            timeout_seconds=30,
            budget_seconds=1.0,
        )
    assert "elapsed_seconds" in str(excinfo.value)


def test_run_benchmark_honours_timeouts(tmp_path: Path) -> None:
    script = tmp_path / "bench.py"
    script.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    with pytest.raises(BenchmarkError) as excinfo:
        run_benchmark(
            LocalBackend(),
            command="python bench.py",
            cwd=tmp_path,
            environment=os.environ,
            timeout_seconds=1,
            budget_seconds=1.0,
        )
    assert "timed out" in str(excinfo.value)
