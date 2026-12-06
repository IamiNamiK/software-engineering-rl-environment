"""Submission handling tests."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from evaluator.errors import PatchError
from evaluator.patch import (
    apply_patch,
    find_violations,
    init_repository,
    overlay_tree,
    touched_paths,
)

requires_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is required")

SAMPLE_DIFF = """diff --git a/pkg/module.py b/pkg/module.py
--- a/pkg/module.py
+++ b/pkg/module.py
@@ -1 +1 @@
-VALUE = 1
+VALUE = 2
diff --git a/_hidden_tests/test_new.py b/_hidden_tests/test_new.py
--- /dev/null
+++ b/_hidden_tests/test_new.py
@@ -0,0 +1 @@
+def test_ok(): pass
"""


def test_touched_paths_ignores_deleted_files_and_prefixes() -> None:
    diff = SAMPLE_DIFF + "--- a/removed.py\n+++ /dev/null\n"
    assert touched_paths(diff) == ["pkg/module.py", "_hidden_tests/test_new.py"]


def test_find_violations_matches_globs() -> None:
    paths = ["pkg/module.py", "_hidden_tests/test_new.py", "docs/README.md"]
    assert find_violations(paths, ["_hidden_tests/**"]) == ["_hidden_tests/test_new.py"]
    assert find_violations(paths, ["docs/*"]) == ["docs/README.md"]
    assert find_violations(paths, ["tests/**"]) == []


def test_empty_patch_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(PatchError):
        apply_patch(tmp_path, "   \n")


def test_patch_without_headers_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(PatchError):
        apply_patch(tmp_path, "this is not a diff\n")


def test_overlay_replaces_files_and_creates_directories(tmp_path: Path) -> None:
    source = tmp_path / "solution"
    target = tmp_path / "repo"
    (source / "pkg").mkdir(parents=True)
    (source / "pkg" / "module.py").write_text("VALUE = 9\n", encoding="utf-8")
    (target / "pkg").mkdir(parents=True)
    (target / "pkg" / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
    (target / "pkg" / "unrelated.py").write_text("KEEP = True\n", encoding="utf-8")

    written = overlay_tree(source, target)
    assert written == ["pkg/module.py"]
    assert (target / "pkg" / "module.py").read_text(encoding="utf-8") == "VALUE = 9\n"
    assert (target / "pkg" / "unrelated.py").is_file()


def test_empty_overlay_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "empty"
    source.mkdir()
    with pytest.raises(PatchError):
        overlay_tree(source, tmp_path)


@requires_git
def test_apply_patch_round_trip(tmp_path: Path) -> None:
    base = tmp_path / "base"
    (base / "pkg").mkdir(parents=True)
    (base / "pkg" / "module.py").write_text("VALUE = 1\n", encoding="utf-8", newline="\n")
    init_repository(base)

    staged = tmp_path / "staged"
    shutil.copytree(base, staged)
    (staged / "pkg" / "module.py").write_text("VALUE = 2\n", encoding="utf-8", newline="\n")
    diff = subprocess.run(
        ["git", "diff"],
        cwd=staged,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")

    applied = apply_patch(base, diff)
    assert applied == ["pkg/module.py"]
    assert (base / "pkg" / "module.py").read_bytes() == b"VALUE = 2\n"


@requires_git
def test_invalid_git_configuration_is_reported(tmp_path: Path) -> None:
    with pytest.raises(PatchError):
        apply_patch(tmp_path, SAMPLE_DIFF)
