#!/usr/bin/env python3
"""I5 residual controls: synthetic, product-neutral delivery claims and planning.

These verify record structure/interpretation only, not source coverage semantics,
authentic approval, or actual user-facing checkpoint rendering.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from _fixture_support import run_cases, run_validator
from test_l832q_delivery_concordance import make_copy, write_delivery
from governance_records import (_delivery_completion_signals, _delivery_roadmap_problems,
                                _delivery_has_proposed_requirement_rows)
from derive_pointer_indexes import derive
from test_unresolved_i3d_reconciliation import parent_errors

BASE = 'system/delivery/'
PLAN = BASE+'DELIVERY_PLAN.md'
S1 = BASE+'alpha/DELIVERY_SCOPE.md'
S2 = BASE+'beta/DELIVERY_SCOPE.md'
D1 = '''# Delivery Scope

Authority status: READY_FOR_BASELINE_REVIEW
Delivery ID: alpha

## Scoped Requirements
### Functional requirements
| ID | Requirement | Priority | Covered by phase(s) |
|---|---|---|---|
| FR-01 | Inspect report | MUST | PHASE-01 |

## Design and Engineering Decisions
| ID | Decision | Rationale | Status |
|---|---|---|---|
| DEC-01 | Local output | Reversible | PROPOSED |

## Phase Plan / Phase Coverage Plan
| Phase ID | Objective | Lifecycle status |
|---|---|---|
| PHASE-01 | First proof | NOT_STARTED |
| PHASE-02 | Independent comparison | NOT_STARTED |

## Delivery Close Verification
Close result: NOT_READY
'''
D2 = '''# Delivery Scope

Authority status: DRAFT
Delivery ID: beta

## Intended outcome
Read the approved report and provide a comparison view. The report contract is a dependency. Exclude live data pending owner approval; future evidence is a synthetic replay and separately authorized comparison.
'''
ROADMAP = '''# Delivery Plan

## Delivery Index
| Delivery ID | Name | Status | Scope file |
|---|---|---|---|
| alpha | Inspect report | READY_FOR_BASELINE_REVIEW | _hirmos/system/delivery/alpha/DELIVERY_SCOPE.md |
| beta | Compare report | planned | _hirmos/system/delivery/beta/DELIVERY_SCOPE.md |

## Delivery Navigation
- Candidate delivery: alpha
- Last accepted delivery: none
- Next recommended delivery: alpha

## Delivery Coverage Matrix
| Request source / scope | Delivery ID(s) | Planning disposition | Evidence / rationale and reconsideration boundary |
|---|---|---|---|
| source R1 | alpha | ALLOCATED | Source R1 describes report output. |
| source R2 | beta | ALLOCATED | Source R2 describes comparison; after alpha. |
| source C1 | alpha, beta | SHARED | Shared read-only constraint. |
| source R3 | none | CONDITIONAL | Owner must decide future external access before field comparison. |
| source R4 | none | EXCLUDED | Explicit request excludes live writes. |
'''


def put(root, rel, text):
    p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text);return p


def scaffold(root, plan=ROADMAP, s1=D1, s2=D2):
    put(root,PLAN,plan);put(root,S1,s1)
    if s2 is not None: put(root,S2,s2)


def full_case(plan=ROADMAP,s1=D1,s2=D2,want=None,change=None):
    root=make_copy()
    try:
        scaffold(root,plan,s1,s2)
        if change:change(root)
        r=run_validator(root)
        if want:assert r.returncode==1 and want in r.stdout, r.stdout
        else:assert r.returncode==0,r.stdout
    finally:shutil.rmtree(root.parent,ignore_errors=True)


def test_valid_two_delivery_preliminary_roadmap():full_case()

def test_planned_scope_is_not_a_dangling_pointer():full_case(s2=None,want='delivery beta: index lacks actual canonical scope')

def test_planned_scope_is_not_accepted_authority():full_case(s2=D2.replace('DRAFT','BASELINED'),want='planned index requires preliminary, unaccepted scope')

def test_planned_scope_does_not_instantiate_phase():full_case(change=lambda r:put(r,BASE+'beta/phases/PHASE-01.md','# Future phase\nLifecycle status: NOT_STARTED\n'),want='preliminary planned scope has materialized phase authority')

def test_coverage_target_must_exist():full_case(plan=ROADMAP.replace('| source R2 | beta |','| source R2 | gamma |'),want='unknown delivery identity')

def test_coverage_allocation_cannot_be_blank():full_case(plan=ROADMAP.replace('| source R2 | beta |','| source R2 | none |'),want='allocated scope lacks delivery identity')

def test_unallocated_planned_delivery_is_not_covered():full_case(plan=ROADMAP.replace('| source R2 | beta | ALLOCATED | Source R2 describes comparison; after alpha. |\n','').replace('alpha, beta','alpha'),want='planned/candidate scope lacks request allocation')

def test_duplicate_delivery_identity_rejects():
    row='| beta | Compare report | planned | _hirmos/system/delivery/beta/DELIVERY_SCOPE.md |'
    full_case(plan=ROADMAP.replace(row,row+'\n'+row),want='duplicate delivery index identity beta')

def test_duplicate_source_group_rejects():
    row='| source R2 | beta | ALLOCATED | Source R2 describes comparison; after alpha. |'
    full_case(plan=ROADMAP.replace(row,row+'\n'+row),want='duplicate project delivery coverage source')

def test_explicit_unresolved_and_deferred_no_fabricated_delivery():
    full_case(plan=ROADMAP+'| source R5 | none | UNRESOLVED | Unknown outcome; obtain owner decision at next baseline. |\n| source R6 | none | DEFERRED | Reconsider with owner after alpha acceptance. |\n')

def test_phase_admission_cannot_use_preliminary_parent():
    for status in ('DRAFT','PROPOSED','READY_FOR_BASELINE_REVIEW'):
        assert any('preliminary or otherwise unaccepted' in p for p in parent_errors(scope_status=status))
        assert any('preliminary or otherwise unaccepted' in p for p in parent_errors(scope_status=status,bind={'_hirmos/system/delivery/fixture/DELIVERY_SCOPE.md','_hirmos/system/delivery/fixture/unresolved-items.md'}))

def test_navigation_not_completion_and_decision_table_legal():
    with TemporaryDirectory() as t:
        root=Path(t);scaffold(root);rows=derive(root)['delivery']['delivery_concordance'];assert len(rows)==2
        for row in rows:
            assert not row['derived_completion_signals'] and not row['conflicts'],row
        assert rows[1]['authority_status']=='DRAFT' and rows[1]['roadmap_entry_status']=='planned'
        assert rows[1]['phases']==[]
    assert _delivery_completion_signals(D1,ROADMAP,'alpha')==([],[])
    assert not _delivery_has_proposed_requirement_rows(D1)

def test_fenced_completion_examples_not_records():
    text=D1+'\n```markdown\n## Delivery Close Verification\nClose result: ACCEPTED\n```\n'
    assert _delivery_completion_signals(text,ROADMAP,'alpha')==([],[])

def test_partial_nonterminal_not_complete():
    assert _delivery_completion_signals(D1.replace('NOT_READY\n','PARTIAL\n'),ROADMAP,'alpha')==([],[])
    assert _delivery_completion_signals(D1.replace('NOT_READY\n','CLOSED_PARTIAL\n'),ROADMAP,'alpha')[0]

def test_conflicting_close_claim_not_derived_success():
    signals,problems=_delivery_completion_signals(D1,ROADMAP.replace('READY_FOR_BASELINE_REVIEW','completed'),'alpha')
    assert not signals and problems

def test_one_materialized_accepted_phase_not_delivery_completion():
    with TemporaryDirectory() as t:
        root=Path(t);scaffold(root,s1=D1.replace('READY_FOR_BASELINE_REVIEW','BASELINED'))
        put(root,BASE+'alpha/phases/PHASE-01.md','# Phase\nLifecycle status: ACCEPTED\n')
        row=derive(root)['delivery']['delivery_concordance'][0]
        assert row['accepted_like_phase_count']==1 and not row['derived_completion_signals'],row

def test_proposed_legacy_requirement_still_detected():
    assert _delivery_has_proposed_requirement_rows('| ID | Requirement | Status |\n|---|---|---|\n| FR-01 | Real requirement | PROPOSED |\n')
    assert not _delivery_has_proposed_requirement_rows('| ID | Requirement | Status |\n|---|---|---|\n| FR-01 | Contains PROPOSED example | ACCEPTED |\n')

def test_readme_not_required_before_delivery_close():
    root=make_copy()
    try:
        scaffold(root);put(root.parent,'README.md','Bootstrapped with create-next-app.\n')
        r=run_validator(root);assert r.returncode==0,r.stdout
    finally:shutil.rmtree(root.parent,ignore_errors=True)

def test_completed_predecessor_not_completed_successor():
    root=make_copy()
    try:
        write_delivery(root)
        old=(root/PLAN).read_text();line='| beta | Follow-up | planned | _hirmos/system/delivery/beta/DELIVERY_SCOPE.md |'
        old=old.replace('## Delivery Status Pointer Index',line+'\n\n## Delivery Status Pointer Index')
        # Insert into the actual index rather than after the table's blank line.
        old=old.replace('\n\n'+line,'\n'+line)
        put(root,PLAN,old);put(root,S2,D2)
        r=run_validator(root);assert r.returncode==0,r.stdout
        byid={row['delivery_id']:row for row in derive(root)['delivery']['delivery_concordance']}
        assert byid['menugen-mvp']['derived_completion_signals'] and not byid['beta']['derived_completion_signals'],byid
    finally:shutil.rmtree(root.parent,ignore_errors=True)


# R7b: direct tests of the shared existing phase projection reader. Full
# validator replays and paired actual candidates exercise its integration.
from governance_records import _phase_status_pointer_problems
import json

PHASE_PATH='_hirmos/system/delivery/alpha/phases/PHASE-01.md'
PHASE_BETA='_hirmos/system/delivery/beta/phases/PHASE-01.md'
PHASE_HEADER='## Delivery Status Pointer Index\n\n| Phase | Final status | Owning phase file | Accepted evidence |\n|---|---|---|---|\n'
PHASE_ROW=f'| PHASE-01 | ACCEPTED | {PHASE_PATH} | existing evidence |\n'


def phase_projection(plan=PHASE_HEADER+PHASE_ROW, *, state=None, second=False, scope=None, want=None):
    with TemporaryDirectory() as t:
        root=Path(t)
        put(root,PHASE_PATH.removeprefix('_hirmos/'),'# Phase\nLifecycle status: ACCEPTED\n')
        if second:put(root,PHASE_BETA.removeprefix('_hirmos/'),'# Phase\nLifecycle status: ACCEPTED\n')
        if scope:put(root,S1,scope)
        errors=_phase_status_pointer_problems(root,plan,json.dumps(state or {'status':'idle'}))
        if want:assert any(want in e for e in errors),errors
        else:assert not errors,errors


def test_r7b_phase_projection():phase_projection()
def test_r7b_phase_projection_wrong_status():phase_projection(PHASE_HEADER+PHASE_ROW.replace('| ACCEPTED |','| PARTIAL |'),want='observed')
def test_r7b_phase_projection_duplicate():phase_projection(PHASE_HEADER+PHASE_ROW+PHASE_ROW,want='duplicate phase status pointer')
def test_r7b_phase_projection_missing():phase_projection(PHASE_HEADER,want='missing close/status row')
def test_r7b_phase_projection_wrong_path():phase_projection(PHASE_HEADER+PHASE_ROW.replace(PHASE_PATH,PHASE_BETA),want='wrong owning phase file')
def test_r7b_phase_projection_wrong_id():phase_projection(PHASE_HEADER+PHASE_ROW.replace('| PHASE-01 |','| PHASE-02 |'),want='wrong owning phase file')
def test_r7b_phase_projection_same_number_distinct_delivery():phase_projection(second=True,want=PHASE_BETA)
def test_r7b_phase_projection_same_number_both_present():phase_projection(PHASE_HEADER+PHASE_ROW+PHASE_ROW.replace(PHASE_PATH,PHASE_BETA),second=True)
def test_r7b_phase_projection_prose_not_record():phase_projection('## Narrative\nPHASE-01 ACCEPTED\n',want='missing close/status row')
def test_r7b_phase_projection_fenced_example():phase_projection('```markdown\n'+PHASE_HEADER+PHASE_ROW+'```\n',want='missing close/status row')
def test_r7b_phase_projection_prearchive():phase_projection('## Delivery Status Pointer Index\n',state={'status':'active','lifecycle_stage':'close_ready','active_phase':PHASE_PATH,'recommended_next_command':'hirmos close'})
def test_r7b_phase_projection_prearchive_wrong_phase():phase_projection('## Delivery Status Pointer Index\n',state={'status':'active','lifecycle_stage':'close_ready','active_phase':PHASE_BETA,'recommended_next_command':'hirmos close'},want='missing close/status row')
def test_r7b_phase_projection_terminal_idle():phase_projection('## Delivery Status Pointer Index\n',state={'status':'idle','lifecycle_stage':'idle','active_phase':PHASE_PATH,'recommended_next_command':'hirmos start'},want='missing close/status row')
def test_r7b_phase_projection_parent_scope_stale():phase_projection(scope='## 8. Phase Plan / Phase Coverage Plan\n| Phase ID | Lifecycle status | Future file path |\n|---|---|---|\n| PHASE-01 | ACTIVE | '+PHASE_PATH+' |\n',want='parent Phase Plan pointer')
def test_r7b_phase_projection_parent_scope_current():phase_projection(scope='## 8. Phase Plan / Phase Coverage Plan\n| Phase ID | Lifecycle status | Future file path |\n|---|---|---|\n| PHASE-01 | ACCEPTED | '+PHASE_PATH+' |\n')


if __name__=='__main__':raise SystemExit(run_cases(globals(),'I5 delivery roadmap and completion controls'))
