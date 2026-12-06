"""JUnit XML ingestion.

Hidden tests are always executed through pytest and reported through the
standard ``--junitxml`` channel, which keeps result collection independent of
any pytest plugin and avoids shell-output parsing.
"""

from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

from evaluator.models import TestCaseResult

_OUTCOME_BY_TAG = {"failure": "failed", "error": "error", "skipped": "skipped"}


def parse_junit_xml(path: str | Path) -> list[TestCaseResult]:
    """Return one result per ``<testcase>`` element; empty when the file is absent."""
    report = Path(path)
    if not report.is_file():
        return []
    try:
        tree = ElementTree.parse(report)
    except ElementTree.ParseError:
        return []

    cases: list[TestCaseResult] = []
    for element in tree.getroot().iter("testcase"):
        classname = element.attrib.get("classname", "")
        name = element.attrib.get("name", "<unnamed>")
        node_id = f"{classname}::{name}" if classname else name
        outcome = "passed"
        message: str | None = None
        for child in element:
            mapped = _OUTCOME_BY_TAG.get(child.tag)
            if mapped is None:
                continue
            outcome = mapped
            detail = (child.attrib.get("message") or child.text or "").strip()
            message = f"{child.tag}: {detail}" if detail else child.tag
            break
        if element.attrib.get("status") == "skipped" and outcome == "passed":
            outcome = "skipped"
        try:
            duration = float(element.attrib.get("time", "0") or 0.0)
        except ValueError:
            duration = 0.0
        cases.append(
            TestCaseResult(
                node_id=node_id,
                outcome=outcome,
                duration_seconds=duration,
                message=message,
            )
        )
    return cases
