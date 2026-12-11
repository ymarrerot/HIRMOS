#!/usr/bin/env python3
"""I3d reconciliation: synthetic controls of existing owners; not user approvals."""
from pathlib import Path
from tempfile import TemporaryDirectory
from _fixture_support import run_cases
from governance_records import (_delivery_unresolved_records, _delivery_unresolved_problems,
                                _current_prospective_iu)
from test_unresolved_active_boundary import records, check, mutation, replace
from test_unresolved_obligation_coverage import verified_revalidation, mutate, cov, compact, pending


def test_partial_cannot_satisfy_due_result():
    mutate(verified_revalidation(),0,'PASS — Disposition History Seq 2','PARTIAL — Disposition History Seq 2','partial revalidation requires reconciliation')

def test_not_applicable_alone_cannot_satisfy_due_live_result():
    mutate(verified_revalidation(),0,'PASS — Disposition History Seq 2','NOT_APPLICABLE — Disposition History Seq 2','not-applicable revalidation requires reconciliation')

def test_contradictory_partial_annotation():
    mutate(verified_revalidation(),0,'PASS — Disposition History Seq 2','PASS — PARTIAL — Disposition History Seq 2','due revalidation lacks recorded result')

def test_later_complete_revalidation():
    r=verified_revalidation(); r[0]=r[0].replace('PASS — Disposition History Seq 2','PARTIAL — Disposition History Seq 2')
    row=next(x for x in r[0].splitlines() if x.startswith('| 2 | UI-01 | REVALIDATED |'))
    r[0]=r[0].replace(row,row+'\n'+row.replace('| 2 |','| 3 |',1).replace('rechecked the reversible option','completed the previously partial check'))
    row=next(x for x in r[0].splitlines() if x.startswith('| 1 | pre-edit admission |'))
    r[0]=r[0].replace(row,row+'\n'+row.replace('| 1 |','| 2 |',1).replace('PARTIAL — Disposition History Seq 2','PASS — Disposition History Seq 3'))
    cov(r)

def test_truthful_partial_hold():
    r=verified_revalidation();r[0]=r[0].replace('PASS — Disposition History Seq 2','PARTIAL — Disposition History Seq 2');r[3]['status']='blocked';check(r)

def test_all_current_counts():
    for classification,column in [('NON_GATING',1),('TECHNICAL_REVIEW',2),('GATED',0)]:
        r=records(item_class=classification,status='CARRIED' if classification=='NON_GATING' else 'OPEN',affected='implementation completion')
        for form in (r,compact(r)):
            check(form)
            row=next(x for x in form[1].splitlines() if '| NOT_BLOCKED |' in x)
            cells=row.split('|');idx=cells.index(' NOT_BLOCKED ')+1+column;assert cells[idx].strip()=='1';cells[idx]=' 0 '
            mutation(list(form),1,row,'|'.join(cells),'ledger direct review '+('gated','non-gating','technical-review')[column]+' count contradicts')

def test_older_count_does_not_override_current():
    r=records(item_class='NON_GATING',status='CARRIED',affected='implementation completion'); row=next(x for x in r[1].splitlines() if '| NOT_BLOCKED |' in x);old=row.replace('Pass 2','Pass 1').replace('| 0 | 1 | 0 |','| 0 | 0 | 0 |');r[1]=r[1].replace(row,old+'\n'+row);check(r)

AUTH='''## Pre-Material-Edit Ledger Row — Pass 3

- Continue pass: 3
- Authorization decision: IMPLEMENTATION_AUTHORIZED
- Source authority: accepted SESSION_SCOPE.md, sealed implementation-units/IU-01.md, Pass 2 execution decision and Pass 3 operator recovery decision.
- Authorized execution surface: one isolated IU-01 return candidate. No live product edit authorization.
'''
def test_current_owned_pass_authority():
    assert _current_prospective_iu(AUTH,3)=='IU-01'
    assert _current_prospective_iu(AUTH.replace('accepted SESSION_SCOPE.md, sealed implementation-units/IU-01.md, Pass 2 execution decision and Pass 3 operator recovery decision.','_hirmos/session/implementation-units/IU-01.md'),3)=='IU-01'

def test_wrong_or_conflicting_IU_authority():
    for bad in (AUTH.replace('Continue pass: 3','Continue pass: 2'),AUTH.replace('Pass 3\n','Pass 2\n',1),AUTH.replace('one isolated IU-01','one isolated IU-02'),AUTH.replace('sealed implementation','unsealed implementation'),AUTH+'\n'+AUTH,AUTH.replace('IMPLEMENTATION_AUTHORIZED','BLOCKED')):
        assert _current_prospective_iu(bad,3) is None,bad

PARENT='_hirmos/system/delivery/fixture/DELIVERY_SCOPE.md';REG=PARENT.replace('DELIVERY_SCOPE.md','unresolved-items.md');PHASE=PARENT.replace('DELIVERY_SCOPE.md','phases/PHASE-01.md')
FEED='''# Delivery Unresolved Items

## Current Checkpoint Feed
### Gated delivery items
- ID: DL-01
- Question / decision needed: Retain the public contract?
- Recommendation: Retain it.
- Why this matters: Changes need authority.
- Options / answer format: Retain, change or stop.
- Downstream impact if unresolved: Blocks affected phase acceptance.
- Status: OPEN
### Non-gating delivery assumptions
- ID: DL-02
- Assumption: Use the reversible option.
- Why non-gating: Within authority.
- Risk: Revision may be necessary.
- Revalidation point: Before affected completion.
- Status: CARRIED
### Technical-review delivery items
- ID: DL-03
- Decision / assumption: Review the contract.
- Why it matters: Affects validation.
- Inspectable artifact/path: DELIVERY_SCOPE.md
- Challenge/change path: Request change before acceptance.
- Status: REVIEWABLE

## Delivery Baseline Disposition
| Item ID | Classification | Decision / disposition | Reflected in delivery authority? | Evidence / pointer |
|---|---|---|---|---|
| DL-01 | gated | Await user decision | NO | actual stipulated discovery |
| DL-02 | non-gating | CARRIED — reversible option | YES | scope decision |
| DL-03 | technical-review | REVIEWABLE — inspect | YES | scope decision |

## Phase / Session Inheritance
| Item ID | Affects phase/session | Required inheritance action | Session unresolved item needed? | Status |
|---|---|---|---|---|
| DL-01 | PHASE-01 | Surface and resolve | YES | PENDING |
| DL-02 | PHASE-02 | Revalidate | YES | PENDING |
| DL-03 | PHASE-02 | Inspect | YES | PENDING |
'''
def read(text,want=None):
    errors=_delivery_unresolved_records(text)[3]
    if want:assert any(want in e for e in errors),errors
    else:assert not errors,errors

def test_delivery_mixed_complete_feed():read(FEED)
def test_delivery_missing_material_assumption():
    start=FEED.index('- ID: DL-02');end=FEED.index('### Technical-review');read(FEED[:start]+'None.\n'+FEED[end:],'omits pending NON_GATING')
def test_delivery_missing_technical_review():read(FEED.replace('- Challenge/change path: Request change before acceptance.','- Challenge/change path: TBD'),'lacks Challenge/change path')
def test_delivery_gate_missing_options():read(FEED.replace('- Options / answer format: Retain, change or stop.','- Options / answer format:'),'lacks Options / answer format')
def test_delivery_missing_independent_owner():read(FEED.replace('| DL-01 | gated | Await user decision | NO | actual stipulated discovery |\n',''),'lacks matching independent disposition')
def test_delivery_duplicate_disposition():
    row='| DL-01 | gated | Await user decision | NO | actual stipulated discovery |';read(FEED.replace(row,row+'\n'+row),'duplicate disposition')
def test_delivery_duplicate_feed():read(FEED.replace('- ID: DL-03','- ID: DL-02'),'duplicate Current Checkpoint Feed identity')

def parent_errors(*,text=FEED,local=True,parent=True,scope_status=None,stage='implementation_readiness',focus='phase_session',bind=None,change=None):
    # A phase/session adoption fixture requires an already accepted parent.
    scope_status = scope_status or ('READY_FOR_BASELINE_REVIEW' if focus=='delivery_baseline' else 'BASELINED')
    with TemporaryDirectory() as d:
        root=Path(d);p=root/PARENT;p.parent.mkdir(parents=True);p.write_text('# Delivery Scope\nAuthority status: '+scope_status+'\n');
        if parent:(root/REG).write_text(text)
        r=records(stage='implementation_readiness',accepted=False,boundary='baseline review',affected='baseline acceptance',blocked=True,number=0,item=local)
        if local:r[0]=r[0].replace('fixture scope',REG+' DL-01')
        if change:r[0]=change(r[0])
        s={'status':'active','session_focus':focus,'lifecycle_stage':stage,'active_delivery_scope':PARENT,'active_delivery_id':'fixture','session_id':'2026-12-04-test'}
        if focus!='delivery_baseline':s['active_phase']=PHASE
        return _delivery_unresolved_problems(root,s,r[2],r[1],r[0],bound_inputs=bind)

def expect(want=None,**kw):
    err=parent_errors(**kw)
    if want:assert any(want in x for x in err),err
    else:assert not err,err

def test_delivery_ready_requires_actual_register():expect('required parent delivery unresolved register missing',parent=False,focus='delivery_baseline')
def test_truthful_delivery_preparation_not_ready():expect(parent=False,focus='delivery_baseline',scope_status='DRAFT',stage='design')
def test_pending_delivery_baseline_legal():expect(focus='delivery_baseline')
def test_accepted_delivery_cannot_retain_gate():expect('accepted delivery baseline retains',focus='delivery_baseline',scope_status='BASELINED')
def test_inheritance_only_applicable_phase():expect()
def test_required_local_item_missing():expect('required inheritance lacks one local',local=False)
def test_parent_source_wrong_path():expect('references a different delivery',change=lambda x:x.replace(REG,REG.replace('/fixture/','/other/')))
def test_parent_source_wrong_item():expect('missing, unknown or ambiguous parent item',change=lambda x:x.replace(' DL-01',' DL-99'))
def test_parent_scope_and_register_bound():expect(bind={PARENT,REG})
def test_parent_register_unbound():expect('missing bound parent delivery unresolved register',bind={PARENT})
def test_parent_scope_unbound():expect('missing bound parent delivery scope',bind={REG})
def test_explicit_no_local_required():expect(local=False,text=FEED.replace('Surface and resolve | YES | PENDING','Keep at parent until a later phase | NO | PENDING'))
def test_pending_parent_not_erased_by_local_resolution():
    def resolved(x):return x.replace('| GATED | user |','| RESOLVED | user |').replace('| OPEN | Await answer','| RESOLVED | Await answer').replace('- Classification: GATED','- Classification: RESOLVED').replace('- Current status: OPEN','- Current status: RESOLVED').replace('| OPENED | fixture owner','| RESOLVED | fixture owner')
    expect('lacks explicit valid disposition',change=resolved)

def test_actual_local_resolution_and_parent_reconciled():
    def resolved(x):return x.replace('| GATED | user |','| RESOLVED | user |').replace('| OPEN | Await answer','| RESOLVED | Await answer').replace('- Classification: GATED','- Classification: RESOLVED').replace('- Current status: OPEN','- Current status: RESOLVED').replace('| OPENED | fixture owner','| RESOLVED | fixture owner')
    expect(text=FEED.replace('Surface and resolve | YES | PENDING','Surface and resolve | YES | RECONCILED'),change=resolved)

if __name__=='__main__':raise SystemExit(run_cases(globals(),'I3d reconciliation controls'))
