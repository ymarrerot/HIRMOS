#!/usr/bin/env python3
"""Focused fixtures for PROD-L8.33A continue command integration gate; expected at least 3 L8.33A focused cases."""
from __future__ import annotations

from pathlib import Path

from _fixture_support import (
    assert_rejected,
    clean_session_fixture,
    replace_text,
    run_cases,
    run_validator,
    write_active_state,
)
from test_validator_regressions import _full_fixture_iu, _l834_fixture_testing_posture

SESSION_ID = '2026-07-07-001'
TIMESTAMP = '2026-07-07T00:00:00Z'
REGISTER = """# Session Ledger

## Continuation Pass Register
| Pass | Command | Pass type | Scope effect | Scope impact | Artifacts updated | Evidence pointer | Result | Next command |
|---:|---|---|---|---|---|---|---|---|
| 1 | hirmos continue | ACCEPTANCE_ONLY | BASELINE_ACCEPTED | BASELINE_ACCEPTED | SESSION_SCOPE.md SESSION_LEDGER.md | User baseline acceptance | PASS | hirmos continue |
"""
MATERIAL_EDIT = """
## Material Edit Start Record
Timestamp: 2026-07-07T00:03:00Z
- Material project/source edits: YES
- Material project-file edits: YES
- Files/areas about to be edited: app/fixture.ts
- Active gate validator result: PASS
"""
AUTHORIZATION = ('| IU_EXECUTION_AUTHORIZED | before material project/source edits | PASS | user accepted IU plan + sealed IU files | '
                 'Continue Pass 3 | implementation execution may start |\n')
AUTHORIZATION_PASS = (
    '| 3 | hirmos continue | IU_EXECUTION_AUTHORIZATION | NO_SCOPE_CHANGE | NO_SCOPE_CHANGE | '
    'SESSION_LEDGER.md | User authorization to begin IU execution | PASS | hirmos continue |\n'
)
IU_GATE_REJECTION = 'PROD-L8.33A material edit before accepted IU plan and IU_EXECUTION_AUTHORIZED in session'


def write_scope(root: Path, *, decision: str, plan_status: str, no_iu_rationale: str, iu_plan: str = '') -> None:
    edit_authority = 'REQUIRES_IU_EXECUTION_AUTHORIZATION' if decision == 'REQUIRED' else 'AUTHORIZED_WITHOUT_IU'
    (root / 'session/SESSION_SCOPE.md').write_text(f"""# Session Scope

## 1. Session Identity

- Session ID: {SESSION_ID}
- Scope status: ACCEPTED
- Baseline acceptance authority recorded: YES
- Material project/source edit authorization: {edit_authority}

## PROD-L8.33A Continue Implementation Gate

- IU required/requested decision: {decision}
- IU plan status: {plan_status}
- No-IU rationale, if applicable: {no_iu_rationale}
{iu_plan}
""" + _l834_fixture_testing_posture())


def write_authorized_iu_entry(root: Path) -> None:
    _write_accepted_iu_entry(root, authorized=True)


def write_unauthorized_iu_edit(root: Path) -> None:
    _write_accepted_iu_entry(root, authorized=False)


def _write_accepted_iu_entry(root: Path, *, authorized: bool) -> None:
    write_active_state(
        root, SESSION_ID, timestamp=TIMESTAMP,
        stage='implementation' if authorized else 'implementation_readiness',
        continuation_pass=3 if authorized else 2,
    )
    decision = 'IMPLEMENTATION_AUTHORIZED' if authorized else 'BLOCKED'
    authorization_pass = AUTHORIZATION_PASS if authorized else ''
    authorization = AUTHORIZATION if authorized else ''
    write_scope(
        root, decision='REQUIRED', plan_status='ACCEPTED', no_iu_rationale='NOT_APPLICABLE',
        iu_plan='- Implementation units required: YES\n- Planned IU count: 1\n- SR-01: Simulate the bounded edit in app/fixture.ts.',
    )
    (root / 'session/implementation-units/IU-01.md').write_text(
        _full_fixture_iu(label='L8.33A', unit_result='PENDING — execution and review have not run.')
    )
    (root / 'session/SESSION_LEDGER.md').write_text(REGISTER + f"""| 2 | hirmos continue | ACCEPTANCE_ONLY | NO_SCOPE_CHANGE | NO_SCOPE_CHANGE | SESSION_SCOPE.md SESSION_LEDGER.md | User IU plan acceptance, IU-01.md | PASS | hirmos continue |
{authorization_pass}
IU Planning requested by user.

## PROD-L8.24 Pre-Execution Ledger Enforcement
### Pre-Material-Edit Ledger Row
Timestamp: 2026-07-07T00:02:00Z
Active session id: 2026-07-07-001
Source phase/session authority: SESSION_SCOPE.md SR-01
IU files verified: implementation-units/IU-01.md
IU Set Authority Checkpoint present: YES
Authorization decision: {decision}
Active gate validator result: PASS
Material implementation started: NO
First material-edit command/event: NOT_STARTED
Retrospective checkpoint or IU expansion: NO
Retrospective sealed-contract mutation: NO
Evidence path(s): SESSION_LEDGER.md

## PROD-L8.21 IU Set Authority Checkpoint
Authorization decision: {decision}
IU files created before material edits: YES
Non-placeholder IU review: PASS

### IU Set Coverage Map
| Source scope item | Source artifact | IU file(s) | Coverage status |
|---|---|---|---|
| SR-01 | SESSION_SCOPE.md | IU-01.md | COVERED |

## IU Planning / IU Execution Boundary Record
| Gate | Required before | Status | Authority source | Evidence pointer | Next allowed transition |
|---|---|---|---|---|---|
| IU_PLANNING_COMPLETE | before IU plan review checkpoint | PASS | implementation-units/IU-01.md | validation PASS | pause for IU Plan Review |
{authorization}
IU_PLAN_ACCEPTED: PASS
""" + MATERIAL_EDIT)
    from _fixture_support import write_empty_unresolved_review_fixture
    write_empty_unresolved_review_fixture(root)


def test_continue_with_requested_ius_and_same_pass_material_edit_fails() -> None:
    with clean_session_fixture('hirmos-l833a-') as root:
        write_active_state(root, SESSION_ID, timestamp=TIMESTAMP, stage='implementation', continuation_pass=1)
        write_scope(root, decision='REQUIRED', plan_status='PENDING', no_iu_rationale='NOT_APPLICABLE')
        (root / 'session/SESSION_LEDGER.md').write_text(
            REGISTER + '\nIU Planning requested by user. IU Plan — Review or Change required before material edits.\n'
            + MATERIAL_EDIT
        )
        assert_rejected(run_validator(root), IU_GATE_REJECTION)


def test_continue_without_ius_requires_recorded_no_iu_rationale_before_material_edit() -> None:
    with clean_session_fixture('hirmos-l833a-') as root:
        write_active_state(root, SESSION_ID, timestamp=TIMESTAMP, stage='implementation', continuation_pass=1)
        write_scope(root, decision='NOT_REQUIRED', plan_status='NOT_APPLICABLE', no_iu_rationale='PENDING')
        (root / 'session/SESSION_LEDGER.md').write_text(REGISTER + MATERIAL_EDIT)
        assert_rejected(
            run_validator(root),
            'PROD-L8.33A material edit without recorded no-IU rationale in session',
        )


def test_continue_with_ius_accepted_and_authorized_passes() -> None:
    with clean_session_fixture('hirmos-l833a-') as root:
        write_authorized_iu_entry(root)
        result = run_validator(root)
        assert result.returncode == 0, result.stdout


def test_continue_with_accepted_iu_plan_but_missing_execution_authorization_fails() -> None:
    with clean_session_fixture('hirmos-l833a-') as root:
        write_unauthorized_iu_edit(root)
        assert_rejected(run_validator(root), IU_GATE_REJECTION)


def test_integration_missing_status_capsule_fails() -> None:
    with clean_session_fixture('hirmos-l833a-') as root:
        replace_text(
            root / 'integrations/agent-tools/templates/cursor.mdc',
            '## hirmos status command gate',
            '## hirmos current-state report',
        )
        assert_rejected(
            run_validator(root),
            'PROD-L8.33A integration cursor template missing command capsule phrase: ## hirmos status command gate',
        )


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'PROD-L8.33A focused fixtures'))
