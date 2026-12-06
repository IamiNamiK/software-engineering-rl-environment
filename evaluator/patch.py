"""Submission handling: unified diffs, overlays, and repository bootstrapping."""

from __future__ import annotations

import fnmatch
import os
import shutil
import subprocess
from pathlib import Path
from typing import Iterable, Sequence

from evaluator.errors import PatchError


def _decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def _run_git(args: Sequence[str], cwd: Path, *, input_text: str | None = None) -> subprocess.CompletedProcess:
    """Run git with byte-exact stdin so line endings survive unchanged."""
    try:
        return subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            input=None if input_text is None else input_text.encode("utf-8"),
            capture_output=True,
            check=False,
        )
    except FileNotFoundError as exc:  # pragma: no cover - depends on host
        raise PatchError("git executable is not available on PATH") from exc


def touched_paths(diff_text: str) -> list[str]:
    """Extract repository-relative paths from a unified diff."""
    paths: list[str] = []
    for line in diff_text.splitlines():
        if not line.startswith("+++ "):
            continue
        candidate = line[4:].strip()
        if candidate == "/dev/null":
            continue
        if candidate.startswith("b/"):
            candidate = candidate[2:]
        if candidate and candidate not in paths:
            paths.append(candidate)
    return paths


def find_violations(paths: Iterable[str], forbidden_patterns: Iterable[str]) -> list[str]:
    """Return diff paths that match a forbidden path pattern."""
    violations: list[str] = []
    patterns = [pattern.strip() for pattern in forbidden_patterns if pattern.strip()]
    for path in paths:
        normalized = path.replace("\\", "/").lstrip("./")
        for pattern in patterns:
            if fnmatch.fnmatch(normalized, pattern):
                violations.append(path)
                break
            if pattern.endswith("/**") and normalized.startswith(pattern[:-3].rstrip("/") + "/"):
                violations.append(path)
                break
    return violations


def apply_patch(repo_dir: str | Path, diff_text: str) -> list[str]:
    """Apply a unified diff to ``repo_dir`` and return the touched paths."""
    if not diff_text.strip():
        raise PatchError("submission patch is empty")
    directory = Path(repo_dir)
    if not directory.is_dir():
        raise PatchError(f"patch target {directory} is not a directory")

    paths = touched_paths(diff_text)
    if not paths:
        raise PatchError("submission patch contains no file headers")

    arguments = [
        "-c",
        "core.autocrlf=false",
        "-c",
        "core.eol=lf",
        "apply",
        "-p1",
        "--whitespace=nowarn",
    ]
    attempts = (
        [*arguments, "-"],
        [*arguments, "--ignore-space-change", "-"],
    )
    stderr = ""
    for attempt in attempts:
        result = _run_git(attempt, directory, input_text=diff_text)
        if result.returncode == 0:
            return paths
        stderr = _decode(result.stderr or result.stdout).strip()
    raise PatchError(f"git apply rejected the patch: {stderr}")


def read_patch(path: str | Path) -> str:
    """Read a patch without newline translation so hunk content stays exact."""
    patch_path = Path(path)
    try:
        return patch_path.read_bytes().decode("utf-8", errors="replace")
    except OSError as exc:
        raise PatchError(f"cannot read patch {patch_path}: {exc}") from exc


def overlay_tree(source_dir: str | Path, target_dir: str | Path) -> list[str]:
    """Copy every file from ``source_dir`` into ``target_dir``, replacing versions.

    The overlay is used for golden reference solutions: a task only stores the
    files that differ from the broken repository state.
    """
    source = Path(source_dir)
    target = Path(target_dir)
    if not source.is_dir():
        raise PatchError(f"overlay source {source} is not a directory")
    written: list[str] = []
    for origin in sorted(source.rglob("*")):
        if origin.is_dir():
            continue
        relative = origin.relative_to(source)
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, destination)
        written.append(relative.as_posix())
    if not written:
        raise PatchError(f"overlay source {source} contains no files")
    return written


def init_repository(directory: str | Path, *, message: str = "Initial task state") -> None:
    """Initialise a git repository so agent changes can be captured as a diff."""
    path = Path(directory)
    environment = os.environ.copy()
    environment.setdefault("GIT_AUTHOR_NAME", "Task Environment")
    environment.setdefault("GIT_AUTHOR_EMAIL", "tasks@example.invalid")
    environment.setdefault("GIT_COMMITTER_NAME", environment["GIT_AUTHOR_NAME"])
    environment.setdefault("GIT_COMMITTER_EMAIL", environment["GIT_AUTHOR_EMAIL"])

    commands = (
        ["-c", "core.autocrlf=false", "init", "--quiet"],
        ["config", "core.autocrlf", "false"],
        ["config", "core.eol", "lf"],
        ["add", "--all"],
        [
            "-c",
            "user.name=Task Environment",
            "-c",
            "user.email=tasks@example.invalid",
            "commit",
            "--quiet",
            "-m",
            message,
        ],
    )
    for command in commands:
        try:
            result = subprocess.run(
                ["git", *command],
                cwd=str(path),
                capture_output=True,
                env=environment,
                check=False,
            )
        except FileNotFoundError as exc:  # pragma: no cover - depends on host
            raise PatchError("git executable is not available on PATH") from exc
        if result.returncode != 0:
            stderr = _decode(result.stderr or result.stdout).strip()
            raise PatchError(f"git {' '.join(command)} failed for {path}: {stderr}")
