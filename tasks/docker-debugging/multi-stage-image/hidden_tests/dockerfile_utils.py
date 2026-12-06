"""Static Dockerfile parsing helpers for the hidden suite."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable

Instruction = tuple[str, str]


def parse_instructions(text: str) -> list[Instruction]:
    """Return ``(INSTRUCTION, arguments)`` pairs, joining continuations."""
    instructions: list[Instruction] = []
    buffer = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.endswith("\\"):
            buffer += line[:-1].rstrip() + " "
            continue
        buffer += line
        pieces = buffer.split(None, 1)
        instructions.append((pieces[0].upper(), pieces[1].strip() if len(pieces) > 1 else ""))
        buffer = ""
    if buffer.strip():
        pieces = buffer.split(None, 1)
        instructions.append((pieces[0].upper(), pieces[1].strip() if len(pieces) > 1 else ""))
    return instructions


def stage_blocks(instructions: Iterable[Instruction]) -> list[dict]:
    """Group instructions by ``FROM`` stage."""
    stages: list[dict] = []
    for instruction, arguments in instructions:
        if instruction == "FROM":
            match = re.search(r"\bAS\s+(\S+)\s*$", arguments, re.IGNORECASE)
            stages.append(
                {
                    "image": arguments,
                    "name": match.group(1).lower() if match else None,
                    "instructions": [],
                }
            )
        elif stages:
            stages[-1]["instructions"].append((instruction, arguments))
    return stages


def stage_named(stages: list[dict], name: str) -> dict | None:
    for stage in stages:
        if stage["name"] == name:
            return stage
    return None


def instruction_indexes(instructions: list[Instruction], name: str) -> list[int]:
    return [
        index
        for index, (instruction, _) in enumerate(instructions)
        if instruction == name.upper()
    ]


def dockerignore_patterns(text: str) -> list[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def is_exec_form(arguments: str) -> bool:
    try:
        parsed = json.loads(arguments)
    except json.JSONDecodeError:
        return False
    return isinstance(parsed, list) and all(isinstance(item, str) for item in parsed)


def parse_env(arguments: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for token in arguments.split():
        if "=" in token:
            key, _, value = token.partition("=")
            values[key] = value
    return values


def read_repository_file(root: Path, name: str) -> str:
    path = root / name
    assert path.is_file(), f"expected {name} to exist"
    return path.read_text(encoding="utf-8")
