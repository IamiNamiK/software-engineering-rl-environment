"""Log stream utilities."""

from logtool.dedupe import DEFAULT_KEY_FIELDS, count_duplicates, dedupe_entries

__all__ = ["DEFAULT_KEY_FIELDS", "count_duplicates", "dedupe_entries"]
