#!/usr/bin/env python3
"""Protect the version-1 request contract, not Runner engineering judgment."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from _fixture_support import clean_session_fixture, run_cases, run_validator
from collaboration_review import prepare, verify_candidate

ROOT = Path(__file__).resolve().parents[1]
BASE = 'extensions/design-agent/capabilities/technical-review/capability.json'
PLAN = 'extensions/implementation-agent/capabilities/implementation-unit-planning/capability.json'
ISOLATED = 'extensions/implementation-agent/capabilities/implementation-execution/capability.json'
AGGREGATE = 'extensions/implementation-agent/capabilities/session-implementation-review/capability.json'


def request(path=BASE, *, command='hirmos start', milestone=None, mode='follow_capability',
            declaration=None, enabled=True, mutate=None):
    with TemporaryDirectory(prefix='hirmos-request-') as d:
        project = Path(d)
        cap = json.loads((ROOT / path).read_text())
        point = cap['collaboration']
        if declaration is not None:
            point['command'] = declaration
        capability = project / 'capability.json'
        capability.write_text(json.dumps(cap))
        subject = project / 'subject.md'
        subject.write_text('Frozen synthetic engineering subject\n')
        event = project / 'event.json'
        event.write_text(json.dumps(dict(command=command, milestone=milestone or point['milestone'],
                                         authority='subject.md', case='synthetic', inputs=['subject.md'])))
        policy = {'collaboration': {'enabled': enabled, 'activities': {point['activity']: mode}}}
        result = prepare(project, policy, capability, event)
        if result['outcome'] == 'prepared':
            assert result['request']['command'] == command
            assert result['request']['required'] == (mode == 'require' or point['participation'] == 'required')
            assert verify_candidate(project, result)['outcome'] == 'current'
            if mutate:
                mutate(project, result)
        return result


def test_baseline_both_actual_commands():
    for command in ('hirmos start', 'hirmos continue'):
        for mode in ('follow_capability', 'require'):
            assert request(command=command, mode=mode)['outcome'] == 'prepared'


def test_legacy_scalar_declarations():
    assert request(declaration='hirmos start')['outcome'] == 'prepared'
    assert request(declaration='hirmos start', command='hirmos continue', mode='require')['outcome'] == 'inline'
    assert request(path=AGGREGATE, command='hirmos continue')['outcome'] == 'prepared'


def test_iu_plan_policy_and_milestone():
    for mode in ('follow_capability', 'require'):
        r = request(path=PLAN, command='hirmos continue', mode=mode)
        assert r['outcome'] == 'prepared' and r['request']['activity'] == 'iu_plan_challenge'
    assert request(path=PLAN, command='hirmos start', mode='require')['outcome'] == 'inline'
    assert request(path=PLAN, command='hirmos continue', milestone='wrong', mode='require')['outcome'] == 'inline'


def test_no_dispatch_routes():
    for path in (BASE, PLAN, AGGREGATE):
        for command in ('hirmos status', 'hirmos close'):
            assert request(path=path, command=command, mode='require')['outcome'] == 'inline'
        assert request(path=path, mode='off')['outcome'] == 'inline'
        assert request(path=path, enabled=False, mode='require')['outcome'] == 'inline'
    # An absent activity must not enable the new activity implicitly.
    assert prepare(ROOT, {}, ROOT / PLAN, Path('/missing-event'))['outcome'] == 'inline'
    assert prepare(ROOT, {'collaboration': {'enabled': True}}, ROOT / PLAN, Path('/missing-event'))['outcome'] == 'inline'


INVALID = ([], ['hirmos start', 'hirmos start'], ['hirmos continue', 'hirmos close'],
           ['hirmos status'], ['hirmos continue', {}], 'hirmos close', 42)


def test_invalid_declarations_fail_before_request():
    for value in INVALID:
        try:
            request(declaration=value)
        except ValueError as exc:
            assert 'command declaration' in str(exc)
        else:
            raise AssertionError(f'accepted malformed declaration {value!r}')


def test_isolated_candidate_still_scalar_continue_only():
    for value in (['hirmos continue'], ['hirmos start', 'hirmos continue'], 'hirmos start'):
        try:
            request(path=ISOLATED, declaration=value, command='hirmos continue', mode='require')
        except ValueError as exc:
            assert 'isolated candidates require' in str(exc)
        else:
            raise AssertionError('widened isolated write authority')


def test_stale_and_tampered_identity():
    def mutate(project, result):
        (project / 'subject.md').write_text('Changed subject\n')
        assert verify_candidate(project, result)['outcome'] == 'stale'
        bad = copy.deepcopy(result)
        bad['request']['command'] = 'hirmos status'
        try:
            verify_candidate(project, bad)
        except ValueError:
            pass
        else:
            raise AssertionError('tampered request accepted')
    request(command='hirmos continue', mode='require', mutate=mutate)


def test_installed_validator_declaration_shape():
    with clean_session_fixture('hirmos-collaboration-manifest-') as root:
        assert run_validator(root).returncode == 0
        p = root / BASE
        original = json.loads(p.read_text())
        for value in INVALID:
            data = copy.deepcopy(original)
            data['collaboration']['command'] = value
            p.write_text(json.dumps(data))
            result = run_validator(root)
            assert result.returncode == 1 and 'invalid collaboration command declaration' in result.stdout, result.stdout
        original['collaboration']['command'] = 'hirmos start'
        p.write_text(json.dumps(original))
        assert run_validator(root).returncode == 0
        p = root / ISOLATED
        data = json.loads(p.read_text())
        data['collaboration']['command'] = ['hirmos continue']
        p.write_text(json.dumps(data))
        result = run_validator(root)
        assert result.returncode == 1 and 'invalid isolated candidate declaration' in result.stdout, result.stdout


if __name__ == '__main__':
    raise SystemExit(run_cases(globals(), 'Collaboration request contract'))
