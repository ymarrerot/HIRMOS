#!/usr/bin/env python3
"""Focused fixtures for PROD-L8.34 governed automated testing and test integrity."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _fixture_support import assert_rejected, clean_session_fixture, fixture_cli_path, replace_text, run_cases, run_validator

from test_l833a_continue_integration_gate import write_authorized_iu_entry
from test_validator_regressions import _l834_fixture_testing_posture, mutate_single_session_not_applicable_readiness

HERE = Path(__file__).resolve().parent
HIRMOS = HERE.parent
ROOT = HIRMOS.parent.parent
CLI = fixture_cli_path(ROOT)


def assert_contains(path: Path, phrase: str) -> None:
    assert path.exists(), f'missing {path}'
    body = path.read_text(errors='ignore')
    assert phrase in body, f'{path} missing {phrase!r}'


def copy_hirmos(prefix: str) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix=prefix))
    shutil.copytree(HIRMOS, tmp / '_hirmos', ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store'))
    return tmp


def test_testing_contract_and_integrity_surfaces() -> None:
    required = {
        'core/protocol/VALIDATION_AND_EVIDENCE.md': [
            'Governed automated testing and test integrity',
            'The test delta must be explainable by the behavioral-authority delta',
            'FAILING implementation',
        ],
        'core/templates/session/SESSION_SCOPE.md': [
            'Automated Testing Posture',
            'Unit-test posture: REQUIRED | NOT_APPLICABLE | COVERED_ELSEWHERE',
            'Material behaviors requiring unit tests / isolated automated tests',
        ],
        'core/templates/session/implementation-units/IU.md': [
            'Automated Testing Posture',
            'Test delta classification(s)',
            'Orphan/stale tests or fixtures removed',
        ],
        'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': [
            'Do not respond to a failing valid test',
            'INVALID_TEST_CORRECTION',
        ],
        'extensions/implementation-agent/capabilities/implementation-unit-review/entrypoints/default.md': [
            'Test integrity and lifecycle review',
            'weakened while its behavioral authority remained unchanged',
        ],
    }
    for rel, phrases in required.items():
        for phrase in phrases:
            assert_contains(HIRMOS / rel, phrase)


def test_testing_policy_stays_lightweight_and_repository_native() -> None:
    protocol = (HIRMOS / 'core/protocol/VALIDATION_AND_EVIDENCE.md').read_text(errors='ignore')
    scope = (HIRMOS / 'core/templates/session/SESSION_SCOPE.md').read_text(errors='ignore')
    methodology = (HIRMOS / 'docs/2-methodology/implementation-evidence-and-claim-reconciliation.md').read_text(errors='ignore')
    assert 'Reuse the project\'s existing test framework' in protocol
    assert 'no universal numeric coverage threshold' in protocol
    assert 'HIRMOS does not impose a universal coverage percentage' in scope
    assert 'does not create `TEST_PLAN.md` or `TEST_REPORT.md` by default' in methodology


def test_cursor_projection_contains_test_integrity_rule() -> None:
    project = copy_hirmos('hirmos-l834-cursor-')
    try:
        result = subprocess.run(
            ['node', str(CLI), 'init', str(project), '--integration', 'cursor', '--offline'],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        assert result.returncode == 0, result.stdout
        assert_contains(project / '.cursor/commands/hirmos-continue.md', 'Governed automated testing and test integrity')
        assert_contains(project / '.cursor/commands/hirmos-continue.md', 'Do not weaken, skip, delete, trivialize, over-mock, or loosen still-valid behavioral tests merely to obtain PASS')
        assert_contains(project / '.cursor/skills/hirmos-continue/SKILL.md', 'For reproducible defects, add a focused regression test when practical')
    finally:
        shutil.rmtree(project, ignore_errors=True)


def test_active_session_requires_testing_posture() -> None:
    project = copy_hirmos('hirmos-l834-active-session-')
    try:
        hirmos = project / '_hirmos'
        mutate_single_session_not_applicable_readiness(hirmos)
        baseline = run_validator(hirmos)
        assert baseline.returncode == 0, baseline.stdout

        replace_text(hirmos / 'session/SESSION_SCOPE.md', _l834_fixture_testing_posture(), '')
        assert_rejected(run_validator(hirmos), 'PROD-L8.34 active SESSION_SCOPE.md missing Automated Testing Posture')
    finally:
        shutil.rmtree(project, ignore_errors=True)


def test_validator_rejects_missing_testing_contract_surface() -> None:
    project = copy_hirmos('hirmos-l834-validator-')
    try:
        hirmos = project / '_hirmos'
        replace_text(hirmos / 'core/templates/session/implementation-units/IU.md', 'Automated Testing Posture', 'Test Notes', all_matches=True)
        assert_rejected(
            run_validator(hirmos),
            'PROD-L8.34 core/templates/session/implementation-units/IU.md missing test-integrity phrase: Automated Testing Posture',
        )
    finally:
        shutil.rmtree(project, ignore_errors=True)


def test_materialized_active_iu_requires_testing_posture() -> None:
    with clean_session_fixture('hirmos-l834-active-iu-') as root:
        write_authorized_iu_entry(root)
        baseline = run_validator(root)
        assert baseline.returncode == 0, baseline.stdout

        iu_path = 'session/implementation-units/IU-01.md'
        iu = root / iu_path
        body = iu.read_text()
        start = body.index('## Automated Testing Posture\n')
        end = body.index('## Verification Commands / Checks\n', start)
        replace_text(iu, body[start:end], '')

        result = run_validator(root)
        assert_rejected(result, f'PROD-L8.34 active IU missing Automated Testing Posture: {iu_path}')
        assert_rejected(result, f'PROD-L8.34 active IU missing concrete Unit-test posture: {iu_path}')


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'PROD-L8.34 focused fixtures'))
