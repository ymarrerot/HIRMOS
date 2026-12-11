#!/usr/bin/env python3
"""I5-R4/R5: owned bootstrap evidence and active candidate navigation.

Exercise the actual installed validator. Helpers construct synthetic project
facts only; no validation repair, user authority or runtime action is inferred.
"""
from contextlib import contextmanager
from pathlib import Path
import json
import re
import shutil
from _fixture_support import clean_session_fixture, run_validator, run_cases
from test_validator_regressions import (
    _l831a_full_bootstrap, mutate_delivery_baseline_without_session_scope_passes,
    mutate_shipped_bootstrap_and_scope_pass, write_ready_session_navigation_fixture,
    mutate_phase_session_baseline_fresh_ledger_passes,
)
from test_delivery_roadmap_boundaries import ROADMAP, D1, D2

REPORT = 'session/bootstrap/BOOTSTRAP_REPORT.md'
CSS = 'system/accepted-state/CURRENT_SYSTEM_STATE.md'
PLAN = 'system/delivery/DELIVERY_PLAN.md'
STATE = 'session/SESSION_STATE.json'
LEDGER = 'session/SESSION_LEDGER.md'
BASE = '_hirmos/system/delivery/'
SCOPE = BASE+'alpha/DELIVERY_SCOPE.md'
REGISTER = BASE+'alpha/unresolved-items.md'


@contextmanager
def isolated_fixture(prefix):
    with clean_session_fixture(prefix) as root:
        delivery = root/'system/delivery'
        shutil.rmtree(delivery,ignore_errors=True)
        delivery.mkdir(parents=True)
        (delivery/'.gitkeep').touch()
        shutil.copyfile(root/'core/templates/system/CURRENT_SYSTEM_STATE.md', root/CSS)
        yield root


def boot_case(change, want=None):
    with isolated_fixture('hirmos-r4-') as root:
        mutate_shipped_bootstrap_and_scope_pass(root)
        p = root / REPORT
        p.write_text(change(p.read_text()))
        res = run_validator(root)
        assert res.returncode == (0 if want is None else 1), res.stdout
        if want:
            assert want in res.stdout, res.stdout


def test_negated_preamble():
    boot_case(lambda s: s.replace('Write fresh answers from durable sources.', 'Do not use chat memory. Write fresh answers from durable sources.', 1))


def test_explanatory_answer():
    boot_case(lambda s: s.replace('Fixture answer.', 'Chat memory is prohibited. Read the current source; same as previous session is not a sufficient answer.',1))


def test_pending_is_substantive_answer():
    boot_case(lambda s: s.replace('Fixture answer.', '`PENDING` and `BLOCKED` prevent readiness claims.',1))


def test_fenced_example():
    boot_case(lambda s: s+'\n## Examples\n```text\nAnswer: See prior session.\nSource: chat memory\n```\n')


def test_archived_bootstrap_restriction():
    boot_case(lambda s: s.replace('Write fresh answers from durable sources.', 'Do not cite `_hirmos/system/history/sessions/old/bootstrap/BOOTSTRAP_REPORT.md` as an answer source.',1))


def test_durable_archived_project_fact():
    boot_case(lambda s: s.replace('- Source: _hirmos/core/bootstrap.md\n- Answer basis: ANSWERED_FROM_CORE_PROTOCOLS','- Source: _hirmos/system/history/sessions/old/SESSION_SCOPE.md\n- Answer basis: ANSWERED_FROM_ARCHIVED_PROJECT_HISTORY',1))


def test_legacy_bare_blocks():
    boot_case(lambda s: _l831a_full_bootstrap().split('## Bootstrap Discipline Answers\n\n',1)[1])


def test_numbered_and_bold_field_forms():
    boot_case(lambda s: re.sub(r'(?m)^Q(\d+)\. ', r'\1. ', s).replace('- Answer:', '- **Answer:**').replace('- Source:', '- **Source:**').replace('- Answer basis:', '- **Answer basis:**'))


def test_question_headings():
    boot_case(lambda s: re.sub(r'(?m)^Q(\d+)\. ', r'### Q\1. ', s))


def test_actual_substitute_answer():
    boot_case(lambda s: s.replace('Fixture answer.', 'See prior session.',1), 'forbidden memory/prior-bootstrap shortcut')


def test_actual_memory_source():
    boot_case(lambda s: s.replace('- Source: _hirmos/core/bootstrap.md','- Source: chat memory',1),'forbidden memory/prior-bootstrap shortcut')


def test_actual_archived_bootstrap_source():
    boot_case(lambda s: s.replace('- Source: _hirmos/core/bootstrap.md','- Source: `_hirmos/system/history/sessions/old/bootstrap/BOOTSTRAP_REPORT.md`',1),'cites archived bootstrap as answer source')


def test_actual_archived_bootstrap_referral():
    boot_case(lambda s: s.replace('Fixture answer.', 'See `_hirmos/system/history/sessions/old/bootstrap/BOOTSTRAP_REPORT.md`.',1),'cites archived bootstrap as answer source')


def test_retired_basis():
    boot_case(lambda s: s.replace('- Answer basis: ANSWERED_FROM_CORE_PROTOCOLS','- Answer basis: REVALIDATED_FROM_ARCHIVED_BOOTSTRAP',1),'invalid answer basis labels')


def test_ambiguous_basis():
    boot_case(lambda s: s.replace('- Answer basis: ANSWERED_FROM_CORE_PROTOCOLS','- Answer basis: ANSWERED_FROM_CORE_PROTOCOLS / ANSWERED_FROM_CURRENT_ARTIFACTS',1),'invalid answer basis labels')


def test_missing_answer_masked_by_duplicate():
    def change(s):
        s=s.replace('- Answer: Fixture answer.\n','',1)
        p=s.index('\nQ2.');return s[:p]+s[p:].replace('- Answer: Fixture answer.','- Answer: Fixture answer.\n- Answer: Duplicate.',1)
    boot_case(change,'Q1 does not include Answer/Source/Answer basis')


def test_empty_answer():
    boot_case(lambda s:s.replace('- Answer: Fixture answer.','- Answer:',1),'Q1 does not include Answer/Source/Answer basis')


def test_empty_source():
    boot_case(lambda s:s.replace('- Source: _hirmos/core/bootstrap.md','- Source:',1),'Q1 does not include Answer/Source/Answer basis')


def test_duplicate_source():
    boot_case(lambda s:s.replace('- Source: _hirmos/core/bootstrap.md','- Source: _hirmos/core/bootstrap.md\n- Source: _hirmos/AGENTS.md',1),'Q1 does not include Answer/Source/Answer basis')


def test_duplicate_basis():
    boot_case(lambda s:s.replace('- Answer basis: ANSWERED_FROM_CORE_PROTOCOLS','- Answer basis: ANSWERED_FROM_CORE_PROTOCOLS\n- Answer basis: ANSWERED_FROM_CORE_PROTOCOLS',1),'Q1 does not include Answer/Source/Answer basis')


def test_duplicate_question():
    boot_case(lambda s:s.replace('\nQ2.','\nQ1.',1),'Q1 duplicate question blocks')


def test_fenced_answer_does_not_fill_question():
    boot_case(lambda s:s.replace('- Answer: Fixture answer.','```text\n- Answer: Fixture answer.\n```',1),'Q1 does not include Answer/Source/Answer basis')


def test_other_owner_does_not_fill_question():
    boot_case(lambda s:s.replace('- Answer: Fixture answer.\n','',1)+'\n## Other record\n- Answer: Fixture answer.\n','Q1 does not include Answer/Source/Answer basis')


def navigation(root, values):
    p=root/CSS;before,rest=p.read_text().split('## 2. Current Governance Context',1);context,after=rest.split('## 3. Accepted-State Navigation',1)
    for key,value in values.items():
        line='' if value is None else f'| {key} | {value} | Synthetic fixture |'
        context,n=re.subn(r'(?m)^\| '+re.escape(key)+r' \|[^\n]*$',line,context);assert n==1,key
    p.write_text(before+'## 2. Current Governance Context'+context+'## 3. Accepted-State Navigation'+after)


def ready(root):
    mutate_delivery_baseline_without_session_scope_passes(root)
    (root/'system/delivery/fixture-delivery').rename(root/'system/delivery/alpha')
    (root/'system/delivery/alpha/DELIVERY_SCOPE.md').write_text(D1)
    (root/'system/delivery/beta').mkdir();(root/'system/delivery/beta/DELIVERY_SCOPE.md').write_text(D2)
    (root/PLAN).write_text(ROADMAP)
    for rel in (STATE,LEDGER,CSS):
        p=root/rel;p.write_text(p.read_text().replace('fixture-delivery','alpha'))


def nav_case(change=lambda r:None,want=None):
    with isolated_fixture('hirmos-r5-') as root:
        ready(root); change(root);res=run_validator(root)
        assert res.returncode==(0 if want is None else 1),res.stdout
        if want:assert want in res.stdout,res.stdout


def test_candidate_recommended_only():nav_case()

def test_legacy_active_named_candidate():
    nav_case(lambda r:navigation(r,{'Delivery governance active':'YES','Active delivery ID':'alpha','Active delivery scope':f'`{SCOPE}`'}))


def test_explicitly_unaccepted_notes():
    nav_case(lambda r:navigation(r,{'Delivery governance active':'PROPOSED (unaccepted)','Active delivery ID':'none (candidate `alpha` under baseline review, not active)','Active delivery scope':f'none (scope under review: `{SCOPE}`)','Next recommended delivery':'alpha (pending baseline acceptance)'}))


def test_equivalent_unaccepted_notes():
    nav_case(lambda r:navigation(r,{'Active delivery ID':'none (not yet adopted)','Active delivery scope':f'none (proposal: `{SCOPE}`)','Next recommended delivery':'`alpha` (not accepted)'}))


def test_ready_stale_seed():
    nav_case(lambda r:shutil.copyfile(r/'core/templates/system/CURRENT_SYSTEM_STATE.md',r/CSS),'active delivery navigation FACT:')


def test_other_planned_candidate():
    nav_case(lambda r:navigation(r,{'Next recommended delivery':'beta','Next recommended delivery scope':f'{BASE}beta/DELIVERY_SCOPE.md'}),'next recommended delivery does not identify selected candidate')


def test_other_active_named_candidate():
    nav_case(lambda r:navigation(r,{'Active delivery ID':'beta','Active delivery scope':f'{BASE}beta/DELIVERY_SCOPE.md'}),'active delivery ID contradicts selected candidate')


def test_wrong_unaccepted_candidate_note():
    nav_case(lambda r:navigation(r,{'Active delivery ID':'none (candidate `beta` under baseline review)'}),'active delivery ID contradicts selected candidate')


def test_missing_roadmap_row():
    nav_case(lambda r:navigation(r,{'Delivery roadmap':None}),'missing delivery roadmap row')


def test_prose_cannot_supply_roadmap():
    def change(r):
        navigation(r,{'Delivery roadmap':'none'});p=r/CSS;p.write_text(p.read_text()+'\nExample: `_hirmos/system/delivery/DELIVERY_PLAN.md`\n')
    nav_case(change,'delivery roadmap does not identify the selected authority')


def test_wrong_register():
    nav_case(lambda r:navigation(r,{'Delivery unresolved register':BASE+'beta/unresolved-items.md'}),'delivery unresolved register does not identify the selected authority')


def test_duplicate_navigation_row():
    def change(r):
        p=r/CSS;s=p.read_text();line=next(l for l in s.splitlines() if l.startswith('| Delivery roadmap |'));p.write_text(s.replace(line,line+'\n'+line,1))
    nav_case(change,'duplicate delivery roadmap row')


def test_multiple_scope_pointers():
    nav_case(lambda r:navigation(r,{'Next recommended delivery scope':f'`{SCOPE}` / `{BASE}beta/DELIVERY_SCOPE.md`'}),'next recommended delivery scope does not identify the selected authority')


def test_stale_next_command():
    nav_case(lambda r:navigation(r,{'Next governed command':'`hirmos start`'}),'next governed command disagrees with machine recommendation')


def test_ambiguous_next_command():
    nav_case(lambda r:navigation(r,{'Next governed command':'`hirmos continue` or `hirmos status`'}),'next governed command disagrees with machine recommendation')


def test_wrong_ledger_selected_authority():
    def change(r):
        p=r/LEDGER;p.write_text(p.read_text().replace('Active authority: '+SCOPE,'Active authority: '+BASE+'beta/DELIVERY_SCOPE.md'))
    nav_case(change,'active authority disagrees with selected candidate')


def test_no_phase_adoption_yet():
    nav_case(lambda r:navigation(r,{'Active phase':BASE+'alpha/phases/PHASE-01.md'}),'active phase must be unset before phase/session adoption')


def test_draft_not_ready_does_not_require_checkpoint_navigation():
    def change(r):
        p=r/'system/delivery/alpha/DELIVERY_SCOPE.md';p.write_text(p.read_text().replace('READY_FOR_BASELINE_REVIEW','PROPOSED'))
        p=r/PLAN;p.write_text(p.read_text().replace('READY_FOR_BASELINE_REVIEW','PROPOSED'))
        p=r/LEDGER;p.write_text(p.read_text().replace('Checkpoint: Delivery Baseline — Review or Change','Draft still being prepared.'))
        shutil.copyfile(r/'core/templates/system/CURRENT_SYSTEM_STATE.md',r/CSS)
    nav_case(change)


def test_prior_ledger_authority_is_not_current():
    def change(r):
        p=r/LEDGER;p.write_text(p.read_text()+'\n## Historical note\nActive authority: '+BASE+'beta/DELIVERY_SCOPE.md\n')
    nav_case(change)


def test_duplicate_governance_owner():
    def change(r):
        p=r/CSS;s=p.read_text();section=s.split('## 2. Current Governance Context',1)[1].split('## 3. Accepted-State Navigation',1)[0]
        p.write_text(s+'\n## Current Governance Context\n'+section)
    nav_case(change,'Current Governance Context requires one owning table')


def test_blocked_state_not_ready_checkpoint():
    def change(r):
        p=r/STATE;s=json.loads(p.read_text());s.update(status='blocked',lifecycle_stage='blocked',blocking_reason='Awaiting evidence for draft',recommended_next_command='hirmos continue');p.write_text(json.dumps(s))
        p=r/'system/delivery/alpha/DELIVERY_SCOPE.md';p.write_text(p.read_text().replace('READY_FOR_BASELINE_REVIEW','PROPOSED'))
        p=r/PLAN;p.write_text(p.read_text().replace('READY_FOR_BASELINE_REVIEW','PROPOSED'))
        p=r/LEDGER;p.write_text(p.read_text().replace('Checkpoint: Delivery Baseline — Review or Change','Draft blocked.'))
        shutil.copyfile(r/'core/templates/system/CURRENT_SYSTEM_STATE.md',r/CSS)
    nav_case(change)


def test_idle_control():
    with isolated_fixture('hirmos-r5-idle-') as r:
        res=run_validator(r);assert res.returncode==0,res.stdout


# R5 follow-up: ready session baseline navigation. Synthetic controls are
# separate from the retained live capture replays.
SESSION_SCOPE = '_hirmos/session/SESSION_SCOPE.md'
SESSION_EVIDENCE = '_hirmos/session/EVIDENCE.md'


def session_index(root, change):
    p = root/CSS
    before, rest = p.read_text().split('## 6. Source Artifact Index', 1)
    index, after = rest.split('## 7. Delivery State', 1)
    p.write_text(before+'## 6. Source Artifact Index'+change(index)+'## 7. Delivery State'+after)


def ready_session(root, *, evidence=True, legacy=False):
    # Use distributed seed, not unfilled template choices.
    shutil.copyfile(Path(__file__).resolve().parents[1]/CSS, root/CSS)
    mutate_shipped_bootstrap_and_scope_pass(root)
    p = root/STATE; state = json.loads(p.read_text())
    state.update(session_focus='session_baseline', active_authority=SESSION_SCOPE)
    p.write_text(json.dumps(state))
    if evidence:
        (root/'session/EVIDENCE.md').write_text('# Evidence\n\nSynthetic baseline observation.\n')
    write_ready_session_navigation_fixture(root)
    if legacy:
        def legacy_rows(index):
            rows = ['| Source artifact | Owns | Current pointer status | Notes |', '|---|---|---|---|',
                    f'| `{SESSION_SCOPE}` | session scope | ACTIVE | unaccepted |']
            if evidence:
                rows.append(f'| `{SESSION_EVIDENCE}` | session evidence | ACTIVE | observed |')
            return '\n\n'+'\n'.join(rows)+'\n\n'
        session_index(root, legacy_rows)


def session_case(change=lambda r:None, want=None, *, evidence=True, legacy=False):
    with isolated_fixture('hirmos-r5-session-') as root:
        ready_session(root,evidence=evidence,legacy=legacy); change(root);res=run_validator(root)
        assert res.returncode==(0 if want is None else 1),res.stdout
        if want:assert 'FAIL: active session navigation FACT: '+want in res.stdout,res.stdout


def test_session_current_sources():session_case()

def test_session_optional_evidence_absent():session_case(evidence=False)

def test_session_legacy_source_catalogue():session_case(legacy=True)

def test_session_legacy_without_optional_evidence():session_case(legacy=True,evidence=False)

def test_session_stale_index():
    def change(r):
        session_index(r,lambda x:re.sub(r'(?m)^\| (Session Authorities|Evidence Sources) \|[^\n]*$',
            lambda m:f'| {m[1]} | none | idle | none | stale seed |',x))
    session_case(change,'Source Artifact Index: session authorities row does not identify')


def test_session_missing_scope_row():
    session_case(lambda r:session_index(r,lambda x:re.sub(r'(?m)^\| Session Authorities \|[^\n]*\n','',x)),
                 'Source Artifact Index: requires one current source row for '+SESSION_SCOPE)


def test_session_current_scope_wrong_identity():
    session_case(lambda r:session_index(r,lambda x:x.replace('| Session Authorities | fixture-delivery-001 |','| Session Authorities | other-session |')),
                 'Source Artifact Index: '+SESSION_SCOPE+' identity disagrees')


def test_session_current_scope_wrong_status():
    session_case(lambda r:session_index(r,lambda x:x.replace('| Session Authorities | fixture-delivery-001 | active |','| Session Authorities | fixture-delivery-001 | idle |')),
                 'Source Artifact Index: '+SESSION_SCOPE+' has non-current pointer status')


def test_session_unaccepted_scope_not_accepted_by_index():
    session_case(lambda r:session_index(r,lambda x:x.replace('| Session Authorities | fixture-delivery-001 | active |','| Session Authorities | fixture-delivery-001 | accepted |')),
                 'Source Artifact Index: '+SESSION_SCOPE+' has non-current pointer status')


def test_session_duplicate_current_scope_row():
    def change(r):
        session_index(r,lambda x:re.sub(r'(?m)^(\| Session Authorities \|[^\n]*$)',r'\1\n\1',x))
    session_case(change,'Source Artifact Index: requires one current source row for '+SESSION_SCOPE+'; found 2')


def test_session_source_in_example_not_authority():
    def change(r):
        def mutate(x):
            line=next(l for l in x.splitlines() if l.startswith('| Session Authorities |'))
            return x.replace(line,'')+'\n```markdown\n'+line+'\n```\n'
        session_index(r,mutate)
    session_case(change,'Source Artifact Index: requires one current source row for '+SESSION_SCOPE)


def test_session_source_in_notes_not_authority():
    session_case(lambda r:session_index(r,lambda x:re.sub(r'(?m)^\| Session Authorities \|[^\n]*$',
        '| Session Authorities | fixture-delivery-001 | active | none | '+SESSION_SCOPE+' |',x)),
        'Source Artifact Index: session authorities row does not identify')


def test_session_missing_evidence_row():
    session_case(lambda r:session_index(r,lambda x:re.sub(r'(?m)^\| Evidence Sources \|[^\n]*\n','',x)),
                 'Source Artifact Index: requires one current source row for '+SESSION_EVIDENCE)


def test_session_nonexistent_evidence_pointer():
    def change(r):
        session_index(r,lambda x:re.sub(r'(?m)^\| Evidence Sources \|[^\n]*$',
            f'| Evidence Sources | fixture-delivery-001 | active | `{SESSION_EVIDENCE}` | invented pointer |',x))
    session_case(change,'Source Artifact Index: missing or invalid local source '+SESSION_EVIDENCE,evidence=False)


def test_session_prior_archive_not_current_substitute():
    def change(r):
        session_index(r,lambda x:x.replace(SESSION_SCOPE,'_hirmos/system/history/sessions/prior/SESSION_SCOPE.md'))
    session_case(change,'Source Artifact Index: archived session authorities row cannot identify the current session')


def test_session_wrong_context_scope():
    session_case(lambda r:navigation(r,{'Active session scope':'none'}),'Current Governance Context: active session scope must identify')


def test_session_wrong_context_register():
    session_case(lambda r:navigation(r,{'Session unresolved register':'none'}),'Current Governance Context: session unresolved register must identify')


def test_session_wrong_context_command():
    session_case(lambda r:navigation(r,{'Next governed command':'hirmos start'}),'Current Governance Context: next governed command disagrees')


def test_session_draft_navigation_not_ready():
    def change(r):
        p=r/STATE;state=json.loads(p.read_text());state['lifecycle_stage']='design';p.write_text(json.dumps(state))
        shutil.copyfile(r/'core/templates/system/CURRENT_SYSTEM_STATE.md',r/CSS)
    session_case(change)


def test_session_phase_baseline_current_sources():
    with clean_session_fixture('hirmos-r5-phase-session-') as r:
        mutate_phase_session_baseline_fresh_ledger_passes(r)
        res=run_validator(r);assert res.returncode==0,res.stdout



# R7b: actual optional Design sources, current vs historical navigation.
SESSION_DESIGN = '_hirmos/session/DESIGN.md'
DESIGN_ROW = f'| Design Sources | fixture-delivery-001 | active | `{SESSION_DESIGN}` | actual design |'


def material_design(root, *, legacy=False):
    (root/'session/DESIGN.md').write_text('# Design\n\nSynthetic material design authority.\n')
    if legacy:
        session_index(root, lambda text:text.rstrip()+f'\n| `{SESSION_DESIGN}` | Design | ACTIVE | actual |\n\n')
    else:
        session_index(root,lambda text:re.sub(r'(?m)^\| Design Sources \|[^\n]*$',DESIGN_ROW,text))


def design_case(change=lambda r:None, want=None, *, legacy=False):
    def setup(r):
        material_design(r,legacy=legacy);change(r)
    session_case(setup,want,legacy=legacy)


def test_r7b_current_design():design_case()
def test_r7b_legacy_design_catalogue():design_case(legacy=True)
def test_r7b_design_missing():design_case(lambda r:session_index(r,lambda s:s.replace(DESIGN_ROW,'')),'Source Artifact Index: requires one current source row for '+SESSION_DESIGN)
def test_r7b_design_wrong_identity():design_case(lambda r:session_index(r,lambda s:s.replace(DESIGN_ROW,DESIGN_ROW.replace('fixture-delivery-001','previous-session'))),'Source Artifact Index: '+SESSION_DESIGN+' identity disagrees')
def test_r7b_design_wrong_class():design_case(lambda r:session_index(r,lambda s:s.replace(DESIGN_ROW,DESIGN_ROW.replace('Design Sources','Requirement Sources'))),'Source Artifact Index: '+SESSION_DESIGN+' is indexed under the wrong source class')
def test_r7b_design_duplicate():design_case(lambda r:session_index(r,lambda s:s.replace(DESIGN_ROW,DESIGN_ROW+'\n'+DESIGN_ROW)),'Source Artifact Index: requires one current source row for '+SESSION_DESIGN+'; found 2')
def test_r7b_design_not_current():design_case(lambda r:session_index(r,lambda s:s.replace(DESIGN_ROW,DESIGN_ROW.replace('| active |','| archived |'))),'Source Artifact Index: '+SESSION_DESIGN+' has non-current pointer status')
def test_r7b_design_wrong_path():design_case(lambda r:session_index(r,lambda s:s.replace(DESIGN_ROW,DESIGN_ROW.replace(SESSION_DESIGN,'_hirmos/session/OTHER_DESIGN.md'))),'Source Artifact Index: requires one current source row for '+SESSION_DESIGN)
def test_r7b_design_absent_real_pointer():design_case(lambda r:(r/'session/DESIGN.md').unlink(),'Source Artifact Index: missing or invalid local source '+SESSION_DESIGN)
def test_r7b_design_archived_source_not_current():
    design_case(lambda r:session_index(r,lambda s:s.replace(DESIGN_ROW,'| Design Sources | old-session | archived | `_hirmos/system/history/sessions/old-session/DESIGN.md` | historical |')),'Source Artifact Index: requires one current source row for '+SESSION_DESIGN)
def test_r7b_design_distinct_source_pointer():design_case(lambda r:session_index(r,lambda s:s.replace(DESIGN_ROW,DESIGN_ROW.replace(SESSION_DESIGN,SESSION_DESIGN+'` and `_hirmos/session/SESSION_SCOPE.md'))),'Source Artifact Index: '+SESSION_DESIGN+' must be a distinct current source pointer')


if __name__=='__main__':
    raise SystemExit(run_cases(globals(),'I5 bootstrap and active candidate navigation controls'))
