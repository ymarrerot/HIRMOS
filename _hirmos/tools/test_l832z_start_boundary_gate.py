#!/usr/bin/env python3
"""Focused fixtures for PROD-L8.32Z start non-implementation boundary; expected at least 3 L8.32Z focused cases."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

from _fixture_support import (
    assert_rejected, clean_session_fixture, replace_text, run_cases, run_validator, write_active_state,
)
from test_l833a_continue_integration_gate import write_unauthorized_iu_edit
from test_validator_regressions import _l834_fixture_testing_posture


def write_scope(root: Path, *, accepted: bool, no_iu_rationale: str) -> None:
    status = 'ACCEPTED' if accepted else 'UNDER_BASELINE_REVIEW'
    baseline = 'YES' if accepted else 'NO'
    edit_auth = 'AUTHORIZED_WITHOUT_IU' if accepted else 'NOT_AUTHORIZED'
    (root / 'session/SESSION_SCOPE.md').write_text(f"""# Session Scope

## 1. Session Identity

- Session ID: 2026-07-06-001
- Scope status: {status}

## 3. Authorized Scope / Outcome

- Authorized outcome: simulated fixture source edit
- Project-file mutation authorized before baseline acceptance: NO
- Baseline acceptance authority recorded: {baseline}
- Material project/source edit authorization: {edit_auth}

## 10. Implementation Boundary and IU Planning Pointers

- IU mode / IU planned: NO
- IU required/requested decision: NOT_REQUIRED
- No-IU rationale, if applicable: {no_iu_rationale}
- Accepted baseline authority is required before any material project/source edit.
""" + _l834_fixture_testing_posture())


def write_material_edit(root: Path, *, baseline_accepted: bool) -> None:
    ledger = '# Session Ledger\n'
    if baseline_accepted:
        ledger += """
## Continuation Pass Register
| Pass | Command | Pass type | Scope effect | Scope impact | Artifacts updated | Evidence pointer | Result | Next command |
|---:|---|---|---|---|---|---|---|---|
| 1 | hirmos continue | ACCEPTANCE_ONLY | BASELINE_ACCEPTED | BASELINE_ACCEPTED | SESSION_SCOPE.md SESSION_LEDGER.md | user baseline acceptance | PASS | hirmos continue |

## Start / Baseline Pre-Edit Gate
| Gate | Required before | Status | Authority source | Evidence pointer | Next allowed transition |
|---|---|---|---|---|---|
| PRE_MATERIAL_EDIT_GATE | first material edit | PASS | accepted baseline and command state | Pre-Material-Edit Ledger Row | material implementation |

## Pre-Material-Edit Ledger Row
- Timestamp: 2026-07-06T00:00:01Z
- Session: 2026-07-06-001, pass 1.
- Source authority: accepted baseline in `SESSION_SCOPE.md`.
- Authorization decision: LIGHTWEIGHT_NO_IU
- Material implementation started: NO
- First material-edit command/event: NOT_STARTED
- Retrospective checkpoint or IU expansion: NO
"""
    ledger += """
## Material Edit Start Record
- Timestamp: 2026-07-06T00:00:02Z
- Pass 1
- Material project/source edits: YES
- Material project-file edits: YES
- Files/areas about to be edited: fixture source files
- Active gate validator result: PASS
"""
    (root / 'session/SESSION_LEDGER.md').write_text(ledger)
    from _fixture_support import write_empty_unresolved_review_fixture
    write_empty_unresolved_review_fixture(root)


def test_material_edit_before_baseline_acceptance_fails() -> None:
    with clean_session_fixture('hirmos-l832z-') as root:
        write_active_state(root, '2026-07-06-001', timestamp='2026-07-06T00:00:00Z',
                           stage='implementation_readiness', continuation_pass=0)
        write_scope(root, accepted=False,
                    no_iu_rationale='Anticipated single bounded fixture edit with one validator check.')
        write_material_edit(root, baseline_accepted=False)
        assert_rejected(run_validator(root), 'PROD-L8.32Z FACT: material edit before accepted baseline authority in session: SESSION_SCOPE.md requires one accepted/amended Scope status and one affirmative Baseline acceptance authority recorded field')


def test_material_edit_after_baseline_acceptance_without_iu_passes() -> None:
    with clean_session_fixture('hirmos-l832z-') as root:
        write_active_state(root, '2026-07-06-001', timestamp='2026-07-06T00:00:00Z',
                           stage='implementation', continuation_pass=1)
        write_scope(root, accepted=True,
                    no_iu_rationale='A single bounded fixture edit with one validator check.')
        write_material_edit(root, baseline_accepted=True)
        result = run_validator(root)
        assert result.returncode == 0, result.stdout


@contextmanager
def split_pass_edit_fixture():
    with clean_session_fixture('hirmos-l832z-split-pass-') as root:
        write_active_state(root, '2026-07-06-001', timestamp='2026-07-06T00:00:00Z',
                           stage='implementation', continuation_pass=2)
        write_scope(root, accepted=True, no_iu_rationale='A single bounded fixture edit.')
        replace_text(root / 'session/SESSION_SCOPE.md', 'Baseline acceptance authority recorded: YES',
                     'Baseline acceptance authority recorded: YES, Continue Pass 1')
        write_material_edit(root, baseline_accepted=True)
        ledger = root / 'session/SESSION_LEDGER.md'
        replace_text(
            ledger, '\n## Start / Baseline Pre-Edit Gate',
            '| 2 | hirmos continue | INITIAL_IMPLEMENTATION | NO_SCOPE_CHANGE | NO_SCOPE_CHANGE | '
            'SESSION_LEDGER.md | scoped fixture edit | PASS | hirmos continue |\n'
            '\n## Start / Baseline Pre-Edit Gate',
        )
        replace_text(ledger, 'Session: 2026-07-06-001, pass 1.', 'Session: 2026-07-06-001, pass 2.')
        replace_text(ledger, '- Pass 1\n', '- Pass 2\n')
        yield root


def test_lightweight_edit_after_earlier_baseline_acceptance_passes() -> None:
    with split_pass_edit_fixture() as root:
        result = run_validator(root)
        assert result.returncode == 0, result.stdout


def test_lightweight_edit_after_explicit_baseline_refusal_fails() -> None:
    for refusal in ('DECLINED', 'REJECTED', 'DENIED'):
        with split_pass_edit_fixture() as root:
            replace_text(root / 'session/SESSION_LEDGER.md', '| user baseline acceptance | PASS |',
                         f'| user baseline acceptance | {refusal} |')
            assert_rejected(
                run_validator(root),
                'session/SESSION_LEDGER.md PRE_MATERIAL_EDIT_GATE (engineering review required): '
                f'Continuation Pass Register baseline acceptance pass 1 Result {refusal} '
                'contradicts pre-edit authorization for Continue pass 2',
            )


def test_iu_mode_still_requires_iu_execution_authorized() -> None:
    with clean_session_fixture('hirmos-l832z-') as root:
        write_unauthorized_iu_edit(root)
        assert_rejected(run_validator(root), 'PROD-L8.32Z IU-mode material edit before IU_EXECUTION_AUTHORIZED in session')


@contextmanager
def explicit_baseline_fixture():
    with split_pass_edit_fixture() as root:
        # Actual shipped baseline gate row/column shape, populated prospectively.
        template = Path(__file__).resolve().parents[1] / 'core/templates/session/SESSION_LEDGER.md'
        row = next(line for line in template.read_text().splitlines() if line.startswith('| BASELINE_ACCEPTED_OR_AMENDED |'))
        cells = row.split('|')
        cells[3] = ' PASS '
        cells[4] = ' SESSION_SCOPE.md accepted baseline '
        cells[5] = ' Continue Pass 1 user acceptance '
        cells[6] = ' implementation '
        ledger = root / 'session/SESSION_LEDGER.md'
        replace_text(ledger, '| PRE_MATERIAL_EDIT_GATE |', '|'.join(cells)+'\n| PRE_MATERIAL_EDIT_GATE |')
        yield root


def test_actual_baseline_gate_passes_and_contradictions_fail() -> None:
    for mutation in ('valid', 'blocked', 'unfilled', 'duplicate', 'detached', 'missing evidence', 'later citation'):
        with explicit_baseline_fixture() as root:
            ledger = root / 'session/SESSION_LEDGER.md'
            text = ledger.read_text()
            row = next(line for line in text.splitlines() if line.startswith('| BASELINE_ACCEPTED_OR_AMENDED |'))
            if mutation == 'blocked': text = text.replace(row, row.replace('| PASS |', '| BLOCKED |'))
            elif mutation == 'unfilled': text = text.replace(row, row.replace('| PASS |', '| PENDING / PASS / BLOCKED / NOT_APPLICABLE |'))
            elif mutation == 'duplicate': text = text.replace(row, row+'\n'+row.replace('| PASS |', '| BLOCKED |'))
            elif mutation == 'detached': text = text.replace(row, row+'\n\n'+row.replace('| PASS |', '| BLOCKED |'))
            elif mutation == 'missing evidence': text = text.replace('Continue Pass 1 user acceptance', '<evidence>')
            elif mutation == 'later citation': text = text.replace('Continue Pass 1 user acceptance', 'Continue Pass 7 user acceptance')
            ledger.write_text(text)
            result = run_validator(root)
            if mutation == 'valid': assert result.returncode == 0, result.stdout
            else: assert result.returncode == 1 and 'FAIL: PROD-L8.32Z FACT: material edit before accepted baseline authority' in result.stdout, result.stdout


def test_actual_scope_decision_not_choice_list_or_unrelated_example() -> None:
    for value in ('YES / NO / PENDING', 'NO', 'YES, Continue Pass 7'):
        with explicit_baseline_fixture() as root:
            replace_text(root / 'session/SESSION_SCOPE.md', 'YES, Continue Pass 1', value)
            result = run_validator(root)
            assert result.returncode == 1 and 'FAIL: PROD-L8.32Z FACT: material edit before accepted baseline authority' in result.stdout, result.stdout
    with explicit_baseline_fixture() as root:
        replace_text(root / 'session/SESSION_SCOPE.md', '- Scope status: ACCEPTED', '```text\n- Scope status: ACCEPTED\n```')
        result = run_validator(root)
        assert result.returncode == 1 and 'FAIL: PROD-L8.32Z FACT: material edit before accepted baseline authority' in result.stdout, result.stdout


def test_later_initial_implementation_does_not_replace_earlier_acceptance() -> None:
    with explicit_baseline_fixture() as root:
        replace_text(root / 'session/SESSION_LEDGER.md', '| 1 | hirmos continue | ACCEPTANCE_ONLY', '| 1 | hirmos continue | VALIDATION_ONLY')
        result = run_validator(root)
        assert result.returncode == 1 and 'lacks a typed applicable baseline acceptance decision' in result.stdout, result.stdout


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'PROD-L8.32Z focused fixtures'))
