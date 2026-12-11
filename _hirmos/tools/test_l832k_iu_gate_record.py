#!/usr/bin/env python3
"""Focused fixtures for the structural IU_EXECUTION_AUTHORIZED gate record.

IU execution authorization is read from the single gate record in the session
ledger and cross-checked against one accepted user decision (the
IU_EXECUTION_AUTHORIZATION continuation pass), the accepted planning pass
before it, the IU plan state and the recorded edit chronology. Narrative text
near the gate name is never authorization.

Every negative case starts from a control that a positive case proves passing
(`write_authorized_control` or `write_pending_control`), applies one mutation
and requires the specific diagnostic. Positive cases exercise the active
session path.

PROSE_NEAR_GATE follows a real generated session ledger in which the gate row
read PENDING while a nearby instruction ended in "to pass". The second row is
verbatim; the first names the IU plan generically to fit a one-IU fixture.

What the pass Result is, and what these fixtures do not guarantee
-----------------------------------------------------------------
The Continuation Pass Register `Result` is the pass's outcome summary. Core gives
it no vocabulary and lets an authorization pass run on to implementation review,
so a real authorization pass's Result is typically a completion summary. It is
not an authorization record. Authorization is structural: the gate record, the
typed decision pass recorded as a user continuation with an evidence pointer, the
accepted planning pass and planning gate, sealed IU files, and edit chronology.

Consequences for these fixtures:
  - A sentence or any ordinary status in Result is accepted and is not read.
  - Only an explicit status that says the decision is open or refused
    (`NEEDS_USER_DECISION`, `PENDING`, `DECLINED`, ...) contradicts a
    PASS gate, as does an empty Result.
  - A sentence that affirms one thing and defers authorization in words is NOT
    detected. That is a documented narrative-integrity limit, pinned by
    `test_free_form_result_is_not_interpreted`, and needs human review.
  - A passing fixture shows that the recorded gate, decision pass, planning and
    chronology agree. It is not authenticated human approval.

An earlier candidate required a typed decision value in Result. That rule failed
the unmodified accepted smoke evidence and was withdrawn. Its Result-only
negative cases were reclassified, not dropped:
  - exact contradicting status or empty Result: still negative, here in
    `test_authorization_result_with_an_exact_contradicting_status_fails`,
    `test_authorization_pass_without_a_recorded_result_fails` and the two
    planning-pass equivalents;
  - every other former Result-only negative (another outcome's status, a hedged
    note, a sentence): now pinned as accepted in
    `test_free_form_result_is_not_interpreted`, and replaced as negative coverage
    by `test_affirmative_result_cannot_stand_in_for_a_missing_structural_fact`,
    which removes one structural fact at a time while the Result stays affirmative.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from _fixture_support import clean_session_fixture, replace_text, run_cases, run_validator, write_active_state
from test_l832z_start_boundary_gate import write_material_edit, write_scope
from test_l833a_continue_integration_gate import (
    AUTHORIZATION,
    AUTHORIZATION_PASS,
    MATERIAL_EDIT,
    write_authorized_iu_entry,
    write_unauthorized_iu_edit,
)
from test_validator_regressions import mutate_l832k_authorized_material_transition_passes, write_ready_session_navigation_fixture

BOUNDARY_HEADING = '## IU Planning / IU Execution Boundary Record\n'
TABLE_HEADER = (
    '| Gate | Required before | Status | Authority source | Evidence pointer | Next allowed transition |\n'
    '|---|---|---|---|---|---|\n'
)
PLANNING_ROW = (
    '| IU_PLANNING_COMPLETE | before IU plan review checkpoint | PASS | implementation-units/IU-01.md | '
    'validation PASS | pause for IU Plan Review |\n'
)
AUTHORIZATION_ROW_START = '| 3 | hirmos continue | IU_EXECUTION_AUTHORIZATION |'
# Rows 1 and 2 of the control's Continuation Pass Register, exactly as the L8.33A fixture writes them.
BASELINE_PASS = (
    '| 1 | hirmos continue | ACCEPTANCE_ONLY | BASELINE_ACCEPTED | BASELINE_ACCEPTED | SESSION_SCOPE.md SESSION_LEDGER.md | '
    'User baseline acceptance | PASS | hirmos continue |'
)
PLANNING_PASS = (
    '| 2 | hirmos continue | ACCEPTANCE_ONLY | NO_SCOPE_CHANGE | NO_SCOPE_CHANGE | SESSION_SCOPE.md SESSION_LEDGER.md | '
    'User IU plan acceptance, IU-01.md | PASS | hirmos continue |'
)
PASS_RESULT = '| PASS | hirmos continue |'
PROSE_NEAR_GATE = """
## Current Continuation Snapshot
| Field | Current value | Backing authority / evidence |
|---|---|---|
| Next safe governed command | `hirmos continue "Accept IU plan and begin IU execution"` (records `IU_EXECUTION_AUTHORIZED`, then executes the sealed IU plan in order) | `SESSION_STATE.json` |
| What the next model must not do | edit any file outside `_hirmos/` or run `npm install` before `IU_EXECUTION_AUTHORIZED` is recorded; modify sealed IU contract sections; loosen tests or validation rules to pass | Fail-Closed Conditions |
"""
RESERVED_START_RECORD = """
## Material Edit Start Record
- Status: NOT_STARTED — no material edit has occurred.
"""
PENDING_STATUS = 'PENDING — not authorized'
PENDING_AUTHORITY = 'user-accepted IU plan (not yet given)'
MATERIAL_BEFORE = 'PROD-L8.32K IU-mode material edit before IU_EXECUTION_AUTHORIZED in session'
CLAIM_BEFORE = 'PROD-L8.32K IU-mode lifecycle transition claim before IU_EXECUTION_AUTHORIZED in session'
INVALID_GATE = 'PROD-L8.32K IU_EXECUTION_AUTHORIZED gate record is not valid authorization evidence in session: '
MALFORMED_GATE = 'PROD-L8.32K IU_EXECUTION_AUTHORIZED gate record is missing or malformed in session: '
ARCHIVED_SESSION = 'system/history/sessions/2026-01-02-l832k-authorized-transition'


def gate_row(status: str, authority: str = 'user accepted IU plan + sealed IU files') -> str:
    return (
        f'| IU_EXECUTION_AUTHORIZED | before material project/source edits | {status} | {authority} | '
        'Continue Pass 3 | implementation execution may start |\n'
    )


PASS_ROW = AUTHORIZATION
PENDING_ROW = gate_row(PENDING_STATUS, PENDING_AUTHORITY)


def ledger(root: Path) -> Path:
    return root / 'session/SESSION_LEDGER.md'


def iu_file(root: Path) -> Path:
    return root / 'session/implementation-units/IU-01.md'


def write_authorized_control(root: Path) -> None:
    write_authorized_iu_entry(root)


def write_pending_iu_plan(root: Path, *, start_record: str = RESERVED_START_RECORD) -> None:
    """A legal IU-planning state: plan materialized, gate PENDING, no edits."""
    write_unauthorized_iu_edit(root)
    replace_text(ledger(root), MATERIAL_EDIT, start_record + PROSE_NEAR_GATE)
    replace_text(ledger(root), PLANNING_ROW, PLANNING_ROW + PENDING_ROW)


def write_pending_control(root: Path) -> None:
    write_pending_iu_plan(root)


def set_state(root: Path, **values) -> None:
    path = root / 'session/SESSION_STATE.json'
    state = json.loads(path.read_text())
    state.update(values)
    path.write_text(json.dumps(state, indent=2) + '\n')
    # This suite isolates IU gates. When the synthetic state changes boundary,
    # construct a corresponding zero-item review before the actual mutation.
    if state.get('status') == 'active' and ('lifecycle_stage' in values or 'continuation_pass' in values):
        from _fixture_support import write_empty_unresolved_review_fixture
        write_empty_unresolved_review_fixture(root)


def assert_passes(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode == 0, result.stdout
    assert not any(line.startswith('NOTICE: ') for line in result.stdout.splitlines()), result.stdout


def assert_fails_with(result: subprocess.CompletedProcess[str], *fragments: str) -> None:
    failures = [line for line in result.stdout.splitlines() if line.startswith('FAIL: ')]
    for fragment in fragments:
        if result.returncode != 1 or not any(fragment in line for line in failures):
            raise AssertionError(
                f'Expected validator exit 1 with a FAIL line containing {fragment!r}; '
                f'got exit {result.returncode}:\n{result.stdout}'
            )


def mutated(control, mutate, *fragments: str) -> None:
    """Apply one mutation to a passing control and require the specific diagnostic."""
    with clean_session_fixture('hirmos-iu-gate-') as root:
        control(root)
        mutate(root)
        assert_fails_with(run_validator(root), *fragments)


def replacing(old: str, new: str):
    return lambda root: replace_text(ledger(root), old, new)


# Passing controls and other legal flows.

def test_authorized_control_with_gate_table_row_passes() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_authorized_control(root)
        assert_passes(run_validator(root))


def test_annotated_pass_status_passes() -> None:
    for status in ('PASS — authorized in Continue Pass 3', 'PASS (authorized in Continue Pass 3)'):
        with clean_session_fixture('hirmos-iu-gate-') as root:
            write_authorized_iu_entry(root)
            replace_text(ledger(root), PASS_ROW, gate_row(status))
            assert_passes(run_validator(root))


def test_compact_gate_field_without_owning_authority_and_pointer_fails() -> None:
    mutated(write_authorized_control, replacing(PASS_ROW, '\nIU_EXECUTION_AUTHORIZED: PASS\n'),
            INVALID_GATE, 'requires one named Authority Source column', 'requires one named Evidence Pointer column')


def test_reordered_named_gate_columns_pass() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_authorized_control(root)
        replace_text(
            ledger(root), TABLE_HEADER + PLANNING_ROW + PASS_ROW,
            '| Required before | Gate | Authority source | Status | Evidence pointer | Next allowed transition |\n'
            '|---|---|---|---|---|---|\n'
            '| before IU plan review checkpoint | IU_PLANNING_COMPLETE | implementation-units/IU-01.md | PASS | validation PASS | pause for IU Plan Review |\n'
            '| before material project/source edits | IU_EXECUTION_AUTHORIZED | user accepted IU plan + sealed IU files | PASS | Continue Pass 3 | implementation execution may start |\n',
        )
        assert_passes(run_validator(root))


def test_authorized_ledger_tolerates_history_field_combined_pass_type_and_short_row() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_authorized_iu_entry(root)
        replace_text(ledger(root), PASS_ROW, '| IU_EXECUTION_AUTHORIZED | before material project/source edits | PASS | user accepted IU plan | Continue Pass 3\n')
        replace_text(ledger(root), AUTHORIZATION_ROW_START, '| 3 | hirmos continue | SCOPE_AMENDMENT + IU_EXECUTION_AUTHORIZATION |')
        # A gate status recorded in an earlier pass block is history, not a second gate record.
        replace_text(ledger(root), 'IU Planning requested by user.\n', 'IU Planning requested by user.\n- IU_EXECUTION_AUTHORIZED: PENDING — awaiting IU plan review\n')
        assert_passes(run_validator(root))


def test_pending_control_with_positive_sounding_prose_passes() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_pending_control(root)
        assert_passes(run_validator(root))


def test_pending_state_accepts_each_reserved_start_record_form() -> None:
    for record in (
        '\n## Material Edit Start Record\n- **Status:** NOT_STARTED\n',
        '\n## Material Edit Start Record — NOT_STARTED\n',
        '\n## Material Edit Start Record\n',
        '\n## Material Edit Start Record\n- Material implementation started: NO\n- First material-edit command/event: NOT_STARTED\n',
    ):
        with clean_session_fixture('hirmos-iu-gate-') as root:
            write_pending_iu_plan(root, start_record=record)
            assert_passes(run_validator(root))


def test_pending_state_ignores_execution_status_outside_the_iu_execution_record() -> None:
    for addition in (
        '\n## Formatting notes\n\n```\n- Execution status: IN_PROGRESS\n```\n',
        '\n## Formatting notes\n- Execution status: IN_PROGRESS (example of a later value)\n',
    ):
        with clean_session_fixture('hirmos-iu-gate-') as root:
            write_pending_control(root)
            iu_file(root).write_text(iu_file(root).read_text() + addition)
            assert_passes(run_validator(root))
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_pending_control(root)
        replace_text(iu_file(root), '## Execution Record\n', '## Execution Record\n\n```\n- Execution status: IN_PROGRESS\n```\n- Execution status: NOT_STARTED\n')
        assert_passes(run_validator(root))


def test_pending_state_ignores_a_sentence_that_starts_like_the_gate_field() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_pending_control(root)
        replace_text(ledger(root), 'IU_PLAN_ACCEPTED: PASS\n', 'IU_PLAN_ACCEPTED: PASS\n\nIU_EXECUTION_AUTHORIZED: PASS is recorded only after the user accepts the IU plan.\n')
        assert_passes(run_validator(root))


def test_no_iu_session_is_unaffected_by_gate_prose() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_active_state(root, '2026-07-06-001', timestamp='2026-07-06T00:00:00Z',
                           stage='implementation', continuation_pass=1)
        write_scope(root, accepted=True, no_iu_rationale='A single bounded fixture edit with one validator check.')
        write_material_edit(root, baseline_accepted=True)
        ledger(root).write_text(ledger(root).read_text() + PROSE_NEAR_GATE)
        assert_passes(run_validator(root))


def test_gate_record_is_not_required_before_iu_files_exist() -> None:
    # Before IU planning materializes the IU files there is no checkpoint to record. Other,
    # unchanged checks already reject a planned IU count without files; this case only shows
    # that the gate-record requirement does not apply yet.
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_pending_control(root)
        iu_file(root).unlink()
        replace_text(ledger(root), PENDING_ROW, '')
        result = run_validator(root)
        assert not any(MALFORMED_GATE in line for line in result.stdout.splitlines()), result.stdout


# Authorized control + one mutation: narrative and examples are not a gate record.

def test_gate_row_replaced_by_narrative_is_not_authorization() -> None:
    for narrative in (
        PROSE_NEAR_GATE,
        '\nIU_EXECUTION_AUTHORIZED is NOT authorized. PASS is recorded only after the user accepts the IU plan.\n',
        '\n### IU_EXECUTION_AUTHORIZED: PASS / YES / AUTHORIZED examples\n',
        '\nIU_EXECUTION_AUTHORIZED: PASS is recorded only after the user accepts the IU plan.\n',
        '\n- IU_EXECUTION_AUTHORIZED: PASS is required before the first material edit\n',
    ):
        mutated(write_authorized_control, replacing(PASS_ROW, narrative),
                MALFORMED_GATE + 'the "IU Planning / IU Execution Boundary Record" has no IU_EXECUTION_AUTHORIZED gate record',
                MATERIAL_BEFORE)


def test_fenced_or_commented_gate_record_is_not_authorization() -> None:
    for wrapped in (
        '```\n' + PASS_ROW + '```\n',
        '````markdown\n```\n' + PASS_ROW + '````\n',
        '<!-- example:\n' + PASS_ROW + '-->\n',
    ):
        mutated(write_authorized_control, replacing(PASS_ROW, wrapped), MALFORMED_GATE + 'the "IU Planning / IU Execution Boundary Record" has no', MATERIAL_BEFORE)


def test_gate_table_under_a_heading_that_only_mentions_the_record_is_not_authorization() -> None:
    mutated(write_authorized_control,
            replacing(BOUNDARY_HEADING, '## Template example (do not use): IU Planning / IU Execution Boundary Record\n'),
            MALFORMED_GATE + 'the "IU Planning / IU Execution Boundary Record" section is missing', MATERIAL_BEFORE)


def test_gate_row_outside_a_named_table_is_unreadable() -> None:
    mutated(write_authorized_control,
            replacing(TABLE_HEADER + PLANNING_ROW + PASS_ROW, TABLE_HEADER + PLANNING_ROW + '\n' + PASS_ROW),
            MALFORMED_GATE + 'table row is not in a table with named Gate and Status columns', MATERIAL_BEFORE)


def test_pass_in_another_column_is_not_authorization() -> None:
    mutated(write_authorized_control,
            replacing(PASS_ROW, gate_row('PENDING', 'PASS requires user acceptance; AUTHORIZED by user: YES')),
            MATERIAL_BEFORE)


def test_declined_gate_is_not_overridden_by_a_nearby_sentence() -> None:
    row = gate_row('BLOCKED — user declined').replace('| IU_EXECUTION_AUTHORIZED |', '| IU_EXECUTION_AUTHORIZED (gate) |')
    mutated(write_authorized_control,
            replacing(PASS_ROW, row + '\n- IU_EXECUTION_AUTHORIZED: PASS is required before the first material edit\n'),
            MATERIAL_BEFORE)


# Authorized control + one mutation: malformed, duplicated or hedged gate records.

def test_invalid_gate_status_fails() -> None:
    for status, reason in (
        ('', 'table row has a blank status'),
        ('PENDING / PASS / BLOCKED / NOT_APPLICABLE', 'names more than one permitted value (unfilled)'),
        ('AUTHORIZED', 'does not begin with a permitted value'),
        ('DEFERRED', 'does not begin with a permitted value'),
        ('PASSword', 'does not begin with a permitted value'),
        ('PASS — PENDING user confirmation', 'names another status or a negation'),
        ('PASS (was PENDING until Pass 3)', 'names another status or a negation'),
        ('PASS (not yet confirmed by the user)', 'names another status or a negation'),
        ('PASS pending user confirmation', 'is not a delimited note'),
        ('PASS? (to be confirmed)', 'is not a delimited note'),
        ('PASS / FAIL', 'is not a delimited note'),
    ):
        mutated(write_authorized_control, replacing(PASS_ROW, gate_row(status)), MALFORMED_GATE, reason, MATERIAL_BEFORE)


def test_duplicate_or_conflicting_gate_records_fail() -> None:
    for extra, reasons in (
        (gate_row('PENDING'), ('2 IU_EXECUTION_AUTHORIZED gate records', 'gate records conflict: PASS vs PENDING')),
        (PASS_ROW, ('2 IU_EXECUTION_AUTHORIZED gate records',)),
        ('\nIU_EXECUTION_AUTHORIZED: PASS\n', ('2 IU_EXECUTION_AUTHORIZED gate records',)),
        ('\nIU_EXECUTION_AUTHORIZED: PENDING\n', ('2 IU_EXECUTION_AUTHORIZED gate records', 'gate records conflict: PASS vs PENDING')),
    ):
        mutated(write_authorized_control, replacing(PASS_ROW, PASS_ROW + extra), MALFORMED_GATE, *reasons, MATERIAL_BEFORE)


# Authorized control + one mutation: the recorded decision and its chronology.

def test_pass_gate_without_a_recorded_user_decision_fails() -> None:
    for pass_type in ('ACCEPTANCE_ONLY', 'NOT IU_EXECUTION_AUTHORIZATION', 'IU_EXECUTION_AUTHORIZATION pending'):
        mutated(write_authorized_control,
                replacing(AUTHORIZATION_ROW_START, f'| 3 | hirmos continue | {pass_type} |'),
                INVALID_GATE + 'the Continuation Pass Register has no IU_EXECUTION_AUTHORIZATION pass recording the user decision',
                MATERIAL_BEFORE)


def test_compact_gate_field_without_a_recorded_user_decision_fails() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_pending_control(root)
        replacing(PENDING_ROW, '\nIU_EXECUTION_AUTHORIZED: PENDING\n')(root)
        assert_passes(run_validator(root))
        replacing('\nIU_EXECUTION_AUTHORIZED: PENDING\n', '\nIU_EXECUTION_AUTHORIZED: PASS\n')(root)
        assert_fails_with(run_validator(root), INVALID_GATE + 'the Continuation Pass Register has no IU_EXECUTION_AUTHORIZATION pass',
                          'requires one named Authority Source column', 'requires one named Evidence Pointer column')


def test_decision_pass_typed_as_declined_fails() -> None:
    # The pass-type cell itself records a refusal. Result-cell cases are in the tests above.
    mutated(write_authorized_control,
            replacing(AUTHORIZATION_ROW_START, '| 3 | hirmos continue | IU_EXECUTION_AUTHORIZATION — user declined |'),
            INVALID_GATE, 'IU_EXECUTION_AUTHORIZATION pass 3 records a declined or blocked decision', MATERIAL_BEFORE)


AFFIRMATIVE_RESULT = 'PASS — user approved IU execution; IU_EXECUTION_AUTHORIZED recorded'
AFFIRMATIVE_AUTHORIZATION_PASS = AUTHORIZATION_PASS.replace(PASS_RESULT, f'| {AFFIRMATIVE_RESULT} | hirmos continue |')


def with_result(row: str, result: str):
    """Replace only the Result cell of one continuation-pass row."""
    row = row.rstrip('\n')
    return replacing(row, row.replace(PASS_RESULT, f'| {result} | hirmos continue |'))


def test_result_is_an_outcome_summary_in_any_ordinary_form() -> None:
    # The control records `PASS` on both passes. An authorization pass may run on to
    # implementation review, so its Result is often a completion summary; a planning pass
    # naturally records that execution is not yet authorized.
    for row, results in (
        (AUTHORIZATION_PASS, (
            'IU-01 executed; unit review PASS; session review COMPLETE_WITH_LIMITATIONS',
            'COMPLETE_WITH_LIMITATIONS',
            'IU_EXECUTION_AUTHORIZED — IU-01 executed and reviewed in this pass',
            'PARTIAL — IU-01 executed; browser check not run',
        )),
        (PLANNING_PASS, (
            'baseline AMENDED and accepted; IU planning complete; IU execution NOT authorized',
            'IU_PLANNING_COMPLETE; pause at IU Plan review',
            'ACCEPTED — IU plan accepted by the user',
        )),
    ):
        for result in results:
            with clean_session_fixture('hirmos-iu-gate-') as root:
                write_authorized_control(root)
                with_result(row, result)(root)
                assert_passes(run_validator(root))


def test_free_form_result_is_not_interpreted() -> None:
    # Documented limit, pinned so it is visible: with every structural fact in place, a Result
    # that is a sentence or an ordinary status is accepted without being read, including one
    # whose wording defers or hedges. Detecting that needs human review, not this validator.
    for row, results in (
        (AUTHORIZATION_PASS, (
            'baseline accepted; IU execution authorization pending',
            'IU plan accepted; IU execution awaits a user decision',
            'Planning accepted; IU_EXECUTION_AUTHORIZATION not yet granted',
            'review COMPLETED; IU authorization remains undecided',
            'AUTHORITY_DELTA_APPENDED',
            'IU_PLANNING_COMPLETE',
            'BASELINE_ACCEPTED',
            'INCOMPLETE',
            'PASS — not yet confirmed',
            'accepted if validation passes',
        )),
        (PLANNING_PASS, (
            'COMPLETE_WITH_LIMITATIONS',
            'IU plan drafted',
            'ACCEPTED — pending legal review',
        )),
    ):
        for result in results:
            with clean_session_fixture('hirmos-iu-gate-') as root:
                write_authorized_control(root)
                with_result(row, result)(root)
                assert_passes(run_validator(root))


def test_superseded_earlier_planning_pass_does_not_decide_the_applicable_one() -> None:
    # Pass 2 is the latest planning pass before the decision and stays accepted; an earlier
    # pass that asked for a decision is history, not the applicable planning pass.
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_authorized_control(root)
        with_result(BASELINE_PASS, 'NEEDS_USER_DECISION')(root)
        assert_passes(run_validator(root))


def test_pending_state_with_an_undecided_planning_pass_result_passes() -> None:
    # Before execution is claimed, a planning pass that is waiting on the user is a legal state.
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_pending_control(root)
        with_result(PLANNING_PASS, 'NEEDS_USER_DECISION')(root)
        assert_passes(run_validator(root))


def test_authorization_result_with_an_exact_contradicting_status_fails() -> None:
    for result, status in (
        ('NEEDS_USER_DECISION', 'NEEDS_USER_DECISION'),
        ('PENDING', 'PENDING'),
        ('DECLINED', 'DECLINED'),
        ('REJECTED', 'REJECTED'),
        ('DENIED', 'DENIED'),
        ('BLOCKED_FAIL_CLOSED', 'BLOCKED_FAIL_CLOSED'),
        ('`NEEDS_USER_DECISION` (IU plan under review)', 'NEEDS_USER_DECISION'),
    ):
        mutated(write_authorized_control, with_result(AUTHORIZATION_PASS, result),
                INVALID_GATE + f'IU_EXECUTION_AUTHORIZATION pass 3 Result {status} contradicts the PASS gate record',
                MATERIAL_BEFORE)


def test_authorization_pass_without_a_recorded_result_fails() -> None:
    for result in ('', '<result>', 'TBD', '—'):
        mutated(write_authorized_control, with_result(AUTHORIZATION_PASS, result),
                INVALID_GATE + 'IU_EXECUTION_AUTHORIZATION pass 3 has no recorded Result', MATERIAL_BEFORE)


def test_applicable_planning_result_with_an_exact_contradicting_status_fails() -> None:
    for result in ('NEEDS_USER_DECISION', 'PENDING', 'DECLINED'):
        mutated(write_authorized_control, with_result(PLANNING_PASS, result),
                INVALID_GATE,
                'IU_EXECUTION_AUTHORIZATION pass 3 is not preceded by an accepted baseline / IU-planning pass '
                f'(ACCEPTANCE_ONLY or SCOPE_AMENDMENT): pass 2 Result {result} contradicts accepted planning',
                MATERIAL_BEFORE)


def test_applicable_planning_pass_without_a_recorded_result_fails() -> None:
    for result in ('', 'TBD'):
        mutated(write_authorized_control, with_result(PLANNING_PASS, result),
                INVALID_GATE,
                'IU_EXECUTION_AUTHORIZATION pass 3 is not preceded by an accepted baseline / IU-planning pass '
                '(ACCEPTANCE_ONLY or SCOPE_AMENDMENT): pass 2 has no recorded Result',
                MATERIAL_BEFORE)


# A Result cannot grant authority. The control here already carries a strongly affirmative
# Result on the decision pass and passes; each case then removes one structural fact.

def write_affirmative_result_control(root: Path) -> None:
    write_authorized_control(root)
    with_result(AUTHORIZATION_PASS, AFFIRMATIVE_RESULT)(root)


def test_affirmative_result_control_passes() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_affirmative_result_control(root)
        assert_passes(run_validator(root))


def test_affirmative_result_cannot_stand_in_for_a_missing_structural_fact() -> None:
    affirmative_start = '| 3 | hirmos continue | IU_EXECUTION_AUTHORIZATION |'
    for mutation, fragments in (
        # the gate is still pending
        (replacing(PASS_ROW, PENDING_ROW), (MATERIAL_BEFORE,)),
        # there is no gate record
        (replacing(PASS_ROW, ''), (MALFORMED_GATE + 'the "IU Planning / IU Execution Boundary Record" has no IU_EXECUTION_AUTHORIZED gate record', MATERIAL_BEFORE)),
        # there is no boundary record at all
        (replacing(BOUNDARY_HEADING, '## IU gate notes\n'), (MALFORMED_GATE + 'the "IU Planning / IU Execution Boundary Record" section is missing', MATERIAL_BEFORE)),
        # the pass that carries the affirmative Result is not the typed decision pass
        (replacing(affirmative_start, '| 3 | hirmos continue | ACCEPTANCE_ONLY |'),
         (INVALID_GATE + 'the Continuation Pass Register has no IU_EXECUTION_AUTHORIZATION pass recording the user decision', MATERIAL_BEFORE)),
        # the planning gate is not accepted
        (replacing(PLANNING_ROW, PLANNING_ROW.replace('| PASS |', '| PENDING |', 1)), (INVALID_GATE, 'IU_PLANNING_COMPLETE is PENDING, not PASS', MATERIAL_BEFORE)),
    ):
        mutated(write_affirmative_result_control, mutation, *fragments)


# Authorized control + one mutation: the decision pass and the gate record identify a user continuation.

def test_gate_record_without_authority_or_evidence_fails() -> None:
    for old, new, label in (
        ('| user accepted IU plan + sealed IU files |', '|  |', 'authority source'),
        ('| Continue Pass 3 |', '| — |', 'evidence pointer'),
        ('| Continue Pass 3 |', '| <evidence pointer> |', 'evidence pointer'),
    ):
        mutated(write_authorized_control, replacing(PASS_ROW, PASS_ROW.replace(old, new)),
                INVALID_GATE, f'the IU_EXECUTION_AUTHORIZED gate record has no {label}', MATERIAL_BEFORE)


def test_gate_record_citing_a_different_pass_fails() -> None:
    for row in (PASS_ROW.replace('| Continue Pass 3 |', '| Continue Pass 2 |'), gate_row('PASS — authorized in Continue Pass 1').replace('| Continue Pass 3 |', '| pass block |')):
        mutated(write_authorized_control, replacing(PASS_ROW, row),
                INVALID_GATE, 'but the IU_EXECUTION_AUTHORIZATION pass is 3', MATERIAL_BEFORE)


def test_decision_pass_not_recorded_as_a_user_continuation_fails() -> None:
    row = AUTHORIZATION_PASS.rstrip('\n')
    mutated(write_authorized_control, replacing(row, row.replace('| User authorization to begin IU execution |', '|  |')),
            INVALID_GATE, 'IU_EXECUTION_AUTHORIZATION pass 3 has no evidence pointer', MATERIAL_BEFORE)

    def model_initiated(root: Path) -> None:
        # Not a `hirmos continue` row. The pass-count check reads only `hirmos continue` rows, so
        # the machine pass count follows it to 2; that keeps this case about the decision pass alone.
        replace_text(ledger(root), row, row.replace('| 3 | hirmos continue |', '| 3 | internal follow-up |'))
        set_state(root, continuation_pass=2)

    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_authorized_control(root)
        model_initiated(root)
        assert_fails_with(run_validator(root), INVALID_GATE, 'IU_EXECUTION_AUTHORIZATION pass 3 is not recorded as a `hirmos continue` user continuation')


def test_unsealed_iu_contract_contradicts_authorization() -> None:
    for status in ('DRAFT', 'REOPENED_BY_ROUTE_BACK'):
        mutated(write_authorized_control,
                lambda root, status=status: replace_text(iu_file(root), '- Unit ID: IU-01\n', f'- Unit ID: IU-01\n- Contract status: {status}\n'),
                INVALID_GATE, f'IU-01.md Contract status is {status}, not SEALED', MATERIAL_BEFORE)


def test_sealed_iu_contract_passes() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_authorized_control(root)
        replace_text(iu_file(root), '- Unit ID: IU-01\n', '- Unit ID: IU-01\n- Contract status: SEALED\n')
        assert_passes(run_validator(root))


def test_conflicting_rows_for_the_authorization_pass_fail() -> None:
    conflicting = AUTHORIZATION_PASS.replace('| PASS | hirmos continue |', '| BLOCKED | hirmos continue |')
    mutated(write_authorized_control, replacing(AUTHORIZATION_PASS, AUTHORIZATION_PASS + conflicting),
            INVALID_GATE, 'the Continuation Pass Register has 2 rows for pass 3 (conflicting pass records)', MATERIAL_BEFORE)


def test_more_than_one_authorization_pass_fails() -> None:
    def mutate(root: Path) -> None:
        replace_text(ledger(root), AUTHORIZATION_PASS, AUTHORIZATION_PASS + AUTHORIZATION_PASS.replace('| 3 |', '| 4 |', 1))
        set_state(root, continuation_pass=4)
    mutated(write_authorized_control, mutate, INVALID_GATE, 'more than one IU_EXECUTION_AUTHORIZATION pass (3, 4); one accepted decision is required')


def test_authorization_without_an_accepted_planning_pass_before_it_fails() -> None:
    reason = 'IU_EXECUTION_AUTHORIZATION pass 3 is not preceded by an accepted baseline / IU-planning pass'

    def blocked_predecessors(root: Path) -> None:
        text = ledger(root).read_text()
        rows = [line for line in text.splitlines(keepends=True) if line.startswith(('| 1 | hirmos continue', '| 2 | hirmos continue'))]
        assert len(rows) == 2 and all(row.count('| PASS | hirmos continue |') == 1 for row in rows), rows
        for row in rows:
            text = text.replace(row, row.replace('ACCEPTANCE_ONLY', 'ACCEPTANCE_ONLY — user declined'))
        ledger(root).write_text(text)

    def unrelated_predecessor(root: Path) -> None:
        replace_text(ledger(root), '| 2 | hirmos continue | ACCEPTANCE_ONLY |', '| 2 | hirmos continue | VALIDATION_ONLY |')
        replace_text(ledger(root), '| 1 | hirmos continue | ACCEPTANCE_ONLY |', '| 1 | hirmos continue | ROUTE_BACK |')

    mutated(write_authorized_control, blocked_predecessors, INVALID_GATE, reason)
    mutated(write_authorized_control, unrelated_predecessor, INVALID_GATE, reason)


def test_implementation_pass_before_the_authorization_pass_fails() -> None:
    def mutate(root: Path) -> None:
        replace_text(
            ledger(root), AUTHORIZATION_PASS,
            AUTHORIZATION_PASS.replace('IU_EXECUTION_AUTHORIZATION', 'INITIAL_IMPLEMENTATION')
            + AUTHORIZATION_PASS.replace('| 3 |', '| 4 |', 1),
        )
        set_state(root, continuation_pass=4)
    mutated(write_authorized_control, mutate, INVALID_GATE, 'INITIAL_IMPLEMENTATION pass 3 precedes IU_EXECUTION_AUTHORIZATION pass 4', MATERIAL_BEFORE)


def test_pass_rows_out_of_order_fail() -> None:
    def mutate(root: Path) -> None:
        text = ledger(root).read_text()
        second = next(line for line in text.splitlines(keepends=True) if line.startswith('| 2 | hirmos continue'))
        ledger(root).write_text(text.replace(second, '').replace(AUTHORIZATION_PASS, AUTHORIZATION_PASS + second))
    mutated(write_authorized_control, mutate, INVALID_GATE, 'the Continuation Pass Register rows are not in ascending pass order')


def test_first_material_edit_recorded_before_the_authorization_pass_fails() -> None:
    for line in (
        '- Pass 2: first material edit = app/fixture.ts\n',
        '- Start: first material edit = app/fixture.ts in Pass 2\n',
    ):
        mutated(write_authorized_control,
                replacing('## Material Edit Start Record\n', '## Material Edit Start Record\n' + line),
                INVALID_GATE, 'the Material Edit Start Record places the first material edit in pass 2, before IU_EXECUTION_AUTHORIZATION pass 3',
                MATERIAL_BEFORE)


def test_recorded_edits_before_authorization_fail() -> None:
    def mutate(root: Path) -> None:
        ledger(root).write_text(ledger(root).read_text() + """
## PROD-L8.32K Runtime Boundary Validation Record
| Boundary | Command file used | Active gate validator result | IU_EXECUTION_AUTHORIZED present? | Material project-file edits before authorization | Transition claim allowed? | Evidence pointer |
|---|---|---|---|---|---|---|
| IU execution | `_hirmos/core/commands/continue.md` | PASS | YES | YES_INVALID | NO | fixture |
""")
    mutated(write_authorized_control, mutate, INVALID_GATE, 'reports material edits before authorization (YES_INVALID)')


def test_authorization_pass_later_than_machine_state_fails() -> None:
    mutated(write_authorized_control, lambda root: set_state(root, continuation_pass=2),
            INVALID_GATE, 'IU_EXECUTION_AUTHORIZATION pass 3 is later than SESSION_STATE.json continuation_pass 2')


def test_missing_conflicting_or_failed_planning_gate_contradicts_authorization() -> None:
    for replacement, reason in (
        ('', 'IU_PLANNING_COMPLETE is not recorded in the boundary record'),
        (PLANNING_ROW.replace('| PASS |', '| BLOCKED |', 1) + PLANNING_ROW, '2 IU_PLANNING_COMPLETE rows in the boundary record; exactly one is required'),
        (PLANNING_ROW.replace('| PASS |', '| FAIL |', 1), 'IU_PLANNING_COMPLETE is FAIL, not PASS'),
        (PLANNING_ROW.replace('| PASS |', '| PENDING |', 1), 'IU_PLANNING_COMPLETE is PENDING, not PASS'),
    ):
        mutated(write_authorized_control, replacing(PLANNING_ROW, replacement), INVALID_GATE, reason, MATERIAL_BEFORE)


# Pending control + one mutation: the materialized IU-plan checkpoint needs one readable gate record.

def test_malformed_pending_gate_record_fails() -> None:
    for mutation, reason in (
        (replacing(PENDING_ROW, PENDING_ROW + gate_row('PENDING')), '2 IU_EXECUTION_AUTHORIZED gate records in the "IU Planning / IU Execution Boundary Record"; exactly one is required'),
        (replacing(PENDING_ROW, ''), 'the "IU Planning / IU Execution Boundary Record" has no IU_EXECUTION_AUTHORIZED gate record'),
        (replacing(BOUNDARY_HEADING, '## IU gate notes\n'), 'the "IU Planning / IU Execution Boundary Record" section is missing'),
        (replacing(f'| {PENDING_STATUS} |', '| DEFERRED |'), 'does not begin with a permitted value'),
        (replacing(f'| {PENDING_STATUS} |', '| PENDING / PASS / BLOCKED / NOT_APPLICABLE |'), 'names more than one permitted value (unfilled)'),
        (replacing(PENDING_ROW, '\nIU_EXECUTION_AUTHORIZED: PENDING\nIU_EXECUTION_AUTHORIZED: PENDING\n'), '2 IU_EXECUTION_AUTHORIZED gate records'),
    ):
        mutated(write_pending_control, mutation, MALFORMED_GATE, reason)


def test_gate_set_to_pass_in_the_planning_pass_fails() -> None:
    mutated(write_pending_control, replacing(f'| {PENDING_STATUS} |', '| PASS |'),
            INVALID_GATE + 'the Continuation Pass Register has no IU_EXECUTION_AUTHORIZATION pass')


# Pending control + one mutation: a recorded start or completion needs authorization.

def test_started_material_edit_start_record_with_pending_gate_fails() -> None:
    reserved = '- Status: NOT_STARTED — no material edit has occurred.\n'
    for started in (
        '- Started: 2026-07-07T00:03:00Z; first material edit = app/fixture.ts\n',
        '- Status: NOT_STARTED — reserved in Pass 2.\n- Pass 3: first material edit = app/fixture.ts\n',
        '- Status: STARTED (previously NOT_STARTED); first material edit = app/fixture.ts\n',
        '- Status: NOT_STARTED in Pass 2; first material edit = app/fixture.ts in Pass 3\n',
    ):
        mutated(write_pending_control, replacing(reserved, started), MATERIAL_BEFORE)
    mutated(write_pending_control,
            replacing('## Material Edit Start Record\n' + reserved, '## Material Edit Start Record — first edit app/fixture.ts in Pass 2\n'),
            MATERIAL_BEFORE)
    mutated(write_pending_control,
            replacing(reserved, reserved + '\n**Material Edit Start Record** — started; first material edit = app/fixture.ts\n'),
            MATERIAL_BEFORE)


def test_iu_execution_record_showing_execution_with_pending_gate_fails() -> None:
    for entry in (
        '- Execution status: IN_PROGRESS\n',
        '- **Execution status:** COMPLETED\n',
        '- Execution status: NOT_STARTED\n- Execution status: COMPLETED\n',
        '\n| Field | Value |\n|---|---|\n| Execution status | IN_PROGRESS |\n\n',
    ):
        mutated(write_pending_control,
                lambda root, entry=entry: replace_text(iu_file(root), '## Execution Record\n', '## Execution Record\n' + entry),
                MATERIAL_BEFORE)


def test_completion_stage_with_pending_gate_fails() -> None:
    mutated(write_pending_control,
            lambda root: set_state(root, lifecycle_stage='implementation_complete', recommended_next_command='hirmos close',
                                   allowed_next_commands=['hirmos close', 'hirmos status', 'hirmos continue']),
            CLAIM_BEFORE)


def test_candidate_check_requires_an_active_completion_stage() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        assert_fails_with(
            run_validator(root, '--check-completion-candidate'),
            '--check-completion-candidate requires an active implementation_complete or close_ready session',
        )


def test_completion_candidate_checks_do_not_replace_published_validation_result() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_authorized_control(root)
        set_state(root, lifecycle_stage='implementation_complete', recommended_next_command='hirmos close',
                  allowed_next_commands=['hirmos close', 'hirmos status', 'hirmos continue'])
        write_ready_session_navigation_fixture(root)
        iu = iu_file(root)
        iu.write_text(iu.read_text().replace(
            'Unit Result: PENDING — execution and review have not run.',
            'Unit Result: PASS — fixture review completed.',
        ))
        path = ledger(root)
        path.write_text(path.read_text() + (
            '\n## PROD-L8.31 Generated-Run Mechanical Gate Record — Pass 3 (implementation completion)\n'
            '| Gate | Value |\n|---|---|\n'
            '| Active generated-artifact validation result | PENDING |\n'
            '| Mechanical gate decision: PASS / FAIL / BLOCKED | PENDING |\n'
        ))
        draft = path.read_text()
        candidate = run_validator(root, '--check-completion-candidate')
        assert candidate.returncode == 0, candidate.stdout
        assert 'NOTICE: Completion candidate checks passed.' in candidate.stdout, candidate.stdout
        assert path.read_text() == draft
        assert_fails_with(run_validator(root), 'current mechanical gate record Active generated-artifact validation result is not PASS')

        path.write_text(draft.replace('validation result | PENDING', 'validation result | FAIL'))
        assert_fails_with(run_validator(root, '--check-completion-candidate'), 'validation result is not PASS')

        path.write_text(draft.replace('validation result | PENDING', 'validation result | PASS')
                        .replace('Mechanical gate decision: PASS / FAIL / BLOCKED | PENDING', 'Mechanical gate decision: PASS / FAIL / BLOCKED | PASS'))
        assert_passes(run_validator(root))

        path.write_text(draft.replace('Active gate validator result: PASS', 'Active gate validator result: NOT_RUN'))
        assert_fails_with(run_validator(root, '--check-completion-candidate'),
                          'lifecycle/material transition claim without active gate validator PASS')

        path.write_text(draft.replace(AUTHORIZATION, PENDING_ROW))
        assert_fails_with(run_validator(root, '--check-completion-candidate'), CLAIM_BEFORE)


def test_scoped_completion_results_lightweight_and_preclose(start: int = 0, stop: int = 19) -> None:
    """Use the shipped record rather than a hand-written PASS near a heading."""
    with clean_session_fixture('hirmos-completion-result-') as root:
        write_active_state(root, '2026-07-06-001', timestamp='2026-07-06T00:00:00Z',
                           stage='implementation_complete', continuation_pass=1)
        set_state(root, recommended_next_command='hirmos close',
                  allowed_next_commands=['hirmos close', 'hirmos status', 'hirmos continue'])
        write_scope(root, accepted=True, no_iu_rationale='A single bounded fixture edit.')
        write_material_edit(root, baseline_accepted=True)
        write_ready_session_navigation_fixture(root)
        path = ledger(root)
        base = path.read_text()
        template = (root / 'core/templates/session/SESSION_LEDGER.md').read_text()
        heading = '## PROD-L8.31 Generated-Run Mechanical Gate Record'
        draft = heading + ' \u2014 Pass 1 (implementation completion)\n' + template.split(heading, 1)[1].split('## Optional Conditional Notes', 1)[0]
        # Fill the actual shipped result cells; other fields are not the subject of this test.
        first = '| Active generated-artifact validation result | PENDING |'
        second = '| Mechanical gate decision: PASS / FAIL / BLOCKED | PENDING |'
        assert draft.count(first) == draft.count(second) == 1
        published = draft.replace(first, first.replace('PENDING', 'PASS')).replace(second, second.replace('PENDING', 'PASS'))

        case_index = 0

        def check(body, ordinary, candidate, diagnostic=None):
            nonlocal case_index
            index = case_index
            case_index += 1
            if not start <= index < stop:
                return
            path.write_text(body)
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            for args, expected in (((), ordinary), (('--check-completion-candidate',), candidate)):
                result = run_validator(root, *args)
                if expected:
                    assert result.returncode == 0, result.stdout
                else:
                    assert_fails_with(result, diagnostic or 'current mechanical gate record')
            assert hashlib.sha256(path.read_bytes()).hexdigest() == before
            print(f"PASS: scoped completion control {index + 1}: ordinary={ordinary}, candidate={candidate}", flush=True)

        check(base + published, True, True)
        check(base + draft, False, True)
        check(base + published.replace('Pass 1 (implementation', 'Pass 0 (implementation'), False, False)
        check(base + published.replace('(implementation completion)', '(IU planning)'), False, False)
        check(base + published + '\n' + draft, False, True)
        check(base + published + '\n' + draft.replace(first, first.replace('PENDING', 'FAIL')), False, False)
        check(base + published + '\n' + draft.replace(second, second.replace('PENDING', 'BLOCKED')), False, False)
        check(base + draft.replace(first, first.replace('PENDING', 'PASS / FAIL / BLOCKED / NOT_RUN')), False, False)
        check(base + draft.replace(second, second.replace('PENDING', '')), False, False)
        check(base + draft.replace(first, ''), False, False)
        check(base + published.replace('| Active generated-artifact validation result | PASS |',
                                       '| Active generated-artifact validation result | PASS |\n| Active generated-artifact validation result | FAIL |'), False, False)
        check(base + published.replace('| Mechanical gate decision: PASS / FAIL / BLOCKED | PASS |',
                                       '| Mechanical gate decision: PASS / FAIL / BLOCKED | PASS for selected checks |'), False, False)
        check(base + draft.replace(first, first.replace('PENDING', 'FAIL')) + '\n' + published, True, True)
        check(base + draft + '\n## Example\n```md\n' + published + '\n```\n', False, True)
        check(base + '\n## Unrelated prose\nActive generated-artifact validation result: PASS\nMechanical gate decision: PASS\n', False, False, 'without mechanical gate record')
        # Close in the same pass must carry its own result, not the implementation PASS.
        # Keep the actual close-readiness review produced by the fixture transition.
        path.write_text(base)
        set_state(root, lifecycle_stage='close_ready', allowed_next_commands=['hirmos close', 'hirmos status'])
        base = path.read_text()
        check(base + published, False, False)
        closing = draft.replace('(implementation completion)', '(pre-close)')
        check(base + published + '\n' + closing, False, True)
        check(base + published + '\n' + closing.replace(second, second.replace('PENDING', 'FAIL')), False, False)
        check(base + published + '\n' + published.replace('(implementation completion)', '(pre-close)'), True, True)


# Archived sessions: no exemption for being an archive; never rewritten.

def archived_ledger(root: Path) -> Path:
    return root / ARCHIVED_SESSION / 'SESSION_LEDGER.md'


def write_archived_authorized_control(root: Path) -> None:
    mutate_l832k_authorized_material_transition_passes(root)


def test_archived_authorized_session_passes_without_notice() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_archived_authorized_control(root)
        assert_passes(run_validator(root))


def test_newly_archived_session_without_authorization_fails_and_is_not_rewritten() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_archived_authorized_control(root)
        replace_text(archived_ledger(root), '| 2 | hirmos continue | IU_EXECUTION_AUTHORIZATION |', '| 2 | hirmos continue | ACCEPTANCE_ONLY |')
        before = hashlib.sha256(archived_ledger(root).read_bytes()).hexdigest()
        result = run_validator(root)
        assert result.returncode == 1, result.stdout
        assert not any(line.startswith('NOTICE: ') for line in result.stdout.splitlines()), result.stdout
        expected = (
            f'FAIL: PROD-L8.32K IU_EXECUTION_AUTHORIZED gate record is not valid authorization evidence in {ARCHIVED_SESSION}: '
            'the Continuation Pass Register has no IU_EXECUTION_AUTHORIZATION pass recording the user decision '
            f'[archived session: immutable evidence, do not rewrite; {ARCHIVED_SESSION}/SESSION_LEDGER.md sha256={before}]'
        )
        assert expected in result.stdout.splitlines(), result.stdout
        assert hashlib.sha256(archived_ledger(root).read_bytes()).hexdigest() == before, 'validator must not rewrite an archive'


def test_required_decision_columns_cannot_disappear() -> None:
    for header, label, replacement, reason in (
        ('| Pass | Command | Pass type | Scope effect | Scope impact | Artifacts updated | Evidence pointer | Result | Next command |',
         'Command', 'User command', 'pass 3 requires one named Command column'),
        ('| Pass | Command | Pass type | Scope effect | Scope impact | Artifacts updated | Evidence pointer | Result | Next command |',
         'Evidence pointer', 'Evidence reference', 'pass 3 requires one named Evidence pointer column'),
        (TABLE_HEADER, 'Authority source', 'Statement', 'gate record requires one named Authority Source column'),
        (TABLE_HEADER, 'Evidence pointer', 'Artifact description', 'gate record requires one named Evidence Pointer column'),
    ):
        mutated(write_authorized_control, replacing(header, header.replace(label, replacement)), INVALID_GATE, reason)


def test_all_explicit_decision_citations_must_agree() -> None:
    mutated(write_authorized_control, replacing(PASS_ROW, gate_row('PASS — authorized in Continue Pass 2')),
            INVALID_GATE, 'gate record cites pass 2, 3')
    mutated(write_authorized_control, replacing('User authorization to begin IU execution', 'Continue Pass 1'),
            INVALID_GATE, 'decision evidence pointer cites pass 1')


def test_pre_edit_seal_requires_affirmative_owning_evidence() -> None:
    field = '- Contract sealed before material edits: YES\n'
    for replacement in ('', field.replace('YES', 'NO'), '- Contract status: SEALED\n'):
        mutated(write_authorized_control, lambda root: replace_text(iu_file(root), field, replacement),
                INVALID_GATE, 'lacks consistent affirmative pre-edit seal evidence')
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_authorized_control(root)
        replace_text(iu_file(root), field, '')
        check = '| Full IU contract sections populated before material edits | YES | fixture |'
        replace_text(iu_file(root), check, check + '\n| Contract status is SEALED before material edits | PASS | pre-edit review |')
        assert_passes(run_validator(root))
        replace_text(iu_file(root), '| PASS | pre-edit review |', '| FAIL | pre-edit review |')
        assert_fails_with(run_validator(root), INVALID_GATE, 'lacks consistent affirmative pre-edit seal evidence')


def test_materialized_pending_plan_requires_planning_record() -> None:
    mutated(write_pending_control, replacing(PLANNING_ROW, ''), MALFORMED_GATE, 'one readable IU_PLANNING_COMPLETE row')


def test_illustrative_tables_and_edit_examples_are_outside_records() -> None:
    mutated(write_authorized_control, replacing(PASS_ROW, '\n### Example (illustrative only)\n' + TABLE_HEADER + PASS_ROW),
            MALFORMED_GATE, MATERIAL_BEFORE)
    for addition in ('\n```markdown\nMaterial project-file edits: YES\n```\n',
                     '\n## Example (illustrative only)\n### Material Edit Start Record\nMaterial project-file edits: YES\n'):
        with clean_session_fixture('hirmos-iu-gate-') as root:
            write_pending_control(root)
            ledger(root).write_text(ledger(root).read_text() + addition)
            assert_passes(run_validator(root))


def test_same_pass_authorized_edit_then_blocked_review() -> None:
    for outcome in ('BLOCKED', 'BLOCKED — user-owned review evidence is missing', 'Session review blocked on user-owned verification'):
        with clean_session_fixture('hirmos-iu-gate-') as root:
            write_authorized_control(root)
            replacing('## Material Edit Start Record\n', '## Material Edit Start Record\n- Pass 3: first material edit = app/fixture.ts\n')(root)
            with_result(AUTHORIZATION_PASS, outcome)(root)
            ledger(root).write_text(ledger(root).read_text() + '\n## Session Implementation Review\n- Pass: 3\n- Result: BLOCKED\n- Blocking reason: user-owned runtime verification is outstanding.\n')
            set_state(root, status='blocked', lifecycle_stage='blocked', blocking_reason='User-owned review evidence',
                      allowed_next_commands=['hirmos status', 'hirmos continue'], recommended_next_command='hirmos continue')
            assert_passes(run_validator(root))
            replacing(PASS_ROW, gate_row('BLOCKED — decision declined'))(root)
            assert_fails_with(run_validator(root), MATERIAL_BEFORE)


def write_reopened(root, *, reset):
    write_authorized_control(root)
    replacing(AUTHORIZATION_PASS, AUTHORIZATION_PASS +
              '| 4 | hirmos continue | ROUTE_BACK | NO_SCOPE_CHANGE | NO_SCOPE_CHANGE | IU-01.md | Pass 4 review | Reopen IU-01 | hirmos continue |\n')(root)
    replacing('## Material Edit Start Record\n', '## Material Edit Start Record\n- Pass 3: first material edit = app/fixture.ts\n')(root)
    ledger(root).write_text(ledger(root).read_text() + '\n## Continue Pass 4 — ROUTE_BACK\n- IU-01 reopened for design review.\n')
    replace_text(iu_file(root), '- Unit ID: IU-01\n',
                 '- Unit ID: IU-01\n- Contract status: REOPENED_BY_ROUTE_BACK\n- Contract reopened after material edits: YES_WITH_ROUTE_BACK\n- Route-back / supersession pointer: SESSION_LEDGER.md Pass 4\n')
    set_state(root, continuation_pass=4, lifecycle_stage='design')
    if reset:
        replacing(PASS_ROW, PENDING_ROW)(root)


def test_reopening_preserves_historical_edit_and_blocks_new_edits() -> None:
    for reset in (False, True):
        with clean_session_fixture('hirmos-iu-gate-') as root:
            write_reopened(root, reset=reset)
            assert_passes(run_validator(root))
            ledger(root).write_text(ledger(root).read_text() + '\n### Material Edit Start Record\n- Material project-file edits: YES\n')
            assert_fails_with(run_validator(root), 'material edit recorded at or after IU reopening in pass 4')


def test_reset_gate_requires_historical_authority_and_chronology() -> None:
    def control(root):
        write_reopened(root, reset=True)
    mutated(control, replacing('Source phase/session authority: SESSION_SCOPE.md SR-01', 'Source phase/session authority: TBD'),
            INVALID_GATE, 'lacks the historical authorized Pre-Material-Edit Ledger Row')
    mutated(control, replacing('- Pass 3: first material edit', '- Pass 4: first material edit'),
            INVALID_GATE, 'material edit recorded at or after IU reopening')
    mutated(control, lambda root: replace_text(iu_file(root), '## Execution Record\n',
                                               '## Execution Record\n- Execution start timestamp / evidence pointer: Continue Pass 4\n'),
            INVALID_GATE, 'records execution at or after IU reopening')


def test_route_back_does_not_implicitly_renew_authorization() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_reopened(root, reset=False)
        replace_text(iu_file(root), 'Contract status: REOPENED_BY_ROUTE_BACK', 'Contract status: SEALED')
        assert_passes(run_validator(root))
        ledger(root).write_text(ledger(root).read_text() + '\n### Material Edit Start Record\nMaterial project-file edits: YES\n')
        assert_fails_with(run_validator(root), 'material edit recorded at or after IU reopening')
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_reopened(root, reset=False)
        row = '| 4 | hirmos continue | ROUTE_BACK | NO_SCOPE_CHANGE | NO_SCOPE_CHANGE | IU-01.md | Pass 4 review | Reopen IU-01 | hirmos continue |\n'
        replacing(row, row + AUTHORIZATION_PASS.replace('| 3 |', '| 5 |', 1))(root)
        set_state(root, continuation_pass=5)
        assert_fails_with(run_validator(root), 'renewed IU authorization after ROUTE_BACK has no defined decision-to-contract version binding')


def test_numbered_historical_edit_without_a_separate_route_back_heading() -> None:
    with clean_session_fixture('hirmos-iu-gate-') as root:
        write_reopened(root, reset=True)
        replacing('## Continue Pass 4 — ROUTE_BACK', '## Route-Back / Correction Ledger')(root)
        assert_passes(run_validator(root))
        ledger(root).write_text(ledger(root).read_text() + '\n### Material Edit Start Record\nMaterial project-file edits: YES\n')
        assert_fails_with(run_validator(root), 'cannot locate the material edit relative to IU reopening in pass 4')



# R7a: Result names a later completion decision, not a new authority source.
def r7a_later_result_fixture():
    from test_unresolved_active_boundary import records, replace, append_row
    r=records(affected='implementation completion', number=3)
    t=r[0]
    t=replace(t,'- ID: UI-01','- ID: UI-01\n- Title: Accept the actual output')
    t=replace(t,'- Source producer/capability: session-scope','- Source producer/capability: session-implementation-review in Continue Pass 3')
    t=replace(t,'- Decision owner: user','- Decision owner: User')
    t=replace(t,'| 1 | UI-01 | OPENED | fixture owner | sequence 1 |','| 1 | UI-01 | OPEN | fixture owner | Continue Pass 3 |')
    t=append_row(t,'| Contribution ID | Producer |','| PC-03 | session-implementation-review | Implementation | Continue Pass 3, fixture output | ITEMS_FOUND | UI-01 | reviewed output |')
    row={'raw':'NEEDS_USER_DECISION — exact output, UI-01','types':['IU_EXECUTION_AUTHORIZATION'],'type_declined':False,'command':'hirmos continue "Accept IU plan and begin IU execution"','number':3}
    return t,row

def r7a_result_check(text, row, expected=None):
    from tempfile import TemporaryDirectory
    from governance_records import _iu_authorization_result_conflict
    with TemporaryDirectory() as d:
        p=Path(d);(p/'unresolved-items.md').write_text(text)
        assert _iu_authorization_result_conflict(p,row)==expected, (row,expected)

def test_r7a_later_result_bound():r7a_result_check(*r7a_later_result_fixture())
def test_r7a_later_result_wrong_boundary():
    t,r=r7a_later_result_fixture();r7a_result_check(t.replace('implementation completion','pre-edit admission'),r,'NEEDS_USER_DECISION')
def test_r7a_later_result_wrong_item():
    t,r=r7a_later_result_fixture();r['raw']=r['raw'].replace('UI-01','UI-99');r7a_result_check(t,r,'NEEDS_USER_DECISION')
def test_r7a_later_result_wrong_pass():
    t,r=r7a_later_result_fixture();r['number']=4;r7a_result_check(t,r,'NEEDS_USER_DECISION')
def test_r7a_later_result_missing_producer():
    t,r=r7a_later_result_fixture();t='\n'.join(line for line in t.splitlines() if not line.startswith('| PC-03 |'));r7a_result_check(t,r,'NEEDS_USER_DECISION')
def test_r7a_later_result_denied_command():
    t,r=r7a_later_result_fixture();r['command']='hirmos continue "Do not authorize execution"';r7a_result_check(t,r,'NEEDS_USER_DECISION')
def test_r7a_later_result_ambiguous_note():
    t,r=r7a_later_result_fixture();r['raw']+='; execution authorization pending';r7a_result_check(t,r,'NEEDS_USER_DECISION')
def test_r7a_later_result_unbound_opening():
    t,r=r7a_later_result_fixture();t=t.replace('| Continue Pass 3 | fixture evidence |','| Continue Pass 2 | fixture evidence |');r7a_result_check(t,r,'NEEDS_USER_DECISION')

if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'IU execution gate record focused fixtures'))
