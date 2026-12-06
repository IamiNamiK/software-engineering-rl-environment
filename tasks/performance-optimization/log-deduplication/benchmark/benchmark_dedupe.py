"""Benchmark for log deduplication.

Prints a single JSON object with the median wall-clock runtime of
``dedupe_entries`` over a deterministic synthetic stream.
"""

from __future__ import annotations

import json
import random
import statistics
import sys
import time
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from logtool import count_duplicates, dedupe_entries  # noqa: E402

ENTRY_COUNT = 2_000
UNIQUE_COUNT = 1_400
REPEATS = 3
SEED = 20260101


def build_stream() -> list[dict]:
    generator = random.Random(SEED)
    templates = [
        {"level": level, "message": f"operation-{index} completed"}
        for index, level in enumerate(
            generator.choice(["debug", "info", "warn", "error"]) for _ in range(UNIQUE_COUNT)
        )
    ]
    stream = [dict(templates[index % UNIQUE_COUNT]) for index in range(ENTRY_COUNT)]
    generator.shuffle(stream)
    for index in range(ENTRY_COUNT):
        stream[index]["timestamp"] = f"2026-01-01T00:{index // 60 % 60:02d}:{index % 60:02d}Z"
    return stream


def main() -> int:
    stream = build_stream()
    timings: list[float] = []
    for _ in range(REPEATS):
        started = time.perf_counter()
        result = dedupe_entries(stream)
        timings.append(time.perf_counter() - started)
    duplicates = count_duplicates(stream)
    if duplicates != ENTRY_COUNT - len(result):
        print("benchmark invariant violated", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "elapsed_seconds": statistics.median(timings),
                "entry_count": ENTRY_COUNT,
                "unique_entries": len(result),
                "duplicates": duplicates,
                "repeats": REPEATS,
                "samples_seconds": [round(value, 6) for value in timings],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
