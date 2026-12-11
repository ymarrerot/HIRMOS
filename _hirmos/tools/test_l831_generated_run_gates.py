#!/usr/bin/env python3
"""Focused fixtures for PROD-L8.31 generated-run mechanical gates.

This runner executes only the L8.31 generated-run gate cases from the broader
validator regression suite. It is intentionally small. Cases run with bounded
parallelism, each in its own fixture copy with a validator subprocess whose
output is written to a file, which avoids stdout pipe blocking in constrained
containers. `--case NAME` runs a single case.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUITE_PATH = HERE / "test_validator_regressions.py"
MAX_WORKERS = 4
REQUIRED_CASE_COUNT = 7
# Validator static guard phrase: expected at least 7 L8.31 focused cases


def _load_suite():
    spec = importlib.util.spec_from_file_location("hirmos_validator_regressions", SUITE_PATH)
    if spec is None or spec.loader is None:
        raise SystemExit("FAIL: could not load test_validator_regressions.py")
    suite = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = suite
    spec.loader.exec_module(suite)
    return suite


def _selected_cases(suite):
    return [case for case in suite.CASES if case.name.startswith("L8.31")]


def main() -> int:
    suite = _load_suite()
    cases = _selected_cases(suite)
    if len(cases) < REQUIRED_CASE_COUNT:
        print(f"FAIL: expected at least {REQUIRED_CASE_COUNT} L8.31 focused cases, found {len(cases)}")
        return 1
    return suite.run_focused_cli(
        cases,
        sys.argv,
        label="L8.31",
        title="HIRMOS L8.31 generated-run gate fixtures",
        case_title="HIRMOS L8.31 generated-run gate fixture",
        workers=MAX_WORKERS,
    )


if __name__ == "__main__":
    raise SystemExit(main())
