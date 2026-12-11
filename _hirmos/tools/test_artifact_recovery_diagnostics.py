#!/usr/bin/env python3
"""I4: diagnostic precision, read-only validation, and bounded representation examples.

These are synthetic records, not a model exercising recovery or human approval.
The tests themselves make the explicit scratch changes; the validator never does.
"""
import hashlib
from pathlib import Path
import stat
import subprocess
import sys

from _fixture_support import clean_session_fixture, replace_text, run_cases
from test_l832x_continue_pass_delta import write_active_fixture
from test_governance_record_alignment import control, ROW, ledger
from test_unresolved_obligation_coverage import verified_revalidation
from governance_records import _unresolved_coverage_problems
from test_delivery_close_disposition import FEED, STATIC, cli_case

PASS_TYPES = ('ACCEPTANCE_ONLY', 'VALIDATION_ONLY', 'CORRECTIVE_PASS')
SEP = '|---:|---|---|---|---|---|---|---|---|'
SHORT_SEP = '|---:|---|---|---|---|---|---|---|'


def inventory(root):
    return {p.relative_to(root).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), stat.S_IMODE(p.stat().st_mode))
            for p in root.rglob('*') if p.is_file()}


def check(root, expected, *diagnostics):
    before = inventory(root.parent)
    result = subprocess.run([sys.executable, '-I', '-B', str(root/'tools/validate.py')], cwd=root.parent,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
    assert inventory(root.parent) == before, 'validation changed the scratch project'
    assert result.returncode == expected, result.stdout
    for message in diagnostics:
        assert message in result.stdout, (message, result.stdout)
    return result


def test_separator_only_recovery():
    with clean_session_fixture('hirmos-i4-') as root:
        write_active_fixture(root, PASS_TYPES)
        path = ledger(root)
        original = inventory(root.parent)
        check(root, 0)
        replace_text(path, SEP, SHORT_SEP)
        failed = path.read_bytes()
        check(root, 1, 'Continuation Pass Register', 'actual 8, expected 9')
        assert path.read_bytes() == failed
        replace_text(path, SHORT_SEP, SEP)
        assert inventory(root.parent) == original
        check(root, 0)


def test_separator_repair_does_not_recover_missing_authority():
    with clean_session_fixture('hirmos-i4-') as root:
        write_active_fixture(root, PASS_TYPES)
        path = ledger(root)
        row = next(x for x in path.read_text().splitlines(keepends=True) if x.startswith('| 2 | hirmos continue |'))
        path.write_text(path.read_text().replace(row, ''))
        replace_text(path, SEP, SHORT_SEP)
        check(root, 1, 'Continuation Pass Register')
        replace_text(path, SHORT_SEP, SEP)
        check(root, 1, 'FACT: session/SESSION_LEDGER.md Continuation Pass Register', 'expected unique ascending continue passes 1..3; recorded [1, 3]')


def test_equivalent_valid_representation_needs_no_repair():
    with clean_session_fixture('hirmos-i4-') as root:
        write_active_fixture(root, PASS_TYPES)
        replace_text(ledger(root), '| 2 | hirmos continue |', '\n| 2 | `hirmos continue` |')
        check(root, 0)


def test_ambiguous_cells_are_not_guessed():
    with clean_session_fixture('hirmos-i4-') as root:
        write_active_fixture(root, PASS_TYPES)
        path = ledger(root)
        row = next(x for x in path.read_text().splitlines(keepends=True) if x.startswith('| 2 | hirmos continue |'))
        path.write_text(path.read_text().replace(row, row.rstrip()+' extra cell |\n'))
        check(root, 1, 'unreadable Pass row or ambiguous cells', '10 data cell(s), 9 named columns', 'do not guess')


def test_runtime_entry_lists_actual_owners_and_all_mismatches():
    with clean_session_fixture('hirmos-i4-') as root:
        control(root)
        invalid = ROW.replace('/continue.md','/start.md').replace('| PASS | YES | NO | YES |','| PASS | NO | YES | NO |').replace('entry-validator.log','TBD')
        replace_text(ledger(root), ROW, invalid)
        check(root, 1, 'owner session/SESSION_LEDGER.md', 'FACT: Continue pass 3',
              "command file used: actual '_hirmos/core/commands/start.md', expected '_hirmos/core/commands/continue.md'",
              "iu_execution_authorized present?: actual 'NO', expected 'YES'",
              "material project-file edits before authorization: actual 'YES', expected 'NO'",
              "transition claim allowed?: actual 'NO', expected YES", 'evidence pointer: missing/placeholder/negative')


def test_actual_failed_gate_is_not_a_format_problem():
    with clean_session_fixture('hirmos-i4-') as root:
        control(root)
        replace_text(ledger(root), ROW, ROW.replace('| PASS |', '| BLOCKED |'))
        check(root, 1, "Active gate validator result is not PASS: 'BLOCKED'", 'FACT: Continue pass 3', 'never replace the failed result')


def test_independent_review_count_points_to_owning_field():
    with clean_session_fixture('hirmos-i4-') as root:
        write_active_fixture(root, PASS_TYPES)
        replace_text(ledger(root), '| NOT_BLOCKED | 0 | 0 | 0 |', '| NOT_BLOCKED | 0 | 0 | 1 |')
        check(root, 1, 'FACT: SESSION_LEDGER.md / Unresolved Register Direct Review Log / technical-review count',
              "actual '1'; expected 0 from unresolved-items.md / Inventory Summary", 'reconcile actual review, not just its count')


def test_partial_revalidation_names_actual_result_and_bound_evidence():
    register, log, scope, state, _ = verified_revalidation()
    register = register.replace('PASS — Disposition History Seq 2','PARTIAL — Disposition History Seq 2')
    result = _unresolved_coverage_problems(register, log, scope, state)
    assert any('item UI-01: due revalidation' in p and 'actual verdict PARTIAL' in p and
               'Downstream Revalidation History / Result and Disposition History' in p and
               'current Continue pass 2' in p and 'matching disposition True' in p for p in result), result


def test_static_delivery_instructions_still_cannot_supply_facts():
    cli_case(FEED+STATIC, 'FACT: unresolved-items.md / Delivery Baseline Disposition / Decision / disposition and Evidence / pointer')


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'I4 artifact recovery and diagnostic controls'))
