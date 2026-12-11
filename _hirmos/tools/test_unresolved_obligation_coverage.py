#!/usr/bin/env python3
"""I3b obligation coverage: independent producer, disclosure, revalidation, transfer."""
from pathlib import Path
import re
from governance_records import _unresolved_coverage_problems, _unresolved_transfer_problems
from test_unresolved_active_boundary import records, replace, append_row

def cov(r, want=None, final=False):
    a,b,c,d,_=r; got=_unresolved_coverage_problems(a,b,c,d,final=final)
    assert (not got if want is None else any(want in x for x in got)), (want,got)

def mutate(r, i, old, new, want):
    r[i]=replace(r[i],old,new);cov(r,want)

def non_gating():return records(item_class='NON_GATING',status='CARRIED',affected='implementation completion')
def tech():return records(item_class='TECHNICAL_REVIEW',affected='implementation completion')
def pending():return records(stage='implementation_readiness',accepted=False,boundary='baseline review',affected='baseline acceptance',blocked=True,number=0)

def test_no_items():cov(records(item=False))
def test_gated_complete():cov(pending())
def test_non_gating_future():cov(non_gating())
def test_technical_future():cov(tech())
def test_producer_unknown_outcome():mutate(pending(),0,'| ITEMS_FOUND | UI-01 |','| MAYBE | UI-01 |','invalid producer outcome')
def test_producer_orphan():mutate(pending(),0,'| ITEMS_FOUND | UI-01 |','| ITEMS_FOUND | UI-99 |','no Inventory Summary item')
def test_uncovered_item():mutate(pending(),0,'| ITEMS_FOUND | UI-01 |','| NONE_FOUND | none |','no independent producer contribution')
def test_missing_stage():mutate(pending(),0,'| session-scope | Design |','| session-scope | Other |','lacks a recorded design stage outcome')
def test_producer_evidence_blank():mutate(pending(),0,'| fixture scope | ITEMS_FOUND |','|  | ITEMS_FOUND |','missing recorded source artifact/evidence')
def test_producer_rationale_blank():mutate(pending(),0,'| assessed bounded scope |','|  |','missing recorded completeness rationale')
def test_detail_source_missing():mutate(pending(),0,'- Source evidence: fixture scope','- Source evidence: <source>','detail lacks recorded Source evidence')
def test_resolution_source_missing():mutate(records(item_class='RESOLVED',status='RESOLVED'),0,'| RESOLVED | fixture owner |','| RESOLVED |  |','lacks recorded decided by/source')
def test_resolution_evidence_missing():mutate(records(item_class='RESOLVED',status='RESOLVED'),0,'| fixture evidence | current disposition |','| TBD | current disposition |','lacks recorded evidence')
def test_assumption_risk_missing():mutate(non_gating(),0,'| may need revision |','|  |','Current Checkpoint Feed lacks risk')
def test_assumption_scope_missing():mutate(non_gating(),0,'| bounded fixture |','|  |','Current Checkpoint Feed lacks scope')
def test_assumption_missing_feed():
    r=non_gating();r[0]=re.sub(r'(?m)^\| UI-01 \| use the reversible option[^\n]*\n','',r[0]);cov(r,'does not disclose NON_GATING')
def test_technical_path_missing():mutate(tech(),0,'| SESSION_SCOPE.md | affects validation |','| TBD | affects validation |','Current Checkpoint Feed lacks artifact/path')
def test_technical_challenge_missing():mutate(tech(),0,'| challenge before acceptance |','|  |','Current Checkpoint Feed lacks how to challenge or change it')
def due():
    r=records(item_class='NON_GATING',status='CARRIED',affected='pre-edit admission');return r

def verified_revalidation():
    r=due();r[0]=append_row(r[0],'| Seq | Item ID | Disposition |','| 2 | UI-01 | REVALIDATED | fixture owner | Continue Pass 2 | actual evidence, Pass 2 | rechecked the reversible option |');# append_row inserts first: keep chronology
    row='| 2 | UI-01 | REVALIDATED | fixture owner | Continue Pass 2 | actual evidence, Pass 2 | rechecked the reversible option |\n';r[0]=r[0].replace(row,'');r[0]=r[0].replace('| fixture evidence | current disposition |\n','| fixture evidence | current disposition |\n'+row)
    r[0]=append_row(r[0],'| Seq | Trigger | Items revalidated |','| 1 | pre-edit admission | UI-01 | PASS — Disposition History Seq 2 | accepted scope |');return r

def test_due_missing_result():cov(due(),'due revalidation lacks recorded result')
def test_due_actual_result():cov(verified_revalidation())
def test_due_annotated_trigger():
    r=verified_revalidation();r[0]=replace(r[0], '| 1 | pre-edit admission | UI-01 | PASS', '| 1 | pre-edit admission (Continue Pass 2) | UI-01 | PASS');cov(r)
def test_due_annotated_trigger_wrong_pass():
    mutate(verified_revalidation(),0,'| 1 | pre-edit admission | UI-01 | PASS','| 1 | pre-edit admission (Continue Pass 1) | UI-01 | PASS','due revalidation lacks recorded result')
def test_due_annotated_trigger_future_pass():
    mutate(verified_revalidation(),0,'| 1 | pre-edit admission | UI-01 | PASS','| 1 | pre-edit admission (Continue Pass 3) | UI-01 | PASS','due revalidation lacks recorded result')
def test_due_wrong_pass():
    r=verified_revalidation();r[0]=r[0].replace('Continue Pass 2 | actual evidence, Pass 2','Continue Pass 1 | actual evidence, Pass 1');cov(r,'due revalidation lacks recorded result')
def test_due_missing_event():mutate(verified_revalidation(),0,'PASS — Disposition History Seq 2','PASS — Disposition History Seq 9','due revalidation lacks recorded result')
def test_due_contradiction():mutate(verified_revalidation(),0,'PASS — Disposition History Seq 2','PASS / FAIL — Disposition History Seq 2','due revalidation lacks recorded result')

SID='2026-12-03-fixture';CF='CF-20261203-001';REF=SID+':UI-01';BASE=(Path(__file__).resolve().parents[1]/'system/accepted-state/CARRY_FORWARD.md').read_text()
def approved():
    r=non_gating();return r[0].replace('| CARRIED | fixture owner | sequence 1 | fixture evidence | current disposition |',f'| APPROVED_CARRY_FORWARD | fixture owner | sequence 1 | approved evidence {CF} | deferred explicitly |')
def active_target():
    row=f'| {CF} | evidence | fixture owner | verify the contract | actual evidence | {SID} | UI-01 | {REF} | fixture owner | ACTIVE |';return BASE.replace('| none | none | none | none | none | none | none | none | none | none |',row)
def resolved_target():
    row=f'| {CF} | {REF} | verified | OBSERVED | 2026-12-04 | later user acceptance | CURRENT_SYSTEM_STATE.md | resolved |';return BASE.replace('\n| none | none | none | none | none | none | none | none |\n','\n'+row+'\n')
def transfer(r,c,want=None,archived=False):
    got=_unresolved_transfer_problems(r,c,SID,archived=archived);assert (not got if want is None else any(want in x for x in got)),(want,got)
def test_active_transfer():transfer(approved(),active_target())
def test_missing_target():transfer(approved(),BASE,'exactly one durable target')
def test_wrong_source():transfer(approved(),active_target().replace(REF,SID+':UI-99'),'exactly one durable target')
def test_wrong_global_id():transfer(approved(),active_target().replace(CF,'CF-20261203-002'),'same unique global CF ID')
def test_wrong_approval():transfer(approved(),active_target().replace('| fixture owner | ACTIVE |','| another owner | ACTIVE |'),'approval source does not identify')
def test_pointer_approval():transfer(approved(),active_target().replace('| fixture owner | ACTIVE |','| Disposition History Seq 1 | ACTIVE |'))
def test_negated_pointer():transfer(approved(),active_target().replace('| fixture owner | ACTIVE |','| not Disposition History Seq 1 | ACTIVE |'),'approval source does not identify')
def test_missing_future_instruction():transfer(approved(),active_target().replace('| verify the contract |','| TBD |'),'future-session instruction')
def test_later_resolution():transfer(approved(),resolved_target(),archived=True)
def test_premature_resolved_target():transfer(approved(),resolved_target(),'requires an active durable target')
def test_invented_transfer():transfer(non_gating()[0],active_target(),'no approved local deferral')
# Compatibility controls: references are not obligations; shorthand is not a
# new approval. These are synthetic facts, not repaired historical records.
def amendment_context():
    r=pending()
    r[0]=replace(r[0], '| ITEMS_FOUND | UI-01 |', '| ITEMS_FOUND | UI-01; AM-01 applied to IU-01 |')
    r[2]+="""
## 14. Scope Amendments
| Amendment ID | Trigger / continue pass | Change | User approval / evidence | Impact on criteria / validation / close satisfaction | Ledger pointer |
|---|---|---|---|---|---|
| AM-01 | Continue Pass 1 | revise fixture | User decision in Continue Pass 1 | revise affected criteria | SESSION_LEDGER.md Continue Pass 1 |
"""
    r[1]+="""
## Continuation Pass Register
| Pass | Command | Pass type | Scope effect | SESSION_SCOPE.md impact | Evidence pointer | Result |
|---|---|---|---|---|---|---|
| 1 | hirmos continue | SCOPE_AMENDMENT | revise fixture | AUTHORITY_DELTA_APPENDED AM-01 | recorded user command | accepted |
"""
    return r

def test_bound_amendment_annotation():cov(amendment_context())
def test_unknown_amendment_annotation():mutate(amendment_context(),0,'AM-01 applied to IU-01','AM-99 applied to IU-01','no Inventory Summary item')
def test_bare_amendment_not_annotation():mutate(amendment_context(),0,'AM-01 applied to IU-01','AM-01','no Inventory Summary item')
def test_mixed_bare_and_annotated_amendment():mutate(amendment_context(),0,'AM-01 applied to IU-01','AM-01; AM-01 applied to IU-01','no Inventory Summary item')
def test_amendment_wrong_pass():mutate(amendment_context(),2,'User decision in Continue Pass 1','User decision in Continue Pass 2','no Inventory Summary item')
def test_amendment_missing_approval():mutate(amendment_context(),2,'User decision in Continue Pass 1','TBD','no Inventory Summary item')
def test_amendment_unbound_in_ledger():mutate(amendment_context(),1,'AUTHORITY_DELTA_APPENDED AM-01','AUTHORITY_DELTA_APPENDED AM-02','no Inventory Summary item')
def test_amendment_duplicate_owner():
    r=amendment_context();row=next(l for l in r[2].splitlines() if l.startswith('| AM-01 |'));r[2]=r[2].replace(row,row+'\n'+row);cov(r,'no Inventory Summary item')
def test_amendment_not_material_discovery():mutate(amendment_context(),0,'UI-01; AM-01 applied to IU-01','AM-01 applied to IU-01','names no registered material item')

def shared_evidence():
    r=amendment_context()
    r[0]=replace(r[0], '| 1 | UI-01 | OPENED | fixture owner | sequence 1 | fixture evidence | current disposition |',
        '| 1 | UI-01 | OPENED | fixture owner | sequence 1 | fixture evidence | current disposition |\n'
        '| 2 | UI-01 | CARRIED | user, Continue Pass 1 | 2026-12-03 / pass 1 | SESSION_LEDGER.md Continue Pass 1; SESSION_SCOPE.md AM-01 | recorded decision |\n'
        '| 3 | UI-01 | RESOLVED | user, Continue Pass 1 ("Accept the rest of the baseline") | 2026-12-03 / pass 1 | same | recorded acceptance |')
    # Coverage function checks evidence separately; full status/history and
    # actual authority are exercised by the exact Board replay and I3a tests.
    return r

def test_shared_user_decision_reference():cov(shared_evidence())
def test_shared_wrong_actor():mutate(shared_evidence(),0,'user, Continue Pass 1 ("Accept the rest of the baseline")','HIRMOS, Continue Pass 1','lacks recorded evidence')
def test_shared_wrong_pass():mutate(shared_evidence(),0,'user, Continue Pass 1 ("Accept the rest of the baseline")','user, Continue Pass 2','lacks recorded evidence')
def test_shared_wrong_date():mutate(shared_evidence(),0,'2026-12-03 / pass 1 | same','2026-12-04 / pass 1 | same','lacks recorded evidence')
def test_shared_unbound_anchor():mutate(shared_evidence(),0,'SESSION_LEDGER.md Continue Pass 1; SESSION_SCOPE.md AM-01','unrelated fixture evidence','lacks recorded evidence')
def test_shared_no_decision_pass():mutate(shared_evidence(),1,'SCOPE_AMENDMENT | revise fixture','VALIDATION_ONLY | revise fixture','lacks recorded evidence')
def test_shared_sequence_gap():mutate(shared_evidence(),0,'| 3 | UI-01 | RESOLVED |','| 4 | UI-01 | RESOLVED |','lacks recorded evidence')
def test_shared_not_revalidation():mutate(shared_evidence(),0,'| 3 | UI-01 | RESOLVED |','| 3 | UI-01 | REVALIDATED |','lacks recorded evidence')

# A phase/session may explicitly inherit an item from delivery authority.
# These tests exercise the session-side coverage and disclosure contract, not
# cross-artifact discovery or a redesign of the delivery register.
def inherited_delivery_item():
    r=non_gating();r[3]['session_focus']='phase_session_baseline'
    r[0]=replace(r[0],'| fixture scope | ITEMS_FOUND |','| _hirmos/system/delivery/demo/unresolved-items.md DL-01 | ITEMS_FOUND |')
    r[0]=replace(r[0],'- Source evidence: fixture scope','- Source evidence: _hirmos/system/delivery/demo/unresolved-items.md DL-01')
    return r

def test_inherited_delivery_item_session_disclosure():cov(inherited_delivery_item())
def test_inherited_delivery_item_missing_disclosure():
    r=inherited_delivery_item();r[0]=re.sub(r'(?m)^\| UI-01 \| use the reversible option[^\n]*\n','',r[0]);cov(r,'does not disclose NON_GATING')

# Actual IU handoff compatibility: an explicitly prospective assignment is
# not a completed producer. Historical source citations bind the earlier pass.
def handoff_producers():
    r=records(item=False,number=3)
    r[0]=append_row(r[0],'| Contribution ID | Producer |','| PC-03 | implementation-unit-planning | Implementation, planning only | recorded IU contracts | NONE_FOUND | none | reviewed plan |')
    r[0]=append_row(r[0],'| Contribution ID | Producer |','| PC-04 | implementation-execution | Implementation | recorded source Continue Pass 2 | NONE_FOUND | none | inspected prior boundary |')
    r[1]+="""
## Capability / Stage Activity Summary
| Capability | Decision | Entrypoint | Terminal state / evidence | Producer outcome |
|---|---|---|---|---|
| implementation-unit-planning (Pass 1) | required | plan | COMPLETE | NONE_FOUND |
| implementation-execution (Pass 2) | required | execute | COMPLETE | NONE_FOUND |
| implementation-execution (Pass 3) | required | execute | Current assignment milestone reached, transport disposition pending | Pending boundary outcome |
"""
    return r

def test_prospective_handoff():cov(handoff_producers())
def test_pending_earlier_pass():mutate(handoff_producers(),1,'implementation-execution (Pass 3)','implementation-execution (Pass 4)','lacks a recorded valid producer outcome')
def test_pending_not_completed():mutate(handoff_producers(),1,'Current assignment milestone reached, transport disposition pending','COMPLETE','lacks a recorded valid producer outcome')
def test_pending_at_completion():
    r=handoff_producers();r[3]['lifecycle_stage']='implementation_complete';cov(r,'lacks a recorded valid producer outcome')
def test_pending_at_close():
    r=handoff_producers();cov(r,'lacks a recorded valid producer outcome',final=True)
def test_prior_contribution_wrong_pass():mutate(handoff_producers(),0,'recorded source Continue Pass 2','recorded source Continue Pass 1','has no matching Producer Contributions row')
def test_prior_contribution_unbound_multiple():mutate(handoff_producers(),0,'recorded source Continue Pass 2','recorded source','has no matching Producer Contributions row')
def test_unannotated_planning_not_reused():
    r=handoff_producers();r[1]+='| implementation-unit-planning (Pass 2) | required | plan | COMPLETE | NONE_FOUND |\n';cov(r,'has no matching Producer Contributions row')
def test_explicit_open_empty_feed():
    r=records(item=False);r[0]=re.sub(r'(?ms)(^### Gated items to surface\n).*?(?=^### Non-gating assumptions)',r'\1\nNo open gated items at corrected admission.\n\n',r[0]);cov(r)
def test_wrong_empty_category():
    r=records(item=False);r[0]=re.sub(r'(?ms)(^### Gated items to surface\n).*?(?=^### Non-gating assumptions)',r'\1\nNo non-gating assumptions.\n\n',r[0]);cov(r,'lacks recorded item rows or explicit empty statement')

# I3c: owner references replace only repeated *current* values. The feed,
# producer, roster, detail, disposition, revalidation, and transfer controls
# remain identical, and actual ledger review evidence is never derived away.
from governance_records import _unresolved_records, _unresolved_boundary_problems, _md_sections


def compact_text(text):
    text=re.sub(r'(?m)^- Current status: .*$', '- Current status: See Inventory Summary', text)
    text=re.sub(r'(?m)^- (Gated item count|Non-gating item count|Technical-review item count): .*$', r'- \1: Derived from Inventory Summary', text)
    return re.sub(r'(?m)^- Resolved item count this session: .*$', '- Resolved item count this session: Derived from Disposition History', text)


def compact(rec):
    result=list(rec);result[0]=compact_text(rec[0]);return result


def boundary(rec):
    r,l,s,st,a=rec;return _unresolved_boundary_problems(r,l,s,st,assignment=a)


def test_compact_equivalent_checkpoint_categories():
    for old in (pending(),non_gating(),tech(),records(item=False),inherited_delivery_item()):
        new=compact(old)
        assert _md_sections(new[0],'Current Checkpoint Feed')==_md_sections(old[0],'Current Checkpoint Feed')
        assert new[1:]==old[1:]
        assert boundary(new)==boundary(old)==[],(boundary(new),boundary(old))
        cov(new)


def test_compact_count_includes_carried():
    rec=compact(non_gating());i,d,h,_,c,e=_unresolved_records(rec[0],active=True)
    assert not e,e
    assert c['non-gating item count']=='1' and d['UI-01']['status']=='CARRIED'
    assert c['resolved item count this session']=='0'


def test_compact_current_gate_still_blocks():
    assert any('unresolved GATED obligation affects' in e for e in boundary(compact(records())))


def test_compact_later_only_gate_preserved():
    assert not boundary(compact(records(affected='close')))


def test_compact_wrong_owner_status_rejects():
    rec=compact(records(item_class='RESOLVED',status='RESOLVED'))
    rec[0]=replace(rec[0],'| RESOLVED | Await answer |','| OPEN | Await answer |')
    assert any('current status contradicts latest disposition' in e for e in boundary(rec)),boundary(rec)


def test_compact_missing_status_reference_rejects():
    rec=compact(non_gating());rec[0]=replace(rec[0],'- Current status: See Inventory Summary\n','')
    assert any('detail status contradicts' in e for e in boundary(rec)),boundary(rec)


def test_compact_duplicate_status_reference_rejects():
    rec=compact(non_gating());rec[0]=replace(rec[0],'- Current status: See Inventory Summary','- Current status: See Inventory Summary\n- Current status: CARRIED')
    assert any('one readable owning inventory status' in e for e in boundary(rec)),boundary(rec)


def test_compact_missing_inventory_rejects():
    rec=compact(non_gating());rec[0]=re.sub(r'(?ms)^## Inventory Summary\n.*?(?=^## )','',rec[0]);errors=boundary(rec)
    assert any('Inventory Summary lacks' in e for e in errors),errors


def test_compact_fenced_history_rejects():
    rec=compact(non_gating());rec[0]=replace(rec[0],'## Disposition History','## Disposition History\n\n```text')
    rec[0]=replace(rec[0],'## Current Checkpoint Feed','```\n\n## Current Checkpoint Feed');errors=boundary(rec)
    assert any('Disposition History lacks' in e for e in errors),errors


def test_compact_explicit_count_contradiction_rejects():
    rec=compact(pending());rec[0]=replace(rec[0],'- Gated item count: Derived from Inventory Summary','- Gated item count: Derived from Inventory Summary\n- Gated item count: 0')
    assert any('recorded more than once with different values' in e for e in boundary(rec)),boundary(rec)


def test_compact_independent_ledger_count_preserved():
    rec=compact(pending());rec[1]=replace(rec[1],'| YES | BLOCKED | 1 |','| YES | BLOCKED | 0 |')
    assert any('latest ledger direct review gated count contradicts' in e for e in boundary(rec)),boundary(rec)


def test_compact_producer_coverage_preserved():
    rec=compact(non_gating());rec[0]=replace(rec[0],'| ITEMS_FOUND | UI-01 |','| NONE_FOUND | none |');cov(rec,'no independent producer contribution')


def test_compact_required_feed_preserved():
    rec=compact(tech());rec[0]=replace(rec[0],'| SESSION_SCOPE.md | affects validation |','| TBD | affects validation |');cov(rec,'Current Checkpoint Feed lacks artifact/path')


def test_compact_reference_only_feed_rejects():
    rec=compact(pending());rec[0]=replace(rec[0],'| No safe recommendation until owner decision |','| See Inventory Summary |');cov(rec,'Current Checkpoint Feed lacks recommended baseline')


def test_compact_revalidation_preserved():
    cov(compact(due()),'due revalidation lacks recorded result');cov(compact(verified_revalidation()))


def test_compact_approved_transfer_preserved():
    transfer(compact_text(approved()),active_target());transfer(compact_text(approved()),BASE,'exactly one durable target')


def with_old_view(rec,title,ids):
    rec=list(rec);rec[0]+=f'\n## {title}\n\n| Item ID | Decision needed |\n|---|---|\n'+''.join(f'| {i} | {v} |\n' for i,v in ids);return rec


def test_legacy_view_valid_or_absent():
    cov(with_old_view(pending(),'Active Gated Items',[('UI-01','bounded decision')]))
    cov(compact(pending()))


def test_legacy_view_wrong_class():
    cov(with_old_view(pending(),'Active Non-Gating Items',[('UI-01','bounded decision')]),'legacy Active Non-Gating Items contains stale')


def test_legacy_view_false_empty():
    cov(with_old_view(pending(),'Active Gated Items',[('none','—')]),'legacy Active Gated Items says none despite live items')


def test_legacy_view_unknown_and_duplicate():
    cov(with_old_view(pending(),'Active Gated Items',[('UI-99','other decision')]),'legacy Active Gated Items contains stale')
    cov(with_old_view(pending(),'Active Gated Items',[('UI-01','bounded decision'),('UI-01','bounded decision')]),'legacy Active Gated Items contains stale')


def test_compact_no_retired_tables_in_template():
    template=(Path(__file__).resolve().parents[1]/'core/templates/session/unresolved-items.md').read_text()
    for title in ('Active Gated Items','Active Non-Gating Items','Technical Review Items'):
        assert not _md_sections(template,title)
    for title in ('Producer Contributions','Inventory Summary','Required Item Detail Blocks','Disposition History','Reconciliation Worklist','Current Checkpoint Feed','Accepted Assumptions and Carry-Forward Records','Downstream Revalidation History'):
        assert len(_md_sections(template,title))==1,title
    assert '- Current status: See Inventory Summary' in template


# R7a: evidenced equivalent stage label and uniquely pass-bound close event.
def test_r7a_understanding_stage_alias():
    r=records(item=False);r[0]=replace(r[0],'| Understand System State |','| system_state_understanding |');cov(r)
def test_r7a_alias_does_not_supply_missing_stage():
    r=records(item=False);r[0]=replace(r[0],'| Understand System State |','| system_state_understanding_pending |');cov(r,'lacks a recorded understand system state stage outcome')

def r7a_close_event():
    r=records(stage='close_ready', boundary='close readiness', item=False, number=4)
    r[0]=append_row(r[0],'| Contribution ID | Producer |','| PC-04 | update-system-state | Update System State | hirmos close, Continue Pass 4, fixture evidence | NONE_FOUND | none | reviewed closure |')
    r[1]+="""
## Capability / Stage Activity Summary
| Capability | Decision | Entrypoint | Terminal state / evidence | Producer outcome |
|---|---|---|---|---|
| update-system-state (Continue Pass 4 close) | required | update | COMPLETE | NONE_FOUND |
"""
    return r

def test_r7a_close_event():cov(r7a_close_event())
def test_r7a_close_event_wrong_pass():mutate(r7a_close_event(),0,'hirmos close, Continue Pass 4,','hirmos close, Continue Pass 3,','has no matching Producer Contributions row')
def test_r7a_close_event_unbound():mutate(r7a_close_event(),0,'hirmos close, Continue Pass 4,','hirmos close,','has no matching Producer Contributions row')
def test_r7a_close_event_wrong_outcome():mutate(r7a_close_event(),0,'fixture evidence | NONE_FOUND | none | reviewed closure','fixture evidence | NOT_APPLICABLE | none | reviewed closure','has no matching Producer Contributions row')
def test_r7a_close_event_ambiguous_contribution():
    r=r7a_close_event();r[0]=append_row(r[0],'| Contribution ID | Producer |','| PC-05 | update-system-state | Update System State | Continue Pass 4, another fixture | NONE_FOUND | none | duplicate event |');cov(r,'has no matching Producer Contributions row')
def test_r7a_close_event_conflicting_source_pass():mutate(r7a_close_event(),0,'| update-system-state | Update System State | hirmos close, Continue Pass 4,','| update-system-state (Pass 4) | Update System State | hirmos close, Continue Pass 3,','has no matching Producer Contributions row')
def test_r7a_close_event_ambiguous_activity():
    r=r7a_close_event();r[1]+='| update-system-state (Pass 4) | required | update | COMPLETE | NONE_FOUND |\n';cov(r,'has no matching Producer Contributions row')

if __name__=='__main__':
    tests=[(n,f) for n,f in sorted(globals().items()) if n.startswith('test_') and callable(f)];bad=0
    for n,f in tests:
        try:f();print('PASS:',n)
        except Exception as e:bad+=1;print('FAIL:',n,repr(e))
    print(f'I3b obligation coverage fixtures ({len(tests)-bad}/{len(tests)})');raise SystemExit(bool(bad))
