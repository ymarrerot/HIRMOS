#!/usr/bin/env python3
"""Focused fixtures for PROD-L8.33G carry-forward lifecycle consolidation."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _fixture_support import assert_rejected, fixture_cli_path, replace_text, run_cases, run_validator

HERE = Path(__file__).resolve().parent
HIRMOS = HERE.parent
ROOT = HIRMOS.parent.parent
CLI = fixture_cli_path(ROOT)


def assert_contains(path: Path, phrase: str) -> None:
    assert path.exists(), f'missing {path}'
    body = path.read_text(errors='ignore')
    assert phrase in body, f'{path} missing {phrase!r}'


def copy_hirmos(prefix: str) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix=prefix))
    shutil.copytree(HIRMOS, tmp / '_hirmos', ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store'))
    return tmp


def test_carry_forward_template_owns_active_and_resolved_lifecycle() -> None:
    cf = HIRMOS / 'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md'
    for phrase in [
        'single accepted-state authority',
        'Active Carry-Forward Register',
        'Resolved Carry-Forward Register',
        'CF-YYYYMMDD-NNN',
        'source_ref',
        'Removal / Resolution Concordance Rule',
        'Accepted-State Maintenance Flow',
    ]:
        assert_contains(cf, phrase)


def test_command_surfaces_define_existing_command_flow_not_new_command() -> None:
    for rel, phrases in {
        'core/commands/start.md': ['ACCEPTED_STATE_MAINTENANCE', 'CARRY_FORWARD_RESOLUTION', 'must not edit product/source files'],
        'core/commands/continue.md': ['accepted-state-only write boundary', 'Resolved Carry-Forward Register', 'Do not mutate historical archives'],
        'core/commands/status.md': ['Status Blocked By Carry-Forward Concordance Conflict', 'matching resolved carry-forward row', 'recommend exactly one next command'],
        'core/commands/close.md': ['Carry-Forward Attention block', 'CF-YYYYMMDD-NNN', 'later resolution uses the existing command flow'],
    }.items():
        path = HIRMOS / rel
        for phrase in phrases:
            assert_contains(path, phrase)


def test_cursor_projection_contains_carry_forward_lifecycle_rules() -> None:
    project = copy_hirmos('hirmos-l833g-cursor-')
    try:
        result = subprocess.run(['node', str(CLI), 'init', str(project), '--integration', 'cursor', '--offline'], cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        assert result.returncode == 0, result.stdout
        assert_contains(project / '.cursor/rules/hirmos.mdc', 'Carry-forward lifecycle is consolidated in `CARRY_FORWARD.md`')
        assert_contains(project / '.cursor/commands/hirmos-status.md', 'Carry-forward concordance')
        assert_contains(project / '.cursor/skills/hirmos-close/SKILL.md', 'Carry-Forward Attention')
        assert_contains(project / '.cursor/skills/hirmos-start/SKILL.md', 'ACCEPTED_STATE_MAINTENANCE')
        assert not (project / '.cursor/skills/hirmos/SKILL.md').exists(), 'must not generate broad HIRMOS skill'
    finally:
        shutil.rmtree(project, ignore_errors=True)


def test_validator_rejects_missing_carry_forward_lifecycle_rule() -> None:
    project = copy_hirmos('hirmos-l833g-validator-')
    try:
        root = project / '_hirmos'
        replace_text(root / 'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md', 'Removal / Resolution Concordance Rule', 'Removal Rule')
        assert_rejected(
            run_validator(root),
            'PROD-L8.33G core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md missing carry-forward lifecycle phrase: Removal / Resolution Concordance Rule',
        )
    finally:
        shutil.rmtree(project, ignore_errors=True)


def test_validator_rejects_missing_close_attention_block() -> None:
    project = copy_hirmos('hirmos-l833g-close-')
    try:
        root = project / '_hirmos'
        replace_text(root / 'core/commands/close.md', 'Carry-Forward Attention block', 'Carry-Forward Review block', all_matches=True)
        assert_rejected(
            run_validator(root),
            'PROD-L8.33G core/commands/close.md missing carry-forward lifecycle phrase: Carry-Forward Attention block',
        )
    finally:
        shutil.rmtree(project, ignore_errors=True)


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'PROD-L8.33G focused fixtures'))
