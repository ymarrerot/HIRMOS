#!/usr/bin/env python3
"""I5-R6: pre-acceptance IU timing and concrete phase controls.

Synthetic controls exercise the installed validator; live exact replay is a
separate maintainer evidence obligation. No product or user approval inferred.
"""
from _fixture_support import clean_session_fixture, run_validator, run_cases, write_empty_unresolved_review_fixture
from test_validator_regressions import (
    mutate_l831_initial_iu_baseline, read_state, write_state, write_delivery_artifacts,
    write_shipped_delivery_artifacts,
)

SCOPE = 'session/SESSION_SCOPE.md'
LEDGER = 'session/SESSION_LEDGER.md'
PHASE = 'system/delivery/fixture-delivery/phases/PHASE-01.md'
COUNT_DIAG = 'PROD-L8.31 planned IU count mismatch'


def assert_result(root, expected=None):
    result = run_validator(root)
    assert result.returncode == (1 if expected else 0), result.stdout
    if expected:
        assert expected in result.stdout, result.stdout


def add_passes(root, count=2):
    state = read_state(root)
    state['continuation_pass'] = count
    write_state(root, state)
    p = root / LEDGER
    rows = [
        '| 1 | hirmos continue | BLOCKED | NO_SCOPE_CHANGE | Pending owner decision | NEEDS_USER_DECISION |',
        '| 2 | hirmos continue | SCOPE_AMENDMENT | AUTHORITY_DELTA_APPENDED | Owner decision, proposed scope | Baseline proposed |',
    ]
    p.write_text(p.read_text() + '\n## Continuation Pass Register\n\n'
                 '| Pass | Command | Pass type | Scope effect | Evidence pointer | Result |\n'
                 '|---|---|---|---|---|---|\n' + '\n'.join(rows[:count]) + '\n')


def planned_case(change=None, expected=None, count=2):
    with clean_session_fixture('hirmos-r6-plan-') as root:
        mutate_l831_initial_iu_baseline(root)
        if count:
            add_passes(root, count)
            write_empty_unresolved_review_fixture(root)
        if change:
            change(root)
        assert_result(root, expected)


def replace(root, rel, old, new):
    p = root / rel
    text = p.read_text()
    assert old in text, old
    p.write_text(text.replace(old, new, 1))


def test_pass_zero_pending():
    planned_case(count=0)


def test_pass_one_pending():
    planned_case(count=1)


def test_pass_two_pending_after_decision():
    planned_case()


def test_accepted_scope_requires_files():
    def change(root):
        replace(root, SCOPE, 'Scope status: UNDER_BASELINE_REVIEW', 'Scope status: ACCEPTED')
        replace(root, SCOPE, 'Baseline acceptance authority recorded: PENDING', 'Baseline acceptance authority recorded: YES')
        replace(root, LEDGER, '| BASELINE_ACCEPTED_OR_AMENDED | PENDING |', '| BASELINE_ACCEPTED_OR_AMENDED | PASS |')
    planned_case(change, COUNT_DIAG)


def test_scope_missing_approval():
    planned_case(lambda r: replace(r, SCOPE, '- Baseline acceptance authority recorded: PENDING', ''), COUNT_DIAG)


def test_scope_conflicting_approval():
    planned_case(lambda r: replace(r, SCOPE, '- Baseline acceptance authority recorded: PENDING', '- Baseline acceptance authority recorded: PENDING\n- Baseline acceptance authority recorded: YES'), COUNT_DIAG)


def test_scope_ambiguous_status():
    planned_case(lambda r: replace(r, SCOPE, 'Scope status: UNDER_BASELINE_REVIEW', 'Scope status: UNDER_BASELINE_REVIEW / ACCEPTED'), COUNT_DIAG)


def test_missing_baseline_gate():
    planned_case(lambda r: replace(r, LEDGER, '| BASELINE_ACCEPTED_OR_AMENDED | PENDING | user continuation | proposed scope |', ''), COUNT_DIAG)


def test_ambiguous_baseline_gate():
    planned_case(lambda r: replace(r, LEDGER, '| BASELINE_ACCEPTED_OR_AMENDED | PENDING |', '| BASELINE_ACCEPTED_OR_AMENDED | PENDING / PASS |'), COUNT_DIAG)


def test_approved_gate_with_pending_scope():
    planned_case(lambda r: replace(r, LEDGER, '| BASELINE_ACCEPTED_OR_AMENDED | PENDING |', '| BASELINE_ACCEPTED_OR_AMENDED | PASS |'), COUNT_DIAG)


def test_planning_complete_requires_files():
    planned_case(lambda r: replace(r, LEDGER, '| IU_PLANNING_COMPLETE | PENDING |', '| IU_PLANNING_COMPLETE | PASS |'), COUNT_DIAG)


def test_duplicate_plan_gate():
    planned_case(lambda r: replace(r, LEDGER, '| IU_PLANNING_COMPLETE | PENDING |', '| IU_PLANNING_COMPLETE | PENDING |\n| IU_PLANNING_COMPLETE | PENDING |'), COUNT_DIAG)


def test_execution_approval_requires_files():
    planned_case(lambda r: replace(r, LEDGER, '| IU_EXECUTION_AUTHORIZED | PENDING |', '| IU_EXECUTION_AUTHORIZED | PASS |'), COUNT_DIAG)


def test_earlier_execution_pass_not_ignored():
    planned_case(lambda r: replace(r, LEDGER, '| 2 | hirmos continue | SCOPE_AMENDMENT |', '| 2 | hirmos continue | IU_EXECUTION_AUTHORIZATION |'), COUNT_DIAG)


def test_incoherent_pass_register():
    planned_case(lambda r: replace(r, LEDGER, '| 2 | hirmos continue | SCOPE_AMENDMENT |', '| 3 | hirmos continue | SCOPE_AMENDMENT |'), 'Continuation Pass Register')


def test_material_edit_started():
    planned_case(lambda r: replace(r, LEDGER, '- Status: NOT_STARTED', '- Status: STARTED'), COUNT_DIAG)


def test_premature_thin_iu():
    planned_case(lambda r: (r/'session/implementation-units/IU-01.md').write_text('# IU-01\n'), 'thin or placeholder IU files detected')


def phase_case(kind, change=None, expected=None):
    with clean_session_fixture('hirmos-r6-phase-') as root:
        write_delivery_artifacts(root, phase_type=kind)
        if change:
            change(root)
        assert_result(root, expected)


def test_brownfield_bullets():
    def change(root):
        for label in ('Preservation baseline','Affected existing surfaces','Regression-sensitive behavior','Do-not-touch boundaries'):
            replace(root, PHASE, '\n'+label+':', '\n- '+label+':')
    phase_case('BROWNFIELD', change)


def test_greenfield_bullets():
    def change(root):
        for label in ('MVP boundary','Primary user/workflow slice','Architecture dependency status','Out-of-scope expansion guard'):
            replace(root, PHASE, '\n'+label+':', '\n- **'+label+':**')
    phase_case('GREENFIELD', change)


def test_legacy_brownfield_aliases():
    def change(root):
        for old,new in [('Preservation baseline','Accepted-state preservation boundary'),('Regression-sensitive behavior','Regression-sensitive areas'),('Do-not-touch boundaries','Existing behavior that must not change')]:
            replace(root, PHASE, '\n'+old+':', '\n- '+new+':')
    phase_case('BROWNFIELD',change)


def test_brownfield_blank():
    phase_case('BROWNFIELD', lambda r: replace(r, PHASE,'Preservation baseline: defined fixture baseline.', '- Preservation baseline:'), 'missing concrete control: Preservation baseline')


def test_brownfield_placeholder():
    phase_case('BROWNFIELD',lambda r: replace(r, PHASE,'Preservation baseline: defined fixture baseline.', '- Preservation baseline: TBD'), 'missing concrete control: Preservation baseline')


def test_brownfield_conflicting_alias():
    phase_case('BROWNFIELD',lambda r: replace(r,PHASE,'Preservation baseline: defined fixture baseline.', 'Preservation baseline: defined fixture baseline.\n- Accepted-state preservation boundary: a different boundary'), 'missing concrete control: Preservation baseline')


def test_brownfield_fenced_example_not_authority():
    phase_case('BROWNFIELD',lambda r: replace(r,PHASE,'Preservation baseline: defined fixture baseline.', '```text\nPreservation baseline: defined fixture baseline.\n```'), 'missing concrete control: Preservation baseline')


def test_mixed_both_sides_required():
    phase_case('MIXED',lambda r: replace(r,PHASE,'Affected existing surfaces: defined fixture surfaces.', '- Affected existing surfaces: PENDING'), 'missing concrete control: Affected existing surfaces')


def test_phase_table_representation():
    phase_case('BROWNFIELD',lambda r: replace(r,PHASE,'Preservation baseline: defined fixture baseline.', '| Control | Evidence | Result |\n|---|---|---|\n| Preservation baseline | defined fixture baseline. | PASS |\n'), None)


def test_phase_table_missing_evidence():
    phase_case('BROWNFIELD',lambda r: replace(r,PHASE,'Preservation baseline: defined fixture baseline.', '| Control | Evidence | Result |\n|---|---|---|\n| Preservation baseline | | PASS |\n'), 'missing concrete control: Preservation baseline')



# R7a: decision-only blocked entry may record neutral future applicability,
# not an operative plan. The positive control uses a synthetic state, not an
# invented owner decision for the retained experiment.
def r7a_neutral_entry(root):
    mutate_l831_initial_iu_baseline(root)
    state=read_state(root)
    state.update(status='blocked', lifecycle_stage='blocked', session_focus='phase_session_baseline', active_phase=None, blocking_reason='Phase entry requires a user decision')
    write_state(root,state)
    replace(root,SCOPE,'Scope status: UNDER_BASELINE_REVIEW','Scope status: BLOCKED')
    replace(root,SCOPE,'Baseline acceptance authority recorded: PENDING','Baseline acceptance authority recorded: NO')
    replace(root,SCOPE,'## IU Planning\n- Implementation units required: YES\n- Planned IU count: 4','## Implementation Boundary and IU Planning Pointers\n- Implementation units required: TO_BE_DETERMINED_AFTER_SCOPE_ACCEPTANCE')
    p=root/SCOPE;p.write_text(p.read_text()+'\n## Active Durable Phase Adoption\n- Adoption status: BLOCKED\n\n## Phase Entry Gate Evidence\n- Phase Entry Gate status: BLOCKED\n')
    replace(root,LEDGER,'| BASELINE_ACCEPTED_OR_AMENDED | PENDING |','| BASELINE_ACCEPTED_OR_AMENDED | BLOCKED |')
    replace(root,LEDGER,'| PRE_MATERIAL_EDIT_GATE | PENDING |','| PRE_MATERIAL_EDIT_GATE | BLOCKED |')
    replace(root,LEDGER,'| IU_PLANNING_COMPLETE | PENDING |','| IU_PLANNING_REQUIRED | PENDING |\n| IU_PLANNING_COMPLETE | PENDING |')
    replace(root,LEDGER,'| IU_EXECUTION_AUTHORIZED | PENDING |','| IU_EXECUTION_AUTHORIZED | BLOCKED |')

def r7a_entry_case(change=None, expected=None):
    with clean_session_fixture('hirmos-r7a-entry-') as root:
        r7a_neutral_entry(root)
        if change:change(root)
        assert_result(root,expected)

def test_r7a_neutral_entry():r7a_entry_case()
def test_r7a_neutral_entry_concrete_count():r7a_entry_case(lambda r: replace(r,SCOPE,'TO_BE_DETERMINED_AFTER_SCOPE_ACCEPTANCE','YES\n- Planned IU count: 2'),'operative IU planning or materialization before phase adoption')
def test_r7a_neutral_entry_approved_plan():r7a_entry_case(lambda r: replace(r,LEDGER,'| IU_PLANNING_COMPLETE | PENDING |','| IU_PLANNING_COMPLETE | PASS |'),'IU mode/planning without concrete planned IU count')
def test_r7a_neutral_entry_duplicate_marker():r7a_entry_case(lambda r: replace(r,SCOPE,'TO_BE_DETERMINED_AFTER_SCOPE_ACCEPTANCE','TO_BE_DETERMINED_AFTER_SCOPE_ACCEPTANCE\n- Implementation units required: YES'),'operative IU planning or materialization before phase adoption')
def test_r7a_neutral_entry_thin_iu():r7a_entry_case(lambda r: (r/'session/implementation-units/IU-01.md').write_text('# IU-01\n'),'operative IU planning or materialization before phase adoption')
def test_r7a_neutral_entry_malformed_gate():r7a_entry_case(lambda r: replace(r,LEDGER,'| IU_PLANNING_REQUIRED | PENDING |','| IU_PLANNING_REQUIRED |'),'IU mode/planning without concrete planned IU count')

# 2.5-R: bounded phase/session focus does not imply a phase file.
# The direct route needs explicit coherent accepted parent and roadmap.
def direct_delivery_fixture(root):
    write_shipped_delivery_artifacts(root, phase=False, delivery_plan_current_phase_none=True)
    state = read_state(root)
    state['session_focus'] = 'phase_session_baseline'
    write_state(root, state)
    parent = root / 'system/delivery/fixture-delivery/DELIVERY_SCOPE.md'
    parent.write_text(parent.read_text().replace('# DELIVERY_SCOPE.md\n', '# DELIVERY_SCOPE.md\nAuthority status: BASELINED\n', 1))
    plan = root / 'system/delivery/DELIVERY_PLAN.md'
    plan.write_text(plan.read_text() + '\n## Delivery Shape Source\n- Delivery shape: MULTI_SESSION_DELIVERY\n')


def direct_case(change=None, expected=None):
    with clean_session_fixture('hirmos-r-direct-') as root:
        direct_delivery_fixture(root)
        if change:
            change(root)
        assert_result(root, expected)


def test_direct_delivery_focus_no_phase():
    direct_case()


def test_direct_delivery_missing_adoption():
    direct_case(lambda r: replace(r, SCOPE, 'Adoption status: NOT_APPLICABLE', 'Adoption status: BLOCKED'),
                'missing adopted durable phase evidence')


def test_direct_delivery_phase_backed_shape():
    direct_case(lambda r: replace(r, SCOPE, 'Shape: MULTI_SESSION_DELIVERY\n', 'Shape: MULTI_SESSION_DELIVERY_WITH_PHASE_FILES\n'),
                'missing adopted durable phase evidence')


def test_direct_delivery_missing_shape():
    direct_case(lambda r: replace(r, SCOPE, 'Shape: MULTI_SESSION_DELIVERY\n', 'Shape:\n'),
                'missing adopted durable phase evidence')


def test_direct_delivery_uncertain_shape():
    direct_case(lambda r: replace(r, SCOPE, 'Shape: MULTI_SESSION_DELIVERY\n', 'Shape: UNCERTAIN\n'),
                'UNCERTAIN cannot reach implementation_readiness')


def test_direct_delivery_invalid_phase_field():
    direct_case(lambda r: replace(r, SCOPE, 'Active phase: NOT_APPLICABLE', 'Active phase: unknown-phase'),
                'missing adopted durable phase evidence')


def test_direct_delivery_machine_phase():
    def change(root):
        state = read_state(root)
        state['active_phase'] = '_hirmos/system/delivery/fixture-delivery/phases/PHASE-01.md'
        write_state(root, state)
    direct_case(change, 'missing adopted durable phase evidence')


def test_direct_delivery_unaccepted_parent():
    direct_case(lambda r: replace(r, 'system/delivery/fixture-delivery/DELIVERY_SCOPE.md', 'Authority status: BASELINED', 'Authority status: DRAFT'),
                'parent delivery scope is preliminary or otherwise unaccepted')


def test_direct_delivery_conflicting_roadmap():
    direct_case(lambda r: replace(r, 'system/delivery/DELIVERY_PLAN.md', 'Delivery shape: MULTI_SESSION_DELIVERY\n', 'Delivery shape: MULTI_SESSION_DELIVERY_WITH_PHASE_FILES\n'),
                'direct delivery session requires coherent accepted parent and explicit no-phase delivery shape')


def test_direct_delivery_ambiguous_roadmap():
    direct_case(lambda r: replace(r, 'system/delivery/DELIVERY_PLAN.md', 'Delivery shape: MULTI_SESSION_DELIVERY\n', 'Delivery shape: MULTI_SESSION_DELIVERY | MULTI_SESSION_DELIVERY_WITH_PHASE_FILES\n'),
                'direct delivery session requires coherent accepted parent and explicit no-phase delivery shape')


def test_direct_delivery_missing_plan():
    direct_case(lambda r: (r/'system/delivery/DELIVERY_PLAN.md').unlink(), 'missing durable plan')


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'HIRMOS I5-R6 phase and planned-IU boundary controls'))
