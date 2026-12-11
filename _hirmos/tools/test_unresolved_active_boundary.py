#!/usr/bin/env python3
"""I3a: affected-boundary protection, shared record semantics and disclosure contract.

These are synthetic records, not actual user approvals or rendered checkpoints.
The full CLI and historical isolated-request replays supplement these tests.
"""
from pathlib import Path
import re
from _fixture_support import clean_session_fixture, run_cases, run_validator, write_active_state
from governance_records import _unresolved_boundary_problems
from test_l832z_start_boundary_gate import write_material_edit, write_scope

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / 'core/templates/session/unresolved-items.md'
CHECKPOINTS = ROOT / 'core/templates/checkpoints'


def replace(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def append_row(text, header_prefix, row):
    lines = text.splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if line.startswith(header_prefix))
    return ''.join(lines[:index+2]) + row + '\n' + ''.join(lines[index+2:])


def records(*, stage='implementation', accepted=True, boundary='pre-edit admission', item_class='GATED', status='OPEN', affected='pre-edit admission', blocked=False, item=True, number=2, assignment=None):
    state = {'status': 'active', 'session_focus': 'session_baseline', 'lifecycle_stage': stage, 'continuation_pass': number}
    scope = '# Session Scope\n## 1. Session Identity\n- Scope status: ' + ('ACCEPTED' if accepted else 'UNDER_BASELINE_REVIEW') + '\n## 3. Authorized Scope / Outcome\n- Baseline acceptance authority recorded: ' + ('YES' if accepted else 'NO') + '\n'
    # Minimal entry-gate record for the shared check. Full lifecycle authority
    # remains in the validator/helper integration checks, not in this fixture.
    ledger = '# Session Ledger\n'
    if stage == 'implementation':
        ledger += '''\n## Start / Baseline Pre-Edit Gate
| Gate | Required before | Status | Authority source | Evidence pointer | Next allowed transition |
|---|---|---|---|---|---|
| PRE_MATERIAL_EDIT_GATE | first edit | PASS | accepted baseline | Pre-Material-Edit Ledger Row | implementation |
'''
    if assignment and assignment.endswith('/IU-01.md'):
        ledger += f'\n## Pre-Material-Edit Ledger Row — Pass {number}\n- Continue pass: {number}\n- Source authority: implementation-units/IU-01.md\n- Authorization decision: IMPLEMENTATION_AUTHORIZED\n'
    label = f'Pass {number} {boundary}'
    clear = 'BLOCKED' if blocked else 'NOT_BLOCKED'
    gated = int(item and item_class == 'GATED' and status in ('OPEN','BLOCKED','CARRIED'))
    ng = int(item and item_class == 'NON_GATING' and status in ('OPEN','BLOCKED','CARRIED'))
    tr = int(item and item_class == 'TECHNICAL_REVIEW' and status in ('OPEN','BLOCKED','CARRIED'))
    ledger += f'''\n## Unresolved Register Direct Review Log
| Boundary | Register reviewed directly? | Blocking status | Gated count | Non-gating count | Technical-review count | Evidence pointer |
|---|---|---|---|---|---|---|
| {label} | YES | {clear} | {gated} | {ng} | {tr} | unresolved-items.md (fixture) |
'''
    register = TEMPLATE.read_text()
    controls = {'Direct review required before every lifecycle boundary': 'YES', 'Last direct review boundary': label, 'Last direct review result': 'BLOCKED' if blocked else 'CLEAR', 'Blocking status': clear, 'Gated item count': str(gated), 'Non-gating item count': str(int(item and item_class=='NON_GATING')), 'Technical-review item count': str(int(item and item_class=='TECHNICAL_REVIEW')), 'Resolved item count this session': str(int(item and status=='RESOLVED'))}
    for key,value in controls.items():
        register,n=re.subn(rf'(?m)^- {re.escape(key)}:.*$',f'- {key}: {value}',register);assert n==1
    register=append_row(register,'| Contribution ID | Producer |','| PC-01 | understand-system-state | Understand System State | fixture evidence | NONE_FOUND | none | reviewed fixture |')
    register=append_row(register,'| Contribution ID | Producer |',f'| PC-02 | session-scope | Design | fixture scope | {"ITEMS_FOUND" if item else "NONE_FOUND"} | {"UI-01" if item else "none"} | assessed bounded scope |')
    if stage in ('implementation_complete', 'close_ready'):
        register=append_row(register,'| Contribution ID | Producer |','| PC-03 | session-implementation-review | Implementation | fixture evidence | NONE_FOUND | none | reviewed bounded work |')
    block = ''
    if item:
        block = f'''### UI-01 — Bounded decision

- ID: UI-01
- Description: Bounded fixture decision.
- Source producer/capability: session-scope
- Source evidence: fixture scope
- Downstream impact: affected fixture boundary
- Assumption if carried: use the reversible option
- Classification: {item_class}
- Decision owner: user
- Affected lifecycle boundary: {affected}
- Current status: {status}
- Current recommendation: No safe recommendation until the owner decides.
- Why this matters: preserves user authority.
- Options / valid answer shape when user input is required: accept the bounded option or stop.
- What happens after answer, if user input is required: reconcile the selected option before advancement.
- Revalidation point: before the affected boundary.
- Disposition history reference: Seq 1

'''
        register=append_row(register,'| Item ID | Title | Classification |',f'| UI-01 | Bounded decision | {item_class} | user | user-facing | {affected} | {status} | Await answer | YES |')
        disp = {'OPEN':'OPENED','BLOCKED':'BLOCKING_UNRESOLVED','CARRIED':'CARRIED','RESOLVED':'RESOLVED'}[status]
        register=append_row(register,'| Seq | Item ID | Disposition |',f'| 1 | UI-01 | {disp} | fixture owner | sequence 1 | fixture evidence | current disposition |')
        if gated:
            register=append_row(register,'| Item ID | User-facing question |','| UI-01 | Choose the bounded option? | No safe recommendation until owner decision | Preserves authority | Choose option A, B, uncertain or stop | Reconcile selected decision before advancement |')
        if item_class == 'NON_GATING' and status in ('OPEN','BLOCKED','CARRIED'):
            register=append_row(register,'| Item ID | Assumption | Why it is safe enough for now |','| UI-01 | use the reversible option | preserves accepted scope | may need revision | bounded fixture | before the affected boundary. |')
        if item_class == 'TECHNICAL_REVIEW' and status in ('OPEN','BLOCKED','CARRIED'):
            register=append_row(register,'| Item ID | Decision / assumption to inspect |','| UI-01 | inspect the fixture choice | SESSION_SCOPE.md | affects validation | challenge before acceptance |')
    register,n=re.subn(r'(?m)^### `<ITEM-ID>`[^\n]*\n[\s\S]*?(?=^## Derived current views)',lambda _:block,register);assert n==1
    return [register,ledger,scope,state,assignment]


def check(rec, fragment=None):
    r,l,s,st,a=rec
    errors=_unresolved_boundary_problems(r,l,s,st,assignment=a)
    if fragment is None: assert not errors,errors
    else: assert any(fragment in error for error in errors),(fragment,errors)


def mutation(rec, index, old, new, fragment):
    rec[index]=replace(rec[index],old,new);check(rec,fragment)


def pending():
    return records(stage='implementation_readiness',accepted=False,boundary='baseline review',affected='baseline acceptance',blocked=True,number=0)


def test_empty_review_passes():check(records(item=False))
def test_current_open_gate_blocks():check(records(),'unresolved GATED obligation affects')
def test_blocked_review_blocks_without_item():check(records(item=False,blocked=True),'affected advancement requires CLEAR')
def test_genuine_pending_baseline_with_no_safe_recommendation_passes():check(pending())
def test_pending_decision_cannot_be_silently_accepted():
    r=pending();r[2]=replace(replace(r[2],'UNDER_BASELINE_REVIEW','ACCEPTED'),'recorded: NO','recorded: YES');check(r,'unresolved GATED obligation affects')
def test_pending_feed_missing_item():
    r=pending();r[0]=re.sub(r'(?m)^\| UI-01 \| Choose the bounded option\?[^\n]*\n','',r[0]);check(r,'does not surface every open gated item')
def test_pending_feed_missing_options():mutation(pending(),0,'| Choose option A, B, uncertain or stop |','| <options> |','Current Checkpoint Feed lacks options / answer format')
def test_pending_feed_missing_recommendation():mutation(pending(),0,'| No safe recommendation until owner decision |','|  |','Current Checkpoint Feed lacks recommended baseline')
def test_later_close_gate_does_not_block_entry():check(records(affected='close',assignment='_hirmos/session/SESSION_SCOPE.md'))
def test_later_completion_gate_does_not_block_entry():check(records(affected='implementation completion'))
def test_later_gate_now_at_close_readiness_blocks():check(records(stage='close_ready',boundary='close readiness',affected='close'),'unresolved GATED obligation affects')
def test_mixed_gate_not_later_only():check(records(affected='close (before material edit)'),'unresolved GATED obligation affects')
def test_contradictory_detail_boundary_cannot_defer_gate():mutation(records(affected='close'),0,'- Affected lifecycle boundary: close','- Affected lifecycle boundary: pre-edit admission','detail and inventory affected boundaries disagree')
def test_disjoint_IU_only_passes():check(records(affected='IU-02 execution',assignment='_hirmos/session/implementation-units/IU-01.md'))
def test_affected_IU_blocks():check(records(affected='IU-01 execution',assignment='_hirmos/session/implementation-units/IU-01.md'),'unresolved GATED obligation affects')
def test_IU_gate_cannot_be_ignored_by_no_IU_assignment():check(records(affected='IU-02 execution',assignment='_hirmos/session/SESSION_SCOPE.md'),'unresolved GATED obligation affects')
def test_non_gating_carried_requires_revalidation():mutation(records(item_class='NON_GATING',status='CARRIED'),0,'- Revalidation point: before the affected boundary.','- Revalidation point: TBD','lacks a recorded revalidation point')
def test_technical_review_open_requires_revalidation():mutation(records(item_class='TECHNICAL_REVIEW'),0,'- Revalidation point: before the affected boundary.','- Revalidation point:','lacks a recorded revalidation point')
def test_carried_and_technical_open_can_continue():
    check(records(item_class='NON_GATING',status='CARRIED',affected='implementation completion'));check(records(item_class='TECHNICAL_REVIEW',affected='implementation completion'))
def test_history_preserves_old_blocking_disposition_during_carry():
    r=records(item_class='NON_GATING',status='CARRIED',affected='implementation completion');r[0]=replace(r[0],'| 1 | UI-01 | CARRIED | fixture owner | sequence 1 | fixture evidence | current disposition |','| 1 | UI-01 | BLOCKING_UNRESOLVED | fixture owner | sequence 1 | prior evidence | previously blocked |\n| 2 | UI-01 | CARRIED | fixture owner | sequence 2 | current evidence | reclassified with authority |');check(r)
def test_ambiguous_clear_does_not_approve():mutation(records(item=False),0,'Last direct review result: CLEAR','Last direct review result: CLEAR (blocked)','ambiguous')
def test_ambiguous_not_blocked_does_not_approve():mutation(records(item=False),0,'Blocking status: NOT_BLOCKED','Blocking status: NOT_BLOCKED / BLOCKED','unfilled')
def test_ambiguous_classification_rejects():mutation(records(item_class='NON_GATING',status='CARRIED'),0,'| NON_GATING | user |','| NON_GATING / GATED | user |','ambiguous inventory classification')
def test_stale_review_pass_rejects():mutation(records(item=False),0,'Last direct review boundary: Pass 2','Last direct review boundary: Pass 1','different Continue pass')
def test_missing_ledger_review_rejects():
    r=records(item=False);r[1]=r[1].split('## Unresolved Register Direct Review Log')[0];check(r,'missing current ledger')
def test_fenced_review_is_not_evidence():
    r=records(item=False);r[1]=replace(r[1],'## Unresolved Register Direct Review Log','```markdown\n## Unresolved Register Direct Review Log')+'\n```';check(r,'missing current ledger')
def test_wrong_ledger_gate_count_rejects():mutation(records(affected='close'),1,'| NOT_BLOCKED | 1 | 0 | 0 |','| NOT_BLOCKED | 0 | 0 | 0 |','ledger direct review gated count contradicts')
def test_stale_resolved_view_rejects():mutation(records(status='RESOLVED',item_class='RESOLVED'),0,'- Current status: RESOLVED','- Current status: OPEN','detail status contradicts')
def test_no_resolution_history_rejects():mutation(records(status='RESOLVED',item_class='RESOLVED'),0,'| 1 | UI-01 | RESOLVED |','| 1 | UI-01 | OPENED |','RESOLVED without matching resolution history')
def test_truthful_blocked_state_not_authorization():
    r=records(blocked=True);r[3]['status']='blocked';check(r)
def test_delivery_scope_not_reshaped_by_session_reader():
    r=records();r[3]['session_focus']='delivery_baseline';check(r)


def full_control(root, affected):
    write_active_state(root,'2026-07-06-001',timestamp='2026-07-06T00:00:00Z',stage='implementation',continuation_pass=1)
    write_scope(root,accepted=True,no_iu_rationale='One bounded product fixture edit.')
    write_material_edit(root,baseline_accepted=True)
    rec=records(affected=affected,number=1)
    ledger=root/'session/SESSION_LEDGER.md';body=ledger.read_text();body=body.split('## Unresolved Register Direct Review Log')[0]+ '## Unresolved Register Direct Review Log'+rec[1].split('## Unresolved Register Direct Review Log')[1];ledger.write_text(body)
    (root/'session/unresolved-items.md').write_text(rec[0])


def test_full_validator_later_gate_passes():
    with clean_session_fixture('hirmos-i3a-') as root:
        full_control(root,'close');res=run_validator(root);assert res.returncode==0,res.stdout

def test_full_validator_current_gate_rejects():
    with clean_session_fixture('hirmos-i3a-') as root:
        full_control(root,'pre-edit admission');res=run_validator(root);assert res.returncode==1 and 'unresolved GATED obligation affects pre-edit admission' in res.stdout,res.stdout


def test_full_validator_stale_close_label_cannot_bypass_entry():
    with clean_session_fixture('hirmos-i3a-') as root:
        full_control(root,'pre-edit admission')
        p=root/'session/unresolved-items.md';text=p.read_text()
        text=replace(text,'Last direct review boundary: Pass 1 pre-edit admission','Last direct review boundary: Pass 1 close readiness')
        text=replace(text,'| 1 | UI-01 | OPENED | fixture owner | sequence 1 | fixture evidence | current disposition |','| 1 | UI-01 | BLOCKING_UNRESOLVED | fixture owner | sequence 1 | fixture evidence | historical blocker |\n| 2 | UI-01 | OPENED | fixture owner | sequence 2 | fixture evidence | still pending |')
        p.write_text(text);res=run_validator(root)
        assert res.returncode==1 and 'unresolved-items active boundary: current direct review' in res.stdout,res.stdout


def test_ledger_accepted_close_cannot_hide_open_gated_item():
    from test_unresolved_close_concordance import write_final_close_session, register_text, FINAL_CONTROLS
    with clean_session_fixture('hirmos-i3a-') as root:
        write_final_close_session(root)
        p=root/'session/SESSION_SCOPE.md';p.write_text(replace(p.read_text(),'- Verdict: ACCEPTED','- Verdict: PENDING'))
        ledger=root/'session/SESSION_LEDGER.md';ledger.write_text(ledger.read_text()+'\n## Close Command Output Summary\n- Close result: CLOSED_ACCEPTED\n')
        text=register_text(root,[('UI-01','GATED','OPEN','OPEN')],[(1,'UI-01','OPENED','HIRMOS')],{**FINAL_CONTROLS,'Gated item count':'1','Resolved item count this session':'0'})
        (root/'session/unresolved-items.md').write_text(text)
        result=run_validator(root)
        assert result.returncode==1 and 'unresolved GATED obligation prevents accepted close' in result.stdout,result.stdout


def test_checkpoint_contract_preserved():
    session=(CHECKPOINTS/'SESSION_BASELINE_CHECKPOINT_OUTPUT.md').read_text();start=(CHECKPOINTS/'START_CHECKPOINT_OUTPUT.md').read_text();iu=(CHECKPOINTS/'IU_PLAN_CHECKPOINT_OUTPUT.md').read_text();delivery=(CHECKPOINTS/'DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md').read_text()
    for body in (session,delivery):
        for heading in ('Decisions needing your action','Assumptions HIRMOS will carry unless changed','Technical decisions available for review'):
            assert heading in body,heading
        for field in ('Recommendation:','Why this matters:','Options / answer format:','What happens after you answer:','Assumption:','Why it is safe enough for now:','Risk:','Revalidation point:','Decision / assumption:','Where to inspect:','How to challenge or change it:'):
            assert field in body,field
    assert 'The selected focus-specific template is the sole publication authority' in start
    assert '```text' not in start  # selector must not contain competing publication blocks
    for text,focus in ((session,'session'),(delivery,'delivery')):
        assert f'If there are no gated {focus} decisions requiring user input' in text
        assert 'explicitly adopt the surfaced recommendation' in text
        assert 'Ask for technical review summary' in text
        assert 'Reply exactly: Stop / do not continue' in text
    for phrase in ('Current Checkpoint Feed','Decisions needing your action','Assumptions HIRMOS will carry unless changed','Technical decisions available for review'):
        assert phrase in iu,phrase
    for phrase in ('No gated session decisions are blocking this baseline.','No material non-gating session assumptions need user review at this checkpoint.','No material technical-review session items need review at this checkpoint.'):
        assert phrase in session,phrase



# R7a: a truthful pending baseline is not a blocked unresolved register.
def r7a_pending_note():
    r=records(stage='implementation_readiness', accepted=False, item=False, boundary='Session Baseline', number=3)
    r[2]=replace(r[2], 'authority recorded: NO', 'authority recorded: PENDING')
    r[1]=replace(r[1], '| NOT_BLOCKED |', '| NOT_BLOCKED by unresolved items. Session Baseline acceptance pending. |')
    return r

def test_r7a_pending_baseline_note():check(r7a_pending_note())
def test_r7a_note_not_after_acceptance():
    r=r7a_pending_note();r[2]=r[2].replace('UNDER_BASELINE_REVIEW','ACCEPTED').replace('recorded: PENDING','recorded: YES');check(r,'latest ledger direct review contradicts')
def test_r7a_note_cannot_hide_conflict():
    mutation(r7a_pending_note(),1,'acceptance pending. |','acceptance pending. BLOCKED |','latest ledger direct review contradicts')
def test_r7a_note_stale_review():
    mutation(r7a_pending_note(),1,'Pass 3 Session Baseline','Pass 2 Session Baseline','different Continue pass')

if __name__=='__main__':raise SystemExit(run_cases(globals(),'I3a active unresolved-item and checkpoint contract fixtures'))
