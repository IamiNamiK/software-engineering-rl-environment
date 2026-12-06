"""Background worker that drains the delivery queue."""

from __future__ import annotations

import os
import time

POLL_SECONDS = 30


def main() -> None:
    database_url = os.environ["DATABASE_URL"]
    redis_url = os.environ["REDIS_URL"]
    if not database_url or not redis_url:
        raise SystemExit("DATABASE_URL and REDIS_URL are required")

    while True:
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
