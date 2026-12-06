"""Query language errors."""

from __future__ import annotations


class QueryError(Exception):
    """Base class for query failures."""


class QuerySyntaxError(QueryError):
    """Raised when a query cannot be parsed."""


class QueryTypeError(QueryError):
    """Raised when a comparison or sort receives incompatible value types."""
