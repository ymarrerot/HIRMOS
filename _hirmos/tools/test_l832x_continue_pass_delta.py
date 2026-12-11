#!/usr/bin/env python3
"""Focused fixtures for PROD-L8.32X continue pass delta recording."""
from __future__ import annotations

import json
from pathlib import Path

from _fixture_support import assert_rejected, clean_session_fixture, run_cases, run_validator, write_active_state
from test_validator_regressions import _l831a_full_bootstrap, _l834_fixture_testing_posture

SESSION_ID = '2026-06-29-001'
TIMESTAMP = '2026-06-29T00:00:00Z'


def write_pass_register(session: Path, pass_types: tuple[str, ...]) -> None:
    rows = ''.join(
        f'| {number} | hirmos continue | {pass_type} | NO_SCOPE_CHANGE | NO_SCOPE_CHANGE | '
        'SESSION_LEDGER.md | fixture evidence | PASS | hirmos continue |\n'
        for number, pass_type in enumerate(pass_types, 1)
    )
    template = Path(__file__).resolve().parents[1] / 'core/templates/session/SESSION_LEDGER.md'
    register = template.read_text().split('## Continuation Pass Register\n', 1)[1].split('### Continue Pass <n>', 1)[0]
    (session / 'SESSION_LEDGER.md').write_text(
        '# Session Ledger\n\n## Continuation Pass Register\n' + register + rows
    )


def write_active_fixture(root: Path, pass_types: tuple[str, ...]) -> None:
    write_active_state(root, SESSION_ID, timestamp=TIMESTAMP, stage='implementation', continuation_pass=3)
    (root / 'session/SESSION_SCOPE.md').write_text(
        '# Session Scope\n\nDelivery governance active: NO\n' + _l834_fixture_testing_posture()
    )
    write_pass_register(root / 'session', pass_types)
    from _fixture_support import write_empty_unresolved_review_fixture
    write_empty_unresolved_review_fixture(root)


def write_archived_fixture(root: Path, pass_types: tuple[str, ...]) -> None:
    archive = root / 'system/history/sessions' / SESSION_ID
    (archive / 'bootstrap').mkdir(parents=True)
    state = json.loads((root / 'session/SESSION_STATE.json').read_text())
    state.update(
        status='closed',
        session_id=SESSION_ID,
        lifecycle_stage='closed',
        continuation_pass=3,
        created_at=TIMESTAMP,
        updated_at='2026-06-29T01:00:00Z',
        run_context={'source': 'fixture'},
    )
    (archive / 'SESSION_STATE.json').write_text(json.dumps(state, indent=2) + '\n')
    (archive / 'bootstrap/BOOTSTRAP_REPORT.md').write_text(_l831a_full_bootstrap())
    write_pass_register(archive, pass_types)


def test_active_continue_pass_register_matches_state_passes() -> None:
    with clean_session_fixture('hirmos-l832x-') as root:
        write_active_fixture(root, ('ACCEPTANCE_ONLY', 'VALIDATION_ONLY', 'CORRECTIVE_PASS'))
        result = run_validator(root)
        assert result.returncode == 0, result.stdout


def test_active_continue_pass_register_mismatch_fails() -> None:
    with clean_session_fixture('hirmos-l832x-') as root:
        write_active_fixture(root, ('ACCEPTANCE_ONLY',))
        assert_rejected(
            run_validator(root),
            'PROD-L8.32X FACT: session/SESSION_LEDGER.md Continuation Pass Register: expected unique ascending continue passes 1..3; recorded [1] (SESSION_STATE.json continuation_pass=3)',
        )


def test_stale_legacy_state_mirrors_cannot_replace_pass_register() -> None:
    with clean_session_fixture('hirmos-l832x-') as root:
        write_active_fixture(root, ('ACCEPTANCE_ONLY', 'VALIDATION_ONLY', 'CORRECTIVE_PASS'))
        ledger = root / 'session/SESSION_LEDGER.md'
        ledger.write_text(ledger.read_text() + (
            '\n## Active / Pre-Close Machine Command State Concordance\n'
            '| Field | SESSION_STATE.json value | SESSION_LEDGER.md value | Concordance | Notes |\n'
            '|---|---|---|---|---|\n'
            '| continuation_pass | 3 | 1 | MISMATCH | legacy view |\n'
        ))
        state_path = root / 'session/SESSION_STATE.json'
        state = json.loads(state_path.read_text())
        state['_derived_command_state'] = {'validity': 'STALE'}
        state_path.write_text(json.dumps(state, indent=2) + '\n')

        result = run_validator(root)
        assert result.returncode == 0, result.stdout

        state['continuation_pass'] = 1
        state_path.write_text(json.dumps(state, indent=2) + '\n')
        assert_rejected(
            run_validator(root),
            'PROD-L8.32X FACT: session/SESSION_LEDGER.md Continuation Pass Register: expected unique ascending continue passes 1..1; recorded [1, 2, 3] (SESSION_STATE.json continuation_pass=1)',
        )


def test_archived_continue_pass_register_matches_state_passes() -> None:
    with clean_session_fixture('hirmos-l832x-') as root:
        write_archived_fixture(root, ('ACCEPTANCE_ONLY', 'VALIDATION_ONLY', 'CORRECTIVE_PASS'))
        result = run_validator(root)
        assert result.returncode == 0, result.stdout


def test_archived_continue_pass_register_mismatch_fails() -> None:
    with clean_session_fixture('hirmos-l832x-') as root:
        write_archived_fixture(root, ('ACCEPTANCE_ONLY',))
        assert_rejected(
            run_validator(root),
            f'PROD-L8.32X archived continuation pass mismatch in system/history/sessions/{SESSION_ID}: '
            'SESSION_STATE continuation_pass=3, ledger latest pass=1',
        )


def test_template_register_equivalent_formats_and_pass_zero() -> None:
    with clean_session_fixture('hirmos-l832x-') as root:
        write_active_fixture(root, ('ACCEPTANCE_ONLY', 'VALIDATION_ONLY', 'CORRECTIVE_PASS'))
        ledger = root / 'session/SESSION_LEDGER.md'
        text = ledger.read_text().replace('| 1 | hirmos continue | ACCEPTANCE_ONLY | NO_SCOPE_CHANGE',
            '| 0 | hirmos start | START | NO_SCOPE_CHANGE | NO_SCOPE_CHANGE | SESSION_LEDGER.md | start evidence | PASS | hirmos continue |\n\n'
            '| 1 | `hirmos continue` | ACCEPTANCE_ONLY | NO_SCOPE_CHANGE')
        text = text.replace('| 2 | hirmos continue |', '\n| 2 | `hirmos continue "Validate"` |')
        text += '\n## Command Timeline\n| Seq | Command | Result |\n|---|---|---|\n| 99 | hirmos continue | PASS |\n\n### Continue Pass 99\nHistorical note only.\n'
        ledger.write_text(text)
        result = run_validator(root)
        assert result.returncode == 0, result.stdout
        assert ledger.read_text() == text


def test_missing_real_pass_cannot_be_supplied_by_example_or_other_owner() -> None:
    for substitute in ('fence', 'heading', 'other table'):
        with clean_session_fixture('hirmos-l832x-') as root:
            write_active_fixture(root, ('ACCEPTANCE_ONLY', 'VALIDATION_ONLY', 'CORRECTIVE_PASS'))
            ledger = root / 'session/SESSION_LEDGER.md'
            text = ledger.read_text()
            row = next(line for line in text.splitlines() if line.startswith('| 2 | hirmos continue |'))
            text = text.replace(row + '\n', '')
            text += {'fence': '\n```md\n'+row+'\n```\n', 'heading': '\n### Continue Pass 2\n',
                     'other table': '\n## Unrelated history\n| Pass | Command | Pass type |\n|---|---|---|\n'+row+'\n'}[substitute]
            ledger.write_text(text)
            result = run_validator(root)
            assert result.returncode == 1 and 'expected unique ascending continue passes 1..3; recorded [1, 3]' in result.stdout, result.stdout


def test_ambiguous_or_wrong_pass_sequence_fails() -> None:
    for mutation in ('duplicate', 'reorder', 'shell suffix', 'authorizing start', 'second owner'):
        with clean_session_fixture('hirmos-l832x-') as root:
            write_active_fixture(root, ('ACCEPTANCE_ONLY', 'VALIDATION_ONLY', 'CORRECTIVE_PASS'))
            ledger = root / 'session/SESSION_LEDGER.md'
            text = ledger.read_text()
            row = next(line for line in text.splitlines() if line.startswith('| 2 | hirmos continue |'))
            if mutation == 'duplicate': text = text.replace(row, row+'\n'+row)
            elif mutation == 'reorder': text = text.replace('| 2 | hirmos continue', '| 4 | hirmos continue').replace('| 3 | hirmos continue', '| 2 | hirmos continue').replace('| 4 | hirmos continue', '| 3 | hirmos continue')
            elif mutation == 'shell suffix': text = text.replace('| 2 | hirmos continue |', '| 2 | hirmos continue "x"; echo no |')
            elif mutation == 'authorizing start': text = text.replace('| 1 | hirmos continue | ACCEPTANCE_ONLY', '| 0 | hirmos start | ACCEPTANCE_ONLY')
            else: text += '\n## Continuation Pass Register\n'
            ledger.write_text(text)
            result = run_validator(root)
            assert result.returncode == 1 and 'FAIL: PROD-L8.32X FACT: session/SESSION_LEDGER.md Continuation Pass Register:' in result.stdout, result.stdout


def test_historical_pass_zero_short_separator_is_nonauthorizing() -> None:
    with clean_session_fixture('hirmos-l832x-') as root:
        write_active_state(root, SESSION_ID, timestamp=TIMESTAMP, stage='implementation_readiness', continuation_pass=0)
        (root / 'session/SESSION_SCOPE.md').write_text('# Session Scope\n\nDelivery governance active: NO\n' + _l834_fixture_testing_posture())
        ledger = root / 'session/SESSION_LEDGER.md'
        write_pass_register(root / 'session', ())
        text = ledger.read_text().replace('|---:|---|---|---|---|---|---|---|---|', '|---:|---|---|---|---|---|---|---|')
        text += '| 0 | hirmos start | BASELINE_INTAKE | proposed | pending | SESSION_LEDGER.md | intake | PASS | hirmos continue |\n'
        ledger.write_text(text)
        from _fixture_support import write_empty_unresolved_review_fixture
        write_empty_unresolved_review_fixture(root)
        text = ledger.read_text()
        result = run_validator(root)
        assert result.returncode == 0, result.stdout
        ledger.write_text(text.replace('BASELINE_INTAKE', 'ACCEPTANCE_ONLY'))
        result = run_validator(root)
        assert result.returncode == 1 and 'Pass 0 must be one optional nonauthorizing' in result.stdout, result.stdout


def test_new_archive_with_equivalent_format_and_unrelated_heading_passes() -> None:
    with clean_session_fixture('hirmos-l832x-') as root:
        write_archived_fixture(root, ('ACCEPTANCE_ONLY', 'VALIDATION_ONLY', 'CORRECTIVE_PASS'))
        ledger = root / 'system/history/sessions' / SESSION_ID / 'SESSION_LEDGER.md'
        text = ledger.read_text().replace('| 3 | hirmos continue |', '\n| 3 | `hirmos continue "Execute"` |') + '\n## Unrelated section\n### Continue Pass 99\n'
        ledger.write_text(text)
        result = run_validator(root)
        assert result.returncode == 0, result.stdout
        assert ledger.read_text() == text


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'PROD-L8.32X focused fixtures'))
