"""Helpers for the standalone framework regression fixtures."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


def run_cases(
    namespace: dict, title: str, *, process_results: list[subprocess.CompletedProcess] | None = None,
) -> int:
    if not __debug__:
        print('FAIL: Python assertions are disabled. Run without -O or PYTHONOPTIMIZE.', file=sys.stderr)
        return 2

    cases = [
        case for name, case in namespace.items()
        if name.startswith(('test_', 'check_')) and getattr(case, '__module__', None) == namespace['__name__']
        and callable(case)
    ]
    if not cases:
        print(f'FAIL: {title}: no module-local test_ or check_ cases found')
        return 1

    failures = 0
    for case in cases:
        try:
            result = case()
        except Exception as exc:
            failures += 1
            print(f'FAIL: {case.__name__}: {exc}')
        else:
            if process_results is not None and isinstance(result, subprocess.CompletedProcess):
                process_results.append(result)
            print(f'PASS: {case.__name__}')
    outcome = 'FAIL' if failures else 'PASS'
    print(f'{outcome}: {title} ({len(cases) - failures}/{len(cases)})')
    return int(failures > 0)


def fixture_cli_path(workspace: Path) -> Path:
    supplied = os.environ.get('HIRMOS_TEST_CLI')
    return Path(supplied).resolve() if supplied is not None else workspace / 'tools/cli/dist/index.js'


def run_validator(root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(root / 'tools/validate.py'), *arguments],
        cwd=root.parent,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=30,
    )


def assert_rejected(result: subprocess.CompletedProcess[str], diagnostic: str) -> None:
    if result.returncode != 1 or f'FAIL: {diagnostic}' not in result.stdout.splitlines():
        raise AssertionError(
            f'Expected validator exit 1 with FAIL: {diagnostic}; '
            f'got exit {result.returncode}:\n{result.stdout}'
        )


def replace_text(path: Path, old: str, new: str, *, all_matches: bool = False) -> None:
    body = path.read_text()
    matches = body.count(old)
    if old == new or matches == 0 or (matches != 1 and not all_matches):
        raise AssertionError(f'{path}: cannot replace {old!r} ({matches} matches)')
    path.write_text(body.replace(old, new))


@contextmanager
def clean_session_fixture(prefix: str) -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix=prefix) as directory:
        root = Path(directory) / '_hirmos'
        shutil.copytree(
            Path(__file__).resolve().parents[1], root,
            ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store'),
        )
        for relative in ('session', 'system/history'):
            path = root / relative
            if path.exists():
                shutil.rmtree(path)
        for relative in ('session', 'session/bootstrap', 'session/implementation-units', 'system/history/sessions'):
            path = root / relative
            path.mkdir(parents=True, exist_ok=True)
            (path / '.gitkeep').touch()
        shutil.copyfile(root / 'core/templates/session/SESSION_STATE.json', root / 'session/SESSION_STATE.json')
        yield root


def write_active_state(root: Path, session_id: str, *, timestamp: str, stage: str, continuation_pass: int) -> None:
    from test_validator_regressions import _l831a_full_bootstrap

    session = root / 'session'
    state_path = session / 'SESSION_STATE.json'
    state = json.loads(state_path.read_text())
    state.update(
        status='active',
        session_id=session_id,
        session_focus='single_session',
        lifecycle_stage=stage,
        active_authority='_hirmos/session/SESSION_SCOPE.md',
        continuation_pass=continuation_pass,
        allowed_next_commands=['hirmos continue', 'hirmos status'],
        recommended_next_command='hirmos continue',
        created_at=timestamp,
        updated_at=timestamp,
    )
    state_path.write_text(json.dumps(state, indent=2) + '\n')
    (session / 'bootstrap/BOOTSTRAP_REPORT.md').write_text(_l831a_full_bootstrap())
    shutil.copyfile(root / 'core/templates/session/unresolved-items.md', session / 'unresolved-items.md')


def write_empty_unresolved_review_fixture(root: Path, *, boundary=None) -> None:
    """Construct a synthetic reviewed, zero-item boundary for other-control tests.

    The caller chooses to construct or refresh its fixture, never the validator.
    This must not be called after a deliberate unresolved-record mutation.
    """
    import re
    session = root / 'session'
    state = json.loads((session / 'SESSION_STATE.json').read_text())
    stage = state['lifecycle_stage']
    if boundary is None:
        label = {'implementation_readiness': 'baseline review', 'implementation': 'pre-edit admission',
                 'implementation_complete': 'implementation completion', 'close_ready': 'close readiness'}.get(stage, 'baseline review')
        boundary = f'Pass {state["continuation_pass"]} {label}'
    text = (root / 'core/templates/session/unresolved-items.md').read_text()
    controls = {'Direct review required before every lifecycle boundary': 'YES', 'Last direct review boundary': boundary,
                'Last direct review result': 'CLEAR', 'Blocking status': 'NOT_BLOCKED', 'Gated item count': '0',
                'Non-gating item count': '0', 'Technical-review item count': '0', 'Resolved item count this session': '0'}
    for name, value in controls.items():
        text, count = re.subn(rf'(?m)^- {re.escape(name)}:.*$', f'- {name}: {value}', text)
        assert count == 1, name
    # Use the shipped template's explicit empty tables; omit the placeholder
    # detail block, since no item was found. Keep the named feed and actual review.
    text = re.sub(r'(?m)^### `<ITEM-ID>`[^\n]*\n[\s\S]*?(?=^## )', '', text)
    # Explicit synthetic producer outcomes, never inferred from an empty register.
    rows = [('understand-system-state', 'Understand System State'), ('session-scope', 'Design')]
    if stage in ('implementation', 'implementation_complete', 'close_ready'):
        rows.append(('fixture implementation assessment', 'Implementation'))
    if stage == 'close_ready':
        rows.append(('fixture close preparation', 'Update System State'))
    header = '| Contribution ID | Producer | Lifecycle stage | Source artifact/evidence | Outcome | Candidate items or none/not-applicable/blocker statement | Producer completeness rationale |'
    lines = text.splitlines(keepends=True)
    at = next(i for i, line in enumerate(lines) if line.startswith(header)) + 2
    lines[at:at] = [f'| PC-{n:02d} | {producer} | {lifecycle} | synthetic fixture assessment | NONE_FOUND | none | No other material item in fixture. |\n' for n, (producer, lifecycle) in enumerate(rows, 1)]
    text = ''.join(lines)
    (session / 'unresolved-items.md').write_text(text)
    ledger = session / 'SESSION_LEDGER.md'
    body = ledger.read_text() if ledger.exists() else '# Session Ledger\n'
    body = re.sub(r'(?m)^## Unresolved Register Direct Review Log\s*\n[\s\S]*?(?=^## |\Z)', '', body)
    ledger.write_text(body + f'''

## Unresolved Register Direct Review Log

| Boundary | Register reviewed directly? | Blocking status | Gated count | Non-gating count | Technical-review count | Evidence pointer |
|---|---|---|---|---|---|---|
| {boundary} | YES | NOT_BLOCKED | 0 | 0 | 0 | `unresolved-items.md` (synthetic fixture) |
''')
