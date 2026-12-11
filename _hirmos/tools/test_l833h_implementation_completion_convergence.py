#!/usr/bin/env python3
"""Focused fixtures for PROD-L8.33H implementation completion convergence."""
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


def test_core_requires_same_pass_implementation_completion_convergence() -> None:
    for rel, phrases in {
        'core/authority/INTERACTION_POSTURE.md': [
            'Same-stage convergence and pause minimality',
            'It must not stop merely because project-file edits or IU execution finished',
            'Pause only when the next safe step depends on meaningful user-owned input',
        ],
        'core/commands/continue.md': [
            'PROD-L8.33H Implementation Completion Convergence',
            'authorization gate, not a mandatory terminal pause',
            'recommend `hirmos close`',
            'Recovery rule for a bare `hirmos continue`',
        ],
        'core/protocol/COMMAND_STATE_MACHINE.md': [
            'Implementation completion convergence rule',
            'two planned user pauses before execution',
            'Purposeful continue rendering',
        ],
        'extensions/implementation-agent/entrypoints/default.md': [
            'Same-pass implementation convergence',
            'Model-owned review is not by itself a user-owned pause',
        ],
        'extensions/implementation-agent/capabilities/session-implementation-review/entrypoints/default.md': [
            'Invocation timing',
            'does not require a separate user request',
        ],
    }.items():
        for phrase in phrases:
            assert_contains(HIRMOS / rel, phrase)


def test_user_docs_preserve_two_planned_pauses_and_conditional_extra_pause() -> None:
    assert_contains(HIRMOS / 'docs/1-use-hirmos/getting-started/quickstart.md', 'two planned pauses before execution')
    assert_contains(HIRMOS / 'docs/1-use-hirmos/getting-started/quickstart.md', 'An extra pause is warranted only when the review needs user-owned evidence/decision')
    assert_contains(HIRMOS / 'docs/1-use-hirmos/getting-started/commands.md', 'A third `hirmos continue` pause is conditional')
    assert_contains(HIRMOS / 'docs/1-use-hirmos/examples/delivery-baseline-and-phase-session.md', 'A separate pre-close `hirmos continue` is not a routine third pause')


def test_cursor_projection_contains_completion_convergence_rule() -> None:
    project = copy_hirmos('hirmos-l833h-cursor-')
    try:
        result = subprocess.run(
            ['node', str(CLI), 'init', str(project), '--integration', 'cursor', '--offline'],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        assert result.returncode == 0, result.stdout
        assert_contains(project / '.cursor/commands/hirmos-continue.md', 'Implementation completion convergence')
        assert_contains(project / '.cursor/commands/hirmos-continue.md', 'recommend `hirmos close`')
        assert_contains(project / '.cursor/skills/hirmos-continue/SKILL.md', 'infer close-preparation / implementation-completion review')
    finally:
        shutil.rmtree(project, ignore_errors=True)


def test_validator_rejects_missing_convergence_rule() -> None:
    project = copy_hirmos('hirmos-l833h-validator-')
    try:
        root = project / '_hirmos'
        replace_text(root / 'core/commands/continue.md', 'PROD-L8.33H Implementation Completion Convergence', 'Implementation Completion')
        assert_rejected(
            run_validator(root),
            'PROD-L8.33H core/commands/continue.md missing implementation convergence phrase: PROD-L8.33H Implementation Completion Convergence',
        )
    finally:
        shutil.rmtree(project, ignore_errors=True)


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'PROD-L8.33H focused fixtures'))
