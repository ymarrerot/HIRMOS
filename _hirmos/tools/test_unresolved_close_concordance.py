#!/usr/bin/env python3
"""Focused fixtures for unresolved-register close-time concordance.

At active pre-close validation, each item's current status in the Inventory
Summary and in its detail block must agree with its latest status-bearing
disposition, the ledger's close-time candidate review must not contradict the
register, and the Register Controls must agree with the inventory and history.
The check runs once close-time triage or the final close decision is recorded.
An archived register is checked the same way and is never rewritten.

Every negative case starts from a control that a positive case proves passing
(`write_closing_session`, `write_final_close_session` or the archived control),
applies one mutation and requires the specific diagnostic.

The stale shapes (CARRIED after AUTO_RESOLVED_NOW, OPEN after NO_LONGER_APPLIES,
a `0 open` control beside an OPEN item, a stale resolved count) follow a real
closed session register.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from _fixture_support import clean_session_fixture, replace_text, run_cases, run_validator, write_active_state
from test_l832z_start_boundary_gate import write_material_edit, write_scope
from test_validator_regressions import _l831a_write_generated_session, write_ready_session_navigation_fixture

CONCORDANCE = 'unresolved-items close concordance: '
REGISTER = 'session/unresolved-items.md'
ARCHIVE_NAME = '2026-01-02-archived-register'
ARCHIVED_REGISTER = f'system/history/sessions/{ARCHIVE_NAME}/unresolved-items.md'
USER_AT_CLOSE = 'user, at `hirmos close`'
HIRMOS_AT_CLOSE = 'HIRMOS, close'

# (item id, classification, Inventory Summary current status, detail block current status or None for no block)
CONCORDANT_ITEMS = [
    ('NG-01', 'NON_GATING', 'RESOLVED', 'RESOLVED — implemented and tested'),
    ('NG-02', 'NON_GATING', 'NOT_APPLICABLE', 'NOT_APPLICABLE'),
    ('NG-03', 'NON_GATING', 'CARRIED (approved at close)', 'CARRIED'),
    ('TR-01', 'TECHNICAL_REVIEW', 'OPEN', 'OPEN'),
]
# (seq, item id cell, disposition, decided by/source)
CONCORDANT_DISPOSITIONS = [
    (1, 'NG-01…NG-03', 'CARRIED as non-gating with recommendation', 'HIRMOS (start)'),
    (2, 'TR-01', 'OPEN technical review', 'HIRMOS (start)'),
    (3, 'NG-01', 'REVALIDATED at implementation review', 'HIRMOS, Pass 1'),
    (4, 'NG-01', 'AUTO_RESOLVED_NOW', HIRMOS_AT_CLOSE),
    (5, 'NG-02 (browser check), per AC-08', 'NO_LONGER_APPLIES', USER_AT_CLOSE),
    (6, 'NG-03', 'APPROVED_CARRY_FORWARD', USER_AT_CLOSE),
]
REVIEW_CONTROLS = {
    'Direct review required before every lifecycle boundary': 'YES',
    'Last direct review boundary': 'Pass 1 close',
    'Last direct review result': 'CLEAR',
}
CONCORDANT_CONTROLS = {
    **REVIEW_CONTROLS,
    'Blocking status': 'NOT_BLOCKED',
    'Gated item count': '0',
    'Non-gating item count': '0 open (NG-01, NG-02 dispositioned at close; NG-03 approved carry-forward)',
    'Technical-review item count': '1 open (TR-01)',
    'Resolved item count this session': '1 (NG-01)',
}
CLOSE_REVIEW = """
## Close-Time Carry-Forward Candidate Review
| Candidate | Safe to resolve now? | User/action required? | Disposition | User approval for deferral | Evidence pointer |
|---|---|---|---|---|---|
| Implemented non-gating behavior (NG-01) | YES | NO | AUTO_RESOLVED_NOW | n/a | register Seq 4 |
| Browser check (NG-02) | NO | YES | NO_LONGER_APPLIES | n/a — user decision at close | register Seq 5 |
| Follow-up limitation (NG-03) | NO | YES | APPROVED_CARRY_FORWARD | user approved deferral at `hirmos close` | register Seq 6 |
| Project-root Finder metadata blocking the validator | YES with approval | YES | USER_RESOLVED_NOW | user approved deletion at close | close evidence |
"""
EMPTY_REVIEW = CLOSE_REVIEW.split('| Implemented', 1)[0]
# A final close with no new triage candidates: the item was resolved in an earlier continuation.
FINAL_ITEMS = [('NG-01', 'NON_GATING', 'RESOLVED', 'RESOLVED')]
FINAL_DISPOSITIONS = [
    (1, 'NG-01', 'OPENED (non-gating)', 'HIRMOS (start)'),
    (2, 'NG-01', 'RESOLVED (accepted)', 'user, Continue Pass 1'),
]
FINAL_CONTROLS = {**REVIEW_CONTROLS, 'Gated item count': '0', 'Technical-review item count': '0', 'Blocking status': 'NOT_BLOCKED', 'Non-gating item count': '0 open', 'Resolved item count this session': '1 (NG-01)'}
CLOSE_VERDICT = """
## 15. Session Satisfaction Review and Close Verification

### Close verdict

- Verdict: ACCEPTED
- Rationale: fixture close decision with no remaining triage candidates
"""


def register_text(root: Path, items, dispositions, controls) -> str:
    text = (root / 'core/templates/session/unresolved-items.md').read_text()

    def insert_after_table_header(body: str, header_start: str, rows: str) -> str:
        lines = body.splitlines(keepends=True)
        index = next(i for i, line in enumerate(lines) if line.startswith(header_start))
        return ''.join(lines[:index + 2]) + rows + ''.join(lines[index + 2:])

    inventory = ''.join(
        f'| {item_id} | Title {item_id} | {classification} | user | user-facing | close | {status} | keep | '
        f'{"YES" if detail is not None else "NO"} |\n'
        for item_id, classification, status, detail in items
    )
    blocks = ''.join(
        f'### `{item_id}` — Title {item_id}\n\n- ID: {item_id}\n- Classification: {classification}\n'
        f'- Current status: {detail}\n- Description: Bounded fixture item {item_id}\n- Source producer/capability: session-scope\n- Source evidence: fixture scope\n- Downstream impact: bounded close review\n- Assumption if carried: use the scoped assumption\n- Options: choose or stop\n- What happens after answer: reconcile scope\n- Revalidation point: close\n- Disposition history reference: Disposition History\n\n'
        for item_id, classification, _status, detail in items if detail is not None
    )
    history = ''.join(
        f'| {seq} | {ids} | {disposition} | {source} | 2026-07-06 / close | this register | fixture |\n'
        for seq, ids, disposition, source in dispositions
    )
    ids = ', '.join(dict.fromkeys(item_id for item_id, *_ in items))
    producers = ('| PC-01 | understand-system-state | Understand System State | fixture evidence | NONE_FOUND | none | reviewed fixture |\n'
                 f'| PC-02 | session-scope | Design | fixture scope | {"ITEMS_FOUND" if ids else "NONE_FOUND"} | {ids or "none"} | bounded decision inventory |\n'
                 '| PC-03 | session-implementation-review | Implementation | fixture evidence | NONE_FOUND | none | reviewed fixture work |\n'
                 '| PC-04 | update-system-state | Update System State | fixture evidence | NONE_FOUND | none | assessed close triage |\n')
    text = insert_after_table_header(text, '| Contribution ID | Producer |', producers)
    for classification, prefix, fields in (
        ('GATED', '| Item ID | User-facing question |', 'Fixture decision | Choose safe option | affects scope | choose or stop | reconcile scope'),
        ('NON_GATING', '| Item ID | Assumption | Why it is safe enough for now |', 'Scoped assumption | reversible | may need revision | bounded fixture | close'),
        ('TECHNICAL_REVIEW', '| Item ID | Decision / assumption to inspect |', 'Review fixture | SESSION_SCOPE.md | affects review | challenge in session')):
        feed = ''.join(f'| {item_id} | {fields} |\n' for item_id, c, status, _ in items if c == classification and (status.startswith(('OPEN','BLOCKED','CARRIED')) or status.startswith('ACCEPTED_AS_BASELINE')))
        text = insert_after_table_header(text, prefix, feed)
    text = insert_after_table_header(text, '| Item ID | Title | Classification |', inventory)
    text = insert_after_table_header(text, '| Seq | Item ID | Disposition |', history)
    marker = '## Derived current views'
    assert text.count(marker) == 1
    text = text.replace(marker, blocks + marker)
    for name, value in controls.items():
        lines = text.splitlines(keepends=True)
        index = next(i for i, line in enumerate(lines) if line.startswith(f'- {name}:'))
        lines[index] = f'- {name}: {value}\n'
        text = ''.join(lines)
    return text


def write_active_session(root: Path, items, dispositions, controls) -> None:
    write_active_state(root, '2026-07-06-001', timestamp='2026-07-06T00:00:00Z', stage='implementation', continuation_pass=1)
    write_scope(root, accepted=True, no_iu_rationale='A single bounded fixture edit with one validator check.')
    write_material_edit(root, baseline_accepted=True)
    (root / REGISTER).write_text(register_text(root, items, dispositions, controls))


def write_closing_session(root: Path, items=CONCORDANT_ITEMS, dispositions=CONCORDANT_DISPOSITIONS, controls=CONCORDANT_CONTROLS) -> None:
    """Passing control: an active no-IU session whose register and ledger record close-time triage."""
    write_active_session(root, items, dispositions, controls)
    ledger = root / 'session/SESSION_LEDGER.md'
    ledger.write_text(ledger.read_text() + CLOSE_REVIEW)


def record_published_validation(root: Path) -> None:
    ledger = root / 'session/SESSION_LEDGER.md'
    ledger.write_text(ledger.read_text() + """
## PROD-L8.31 Generated-Run Mechanical Gate Record — Pass 1 (pre-close)
| Gate | Value |
|---|---|
| Active generated-artifact validation result | PASS |
| Mechanical gate decision: PASS / FAIL / BLOCKED | PASS |
""")


def write_final_close_session(root: Path) -> None:
    """Passing control: the final close decision is recorded and there is no new close-time triage."""
    write_active_session(root, FINAL_ITEMS, FINAL_DISPOSITIONS, FINAL_CONTROLS)
    write_active_review_log(root, 'Pass 1 close', 0, 0)
    record_published_validation(root)
    scope = root / 'session/SESSION_SCOPE.md'
    scope.write_text(scope.read_text() + CLOSE_VERDICT)
    ledger = root / 'session/SESSION_LEDGER.md'
    ledger.write_text(ledger.read_text() + EMPTY_REVIEW)


def write_archived_register(root: Path, items=CONCORDANT_ITEMS) -> Path:
    """Passing control: an archived session whose register is concordant."""
    archived = _l831a_write_generated_session(root, name=ARCHIVE_NAME, execution='# SESSION_LEDGER.md\n\nClosed fixture session.\n' + EMPTY_REVIEW)
    register = archived / 'unresolved-items.md'
    register.write_text(register_text(root, items, CONCORDANT_DISPOSITIONS, CONCORDANT_CONTROLS))
    cf = root / 'system/accepted-state/CARRY_FORWARD.md'
    body = cf.read_text()
    body = body.replace('| none | none | none | none | none | none | none | none | none | none |', f'| CF-20260102-001 | limitation | user | Check scoped limitation | fixture review evidence | {ARCHIVE_NAME} | NG-03 | {ARCHIVE_NAME}:NG-03 | {USER_AT_CLOSE} | ACTIVE |', 1)
    cf.write_text(body)
    return register


def replaced(rows, key, new):
    assert sum(1 for row in rows if row[0] == key) == 1, key
    return [new if row[0] == key else row for row in rows]


def edit(relative: str, old: str, new: str):
    return lambda root: replace_text(root / relative, old, new)


def assert_passes(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode == 0, result.stdout
    assert not any(line.startswith(('NOTICE: ', 'FAIL: ')) for line in result.stdout.splitlines()), result.stdout


def assert_fails_with(result: subprocess.CompletedProcess[str], *fragments: str, where: str = REGISTER) -> None:
    failures = [line for line in result.stdout.splitlines() if line.startswith('FAIL: ' + CONCORDANCE)]
    for fragment in fragments:
        if result.returncode != 1 or not any(fragment in line and f' in {where}' in line for line in failures):
            raise AssertionError(
                f'Expected validator exit 1 with a concordance FAIL line containing {fragment!r}; '
                f'got exit {result.returncode}:\n{result.stdout}'
            )


def mutated(control, mutate, *fragments: str) -> None:
    """Apply one mutation to a passing control and require the specific diagnostic."""
    with clean_session_fixture('hirmos-unresolved-') as root:
        control(root)
        mutate(root)
        assert_fails_with(run_validator(root), *fragments)


def closing_with(**changes):
    """The closing control rebuilt with one changed input (items, dispositions or controls)."""
    return lambda root: write_closing_session(root, **changes)


def fails_with_change(*fragments: str, **changes) -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        write_closing_session(root, **changes)
        assert_fails_with(run_validator(root), *fragments)


# Passing controls and other legal states.

def test_closing_control_with_resolved_open_carried_and_not_applicable_items_passes() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        write_closing_session(root)
        assert_passes(run_validator(root))


def test_final_close_control_without_new_dispositions_passes() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        write_final_close_session(root)
        assert_passes(run_validator(root))


def test_markup_reference_and_range_variants_in_a_concordant_register_pass() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        write_closing_session(root, dispositions=replaced(
            CONCORDANT_DISPOSITIONS, 1, (1, 'NG-01 - NG-03', 'CARRIED as non-gating with recommendation', 'HIRMOS (start)')))
        register = root / REGISTER
        text = register.read_text()
        for old, new in (
            ('### `NG-01` — Title NG-01\n', '### NG-01: Title NG-01\n\n#### Options\n\n- none\n'),
            ('- Current status: NOT_APPLICABLE\n', '- **Current status:** NOT_APPLICABLE\n- Current status: NOT_APPLICABLE\n'),
            ('- Blocking status: NOT_BLOCKED\n', '- **Blocking status:** NOT_BLOCKED\n'),
        ):
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        register.write_text(text)
        assert_passes(run_validator(root))


def write_active_review_log(root, boundary, non_gating, technical):
    ledger = root / 'session/SESSION_LEDGER.md'
    # write_material_edit supplies an empty fixture review; replace that
    # synthetic row with the material register's actual current review.
    text = ledger.read_text().split('## Unresolved Register Direct Review Log', 1)[0]
    ledger.write_text(text + f"""
## Unresolved Register Direct Review Log
| Boundary | Register reviewed directly? | Blocking status | Gated count | Non-gating count | Technical-review count | Evidence pointer |
|---|---|---|---|---|---|---|
| {boundary} | YES | NOT_BLOCKED | 0 | {non_gating} | {technical} | unresolved-items.md |
""")


def test_register_before_close_reconciliation_is_not_close_checked() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        write_active_session(
            root,
            items=[('NG-01', 'NON_GATING', 'CARRIED', 'CARRIED'), ('TR-01', 'TECHNICAL_REVIEW', 'ACCEPTED_AS_BASELINE', 'OPEN')],
            dispositions=[(1, 'NG-01', 'CARRIED as non-gating with recommendation', 'HIRMOS (start)'),
                          (2, 'TR-01', 'OPEN technical review', 'HIRMOS (start)')],
            controls={**REVIEW_CONTROLS, 'Last direct review boundary': 'Pass 1 pre-edit admission', 'Blocking status': 'NOT_BLOCKED', 'Gated item count': '0', 'Non-gating item count': '1', 'Technical-review item count': '1', 'Resolved item count this session': '0'},
        )
        write_active_review_log(root, 'Pass 1 pre-edit admission', 1, 1)
        assert_passes(run_validator(root))


def test_close_ready_state_before_close_time_triage_is_not_close_checked() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        write_active_session(
            root,
            items=[('NG-01', 'NON_GATING', 'CARRIED', 'CARRIED')],
            dispositions=[(1, 'NG-01', 'CARRIED as non-gating with recommendation', 'HIRMOS (start)')],
            controls={**REVIEW_CONTROLS, 'Last direct review boundary': 'Pass 1 implementation completion', 'Blocking status': 'NOT_BLOCKED', 'Gated item count': '0', 'Non-gating item count': '1', 'Technical-review item count': '0', 'Resolved item count this session': '0'},
        )
        write_active_review_log(root, 'Pass 1 implementation completion', 1, 0)
        path = root / 'session/SESSION_STATE.json'
        state = json.loads(path.read_text())
        state.update(lifecycle_stage='close_ready', recommended_next_command='hirmos close',
                     allowed_next_commands=['hirmos close', 'hirmos status'])
        path.write_text(json.dumps(state, indent=2) + '\n')
        write_ready_session_navigation_fixture(root)
        scope = root / 'session/SESSION_SCOPE.md'
        scope.write_text(scope.read_text() + CLOSE_VERDICT.replace('- Verdict: ACCEPTED', '- Verdict: PENDING (set by `hirmos close`)'))
        record_published_validation(root)
        # `hirmos close` has not triaged the register yet; carried or stale views are its work to reconcile.
        assert_passes(run_validator(root))


# Final close decision with no new dispositions: the existing register still has to agree.

def test_final_close_with_detail_contradicting_the_resolution_fails() -> None:
    mutated(write_final_close_session, edit(REGISTER, '- Current status: RESOLVED\n', '- Current status: OPEN\n'),
            'item NG-01: latest disposition Seq 2 RESOLVED means current status RESOLVED, but detail block says OPEN')


def test_ledger_close_result_alone_activates_the_check() -> None:
    def mutate(root: Path) -> None:
        replace_text(root / 'session/SESSION_SCOPE.md', '- Verdict: ACCEPTED', '- Verdict: PENDING')
        ledger = root / 'session/SESSION_LEDGER.md'
        ledger.write_text(ledger.read_text() + '\n## Close Command Output Summary\n- Close result: CLOSED_ACCEPTED\n')
        replace_text(root / REGISTER, '- Current status: RESOLVED\n', '- Current status: OPEN\n')
    mutated(write_final_close_session, mutate, 'item NG-01: latest disposition Seq 2 RESOLVED means current status RESOLVED, but detail block says OPEN')


# Closing control + one mutation: stale current status against the latest disposition.

def test_carried_status_after_auto_resolved_now_fails() -> None:
    fails_with_change(
        'item NG-01: latest disposition Seq 4 AUTO_RESOLVED_NOW means current status RESOLVED, but '
        'Inventory Summary says CARRIED and detail block says CARRIED',
        items=replaced(CONCORDANT_ITEMS, 'NG-01', ('NG-01', 'NON_GATING', 'CARRIED', 'CARRIED')),
    )


def test_open_status_after_no_longer_applies_fails() -> None:
    fails_with_change(
        'item TR-01: latest disposition Seq 7 NO_LONGER_APPLIES means current status NOT_APPLICABLE, but '
        'Inventory Summary says OPEN and detail block says OPEN',
        dispositions=CONCORDANT_DISPOSITIONS + [(7, 'TR-01', 'NO_LONGER_APPLIES (for this project)', HIRMOS_AT_CLOSE)],
    )


def test_detail_block_contradicting_inventory_and_disposition_fails() -> None:
    fails_with_change(
        'item NG-01: latest disposition Seq 4 AUTO_RESOLVED_NOW means current status RESOLVED, but detail block says OPEN',
        items=replaced(CONCORDANT_ITEMS, 'NG-01', ('NG-01', 'NON_GATING', 'RESOLVED', 'OPEN')),
    )


def test_conflicting_current_status_fields_in_one_detail_block_fail() -> None:
    mutated(write_closing_session,
            edit(REGISTER, '- Current status: RESOLVED — implemented and tested\n', '- Current status: RESOLVED — implemented and tested\n- Current status: OPEN\n'),
            'item NG-01: detail block has conflicting Current status fields (OPEN, RESOLVED)')


def test_status_outside_the_register_vocabulary_fails() -> None:
    fails_with_change(
        "item NG-01: Inventory Summary row status 'ACCEPTED_AS_BASELINE' does not begin with a permitted value",
        items=replaced(CONCORDANT_ITEMS, 'NG-01', ('NG-01', 'NON_GATING', 'ACCEPTED_AS_BASELINE', 'RESOLVED')),
    )


def test_item_ids_of_any_shape_are_matched_against_the_inventory() -> None:
    fails_with_change(
        'item Q1: latest disposition Seq 7 USER_RESOLVED_NOW means current status RESOLVED, but '
        'Inventory Summary says OPEN and detail block says OPEN',
        items=CONCORDANT_ITEMS + [('Q1', 'GATED', 'OPEN', 'OPEN')],
        dispositions=CONCORDANT_DISPOSITIONS + [(7, 'Q1', 'USER_RESOLVED_NOW', USER_AT_CLOSE)],
    )


# Closing control + one mutation: item identity, required history and ordering.

def test_duplicate_inventory_item_id_fails() -> None:
    fails_with_change('item NG-01: duplicate Inventory Summary row (ambiguous item identity)',
                      items=CONCORDANT_ITEMS + [('NG-01', 'NON_GATING', 'RESOLVED', None)])


def test_material_item_without_detail_block_fails() -> None:
    fails_with_change('item NG-01: material item has no detail block',
                      items=replaced(CONCORDANT_ITEMS, 'NG-01', ('NG-01', 'NON_GATING', 'RESOLVED', None)))


def test_resolved_item_without_resolution_history_fails() -> None:
    fails_with_change('item TR-02: RESOLVED without a resolution entry in Disposition History',
                      items=CONCORDANT_ITEMS + [('TR-02', 'TECHNICAL_REVIEW', 'RESOLVED', 'RESOLVED')])


def test_inventory_contradicting_detail_block_without_disposition_fails() -> None:
    fails_with_change('item TR-02: Inventory Summary says RESOLVED but detail block says OPEN',
                      items=CONCORDANT_ITEMS + [('TR-02', 'TECHNICAL_REVIEW', 'RESOLVED', 'OPEN')])


def test_unknown_member_of_a_grouped_disposition_fails() -> None:
    mutated(write_closing_session, edit(REGISTER, '| 4 | NG-01 |', '| 4 | NG-01, MISSING-99 |'),
            'Disposition History Seq 4 names item MISSING-99, which has no Inventory Summary row')


def test_disposition_for_an_unknown_item_fails() -> None:
    fails_with_change('Disposition History Seq 7 names item NG-09, which has no Inventory Summary row',
                      dispositions=CONCORDANT_DISPOSITIONS + [(7, 'NG-09', 'AUTO_RESOLVED_NOW', HIRMOS_AT_CLOSE)])


def test_ambiguous_disposition_ordering_fails() -> None:
    fails_with_change('Disposition History Seq 4 follows Seq 6; the append-only history must be strictly increasing',
                      dispositions=CONCORDANT_DISPOSITIONS + [(4, 'NG-01', 'AUTO_RESOLVED_NOW', HIRMOS_AT_CLOSE)])


# Closing control + one mutation: carry-forward approval and the ledger's candidate review.

def test_carry_forward_without_approved_disposition_fails() -> None:
    mutated(write_closing_session, edit(REGISTER, '| 6 | NG-03 | APPROVED_CARRY_FORWARD |', '| 6 | NG-03 | CARRIED (kept) |'),
            'item NG-03: carry-forward claimed at close without an APPROVED_CARRY_FORWARD disposition')


def test_approved_carry_forward_without_approval_source_fails() -> None:
    for source in ('<approval source>', 'n/a', '', 'TBD', 'no approval'):
        fails_with_change('item NG-03: APPROVED_CARRY_FORWARD at Seq 6 has no approval/deferral source',
                          dispositions=replaced(CONCORDANT_DISPOSITIONS, 6, (6, 'NG-03', 'APPROVED_CARRY_FORWARD', source)))


def test_ledger_disposition_contradicting_the_register_fails() -> None:
    mutated(write_closing_session,
            edit('session/SESSION_LEDGER.md', '(NG-01) | YES | NO | AUTO_RESOLVED_NOW |', '(NG-01) | NO | YES | BLOCKING_UNRESOLVED |'),
            'item NG-01: the ledger Close-Time Carry-Forward Candidate Review records BLOCKING_UNRESOLVED (BLOCKED) '
            'but the register latest disposition Seq 4 AUTO_RESOLVED_NOW means RESOLVED')


def test_ledger_approved_carry_forward_without_user_approval_fails() -> None:
    mutated(write_closing_session,
            edit('session/SESSION_LEDGER.md', '| user approved deferral at `hirmos close` |', '| <approval source> |'),
            "ledger Close-Time Carry-Forward Candidate Review: APPROVED_CARRY_FORWARD for 'Follow-up limitation (NG-03)' has no user approval for deferral")


# Closing control + one mutation: Register Controls.

def test_open_count_control_contradicting_inventory_fails() -> None:
    fails_with_change(
        'Register Controls "technical-review item count" states',
        'the Inventory Summary has 1 TECHNICAL_REVIEW item(s) with current status OPEN or BLOCKED (TR-01)',
        controls={**CONCORDANT_CONTROLS, 'Technical-review item count': '0 open (TR-01 dispositioned at close)'},
    )


def test_stale_resolved_item_count_fails() -> None:
    fails_with_change(
        'Register Controls "resolved item count this session" states \'0\' but Disposition History records 1 item(s) resolved this session (NG-01)',
        controls={**CONCORDANT_CONTROLS, 'Resolved item count this session': '0'},
    )


def test_control_recorded_twice_with_different_values_fails() -> None:
    mutated(write_closing_session,
            edit(REGISTER, '- Technical-review item count: 1 open (TR-01)\n', '- Technical-review item count: 1 open (TR-01)\n- Technical-review item count: 0 open\n'),
            'Register Controls "technical-review item count" is recorded more than once with different values')


def test_not_blocked_control_beside_blocked_item_fails() -> None:
    fails_with_change(
        'Register Controls blocking status is NOT_BLOCKED but item(s) GI-01 are BLOCKED',
        items=CONCORDANT_ITEMS + [('GI-01', 'GATED', 'BLOCKED', 'BLOCKED')],
        dispositions=CONCORDANT_DISPOSITIONS + [(7, 'GI-01', 'BLOCKING_UNRESOLVED', USER_AT_CLOSE)],
        controls={**CONCORDANT_CONTROLS, 'Gated item count': '1'},
    )


# Archived registers: no exemption for being an archive; never rewritten.

def test_archived_concordant_register_passes_without_notice() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        write_archived_register(root)
        assert_passes(run_validator(root))


def test_newly_archived_contradictory_register_fails_and_is_not_rewritten() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        register = write_archived_register(root, items=replaced(CONCORDANT_ITEMS, 'NG-01', ('NG-01', 'NON_GATING', 'CARRIED', 'CARRIED')))
        before = hashlib.sha256(register.read_bytes()).hexdigest()
        result = run_validator(root)
        lines = result.stdout.splitlines()
        assert result.returncode == 1, result.stdout
        assert not any(line.startswith('NOTICE: ') for line in lines), result.stdout
        failures = [line for line in lines if line.startswith('FAIL: ' + CONCORDANCE)]
        assert len(failures) == 1, result.stdout
        assert '1 discrepancy(ies): item NG-01: latest disposition Seq 4 AUTO_RESOLVED_NOW means current status RESOLVED' in failures[0], failures[0]
        assert failures[0].endswith(
            f' in {ARCHIVED_REGISTER} [archived session: immutable evidence, do not rewrite; {ARCHIVED_REGISTER} sha256={before}]'
        ), failures[0]
        assert hashlib.sha256(register.read_bytes()).hexdigest() == before, 'validator must not rewrite an archive'


def partial_manifest(root):
    text = (root / 'core/templates/system/history/sessions/ARCHIVE_MANIFEST.md').read_text()
    for old, new in (
        ('| Archive manifest verdict | ACCEPTED / PARTIAL / BLOCKED / ABORT_HISTORY_ONLY |', '| Archive manifest verdict | PARTIAL |'),
        ('| Close output may claim normal close success | YES / NO |', '| Close output may claim normal close success | NO |'),
        ('| Failure class, if unresolved | ACTIVE_FIXABLE / ARCHIVE_TRANSACTION_REPAIRABLE / ARCHIVE_HISTORICAL_IMMUTABLE / NOT_APPLICABLE | |',
         '| Failure class, if unresolved | ACTIVE_FIXABLE | pre-archive unresolved-register concordance failed; closed partial |'),
    ):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    css = root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md'
    current = css.read_text()
    pointer = f'_hirmos/system/history/sessions/{ARCHIVE_NAME}/ARCHIVE_MANIFEST.md'
    row = f'| 2026-01-02 | {ARCHIVE_NAME} | partial close | PARTIAL | {pointer} | {pointer} | Historical deviation, no clean close claimed |'
    placeholder = '| none | none | none | none | none | none | No governed work recorded |'
    if row not in current:
        assert placeholder in current
        css.write_text(current.replace(placeholder, row, 1))
    return text


def test_archive_that_recorded_a_non_normal_close_deviation_is_reported_by_notice() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        register = write_archived_register(root, items=replaced(CONCORDANT_ITEMS, 'NG-01', ('NG-01', 'NON_GATING', 'CARRIED', 'CARRIED')))
        manifest = register.parent / 'ARCHIVE_MANIFEST.md'
        manifest.write_text(partial_manifest(root))
        before = hashlib.sha256(register.read_bytes()).hexdigest()
        result = run_validator(root)
        lines = result.stdout.splitlines()
        assert result.returncode == 0, result.stdout
        notices = [line for line in lines if line.startswith('NOTICE: ' + CONCORDANCE)]
        assert not any(line.startswith('FAIL: ' + CONCORDANCE) for line in lines), result.stdout
        assert len(notices) == 1, result.stdout
        assert (
            '[recorded archive deviation: ARCHIVE_MANIFEST.md verdict PARTIAL, normal close success not claimed, '
            f'failure class ACTIVE_FIXABLE; archive not rewritten; not a clean close; {ARCHIVED_REGISTER} sha256={before}]'
        ) in notices[0], notices[0]
        assert hashlib.sha256(register.read_bytes()).hexdigest() == before, 'validator must not rewrite an archive'


def final_with_scope_items(root):
    write_final_close_session(root)
    path = root / 'session/SESSION_SCOPE.md'
    path.write_text(path.read_text() + '\n## Unresolved Items Control\n- Resolved items this session: 1 (NG-01)\n')


def test_final_close_independent_item_evidence_requires_a_complete_register() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        final_with_scope_items(root)
        assert_passes(run_validator(root))
        for substitution in ('', (root / 'core/templates/session/unresolved-items.md').read_text(),
                             register_text(root, [], [], {**FINAL_CONTROLS, 'Resolved item count this session': '0'})):
            (root / REGISTER).write_text(substitution)
            assert_fails_with(run_validator(root), 'SESSION_SCOPE.md Resolved items this session names NG-01',
                              'records 1 items but inventory has 0')


def test_zero_item_close_with_complete_empty_tables() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        write_final_close_session(root)
        path = root / REGISTER
        path.write_text(register_text(root, [], [], {**FINAL_CONTROLS, 'Resolved item count this session': '0'}))
        ledger = root / 'session/SESSION_LEDGER.md'
        assert_passes(run_validator(root))
        replace_text(ledger, '| Candidate |', '| Subject |')
        assert_fails_with(run_validator(root), 'requires named Candidate and Disposition columns')


def test_final_close_requires_readable_counts_and_tables() -> None:
    for field in FINAL_CONTROLS:
        mutated(write_final_close_session, edit(REGISTER, f'- {field}: {FINAL_CONTROLS[field]}\n', ''),
                'Register Controls', field.lower())
    for header, replacement, reason in (
        ('| Seq | Item ID | Disposition |', '| Seq | Item ID | Decision |', 'Disposition History lacks a readable table'),
        ('| Item ID | Title | Classification |', '| Item ID | Title | Item class |', 'Inventory Summary lacks a readable table'),
    ):
        mutated(write_final_close_session, edit(REGISTER, header, replacement), reason)


def test_ledger_close_review_requires_candidate_header_and_disposition_identity() -> None:
    mutated(write_closing_session, edit('session/SESSION_LEDGER.md', '| Candidate |', '| Subject |'),
            'requires named Candidate and Disposition columns')
    mutated(write_closing_session, edit('session/SESSION_LEDGER.md', '| AUTO_RESOLVED_NOW |', '| USER_RESOLVED_NOW |'),
            'item NG-01: ledger disposition USER_RESOLVED_NOW lacks a matching Disposition History entry (latest AUTO_RESOLVED_NOW)')


def test_spaced_range_requires_every_member() -> None:
    mutated(write_closing_session, edit(REGISTER, 'NG-01…NG-03', 'NG-01 - NG-04'),
            'Disposition History Seq 1 names item NG-04, which has no Inventory Summary row')


def test_archive_empty_register_remains_a_failure() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        register = write_archived_register(root)
        register.write_text('')
        result = run_validator(root)
        assert_fails_with(result, 'Inventory Summary lacks a readable table', where=ARCHIVED_REGISTER)
        assert 'NOTICE: ' + CONCORDANCE not in result.stdout


def test_only_unambiguous_final_archive_controls_can_record_deviation() -> None:
    with clean_session_fixture('hirmos-unresolved-') as root:
        register = write_archived_register(root, items=replaced(CONCORDANT_ITEMS, 'NG-01', ('NG-01', 'NON_GATING', 'CARRIED', 'CARRIED')))
        manifest = register.parent / 'ARCHIVE_MANIFEST.md'
        earlier = ('## Earlier assessment\n| Field | Value |\n|---|---|\n| Archive manifest verdict | PARTIAL |\n'
                   '| Close output may claim normal close success | NO |\n| Failure class, if unresolved | ACTIVE_FIXABLE |\n\n')
        partial = earlier + partial_manifest(root)
        for verdict in ('PARTIAL', 'BLOCKED'):
            manifest.write_text(partial.replace('| Archive manifest verdict | PARTIAL |', f'| Archive manifest verdict | {verdict} |'))
            result = run_validator(root)
            assert result.returncode == 0 and 'NOTICE: ' + CONCORDANCE in result.stdout, result.stdout
        for old, new in (
            ('| Archive manifest verdict | PARTIAL |', '| Archive manifest verdict | ACCEPTED |'),
            ('| Archive manifest verdict | PARTIAL |', '| Archive manifest verdict | PARTIAL |\n| Archive manifest verdict | ACCEPTED |'),
            ('| Close output may claim normal close success | NO |', '| Close output may claim normal close success | YES |'),
            ('| Failure class, if unresolved | ACTIVE_FIXABLE |', '| Failure class, if unresolved | NOT_APPLICABLE |'),
        ):
            manifest.write_text(earlier + partial_manifest(root).replace(old, new))
            result = run_validator(root)
            assert_fails_with(result, 'latest disposition Seq 4 AUTO_RESOLVED_NOW', where=ARCHIVED_REGISTER)
            assert 'NOTICE: ' + CONCORDANCE not in result.stdout, result.stdout


# I3c: exercise the actual validator at prospective, published and archived
# close, not just the shared reader. These are synthetic fixture records.
def test_compact_final_close_and_proposed_check():
    from test_unresolved_obligation_coverage import compact_text
    with clean_session_fixture('hirmos-unresolved-compact-') as root:
        write_final_close_session(root)
        reg=root/REGISTER;reg.write_text(compact_text(reg.read_text()))
        assert_passes(run_validator(root))
        # Move the synthetic control to its legal proposed-close boundary.
        state_path=root/'session/SESSION_STATE.json';state=json.loads(state_path.read_text())
        state.update(lifecycle_stage='close_ready',recommended_next_command='hirmos close',allowed_next_commands=['hirmos close','hirmos status'])
        state_path.write_text(json.dumps(state,indent=2)+'\n')
        write_ready_session_navigation_fixture(root)
        path=root/'session/SESSION_LEDGER.md';published=path.read_text()
        proposed=published.replace('| Active generated-artifact validation result | PASS |','| Active generated-artifact validation result | PENDING |').replace('| Mechanical gate decision: PASS / FAIL / BLOCKED | PASS |','| Mechanical gate decision: PASS / FAIL / BLOCKED | PENDING |')
        path.write_text(proposed)
        result=run_validator(root,'--check-completion-candidate')
        assert result.returncode==0 and 'NOTICE: Completion candidate checks passed.' in result.stdout,result.stdout
        assert path.read_text()==proposed
        path.write_text(published);assert_passes(run_validator(root))


def test_compact_archive_concordance():
    from test_unresolved_obligation_coverage import compact_text
    with clean_session_fixture('hirmos-unresolved-compact-archive-') as root:
        reg=write_archived_register(root);reg.write_text(compact_text(reg.read_text()))
        assert_passes(run_validator(root))
        # No compact reference may hide a status contradicting disposition.
        reg.write_text(reg.read_text().replace('| NON_GATING | user | user-facing | close | RESOLVED |','| NON_GATING | user | user-facing | close | OPEN |',1))
        result=run_validator(root)
        assert_fails_with(result,'latest disposition Seq 4 AUTO_RESOLVED_NOW',where=ARCHIVED_REGISTER)


def test_compact_missing_owner_at_close():
    from test_unresolved_obligation_coverage import compact_text
    with clean_session_fixture('hirmos-unresolved-compact-') as root:
        write_final_close_session(root);reg=root/REGISTER
        text=compact_text(reg.read_text());start=text.index('## Disposition History');end=text.index('## Current Checkpoint Feed',start)
        reg.write_text(text[:start]+text[end:]);assert_fails_with(run_validator(root),'Disposition History lacks a readable',where=REGISTER)

# Recorded final archive coverage uses the same strict disposition as other
# archive findings. These synthetic fixtures exercise the real validator.
def write_recorded_final_archive(root, *, partial=False):
    verdict = CLOSE_VERDICT.replace('- Verdict: ACCEPTED', '- Verdict: PARTIAL') if partial else CLOSE_VERDICT
    archived = _l831a_write_generated_session(root, name=ARCHIVE_NAME,
        scope='# Session scope\n' + verdict, execution='''# Session ledger
## PROD-L8.31 Generated-Run Mechanical Gate Record — Pass 0 (pre-close)
| Gate | Value |
|---|---|
| Active generated-artifact validation result | PASS |
| Mechanical gate decision: PASS / FAIL / BLOCKED | PASS |
''' + EMPTY_REVIEW)
    register = archived / 'unresolved-items.md'
    register.write_text(register_text(root, FINAL_ITEMS, FINAL_DISPOSITIONS, FINAL_CONTROLS))
    if partial:
        (archived / 'ARCHIVE_MANIFEST.md').write_text(partial_manifest(root))
    return register


def test_recorded_final_archive_coverage_passes():
    with clean_session_fixture('hirmos-final-coverage-') as root:
        register = write_recorded_final_archive(root)
        before = register.read_bytes()
        assert_passes(run_validator(root))
        assert register.read_bytes() == before


def test_recorded_final_archive_missing_disclosure_fails():
    with clean_session_fixture('hirmos-final-coverage-') as root:
        register = write_recorded_final_archive(root)
        replace_text(register, '### Technical review pointer', '### Missing technical review pointer')
        before = register.read_bytes()
        result = run_validator(root)
        expected = ('FAIL: unresolved-items obligation coverage: Current Checkpoint Feed lacks Technical review pointer '
                    f'[archived session: immutable evidence, do not rewrite; {ARCHIVED_REGISTER} sha256={hashlib.sha256(before).hexdigest()}]')
        assert result.returncode == 1 and expected in result.stdout.splitlines(), result.stdout
        assert register.read_bytes() == before


def test_recorded_partial_archive_coverage_discloses_deviation():
    with clean_session_fixture('hirmos-final-coverage-') as root:
        register = write_recorded_final_archive(root, partial=True)
        assert_passes(run_validator(root))
        replace_text(register, '### Technical review pointer', '### Missing technical review pointer')
        before = register.read_bytes()
        manifest = register.parent / 'ARCHIVE_MANIFEST.md'
        original_manifest = manifest.read_bytes()
        result = run_validator(root)
        expected = ('NOTICE: unresolved-items obligation coverage: Current Checkpoint Feed lacks Technical review pointer '
                    '[recorded archive deviation: ARCHIVE_MANIFEST.md verdict PARTIAL, normal close success not claimed, '
                    f'failure class ACTIVE_FIXABLE; archive not rewritten; not a clean close; {ARCHIVED_REGISTER} sha256={hashlib.sha256(before).hexdigest()}]')
        assert result.returncode == 0 and expected in result.stdout.splitlines(), result.stdout
        assert register.read_bytes() == before and manifest.read_bytes() == original_manifest


def test_recorded_partial_archive_cannot_claim_normal_close_and_downgrade_coverage():
    with clean_session_fixture('hirmos-final-coverage-') as root:
        register = write_recorded_final_archive(root, partial=True)
        replace_text(register, '### Technical review pointer', '### Missing technical review pointer')
        manifest = register.parent / 'ARCHIVE_MANIFEST.md'
        replace_text(manifest, '| Close output may claim normal close success | NO |', '| Close output may claim normal close success | YES |')
        before = register.read_bytes()
        result = run_validator(root)
        assert result.returncode == 1 and 'FAIL: unresolved-items obligation coverage: Current Checkpoint Feed lacks Technical review pointer' in result.stdout, result.stdout
        assert 'NOTICE: unresolved-items obligation coverage:' not in result.stdout, result.stdout
        assert register.read_bytes() == before


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'Unresolved-register close concordance focused fixtures'))
