#!/usr/bin/env python3
"""I3D-08: actual delivery close owner/disposition and durable transfer controls.

All decisions/evidence in these fixtures are stipulated synthetic records. No
actual delivery acceptance, user approval or subsequent maintenance is asserted.
"""
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
import json, shutil
from _fixture_support import run_cases, run_validator
from governance_records import _delivery_close_problems, _delivery_close_posture
from test_l832q_delivery_concordance import make_copy, write_delivery
from test_unresolved_i3d_reconciliation import FEED

DELIVERY='menugen-mvp'
SCOPE=f'system/delivery/{DELIVERY}/DELIVERY_SCOPE.md'
PARENT='_hirmos/'+SCOPE.replace('DELIVERY_SCOPE.md','unresolved-items.md')
SID='2026-12-04-delivery-fixture'
CFID='CF-20261204-001'
APPROVAL='Stipulated user decision at close: defer DL-02 external verification.'
DISPOSITION='## Delivery Baseline Disposition'
INHERITANCE='## Phase / Session Inheritance'
STATIC='\n## PROD-L8.26 Live-Only Close Reconciliation\n\nClose must classify each item as `RECONCILED`, `CARRY_FORWARD`, `BLOCKING` or `SUPERSEDED`.\n'


def resolved_feed():
    return (FEED.replace('Status: OPEN','Status: ANSWERED').replace('Status: CARRIED','Status: REVALIDATED').replace('Status: REVIEWABLE','Status: ACCEPTED')
        .replace('Await user decision | NO | actual stipulated discovery','RECONCILED | YES | stipulated user decision at baseline')
        .replace('CARRIED — reversible option | YES | scope decision','REVALIDATED | YES | stipulated final phase evidence')
        .replace('REVIEWABLE — inspect | YES | scope decision','ACCEPTED | YES | stipulated independent inspection')
        .replace('| YES | PENDING |','| YES | RECONCILED |'))


def deferred_feed():
    return (resolved_feed().replace('Status: REVALIDATED','Status: CARRIED')
            .replace('REVALIDATED | YES | stipulated final phase evidence',f'CARRY_FORWARD | YES | {CFID}; stipulated close decision')
            .replace('DL-02 | PHASE-02 | Revalidate | YES | RECONCILED','DL-02 | PHASE-02 | Revalidate | YES | CARRY_FORWARD'))


def put_scope(root,result='ACCEPTED'):
    p=root/SCOPE;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('# Delivery Scope\n\nAuthority status: BASELINED\n\n## Delivery Close Verification\n\nClose result: '+result+'\n');return p


def install_cf(root,*,archived=True,resolved=False,approval=APPROVAL,candidate=None,source_ref=None,ledger_disposition='APPROVED_CARRY_FORWARD',ledger_pointer=None):
    session=root/'system/history/sessions'/SID if archived else root/'session';session.mkdir(parents=True,exist_ok=True)
    session.joinpath('SESSION_STATE.json').write_text(json.dumps({'session_id':SID,'status':'closed' if archived else 'active','lifecycle_stage':'closed' if archived else 'close_ready'}))
    h='''# Session Ledger

## Close-Time Carry-Forward Candidate Review
| Candidate | Safe to resolve now? | User/action required? | Disposition | User approval for deferral | Evidence pointer |
|---|---|---|---|---|---|---|
'''
    session.joinpath('SESSION_LEDGER.md').write_text(h+f'| {candidate or PARENT+" DL-02"} | NO | YES | {ledger_disposition} | {approval} | {ledger_pointer or CFID} |\n')
    cf=root/'system/accepted-state/CARRY_FORWARD.md';cf.parent.mkdir(parents=True,exist_ok=True)
    active='''# Carry-Forward Items

## Active Carry-Forward Register
| CF ID | Type | Owner | Future-session instruction | Evidence needed | Source session | Source local ID | Source ref | Approval / deferral source | Status |
|---|---|---|---|---|---|---|---|---|---|
'''
    ref=source_ref or '_hirmos/system/history/sessions/'+SID
    closed='''
## Resolved Carry-Forward Register
| CF ID | Source ref | Resolution basis | Evidence posture | Resolved at | Resolved by / authority | Current-state update pointer | Notes |
|---|---|---|---|---|---|---|---|
'''
    active+=('| none | none | none | none | none | none | none | none | none | none |\n' if resolved else f'| {CFID} | verification | user | Verify external environment in a later governed session | Verification report | {SID} | none | {ref} | {approval} | ACTIVE |\n')
    closed+=(f'| {CFID} | {ref} | Stipulated later verification | observed local fixture | 2026-12-05 | stipulated maintenance decision | CURRENT_SYSTEM_STATE.md | fixture |\n' if resolved else '| none | none | none | none | none | none | none | none |\n')
    cf.write_text(active+closed)
    return cf,session


def check(text=FEED,*,result='ACCEPTED',want=None,cf=None,change=None):
    with TemporaryDirectory(prefix='i3d08-owner-') as td:
        root=Path(td);scope=put_scope(root,result);reg=scope.with_name('unresolved-items.md')
        if text is not None:reg.write_text(text)
        if cf is not None:install_cf(root,**cf)
        if change:change(root)
        errors=_delivery_close_problems(root,scope,'')
        if want:assert any(want in e for e in errors),errors
        else:assert not errors,errors


def test_reconciled_three_categories():check(resolved_feed())
def test_no_disposition():check(want='lacks actual recorded close disposition')
def test_static_instructions_are_not_disposition():check(FEED+STATIC,want='lacks actual recorded close disposition')
def test_missing_register():check(None,want='required delivery unresolved register missing')
def test_current_open_item_not_reconciled():check(resolved_feed().replace('Status: ANSWERED','Status: OPEN'),want='unreconciled current obligation')
def test_disposition_reference_missing():check(resolved_feed().replace('stipulated final phase evidence','TBD'),want='incomplete, conflicting or duplicate disposition')
def test_disposition_in_example_cannot_count():check(resolved_feed().replace('REVALIDATED | YES | stipulated final phase evidence','CARRIED | YES | stipulated earlier assumption')+'\n```markdown\n| DL-02 | non-gating | REVALIDATED | YES | fixture |\n```',want='terminal feed contradicts')
def test_required_inheritance_pending():check(resolved_feed().replace('DL-03 | PHASE-02 | Inspect | YES | RECONCILED','DL-03 | PHASE-02 | Inspect | YES | PENDING'),want='pending inheritance lacks current feed disclosure')
def test_nonlocal_pending_inheritance():check(resolved_feed().replace('DL-03 | PHASE-02 | Inspect | YES | RECONCILED','DL-03 | PHASE-02 | Inspect | NO | PENDING'),want='unresolved inheritance')
def test_truthful_blocked_or_rejected():
    for v in ('BLOCKED','REJECTED','FAILED','NOT_READY'):check(result=v)
def test_partial_with_actual_blocker():
    body=resolved_feed().replace('Status: ANSWERED','Status: BLOCKED').replace('RECONCILED | YES | stipulated user decision at baseline','BLOCKING | NO | stipulated missing user decision').replace('DL-01 | PHASE-01 | Surface and resolve | YES | RECONCILED','DL-01 | PHASE-01 | Surface and resolve | YES | PENDING')
    check(body,result='PARTIAL');check(body,result='CLOSED_PARTIAL',want='blocking obligation contradicts');check(body,want='blocking obligation contradicts')
def test_partial_not_automatic_permission():check(FEED,result='PARTIAL',want='lacks actual recorded close disposition')
def test_partial_with_approved_durable_target():check(deferred_feed(),result='CLOSED_PARTIAL',cf={})
def test_new_durable_target_active_at_close():check(deferred_feed(),result='CLOSED_PARTIAL',cf={'archived':False})
def test_later_resolution_keeps_archived_identity():check(deferred_feed(),result='CLOSED_PARTIAL',cf={'resolved':True})
def test_resolved_target_cannot_satisfy_new_deferral():check(deferred_feed(),result='CLOSED_PARTIAL',cf={'archived':False,'resolved':True},want='new delivery deferral requires an active durable target')
def test_no_target():check(deferred_feed(),result='CLOSED_PARTIAL',want='requires exactly one readable durable target')
def test_wrong_parent_approval():check(deferred_feed(),result='CLOSED_PARTIAL',cf={'candidate':PARENT.replace(DELIVERY,'other')+' DL-02'},want='matching item-specific approved close triage')
def test_wrong_item_approval():check(deferred_feed(),result='CLOSED_PARTIAL',cf={'candidate':PARENT+' DL-03'},want='matching item-specific approved close triage')
def test_wrong_global_cf_id_in_ledger():check(deferred_feed(),result='CLOSED_PARTIAL',cf={'ledger_pointer':'CF-20261204-002'},want='matching item-specific approved close triage')
def test_generic_approval_is_not_authority():check(deferred_feed(),result='CLOSED_PARTIAL',cf={'approval':'accepted baseline clause'},want='matching item-specific approved close triage')
def test_unapproved_candidate():check(deferred_feed(),result='CLOSED_PARTIAL',cf={'ledger_disposition':'BLOCKING_UNRESOLVED'},want='matching item-specific approved close triage')
def test_wrong_durable_source():check(deferred_feed(),result='CLOSED_PARTIAL',cf={'source_ref':'_hirmos/system/history/sessions/other'},want='durable target source session/local identity')
def test_duplicate_target():
    def duplicate(r):
        p=r/'system/accepted-state/CARRY_FORWARD.md';s=p.read_text();row=next(x for x in s.splitlines() if x.startswith('| '+CFID));p.write_text(s.replace(row,row+'\n'+row))
    check(deferred_feed(),result='CLOSED_PARTIAL',cf={},change=duplicate,want='requires exactly one readable durable target')
def test_conflicting_approval():
    def conflict(r):
        p=r/'system/accepted-state/CARRY_FORWARD.md';p.write_text(p.read_text().replace(APPROVAL,'different approval source'))
    check(deferred_feed(),result='CLOSED_PARTIAL',cf={},change=conflict,want='matching item-specific approved close triage')
def test_conflicting_close_results():check(resolved_feed(),result='ACCEPTED\nDelivery result: BLOCKED',want='conflicting actual delivery-close results')
def test_ambiguous_close_result_not_ignored():check(resolved_feed(),result='ACCEPTED / BLOCKED',want='ambiguous actual delivery-close result')
def test_actual_compact_result():
    text='## Compact Derived Delivery Close Posture\n| Posture field | Value | Source pointer |\n|---|---|---|\n| Delivery result | DERIVED_ACCEPTED | stipulated source |\n';assert _delivery_close_posture(text,'',DELIVERY)==('full',[])
def test_template_choice_not_close():
    text='## Delivery Close Verification\nClose result: NOT_READY | ACCEPTED | PARTIAL | BLOCKED\n';assert _delivery_close_posture(text,'',DELIVERY)==(None,[])
def test_baseline_and_phase_acceptance_not_delivery_close():
    assert _delivery_close_posture('Authority status: BASELINED\nPhase status: ACCEPTED\n','',DELIVERY)==(None,[])
def test_completed_index_triggers_close_check():
    plan=f'## Delivery Index\n| Delivery ID | Status | Scope file |\n|---|---|---|\n| {DELIVERY} | completed | _hirmos/{SCOPE} |\n';assert _delivery_close_posture('Authority status: BASELINED',plan,DELIVERY)==('full',[])


def test_detached_actual_disposition_not_dropped():
    text=resolved_feed().replace('| DL-02 | non-gating | REVALIDATED | YES | stipulated final phase evidence |','\n| DL-02 | non-gating | CARRIED | YES | stipulated earlier assumption |')
    check(text,want='terminal feed contradicts')

def test_detached_unresolved_item_still_checked():
    text=FEED.replace('| DL-02 | non-gating | CARRIED','\n| DL-02 | non-gating | CARRIED')
    check(text,want='delivery item DL-02: lacks actual recorded close disposition')

def test_detached_valid_rows_supported():
    text=resolved_feed().replace('| DL-02 | non-gating | REVALIDATED','\n| DL-02 | non-gating | REVALIDATED');check(text)

def test_unfilled_none_identity_cannot_erase_obligation():
    check(resolved_feed().replace('| DL-01 | gated | RECONCILED','| none | gated | RECONCILED'),want='item row without concrete identity')

def test_deferral_authority_must_be_reflected():
    check(deferred_feed().replace('CARRY_FORWARD | YES | '+CFID,'CARRY_FORWARD | NO | '+CFID),result='CLOSED_PARTIAL',cf={},want='not reflected in delivery authority')


def cli_case(text,want=None,*,result='ACCEPTED'):
    root=make_copy()
    try:
        write_delivery(root);p=root/SCOPE;p.write_text(p.read_text().replace('Close result: ACCEPTED','Close result: '+result));reg=p.with_name('unresolved-items.md')
        if text is None:reg.unlink()
        else:reg.write_text(text)
        if result!='ACCEPTED':
            plan=root/'system/delivery/DELIVERY_PLAN.md';plan.write_text(plan.read_text().replace('| completed |','| partial |'))
        r=run_validator(root)
        if want:assert r.returncode==1 and want in r.stdout,r.stdout
        else:assert r.returncode==0,r.stdout
    finally:shutil.rmtree(root.parent,ignore_errors=True)

def test_full_validator_original_static_bypass():cli_case(FEED+STATIC,'PROD-L8.26 delivery item DL-01: lacks actual recorded close disposition')
def test_full_validator_reconciled_close():cli_case(resolved_feed())
def test_full_validator_missing_register():cli_case(None,'required delivery unresolved register missing at delivery close')
def test_full_validator_canonical_result_without_legacy_label():cli_case(FEED,'PROD-L8.26 delivery item DL-01: lacks actual recorded close disposition')

if __name__=='__main__':raise SystemExit(run_cases(globals(),'I3D-08 delivery-close disposition controls'))
