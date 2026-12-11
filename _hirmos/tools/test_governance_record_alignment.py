#!/usr/bin/env python3
"""I2: canonical entry table owns its verdict; legacy mirrors are not required."""
from pathlib import Path
import json
import subprocess
import sys
from _fixture_support import clean_session_fixture, run_cases, run_validator, replace_text
from test_l833a_continue_integration_gate import write_authorized_iu_entry, MATERIAL_EDIT
from test_l832k_iu_gate_record import assert_passes, assert_fails_with

TITLE = '## PROD-L8.32K Runtime Boundary Validation Record\n'
HEADER = ('| Boundary | Command file used | Active gate validator result | IU_EXECUTION_AUTHORIZED present? | Material project-file edits before authorization | Transition claim allowed? | Evidence pointer |\n'
          '|---|---|---|---|---|---|---|\n')
ROW = '| IU execution, Continue Pass 3 | `_hirmos/core/commands/continue.md` | PASS | YES | NO | YES | entry-validator.log |\n'
DIAGNOSTIC = 'PROD-L8.32K lifecycle/material transition claim without active gate validator PASS'

def ledger(root):
    return root / 'session/SESSION_LEDGER.md'

def control(root, *, legacy=False):
    write_authorized_iu_entry(root)
    path = ledger(root)
    text = path.read_text()
    if not legacy:
        text = text.replace('Active gate validator result: PASS\n', '').replace('- Material project/source edits: YES', '- Continue pass: 3\n- Material project/source edits: YES')
    # Preserve the original prospective/edit evidence; add only the owned table.
    # Strip any empty bullet left by the old scalar form.
    text = text.replace('\n- \n', '\n')
    at = text.index('## PROD-L8.24 Pre-Execution Ledger Enforcement')
    path.write_text(text[:at]+TITLE+HEADER+ROW+'\n'+text[at:])

def test_table_only_pass():
    with clean_session_fixture('hirmos-i2-') as root:
        control(root)
        assert_passes(run_validator(root))

def test_equivalent_table_verdict_and_reordered_columns():
    with clean_session_fixture('hirmos-i2-') as root:
        control(root)
        replace_text(ledger(root), HEADER+ROW, HEADER.replace('Boundary | Command file used','Command file used | Boundary')+ROW.replace('IU execution, Continue Pass 3 | `_hirmos/core/commands/continue.md`','`_hirmos/core/commands/continue.md` | IU execution, Continue Pass 3').replace('| PASS |','| `PASS` |'))
        assert_passes(run_validator(root))

def mutation(old,new,*,legacy=False):
    with clean_session_fixture('hirmos-i2-') as root:
        control(root,legacy=legacy)
        replace_text(ledger(root),old,new)
        assert_fails_with(run_validator(root),DIAGNOSTIC)

def test_failed_table_cannot_be_overridden_by_scalar():
    mutation(ROW,ROW.replace('| PASS |','| BLOCKED |'),legacy=True)

def test_unfilled_table_status():
    mutation(ROW,ROW.replace('| PASS |','| PASS / BLOCKED |'))

def test_wrong_pass_cannot_use_legacy_scalar():
    mutation(ROW,ROW.replace('Pass 3','Pass 2'),legacy=True)

def test_planning_pass_not_execution_entry():
    mutation(ROW,ROW.replace('IU execution','IU planning'))

def test_completion_pass_not_execution_entry():
    mutation(ROW,ROW.replace('IU execution','implementation completion'))

def test_missing_entry_evidence():
    mutation(ROW,ROW.replace('entry-validator.log','TBD'))

def test_wrong_command():
    mutation(ROW,ROW.replace('/continue.md','/start.md'))

def test_transition_not_allowed():
    mutation(ROW,ROW.replace('| NO | YES |','| NO | NO |'))

def test_missing_authorization_at_entry():
    mutation(ROW,ROW.replace('| PASS | YES |','| PASS | NO |'))

def test_early_edits_recorded():
    mutation(ROW,ROW.replace('| YES | NO | YES |','| YES | YES | YES |'))

def test_fenced_entry_table_does_not_grant_pass():
    mutation(TITLE+HEADER+ROW,TITLE+'```markdown\n'+HEADER+ROW+'```\n')

def test_latest_relevant_entry_failure_holds():
    mutation(ROW,ROW+ROW.replace('| PASS |','| FAIL |'))

def test_historical_failure_preserved_with_successful_same_pass_recheck():
    with clean_session_fixture('hirmos-i2-') as root:
        control(root)
        replace_text(ledger(root),ROW,ROW.replace('| PASS |','| FAIL |')+ROW)
        assert_passes(run_validator(root))

if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'I2 gate interpretation and owned runtime entry fixtures'))
