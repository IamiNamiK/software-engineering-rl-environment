"""JUnit XML parsing tests."""

from __future__ import annotations

from pathlib import Path

from evaluator.junit import parse_junit_xml

JUNIT_DOCUMENT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="hidden" tests="4" failures="1" errors="1" skipped="1">
    <testcase classname="test_mod" name="test_pass" time="0.01"/>
    <testcase classname="test_mod" name="test_fail" time="0.02">
      <failure message="boom">trace</failure>
    </testcase>
    <testcase classname="test_mod" name="test_error" time="0.03">
      <error message="crash">trace</error>
    </testcase>
    <testcase classname="test_mod" name="test_skip" time="0.00">
      <skipped message="not today"/>
    </testcase>
  </testsuite>
</testsuites>
"""


def test_parses_every_outcome(tmp_path: Path) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(JUNIT_DOCUMENT, encoding="utf-8")

    cases = {case.node_id: case for case in parse_junit_xml(report)}
    assert set(cases) == {
        "test_mod::test_pass",
        "test_mod::test_fail",
        "test_mod::test_error",
        "test_mod::test_skip",
    }
    assert cases["test_mod::test_pass"].outcome == "passed"
    assert cases["test_mod::test_fail"].outcome == "failed"
    assert "boom" in (cases["test_mod::test_fail"].message or "")
    assert cases["test_mod::test_error"].outcome == "error"
    assert cases["test_mod::test_skip"].outcome == "skipped"
    assert cases["test_mod::test_fail"].duration_seconds == 0.02


def test_missing_report_returns_no_cases(tmp_path: Path) -> None:
    assert parse_junit_xml(tmp_path / "absent.xml") == []


def test_malformed_report_returns_no_cases(tmp_path: Path) -> None:
    report = tmp_path / "broken.xml"
    report.write_text("<testsuites>", encoding="utf-8")
    assert parse_junit_xml(report) == []
