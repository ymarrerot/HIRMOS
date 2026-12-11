#!/usr/bin/env python3
"""Focused fixtures for PROD-L8.32R installed-project fixture isolation and residual status hygiene."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _fixture_support import assert_rejected, run_cases, run_validator

HERE = Path(__file__).resolve().parent
HIRMOS = HERE.parent


def make_installed_copy() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix='hirmos-l832r-'))
    project = tmp / 'project'
    dst = project / '_hirmos'
    project.mkdir(parents=True, exist_ok=True)
    shutil.copytree(HIRMOS, dst, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store'))
    return dst


def write_completed_delivery(root: Path, *, roadmap_status: bool = False, parent_status: str | None = None, phase_progress_ledger: bool = False) -> None:
    delivery_root = root / 'system' / 'delivery'
    delivery = delivery_root / 'menugen-mvp'
    phase_dir = delivery / 'phases'
    phase_dir.mkdir(parents=True, exist_ok=True)
    delivery_root.mkdir(parents=True, exist_ok=True)
    plan_prefix = 'Roadmap status: ACTIVE\n' if roadmap_status else 'Roadmap posture: derived\n'
    (delivery_root / 'DELIVERY_PLAN.md').write_text(
        '# Delivery Plan\n\n'
        + plan_prefix
        + '\n## Delivery Index\n\n| Delivery ID | Name | Status | Scope file |\n|---|---|---|---|\n| menugen-mvp | MenuGen | completed | _hirmos/system/delivery/menugen-mvp/DELIVERY_SCOPE.md |\n| PHASE-01 | MenuGen phase | ACCEPTED | _hirmos/system/delivery/menugen-mvp/phases/PHASE-01.md |\n'
    )
    # Explicit reviewed empty register for this synthetic completed delivery.
    (delivery / 'unresolved-items.md').write_text('# Delivery Unresolved Items\n\n## Current Checkpoint Feed\n\n### Gated delivery items\n\nNone.\n\n### Non-gating delivery assumptions\n\nNone.\n\n### Technical-review delivery items\n\nNone.\n\n## Delivery Baseline Disposition\n\n| Item ID | Classification | Decision / disposition | Reflected in delivery authority? | Evidence / pointer |\n|---|---|---|---|---|\n\n## Phase / Session Inheritance\n\n| Item ID | Affects phase/session | Required inheritance action | Session unresolved item needed? | Status |\n|---|---|---|---|---|\n')
    (delivery / 'DELIVERY_SCOPE.md').write_text(
        '# Delivery Scope\n\nAuthority status: BASELINED\n\nClose result: ACCEPTED\n\n| Requirement ID | Name | Priority | Coverage |\n|---|---|---|---|\n| FR-001 | Upload | MUST | PHASE-01 |\n'
    )
    parent_line = f'Parent delivery status: {parent_status}\n' if parent_status else 'Parent delivery status source: derived from roadmap/register and current-state pointers\n'
    progress = '## Phase Progress Ledger\n\n- stale narrative row\n' if phase_progress_ledger else '## Phase Progress Pointer Index\n\n| Session/archive | Scope/result pointer | Evidence pointer | Remaining-work pointer | Status impact |\n|---|---|---|---|---|\n| archive | scope | evidence | none | accepted |\n'
    (phase_dir / 'PHASE-01.md').write_text(
        '# Phase Scope\n\nLifecycle status: ACCEPTED\n'
        + parent_line
        + '\n'
        + progress
        + '\n## Phase Review Gate\n\n'
        + '- Actual final codebase reviewed: YES\n'
        + '- Scope coverage result: PASS\n'
        + '- Runtime evidence level: LOCAL_RUNTIME_VERIFIED\n'
        + '- Production evidence level: NOT_CLAIMED\n'
        + '- Final phase review result: PASS\n'
        + '- Why this result is honest: synthetic fixture has accepted phase evidence.\n'
        + '- What is not claimed: production readiness.\n'
    )
    css = root / 'system' / 'accepted-state' / 'CURRENT_SYSTEM_STATE.md'
    css.parent.mkdir(parents=True, exist_ok=True)
    if css.exists():
        css.write_text(css.read_text(errors='ignore') + '\nLatest accepted delivery: menugen-mvp complete\n')
    else:
        css.write_text('# Current System State\n\nLatest accepted delivery: menugen-mvp complete\n')


def test_q_fixture_isolation_inside_installed_project_passes() -> subprocess.CompletedProcess[str]:
    root = make_installed_copy()
    try:
        # Add unrelated generated state that used to contaminate the Q fixture when
        # the fixture was run from an installed project instead of the clean package.
        write_completed_delivery(root, roadmap_status=True, parent_status='ACTIVE', phase_progress_ledger=True)
        expected_q = root.resolve() / 'tools/test_l832q_delivery_concordance.py'
        result = subprocess.run(
            [sys.executable, str(expected_q)],
            cwd=root.parent, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180,
        )
        assert result.returncode == 0, result.stdout
        actual_q = Path(result.args[-1]).resolve()
        assert actual_q == expected_q, f'Nested Q ran {actual_q}, expected installed-project copy {expected_q}'
        print(result.stdout, end='')
        return result
    finally:
        shutil.rmtree(root.parent.parent, ignore_errors=True)


def test_roadmap_status_field_fails() -> None:
    root = make_installed_copy()
    try:
        write_completed_delivery(root, roadmap_status=True)
        result = run_validator(root)
        assert_rejected(
            result,
            'PROD-L8.32R generated DELIVERY_PLAN.md recreates top-level Roadmap status field; roadmap posture must '
            'be derived',
        )
    finally:
        shutil.rmtree(root.parent.parent, ignore_errors=True)


def test_parent_delivery_status_field_fails() -> None:
    root = make_installed_copy()
    try:
        write_completed_delivery(root, parent_status='DRAFT')
        result = run_validator(root)
        assert_rejected(
            result,
            'PROD-L8.32R phase contains writable Parent delivery status field; use derived source pointer instead: '
            'system/delivery/menugen-mvp/phases/PHASE-01.md',
        )
    finally:
        shutil.rmtree(root.parent.parent, ignore_errors=True)


def test_phase_progress_ledger_heading_fails() -> None:
    root = make_installed_copy()
    try:
        write_completed_delivery(root, phase_progress_ledger=True)
        result = run_validator(root)
        assert_rejected(
            result,
            'PROD-L8.32R phase recreates narrative Phase Progress Ledger; use Phase Progress Pointer Index: '
            'system/delivery/menugen-mvp/phases/PHASE-01.md',
        )
    finally:
        shutil.rmtree(root.parent.parent, ignore_errors=True)


def test_finder_metadata_is_advisory() -> None:
    root = make_installed_copy()
    try:
        clean = run_validator(root)
        assert clean.returncode == 0, clean.stdout
        assert 'NOTICE: Finder metadata' not in clean.stdout, clean.stdout

        for entry in (root.parent / '.DS_Store', root / 'inputs/__MACOSX'):
            if entry.name == '__MACOSX':
                entry.mkdir()
            else:
                entry.write_text('Finder metadata fixture')
            result = run_validator(root)
            assert result.returncode == 0, result.stdout
            relative = entry.relative_to(root.parent)
            assert f'NOTICE: Finder metadata present: {relative}. Exclude it from packages.' in result.stdout.splitlines()
            if entry.is_dir():
                entry.rmdir()
            else:
                entry.unlink()
    finally:
        shutil.rmtree(root.parent.parent, ignore_errors=True)


def test_finder_metadata_does_not_hide_governance_failure() -> None:
    root = make_installed_copy()
    try:
        (root.parent / '.DS_Store').write_text('Finder metadata fixture')
        write_completed_delivery(root, roadmap_status=True)
        result = run_validator(root)
        assert_rejected(result, 'PROD-L8.32R generated DELIVERY_PLAN.md recreates top-level Roadmap status field; roadmap posture must be derived')
        assert 'NOTICE: Finder metadata present: .DS_Store. Exclude it from packages.' in result.stdout.splitlines()
    finally:
        shutil.rmtree(root.parent.parent, ignore_errors=True)


def test_completed_project_readme_boilerplate_fails() -> None:
    root = make_installed_copy()
    try:
        write_completed_delivery(root)
        (root.parent / 'README.md').write_text('This is a Next.js project bootstrapped with create-next-app.\n')
        result = run_validator(root)
        assert_rejected(
            result,
            'PROD-L8.32R completed generated project still has create-next-app boilerplate README; close must '
            'produce a project handoff README or mark README cleanup unresolved',
        )
    finally:
        shutil.rmtree(root.parent.parent, ignore_errors=True)


def main(process_results: list[subprocess.CompletedProcess] | None = None) -> int:
    return run_cases(
        globals(), 'PROD-L8.32R installed-project fixture isolation and residual status hygiene fixtures',
        process_results=process_results,
    )


if __name__ == '__main__':
    raise SystemExit(main())
