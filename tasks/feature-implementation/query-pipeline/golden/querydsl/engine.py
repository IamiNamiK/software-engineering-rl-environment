"""Reference solution: filter/sort/limit pipeline over mapping records."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from querydsl.errors import QuerySyntaxError, QueryTypeError

MISSING = object()

_FIELD_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
_INTEGER_PATTERN = re.compile(r"^-?\d+$")
_DECIMAL_PATTERN = re.compile(r"^-?\d+\.\d+$")
_TOKEN_PATTERN = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'|\S+")
_OPERATORS = frozenset({"==", "!=", ">", ">=", "<", "<=", "contains"})
_DIRECTIONS = frozenset({"asc", "desc"})
_RESERVED = frozenset(
    {"and", "or", "sort", "limit", "asc", "desc", "true", "false", "null"}
)


def _syntax(message: str) -> QuerySyntaxError:
    return QuerySyntaxError(message)


def _split_pipeline(query: str) -> list[str]:
    clauses: list[str] = []
    current: list[str] = []
    quote: str | None = None
    escaped = False

    for char in query:
        if escaped:
            current.append(char)
            escaped = False
            continue
        if char == "\\":
            current.append(char)
            escaped = True
            continue
        if quote is not None:
            current.append(char)
            if char == quote:
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
            current.append(char)
            continue
        if char == "|":
            clauses.append("".join(current))
            current = []
            continue
        current.append(char)

    if quote is not None:
        raise _syntax("unterminated string literal")
    clauses.append("".join(current))

    for index, clause in enumerate(clauses):
        if not clause.strip():
            raise _syntax(f"clause {index}: empty clause")
    return clauses


def _unquote(token: str) -> str:
    quote = token[0]
    if len(token) < 2 or token[-1] != quote:
        raise _syntax(f"unterminated string literal {token!r}")
    body = token[1:-1]
    characters: list[str] = []
    escaped = False
    for char in body:
        if escaped:
            characters.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        else:
            characters.append(char)
    if escaped:
        raise _syntax(f"dangling escape in string literal {token!r}")
    return "".join(characters)


def _parse_literal(token: str) -> tuple[str, Any]:
    if token[0] in ("'", '"'):
        return "string", _unquote(token)
    if token == "true":
        return "bool", True
    if token == "false":
        return "bool", False
    if token == "null":
        return "null", None
    if _INTEGER_PATTERN.match(token):
        return "number", int(token)
    if _DECIMAL_PATTERN.match(token):
        return "number", float(token)
    raise _syntax(f"invalid literal {token!r}; string values must be quoted")


class _Parser:
    """Recursive-descent parser for one filter clause."""

    def __init__(self, tokens: list[str], clause_index: int) -> None:
        self._tokens = tokens
        self._position = 0
        self._clause_index = clause_index

    def _error(self, message: str) -> QuerySyntaxError:
        return _syntax(f"clause {self._clause_index}: {message}")

    def _peek(self) -> str | None:
        if self._position >= len(self._tokens):
            return None
        return self._tokens[self._position]

    def _advance(self) -> str | None:
        token = self._peek()
        self._position += 1
        return token

    def parse(self) -> tuple:
        expression = self._parse_or()
        remaining = self._peek()
        if remaining is not None:
            raise self._error(f"unexpected token {remaining!r}")
        return expression

    def _parse_or(self) -> tuple:
        node = self._parse_and()
        while self._peek() == "or":
            self._advance()
            node = ("or", node, self._parse_and())
        return node

    def _parse_and(self) -> tuple:
        node = self._parse_term()
        while self._peek() == "and":
            self._advance()
            node = ("and", node, self._parse_term())
        return node

    def _parse_term(self) -> tuple:
        field = self._advance()
        if field is None:
            raise self._error("expected a field name")
        if not _FIELD_PATTERN.match(field) or field in _RESERVED:
            raise self._error(f"invalid field name {field!r}")
        operator = self._advance()
        if operator is None:
            raise self._error(f"missing operator after {field!r}")
        if operator not in _OPERATORS:
            raise self._error(f"unsupported operator {operator!r}")
        literal = self._advance()
        if literal is None:
            raise self._error(f"missing literal after {operator!r}")
        return ("cmp", field, operator, _parse_literal(literal))


def _parse_clause(tokens: list[str], index: int) -> tuple:
    head = tokens[0]
    if head == "sort":
        if len(tokens) not in (2, 3):
            raise _syntax(f"clause {index}: sort expects 'sort <field> [asc|desc]'")
        field = tokens[1]
        if not _FIELD_PATTERN.match(field) or field in _RESERVED:
            raise _syntax(f"clause {index}: invalid sort field {field!r}")
        direction = tokens[2] if len(tokens) == 3 else "asc"
        if direction not in _DIRECTIONS:
            raise _syntax(f"clause {index}: invalid sort direction {direction!r}")
        return ("sort", field, direction)
    if head == "limit":
        if len(tokens) != 2:
            raise _syntax(f"clause {index}: limit expects 'limit <count>'")
        if not _INTEGER_PATTERN.match(tokens[1]) or tokens[1].startswith("-"):
            raise _syntax(f"clause {index}: limit must be a non-negative integer")
        return ("limit", int(tokens[1]))
    return ("filter", _Parser(tokens, index).parse())


def _resolve(record: Mapping[str, Any], field: str) -> Any:
    value: Any = record
    for part in field.split("."):
        if isinstance(value, Mapping) and part in value:
            value = value[part]
        else:
            return MISSING
    return value


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _compare(value: Any, operator: str, literal: tuple[str, Any]) -> bool:
    kind, expected = literal

    if operator == "contains":
        if kind != "string":
            raise QueryTypeError("'contains' requires a quoted string literal")
        if value is MISSING or value is None:
            return False
        if not isinstance(value, str):
            raise QueryTypeError(
                f"'contains' requires a string field, received {type(value).__name__}"
            )
        return expected in value

    if kind == "null":
        if operator not in ("==", "!="):
            raise QueryTypeError("null supports only '==' and '!='")
        is_null = value is MISSING or value is None
        return is_null if operator == "==" else not is_null

    if value is MISSING or value is None:
        return operator == "!="

    if kind == "number":
        if not _is_number(value):
            raise QueryTypeError(
                f"expected a number field, received {type(value).__name__}"
            )
    elif kind == "bool":
        if not isinstance(value, bool):
            raise QueryTypeError(
                f"expected a boolean field, received {type(value).__name__}"
            )
        if operator not in ("==", "!="):
            raise QueryTypeError("booleans support only '==' and '!='")
    else:
        if not isinstance(value, str):
            raise QueryTypeError(
                f"expected a string field, received {type(value).__name__}"
            )

    if operator == "==":
        return bool(value == expected)
    if operator == "!=":
        return bool(value != expected)
    if operator == ">":
        return bool(value > expected)
    if operator == ">=":
        return bool(value >= expected)
    if operator == "<":
        return bool(value < expected)
    return bool(value <= expected)


def _evaluate(node: tuple, record: Mapping[str, Any]) -> bool:
    kind = node[0]
    if kind == "and":
        return _evaluate(node[1], record) and _evaluate(node[2], record)
    if kind == "or":
        return _evaluate(node[1], record) or _evaluate(node[2], record)
    _, field, operator, literal = node
    return _compare(_resolve(record, field), operator, literal)


def _sort_records(records: list[Mapping[str, Any]], field: str, direction: str) -> list:
    decorated = [(record, _resolve(record, field)) for record in records]
    nulls = [record for record, value in decorated if value is MISSING or value is None]
    values = [(record, value) for record, value in decorated if not (value is MISSING or value is None)]

    if values:
        if all(_is_number(value) for _, value in values):
            pass
        elif all(isinstance(value, str) for _, value in values):
            pass
        else:
            raise QueryTypeError(
                f"cannot sort field {field!r} containing mixed or unsupported types"
            )
        values.sort(key=lambda pair: pair[1], reverse=direction == "desc")

    return [record for record, _ in values] + nulls


def run_query(records: Iterable[Mapping[str, Any]], query: str) -> list[Mapping[str, Any]]:
    """Filter, order, and truncate ``records`` according to ``query``."""
    if not isinstance(query, str):
        raise QuerySyntaxError("query must be a string")
    if not query.strip():
        raise QuerySyntaxError("query must not be empty")

    clauses = _split_pipeline(query)
    materialized = list(records)
    for record in materialized:
        if not isinstance(record, Mapping):
            raise QueryTypeError(
                f"records must be mappings, received {type(record).__name__}"
            )

    current: list[Mapping[str, Any]] = materialized
    for index, raw_clause in enumerate(clauses):
        tokens = _TOKEN_PATTERN.findall(raw_clause)
        if not tokens:
            raise _syntax(f"clause {index}: empty clause")
        clause = _parse_clause(tokens, index)
        if clause[0] == "filter":
            expression = clause[1]
            current = [record for record in current if _evaluate(expression, record)]
        elif clause[0] == "sort":
            current = _sort_records(current, clause[1], clause[2])
        else:
            current = current[: clause[1]]
    return current
