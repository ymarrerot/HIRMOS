#!/usr/bin/env python3
from datetime import datetime
from pathlib import Path
import hashlib, json, os, sys, re

# Use the installed sibling, including when invoked with Python -I.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from governance_records import (
    _IU_AUTHORIZATION_PASS_TYPE,
    _IU_PASS_TYPES,
    _MD_NOTE_START,
    _MD_TOKEN_END,
    _PRE_EDIT_GATE,
    _baseline_acceptance_pass,
    _bootstrap_answer_problems,
    _delivery_scope_candidates, _delivery_baseline_ready,
    _baseline_gate,
    _baseline_scope_values,
    _start_gate_structure,
    _continuation_register,
    _is_placeholder,
    _iu_files,
    _iu_pass_citations,
    _iu_pass_result_conflict,
    _l832z_has_material_edit_signal,
    _l832z_ledger_has_baseline_acceptance,
    _l832z_scope_has_accepted_baseline,
    _leading_status,
    _leading_token,
    _lightweight_pre_edit_problem,
    _material_first_edit_pass,
    _material_start_evidence,
    _md_content,
    _md_fields,
    _md_plain,
    _md_row_cells,
    _md_section_records,
    _md_sections,
    _md_tables,
    _named_cell,
    _owner_tables,
    _pass_register_problem,
    _session_state_value,
    _evaluate_iu_execution_gate,
    _UNRESOLVED_STATUSES, _UNRESOLVED_CLOSE_DISPOSITION_STATUS,
    _UNRESOLVED_COUNT_CONTROLS, _unresolved_records, _unresolved_known_ids_in,
    _unresolved_item_refs, _unresolved_boundary_problems,
    _unresolved_coverage_problems, _unresolved_transfer_problems, _delivery_unresolved_problems, _delivery_close_problems,
    _delivery_completion_signals, _delivery_has_proposed_requirement_rows, _delivery_roadmap_problems, _delivery_index_rows,
    _phase_status_pointer_problems,
)
sys.path.pop(0)

root = Path(__file__).resolve().parents[1]
VALIDATION_ERRORS = []

def fail(message: str):
    VALIDATION_ERRORS.append(message)
    print('FAIL: ' + message)


# Independent extensions are project-owned, never bundled framework overrides.
# Validate before the broad text scans so malformed paths are not read through links.
def validate_extension_inventory():
    local = root / 'extensions'
    if any(p.name.casefold() == 'local-extensions' for p in root.iterdir()):
        print('FAIL: unsupported two-root development installation')
        sys.exit(1)
    def require(ok, message):
        if not ok:
            raise ValueError(message)
    def ordinary_tree(directory):
        require(not directory.is_symlink() and directory.is_dir(), f'not a regular directory: {directory.name}')
        for child in directory.iterdir():
            require(not child.is_symlink(), f'symlink not allowed: {child.name}')
            if child.is_dir():
                ordinary_tree(child)
            else:
                require(child.is_file(), f'not a regular file: {child.name}')
    def obj(path):
        data = json.loads(path.read_text(encoding='utf-8'))
        require(isinstance(data, dict), f'expected object: {path.name}')
        return data
    def text(value):
        return isinstance(value, str) and bool(value.strip())
    def ident(value):
        return isinstance(value, str) and re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', value) is not None
    def strings(value):
        return isinstance(value, list) and all(text(item) for item in value)
    def entry(directory, manifest, sections):
        points = manifest.get('entrypoints')
        require(isinstance(points, dict) and points == {'default': 'entrypoints/default.md'}, f'invalid entrypoint: {directory.name}')
        body = (directory / 'entrypoints/default.md').read_text(encoding='utf-8')
        require(all(section in body for section in sections), f'incomplete execution contract: {directory.name}')
        require('SHARED_CAPABILITY_CONTROLS.md' in body, f'missing shared controls reference: {directory.name}')
    def collaboration(data, cap):
        if 'collaboration' not in data:
            return
        point = data['collaboration']
        require(isinstance(point, dict) and type(point.get('version')) is int and point['version'] == 1 and point.get('access') in ('read_only', 'isolated_candidate') and point.get('participation') in ('required', 'recommended') and all(text(point.get(k)) for k in ('activity', 'role', 'milestone', 'task')), f'invalid version 1 collaboration declaration: {cap}')
        commands = point.get('command')
        commands = [commands] if isinstance(commands, str) else commands
        require(isinstance(commands, list) and bool(commands) and all(c in ('hirmos start', 'hirmos continue') for c in commands) and len(set(commands)) == len(commands), f'invalid collaboration command declaration: {cap}')
        if point['access'] == 'isolated_candidate':
            require(point['role'] == 'implementation_engineer' and point['command'] == 'hirmos continue' and data.get('lifecycle_stage') == 'implementation', f'invalid isolated candidate declaration: {cap}')
    stages = {'understand_system_state', 'design', 'implementation', 'update_system_state'}
    try:
        ordinary_tree(local)
        core_bundled = {'design-agent', 'implementation-agent', 'system-state-agent'}
        framework = obj(root / 'hirmos.config.json').get('framework', {})
        raw = framework.get('bundled_extensions', sorted(core_bundled))
        require(isinstance(raw, list) and all(ident(i) for i in raw) and len(set(raw)) == len(raw) and core_bundled <= set(raw), 'invalid bundled_extensions inventory')
        directories = {p.name: p for p in local.iterdir() if not (p.name == '.DS_Store' and p.is_file())}
        require(all(ident(name) and p.is_dir() for name, p in directories.items()), 'invalid extension directory')
        require(set(raw) <= directories.keys(), 'missing bundled extension directory')
        require('bundled_extensions' in framework or set(directories) == core_bundled, 'unknown extension ownership in legacy installation')
        capability_ids = {p.parent.name.casefold() for name in core_bundled for p in (local / name).glob('capabilities/*/capability.json')}
        for name, directory in sorted(directories.items()):
            if name in core_bundled:
                for path in (directory / 'capabilities').glob('*/capability.json'):
                    collaboration(obj(path), path.parent.name)
                continue
            manifest = obj(directory / 'extension.json')
            require(manifest.get('id') == name and text(manifest.get('summary')), f'extension identity or summary invalid: {name}')
            lifecycle = manifest.get('lifecycle_stages')
            require(strings(lifecycle) and lifecycle and set(lifecycle) <= stages and len(set(lifecycle)) == len(lifecycle), f'invalid lifecycle stages: {name}')
            caps = manifest.get('capabilities')
            require(isinstance(caps, list) and caps and all(ident(c) for c in caps) and len(set(caps)) == len(caps), f'invalid capability list: {name}')
            require(isinstance(manifest.get('runtime'), dict) and text(manifest['runtime'].get('identity')), f'missing runtime identity: {name}')
            entry(directory, manifest, ['Execution Contract', 'Purpose', 'Produces', 'Terminal States', 'Required behavior'])
            cap_root = directory / 'capabilities'
            actual = {p.name for p in cap_root.iterdir() if p.name != '.DS_Store' or not p.is_file()}
            require(actual == set(caps), f'listed and installed capabilities differ: {name}')
            for cap in caps:
                require(cap not in capability_ids, f'capability ID collision: {cap}')
                capability_ids.add(cap)
                cap_dir = cap_root / cap
                data = obj(cap_dir / 'capability.json')
                require(data.get('id') == cap and data.get('extension') == name and text(data.get('summary')), f'capability identity or summary invalid: {cap}')
                require(data.get('lifecycle_stage') in lifecycle, f'capability lifecycle mismatch: {cap}')
                activation = data.get('activation')
                require(isinstance(activation, dict) and activation.get('default') in ('conditional', 'required', 'optional') and strings(activation.get('triggers')) and activation['triggers'], f'invalid activation: {cap}')
                for field in ('requires_artifacts', 'produces_artifacts', 'execution_controls'):
                    require(strings(data.get(field)), f'invalid {field}: {cap}')
                unresolved = data.get('unresolved_items')
                require(isinstance(unresolved, dict) and type(unresolved.get('producer')) is bool and type(unresolved.get('required_when_material')) is bool, f'invalid unresolved item declaration: {cap}')
                entry(cap_dir, data, ['Execution Contract', 'Purpose', 'Produces', 'Terminal States', 'Activation triggers', 'Required inputs', 'Execution controls contributed', 'Required behavior', 'Canonical interaction posture visibility'])
                require(not (cap_dir / 'entrypoint.md').exists(), f'legacy entrypoint: {cap}')
                collaboration(data, cap)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f'FAIL: extension inventory validation: {exc}')
        sys.exit(1)
    print('PASS: HIRMOS extension inventory validation')


validate_extension_inventory()
if sys.argv[1:] == ['--check-extensions']:
    print('PASS: extension structure only; no lifecycle boundary validation performed')
    sys.exit(0)


def _framework_files():
    """Framework-owned text hygiene scope, not consumer governance validation.

    Update preserves system/, session/, inputs/, project configuration and
    independent extensions. They may legitimately discuss old frameworks or
    product paths. Extension inventory and all actual lifecycle checks are
    separate and still run against the applicable project records.
    """
    framework = json.loads((root / 'hirmos.config.json').read_text()).get('framework', {})
    bundled = set(framework.get('bundled_extensions', ['design-agent', 'implementation-agent', 'system-state-agent']))
    for directory, dirs, files in os.walk(root):
        location = Path(directory)
        rel = location.relative_to(root)
        dirs[:] = [name for name in dirs if name not in {'.git', '__pycache__'}]
        if location == root:
            dirs[:] = [name for name in dirs if name not in {'system', 'session', 'inputs'}]
        elif rel.parts == ('extensions',):
            dirs[:] = [name for name in dirs if name in bundled]
        for name in files:
            if location == root and name == 'hirmos.config.json':
                continue  # mixed project/framework values; validated structurally
            yield location / name


def _delivery_plan_has_pre_acceptance_active_delivery_wording(plan_body: str) -> bool:
    if not re.search(r'READY_FOR_BASELINE_REVIEW|PROPOSED', plan_body, re.I):
        return False
    if re.search(r'^##\s+Active Delivery\s*$', plan_body, re.I | re.M):
        return True
    if re.search(r'^-\s*Active delivery(?: ID| scope)?\s*:', plan_body, re.I | re.M):
        return True
    return False


required = [
    'AGENTS.md',
    'tools/test_validator_regressions.py',
    'tools/test_l831_generated_run_gates.py',
    'tools/test_l833j_bootstrap_front_door.py',
    'tools/fixtures/README.md',
    'README.md',
    'LICENSE',
    'hirmos.config.json',
    'CHANGELOG.md',
    'UPGRADE_GUIDE.md',
    'inputs/README.md',
    'inputs/uploads/README.md',
    'inputs/prototypes/README.md',
    'inputs/references/README.md',
    'core/bootstrap.md',
    'core/authority/LIFECYCLE.md',
    'core/authority/ONBOARDING_PRINCIPLES.md',
    'core/authority/INTERACTION_POSTURE.md',
    'core/authority/ARTIFACT_MODEL.md',
    'core/authority/EXECUTION_CONTROL_GOVERNANCE.md',
    'core/authority/BEYOND_CLEAR_SPECS.md',
    'core/protocol/COMMANDS.md',
    'core/protocol/COMMAND_STATE_MACHINE.md',
    'core/protocol/UNRESOLVED_ITEMS.md',
    'core/protocol/VALIDATION_AND_EVIDENCE.md',
    'core/protocol/CLAIM_RECONCILIATION.md',
    'core/protocol/INSTALLATION_PACKAGING.md',
    'core/protocol/SESSION_ARTIFACTS.md',
    'core/protocol/GOVERNED_CHECKPOINTS.md',
    'core/protocol/CAPABILITY_ROUTING.md',
    'core/protocol/PROJECT_TYPES.md',
    'core/protocol/DELIVERY_GOVERNANCE.md',
    'core/protocol/PHASE_LIFECYCLE.md',
    'core/protocol/STACKS.md',
    'core/protocol/RUNTIME_INTEGRATION_AND_PRODUCTION_READINESS.md',
    'core/protocol/VERTICAL_SLICE_AND_STATUS_UX.md',
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md',
    'core/protocol/CURRENT_SYSTEM_STATE.md',
    'core/protocol/REQUIREMENTS.md',
    'core/templates/session/REQUIREMENTS.md',
    'docs/2-methodology/requirements-and-coverage.md',
    'core/protocol/AUTONOMOUS_TECHNICAL_PROGRESS.md',
    'core/protocol/LOCAL_TECHNICAL_SETUP_AND_ROLE_WORKFLOW_SMOKE_CHECKS.md',
    'core/templates/session/EVIDENCE.md',
    'core/templates/session/EVIDENCE.md',
    'docs/2-methodology/local-technical-setup-and-role-workflow-smoke-checks.md',
    'core/commands/start.md',
    'core/commands/continue.md',
    'core/commands/status.md',
    'core/commands/close.md',
    'core/templates/session/SESSION_LEDGER.md',
    'core/templates/session/SESSION_SCOPE.md',
    'core/templates/session/unresolved-items.md',
    'core/templates/session/implementation-units/IU.md',
    'core/templates/system/CURRENT_SYSTEM_STATE.md',
    'core/templates/system/delivery/DELIVERY_PLAN.md',
    'core/templates/system/delivery/DELIVERY_SCOPE.md',
    'core/templates/system/delivery/unresolved-items.md',
    'core/templates/system/delivery/REQUIREMENTS.md',
    'core/templates/system/delivery/DESIGN.md',
    'core/templates/system/delivery/phases/PHASE.md',
    'core/templates/system/history/sessions/ARCHIVE_MANIFEST.md',
    'core/templates/session/stack-resolution.json',
    'core/templates/session/bootstrap/BOOTSTRAP_REPORT.md',
    'core/templates/checkpoints/START_CHECKPOINT_OUTPUT.md',
    'core/templates/session/DESIGN.md',
    'core/templates/session/EVIDENCE.md',
    'session/SESSION_STATE.json',
    'session/implementation-units/.gitkeep',
    'system/accepted-state/CURRENT_SYSTEM_STATE.md',
    'system/accepted-state/CARRY_FORWARD.md',
    'system/history/sessions/.gitkeep',
    'system/delivery/.gitkeep',
    'docs/README.md',
    'docs/1-use-hirmos/getting-started/installation.md',
    'docs/1-use-hirmos/README.md',
    'docs/1-use-hirmos/getting-started/README.md',
    'docs/1-use-hirmos/getting-started/quickstart.md',
    'docs/1-use-hirmos/getting-started/first-real-run.md',
    'docs/1-use-hirmos/getting-started/commands.md',
    'docs/1-use-hirmos/getting-started/working-with-existing-projects.md',
    'docs/1-use-hirmos/getting-started/multi-session-work.md',
    'docs/2-methodology/README.md',
    'docs/2-methodology/current-state-first.md',
    'docs/2-methodology/unresolved-items.md',
    'docs/2-methodology/evidence-backed-review.md',
    'docs/2-methodology/durable-current-system-state.md',
    'docs/2-methodology/implementation-evidence-and-claim-reconciliation.md',
    'docs/2-methodology/artifact-authority.md',
    'docs/3-extend-contribute/README.md',
    'docs/3-extend-contribute/framework-structure.md',
    'docs/3-extend-contribute/capabilities-and-entrypoints.md',
    'docs/3-extend-contribute/validation.md',
    'docs/reference/README.md',
    'docs/reference/artifact-model.md',
    'docs/reference/cli-reference.md',
    'docs/reference/framework-command-reference.md',
    'docs/reference/integration-tools.md',
    'docs/reference/runtime-surfaces.md',
    'docs/reference/glossary.md',
    'docs/reference/stacks.md',
    'docs/reference/interaction-posture.md',
]
missing = [p for p in required if not (root / p).exists()]
if missing:
    print('FAIL: missing required files:')
    for p in missing:
        print(f'- {p}')
    sys.exit(1)


# CLI init integration-source checks. The terminal CLI depends on this shipped
# registry/templates surface to generate supported AI-tool integration files.
EXPECTED_AGENT_INTEGRATIONS = {'agents','claude','cursor','copilot','codex','opencode','gemini','windsurf','kiro'}
agent_registry_path = root / 'integrations/agent-tools/registry.json'
agent_templates_dir = root / 'integrations/agent-tools/templates'
if not agent_registry_path.exists():
    print('FAIL: missing CLI init integration registry: integrations/agent-tools/registry.json')
    sys.exit(1)
if not agent_templates_dir.is_dir():
    print('FAIL: missing CLI init integration templates directory: integrations/agent-tools/templates')
    sys.exit(1)
try:
    agent_registry = json.loads(agent_registry_path.read_text())
except Exception as exc:
    print(f'FAIL: integration registry is not valid JSON: {exc}')
    sys.exit(1)
actual_integrations = set((agent_registry.get('integrations') or {}).keys())
if actual_integrations != EXPECTED_AGENT_INTEGRATIONS:
    print(f'FAIL: integration registry ids mismatch; expected {sorted(EXPECTED_AGENT_INTEGRATIONS)}, got {sorted(actual_integrations)}')
    sys.exit(1)
managed = agent_registry.get('managed_block') or {}
for integration_id, definition in (agent_registry.get('integrations') or {}).items():
    template_rel = definition.get('template')
    target = definition.get('target')
    mode = definition.get('mode')
    if not template_rel or not target or mode != 'managed_block':
        print(f'FAIL: integration {integration_id} must define target, template, and managed_block mode')
        sys.exit(1)
    template_path = root / 'integrations/agent-tools' / template_rel
    if not template_path.exists():
        print(f'FAIL: integration {integration_id} template missing: integrations/agent-tools/{template_rel}')
        sys.exit(1)
    template_body = template_path.read_text(errors='ignore')
    if managed.get('start') not in template_body or managed.get('end') not in template_body:
        print(f'FAIL: integration {integration_id} template missing managed block markers: {template_rel}')
        sys.exit(1)


# Docs/onboarding checks
readme_body = (root / 'docs/README.md').read_text()
for phrase in ['Use HIRMOS', 'Learn the methodology', 'Extend or contribute', 'Reference']:
    if phrase not in readme_body:
        print(f'FAIL: docs/README.md missing docs lane: {phrase}')
        sys.exit(1)

installed_readme = root / 'README.md'
installed_readme_body = installed_readme.read_text()
onboarding_readme_ok = all(phrase in installed_readme_body for phrase in ['Why HIRMOS exists', 'Simple by default', 'hirmos start', 'Understand System State'])
folder_guide_readme_ok = all(phrase in installed_readme_body for phrase in ['This folder is the HIRMOS framework payload', 'Quick map', 'How this README differs from the root README'])
if not onboarding_readme_ok and not folder_guide_readme_ok:
    print('FAIL: _hirmos/README.md must be either the installed-project onboarding README or the repository _hirmos folder guide')
    sys.exit(1)

for rel, phrases in {
    'docs/1-use-hirmos/getting-started/quickstart.md': ['Bootstrap', 'hirmos start', 'hirmos continue', 'hirmos close'],
    'docs/1-use-hirmos/getting-started/first-real-run.md': ['User Request', 'Understand System State', 'Design', 'Implementation', 'Update System State'],
    'docs/1-use-hirmos/getting-started/working-with-existing-projects.md': ['current-state-first', 'brownfield', 'mixed'],
    'docs/1-use-hirmos/getting-started/multi-session-work.md': ['single-session', 'multi-session', 'DELIVERY_PLAN.md'],
    'docs/2-methodology/current-state-first.md': ['General System State Understanding', 'Focused System State Understanding'],
    'docs/2-methodology/unresolved-items.md': ['continuation-control records', 'Producer Contributions'],
    'docs/reference/artifact-model.md': ['Source inputs', '_hirmos/inputs/', 'inputs/uploads', 'Active session artifacts', 'Accepted system state'],
    'docs/3-extend-contribute/framework-structure.md': ['Public repository surface', 'Framework version metadata', 'Docs vs protocols'],
    'docs/3-extend-contribute/capabilities-and-entrypoints.md': ['Canonical entrypoint surfaces', 'Execution contract'],
    'docs/3-extend-contribute/validation.md': ['Public repository validation', 'Maintainer validation'],
    'docs/reference/cli-reference.md': ['hirmos init [project-path]', '--integration', '--source', '--version', '--offline'],
    'docs/reference/framework-command-reference.md': ['Framework workflow commands', 'hirmos start', 'hirmos continue', 'hirmos close'],
    'docs/reference/integration-tools.md': ['Supported integrations', 'canonical integration registry'],
}.items():
    body = (root / rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: {rel} missing docs phrase: {phrase}')
            sys.exit(1)

design_method = (root/'extensions/design-agent/entrypoints/default.md').read_text(errors='ignore')
for phrase in ['_hirmos/inputs/', '_hirmos/inputs/uploads/', 'raw source material']:
    if phrase not in design_method:
        print(f'FAIL: design-agent default entrypoint missing source-input surface phrase: {phrase}')
        sys.exit(1)

requirements_design_entrypoint = (root/'extensions/design-agent/capabilities/requirements-design/entrypoints/default.md').read_text(errors='ignore')
for phrase in ['_hirmos/inputs/', '_hirmos/inputs/uploads/', 'DESIGN.md source matrix']:
    if phrase not in requirements_design_entrypoint:
        print(f'FAIL: requirements-design entrypoint missing source-input surface phrase: {phrase}')
        sys.exit(1)

cfg = json.loads((root/'hirmos.config.json').read_text())
expected_version = '1.4.0'
if cfg.get('framework',{}).get('version') != expected_version:
    print('FAIL: framework.version must match expected framework version')
    sys.exit(1)

if 'hirmos start' not in (root/'core/protocol/COMMANDS.md').read_text():
    print('FAIL: COMMANDS.md must define hirmos start')
    sys.exit(1)

beyond_clear_specs = (root/'core/authority/BEYOND_CLEAR_SPECS.md').read_text()
for phrase in ['Clear Specs', 'Strict local self-validation', 'Fail closed on material defects', 'Required controls', 'When not to overapply it']:
    if phrase not in beyond_clear_specs:
        print(f'FAIL: BEYOND_CLEAR_SPECS.md missing preserved doctrine phrase: {phrase}')
        sys.exit(1)

# Guard against references to non-shipping development zones in framework prose.
for term in ['_' + 'internal/', '_' + 'workspace/']:
    for path in _framework_files():
        if path.is_file() and path.suffix in {'.md', '.json'}:
            if term in path.read_text(errors='ignore'):
                print(f'FAIL: shipped file references non-shipping path {term!r}: {path.relative_to(root)}')
                sys.exit(1)


# Command execution and control integrity checks.
session_execution = (root/'core/templates/session/SESSION_LEDGER.md').read_text()
for phrase in [
    'Command Resolution',
    'Active Execution Controls',
    'Baseline Control Families',
    'Control Self-Validation',
    'Fail-Closed Conditions',
    'Continuation Boundary Log',
    'Route-Back Records',
    'Readiness Gates',
    'SESSION_SCOPE.md',
    'unresolved-items.md',
    'PENDING',
    'BLOCKED',
]:
    if phrase not in session_execution:
        print(f'FAIL: SESSION_LEDGER.md missing required command/control integrity phrase: {phrase}')
        sys.exit(1)

for cmd in ['start','continue','status','close']:
    p = root/'core/commands'/f'{cmd}.md'
    body = p.read_text()
    for phrase in ['Execution contract', 'Terminal states', 'Required behavior']:
        if phrase.lower() not in body.lower():
            print(f'FAIL: command spec {cmd}.md missing {phrase}')
            sys.exit(1)

if 'Status: core protocol.' not in (root/'core/protocol/COMMANDS.md').read_text():
    print('FAIL: COMMANDS.md protocol status missing')
    sys.exit(1)

command_state_machine = (root/'core/protocol/COMMAND_STATE_MACHINE.md').read_text()
for phrase in [
    'Canonical lifecycle stages',
    'SESSION_STATE.json schema',
    'Command transition matrix',
    'Mandatory start pause rule',
    'Cumulative continue pass model',
    'Exactly-one-next-command rule',
    'Fail-closed command behavior',
]:
    if phrase not in command_state_machine:
        print(f'FAIL: COMMAND_STATE_MACHINE.md missing command-state phrase: {phrase}')
        sys.exit(1)

for rel in ['core/templates/session/SESSION_STATE.json', 'session/SESSION_STATE.json']:
    state_obj = json.loads((root/rel).read_text())
    for field in ['schema_version','status','session_id','lifecycle_stage','continuation_pass','pending_correction','allowed_next_commands','recommended_next_command','blocking_reason','created_at','updated_at']:
        if field not in state_obj:
            print(f'FAIL: {rel} missing SESSION_STATE field: {field}')
            sys.exit(1)
    forbidden_fields = ['session_title', 'active_command', 'last_command']
    for field in forbidden_fields:
        if field in state_obj:
            print(f'FAIL: {rel} contains removed SESSION_STATE field: {field}')
            sys.exit(1)
    if state_obj.get('schema_version') != 'session-state-v1':
        print(f'FAIL: {rel} schema_version must be ')
        sys.exit(1)
    if state_obj.get('status') == 'idle' and state_obj.get('lifecycle_stage') != 'idle':
        print(f'FAIL: {rel} idle status must use lifecycle_stage idle')
        sys.exit(1)
    if state_obj.get('recommended_next_command') not in state_obj.get('allowed_next_commands', []):
        print(f'FAIL: {rel} recommended_next_command must be in allowed_next_commands')
        sys.exit(1)


# command-state semantic enforcement
SUPPORTED_COMMANDS = {'hirmos start', 'hirmos status', 'hirmos continue', 'hirmos close'}
LEGAL_TRANSITIONS = {
    ('idle', 'idle'): {'hirmos start', 'hirmos status'},
    ('active', 'bootstrap'): {'hirmos continue', 'hirmos status'},
    ('active', 'system_state_understanding'): {'hirmos continue', 'hirmos status'},
    ('active', 'session_scope'): {'hirmos continue', 'hirmos status'},
    ('active', 'design'): {'hirmos continue', 'hirmos status'},
    ('active', 'implementation_readiness'): {'hirmos continue', 'hirmos status'},
    ('active', 'implementation'): {'hirmos continue', 'hirmos status'},
    ('active', 'implementation_complete'): {'hirmos close', 'hirmos status', 'hirmos continue'},
    ('active', 'correction_requested'): {'hirmos continue', 'hirmos status'},
    ('active', 'close_ready'): {'hirmos close', 'hirmos status'},
    ('blocked', 'blocked'): {'hirmos status', 'hirmos continue', 'hirmos close'},
}
IDLE_ALLOWED_FILES = {
    Path('.gitkeep'),
    Path('SESSION_STATE.json'),
    Path('bootstrap/.gitkeep'),
    Path('implementation-units/.gitkeep'),
}
ACTIVE_REQUIRED_ROOT_FILES = {
    'SESSION_STATE.json',
    'SESSION_SCOPE.md',
    'SESSION_LEDGER.md',
    'unresolved-items.md',
}
PROHIBITED_SUPPORT_ARTIFACT_NAMES = {
    'archive-manifest.md',
    'claim-reconciliation.md',
    'close-checklist.md',
    'evidence-review.md',
    'implementation-readiness.md',
    'local-runtime-evidence.md',
    'project-context.md',
    'prototype-ingestion.md',
    'request-intake.md',
    'role-workflow-smoke.md',
    'runtime-integration-readiness.md',
    'SESSION_SCOPE.md close verification',
    'session-implementation-review.md',
    'source-materials.md',
    'system-state-update.md',
    'system-state.md',
    'technical-review.md',
}
DEPRECATED_SESSION_SURFACES = {
    'SESSION_SCOPE_CONTRACT.md',
    'SESSION_SCOPE_REVIEW.md',
    'UNRESOLVED_ITEMS.md',
    'IMPLEMENTATION_UNIT_PLAN.md',
    'IMPLEMENTATION_UNIT_REQUEST.md',
    'IMPLEMENTATION_UNIT_EXECUTION.md',
    'IMPLEMENTATION_UNIT_REVIEW.md',
    'RETRY_REQUEST.md',
}

DEPRECATED_REFERENCE_MARKERS = {
    'SESSION_CONTRACT.md',
    'SESSION_CONTRACT',
    'session_contract',
    'SESSION_SCOPE_CONTRACT',
    'SESSION_SCOPE_REVIEW',
    'CURRENT_STATE_INTAKE',
    'WORK_OBJECTIVE_INFERENCE',
    'CURRENT_SYSTEM_UPDATE_PROPOSAL',
    'CURRENT_SYSTEM_UPDATE_APPLICATION',
    'PROVIDER_COMPOSITION_PLAN',
    'DECISION_SCOPE_ASSESSMENT',
    'IMPLEMENTATION_UNIT_PLAN',
    'IMPLEMENTATION_UNIT_REQUEST',
    'IMPLEMENTATION_UNIT_EXECUTION',
    'IMPLEMENTATION_UNIT_REVIEW',
    'RETRY_REQUEST',
    'ACCEPTED_STATE_INDEX',
    'implementation-units.md',
    'hirmos build',
    'build/status/continue/close',
}

DEPRECATED_REFERENCE_EXEMPT_FILES = {
    Path('tools/validate.py'),
    Path('tools/test_validator_regressions.py'),
}


def _validate_no_deprecated_references_outside_tooling():
    text_suffixes = {'.md', '.json', '.yaml', '.yml', '.txt', '.py'}
    for candidate in _framework_files():
        if not candidate.is_file():
            continue
        rel = candidate.relative_to(root)
        if rel in DEPRECATED_REFERENCE_EXEMPT_FILES:
            continue
        if '.git' in rel.parts or '__pycache__' in rel.parts:
            continue
        if candidate.suffix not in text_suffixes:
            continue
        body = candidate.read_text(errors='ignore')
        for marker in DEPRECATED_REFERENCE_MARKERS:
            if marker in body:
                print(f'FAIL: deprecated artifact/command reference {marker!r} found in {rel}')
                sys.exit(1)


def _validate_strict_necessity_support_surface():
    support_template_dir = root / 'core/templates/session/support'
    if support_template_dir.exists():
        print('FAIL: core/templates/session/support must not exist after support directory removal; use core/templates/session/stack-resolution.json for stack routing state')
        sys.exit(1)

    active_support_dir = root / 'session/support'
    if active_support_dir.exists():
        print('FAIL: session/support must not exist after support directory removal; use session/stack-resolution.json when stack routing state is needed')
        sys.exit(1)

    stack_resolution_template = root / 'core/templates/session/stack-resolution.json'
    if not stack_resolution_template.exists():
        print('FAIL: missing root stack-resolution template: core/templates/session/stack-resolution.json')
        sys.exit(1)

    if (root / 'session/stack-resolution.json').exists():
        try:
            json.loads((root / 'session/stack-resolution.json').read_text())
        except json.JSONDecodeError as exc:
            print(f'FAIL: session/stack-resolution.json is not valid JSON: {exc}')
            sys.exit(1)

def _validate_session_state_semantics(state_path: Path, active_session_dir: Path | None = None):
    state_obj = json.loads(state_path.read_text())
    for removed_field in ['session_title', 'active_command', 'last_command']:
        if removed_field in state_obj:
            print(f'FAIL: {state_path.relative_to(root)} contains removed SESSION_STATE field: {removed_field}')
            sys.exit(1)
    status = state_obj.get('status')
    stage = state_obj.get('lifecycle_stage')
    allowed = state_obj.get('allowed_next_commands')
    recommended = state_obj.get('recommended_next_command')
    blocking_reason = state_obj.get('blocking_reason')
    continuation_pass = state_obj.get('continuation_pass')

    if status not in {'idle', 'active', 'blocked'}:
        print(f'FAIL: {state_path.relative_to(root)} status must be idle, active, or blocked')
        sys.exit(1)
    if stage not in {'idle','bootstrap','system_state_understanding','session_scope','design','implementation_readiness','implementation','implementation_complete','correction_requested','close_ready','closed','blocked'}:
        print(f'FAIL: {state_path.relative_to(root)} lifecycle_stage is not canonical: {stage!r}')
        sys.exit(1)
    if not isinstance(allowed, list) or not allowed:
        print(f'FAIL: {state_path.relative_to(root)} allowed_next_commands must be a non-empty list')
        sys.exit(1)
    if any(cmd not in SUPPORTED_COMMANDS for cmd in allowed):
        print(f'FAIL: {state_path.relative_to(root)} allowed_next_commands contains unsupported command: {allowed}')
        sys.exit(1)
    if recommended not in SUPPORTED_COMMANDS:
        print(f'FAIL: {state_path.relative_to(root)} recommended_next_command is not a supported governed command: {recommended!r}')
        sys.exit(1)
    if recommended not in allowed:
        print(f'FAIL: {state_path.relative_to(root)} recommended_next_command must be included in allowed_next_commands')
        sys.exit(1)
    if not isinstance(continuation_pass, int) or continuation_pass < 0:
        print(f'FAIL: {state_path.relative_to(root)} continuation_pass must be a non-negative integer')
        sys.exit(1)

    if status == 'idle':
        if stage != 'idle':
            print(f'FAIL: {state_path.relative_to(root)} idle status must use lifecycle_stage idle')
            sys.exit(1)
        if state_obj.get('session_id') or blocking_reason:
            print(f'FAIL: {state_path.relative_to(root)} idle state must not retain active session identity or blocking_reason')
            sys.exit(1)
        if continuation_pass != 0 or state_obj.get('pending_correction') is not False:
            print(f'FAIL: {state_path.relative_to(root)} idle state must have continuation_pass 0 and pending_correction false')
            sys.exit(1)
    elif status == 'active':
        if stage in {'idle','closed','blocked'}:
            print(f'FAIL: {state_path.relative_to(root)} active status cannot use lifecycle_stage {stage}')
            sys.exit(1)
        if not state_obj.get('session_id'):
            print(f'FAIL: {state_path.relative_to(root)} active state requires session_id')
            sys.exit(1)
    elif status == 'blocked':
        if stage != 'blocked':
            print(f'FAIL: {state_path.relative_to(root)} blocked status must use lifecycle_stage blocked')
            sys.exit(1)
        if not blocking_reason:
            print(f'FAIL: {state_path.relative_to(root)} blocked state requires blocking_reason')
            sys.exit(1)

    legal = LEGAL_TRANSITIONS.get((status, stage))
    if legal is None:
        print(f'FAIL: {state_path.relative_to(root)} illegal status/lifecycle combination: {status}/{stage}')
        sys.exit(1)
    if not set(allowed).issubset(legal):
        print(f'FAIL: {state_path.relative_to(root)} allowed_next_commands {allowed} are illegal for {status}/{stage}; expected subset of {sorted(legal)}')
        sys.exit(1)
    if stage == 'implementation_readiness' and recommended != 'hirmos continue':
        print(f'FAIL: {state_path.relative_to(root)} implementation_readiness must recommend hirmos continue')
        sys.exit(1)
    if stage == 'implementation_complete' and not state_obj.get('pending_correction') and recommended != 'hirmos close':
        print(f'FAIL: {state_path.relative_to(root)} implementation_complete without pending_correction must recommend hirmos close')
        sys.exit(1)

    if active_session_dir is not None and active_session_dir.exists():
        all_files = {p.relative_to(active_session_dir) for p in active_session_dir.rglob('*') if p.is_file()}
        root_files = {p.name for p in active_session_dir.iterdir() if p.is_file()}
        deprecated_present = sorted(DEPRECATED_SESSION_SURFACES.intersection(root_files))
        if deprecated_present:
            print(f'FAIL: deprecated session artifact(s) present: {deprecated_present}')
            sys.exit(1)
        if status == 'idle':
            stale = sorted(str(p) for p in all_files - IDLE_ALLOWED_FILES)
            if stale:
                print('FAIL: idle session contains stale active-session artifacts:')
                for item in stale:
                    print(f'- session/{item}')
                sys.exit(1)
            for required_idle in IDLE_ALLOWED_FILES:
                if not (active_session_dir / required_idle).exists():
                    print(f'FAIL: idle session scaffold missing required sentinel: session/{required_idle}')
                    sys.exit(1)
        elif status == 'active':
            session_focus = state_obj.get('session_focus')
            required_roots = {'SESSION_STATE.json', 'SESSION_LEDGER.md'}
            if session_focus != 'delivery_baseline':
                required_roots.update({'SESSION_SCOPE.md', 'unresolved-items.md'})
            missing_active = sorted(name for name in required_roots if not (active_session_dir/name).exists())
            if missing_active:
                print(f'FAIL: active session missing canonical root artifact(s): {missing_active}')
                sys.exit(1)
            if session_focus == 'delivery_baseline':
                if (active_session_dir/'SESSION_SCOPE.md').exists():
                    print('FAIL: delivery_baseline focus must not create SESSION_SCOPE.md before bounded phase/session scope exists')
                    sys.exit(1)
                if (active_session_dir/'unresolved-items.md').exists():
                    print('FAIL: delivery_baseline focus must store delivery unresolved items under system/delivery/<delivery-id>/unresolved-items.md, not session/unresolved-items.md')
                    sys.exit(1)
                if (active_session_dir/'REQUIREMENTS.md').exists():
                    print('FAIL: delivery_baseline focus must store optional requirements authority under system/delivery/<delivery-id>/REQUIREMENTS.md, not session/REQUIREMENTS.md')
                    sys.exit(1)
                if (active_session_dir/'DESIGN.md').exists():
                    print('FAIL: delivery_baseline focus must store optional design authority under system/delivery/<delivery-id>/DESIGN.md, not session/DESIGN.md')
                    sys.exit(1)

    if state_obj.get('session_focus') == 'delivery_baseline':
        plan_candidate = root / 'system' / 'delivery' / 'DELIVERY_PLAN.md'
        if plan_candidate.exists() and _delivery_plan_has_pre_acceptance_active_delivery_wording(plan_candidate.read_text(errors='ignore')):
            print('FAIL: delivery-baseline delivery wording conflict: READY_FOR_BASELINE_REVIEW/PROPOSED delivery must not be labeled Active Delivery before baseline acceptance')
            sys.exit(1)
            for dirname in ['implementation-units','bootstrap']:
                if not (active_session_dir/dirname).is_dir():
                    print(f'FAIL: active session missing canonical directory: session/{dirname}')
                    sys.exit(1)

_validate_session_state_semantics(root/'core/templates/session/SESSION_STATE.json')
_validate_session_state_semantics(root/'session/SESSION_STATE.json', root/'session')


# delivery governance semantic enforcement
def _read_optional_text(path: Path) -> str:
    return path.read_text(errors='ignore') if path.exists() else ''


def _extract_hirmos_path(body: str, pattern: str) -> str | None:
    match = re.search(pattern, body)
    return match.group(0) if match else None


def _canonicalize_hirmos_path(path_text: str | None) -> Path | None:
    if not path_text:
        return None
    p = path_text.strip().strip('`').lstrip('/')
    if p.startswith('_hirmos/'):
        p = p[len('_hirmos/'):]
    return Path(p)


def _extract_label_value(body: str, label: str) -> str | None:
    patterns = [
        rf'^{re.escape(label)}\s*:\s*([^\n|]+)',
        rf'\|\s*{re.escape(label)}\s*\|\s*([^|\n]+)\|',
    ]
    for pattern in patterns:
        match = re.search(pattern, body, re.I | re.M)
        if match:
            value = match.group(1).strip().strip('`')
            if value:
                return value.split()[0].strip('`').strip()
    return None


def _field_has_concrete_value(body: str, label: str) -> bool:
    pattern = rf'^{re.escape(label)}[^\S\n]*:[^\S\n]*(.+)$'
    for match in re.finditer(pattern, body, re.I | re.M):
        value = match.group(1).strip()
        if value and value.upper() not in {'PENDING','TODO','TBD','UNKNOWN','NOT_ASSESSED'}:
            return True
    # Also allow table rows where the actual-result column is PASS.
    row_pattern = rf'\|\s*[^|]*{re.escape(label)}[^|]*\|[^|]*\|\s*PASS\s*\|'
    return bool(re.search(row_pattern, body, re.I))



def _phase_entry_control_present(body: str, group: str, label: str, *aliases: str) -> bool:
    """Read actual phase-owned controls, not examples or unrelated prose.

    Scalar Markdown fields and the older control/evidence/PASS row are
    equivalent representations. A populated alias is not a second requirement.
    Conflicting or unfilled duplicate values fail rather than override a fact.
    """
    names = (label, *aliases)
    values = []
    # Controls normally live in their named section. Older entry-gate tables
    # may carry the same controls directly in the entry gate.
    for title in (group, 'Phase Entry Gate'):
        sections = _md_sections(body, title)
        if len(sections) > 1:
            return False
        for section in sections:
            direct = re.split(r'(?m)^#{1,6}[ \t]+', section, maxsplit=1)[0]
            for name in names:
                values.extend(_md_fields(direct, name))
            for _header, rows in _md_tables(direct):
                for cells in rows:
                    if cells and _md_plain(cells[0]).casefold() in {name.casefold() for name in names}:
                        if len(cells) < 3 or _md_plain(cells[2]) != 'PASS':
                            return False
                        values.append(cells[1])
    normalized = [_md_plain(value) for value in values]
    return bool(normalized) and len(set(normalized)) == 1 and all(
        not _is_placeholder(value) and value.upper() not in {'NOT_ASSESSED', 'NOT_APPLICABLE', 'NONE', 'N/A', 'PASS', 'YES', 'NO'}
        for value in normalized
    )


def _has_recorded_carry_forward(body: str) -> bool:
    if re.search(r'Carry-forward status\s*:\s*RECORDED', body, re.I):
        return True
    if re.search(r'Carry-forward (delivery obligations|required)\s*:\s*(yes|recorded)', body, re.I):
        return True
    if re.search(r'Carry-forward target\s*:\s*(?!\s*$).+', body, re.I | re.M):
        return True
    # Accept a non-empty table row under a carry-forward section in fixture/docs contexts.
    if re.search(r'\|\s*[^|\s][^|]*\|\s*(OPEN|PARTIAL|BLOCKED|DEFERRED)', body, re.I):
        return True
    return False


def _extract_resulting_phase_status(system_state_update: str, phase_body: str) -> str | None:
    for label in ['Resulting phase lifecycle status', 'New lifecycle status', 'Resulting lifecycle status']:
        value = _extract_label_value(system_state_update, label)
        if value:
            return value
    value = _extract_label_value(phase_body, 'Lifecycle status')
    return value


def _validate_phase_progress_carry_forward(phase_rel: Path, stage: str | None, close_controls: str, session_execution: str, session_review: str) -> None:
    if stage not in {'implementation_complete', 'close_ready'}:
        return
    phase_body = _read_optional_text(root / phase_rel)
    if 'Phase Progress Pointer Index' not in phase_body:
        print('FAIL: phase progress missing Phase Progress Pointer Index in durable phase')
        sys.exit(1)
    if ' Phase Progress / Carry-Forward Record' not in session_execution:
        print('FAIL: phase progress missing carry-forward record in SESSION_LEDGER.md')
        sys.exit(1)
    if ' Phase Progress / Carry-Forward Review' not in session_review:
        print('FAIL: phase progress missing carry-forward review in SESSION_SCOPE.md close verification')
        sys.exit(1)

    resulting_status = _extract_resulting_phase_status(close_controls, phase_body)
    if resulting_status in {'PARTIAL', 'BLOCKED', 'DEFERRED'}:
        if re.search(r'Carry-forward required\s*:\s*yes', close_controls, re.I) and not re.search(r'Carry-forward status\s*:\s*RECORDED', close_controls, re.I):
            print(f'FAIL: phase progress {resulting_status} outcome missing carry-forward obligations')
            sys.exit(1)
        combined = '\n'.join([close_controls, phase_body, session_review])
        if not _has_recorded_carry_forward(combined):
            print(f'FAIL: phase progress {resulting_status} outcome missing carry-forward obligations')
            sys.exit(1)
    if resulting_status == 'ACCEPTED':
        # Accepted is allowed, but accepted status must not coexist with unresolved carry-forward required markers.
        if re.search(r'Carry-forward required\s*:\s*yes', close_controls, re.I) and not _has_recorded_carry_forward(close_controls):
            print('FAIL: phase progress accepted outcome contradicts required carry-forward without recorded target')
            sys.exit(1)


def _validate_phase_acceptance_enforcement(phase_rel: Path, stage: str | None, close_controls: str, session_execution: str, session_review: str) -> None:
    if stage not in {'implementation_complete', 'close_ready'}:
        return
    phase_body = _read_optional_text(root / phase_rel)
    resulting_status = _extract_resulting_phase_status(close_controls, phase_body)
    if resulting_status != 'ACCEPTED':
        return

    phase_type = _extract_label_value(phase_body, 'Phase type') or 'UNKNOWN'
    combined = '\n'.join([phase_body, close_controls, session_execution, session_review])

    required_pairs = [
        ('phase body', phase_body, ' Phase Acceptance Evidence Gate'),
        ('session ledger', session_execution, ' Phase Acceptance Enforcement Record'),
        ('session scope review', session_review, ' Phase Acceptance Review'),
        ('close controls', close_controls, ' Phase Acceptance Transaction'),
    ]
    for label, body, phrase in required_pairs:
        if phrase not in body:
            print(f'FAIL: phase acceptance accepted outcome missing {phrase} in {label}')
            sys.exit(1)

    acceptance_complete = any(re.search(pattern, combined, re.I) for pattern in [
        r'Phase acceptance evidence status\s*:\s*COMPLETE',
        r'Acceptance gate status\s*:\s*PASS',
        r'Phase acceptance status\s*:\s*ACCEPTED',
    ])
    if not acceptance_complete:
        print('FAIL: phase acceptance accepted outcome missing complete acceptance evidence')
        sys.exit(1)

    if not re.search(r'Phase acceptance verdict\s*:\s*ACCEPTED', session_review, re.I):
        print('FAIL: phase acceptance accepted outcome missing ACCEPTED verdict in SESSION_SCOPE.md close verification')
        sys.exit(1)

    if re.search(r'Unresolved adopted work remaining\s*:\s*yes', combined, re.I):
        print('FAIL: phase acceptance accepted outcome has unresolved adopted work remaining')
        sys.exit(1)
    remaining_work = _extract_label_value(close_controls, 'Remaining adopted work')
    if remaining_work and remaining_work not in {'NONE', 'DEFERRED_WITH_RATIONALE'}:
        print('FAIL: phase acceptance accepted outcome has remaining adopted work not reconciled')
        sys.exit(1)

    if phase_type in {'GREENFIELD', 'MIXED'}:
        if not re.search(r'Greenfield acceptance evidence\s*:\s*COMPLETE', combined, re.I):
            print('FAIL: greenfield phase acceptance missing COMPLETE greenfield acceptance evidence')
            sys.exit(1)
    if phase_type in {'BROWNFIELD', 'MIXED'}:
        if not re.search(r'Brownfield acceptance evidence\s*:\s*COMPLETE', combined, re.I):
            print('FAIL: brownfield phase acceptance missing COMPLETE brownfield acceptance evidence')
            sys.exit(1)


def _validate_phase_lifecycle_status_report(session_execution: str) -> None:
    if ' Phase Lifecycle Status Report Record' not in session_execution:
        return
    section = session_execution.split(' Phase Lifecycle Status Report Record', 1)[1]
    section = section.split('\n## ', 1)[0]
    required_labels = [
        'Phase lifecycle status',
        'Phase type',
        'Phase Entry Gate status',
        'Phase Progress Pointer Index status',
        'Carry-forward status',
        'Phase Acceptance Evidence Gate status',
        'Greenfield status group',
        'Brownfield status group',
        'Status Blocked By Phase Lifecycle Conflict',
        'Exactly one recommended next command',
    ]
    for label in required_labels:
        if not _field_has_concrete_value(section, label):
            print(f'FAIL: Phase Lifecycle Status Report missing required field: {label}')
            sys.exit(1)
    next_match = re.search(r'^Exactly one recommended next command\s*:\s*(hirmos (?:start|status|continue|close))\s*$', section, re.I | re.M)
    if not next_match or next_match.group(1).lower() not in SUPPORTED_COMMANDS:
        print('FAIL: Phase Lifecycle Status Report must contain exactly one supported governed next command')
        sys.exit(1)


def _table_row_status(body: str, first_cell_pattern: str) -> str | None:
    pattern = r'^\|\s*' + first_cell_pattern + r'\s*\|(?P<rest>.*)\|\s*$'
    for match in re.finditer(pattern, body, re.I | re.M):
        cells = [cell.strip() for cell in match.group('rest').split('|')]
        for cell in reversed(cells):
            if cell:
                return cell.upper()
    return None


def _routing_log_row_status(body: str, capability: str) -> str | None:
    pattern = r'^\|\s*' + re.escape(capability) + r'\s*\|(?P<rest>.*)\|\s*$'
    for match in re.finditer(pattern, body, re.I | re.M):
        cells = [cell.strip() for cell in match.group('rest').split('|')]
        # Focus-Aware Capability Routing Log columns after capability are:
        # Expected durable/session output | Status | Evidence path | Notes
        if len(cells) >= 2 and cells[1]:
            return cells[1].upper()
    return None


def _concordance_row_result(body: str, check_label: str) -> str | None:
    pattern = r'^\|\s*' + re.escape(check_label) + r'\s*\|(?P<rest>.*)\|\s*$'
    for match in re.finditer(pattern, body, re.I | re.M):
        cells = [cell.strip() for cell in match.group('rest').split('|')]
        if cells and cells[0]:
            return cells[0].upper()
    return None


def _active_context_current_phase_is_none(plan_body: str) -> bool:
    # Check both the delivery-specific Active Delivery block and final Active Development Context block.
    for match in re.finditer(r'^-\s*Current phase\s*:\s*(?P<value>.*)$', plan_body, re.I | re.M):
        value = match.group('value').strip().lower()
        if value in {'none', 'none / `_hirmos/system/delivery/<delivery-id>/phases/phase-xx.md`', 'not_applicable', 'not applicable'}:
            return True
    return False


def _validate_phase_session_post_continue_freshness(state_obj: dict, session_execution: str, plan_body: str, phase_text_path: str) -> None:
    if state_obj.get('session_focus') != 'phase_session_baseline':
        return
    if not phase_text_path:
        return

    for capability in ['phase-baseline', 'session-scope']:
        status = _routing_log_row_status(session_execution, capability)
        if status and status == 'PENDING':
            print(f'FAIL: phase_session_baseline SESSION_LEDGER.md routing log leaves {capability} PENDING after required artifact creation')
            sys.exit(1)

    for label in ['Active Phase pointer exists when required', 'Session Scope adopts the same delivery/phase authority']:
        result = _concordance_row_result(session_execution, label)
        if result and result == 'NOT_APPLICABLE':
            print(f'FAIL: phase_session_baseline SESSION_LEDGER.md concordance row is stale: {label} is NOT_APPLICABLE')
            sys.exit(1)

    if _active_context_current_phase_is_none(plan_body):
        print('FAIL: phase_session_baseline DELIVERY_PLAN.md Active Development Context leaves Current phase as none after phase instantiation')
        sys.exit(1)

    # A prearchive close keeps the adopted phase as its current navigation
    # until publication. Check concrete identities in the existing owner;
    # legacy leading phase-ID notes are allowed, not another phase's path.
    sections = _md_sections(plan_body, 'Active Development Context')
    values = [_md_plain(v) for body in sections for v in _md_fields(re.split(r'(?m)^#{1,6}[ \t]+', body, maxsplit=1)[0], 'Current phase')]
    if values:
        expected = Path(phase_text_path).stem
        value = values[0]
        refs = re.findall(r'_hirmos/system/delivery/[^`\s,;<>|()]+/phases/PHASE-[^`\s,;<>|()]+\.md', value)
        leading = re.match(r'^(PHASE-[A-Za-z0-9._-]+)(?=$|[ ,;:(])', value)
        if (len(values) != 1 or len(sections) != 1 or (refs and refs != [phase_text_path])
                or (leading and leading[1] != expected) or (not refs and not leading)):
            print('FAIL: phase_session_baseline DELIVERY_PLAN.md Active Development Context disagrees with adopted phase')
            sys.exit(1)


def _validate_phase_entry_gate(phase_text_path: str, phase_rel: Path, stage: str | None) -> None:
    phase_body = _read_optional_text(root / phase_rel)
    lifecycle_status = _extract_label_value(phase_body, 'Lifecycle status')
    phase_type = _extract_label_value(phase_body, 'Phase type')

    if stage != 'implementation_readiness':
        return

    if not lifecycle_status:
        print('FAIL: phase entry gate missing lifecycle status')
        sys.exit(1)
    if lifecycle_status not in {'READY_FOR_ADOPTION', 'ACTIVE', 'PARTIAL'}:
        print(f'FAIL: phase entry gate lifecycle status does not support implementation adoption: {lifecycle_status}')
        sys.exit(1)

    if not phase_type:
        print('FAIL: phase entry gate missing phase type')
        sys.exit(1)
    if phase_type == 'UNKNOWN':
        print('FAIL: phase entry gate UNKNOWN phase type blocks implementation readiness')
        sys.exit(1)
    if phase_type not in {'GREENFIELD', 'BROWNFIELD', 'MIXED'}:
        print(f'FAIL: phase entry gate non-canonical phase type: {phase_type}')
        sys.exit(1)

    if ' Phase Entry Gate' not in phase_body and 'Phase Entry Gate' not in phase_body:
        print('FAIL: delivery-governed active session missing Phase Entry Gate in durable phase')
        sys.exit(1)
    if not re.search(r'Entry gate status\s*:\s*PASS', phase_body, re.I):
        print('FAIL: phase entry gate status must be PASS before implementation_readiness')
        sys.exit(1)
    scalar_entry_status = re.search(r'Entry criteria (status|satisfied)\s*:\s*(SATISFIED|PASS|YES)', phase_body, re.I)
    table_entry_status = _table_row_status(phase_body, r'Entry criteria')
    if not scalar_entry_status:
        print('FAIL: phase entry gate entry criteria satisfied scalar evidence is missing')
        sys.exit(1)
    if table_entry_status and table_entry_status not in {'SATISFIED', 'PASS', 'YES'}:
        print('FAIL: phase entry gate table entry criteria status is not satisfied')
        sys.exit(1)

    if phase_type in {'GREENFIELD', 'MIXED'}:
        for label in ['MVP boundary', 'Primary user/workflow slice', 'Architecture dependency status', 'Out-of-scope expansion guard']:
            if not _phase_entry_control_present(phase_body, 'Greenfield Controls', label):
                print(f'FAIL: greenfield phase entry gate missing concrete control: {label}')
                sys.exit(1)
    if phase_type in {'BROWNFIELD', 'MIXED'}:
        for label, aliases in (
            ('Preservation baseline', ('Accepted-state preservation boundary',)),
            ('Affected existing surfaces', ()),
            ('Regression-sensitive behavior', ('Regression-sensitive areas',)),
            ('Do-not-touch boundaries', ('Existing behavior that must not change',)),
        ):
            if not _phase_entry_control_present(phase_body, 'Brownfield Controls', label, *aliases):
                print(f'FAIL: brownfield phase entry gate missing concrete control: {label}')
                sys.exit(1)


def _adopted_paths(adoption, pattern, *labels):
    """Read paths from adoption fields, excluding unfilled template examples."""
    return {
        path for label in labels for value in _md_fields(adoption, label)
        for path in re.findall(pattern, value) if not path.endswith('/PHASE-xx.md')
    }


def _validate_delivery_governance_active_session(active_session_dir: Path) -> None:
    state_path = active_session_dir / 'SESSION_STATE.json'
    if not state_path.exists():
        return
    state_obj = json.loads(state_path.read_text())
    if state_obj.get('status') != 'active':
        return

    stage = state_obj.get('lifecycle_stage')
    session_scope = _read_optional_text(active_session_dir / 'SESSION_SCOPE.md')
    current_state = _read_optional_text(root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md')
    session_execution = _read_optional_text(active_session_dir / 'SESSION_LEDGER.md')
    evidence_text = _read_optional_text(active_session_dir / 'EVIDENCE.md')
    session_review = session_scope
    close_controls = '\n'.join([session_execution, evidence_text, session_scope])

    for problem in _delivery_unresolved_problems(root.parent, state_obj, session_scope, session_execution,
            _read_optional_text(active_session_dir / 'unresolved-items.md')):
        fail('delivery unresolved-items: ' + problem)

    if state_obj.get('session_focus') == 'delivery_baseline' and not session_scope:
        return

    # Shape declares the governing route. The scope's adoption and the machine
    # phase pointer can still identify phase work after the focus changes.
    shape_sections = _md_sections(session_scope, 'Delivery Shape Decision')
    shape_records = '\n'.join(shape_sections or _md_sections(session_scope, 'Delivery Shape Decision Gate'))
    shape_values = _md_fields(shape_records, 'Shape') + _md_fields(shape_records, 'Selected delivery shape')
    legacy_records = shape_records or '\n'.join(_md_sections(session_scope, 'Delivery-Need Classification Gate'))
    legacy_values = _md_fields(legacy_records, 'Answer') + _md_fields(legacy_records, 'Classification answer')
    legacy_values += _md_fields(_md_content(session_scope), 'Delivery governance active')
    shapes = {match[0].upper() for value in shape_values + legacy_values
              if '|' not in value and '/' not in value
              if (match := re.match(r'[A-Za-z_]+', _md_plain(value)))}
    if stage == 'implementation_readiness' and 'UNCERTAIN' in shapes:
        print('FAIL: Delivery-Need Classification UNCERTAIN cannot reach implementation_readiness')
        sys.exit(1)

    phase_adoption = '\n'.join(_md_sections(session_scope, 'Active Durable Phase Adoption'))
    adoption_statuses = set(_md_plain(value).upper() for value in _md_fields(phase_adoption, 'Adoption status'))
    adoption_statuses.update(_md_plain(value).upper() for value in _md_fields(phase_adoption, 'Phase adoption'))
    state_phase = state_obj.get('active_phase')
    delivery_scope = '\n'.join(_md_sections(session_scope, 'Delivery-Governed Adoption'))
    pointers = phase_adoption + '\n' + delivery_scope
    phase_pattern = r'_hirmos/system/delivery/[A-Za-z0-9._-]+/phases/PHASE-[A-Za-z0-9._-]+\.md'
    phase_paths = _adopted_paths(pointers, phase_pattern, 'Active phase', 'Active phase path')
    # A bounded delivery session can use this focus without a durable phase.
    # Keep the focus fallback fail-closed unless direct adoption is explicit;
    # actual phase pointers and phase-backed shapes still take precedence.
    phase_fields = [_md_plain(v) for label in ('Active phase', 'Active phase path')
                    for v in _md_fields(pointers, label) if _md_plain(v)]
    direct_adoption = (shapes - {'YES'} == {'MULTI_SESSION_DELIVERY'}
                       and adoption_statuses == {'NOT_APPLICABLE'}
                       and state_phase is None and not phase_paths
                       and bool(phase_fields)
                       and all(v.upper() in ('NOT_APPLICABLE', 'NONE', 'N/A') for v in phase_fields))
    direct_focus = state_obj.get('session_focus') == 'phase_session_baseline' and direct_adoption
    phase_required = (
        (state_obj.get('session_focus') == 'phase_session_baseline' and not direct_focus)
        or state_phase or phase_paths or 'ADOPTED' in adoption_statuses
        or 'MULTI_SESSION_DELIVERY_WITH_PHASE_FILES' in shapes
        or ('YES' in shapes and 'MULTI_SESSION_DELIVERY' not in shapes)
    )
    if not (phase_required or 'MULTI_SESSION_DELIVERY' in shapes
            or state_obj.get('active_delivery_id') or state_obj.get('active_delivery_scope')):
        return

    legacy_adopted = re.search(
        r'^Does `SESSION_SCOPE\.md` adopt exactly one active durable `PHASE-xx\.md`\?[ \t]+YES[ \t]*$',
        phase_adoption, re.M | re.I,
    )
    adopted = adoption_statuses == {'ADOPTED'} or (not adoption_statuses and legacy_adopted is not None)
    if phase_required and not adopted:
        print('FAIL: delivery-governed active session missing adopted durable phase evidence in SESSION_SCOPE.md')
        sys.exit(1)

    if re.search(r'_hirmos/system/delivery/[A-Za-z0-9._-]+/DELIVERY_PLAN\.md', session_scope):
        print('FAIL: delivery-governed active session cites legacy per-delivery DELIVERY_PLAN.md; use durable roadmap/register _hirmos/system/delivery/DELIVERY_PLAN.md')
        sys.exit(1)

    plan_pattern = r'_hirmos/system/delivery/DELIVERY_PLAN\.md'
    plan_paths = _adopted_paths(pointers, plan_pattern, 'Delivery roadmap', 'Delivery roadmap path')
    plan_text_path = next(iter(plan_paths)) if len(plan_paths) == 1 else None
    scope_pattern = r'_hirmos/system/delivery/[A-Za-z0-9._-]+/DELIVERY_SCOPE\.md'
    scope_paths = _adopted_paths(pointers, scope_pattern, 'Delivery scope', 'Delivery scope path')
    scope_text_path = next(iter(scope_paths)) if len(scope_paths) == 1 else None
    phase_text_path = next(iter(phase_paths)) if len(phase_paths) == 1 else None

    if not plan_text_path or not scope_text_path or (phase_required and not phase_text_path):
        required_paths = 'Delivery Plan, Delivery Scope, and Phase paths' if phase_required else 'Delivery Plan and Delivery Scope paths'
        print(f'FAIL: delivery-governed active session must cite durable {required_paths}')
        sys.exit(1)

    plan_rel = _canonicalize_hirmos_path(plan_text_path)
    scope_rel = _canonicalize_hirmos_path(scope_text_path)
    if (state_obj.get('active_delivery_scope') not in (None, '', scope_text_path)
            or state_obj.get('active_delivery_id') not in (None, '', scope_rel.parent.name)):
        print('FAIL: delivery pointer mismatch between SESSION_STATE.json and SESSION_SCOPE.md')
        sys.exit(1)
    if not (root / plan_rel).is_file():
        print(f'FAIL: delivery-governed active session missing durable plan: {plan_text_path}')
        sys.exit(1)
    if not (root / scope_rel).is_file():
        print(f'FAIL: delivery-governed active session missing durable delivery scope: {scope_text_path}')
        sys.exit(1)

    if direct_focus:
        # The exception is bound to the selected, accepted delivery route,
        # not just a session's assertion that phase adoption is inapplicable.
        parent = _md_content((root / scope_rel).read_text())
        parent_header = re.split(r'(?m)^## ', parent, maxsplit=1)[0]
        parent_status = [_md_plain(v) for v in _md_fields(parent_header, 'Authority status')]
        plan_body = _md_content((root / plan_rel).read_text())
        decisions = '\n'.join(_md_sections(plan_body, 'Delivery Shape Source')
                              + _md_sections(plan_body, 'Delivery Shape Decision'))
        selected_shapes = {_leading_token(v) if '|' not in v and '/' not in v else ''
                           for label in ('Delivery shape', 'Shape', 'Answer', 'Selected delivery shape')
                           for v in _md_fields(decisions, label)}
        # A real current phase pointer cannot be suppressed by a no-phase label.
        plan_context = '\n'.join(_md_sections(plan_body, 'Active Development Context'))
        current_phases = _md_fields(plan_context, 'Current phase')
        nav_phases = [_named_cell(header, row, 'value') or ''
                      for header, rows in _owner_tables(current_state, 'Current Governance Context')
                      for row in rows if (_named_cell(header, row, 'field') or '').casefold() == 'active phase']
        if (parent_status not in (['BASELINED'], ['ACCEPTED'])
                or selected_shapes != {'MULTI_SESSION_DELIVERY'}
                or any(re.search(phase_pattern, v) for v in current_phases + nav_phases)
                or state_obj.get('active_delivery_id') != scope_rel.parent.name
                or state_obj.get('active_delivery_scope') != scope_text_path):
            print('FAIL: direct delivery session requires coherent accepted parent and explicit no-phase delivery shape')
            sys.exit(1)

    if phase_required:
        phase_rel = _canonicalize_hirmos_path(phase_text_path)
        if state_phase not in (None, '', phase_text_path) or phase_rel.parent.parent != scope_rel.parent:
            print('FAIL: adopted phase pointer conflicts with the session state or delivery scope')
            sys.exit(1)
        if not (root / phase_rel).is_file():
            print(f'FAIL: delivery-governed active session missing durable phase: {phase_text_path}')
            sys.exit(1)
        plan_body = _read_optional_text(root / plan_rel)
        _validate_phase_session_post_continue_freshness(state_obj, session_execution, plan_body, phase_text_path)
        _validate_phase_entry_gate(phase_text_path, phase_rel, stage)
        _validate_phase_lifecycle_status_report(session_execution)
        _validate_phase_progress_carry_forward(phase_rel, stage, close_controls, session_execution, session_review)
        _validate_phase_acceptance_enforcement(phase_rel, stage, close_controls, session_execution, session_review)

    if any(path not in current_state for path in (plan_text_path, scope_text_path, phase_text_path) if path):
        print('FAIL: delivery pointer mismatch between SESSION_SCOPE.md and CURRENT_SYSTEM_STATE.md')
        sys.exit(1)

    if stage in {'implementation_complete', 'close_ready'}:
        if 'Close-Time Delivery / Phase Status Transaction' not in close_controls:
            print('FAIL: delivery close missing status transaction in SESSION_LEDGER.md or EVIDENCE.md')
            sys.exit(1)
        if not re.search(r'DELIVERY_STATUS_UPDATE_APPLIED|DELIVERY_STATUS_UNCHANGED_VERIFIED', close_controls):
            print('FAIL: delivery close status transaction must record applied or unchanged verification')
            sys.exit(1)


_validate_delivery_governance_active_session(root/'session')

for rel, phrases in {
    'core/protocol/COMMAND_STATE_MACHINE.md': ['Validator obligations', 'legal command transition matrix', 'active/idle session folder consistency', 'recommended command legality'],
    'core/templates/session/SESSION_LEDGER.md': ['Archived Session State Concordance', 'Ledger Integrity Self-Validation', 'Continuation Pass Register', 'Control Mutation Ledger'],
    'core/commands/start.md': ['Command-state gate', 'Fail-Closed', 'Mandatory implementation-readiness pause'],
    'core/commands/continue.md': ['Command-state gate', 'append a new continuation pass record', 'Fail-Closed'],
    'core/commands/close.md': ['Command-state gate', 'stale active-session artifacts', 'Close Blocked'],
    'core/commands/status.md': ['Command-state reporting', 'without mutating files', 'Status read-only bootstrap fast path', 'Status minimum read set'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: command-state enforcement surface {rel} missing {phrase}')
            sys.exit(1)


_validate_no_deprecated_references_outside_tooling()
_validate_strict_necessity_support_surface()
regression_runner = (root/'tools/test_validator_regressions.py').read_text()
regression_docs = (root/'tools/fixtures/README.md').read_text()
for phrase in [
    'Regression fixtures for HIRMOS command-state validation',
    'idle stale SESSION_SCOPE',
    'unsupported legacy command',
    'accepted-state index reappears',
]:
    if phrase not in regression_runner:
        print(f'FAIL: validator regression runner missing fixture phrase: {phrase}')
        sys.exit(1)
for phrase in [
    'HIRMOS Validator Regression Fixtures',
    'valid baseline passes validation',
    'idle session with stale active artifacts fails',
    'legacy accepted-state index files must not reappear',
]:
    if phrase not in regression_docs:
        print(f'FAIL: validator fixtures README missing phrase: {phrase}')
        sys.exit(1)

print('PASS: HIRMOS validator fixture static check')

print('PASS: HIRMOS command-state semantic enforcement static check')

for rel, phrases in {
    'core/protocol/COMMANDS.md': ['Command state machine discipline', ' command protocol application', 'Mandatory start pause rule', 'Cumulative continue pass rule', 'Exactly-one-next-command rule'],
    'core/commands/start.md': ['Mandatory implementation-readiness pause', 'must not begin implementation during `hirmos start`'],
    'core/commands/continue.md': ['Cumulative continuation pass model', 'append a new continuation pass record'],
    'core/commands/status.md': ['Command-state reporting'],
    'core/commands/close.md': ['Command-state close transition'],
    'core/templates/session/SESSION_LEDGER.md': ['Archived Session State Concordance', 'Continuation Pass Register', 'Exactly-one-next-command rule'],
    'core/templates/session/SESSION_SCOPE.md': ['Scope Amendments'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: command-state integration: {rel} missing {phrase}')
            sys.exit(1)


# Artifact template quality checks after governance-tax cleanup

_session_execution_template = (root/'core/templates/session/SESSION_LEDGER.md').read_text()
if _session_execution_template.count('## Current Continuation Snapshot') != 1:
    print('FAIL: SESSION_LEDGER.md must contain exactly one Current Continuation Snapshot section')
    sys.exit(1)
if _session_execution_template.find('## Current Continuation Snapshot') > _session_execution_template.find('## Command Resolution'):
    print('FAIL: Current Continuation Snapshot must appear before Command Resolution')
    sys.exit(1)
if 'Next safe governed command' not in _session_execution_template or 'What the next model must not do' not in _session_execution_template:
    print('FAIL: Current Continuation Snapshot must preserve next-command and must-not-do continuation controls')
    sys.exit(1)
_design_template = (root/'core/templates/session/DESIGN.md').read_text()
if _design_template.count('## Runtime Integration and Production Readiness Design') != 1:
    print('FAIL: DESIGN.md must contain exactly one Runtime Integration and Production Readiness Design heading')
    sys.exit(1)
_contract_template = (root/'core/templates/session/SESSION_SCOPE.md').read_text()
_nonblank_contract = [line.strip() for line in _contract_template.splitlines() if line.strip()]
if len(_nonblank_contract) < 4 or _nonblank_contract[1] != 'Status: active-session Main Artifact.':
    print('FAIL: SESSION_SCOPE.md must place status/purpose before delivery-shape sections')
    sys.exit(1)
_unresolved_template = (root/'core/templates/session/unresolved-items.md').read_text()
if 'including `NON_GATING` items' not in _unresolved_template or 'Non-gating items are governed decisions or assumptions' not in _unresolved_template:
    print('FAIL: unresolved-items.md must preserve full-detail treatment for material non-gating items')
    sys.exit(1)


# command protocol update checks
for rel, phrases in {
    'core/commands/start.md': ['Command-state gate', 'Required state mutation', 'status` is `idle`', 'final start state'],
    'core/commands/continue.md': ['Command-state gate', 'Required state mutation', 'increment `SESSION_STATE.json.continuation_pass`', 'bare `hirmos continue` is rejected'],
    'core/commands/status.md': ['Command-state gate', 'without mutating files', 'recommended_next_command', 'Status read-only bootstrap fast path', 'Status minimum read set'],
    'core/commands/close.md': ['Command-state gate', 'Required state mutation', 'archived `SESSION_STATE.json` normalized', 'stale active-session artifacts'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: command protocol update: {rel} missing {phrase}')
            sys.exit(1)

# Contract-centered session spine checks
for rel, phrases in {
}.items():
    body = (root / rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: {rel} missing contract-centered spine phrase: {phrase}')
            sys.exit(1)

state = json.loads((root / 'session/SESSION_STATE.json').read_text())
if 'allowed_next_commands' not in state or 'recommended_next_command' not in state:
    print('FAIL: session/SESSION_STATE.json missing command-state fields')
    sys.exit(1)


# durable delivery governance checks
for rel, phrases in {
    'core/protocol/DELIVERY_GOVERNANCE.md': ['Delivery Shape Decision Gate', 'smallest sufficient governed delivery shape', 'SINGLE_SESSION_WITH_IMPLEMENTATION_UNITS', 'DELIVERY_SCOPE.md', 'real software work', 'User interaction / token-cost impact'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['Delivery Shape Source', 'Delivery Index', 'Delivery Coverage Matrix', 'Delivery Status Pointer Index'],
    'core/templates/system/delivery/DELIVERY_SCOPE.md': ['Authorized Outcome', 'Scoped Requirements', 'Production-Shaped Engineering Gate', 'Delivery Close Verification'],
    'core/templates/system/delivery/phases/PHASE.md': ['Phase Scope', 'Source Delivery Scope', 'Binary Exit Criteria', 'Session Handoff', 'Entry criteria status'],
    'core/templates/session/SESSION_SCOPE.md': ['Delivery Shape Decision', 'smallest sufficient governed delivery shape', 'Selected shape justification', 'User interaction / token-cost impact'],
    'core/templates/session/SESSION_LEDGER.md': ['Delivery Shape Decision Gate Execution', 'Gate status: PASS | BLOCKED | NOT_ASSESSED'],
    'core/protocol/PROJECT_TYPES.md': ['Delivery shape fields', 'Delivery governance required: YES / NO / UNCERTAIN'],
    'core/protocol/COMMAND_STATE_MACHINE.md': ['Delivery Shape Decision state gate', 'must not recommend `hirmos continue`'],
    'core/commands/start.md': ['Delivery Shape Decision Gate', 'smallest governed delivery shape'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['Active Development Context', '| Delivery roadmap |', '| Active delivery scope |', '| Active phase |'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: delivery governance surface {rel} missing {phrase}')
            sys.exit(1)

for forbidden in ['core/templates/session/DELIVERY_PLAN.md','core/templates/session/DELIVERY_STATUS.md','core/templates/session/PHASE_PLAN.md','core/templates/session/PHASE_CONTRACT.md','core/templates/session/DELIVERY_UNIT_CONTRACT.md']:
    if (root/forbidden).exists():
        print(f'FAIL: session-local delivery template must not remain canonical: {forbidden}')
        sys.exit(1)


# delivery / phase capability rewire checks
for rel, phrases in {
    'core/protocol/DELIVERY_GOVERNANCE.md': ['Delivery / Phase Capability Routing', 'delivery-baseline', 'phase-baseline → session-scope → implementation-readiness', 'single-session safety evidence'],
    'extensions/design-agent/extension.json': ['phase-contracting', 'session-scope'],
    'extensions/design-agent/entrypoints/default.md': ['PROD-L8.9 focus-aware delivery routing', 'delivery-baseline', 'phase-baseline', 'session-scope', 'implementation-readiness'],
    'extensions/design-agent/capabilities/delivery-baseline/capability.json': ['session_focus = delivery_baseline', '_hirmos/system/delivery/DELIVERY_PLAN.md', '_hirmos/system/delivery/<delivery-id>/DELIVERY_SCOPE.md', '_hirmos/system/delivery/<delivery-id>/unresolved-items.md'],
    'extensions/design-agent/capabilities/phase-baseline/capability.json': ['session_focus = phase_session_baseline', '_hirmos/system/delivery/<delivery-id>/DELIVERY_SCOPE.md', '_hirmos/system/delivery/<delivery-id>/phases/PHASE-xx.md', 'session-scope adoption control'],
    'extensions/design-agent/capabilities/session-scope/capability.json': ['durable phase', 'single-session safety evidence'],
    'extensions/design-agent/capabilities/implementation-readiness/capability.json': ['durable delivery coverage when required', 'Delivery Shape Decision gate'],
    'core/templates/session/SESSION_LEDGER.md': ['Focus-Aware Capability Routing Log', 'delivery-baseline', 'phase-baseline', 'session-scope', 'implementation-readiness', 'Post-continue freshness rule'],
    'core/templates/session/SESSION_SCOPE.md': ['Focus-Aware Capability Routing Evidence', 'delivery-baseline', 'phase-baseline', 'implementation-readiness'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: delivery capability rewire {rel} missing {phrase}')
            sys.exit(1)

for forbidden_rel in [
    'extensions/design-agent/capabilities/session-scope-contract',
    'extensions/design-agent/capabilities/phase-planning',
]:
    if (root/forbidden_rel).exists():
        print(f'FAIL: removed pre-delivery-capability-alignment design capability path still exists: {forbidden_rel}')
        sys.exit(1)

for forbidden in ['session-scope-contract', 'phase-planning']:
    for path in [root/'extensions/design-agent', root/'core/protocol/DELIVERY_GOVERNANCE.md']:
        paths = path.rglob('*') if path.is_dir() else [path]
        for candidate in paths:
            if candidate.is_file() and candidate.suffix in {'.md','.json'}:
                if forbidden in candidate.read_text(errors='ignore'):
                    print(f'FAIL: deprecated delivery capability reference {forbidden!r}: {candidate.relative_to(root)}')
                    sys.exit(1)

print('PASS: HIRMOS delivery / phase capability rewire static check')


# Current System State delivery pointer integration checks
for rel, phrases in {
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['Active Development Context and Delivery Pointers', 'Delivery governance active', 'Active phase lifecycle status', 'Active phase type', 'Next recommended delivery', 'Next recommended delivery scope', 'Next recommended phase', 'Pointer update rules'],
    'core/protocol/CURRENT_SYSTEM_STATE.md': ['Active Development Context and Delivery Pointers', 'Required pointer fields', 'Next recommended delivery', 'Future sessions must read these pointers'],
    'core/protocol/DELIVERY_GOVERNANCE.md': ['Current System State pointer rule', 'Required pointer fields', 'Next recommended delivery', 'Close-time pointer update is mandatory', 'hirmos start` and Understand System State must inspect these pointers', 'project-type neutral'],
    'core/templates/session/SESSION_SCOPE.md': ['Current System State delivery pointer basis', 'Next recommended delivery', 'Pointer consistency result'],
    'core/templates/session/SESSION_LEDGER.md': ['Current System State Delivery Pointer Concordance', 'Next recommended delivery', 'delivery-governed implementation must not proceed'],
    'core/commands/start.md': ['Current System State Delivery Pointer Precheck', 'Next recommended delivery', 'must not default to a single-session path'],
    'core/commands/status.md': ['Durable Delivery Pointer Reporting', 'Next recommended delivery', 'Status Blocked By Delivery Pointer Conflict'],
    'core/commands/continue.md': ['Durable Delivery Pointer Concordance', 'Next recommended delivery', 'delivery governance reconciliation'],
    'core/commands/close.md': ['Durable Delivery Pointer Close Requirement', 'Next recommended delivery', 'Close is blocked if'],
    'docs/2-methodology/durable-current-system-state.md': ['Active delivery pointers', 'Future sessions must inspect these pointers'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'current-system-state delivery pointer integration {rel} missing {phrase}')

print('PASS: HIRMOS current-system-state delivery pointer integration static check')


# Session Scope durable phase adoption enforcement checks
for rel, phrases in {
    'core/protocol/DELIVERY_GOVERNANCE.md': ['Durable Phase Adoption Rule', 'adopt exactly one durable phase file', 'Adoption status: ADOPTED / NOT_APPLICABLE / BLOCKED', 'multiple adopted active phase files'],
    'core/templates/session/SESSION_SCOPE.md': ['Active Durable Phase Adoption', 'Does `SESSION_SCOPE.md` adopt exactly one active durable `PHASE-xx.md`', 'Adopted phase scope', 'Phase exclusions / deferrals'],
    'core/templates/session/SESSION_LEDGER.md': ['Durable Phase Adoption Gate', 'Exactly one durable phase adopted', 'Phase items mapped to Session Scope items'],
    'core/commands/start.md': ['Durable Phase Adoption Pre-Implementation Gate', 'adopts exactly one durable phase file'],
    'core/commands/continue.md': ['Durable Phase Adoption Continuation Check', 'must not silently switch to a different phase'],
    'core/commands/status.md': ['Durable Phase Adoption Status Reporting', 'Status must not imply implementation authorization'],
    'core/commands/close.md': ['Durable Phase Adoption Close Requirement', 'one adopted phase in `SESSION_SCOPE.md`'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: session scope phase adoption enforcement {rel} missing {phrase}')
            sys.exit(1)

print('PASS: HIRMOS session scope phase adoption enforcement static check')

# Close-time Delivery Plan / Phase status update enforcement checks
for rel, phrases in {
    'core/protocol/DELIVERY_GOVERNANCE.md': ['Close-Time Delivery Plan / Phase Status Update Enforcement', 'Required close-time status authority chain', 'Close is blocked if Delivery Plan status'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['Close-Time Delivery Pointer Refresh', 'Delivery Status Pointer Index'],
    'core/templates/system/delivery/DELIVERY_SCOPE.md': ['Delivery Close Verification', 'Session Adoption Rules', 'Phase Plan'],
    'core/templates/system/delivery/phases/PHASE.md': ['Close-Time Phase Status Update', 'Phase Acceptance Review records the closed session', 'Binary Exit Criterion'],
    'core/templates/session/SESSION_LEDGER.md': [' Close-Time Delivery Status Execution Log', 'durable delivery status updates remain pending'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': [' Close-Time Delivery Pointer Refresh Rule', 'explicitly verified unchanged'],
    'core/protocol/CURRENT_SYSTEM_STATE.md': [' Close-Time Delivery Pointer Refresh', 'not refreshed or explicitly verified unchanged'],
    'core/commands/close.md': [' Durable Delivery Status Close Requirement', 'update durable delivery status before normal close success', 'archive manifest may record the transaction'],
    'core/commands/status.md': [' Delivery Status Concordance Reporting', 'Status Blocked By Delivery Status Conflict'],
    'core/commands/continue.md': [' Delivery Status Continuation Guard', 'route back to delivery status reconciliation'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: close-time delivery status enforcement {rel} missing {phrase}')
            sys.exit(1)

print('PASS: HIRMOS close-time delivery plan / phase status update enforcement static check')


# Phase lifecycle state model and template checks
for rel, phrases in {
    'core/protocol/PHASE_LIFECYCLE.md': ['Current-State-First Principle', 'Canonical Phase Lifecycle Statuses', 'Canonical Phase Types', 'UNKNOWN` blocks implementation readiness', 'Universal Phase Lifecycle Fields', 'Type-Specific Control Groups', ' Fail-Closed Rules'],
    'core/protocol/DELIVERY_GOVERNANCE.md': ['Phase Lifecycle State Model', 'Lifecycle status: NOT_STARTED | READY_FOR_ADOPTION | ACTIVE | BLOCKED | PARTIAL | READY_FOR_ACCEPTANCE | ACCEPTED | DEFERRED | SUPERSEDED | CANCELLED', 'Phase type: GREENFIELD | BROWNFIELD | MIXED | UNKNOWN', 'Greenfield phases activate', 'Brownfield phases activate', 'Mixed phases activate both control groups'],
    'core/templates/system/delivery/DELIVERY_SCOPE.md': ['Phase Plan', 'READY_FOR_ADOPTION', 'READY_FOR_ACCEPTANCE', 'DEFERRED', 'CANCELLED'],
    'core/templates/system/delivery/phases/PHASE.md': [' Phase Lifecycle State Model', 'Current-State Basis', 'Universal Lifecycle Requirements', 'Greenfield Controls', 'Brownfield Controls', 'Mixed Phase Rule', 'Carry-Forward Items', 'Lifecycle status: NOT_STARTED'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': [' Phase Lifecycle Pointer Rule', 'Active phase lifecycle status', 'Active phase type', 'UNKNOWN phase type must not support implementation readiness'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: phase lifecycle state model/template {rel} missing {phrase}')
            sys.exit(1)

phase_template = (root/'core/templates/system/delivery/phases/PHASE.md').read_text()
for status in ['NOT_STARTED','READY_FOR_ADOPTION','ACTIVE','BLOCKED','PARTIAL','READY_FOR_ACCEPTANCE','ACCEPTED','DEFERRED','SUPERSEDED','CANCELLED']:
    if status not in phase_template:
        print(f'FAIL: PHASE.md missing canonical lifecycle status: {status}')
        sys.exit(1)
for phase_type in ['GREENFIELD','BROWNFIELD','MIXED','UNKNOWN']:
    if phase_type not in phase_template:
        print(f'FAIL: PHASE.md missing canonical phase type: {phase_type}')
        sys.exit(1)
print('PASS: HIRMOS phase lifecycle state model and templates static check')


# Phase Entry Gate enforcement checks
for rel, phrases in {
    'core/protocol/PHASE_LIFECYCLE.md': [' Phase Entry Gate Enforcement', 'Universal Phase Entry Gate Checks', 'Greenfield Phase Entry Gate', 'Brownfield Phase Entry Gate', 'Mixed Phase Entry Gate', ' Fail-Closed Rules'],
    'core/protocol/DELIVERY_GOVERNANCE.md': [' Phase Entry Gate Routing', 'Delivery-Need Classification Gate', 'Phase Entry Gate', 'If the result is `BLOCKED` or `UNCERTAIN`'],
    'core/templates/system/delivery/phases/PHASE.md': [' Phase Entry Gate', 'Entry gate status: PENDING / PASS / BLOCKED / UNCERTAIN', 'Greenfield Entry Gate Controls', 'Brownfield Entry Gate Controls'],
    'core/templates/session/SESSION_SCOPE.md': [' Phase Entry Gate Evidence', 'Phase Entry Gate status: PASS / BLOCKED / UNCERTAIN / NOT_APPLICABLE'],
    'core/templates/session/SESSION_LEDGER.md': [' Phase Entry Gate Execution Log', 'Implementation readiness authorized: YES / NO'],
    'core/commands/start.md': [' Phase Entry Gate Enforcement', 'Phase Entry Gate', 'lifecycle status', 'phase type'],
    'core/commands/continue.md': [' Phase Entry Gate Enforcement', 'Phase Entry Gate', 'lifecycle status', 'phase type'],
    'core/commands/status.md': [' Phase Entry Gate Enforcement', 'Phase Entry Gate', 'lifecycle status', 'phase type'],
    'core/commands/close.md': [' Phase Entry Gate Enforcement', 'Phase Entry Gate', 'lifecycle status', 'phase type'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: phase entry gate enforcement {rel} missing {phrase}')
            sys.exit(1)
print('PASS: HIRMOS phase entry gate enforcement static check')


# Phase Progress / Carry-Forward enforcement checks
for rel, phrases in {
    'core/protocol/PHASE_LIFECYCLE.md': [' Phase Progress / Carry-Forward Enforcement', 'Phase Progress Pointer Index', 'Carry-Forward Enforcement', 'Greenfield Progress Rules', 'Brownfield Progress Rules', ' Fail-Closed Rules'],
    'core/protocol/DELIVERY_GOVERNANCE.md': [' Phase Progress / Carry-Forward Routing', 'Phase Progress Pointer Index', 'Carry-Forward Items', 'CURRENT_SYSTEM_STATE.md active/next phase pointers'],
    'core/templates/system/delivery/phases/PHASE.md': [' Phase Progress Pointer Index', ' Carry-Forward Enforcement', 'Carry-forward status: NONE / RECORDED / BLOCKED / NOT_APPLICABLE', 'Greenfield Progress Controls', 'Brownfield Progress Controls'],
    'core/templates/session/SESSION_SCOPE.md': [' Phase Progress and Carry-Forward Control', 'Previous Phase Progress Pointer Index inspected', 'Carry-forward required if not accepted'],
    'core/templates/session/SESSION_LEDGER.md': [' Phase Progress / Carry-Forward Record', 'Adopted phase progress reviewed', 'Carry-forward obligations recorded'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': [' Phase Progress Pointer Rule', 'still-active phase', 'explicit carry-forward target'],
    'core/commands/start.md': [' Phase Progress / Carry-Forward Enforcement', 'Phase Progress Pointer Index', 'Carry-Forward Items'],
    'core/commands/continue.md': [' Phase Progress / Carry-Forward Enforcement', 'Phase Progress Pointer Index', 'Carry-Forward Items'],
    'core/commands/status.md': [' Phase Progress / Carry-Forward Enforcement', 'Phase Progress Pointer Index', 'Carry-Forward Items'],
    'core/commands/close.md': [' Phase Progress / Carry-Forward Enforcement', 'Phase Progress Pointer Index', 'Carry-Forward Items'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: phase progress/carry-forward enforcement {rel} missing {phrase}')
            sys.exit(1)

print('PASS: HIRMOS phase progress/carry-forward enforcement static check')


# Phase Acceptance enforcement checks
for rel, phrases in {
    'core/protocol/PHASE_LIFECYCLE.md': [' Phase Acceptance Enforcement', 'Phase Acceptance Evidence Gate', 'Greenfield Acceptance Rules', 'Brownfield Acceptance Rules', ' Fail-Closed Rules'],
    'core/protocol/DELIVERY_GOVERNANCE.md': [' Phase Acceptance Routing', 'Phase Acceptance Evidence Gate', 'CURRENT_SYSTEM_STATE.md active/next phase pointers'],
    'core/templates/system/delivery/phases/PHASE.md': [' Phase Acceptance Evidence Gate', 'Greenfield Acceptance Evidence', 'Brownfield Acceptance Evidence', 'Mixed Acceptance Evidence'],
    'core/templates/session/SESSION_SCOPE.md': [' Phase Acceptance Control', 'Phase acceptance will be evaluated through Phase Acceptance Evidence Gate'],
    'core/templates/session/SESSION_LEDGER.md': [' Phase Acceptance Enforcement Record', 'Phase Acceptance Evidence Gate inspected'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': [' Phase Acceptance Pointer Rule', 'last accepted phase'],
    'core/commands/start.md': [' Phase Acceptance Enforcement', 'Phase Acceptance Evidence Gate'],
    'core/commands/continue.md': [' Phase Acceptance Enforcement', 'Phase Acceptance Evidence Gate'],
    'core/commands/status.md': [' Phase Acceptance Enforcement', 'what acceptance evidence is missing'],
    'core/commands/close.md': [' Phase Acceptance Enforcement', ' Phase Acceptance Evidence Gate is PASS'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: phase acceptance enforcement {rel} missing {phrase}')
            sys.exit(1)
print('PASS: HIRMOS phase acceptance enforcement static check')


# CLI / Status UX phase lifecycle reporting checks
for rel, phrases in {
    'core/protocol/PHASE_LIFECYCLE.md': [' CLI / Status UX Phase Lifecycle Reporting', 'Phase Lifecycle Status Report', 'Phase Entry Gate status', 'Phase Acceptance Evidence Gate status', 'Status Blocked By Phase Lifecycle Conflict', 'Exactly-One-Next-Command'],
    'core/protocol/DELIVERY_GOVERNANCE.md': [' Phase Lifecycle Status Reporting', 'CURRENT_SYSTEM_STATE.md` delivery pointers', 'Phase Progress Pointer Index status', 'Status Blocked By Phase Lifecycle Conflict'],
    'core/commands/status.md': [' CLI / Status UX Phase Lifecycle Reporting', 'Phase Lifecycle Status Report', 'Greenfield status group', 'Brownfield status group', 'Exactly one recommended next command'],
    'core/templates/session/SESSION_LEDGER.md': [' Phase Lifecycle Status Report Record', 'Phase lifecycle status', 'Phase Acceptance Evidence Gate status', 'Exactly one recommended next command'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': [' Phase Lifecycle Status Pointer Rule', 'Phase Lifecycle Status Report', 'pointer concordance'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: CLI/status phase lifecycle reporting {rel} missing {phrase}')
            sys.exit(1)
print('PASS: HIRMOS CLI/status phase lifecycle reporting static check')


# delivery governance validator regression fixture checks
for rel, phrases in {
    'tools/test_validator_regressions.py': ['delivery governed active readiness passes', 'delivery missing durable plan fails', 'delivery uncertain at readiness fails', 'delivery pointer mismatch fails', 'delivery close missing status transaction fails', 'delivery close applied status passes', 'phase entry gate valid brownfield passes', 'phase entry gate valid mixed passes', 'phase missing lifecycle status fails', 'phase blocked lifecycle status fails', 'phase unknown type fails', 'greenfield phase missing MVP boundary fails', 'brownfield phase missing preservation baseline fails', 'mixed phase missing brownfield controls fails', 'phase partial close missing carry-forward fails', 'phase partial close with carry-forward passes', 'phase accepted missing acceptance evidence fails', 'phase accepted with acceptance evidence passes', 'phase lifecycle status report missing fields fails', 'phase lifecycle status report complete passes'],
    'tools/fixtures/README.md': [' Delivery Governance Regression Fixtures', 'Delivery-Need Classification', 'durable Delivery Plan', 'Close-Time Delivery / Phase Status Transaction', ' Phase Entry Gate Regression Fixtures', ' Phase Progress / Carry-Forward Regression Fixtures', ' Phase Acceptance Regression Fixtures', ' Phase Lifecycle Validator Regression Fixtures', 'phase lifecycle status report missing fields fails'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase not in body:
            print(f'FAIL: delivery governance regression surface {rel} missing {phrase}')
            sys.exit(1)
print('PASS: HIRMOS phase lifecycle validator regression fixture static check')


print('PASS: HIRMOS durable delivery templates and classification gate static check')

print('PASS: HIRMOS core authority/bootstrap static check')


# Session artifact template checks
session_artifacts = (root/'core/protocol/SESSION_ARTIFACTS.md').read_text()
for phrase in [
    'Snapshot-backed checkpoint rule',
    'Artifact Instantiation Log',
    'A governed session is active only when',
    'Delivery governance artifacts',
    'durable system artifacts',
    'PHASE-xx.md',
    'Archive and reset',
]:
    if phrase not in session_artifacts:
        print(f'FAIL: SESSION_ARTIFACTS.md missing session artifact phrase: {phrase}')
        sys.exit(1)

template_expectations = {
    'SESSION_SCOPE.md': ['Authorized Scope', 'Delivery Shape Decision', 'smallest sufficient governed delivery shape', 'Unresolved Items Control', 'Session Satisfaction Review and Close Verification', 'Fail-closed result'],
    'unresolved-items.md': ['Producer Contributions', 'Derived current views', 'Inventory Summary', 'Disposition History', 'Protocol authority'],
    'implementation-units/IU.md': ['Unit Scope / Authority', 'LLM Write Permission:', 'Execution Record', 'Unit Review', 'Does the actual implementation satisfy 100%', 'Retry Decision', 'Evidence from Failed Attempt', 'Escalation Condition'],
    'DESIGN.md': ['Current-State Basis', 'Governed Requirements', 'Delivery Shape Decision', 'Technical Review and Implementation Readiness Basis'],
    'EVIDENCE.md': ['Command Evidence', 'Runtime and Critical-Flow Evidence', 'Production-Shaped Engineering Evidence', 'Claim Reconciliation Summary', 'Close / Archive Evidence'],
    'SESSION_LEDGER.md': ['Active Execution Controls', 'Artifact Instantiation Log', 'Close / Archive / Reset Invariant Controls'],
}

for name, phrases in template_expectations.items():
    body = (root/'core/templates/session'/name).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: template {name} missing session artifact phrase: {phrase}')
            sys.exit(1)


# Artifact template quality checks after governance-tax cleanup
_design_template = (root/'core/templates/session/DESIGN.md').read_text()
if _design_template.count('## Runtime Integration and Production Readiness Design') != 1:
    print('FAIL: DESIGN.md must contain exactly one Runtime Integration and Production Readiness Design heading')
    sys.exit(1)
_contract_template = (root/'core/templates/session/SESSION_SCOPE.md').read_text()
_nonblank_contract = [line.strip() for line in _contract_template.splitlines() if line.strip()]
if len(_nonblank_contract) < 4 or _nonblank_contract[1] != 'Status: active-session Main Artifact.':
    print('FAIL: SESSION_SCOPE.md must place status/purpose before delivery-shape sections')
    sys.exit(1)
_unresolved_template = (root/'core/templates/session/unresolved-items.md').read_text()
if 'including `NON_GATING` items' not in _unresolved_template or 'Non-gating items are governed decisions or assumptions' not in _unresolved_template:
    print('FAIL: unresolved-items.md must preserve full-detail treatment for material non-gating items')
    sys.exit(1)


# command protocol update checks
for rel, phrases in {
    'core/commands/start.md': ['Command-state gate', 'Required state mutation', 'status` is `idle`', 'final start state'],
    'core/commands/continue.md': ['Command-state gate', 'Required state mutation', 'increment `SESSION_STATE.json.continuation_pass`', 'bare `hirmos continue` is rejected'],
    'core/commands/status.md': ['Command-state gate', 'without mutating files', 'recommended_next_command', 'Status read-only bootstrap fast path', 'Status minimum read set'],
    'core/commands/close.md': ['Command-state gate', 'Required state mutation', 'archived `SESSION_STATE.json` normalized', 'stale active-session artifacts'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: command protocol update: {rel} missing {phrase}')
            sys.exit(1)

# Contract-centered session spine checks
for rel, phrases in {
}.items():
    body = (root / rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: {rel} missing contract-centered spine phrase: {phrase}')
            sys.exit(1)

state = json.loads((root / 'session/SESSION_STATE.json').read_text())
if 'allowed_next_commands' not in state or 'recommended_next_command' not in state:
    print('FAIL: session/SESSION_STATE.json missing command-state fields')
    sys.exit(1)


# durable delivery governance checks
for rel, phrases in {
    'core/protocol/DELIVERY_GOVERNANCE.md': ['Delivery Shape Decision Gate', 'smallest sufficient governed delivery shape', 'SINGLE_SESSION_WITH_IMPLEMENTATION_UNITS', 'DELIVERY_SCOPE.md', 'real software work', 'User interaction / token-cost impact'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['Delivery Shape Source', 'Delivery Index', 'Delivery Coverage Matrix', 'Delivery Status Pointer Index'],
    'core/templates/system/delivery/DELIVERY_SCOPE.md': ['Authorized Outcome', 'Scoped Requirements', 'Production-Shaped Engineering Gate', 'Delivery Close Verification'],
    'core/templates/system/delivery/phases/PHASE.md': ['Phase Scope', 'Source Delivery Scope', 'Binary Exit Criteria', 'Session Handoff', 'Entry criteria status'],
    'core/templates/session/SESSION_SCOPE.md': ['Delivery Shape Decision', 'smallest sufficient governed delivery shape', 'Selected shape justification', 'User interaction / token-cost impact'],
    'core/templates/session/SESSION_LEDGER.md': ['Delivery Shape Decision Gate Execution', 'Gate status: PASS | BLOCKED | NOT_ASSESSED'],
    'core/protocol/PROJECT_TYPES.md': ['Delivery shape fields', 'Delivery governance required: YES / NO / UNCERTAIN'],
    'core/protocol/COMMAND_STATE_MACHINE.md': ['Delivery Shape Decision state gate', 'must not recommend `hirmos continue`'],
    'core/commands/start.md': ['Delivery Shape Decision Gate', 'smallest governed delivery shape'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['Active Development Context', '| Delivery roadmap |', '| Active delivery scope |', '| Active phase |'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: delivery governance surface {rel} missing {phrase}')
            sys.exit(1)

for forbidden in ['core/templates/session/DELIVERY_PLAN.md','core/templates/session/DELIVERY_STATUS.md','core/templates/session/PHASE_PLAN.md','core/templates/session/PHASE_CONTRACT.md','core/templates/session/DELIVERY_UNIT_CONTRACT.md']:
    if (root/forbidden).exists():
        print(f'FAIL: session-local delivery template must not remain canonical: {forbidden}')
        sys.exit(1)


# delivery / phase capability rewire checks
for rel, phrases in {
    'core/protocol/DELIVERY_GOVERNANCE.md': ['Delivery / Phase Capability Routing', 'delivery-baseline', 'phase-baseline → session-scope → implementation-readiness', 'single-session safety evidence'],
    'extensions/design-agent/extension.json': ['phase-contracting', 'session-scope'],
    'extensions/design-agent/entrypoints/default.md': ['PROD-L8.9 focus-aware delivery routing', 'delivery-baseline', 'phase-baseline', 'session-scope', 'implementation-readiness'],
    'extensions/design-agent/capabilities/delivery-baseline/capability.json': ['session_focus = delivery_baseline', '_hirmos/system/delivery/DELIVERY_PLAN.md', '_hirmos/system/delivery/<delivery-id>/DELIVERY_SCOPE.md', '_hirmos/system/delivery/<delivery-id>/unresolved-items.md'],
    'extensions/design-agent/capabilities/phase-baseline/capability.json': ['session_focus = phase_session_baseline', '_hirmos/system/delivery/<delivery-id>/DELIVERY_SCOPE.md', '_hirmos/system/delivery/<delivery-id>/phases/PHASE-xx.md', 'session-scope adoption control'],
    'extensions/design-agent/capabilities/session-scope/capability.json': ['durable phase', 'single-session safety evidence'],
    'extensions/design-agent/capabilities/implementation-readiness/capability.json': ['durable delivery coverage when required', 'Delivery Shape Decision gate'],
    'core/templates/session/SESSION_LEDGER.md': ['Focus-Aware Capability Routing Log', 'delivery-baseline', 'phase-baseline', 'session-scope', 'implementation-readiness', 'Post-continue freshness rule'],
    'core/templates/session/SESSION_SCOPE.md': ['Focus-Aware Capability Routing Evidence', 'delivery-baseline', 'phase-baseline', 'implementation-readiness'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: delivery capability rewire {rel} missing {phrase}')
            sys.exit(1)

for forbidden_rel in [
    'extensions/design-agent/capabilities/session-scope-contract',
    'extensions/design-agent/capabilities/phase-planning',
]:
    if (root/forbidden_rel).exists():
        print(f'FAIL: removed pre-delivery-capability-alignment design capability path still exists: {forbidden_rel}')
        sys.exit(1)

for forbidden in ['session-scope-contract', 'phase-planning']:
    for path in [root/'extensions/design-agent', root/'core/protocol/DELIVERY_GOVERNANCE.md']:
        paths = path.rglob('*') if path.is_dir() else [path]
        for candidate in paths:
            if candidate.is_file() and candidate.suffix in {'.md','.json'}:
                if forbidden in candidate.read_text(errors='ignore'):
                    print(f'FAIL: deprecated delivery capability reference {forbidden!r}: {candidate.relative_to(root)}')
                    sys.exit(1)

print('PASS: HIRMOS delivery / phase capability rewire static check')

print('PASS: HIRMOS durable delivery templates and classification gate static check')


# PROD-L8.19 static governance checks
for rel, phrases in {
    'core/protocol/COMMAND_STATE_MACHINE.md': ['PROD-L8.19 Idle Continue Fail-Closed Rule', 'must not mutate project files', 'must not modify project files'],
    'core/commands/continue.md': ['PROD-L8.19 idle-state command legality', 'must fail closed before any project-file or artifact mutation', 'PROD-L8.19 IU pre-execution authority gate'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.19 Command Legality and Correction Ledger Concordance', 'Idle Continue Legality Record', 'IU Pre-Execution Authority Record', 'Material Correction Command Ledger'],
    'core/templates/session/implementation-units/IU.md': ['PROD-L8.19 Pre-Execution Authority Declaration', 'must not be represented as normal pre-execution governance'],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': ['PROD-L8.19 pre-execution authority requirement', 'governance deviation/correction'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['PROD-L8.19 execution authority gate', 'Do not execute from `SESSION_SCOPE.md` implementation-shape preview alone'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.19 archive chronology and carry-forward concordance', 'Session archive timestamp monotonicity', 'Delivery-plan multi-section freshness', 'Later carry-forward resolution concordance'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['PROD-L8.19 Close-Time Freshness Sweep', 'not stale or explicitly historical'],
    'core/templates/system/delivery/phases/PHASE.md': ['PROD-L8.19 Later Verification Update Record', 'original historical close verdict'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['PROD-L8.19 Transition / Close Chronology Note', 'Active navigation pointers may change during governed transitions'],
    'core/protocol/CURRENT_SYSTEM_STATE.md': ['PROD-L8.19 transition/close update split', 'Transition navigation updates', 'Accepted-state close updates'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.19 validator responsibility boundaries', 'should not enforce user-managed package/export hygiene'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: PROD-L8.19 governance hardening surface {rel} missing {phrase}')
            sys.exit(1)
print('PASS: HIRMOS PROD-L8.19 command legality / IU authority / correction ledger static check')


# PROD-L8.20 governance posture and model role clarity checks
for rel, phrases in {
    'AGENTS.md': ['Governance posture rule', 'not an after-the-fact compliance layer', 'executor inside HIRMOS governance'],
    'core/bootstrap.md': ['Governance posture', 'active governance authority for the run', '16. Governance posture'],
    'core/authority/LIFECYCLE.md': ['Governance posture', 'authority boundaries, not paperwork stages', 'retrospective decoration'],
    'core/protocol/COMMANDS.md': ['Governance posture for every command', 'Commands authorize work', 'reconstruct session artifacts'],
    'core/protocol/COMMAND_STATE_MACHINE.md': ['PROD-L8.20 Governance Posture Interpretation', 'precondition for action', 'not compliance documents'],
    'core/commands/continue.md': ['Governance posture check', 'active governance', 'Do not patch first'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['Governance posture for evidence', 'governed proof trail of authorized work', 'governance deviation/correction'],
    'extensions/implementation-agent/entrypoints/default.md': ['Governance posture', 'execute inside HIRMOS governance', 'must not implement first'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['Governance posture check', 'not autonomous code editing followed by HIRMOS reporting', 'stop before mutation'],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': ['Governance posture check', 'creates execution authority before material work', 'reconstruct task files after implementation'],
    'core/templates/session/implementation-units/IU.md': ['Governance posture: this file is pre-execution authority', 'not an after-the-fact compliance report'],
    'core/templates/session/SESSION_SCOPE.md': ['Governance posture: this preview is not implementation authority', 'reconstruct IU artifacts as compliance evidence'],
    'extensions/system-state-agent/entrypoints/default.md': ['Governance posture check', 'governed synchronization', 'Do not convert ungoverned edits into accepted state'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.20 governance posture surface {rel} missing {phrase}')
print('PASS: HIRMOS PROD-L8.20 governance posture and model role clarity static check')

print('PASS: HIRMOS core authority/bootstrap static check')


# Capability and entrypoint checks
capability_routing = (root/'core/protocol/CAPABILITY_ROUTING.md').read_text()
for phrase in [
    'Routing order',
    'Capability decisions',
    'Entrypoint execution contract',
    'Capability completion rule',
    'Unresolved-item producer rule',
]:
    if phrase not in capability_routing:
        print(f'FAIL: CAPABILITY_ROUTING.md missing capability/entrypoint phrase: {phrase}')
        sys.exit(1)

expected_extensions = {
    'system-state-agent': ['request-intake','source-material-ingestion','prototype-ingestion','understand-system-state','update-system-state'],
    'design-agent': ['requirements-design','system-design','delivery-design','delivery-baseline','phase-baseline','phase-contracting','session-scope','technical-review','implementation-readiness'],
    'implementation-agent': ['implementation-unit-planning','implementation-execution','implementation-unit-review','validation-review','retry-escalation','session-implementation-review'],
}
for ext, caps in expected_extensions.items():
    ext_dir = root/'extensions'/ext
    manifest_path = ext_dir/'extension.json'
    if not manifest_path.exists():
        print(f'FAIL: extension manifest missing: {manifest_path.relative_to(root)}')
        sys.exit(1)
    manifest = json.loads(manifest_path.read_text())
    if manifest.get('id') != ext:
        print(f'FAIL: extension id mismatch for {ext}')
        sys.exit(1)
    for field in ['summary','lifecycle_stages','capabilities','entrypoints','runtime']:
        if field not in manifest:
            print(f'FAIL: extension manifest {ext} missing field: {field}')
            sys.exit(1)
    if sorted(manifest.get('capabilities', [])) != sorted(caps):
        print(f'FAIL: extension manifest capabilities mismatch for {ext}')
        sys.exit(1)
    default_ep = ext_dir / manifest['entrypoints']['default']
    if not default_ep.exists():
        print(f'FAIL: extension default entrypoint missing: {default_ep.relative_to(root)}')
        sys.exit(1)
    body = default_ep.read_text()
    for phrase in ['Execution Contract','Purpose','Produces','Terminal States','Required behavior']:
        if phrase.lower() not in body.lower():
            print(f'FAIL: extension entrypoint {default_ep.relative_to(root)} missing {phrase}')
            sys.exit(1)
    for cap in caps:
        cap_dir = ext_dir/'capabilities'/cap
        cap_manifest_path = cap_dir/'capability.json'
        if not cap_manifest_path.exists():
            print(f'FAIL: capability manifest missing: {cap_manifest_path.relative_to(root)}')
            sys.exit(1)
        cap_manifest = json.loads(cap_manifest_path.read_text())
        for field in ['id','extension','summary','lifecycle_stage','entrypoints','activation','requires_artifacts','produces_artifacts','execution_controls','unresolved_items']:
            if field not in cap_manifest:
                print(f'FAIL: capability manifest {ext}/{cap} missing field: {field}')
                sys.exit(1)
        if cap_manifest['id'] != cap or cap_manifest['extension'] != ext:
            print(f'FAIL: capability manifest identity mismatch: {ext}/{cap}')
            sys.exit(1)
        cap_ep = cap_dir / cap_manifest['entrypoints']['default']
        if not cap_ep.exists():
            print(f'FAIL: capability entrypoint missing: {cap_ep.relative_to(root)}')
            sys.exit(1)
        ep_body = cap_ep.read_text()
        for phrase in ['Execution Contract','Purpose','Produces','Terminal States','Activation triggers','Required inputs','Execution controls contributed','Required behavior','Canonical interaction posture visibility']:
            if phrase not in ep_body:
                print(f'FAIL: capability entrypoint {cap_ep.relative_to(root)} missing {phrase}')
                sys.exit(1)

if 'Capability / Stage Activity Summary' not in (root/'core/templates/session/SESSION_LEDGER.md').read_text():
    print('FAIL: SESSION_LEDGER.md missing capability activity summary')
    sys.exit(1)

print('PASS: HIRMOS capability/entrypoint static check')


# System-state-agent method checks
system_state_method = root/'extensions/system-state-agent/entrypoints/default.md'
if not system_state_method.exists():
    print('FAIL: system-state-agent default entrypoint missing')
    sys.exit(1)
method_body = system_state_method.read_text()
for phrase in [
    'User Request and source inputs are focus inputs, not authority',
    'Prototype and POC materials are evidence, not authority',
    'general system understanding and request-focused system understanding',
    'observed, inferred, assumed, unknown, blocked, and not applicable',
    'Update System State consumes reviewed outcomes',
]:
    if phrase not in method_body:
        print(f'FAIL: system-state-agent default entrypoint missing system-state-agent phrase: {phrase}')
        sys.exit(1)

system_state_entrypoints = {
    'request-intake': ['Method', 'Initial Non-Authority Notice', 'Handoff to Understand System State'],
    'source-material-ingestion': ['Method', 'Source Material Inventory', 'Prototype / POC Routing'],
    'prototype-ingestion': ['Method', 'observed behavior from intended behavior', 'Implementation Details That Are Evidence Only'],
    'understand-system-state': ['Method', 'general and focused system-state understanding', 'Handoff to Design'],
    'update-system-state': ['Method', 'accepted outcomes', 'archive', 'future sessions'],
}
for cap, phrases in system_state_entrypoints.items():
    ep = root/'extensions/system-state-agent/capabilities'/cap/'entrypoints/default.md'
    body = ep.read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: system-state-agent capability {cap} missing system-state-agent phrase: {phrase}')
            sys.exit(1)

system_state_templates = {
}
for name, phrases in system_state_templates.items():
    body = (root/'core/templates/session'/name).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: system-state template {name} missing system-state-agent phrase: {phrase}')
            sys.exit(1)

if 'System-State Capability Summary' not in (root/'core/templates/session/SESSION_LEDGER.md').read_text():
    print('FAIL: SESSION_LEDGER.md missing system-state capability summary')
    sys.exit(1)

print('PASS: HIRMOS system-state-agent method/template static check')


# Design-agent method/template checks
design_method = root/'extensions/design-agent/entrypoints/default.md'
if not design_method.exists():
    print('FAIL: design-agent default entrypoint missing')
    sys.exit(1)
design_method_body = design_method.read_text()
for phrase in [
    'Requirement inputs are source material, not requirements authority',
    'Design owns governed requirements, system/application design, delivery-baseline authority, phase/session baseline authority, technical review, Session Scope when a bounded session scope exists, and implementation readiness',
    'Design may satisfy requirements/design/planning requests',
    'Durable Delivery Plan',
    'PHASE-xx.md',
    'focus-aware delivery routing',
    'Design may route back to Understand System State',
]:
    if phrase not in design_method_body:
        print(f'FAIL: design-agent default entrypoint missing design-agent phrase: {phrase}')
        sys.exit(1)

design_entrypoints = {
    'requirements-design': ['Method', 'Separate requirement inputs from governed requirements authority', 'Map each material requirement to source evidence and system-state findings'],
    'system-design': ['Method', 'Design from governed requirements, not raw requirement inputs alone', 'technical review'],
    'delivery-baseline': ['Execution Contract', 'delivery baseline', 'unresolved-item target control'],
    'phase-baseline': ['Execution Contract', 'next phase authority', 'phase/session'],
    'delivery-design': ['Method', 'Delivery Plan', 'Map Delivery Plan items to governed requirements'],
    'phase-contracting': ['Method', 'Phase Scope', 'durable delivery'],
    'session-scope': ['Method', 'Session Scope', 'implementation unit planning, implementation unit review, session implementation review, and Update System State'],
    'technical-review': ['Method', 'Third-party review pointers', 'challenge/change path'],
    'implementation-readiness': ['Method', 'snapshot-backed checkpoint control', 'Session Scope authorizes exactly what Implementation may do'],
}
for cap, phrases in design_entrypoints.items():
    ep = root/'extensions/design-agent/capabilities'/cap/'entrypoints/default.md'
    body = ep.read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: design-agent capability {cap} missing design-agent phrase: {phrase}')
            sys.exit(1)

design_templates = {
    'DESIGN.md': ['Design Source Matrix', 'Governed Requirements', 'Delivery Structure Decision', 'Implementation Authorization Inputs'],
}
for name, phrases in design_templates.items():
    body = (root/'core/templates/session'/name).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: design template {name} missing design-agent phrase: {phrase}')
            sys.exit(1)

if 'Design Capability Summary' not in (root/'core/templates/session/SESSION_LEDGER.md').read_text():
    print('FAIL: SESSION_LEDGER.md missing Design Capability Summary')
    sys.exit(1)

print('PASS: HIRMOS design-agent method/template static check')


# Implementation-agent method/template checks
implementation_method = root/'extensions/implementation-agent/entrypoints/default.md'
if not implementation_method.exists():
    print('FAIL: implementation-agent default entrypoint missing')
    sys.exit(1)
implementation_method_body = implementation_method.read_text()
for phrase in [
    'Implementation is governed realization of accepted Design, not merely code editing',
    'An Implementation Unit is a bounded execution authority record, not a generic task or prompt',
    'The Session Scope Implementation Unit Plan must cover 100% of authorized implementation scope',
    'Implementation execution performs only the work authorized by the target `IU-xx.md` artifact',
    'Implementation is incomplete without evidence',
    'Retry must be evidence-based and bounded',
    'Implementation routes back when it discovers',
    'Implementation may claim completion only when',
]:
    if phrase not in implementation_method_body:
        print(f'FAIL: implementation-agent default entrypoint missing implementation-agent phrase: {phrase}')
        sys.exit(1)

implementation_entrypoints = {
    'implementation-unit-planning': ['Method', 'implementation-units/IU-xx.md', 'collectively cover 100%'],
    'implementation-execution': ['Method', 'Read the target `IU-xx.md` artifact directly', 'Modify only files/areas authorized', 'sealed IU contract'],
    'implementation-unit-review': ['Method', 'Unit review is local, specific, and evidence-based', 'A unit is not complete until local review is appended', 'sealed contract sections'],
    'validation-review': ['Method', 'Validation review must distinguish run evidence from claims', 'not-run or not-applicable checks'],
    'retry-escalation': ['Method', 'Retry is not a second attempt at arbitrary implementation', 'route back instead of retrying'],
}
for cap, phrases in implementation_entrypoints.items():
    ep = root/'extensions/implementation-agent/capabilities'/cap/'entrypoints/default.md'
    body2 = ep.read_text()
    for phrase in phrases:
        if phrase not in body2:
            print(f'FAIL: implementation-agent capability {cap} missing implementation-agent phrase: {phrase}')
            sys.exit(1)

implementation_templates = {
    'implementation-units/IU.md': ['Unit Scope / Authority', 'LLM Write Permission:', 'Contract status:', 'Execution status:', 'Review status:', 'Execution Record', 'Unit Review', 'Does the actual implementation satisfy 100%', 'Request-to-Result Review', 'Retry / Route-Back Decision', 'Not Run / Not Applicable Checks', 'Retry Decision', 'Evidence from Failed Attempt', 'Escalation Condition'],
    'EVIDENCE.md': ['Evidence Claims', 'Not Run / Not Applicable', 'Scope Coverage', 'Evidence Limitations'],
}
for name, phrases in implementation_templates.items():
    body3 = (root/'core/templates/session'/name).read_text()
    for phrase in phrases:
        if phrase not in body3:
            print(f'FAIL: implementation template {name} missing implementation-agent phrase: {phrase}')
            sys.exit(1)

if 'Implementation Capability Summary' not in (root/'core/templates/session/SESSION_LEDGER.md').read_text():
    print('FAIL: SESSION_LEDGER.md missing Implementation Capability Summary')
    sys.exit(1)

print('PASS: HIRMOS implementation-agent method/template static check')


# Unresolved items and governed checkpoint checks
unresolved_protocol = (root/'core/protocol/UNRESOLVED_ITEMS.md').read_text()
for phrase in [
    'Producer contribution',
    'ITEMS_FOUND',
    'Anti-overmerge rule',
    'Current checkpoint feed',
    'Disposition and revalidation',
    'Field completeness rule',
    'Minimum fields',
    'directly review `_hirmos/session/unresolved-items.md`',
    'Summaries in `SESSION_SCOPE.md`',
    'Missing minimum fields are not harmless omissions',
]:
    if phrase not in unresolved_protocol:
        print(f'FAIL: unresolved-items.md protocol missing unresolved/checkpoint phrase: {phrase}')
        sys.exit(1)

for phrase in [
    'id;', 'title;', 'description;', 'source evidence;', 'classification;',
    'decision owner;', 'visibility posture;', 'affected lifecycle boundary;',
    'current status;', 'current recommendation;', 'downstream impact;',
    'disposition history;', 'revalidation point;'
]:
    if phrase not in unresolved_protocol:
        print(f'FAIL: unresolved-items.md protocol missing minimum field: {phrase}')
        sys.exit(1)

lower_unresolved_template = (root/'core/templates/session/unresolved-items.md').read_text()
for phrase in [
    'Register Controls',
    'Required Item Detail Blocks',
    'This register is authoritative for unresolved-item details',
    'Detail block present?',
    'Last direct review boundary',
    'resolved items have Disposition History with “what changed”',
]:
    if phrase not in lower_unresolved_template:
        print(f'FAIL: canonical unresolved-items.md template missing governance phrase: {phrase}')
        sys.exit(1)

for phrase in [
    'Source producer/capability:', 'Options / valid answer shape when user input is required:',
    'Assumption if carried:', 'Downstream impact:', 'Revalidation point:', 'Disposition history reference:'
]:
    if phrase not in lower_unresolved_template:
        print(f'FAIL: canonical unresolved-items.md template missing item detail field: {phrase}')
        sys.exit(1)

session_scope_template = (root/'core/templates/session/SESSION_SCOPE.md').read_text()
for phrase in [
    'This section is only a control summary',
    'HIRMOS must not infer unresolved-item details from this summary',
    'This summary must not contain item-level detail rows',
    'Last direct register review boundary',
]:
    if phrase not in session_scope_template:
        print(f'FAIL: SESSION_SCOPE.md unresolved control missing governance phrase: {phrase}')
        sys.exit(1)

session_execution_template = (root/'core/templates/session/SESSION_LEDGER.md').read_text()
for phrase in [
    'Unresolved Register Direct Review Log',
    'Register reviewed directly?',
    'SESSION_SCOPE.md` unresolved summary is not sufficient',
]:
    if phrase not in session_execution_template:
        print(f'FAIL: SESSION_LEDGER.md missing unresolved direct-review control phrase: {phrase}')
        sys.exit(1)

for method in root.glob('extensions/*-agent/entrypoints/default.md'):
    body = method.read_text()
    for phrase in [
        'MUST apply `_hirmos/core/protocol/UNRESOLVED_ITEMS.md`',
        'record exactly one producer outcome',
        'current status',
        'revalidation point',
    ]:
        if phrase not in body:
            print(f'FAIL: extension default entrypoint missing hardened unresolved producer discipline phrase {phrase}: {method.relative_to(root)}')
            sys.exit(1)

for cap_ep in root.glob('extensions/*-agent/capabilities/*/entrypoints/default.md'):
    body = cap_ep.read_text()
    for phrase in [
        'MUST apply `_hirmos/core/protocol/UNRESOLVED_ITEMS.md`',
        'record exactly one producer outcome',
        'ITEMS_FOUND',
        'NONE_FOUND',
        'NOT_APPLICABLE',
        'BLOCKED',
        'current status',
        'downstream impact',
        'revalidation point',
    ]:
        if phrase not in body:
            print(f'FAIL: capability entrypoint missing hardened unresolved producer phrase {phrase}: {cap_ep.relative_to(root)}')
            sys.exit(1)

checkpoint_protocol = (root/'core/protocol/GOVERNED_CHECKPOINTS.md').read_text()
for phrase in [
    'Checkpoint types',
    'Required Current Continuation Snapshot',
    'Canonical user-facing rendering',
    'Unresolved-item checkpoint rule',
    'Checkpoint completion',
]:
    if phrase not in checkpoint_protocol:
        print(f'FAIL: GOVERNED_CHECKPOINTS.md missing unresolved/checkpoint phrase: {phrase}')
        sys.exit(1)

unresolved_template = (root/'core/templates/session/unresolved-items.md').read_text()
for phrase in [
    'Producer Contributions',
    'ITEMS_FOUND',
    'Reconciliation Worklist',
    'Current Checkpoint Feed',
    'Downstream Revalidation History',
]:
    if phrase not in unresolved_template:
        print(f'FAIL: unresolved-items.md template missing unresolved/checkpoint phrase: {phrase}')
        sys.exit(1)

session_execution = (root/'core/templates/session/SESSION_LEDGER.md').read_text()
for phrase in ['Governed Continuation Summary', 'derive from the Current Continuation Snapshot', 'read unresolved-items.md directly']:
    if phrase not in session_execution:
        print(f'FAIL: SESSION_LEDGER.md missing governed checkpoint phrase: {phrase}')
        sys.exit(1)

for method in root.glob('extensions/*-agent/entrypoints/default.md'):
    if 'Unresolved-item producer discipline' not in method.read_text():
        print(f'FAIL: extension default entrypoint missing unresolved producer discipline: {method.relative_to(root)}')
        sys.exit(1)

print('PASS: HIRMOS unresolved/checkpoint static check')


# Stack/project-type/delivery-unit integration checks
project_types = (root/'core/protocol/PROJECT_TYPES.md').read_text()
for phrase in [
    'greenfield',
    'brownfield_large_change',
    'Delivery governance required',
    'Project type is a routing classification',
    'Large or multi-session work requires governed delivery decomposition',
]:
    if phrase not in project_types:
        print(f'FAIL: PROJECT_TYPES.md missing stack/project-type/delivery-governance phrase: {phrase}')
        sys.exit(1)

stacks_protocol = (root/'core/protocol/STACKS.md').read_text()
for phrase in [
    'single-stack by default and multi-stack aware by evidence',
    'Stack contexts are optional',
    'Repository evidence overrides request preference',
    'Evidence command priority',
    'each Implementation Unit artifact must name exactly one primary stack context',
]:
    if phrase not in stacks_protocol:
        print(f'FAIL: STACKS.md missing stack/project-type/delivery-unit phrase: {phrase}')
        sys.exit(1)

design_method = (root/'extensions/design-agent/entrypoints/default.md').read_text(errors='ignore')
for phrase in ['_hirmos/inputs/', '_hirmos/inputs/uploads/', 'raw source material']:
    if phrase not in design_method:
        print(f'FAIL: design-agent default entrypoint missing source-input surface phrase: {phrase}')
        sys.exit(1)

requirements_design_entrypoint = (root/'extensions/design-agent/capabilities/requirements-design/entrypoints/default.md').read_text(errors='ignore')
for phrase in ['_hirmos/inputs/', '_hirmos/inputs/uploads/', 'DESIGN.md source matrix']:
    if phrase not in requirements_design_entrypoint:
        print(f'FAIL: requirements-design entrypoint missing source-input surface phrase: {phrase}')
        sys.exit(1)

cfg = json.loads((root/'hirmos.config.json').read_text())
if 'stack_contexts' not in cfg.get('stack', {}):
    print('FAIL: hirmos.config.json missing stack.stack_contexts')
    sys.exit(1)

for stack_id in cfg.get('stack', {}).get('available_stacks', []):
    sd = root/'stacks'/stack_id
    for name in ['stack.json','STACK_OVERVIEW.md','ENGINEERING_STACK_STANDARDS.md','STACK_COMMANDS.md','STACK_ARCHITECTURE_GUIDANCE.md','EXECUTION_STACK_RULES.md','EVIDENCE_COMMANDS.md']:
        if not (sd/name).exists():
            print(f'FAIL: stack package {stack_id} missing {name}')
            sys.exit(1)

design_context = (root/'core/templates/session/DESIGN.md').read_text()
for phrase in ['Project-Type Classification','Stack Classification','Stack Contexts','Delivery Routing Impact']:
    if phrase not in design_context:
        print(f'FAIL: DESIGN.md missing stack/project-type/delivery routing phrase: {phrase}')
        sys.exit(1)

stack_resolution = json.loads((root/'core/templates/session/stack-resolution.json').read_text())
for field in ['active_stack','selection_source','confidence','evidence','stack_path','missing_surfaces','conflicts','decision','stack_contexts','notes']:
    if field not in stack_resolution:
        print(f'FAIL: stack-resolution.json missing field: {field}')
        sys.exit(1)

i9_template_checks = {
    'implementation-units/IU.md': ['Stack Context', 'Cross-stack unit'],
    'EVIDENCE.md': ['Evidence by Stack Context', 'repository evidence first'],
    '../system/delivery/DELIVERY_PLAN.md': ['Delivery-Need Classification Source', 'Delivery Coverage Matrix'],
    'SESSION_LEDGER.md': ['Project Context / Stack Summary'],
}
for name, phrases in i9_template_checks.items():
    body = (root/'core/templates/session'/name).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: template {name} missing stack/project-type/delivery-unit phrase: {phrase}')
            sys.exit(1)

for method in ['system-state-agent','design-agent','implementation-agent']:
    body = (root/'extensions'/method/'entrypoints/default.md').read_text().lower()
    for phrase in ['project type', 'stack']:
        if phrase.lower() not in body.lower():
            print(f'FAIL: {method} default entrypoint missing project/stack language')
            sys.exit(1)

print('PASS: HIRMOS stack/project-type/delivery-unit static check')


# Validation tooling and installation packaging checks
install_protocol = (root/'core/protocol/INSTALLATION_PACKAGING.md').read_text()
for phrase in [
    'Package shape',
    'Included surfaces',
    'Excluded surfaces',
    'Runtime preservation on install',
    'Packaging verification',
]:
    if phrase not in install_protocol:
        print(f'FAIL: INSTALLATION_PACKAGING.md missing validation/packaging phrase: {phrase}')
        sys.exit(1)

readme = (root/'README.md').read_text()
_readme_is_onboarding = all(phrase in readme for phrase in ['Why HIRMOS exists', 'How HIRMOS works', 'hirmos start', 'fallback bootstrap prompt'])
_readme_is_folder_guide = all(phrase in readme for phrase in ['This folder is the HIRMOS framework payload', 'Quick map', 'How this README differs from the root README'])
if not _readme_is_onboarding and not _readme_is_folder_guide:
    print('FAIL: README.md must be either the installed-project onboarding README or the repository _hirmos folder guide')
    sys.exit(1)

installation_doc = (root/'docs/1-use-hirmos/getting-started/installation.md').read_text()
for phrase in ['_hirmos/', 'Manual install', 'Runtime state']:
    if phrase not in installation_doc:
        print(f'FAIL: docs/1-use-hirmos/getting-started/installation.md missing validation/packaging phrase: {phrase}')
        sys.exit(1)

# Guard against obsolete shipped framework mechanisms and diagnostics.
for path in _framework_files():
    if not path.is_file():
        continue
    rel = str(path.relative_to(root))
    if rel == 'tools/validate.py':
        continue
    if path.suffix not in {'.md', '.json', '.py'}:
        continue
    body = path.read_text(errors='ignore')
    forbidden = [
        'SOC runtime rows',
        'canonical surfaced-output hashes',
        'dogfooding transcript',
        'self-review runtime requirement',
        '_workspace/',
        '_internal/',
    ]
    for phrase in forbidden:
        if phrase in body:
            print(f'FAIL: forbidden shipped-framework phrase {phrase!r} found in {rel}')
            sys.exit(1)


# Runtime integration and production-readiness checks
runtime_protocol = (root/'core/protocol/RUNTIME_INTEGRATION_AND_PRODUCTION_READINESS.md').read_text()
for phrase in [
    'LOCAL_OR_DEMO_SAFE_PROGRESS',
    'PRODUCTION_READY_BEFORE_COMPLETE',
    'DEMO_FIXTURE',
    'LOCAL_REAL_INTEGRATION',
    'PRODUCTION_PROVIDER_INTEGRATION',
    'Domain Expert visibility rule',
    'A passing build or typecheck does not prove local runtime integration or production readiness',
]:
    if phrase not in runtime_protocol:
        print(f'FAIL: RUNTIME_INTEGRATION_AND_PRODUCTION_READINESS.md missing runtime integration/production-readiness phrase: {phrase}')
        sys.exit(1)

runtime_template = (root/'core/templates/session/DESIGN.md').read_text() + '\n' + (root/'core/templates/session/EVIDENCE.md').read_text()
for phrase in [
    'Material Integration Areas',
    'Recommended Production Options',
    'Current-Session Authorization',
    'Production Readiness Checkpoint Basis',
    'Update System State Carry-Forward',
]:
    if phrase not in runtime_template:
        print(f'FAIL: DESIGN.md/EVIDENCE.md missing runtime integration/production-readiness phrase: {phrase}')
        sys.exit(1)

for rel, phrases in {
    'core/authority/INTERACTION_POSTURE.md': ['Runtime integration and production-readiness visibility', 'primary HIRMOS recommendation'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['Runtime integration evidence', 'production-provider verification'],
    'core/protocol/SESSION_ARTIFACTS.md': ['Runtime integration readiness artifact'],
    'core/protocol/GOVERNED_CHECKPOINTS.md': ['Production readiness checkpoints'],
    'core/templates/session/DESIGN.md': ['Runtime Integration and Production Readiness Design'],
    'core/templates/session/implementation-units/IU.md': ['Runtime Integration Posture'],
    'core/templates/session/implementation-units/IU.md': ['Runtime Integration Execution Evidence'],
    'core/templates/session/implementation-units/IU.md': ['Runtime Integration Review'],
    'core/templates/session/EVIDENCE.md': ['Runtime Integration Evidence Review'],
    'core/templates/session/SESSION_LEDGER.md': ['Runtime Integration / Production Readiness Summary'],
    'extensions/design-agent/entrypoints/default.md': ['Runtime integration and production-readiness design discipline'],
    'extensions/implementation-agent/entrypoints/default.md': ['Runtime integration implementation discipline'],
    'extensions/system-state-agent/entrypoints/default.md': ['Runtime integration system-state signals'],
    'docs/2-methodology/runtime-integration-and-production-readiness.md': ['current implementation level'],
}.items():
    body_i12 = (root/rel).read_text()
    for phrase in phrases:
        if phrase not in body_i12:
            print(f'FAIL: {rel} missing runtime integration/production-readiness phrase: {phrase}')
            sys.exit(1)

print('PASS: HIRMOS runtime integration/production-readiness static check')


# Vertical slice and status UX checks
for rel, phrases in {
    'core/protocol/VERTICAL_SLICE_AND_STATUS_UX.md': [
        'Delivery status model',
        'Next command recommendation rule',
        'Next phase recommendation rule',
        'Status command rule',
        'Close output rule',
    ],
    'core/templates/system/delivery/DELIVERY_PLAN.md': [
        'Delivery Decomposition',
        'Active Development Context',
        'Delivery Navigation',
        'Next recommended delivery',
        'Delivery Status Pointer Index',
    ],
    'core/templates/session/SESSION_LEDGER.md': [
        'Vertical Slice / Delivery Status Summary',
        'Command Output Summary',
        'Next recommended delivery',
        'Next recommended phase',
    ],
    'core/protocol/COMMANDS.md': [
        'Vertical slice and status UX discipline',
        'recommend exactly one primary next command',
    ],
    'docs/2-methodology/vertical-slice-and-status-ux.md': [
        'Delivery Units',
        'Simple by default',
        'Rigorous underneath',
        'Progressive disclosure',
    ],
}.items():
    body = (root / rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: {rel} missing vertical slice and status UX phrase: {phrase}')
            sys.exit(1)

print('PASS: HIRMOS validation/packaging static check')


# Close/archive accepted-state integrity checks
close_protocol = (root/'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md').read_text()
for phrase in [
    'Close transaction model',
    'Accepted-state records',
    'Archive manifest',
    'Post-close verification',
    'Abort close',
]:
    if phrase not in close_protocol:
        print(f'FAIL: CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md missing close/archive accepted-state integrity phrase: {phrase}')
        sys.exit(1)

for rel, phrases in {
    'core/templates/session/SESSION_LEDGER.md': ['Close / Archive / Accepted-State Integrity Summary', 'Post-close status consistency'],
    'core/commands/close.md': ['Accepted-state integrity gate', 'CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md'],
    'core/commands/status.md': ['Post-close status behavior', 'integrity conflict'],
    'core/protocol/SESSION_ARTIFACTS.md': ['Close / archive integrity extension', 'Archive history is not accepted state by itself'],
    'core/authority/ARTIFACT_MODEL.md': ['Accepted state and archive distinction'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['Close and archive evidence'],
    'extensions/system-state-agent/entrypoints/default.md': ['Close / archive integrity discipline'],
    'docs/2-methodology/close-archive-and-accepted-state.md': ['governed state transaction'],
    'docs/reference/artifact-model.md': ['Archive history vs accepted state'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: {rel} missing close/archive accepted-state integrity phrase: {phrase}')
            sys.exit(1)

for rel in ['system/accepted-state/CARRY_FORWARD.md', 'system/history/sessions/.gitkeep']:
    if not (root/rel).exists():
        print(f'FAIL: missing close/archive system scaffold: {rel}')
        sys.exit(1)

print('PASS: HIRMOS close/archive accepted-state integrity static check')


# Implementation evidence and claim reconciliation checks
claim_protocol = (root/'core/protocol/CLAIM_RECONCILIATION.md').read_text()
for phrase in [
    'Claim status values',
    'CLAIMED_NOT_LOGGED',
    'USER_ENVIRONMENT_VERIFIED',
    'Final-file reconciliation',
    'Completion downgrade rule',
]:
    if phrase not in claim_protocol:
        print(f'FAIL: CLAIM_RECONCILIATION.md missing claim reconciliation phrase: {phrase}')
        sys.exit(1)

claim_template = (root/'core/templates/session/EVIDENCE.md').read_text()
for phrase in [
    'Claim Summary',
    'Final-File Reconciliation',
    'Command / Log Reconciliation',
    'Runtime Verification Reconciliation',
    'Downgraded Claims',
]:
    if phrase not in claim_template:
        print(f'FAIL: EVIDENCE.md missing claim reconciliation phrase: {phrase}')
        sys.exit(1)

for rel, phrases in {
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['Claim reconciliation', 'CLAIMED_NOT_LOGGED', 'USER_ENVIRONMENT_VERIFIED'],
    'core/protocol/SESSION_ARTIFACTS.md': ['Claim reconciliation artifact', 'final files'],
    'core/protocol/COMMANDS.md': ['Claim reconciliation command rule', 'chat-only summaries'],
    'core/authority/EXECUTION_CONTROL_GOVERNANCE.md': ['Claim reconciliation control'],
    'core/protocol/GOVERNED_CHECKPOINTS.md': ['Claim reconciliation checkpoint rule'],
    'core/templates/session/EVIDENCE.md': ['Claim Reconciliation', 'CLAIMED_NOT_LOGGED'],
    'core/templates/session/implementation-units/IU.md': ['Claim Reconciliation', 'PASS_WITH_LIMITATIONS'],
    'core/templates/session/SESSION_LEDGER.md': ['Claim Reconciliation Summary', 'claim reconciliation control'],
    'extensions/implementation-agent/entrypoints/default.md': ['Claim reconciliation discipline', 'user-environment verification'],
    'extensions/design-agent/entrypoints/default.md': ['Claim reconciliation inputs'],
    'extensions/system-state-agent/entrypoints/default.md': ['Claim reconciliation during state update'],
    'docs/2-methodology/implementation-evidence-and-claim-reconciliation.md': ['logged command passed', 'user environment verified'],
}.items():
    text = (root/rel).read_text()
    for phrase in phrases:
        if phrase not in text:
            print(f'FAIL: {rel} missing claim reconciliation phrase: {phrase}')
            sys.exit(1)

print('PASS: HIRMOS implementation evidence/claim reconciliation static check')


# Autonomous technical progress / progressive disclosure checks
autonomy = (root/'core/protocol/AUTONOMOUS_TECHNICAL_PROGRESS.md').read_text()
for phrase in [
    'attempt local technical progress before deferring',
    'Attempt-before-ask rule',
    'Progressive technical disclosure',
    'Technical decision recording',
    'PRODUCTION_PROVIDER_INTEGRATION',
]:
    if phrase not in autonomy:
        print(f'FAIL: AUTONOMOUS_TECHNICAL_PROGRESS.md missing autonomous technical progress phrase: {phrase}')
        sys.exit(1)

for rel, phrases in {
    'extensions/implementation-agent/entrypoints/default.md': ['Autonomous technical progress discipline', 'Attempt safe local technical progress before deferring it'],
    'extensions/design-agent/entrypoints/default.md': ['Autonomous technical authorization discipline', 'authorize safe local/default technical progress'],
    'extensions/system-state-agent/entrypoints/default.md': ['Autonomous technical discovery discipline', 'package scripts'],
    'core/templates/session/SESSION_SCOPE.md': ['Autonomous Technical Progress Authorization'],
    'core/authority/INTERACTION_POSTURE.md': ['Autonomous technical progress visibility'],
    'core/protocol/GOVERNED_CHECKPOINTS.md': ['Autonomous technical decision checkpoints'],
    'core/protocol/COMMANDS.md': ['Autonomous technical progress command rule'],
    'docs/2-methodology/autonomous-technical-progress.md': ['Autonomous Technical Progress'],
}.items():
    body = (root/rel).read_text()
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: {rel} missing autonomous technical progress phrase: {phrase}')
            sys.exit(1)

for stack in ['generic','nextjs-typescript','python-backend']:
    body = (root/'stacks'/stack/'STACK_COMMANDS.md').read_text()
    if 'Autonomous technical progress guidance' not in body:
        print(f'FAIL: stack {stack} missing autonomous progress guidance')
        sys.exit(1)

print('PASS: HIRMOS autonomous technical progress/progressive disclosure static check')


# Consolidated durable invariant checks.
# These checks are organized by current framework responsibilities, not by historical implementation-plan labels.

def require_phrases(group, mapping):
    for rel, phrases in mapping.items():
        body = (root/rel).read_text()
        for phrase in phrases:
            if phrase.lower() not in body.lower():
                print(f'FAIL: {group}: {rel} missing required phrase: {phrase}')
                sys.exit(1)
    print(f'PASS: HIRMOS {group} static check')

require_phrases('archive/session-state integrity', {
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['Normalize the archived session state', 'pre_close_session_state_recorded', 'Close-time validator gate'],
    'core/templates/session/SESSION_LEDGER.md': ['archive-session-state-normalized'],
    'core/commands/close.md': ['Archive and session-state integrity invariant', 'Normalize the archived `SESSION_STATE.json`'],
})

require_phrases('durable current-system-state merge and accepted-state invariants', {
    'core/protocol/CURRENT_SYSTEM_STATE.md': ['canonical accepted current truth', 'Required accepted-state artifacts', 'Accepted-state tracks', 'Close blocking rules', 'Accepted-state navigation and latest-close metadata live in `CURRENT_SYSTEM_STATE.md`', 'Accepted-State Artifact Invariants', 'Work History Ledger', 'Source Artifact Index'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['Product State', 'Delivery State', 'Runtime Integration State', 'Production Readiness State', 'Work History Ledger', 'Source Artifact Index'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['CURRENT_SYSTEM_STATE.md', 'conditional `DECISION_LOG.md`', 'accepted-state invariant'],
    'core/templates/session/SESSION_LEDGER.md': ['Current-State Execution Controls', 'Invariant / Canonical Value Controls'],
    'core/commands/close.md': ['Durable current-system-state merge invariant', 'accepted-state navigation and latest-close metadata'],
    'core/commands/status.md': ['accepted current-state status', 'status invariant and canonical-value reporting'],
    'extensions/system-state-agent/entrypoints/default.md': ['current-state method responsibilities', 'accepted-state invariant and canonical-value responsibilities'],
    'docs/2-methodology/durable-current-system-state.md': ['Durable Current System State', 'supporting artifacts', 'Accepted-state invariants and canonical values'],
})

for rel in ['core/templates/system/CURRENT_SYSTEM_STATE.md']:
    body = (root/rel).read_text()
    for phrase in ['Accepted-State Artifact Invariants:', 'Use canonical runtime posture values', 'Use canonical evidence states']:
        if phrase.lower() not in body.lower():
            print(f'FAIL: accepted-state invariant block: {rel} missing required phrase: {phrase}')
            sys.exit(1)
print('PASS: HIRMOS accepted-state invariant block preservation static check')

# contract-centered artifact model contract-centered artifact model checks
for rel in ['core/templates/system/CURRENT_SYSTEM_STATE.md']:
    body = (root/rel).read_text()
    for phrase in ['Accepted-State Navigation and Latest Close', 'accepted-state navigation, latest-close metadata, and current truth cannot drift']:
        if phrase.lower() not in body.lower():
            print(f'FAIL: accepted-state navigation: {rel} missing required phrase: {phrase}')
            sys.exit(1)
for rel in ['core/protocol/CURRENT_SYSTEM_STATE.md']:
    body = (root/rel).read_text()
    for phrase in ['active', 'resolved carry-forward', 'CARRY_FORWARD.md']:
        if phrase.lower() not in body.lower():
            print(f'FAIL: carry-forward lifecycle rule: {rel} missing required phrase: {phrase}')
            sys.exit(1)
print('PASS: HIRMOS accepted-state simplification static check')

# PROD-L8.30B close-time carry-forward triage checks
for rel, phrases in {
    'core/commands/close.md': ['Close-Time Carry-Forward Candidate Review', 'Carry-forward is a last-resort close disposition', 'AUTO_RESOLVED_NOW', 'USER_RESOLVED_NOW', 'APPROVED_CARRY_FORWARD', 'BLOCKING_UNRESOLVED', 'NO_LONGER_APPLIES'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['Close-time carry-forward triage doctrine', 'Carry-forward is a last-resort close disposition', 'APPROVED_CARRY_FORWARD', 'A post-close `hirmos start` recommendation is valid only'],
    'core/templates/session/SESSION_LEDGER.md': ['Close-Time Carry-Forward Candidate Review', 'Safe to resolve now?', 'User approval for deferral'],
    'core/templates/session/SESSION_SCOPE.md': ['Carry-forward candidate review completed', 'Approved carry-forward required after triage'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['Close-time carry-forward triage must first auto-resolve safe candidates'],
    'core/protocol/COMMANDS.md': ['Close-Time Carry-Forward Candidate Review'],
    'core/templates/checkpoints/SESSION_BASELINE_CHECKPOINT_OUTPUT.md': ['To continue from this pause:', 'Reply exactly: Stop / do not continue'],
    'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md': ['To continue from this pause:', 'Reply exactly: Stop / do not continue'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.30B {rel} missing carry-forward triage phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.30B close-time carry-forward triage static check')


# PROD-L8.17 protocol ownership and validator minimality checks.
# These checks protect the simplification decision, not historical wording.
for rel, phrases in {
    'core/protocol/COMMANDS.md': [
        'Protocol ownership matrix',
        'one canonical owner per concern',
        'Do not copy full rules into multiple protocol files',
    ],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': [
        'Validator minimality classes',
        'Authority-safety',
        'Freshness/concordance',
        'Structural/status',
        'Exact wording',
        'Release-marker / plan-marker',
    ],
    'docs/reference/runtime-surfaces.md': [
        'Protocol ownership and minimality',
        'fewer duplicate rules',
    ],
    'docs/3-extend-contribute/validation.md': [
        'Validator minimality guidance',
        'Avoid exact-prose checks unless the wording itself prevents an authority-safety failure',
    ],
}.items():
    body = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'protocol ownership / validator minimality: {rel} missing structural phrase: {phrase}')
print('PASS: HIRMOS protocol ownership and validator minimality static check')


# PROD-L8.18 capability taxonomy and source authority matrix checks.
for rel, phrases in {
    'core/protocol/CAPABILITY_ROUTING.md': [
        'PROD-L8.18 Capability Taxonomy',
        'Canonical capability families',
        'Current-state understanding',
        'Delivery and phase shaping',
        'Session scope and design',
        'Implementation execution and review',
        'Accepted-state update',
        'Capability manifests remain the dispatch source of truth',
    ],
    'docs/3-extend-contribute/capabilities-and-entrypoints.md': [
        'Capability taxonomy and aliases',
        'stable dispatch identifiers',
        'documentation aliases only',
    ],
    'core/protocol/REQUIREMENTS.md': [
        'PROD-L8.18 Source Authority Location Matrix',
        'use the narrowest authority that can safely own the concern',
        'generated requirements/design/system-scope synthesis is not source authority',
    ],
    'docs/2-methodology/artifact-authority.md': [
        'Source authority location matrix',
        'CURRENT_SYSTEM_STATE.md is the accepted-state navigation authority',
        'Use the narrowest source authority that can safely own the concern',
    ],
    'docs/reference/runtime-surfaces.md': [
        'Capability taxonomy and source authority minimality',
        'capability families',
        'Source authority is kept at the narrowest safe level',
    ],
}.items():
    body = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'capability taxonomy / source authority matrix: {rel} missing structural phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.18 capability taxonomy and source authority matrix static check')


session_dir = root / 'session'
allowed_idle_files = {
    '.gitkeep',
    'SESSION_STATE.json',
    'bootstrap/.gitkeep',
    'implementation-units/.gitkeep',
}
required_idle_files = set(allowed_idle_files)
actual_session_files = {
    str(path.relative_to(session_dir))
    for path in session_dir.rglob('*')
    if path.is_file()
}
missing_idle = sorted(required_idle_files - actual_session_files)
if missing_idle:
    fail('session scaffold missing idle sentinel(s): ' + ', '.join(missing_idle))

session_state_path = session_dir / 'SESSION_STATE.json'
session_state = json.loads(session_state_path.read_text())
if session_state.get('status') == 'idle':
    stale = sorted(actual_session_files - allowed_idle_files)
    if stale:
        fail('session scaffold invariant: active-session artifact(s) present while SESSION_STATE.status is idle: ' + ', '.join(stale))
else:
    session_focus = session_state.get('session_focus')
    if 'SESSION_LEDGER.md' not in actual_session_files:
        fail('active session missing canonical root artifact: SESSION_LEDGER.md')
    if session_focus == 'delivery_baseline':
        if 'SESSION_SCOPE.md' in actual_session_files:
            fail('delivery_baseline focus must not create SESSION_SCOPE.md before bounded phase/session scope exists')
        if 'unresolved-items.md' in actual_session_files:
            fail('delivery_baseline focus must store delivery unresolved items under system/delivery/<delivery-id>/unresolved-items.md, not session/unresolved-items.md')

        plan_candidate = root / 'system' / 'delivery' / 'DELIVERY_PLAN.md'
        if plan_candidate.exists() and _delivery_plan_has_pre_acceptance_active_delivery_wording(plan_candidate.read_text(errors='ignore')):
            fail('delivery_baseline focus delivery wording conflict: pre-acceptance delivery must be labeled Candidate/Proposed/Under Baseline Review, not Active Delivery')
    else:
        for rel in ['SESSION_SCOPE.md', 'unresolved-items.md']:
            if rel not in actual_session_files:
                fail(f'active session missing canonical root artifact: {rel}')

required_canonical_templates = [
    'core/templates/session/SESSION_SCOPE.md',
    'core/templates/session/SESSION_LEDGER.md',
    'core/templates/session/unresolved-items.md',
    'core/templates/session/implementation-units/IU.md',
]
for rel in required_canonical_templates:
    if not (root / rel).exists():
        fail(f'canonical template missing: {rel}')

# Session close verification must be embedded in the Session Scope under the strict-necessity model.
session_scope = (root / 'core/templates/session/SESSION_SCOPE.md').read_text()
execution_template = (root / 'core/templates/session/SESSION_LEDGER.md').read_text()
for phrase in [
    'Session Satisfaction Review and Close Verification',
    'Promised work register',
    'Verified work register',
    'Promised vs verified coverage matrix',
    'Does the actual completed work satisfy 100% of `SESSION_SCOPE.md`?',
    'Fail-closed result',
]:
    if phrase.lower() not in session_scope.lower():
        fail(f'SESSION_SCOPE.md missing embedded close verification phrase: {phrase}')
for phrase in [
    'Close / Archive / Reset Invariant Controls',
    'Fail-closed rule',
]:
    if phrase not in execution_template:
        fail(f'SESSION_LEDGER.md missing strict-necessity close execution phrase: {phrase}')

# Unresolved register must remain a governed root artifact and must not be replaced by SESSION_SCOPE summary.
unresolved_template = (root / 'core/templates/session/unresolved-items.md').read_text()
for phrase in [
    'This register is authoritative for unresolved-item details',
    'Required Item Detail Blocks',
    'Disposition History',
    'Revalidation point:',
]:
    if phrase not in unresolved_template:
        fail(f'unresolved-items.md missing governed-register phrase: {phrase}')
for phrase in [
    'This section is only a control summary',
    'HIRMOS must not infer unresolved-item details from this summary',
    'This summary must not contain item-level detail rows',
]:
    if phrase not in session_scope:
        fail(f'SESSION_SCOPE.md unresolved control summary too weak/missing phrase: {phrase}')

# Implementation-unit consolidation must be structural.
iu_template = (root / 'core/templates/session/implementation-units/IU.md').read_text()
for phrase in [
    'Unit Scope / Authority',
    'LLM Write Permission:',
    'Execution Record',
    'Unit Review',
    'Retries',
    'Does the actual implementation satisfy 100% of this implementation unit authority record?',
]:
    if phrase not in iu_template:
        fail(f'IU.md missing consolidated implementation-unit phrase: {phrase}')

# Reference docs must state the canonical runtime surfaces without compatibility guidance.
runtime_surfaces = (root / 'docs/reference/runtime-surfaces.md').read_text()
for phrase in [
    '_hirmos/session/SESSION_SCOPE.md',
    '_hirmos/session/unresolved-items.md',
    'self-contained `implementation-units/IU-xx.md`',
    'accepted-state navigation in `CURRENT_SYSTEM_STATE.md`',
]:
    if phrase not in runtime_surfaces:
        fail(f'runtime-surfaces doc missing canonical reference: {phrase}')


# SESSION_LEDGER command ledger integrity checks.
execution_template = (root / 'core/templates/session/SESSION_LEDGER.md').read_text()
command_state_protocol = (root / 'core/protocol/COMMAND_STATE_MACHINE.md').read_text()
continue_command = (root / 'core/commands/continue.md').read_text()
close_command = (root / 'core/commands/close.md').read_text()
status_command = (root / 'core/commands/status.md').read_text()

for phrase in [
    'Append-Only Ledger Covenant',
    'Forbidden edits:',
    'Control Mutation Ledger',
    'Ledger Integrity Self-Validation',
    'Were all previous continuation pass records preserved?',
    'Continuation pass append requirements:',
    'SESSION_STATE.json.continuation_pass',
]:
    if phrase not in execution_template:
        fail(f' SESSION_LEDGER.md missing append-only ledger phrase: {phrase}')

for phrase in [
    'SESSION_LEDGER append-only ledger requirements',
    'every `hirmos continue` appends a continuation pass record',
    'control status changes are appended to a control mutation ledger',
    'implementation-complete and close claims require ledger integrity self-validation',
]:
    if phrase not in command_state_protocol:
        fail(f' COMMAND_STATE_MACHINE.md missing ledger invariant phrase: {phrase}')

for phrase in [
    'Append-only ledger gate',
    'identify the latest recorded continuation pass number',
    'compare it to `SESSION_STATE.json.continuation_pass`',
    'append the control mutation and ledger integrity records',
    'Do not replace an earlier continuation pass',
]:
    if phrase not in continue_command:
        fail(f' hirmos continue command missing ledger discipline phrase: {phrase}')

for phrase in [
    'ledger integrity self-validation',
    'latest pass number concordant with `SESSION_STATE.json.continuation_pass`',
]:
    if phrase not in close_command:
        fail(f' hirmos close command missing ledger close phrase: {phrase}')

for phrase in [
    'must report ledger integrity',
    'It must not mutate the ledger',
]:
    if phrase not in status_command:
        fail(f' hirmos status command missing ledger status phrase: {phrase}')


# PROD-L8.32X continue pass delta recording and scope amendment concordance
for phrase in [
    'classify every `hirmos continue` invocation before action',
    'Continue Pass Delta Recording Gate',
    'if the pass changes accepted authority, append the corresponding `SESSION_SCOPE.md` authority delta before implementation continues',
]:
    if phrase not in continue_command:
        fail(f'PROD-L8.32X hirmos continue command missing pass-delta phrase: {phrase}')
for phrase in [
    'Every `hirmos continue` is a governed pass',
    'SESSION_STATE.json.continuation_pass` must equal the latest pass number',
    'CLOSE_PREPARATION',
]:
    if phrase not in command_state_protocol:
        fail(f'PROD-L8.32X COMMAND_STATE_MACHINE.md missing pass classification phrase: {phrase}')
for phrase in [
    'Every `hirmos continue` is a governed pass and must be classified before action',
    'Pass concordance rule: latest pass number in this register must match `SESSION_STATE.json.continuation_pass`',
    'AUTHORITY_DELTA_APPENDED',
]:
    if phrase not in execution_template:
        fail(f'PROD-L8.32X SESSION_LEDGER.md missing pass register phrase: {phrase}')
_session_scope_template = (root / 'core/templates/session/SESSION_SCOPE.md').read_text(errors='ignore')
for phrase in [
    'continuation authority deltas',
    'changes accepted authority',
    'Same-scope corrections that do not change accepted authority belong in `SESSION_LEDGER.md`',
]:
    if phrase not in _session_scope_template:
        fail(f'PROD-L8.32X SESSION_SCOPE.md missing continuation authority delta phrase: {phrase}')


def _legacy_archive_latest_pass(ledger_text: str) -> int | None:
    nums: list[int] = []
    # Preserve the pre-I1a archived concordance verdict for existing evidence.
    # Never use this lexical interpretation for an active session.
    for line in ledger_text.splitlines():
        m = re.match(r'(?i)^\|\s*(\d+)\s*\|\s*hirmos continue\s*\|', line)
        if m:
            nums.append(int(m.group(1)))
        h = re.match(r'(?i)^###\s+Continue Pass\s+(\d+)\b', line)
        if h:
            nums.append(int(h.group(1)))
    return max(nums) if nums else None


# PROD-L8.32Z start command non-implementation boundary and baseline acceptance gate
_l832z_required = {
    'AGENTS.md': [
        'Pre-edit safety',
        'Detailed user instructions are scope input, not implementation authorization',
        '`hirmos start` is non-implementation',
        'IU_EXECUTION_AUTHORIZED',
    ],
    'core/commands/start.md': [
        'PROD-L8.32Z Start Non-Implementation Boundary',
        '`hirmos start` is a non-implementation command',
        'scope input, not implementation authorization',
        'must not edit project/source files outside `_hirmos/`',
    ],
    'core/commands/continue.md': [
        'PROD-L8.32Z Baseline Acceptance Gate',
        'Accepted baseline authority is necessary but not always sufficient for implementation',
        'baseline acceptance authorizes IU planning/materialization only',
        'IU_EXECUTION_AUTHORIZED',
    ],
    'core/protocol/COMMAND_STATE_MACHINE.md': [
        'Material project/source edit authority',
        'Detailed user instructions are scope input, not implementation authorization',
        'Accepted baseline authority is necessary before implementation, but it does not weaken the IU Planning / IU Execution boundary',
        'must not self-accept the baseline',
    ],
    'core/protocol/COMMANDS.md': [
        'PROD-L8.32Z Start Non-Implementation Boundary',
        'Implementation details inside a start request are scope input only',
        'accepted baseline authority recorded in `SESSION_SCOPE.md` and `SESSION_LEDGER.md`',
    ],
    'core/templates/session/SESSION_SCOPE.md': [
        'Detailed user instructions are scope input, not implementation authorization',
        'Baseline acceptance authority recorded',
        'Material project/source edit authorization',
        'Accepted baseline authority is required before any material project/source edit',
    ],
    'core/templates/session/SESSION_LEDGER.md': [
        'Start / Baseline Pre-Edit Gate',
        'BASELINE_ACCEPTED_OR_AMENDED',
        'PRE_MATERIAL_EDIT_GATE',
        'detailed user instructions are scope input, not implementation authorization',
    ],
    'core/templates/checkpoints/START_CHECKPOINT_OUTPUT.md': [
        'implementation still cannot begin until the applicable implementation gate is satisfied',
        'Do not edit project/source files during `hirmos start`',
    ],
    'integrations/agent-tools/README.md': [
        '## Pre-edit gate propagation',
        'agents`, `claude`, `cursor`, `copilot`, `codex`, `opencode`, `gemini`, `windsurf`, and `kiro`',
    ],
    'tools/test_l832z_start_boundary_gate.py': [
        'Focused fixtures for PROD-L8.32Z start non-implementation boundary',
        'expected at least 3 L8.32Z focused cases',
    ],
    'tools/fixtures/README.md': [
        '## Start Non-Implementation Boundary Fixtures',
        'start command cannot edit project/source files before accepted baseline authority',
    ],
}
for _rel, _phrases in _l832z_required.items():
    _p = root / _rel
    if not _p.exists():
        fail(f'PROD-L8.32Z missing surface: {_rel}')
    _body = _p.read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            fail(f'PROD-L8.32Z {_rel} missing phrase: {_phrase}')

# All registry integrations must inherit the pre-edit gate through their template, including shared-target integrations.
_registry_path = root / 'integrations/agent-tools/registry.json'
try:
    _registry = json.loads(_registry_path.read_text(errors='ignore'))
except Exception as exc:
    fail(f'PROD-L8.32Z integration registry invalid JSON: {exc}')
_integrations = _registry.get('integrations', {})
_expected_integrations = {'agents','claude','cursor','copilot','codex','opencode','gemini','windsurf','kiro'}
if set(_integrations) != _expected_integrations:
    fail(f'PROD-L8.32Z expected exactly current integration set {_expected_integrations}, found {set(_integrations)}')
for _name, _cfg in _integrations.items():
    _template = _cfg.get('template')
    if not _template:
        fail(f'PROD-L8.32Z integration {_name} missing template')
    _template_path = root / 'integrations/agent-tools' / _template
    if not _template_path.exists():
        fail(f'PROD-L8.32Z integration {_name} template missing: {_template}')
    _body = _template_path.read_text(errors='ignore')
    for _phrase in ['HIRMOS pre-edit gate', '`hirmos start` is non-implementation', 'scope input, not implementation authorization', 'IU_EXECUTION_AUTHORIZED']:
        if _phrase.lower() not in _body.lower():
            fail(f'PROD-L8.32Z integration {_name} template missing pre-edit phrase: {_phrase}')

# ---------------------------------------------------------------------------
# Structural IU execution-authorization gate evaluation.
#
# One definition of "IU execution is authorized", shared by the PROD-L8.32Z,
# PROD-L8.33A and PROD-L8.32K runtime guards. It reads existing artifacts only:
#   - SESSION_LEDGER.md "IU Planning / IU Execution Boundary Record": exactly one
#     IU_EXECUTION_AUTHORIZED gate record, read by its named Gate and Status
#     columns (inside that section a whole-line `IU_EXECUTION_AUTHORIZED: <STATUS>`
#     field is the compact form), and exactly one IU_PLANNING_COMPLETE row;
#   - SESSION_LEDGER.md "Continuation Pass Register": the single typed
#     IU_EXECUTION_AUTHORIZATION pass, recorded as a `hirmos continue` user
#     continuation with an evidence pointer, the baseline / IU-planning pass before
#     it, and the order of the passes. The pass Result is an outcome summary, not an
#     authorization record;
#   - SESSION_LEDGER.md "Material Edit Start Record": the recorded first-edit pass;
#   - SESSION_STATE.json continuation_pass and implementation-units/IU-*.md;
#   - "PROD-L8.32K Runtime Boundary Validation Record" YES_INVALID marker.
# Narrative text, headings, fenced examples and words in other columns are never
# authorization evidence. These records remain model-writable Markdown: a
# structural PASS is a consistency result. It does not prove that a human
# approved anything and it is not a native-dispatch admission signal.
# ---------------------------------------------------------------------------
VALIDATION_NOTICES = []

# The Continuation Pass Register `Result` is the pass's outcome summary. It may be a sentence or
# a status and it is not an authorization record: authorization is the gate record together
# with the typed decision pass, never a phrase in Result. The only thing read from Result is an
# explicit status that says the decision has not been made or was refused. That contradicts a
# PASS gate. Nothing is inferred from prose.


def notice(message: str):
    """Report a non-failing, explicitly labelled observation. A notice is never a PASS."""
    VALIDATION_NOTICES.append(message)
    print('NOTICE: ' + message)


def _is_archived_session_dir(session_dir) -> bool:
    return session_dir != root / 'session'


def _recorded_final_close(scope_text, ledger_text):
    for section in _md_sections(scope_text, 'Close verdict'):
        for value in _md_fields(section, 'Verdict'):
            verdict = _leading_status(value, ('ACCEPTED', 'PARTIAL', 'BLOCKED', 'FAILED', 'PENDING'))[0]
            if verdict in ('ACCEPTED', 'PARTIAL'):
                return True
    for value in _md_fields(_md_content(ledger_text), 'Close result'):
        if re.match(r'CLOSED(?:_[A-Z]+)?' + _MD_TOKEN_END, value.strip('`* ')):
            return True
    return False


_COMPLETION_STAGES = ('implementation_complete', 'close_ready')

def _l832k_completion_stage_claimed(session_dir):
    """Match the machine stage, including preserved pre-close state in an archive."""
    names = ('SESSION_STATE.json', 'PRE_CLOSE_SESSION_STATE.json') if _is_archived_session_dir(session_dir) else ('SESSION_STATE.json',)
    return any(_session_state_value(session_dir, 'lifecycle_stage', name) in _COMPLETION_STAGES for name in names)


_CHECK_COMPLETION_CANDIDATE = sys.argv[1:] == ['--check-completion-candidate']
if _CHECK_COMPLETION_CANDIDATE:
    _active = root / 'session'
    if _session_state_value(_active, 'status') != 'active' or not _l832k_completion_stage_claimed(_active):
        sys.exit('FAIL: --check-completion-candidate requires an active implementation_complete or close_ready session')
    if not (_active / 'SESSION_LEDGER.md').is_file() or not (_active / 'SESSION_SCOPE.md').is_file():
        sys.exit('FAIL: --check-completion-candidate requires active SESSION_LEDGER.md and SESSION_SCOPE.md')


def _checking_completion_candidate(session_dir):
    return _CHECK_COMPLETION_CANDIDATE and not _is_archived_session_dir(session_dir)


_ACTIVE_COMPLETION_CLAIM = re.compile(
    r'(?im)^ {0,3}(?:[-*+]\s+)?'
    r'(?:(?:Result|Terminal state|Lifecycle stage):[ \t]*)?'
    r'(?:Implementation[ _-]Complete|Ready to Close|close[_-]ready)\b(?:[. \t]*$|[.—–])'
    r'|^ {0,3}(?:[-*+]\s+)?(?:Implementation complete|Close readiness):[ \t]*(?:YES|PASS|READY)\b'
)


def _active_lifecycle_claim(session_dir, execution_body):
    if _l832k_completion_stage_claimed(session_dir):
        return True
    if _ACTIVE_COMPLETION_CLAIM.search(_md_content(execution_body)):
        return True
    scope = _read_optional_text(session_dir / 'SESSION_SCOPE.md')
    return _recorded_final_close(scope, execution_body)


def _archive_recorded_deviation(session_dir):
    """The existing explicit deviation route, read from the archive's own manifest:
    the close did not claim normal success and names an unresolved failure class."""
    try:
        manifest = (session_dir / 'ARCHIVE_MANIFEST.md').read_text(errors='ignore')
    except OSError:
        return None
    def control(section, key, value, label, permitted):
        matches = [
            _named_cell(header, cells, value)
            for header, rows in _owner_tables(manifest, section)
            for cells in rows if (_named_cell(header, cells, key) or '').lower() == label
        ]
        return matches[0] if len(matches) == 1 and matches[0] in permitted else None

    verdict = control('Final Archive Verdict', 'field', 'value', 'archive manifest verdict',
                      ('ACCEPTED', 'PARTIAL', 'BLOCKED', 'ABORT_HISTORY_ONLY'))
    normal = control('Final Archive Verdict', 'field', 'value', 'close output may claim normal close success', ('YES', 'NO'))
    failure = control('Pre-Archive Validation and Archive Immutability', 'check', 'result',
                      'failure class, if unresolved',
                      ('ACTIVE_FIXABLE', 'ARCHIVE_TRANSACTION_REPAIRABLE', 'ARCHIVE_HISTORICAL_IMMUTABLE', 'NOT_APPLICABLE'))
    if verdict in ('PARTIAL', 'BLOCKED', 'ABORT_HISTORY_ONLY') and normal == 'NO' and failure in ('ACTIVE_FIXABLE', 'ARCHIVE_HISTORICAL_IMMUTABLE'):
        return f'ARCHIVE_MANIFEST.md verdict {verdict}, normal close success not claimed, failure class {failure}'
    return None


def _report_session_finding(session_dir, message: str, *, source) -> None:
    """Fail for the active session and for an archived session alike.

    Location under system/history, session IDs, dates and file hashes do not
    establish that an archive was accepted earlier, so an archive gets no
    exemption for being an archive. The one non-failing case is the existing
    explicit deviation route: the archive's own manifest records a non-normal
    close with an unresolved failure class. That finding is disclosed as a
    limitation of a close that never claimed to be clean. Archives are never
    rewritten; the source identity is printed either way."""
    if not _is_archived_session_dir(session_dir):
        fail(message)
        return
    try:
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
    except OSError:
        digest = 'unreadable'
    identity = f'{source.relative_to(root)} sha256={digest}'
    deviation = _archive_recorded_deviation(session_dir)
    if deviation:
        notice(f'{message} [recorded archive deviation: {deviation}; archive not rewritten; not a clean close; {identity}]')
    else:
        fail(f'{message} [archived session: immutable evidence, do not rewrite; {identity}]')


def _archive_equivalent_register(ledger_text, number):
    """A narrow representation-compatible pass record, never an authority fallback."""
    rows, problems = _continuation_register(ledger_text)
    return rows if not _pass_register_problem(rows, problems, number) else None


def _iu_pass_register_rows(ledger_text: str, session_dir=None) -> list:
    if session_dir is not None and _is_archived_session_dir(session_dir):
        # Legacy archives retain their original reader when no coherent register
        # can be read. This is a compatibility boundary, not active admission.
        number = _session_state_value(session_dir, 'continuation_pass')
        if type(number) is int:
            rows = _archive_equivalent_register(ledger_text, number)
            if rows is not None:
                return rows
        return _legacy_archive_pass_rows(ledger_text)
    return _continuation_register(ledger_text)[0]


def _legacy_archive_pass_rows(ledger_text: str) -> list:
    """Rows of the Continuation Pass Register: pass number, pass types, command, evidence pointer
    and Result text, and whether the pass type itself is a blocked or declined pass."""
    rows = []
    for header, data in _owner_tables(ledger_text, 'Continuation Pass Register'):
        if header.count('pass') != 1 or header.count('pass type') != 1:
            continue
        pass_col, type_col = header.index('pass'), header.index('pass type')
        for cells in data:
            if len(cells) <= max(pass_col, type_col):
                continue
            number = re.match(r'\d+' + _MD_TOKEN_END, _md_plain(cells[pass_col]))
            if not number:
                continue
            type_cell = _md_plain(cells[type_col])
            lead = re.match(r'[A-Z_]+(?:[ \t]*[+/,&][ \t]*[A-Z_]+)*' + _MD_TOKEN_END, type_cell)
            types = re.findall(r'[A-Z_]+', lead.group(0)) if lead else []
            note = type_cell[lead.end():] if lead else ''
            if any(pass_type not in _IU_PASS_TYPES for pass_type in types) or (note.strip() and not re.match(_MD_NOTE_START, note)):
                types, note = [], ''  # not a readable pass type: never an authorization
            rows.append({
                'number': int(number.group(0)),
                'types': types,
                'raw': _named_cell(header, cells, 'result') or '',
                'command': _named_cell(header, cells, 'command'),
                'evidence': _named_cell(header, cells, 'evidence pointer'),
                'type_declined': bool('BLOCKED' in types or re.search(r"(?i)\b(?:not|declin\w*|reject\w*|denied|refus\w*)\b|n't", note)),
            })
    return rows


_active_state_path = root / 'session/SESSION_STATE.json'
_active_ledger_path = root / 'session/SESSION_LEDGER.md'
if _active_state_path.exists():
    try:
        _active_state = json.loads(_active_state_path.read_text(errors='ignore'))
    except (ValueError, OSError):
        _active_state = {}  # JSON error is reported by the state validator.
    _state_pass = _active_state.get('continuation_pass') or 0
    if (type(_state_pass) is int and _state_pass > 0) or _active_state.get('status') in {'active', 'blocked'}:
        if not _active_ledger_path.exists():
            fail('PROD-L8.32X FACT: session/SESSION_LEDGER.md is missing for the active session')
        else:
            _register, _problems = _continuation_register(_active_ledger_path.read_text(errors='ignore'))
            _problem = _pass_register_problem(_register, _problems, _state_pass)
            if _problem:
                fail(f'PROD-L8.32X FACT: session/SESSION_LEDGER.md Continuation Pass Register: {_problem} (SESSION_STATE.json continuation_pass={_state_pass})')

_history_root = root / 'system/history/sessions'
if _history_root.exists():
    for _state_path in _history_root.glob('*/SESSION_STATE.json'):
        try:
            _arch_state = json.loads(_state_path.read_text(errors='ignore'))
        except Exception:
            continue
        _arch_pass = int(_arch_state.get('continuation_pass') or 0)
        if _arch_pass <= 0:
            continue
        _ledger_path = _state_path.parent / 'SESSION_LEDGER.md'
        if not _ledger_path.exists():
            fail(f'PROD-L8.32X archived session missing SESSION_LEDGER.md for continuation concordance: {_state_path.parent.relative_to(root)}')
            continue
        _latest = _legacy_archive_latest_pass(_ledger_path.read_text(errors='ignore'))
        if (_latest != _arch_pass and _archive_equivalent_register(_ledger_path.read_text(errors='ignore'), _arch_pass) is None):
            fail(f'PROD-L8.32X archived continuation pass mismatch in {_state_path.parent.relative_to(root)}: SESSION_STATE continuation_pass={_arch_pass}, ledger latest pass={_latest}')

print('PASS: HIRMOS PROD-L8.32X continue pass delta recording and scope amendment concordance static/runtime check')


def _iu_execution_gate(session_dir, ledger_text: str) -> dict:
    # The active and archived callers retain their own pass-history policy.
    return _evaluate_iu_execution_gate(
        session_dir, ledger_text, _iu_pass_register_rows(ledger_text, session_dir),
        archived=_is_archived_session_dir(session_dir),
    )


# Runtime generated-session guard: a start/readiness session must not show material edits before accepted baseline authority.
def _legacy_archive_scope_accepted(scope_text: str) -> bool:
    return bool(re.search(r'Scope status:\s*(ACCEPTED|AMENDED)\b', scope_text, re.I) or re.search(r'Baseline acceptance authority recorded:\s*(YES|PASS|ACCEPTED)', scope_text, re.I) or re.search(r'BASELINE_ACCEPTED_OR_AMENDED\s*\|[^\n]*\b(PASS|YES)', scope_text, re.I))

def _legacy_archive_ledger_accepted(ledger_text: str) -> bool:
    return bool(re.search(r'BASELINE_ACCEPTED_OR_AMENDED\s*\|[^\n]*\b(PASS|YES)', ledger_text, re.I) or re.search(r'\|\s*\d+\s*\|\s*hirmos continue\s*\|\s*(ACCEPTANCE_ONLY|SCOPE_AMENDMENT)\s*\|[^\n]*(AUTHORITY_DELTA_APPENDED|BASELINE_ACCEPTED|ACCEPTED)', ledger_text, re.I) or re.search(r'baseline\s+(?:accepted|amended)\s*:\s*(YES|PASS|ACCEPTED)', ledger_text, re.I))


def _l832z_generated_session_dirs():
    _dirs = []
    _history = root / 'system/history/sessions'
    if _history.exists():
        for _child in sorted(_history.iterdir()):
            if _child.is_dir() and ((_child / 'SESSION_LEDGER.md').exists() or (_child / 'SESSION_STATE.json').exists()):
                _dirs.append(_child)
    _active = root / 'session'
    if _active.exists() and ((_active / 'SESSION_LEDGER.md').exists() or (_active / 'SESSION_SCOPE.md').exists()):
        try:
            _st = json.loads((_active / 'SESSION_STATE.json').read_text(errors='ignore')) if (_active / 'SESSION_STATE.json').exists() else {}
        except Exception:
            _st = {}
        if _st.get('status') in {'active', 'blocked'} or int(_st.get('continuation_pass') or 0) > 0:
            _dirs.append(_active)
    return _dirs

for _session_dir in _l832z_generated_session_dirs():
    _scope_txt = (_session_dir / 'SESSION_SCOPE.md').read_text(errors='ignore') if (_session_dir / 'SESSION_SCOPE.md').exists() else ''
    _ledger_txt = (_session_dir / 'SESSION_LEDGER.md').read_text(errors='ignore') if (_session_dir / 'SESSION_LEDGER.md').exists() else ''
    _combined = _scope_txt + '\n' + _ledger_txt
    if not _l832z_has_material_edit_signal(_md_content(_combined)):
        continue
    if _is_archived_session_dir(_session_dir):
        _baseline_ok = _legacy_archive_scope_accepted(_scope_txt) and _legacy_archive_ledger_accepted(_ledger_txt)
        if not _baseline_ok:
            _number = _session_state_value(_session_dir, 'continuation_pass')
            _rows = _archive_equivalent_register(_ledger_txt, _number) if type(_number) is int else None
            if _rows is not None:
                _decision, _problem = _baseline_acceptance_pass(_scope_txt, _ledger_txt, _rows, _number)
                if _decision is not None and _iu_pass_result_conflict(_decision['raw']) not in ('DECLINED', 'REJECTED', 'DENIED'):
                    # A newly closed, equivalent formatted record must remain
                    # readable. Only normalize a structurally established fact
                    # into the legacy lexical spelling, never supply a missing
                    # authority or change an existing historical verdict.
                    _canonical_scope = 'Scope status: ' + _md_plain(_baseline_scope_values(_scope_txt)[0][0])
                    if _baseline_gate(_ledger_txt):
                        _canonical_ledger = '| BASELINE_ACCEPTED_OR_AMENDED | PASS |'
                    else:
                        _type = next(t for t in _decision['types'] if t in ('ACCEPTANCE_ONLY', 'SCOPE_AMENDMENT'))
                        _canonical_ledger = f"| {_decision['number']} | hirmos continue | {_type} | {_decision['scope_effect']} | {_decision['scope_impact']} |"
                    _baseline_ok = _legacy_archive_scope_accepted(_canonical_scope) and _legacy_archive_ledger_accepted(_canonical_ledger)
        if not _baseline_ok:
            fail(f'PROD-L8.32Z material edit before accepted baseline authority in {_session_dir.relative_to(root)}')
    else:
        _number = _session_state_value(_session_dir, 'continuation_pass')
        _decision, _problem = _baseline_acceptance_pass(_scope_txt, _ledger_txt, _iu_pass_register_rows(_ledger_txt), _number or 0)
        if _problem or _iu_pass_result_conflict(_decision['raw']) in ('DECLINED', 'REJECTED', 'DENIED'):
            fail(f'PROD-L8.32Z FACT: material edit before accepted baseline authority in {_session_dir.relative_to(root)}: {_problem or "recorded baseline refusal"}')
    _iu_mode_required = bool(re.search(r'Implementation units required:\s*YES|IU mode / IU planned:\s*YES|Planned IU ID', _scope_txt, re.I))
    if _iu_mode_required and not _iu_execution_gate(_session_dir, _ledger_txt)['edits_covered']:
        _report_session_finding(
            _session_dir,
            f'PROD-L8.32Z IU-mode material edit before IU_EXECUTION_AUTHORIZED in {_session_dir.relative_to(root)}',
            source=_session_dir / 'SESSION_LEDGER.md',
        )

print('PASS: HIRMOS PROD-L8.32Z start non-implementation boundary and baseline acceptance gate static/runtime check')


# PROD-L8.33A continue command integration gate and IU planning enforcement
_l833a_required = {
    'core/commands/continue.md': [
        'PROD-L8.33A Continue Command Integration Gate and IU Planning Enforcement',
        '`hirmos continue` must classify and gate before it codes',
        'If the user does not request implementation units, HIRMOS must still evaluate whether IUs are required',
        'record a concise no-IU rationale',
        'Never create IU files after material implementation to show compliance',
    ],
    'core/commands/status.md': [
        'PROD-L8.33A Status Command Read-Only Gate',
        '`hirmos status` is read-only',
        'exactly one recommended next command',
        'must not edit product/source files',
        'must not edit product/source files, advance lifecycle state, or backfill artifacts',
    ],
    'core/protocol/COMMANDS.md': [
        'PROD-L8.33A continue/status command integration gate',
        '`hirmos continue` must classify and gate before it codes',
        'stop at `IU Plan — Review or Change`',
        '`hirmos status` is read-only',
    ],
    'core/protocol/COMMAND_STATE_MACHINE.md': [
        'PROD-L8.33A Continue/Status Gate Invariant',
        'Baseline acceptance can permit implementation only when the active session does not require implementation units',
        'If implementation units are required or requested, baseline acceptance transitions to IU Planning',
        '`hirmos status` is read-only',
    ],
    'core/templates/session/SESSION_LEDGER.md': [
        'PROD-L8.33A Continue/Status Gate Notes',
        '`hirmos continue` must classify and gate before it codes',
        'If IUs are requested or required and no accepted IU plan exists',
        '`hirmos status` is read-only',
    ],
    'core/templates/session/SESSION_SCOPE.md': [
        'PROD-L8.33A Continue Implementation Gate',
        'IU required/requested decision',
        'No-IU rationale',
        'Material project/source edit authority',
    ],
    'integrations/agent-tools/README.md': [
        '## Continue/status command capsule propagation',
        'The `hirmos continue` capsule must state that `hirmos continue` must classify and gate before it codes',
        'The `hirmos status` capsule must state that `hirmos status` is read-only',
        '`agents`, `claude`, `cursor`, `copilot`, `codex`, `opencode`, `gemini`, `windsurf`, and `kiro`',
    ],
    'tools/test_l833a_continue_integration_gate.py': [
        'Focused fixtures for PROD-L8.33A continue command integration gate',
        'expected at least 3 L8.33A focused cases',
    ],
    'tools/fixtures/README.md': [
        '## Continue Command Integration Gate Fixtures',
        '`hirmos continue` must classify and gate before coding',
        '`hirmos status` as read-only',
    ],
}
for _rel, _phrases in _l833a_required.items():
    _p = root / _rel
    if not _p.exists():
        fail(f'PROD-L8.33A missing surface: {_rel}')
    _body = _p.read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            fail(f'PROD-L8.33A {_rel} missing phrase: {_phrase}')

# All integration templates must include direct continue/status capsules, not only a pointer to AGENTS.
try:
    _registry = json.loads((root / 'integrations/agent-tools/registry.json').read_text(errors='ignore'))
except Exception as exc:
    fail(f'PROD-L8.33A integration registry invalid JSON: {exc}')
_integrations = _registry.get('integrations', {})
for _name, _cfg in _integrations.items():
    _template = _cfg.get('template')
    _template_path = root / 'integrations/agent-tools' / _template
    if not _template_path.exists():
        fail(f'PROD-L8.33A integration {_name} template missing: {_template}')
        continue
    _body = _template_path.read_text(errors='ignore')
    for _phrase in [
        '## hirmos continue command gate',
        '`hirmos continue` must classify and gate before it codes',
        'If the user requests implementation units and no accepted IU plan exists',
        'If the user does not request implementation units, still evaluate whether IUs are required',
        'Never create IU files after material implementation to show compliance',
        '## hirmos status command gate',
        '`hirmos status` is read-only',
        'Do not backfill artifacts to make status appear clean',
    ]:
        if _phrase.lower() not in _body.lower():
            fail(f'PROD-L8.33A integration {_name} template missing command capsule phrase: {_phrase}')
    _lower = _body.lower()
    for _bad in ['miluna', 'menugen', 'govcon', 'government contracts', 'bedtime struggle']:
        if _bad in _lower:
            fail(f'PROD-L8.33A integration {_name} template contains project-specific term: {_bad}')

# Runtime guard: if material edits are claimed while IUs are planned/requested but not accepted/authorized, fail.
def _l833a_session_dirs():
    _dirs = []
    _history = root / 'system/history/sessions'
    if _history.exists():
        for _child in sorted(_history.iterdir()):
            if _child.is_dir() and ((_child / 'SESSION_LEDGER.md').exists() or (_child / 'SESSION_SCOPE.md').exists()):
                _dirs.append(_child)
    _active = root / 'session'
    if _active.exists() and ((_active / 'SESSION_LEDGER.md').exists() or (_active / 'SESSION_SCOPE.md').exists()):
        try:
            _st = json.loads((_active / 'SESSION_STATE.json').read_text(errors='ignore')) if (_active / 'SESSION_STATE.json').exists() else {}
        except Exception:
            _st = {}
        if _st.get('status') in {'active', 'blocked'} or int(_st.get('continuation_pass') or 0) > 0:
            _dirs.append(_active)
    return _dirs

def _l833a_ius_required_or_requested(scope: str, ledger: str) -> bool:
    scope_required = bool(re.search(r'Implementation units required\s*:\s*YES|IU required/requested decision\s*:\s*REQUIRED', scope, re.I))
    ledger_requested = bool(re.search(r'IU Planning requested by user|Implementation units requested by user|IU required/requested decision\s*:\s*REQUIRED', ledger, re.I))
    return scope_required or ledger_requested

def _l833a_iu_plan_accepted(ledger: str, scope: str) -> bool:
    text = ledger + '\n' + scope
    return bool(re.search(r'IU_PLAN_ACCEPTED\s*:\s*(?:PASS|YES|ACCEPTED)|IU plan status\s*:\s*ACCEPTED', text, re.I))

for _session_dir in _l833a_session_dirs():
    _scope = (_session_dir / 'SESSION_SCOPE.md').read_text(errors='ignore') if (_session_dir / 'SESSION_SCOPE.md').exists() else ''
    _ledger = (_session_dir / 'SESSION_LEDGER.md').read_text(errors='ignore') if (_session_dir / 'SESSION_LEDGER.md').exists() else ''
    _combined = _scope + '\n' + _ledger
    if not _l832z_has_material_edit_signal(_md_content(_combined)):
        continue
    if _l833a_ius_required_or_requested(_scope, _ledger) and not _iu_execution_gate(_session_dir, _ledger)['edits_covered']:
        _report_session_finding(
            _session_dir,
            f'PROD-L8.33A material edit before accepted IU plan and IU_EXECUTION_AUTHORIZED in {_session_dir.relative_to(root)}',
            source=_session_dir / 'SESSION_LEDGER.md',
        )
    if re.search(r'No-IU rationale(?:, if applicable)?\s*:\s*(?:PENDING|TBD|$)', _scope, re.I) and not _l833a_ius_required_or_requested(_scope, _ledger):
        fail(f'PROD-L8.33A material edit without recorded no-IU rationale in {_session_dir.relative_to(root)}')

print('PASS: HIRMOS PROD-L8.33A continue command integration gate and IU planning enforcement static/runtime check')


# PROD-L8.33C-2 generated command and skill projection checks
_l833c2_root = root / 'integrations/agent-tools'
_l833c2_required_files = [
    'capsules/invariants.md',
    'capsules/commands/start.md',
    'capsules/commands/continue.md',
    'capsules/commands/status.md',
    'capsules/commands/close.md',
    'templates/skills/per-command-skill.md',
]
for _rel in _l833c2_required_files:
    if not (_l833c2_root / _rel).exists():
        fail(f'PROD-L8.33C-2 missing integration projection file: integrations/agent-tools/{_rel}')

_l833c2_capsule_markers = {
    'invariants.md': ['HIRMOS-CAPSULE:invariants:PROD-L8.33C-2 canonical command capsule v1', 'Detailed user instructions are scope input, not implementation authorization.', 'hirmos continue` must classify and gate before it codes', 'hirmos status` is read-only'],
    'start.md': ['HIRMOS-CAPSULE:start:PROD-L8.33C-2 canonical command capsule v1', 'Detailed implementation instructions as implementation authorization', 'must end at a governed baseline checkpoint'],
    'continue.md': ['HIRMOS-CAPSULE:continue:PROD-L8.33C-2 canonical command capsule v1', '`hirmos continue` must classify and gate before it codes', 'If the user requests implementation units and no accepted IU plan exists', 'Never create IU files after material implementation to show compliance'],
    'status.md': ['HIRMOS-CAPSULE:status:PROD-L8.33C-2 canonical command capsule v1', '`hirmos status` is read-only', 'Do not advance lifecycle state', 'Carry-forward concordance'],
    'close.md': ['HIRMOS-CAPSULE:close:PROD-L8.33C-2 canonical command capsule v1', '`hirmos close` requires evidence-backed close', 'Fail closed', 'Carry-Forward Attention'],
}
for _name, _phrases in _l833c2_capsule_markers.items():
    _path = _l833c2_root / ('capsules/invariants.md' if _name == 'invariants.md' else f'capsules/commands/{_name}')
    _body = _path.read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            fail(f'PROD-L8.33C-2 capsule {_path.relative_to(root)} missing phrase: {_phrase}')

try:
    _l833c2_registry = json.loads((_l833c2_root / 'registry.json').read_text(errors='ignore'))
except Exception as exc:
    fail(f'PROD-L8.33C-2 integration registry invalid JSON: {exc}')
_l833c2_projection = _l833c2_registry.get('projection_model') or {}
if _l833c2_projection.get('broad_skill_default') != 'disabled':
    fail('PROD-L8.33C-2 broad default hirmos/SKILL.md must be disabled')
if _l833c2_projection.get('commands') != ['start', 'continue', 'status', 'close']:
    fail('PROD-L8.33C-2 projection_model.commands must be start/continue/status/close')

_l833c2_expected = {
    'agents': {'commands': False, 'skills': False},
    'claude': {'commands': '.claude/commands/hirmos/{command}.md', 'skills': '.claude/skills/hirmos-{command}/SKILL.md'},
    'cursor': {'commands': '.cursor/commands/hirmos-{command}.md', 'skills': '.cursor/skills/hirmos-{command}/SKILL.md'},
    'copilot': {'commands': '.github/prompts/hirmos-{command}.prompt.md', 'skills': '.github/skills/hirmos-{command}/SKILL.md'},
    'codex': {'commands': False, 'skills': '.codex/skills/hirmos-{command}/SKILL.md'},
    'opencode': {'commands': '.opencode/commands/hirmos-{command}.md', 'skills': '.opencode/skills/hirmos-{command}/SKILL.md'},
    'gemini': {'commands': '.gemini/commands/hirmos/{command}.toml', 'skills': '.gemini/skills/hirmos-{command}/SKILL.md'},
    'windsurf': {'commands': '.windsurf/workflows/hirmos-{command}.md', 'skills': '.windsurf/skills/hirmos-{command}/SKILL.md'},
    'kiro': {'commands': '.kiro/prompts/hirmos-{command}.prompt.md', 'skills': '.kiro/skills/hirmos-{command}/SKILL.md'},
}
_integrations = _l833c2_registry.get('integrations', {})
for _name, _expect in _l833c2_expected.items():
    if _name not in _integrations:
        fail(f'PROD-L8.33C-2 missing integration: {_name}')
    _cfg = _integrations[_name]
    _template = _cfg.get('template')
    _template_path = _l833c2_root / _template
    if not _template_path.exists():
        fail(f'PROD-L8.33C-2 integration {_name} missing always-on template: {_template}')
    _template_body = _template_path.read_text(errors='ignore')
    if '{{INVARIANTS_BODY}}' not in _template_body:
        fail(f'PROD-L8.33C-2 integration {_name} always-on template must include canonical invariant projection placeholder')
    _commands = _cfg.get('commands')
    if _expect['commands'] is False:
        if _commands:
            fail(f'PROD-L8.33C-2 integration {_name} must not generate default command files')
    else:
        if not _commands or _commands.get('target_pattern') != _expect['commands']:
            fail(f'PROD-L8.33C-2 integration {_name} command target pattern mismatch')
        if _commands.get('commands') != ['start', 'continue', 'status', 'close']:
            fail(f'PROD-L8.33C-2 integration {_name} commands must be start/continue/status/close')
        _wrapper = _l833c2_root / _commands.get('wrapper', '')
        if not _wrapper.exists():
            fail(f'PROD-L8.33C-2 integration {_name} command wrapper missing')
        _wrapper_body = _wrapper.read_text(errors='ignore')
        if '{{CAPSULE_BODY}}' not in _wrapper_body:
            fail(f'PROD-L8.33C-2 integration {_name} command wrapper must project canonical capsule body')
    _skills = _cfg.get('skills')
    if _expect['skills'] is False:
        if _skills:
            fail(f'PROD-L8.33C-2 integration {_name} must not generate default skills')
    else:
        if not _skills or _skills.get('target_pattern') != _expect['skills']:
            fail(f'PROD-L8.33C-2 integration {_name} skill target pattern mismatch')
        if _skills.get('commands') != ['start', 'continue', 'status', 'close']:
            fail(f'PROD-L8.33C-2 integration {_name} skills must be per-command start/continue/status/close')
        if '/hirmos/SKILL.md' in _skills.get('target_pattern', ''):
            fail(f'PROD-L8.33C-2 integration {_name} must not generate one broad hirmos/SKILL.md')
        _wrapper = _l833c2_root / _skills.get('wrapper', '')
        if not _wrapper.exists():
            fail(f'PROD-L8.33C-2 integration {_name} skill wrapper missing')
        _wrapper_body = _wrapper.read_text(errors='ignore')
        for _phrase in ['name: hirmos-{{COMMAND_ID}}', '{{CAPSULE_BODY}}', 'not a broad generic HIRMOS skill']:
            if _phrase not in _wrapper_body:
                fail(f'PROD-L8.33C-2 skill wrapper missing phrase: {_phrase}')

for _bad in ['miluna', 'menugen', 'govcon', 'government contracts', 'bedtime struggle']:
    for _p in list((_l833c2_root / 'capsules').rglob('*')) + list((_l833c2_root / 'templates/commands').rglob('*')) + list((_l833c2_root / 'templates/skills').rglob('*')):
        if _p.is_file() and _bad in _p.read_text(errors='ignore').lower():
            fail(f'PROD-L8.33C-2 project-specific term {_bad} found in {_p.relative_to(root)}')

# PROD-L8.33E status read-only fast path and minimum read set checks
_status_command = (root/'core/commands/status.md').read_text(errors='ignore')
_status_capsule = (_l833c2_root/'capsules/commands/status.md').read_text(errors='ignore')
for _phrase in ['Status read-only bootstrap fast path', 'without creating `_hirmos/session/bootstrap/BOOTSTRAP_REPORT.md`', 'Status minimum read set', '_hirmos/session/SESSION_STATE.json', '_hirmos/system/accepted-state/CARRY_FORWARD.md']:
    if _phrase not in _status_command:
        fail(f'PROD-L8.33E status command missing phrase: {_phrase}')
for _phrase in ['Status read-only bootstrap fast path', 'without creating `BOOTSTRAP_REPORT.md`', 'Status minimum read set', 'Active session: add `SESSION_LEDGER.md`']:
    if _phrase not in _status_capsule:
        fail(f'PROD-L8.33E status capsule missing phrase: {_phrase}')
print('PASS: HIRMOS PROD-L8.33E status read-only fast path and minimum read set static check')


# PROD-L8.33J bootstrap front-door simplification and authority deduplication checks
_l833j_agents = (root/'AGENTS.md').read_text(errors='ignore')
_l833j_bootstrap = (root/'core/bootstrap.md').read_text(errors='ignore')
_l833j_commands = (root/'core/protocol/COMMANDS.md').read_text(errors='ignore')

for _phrase in [
    'HIRMOS is an open framework for governed AI-assisted software development',
    'You are operating as a HIRMOS-governed engineering agent for this project',
    'Governance posture rule',
    'First-contact working-copy rules',
    'Bootstrap and command routing',
    'Bootstrap-only request boundary',
    'Required next action',
    'Full bootstrap is required before the advancing commands `hirmos start`, `hirmos continue`, and `hirmos close`',
    '`hirmos status` is the exception',
]:
    if _phrase not in _l833j_agents:
        fail(f'PROD-L8.33J AGENTS first-contact surface missing phrase: {_phrase}')

for _rel, _body in [('AGENTS.md', _l833j_agents), ('core/bootstrap.md', _l833j_bootstrap)]:
    if re.search(r'PROD-L8\.\d+', _body, re.I):
        fail(f'PROD-L8.33J {_rel} contains historical PROD-L hardening labels')

for _phrase in [
    'mandatory bootstrap authority for advancing HIRMOS work',
    'advancing runtime commands are blocked until full bootstrap passes',
    '`hirmos status` may use only its defined read-only bootstrap fast path',
    '_hirmos/core/templates/session/bootstrap/BOOTSTRAP_REPORT.md',
    'Do not maintain a second report schema in this bootstrap procedure',
]:
    if _phrase not in _l833j_bootstrap:
        fail(f'PROD-L8.33J bootstrap surface missing phrase: {_phrase}')

if '_hirmos/core/commands/<command>.md\n_hirmos/core/commands/<command>.md' in _l833j_bootstrap:
    fail('PROD-L8.33J bootstrap contains duplicate adaptive command pointer')
if '## Bootstrap Discipline Answer Recovery' in _l833j_bootstrap:
    fail('PROD-L8.33J bootstrap still duplicates obsolete bootstrap-report schema')

_l833j_quiz = re.search(r'## Step 12 — Bootstrap quiz(.*?)## Step 13 — Bootstrap report', _l833j_bootstrap, re.S)
if not _l833j_quiz:
    fail('PROD-L8.33J bootstrap quiz/report boundaries missing')
else:
    _quiz_questions = re.findall(r'^\d+\.', _l833j_quiz.group(1), re.M)
    if len(_quiz_questions) != 16:
        fail(f'PROD-L8.33J bootstrap quiz must preserve 16 questions; found {len(_quiz_questions)}')
for _step in range(3, 12):
    if f'## Step {_step} —' not in _l833j_bootstrap:
        fail(f'PROD-L8.33J bootstrap must preserve Step {_step}')

for _phrase in [
    'Full bootstrap is required before advancing commands: `hirmos start`, `hirmos continue`, and `hirmos close`',
    '`hirmos status` is the read-only exception',
    'without creating `BOOTSTRAP_REPORT.md`',
]:
    if _phrase not in _l833j_commands:
        fail(f'PROD-L8.33J COMMANDS bootstrap/status alignment missing phrase: {_phrase}')

print('PASS: HIRMOS PROD-L8.33J bootstrap front-door simplification and authority deduplication static check')

# PROD-L8.33K safe installed-framework update user-surface checks
_l833k_cli_ref = (root/'docs/reference/cli-reference.md').read_text(errors='ignore')
_l833k_install = (root/'docs/1-use-hirmos/getting-started/installation.md').read_text(errors='ignore')
for _phrase in [
    'hirmos update [project-path]',
    'idle HIRMOS session boundary',
    'preserves `_hirmos/system/`, `_hirmos/session/`, and `_hirmos/inputs/` exactly',
    'merges `_hirmos/hirmos.config.json`',
    'regenerates the integrations already recorded in project configuration',
    'rolls back the installed framework and generated integration files',
    '`--integration` is intentionally an `init` option, not an `update` option',
]:
    if _phrase not in _l833k_cli_ref:
        fail(f'PROD-L8.33K CLI reference missing safe-update phrase: {_phrase}')
for _phrase in [
    'hirmos update',
    'Do not overwrite an existing project',
    'project state and configuration are preserved',
]:
    if _phrase not in _l833k_install:
        fail(f'PROD-L8.33K installation guide missing safe-update phrase: {_phrase}')
print('PASS: HIRMOS PROD-L8.33K safe installed-framework update user-surface static check')


# PROD-L8.34 governed automated testing and test integrity
_l834_required = {
    'core/protocol/VALIDATION_AND_EVIDENCE.md': [
        'Governed automated testing and test integrity',
        'Tests are evidence of governed behavior, not obstacles to make green',
        'The test delta must be explainable by the behavioral-authority delta',
        'Relevant pre-change baseline',
        'Reproducible defect regression',
        'no universal numeric coverage threshold',
    ],
    'core/templates/session/SESSION_SCOPE.md': [
        'Automated Testing Posture',
        'Unit-test posture: REQUIRED | NOT_APPLICABLE | COVERED_ELSEWHERE',
        'Material behaviors requiring unit tests / isolated automated tests',
        'Relevant existing tests / targeted baseline',
        'Reproducible defect regression test expected',
    ],
    'core/templates/session/implementation-units/IU.md': [
        'Automated Testing Posture',
        'Test delta classification(s)',
        'Governing behavioral-authority delta / pointer',
        'Orphan/stale tests or fixtures removed',
        'Weakening-to-pass risk',
    ],
    'extensions/design-agent/entrypoints/default.md': [
        'Automated testing design discipline',
        'existing test framework, scripts, test locations',
        'Do not introduce a second test framework',
    ],
    'extensions/design-agent/capabilities/session-scope/entrypoints/default.md': [
        'Automated testing scope responsibility',
        'compact `SESSION_SCOPE.md` Automated Testing Posture',
    ],
    'extensions/implementation-agent/entrypoints/default.md': [
        'Governed Automated Testing and Test Integrity',
        'both IU-governed and lightweight no-IU software implementation',
        'Do not weaken a valid existing test merely to make a failing implementation pass',
    ],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': [
        'Governed automated-testing planning',
        'targeted pre-change baseline command',
        'regression test when an automated focused test is practical',
    ],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': [
        'Governed automated-testing execution',
        'Do not respond to a failing valid test',
        'INVALID_TEST_CORRECTION',
    ],
    'extensions/implementation-agent/capabilities/implementation-unit-review/entrypoints/default.md': [
        'Test integrity and lifecycle review',
        'logically orphaned tests/fixtures',
        'weakened while its behavioral authority remained unchanged',
    ],
    'extensions/implementation-agent/capabilities/session-implementation-review/entrypoints/default.md': [
        'Reconcile the Session Scope Automated Testing Posture',
        'valid existing tests for unchanged behavior were not weakened',
    ],
    'core/commands/continue.md': [
        'PROD-L8.34 Governed Automated Testing and Test Integrity',
        'A green suite is not sufficient if the agent weakened valid tests',
        'universal HIRMOS coverage percentage',
    ],
    'integrations/agent-tools/capsules/commands/continue.md': [
        'Governed automated testing and test integrity',
        'Do not weaken, skip, delete, trivialize, over-mock, or loosen still-valid behavioral tests merely to obtain PASS',
    ],
    'docs/2-methodology/implementation-evidence-and-claim-reconciliation.md': [
        'Governed automated testing and test integrity',
        'A failing implementation must not be made green by weakening a still-valid test',
        'does not impose a universal coverage percentage',
    ],
    'tools/test_l834_governed_automated_testing.py': [
        'Focused fixtures for PROD-L8.34 governed automated testing and test integrity',
        'test_cursor_projection_contains_test_integrity_rule',
        'test_validator_rejects_missing_testing_contract_surface',
    ],
}
for _rel, _phrases in _l834_required.items():
    _path = root / _rel
    if not _path.exists():
        fail(f'PROD-L8.34 missing automated-testing surface: {_rel}')
    _body = _path.read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            fail(f'PROD-L8.34 {_rel} missing test-integrity phrase: {_phrase}')

# New testing requirements apply to the active working session only. Historical archives are immutable
# and may predate L8.34; do not retrofit them merely to satisfy a newer framework validator.
_l834_active_state = root / 'session/SESSION_STATE.json'
_l834_active_status = None
if _l834_active_state.exists():
    try:
        _l834_active_status = str(json.loads(_l834_active_state.read_text(errors='ignore')).get('status', '')).lower()
    except Exception:
        _l834_active_status = None

if _l834_active_status and _l834_active_status != 'idle':
    _scope_path = root / 'session/SESSION_SCOPE.md'
    if _scope_path.exists():
        _scope_body = _scope_path.read_text(errors='ignore')
        if 'Automated Testing Posture' not in _scope_body:
            fail('PROD-L8.34 active SESSION_SCOPE.md missing Automated Testing Posture')
        _scope_posture = re.search(r'(?im)^-?\s*Unit-test posture\s*:\s*(REQUIRED|NOT_APPLICABLE|COVERED_ELSEWHERE)\b', _scope_body)
        if not _scope_posture:
            fail('PROD-L8.34 active SESSION_SCOPE.md missing concrete Unit-test posture')
        elif _scope_posture.group(1).upper() in {'NOT_APPLICABLE', 'COVERED_ELSEWHERE'}:
            _rationale = re.search(r'(?im)^-?\s*If `?NOT_APPLICABLE`? or `?COVERED_ELSEWHERE`?, rationale\s*:\s*(.+)$', _scope_body)
            if not _rationale or not _rationale.group(1).strip():
                fail('PROD-L8.34 active SESSION_SCOPE.md non-required unit-test posture lacks rationale')

    for _iu_path in sorted((root / 'session/implementation-units').glob('IU-*.md')) if (root / 'session/implementation-units').exists() else []:
        _iu_body = _iu_path.read_text(errors='ignore')
        if 'Automated Testing Posture' not in _iu_body:
            fail(f'PROD-L8.34 active IU missing Automated Testing Posture: {_iu_path.relative_to(root)}')
        _iu_posture = re.search(r'(?im)^-?\s*Unit-test posture\s*:\s*(REQUIRED|NOT_APPLICABLE|COVERED_ELSEWHERE)\b', _iu_body)
        if not _iu_posture:
            fail(f'PROD-L8.34 active IU missing concrete Unit-test posture: {_iu_path.relative_to(root)}')
        elif _iu_posture.group(1).upper() in {'NOT_APPLICABLE', 'COVERED_ELSEWHERE'}:
            _iu_rationale = re.search(r'(?im)^-?\s*If `?NOT_APPLICABLE`? or `?COVERED_ELSEWHERE`?, rationale\s*:\s*(.+)$', _iu_body)
            if not _iu_rationale or not _iu_rationale.group(1).strip():
                fail(f'PROD-L8.34 active IU non-required unit-test posture lacks rationale: {_iu_path.relative_to(root)}')

print('PASS: HIRMOS PROD-L8.34 governed automated testing and test integrity static/runtime check')

# PROD-L8.33G carry-forward lifecycle consolidation checks
for _rel, _phrases in {
    'core/commands/status.md': ['Carry-forward lifecycle concordance', 'Status Blocked By Carry-Forward Concordance Conflict', 'CF-YYYYMMDD-NNN', 'matching resolved carry-forward row'],
    'core/commands/close.md': ['Carry-Forward Attention block', 'CF-YYYYMMDD-NNN', 'source local ID', 'accepted-state maintenance'],
    'core/commands/start.md': ['Accepted-state maintenance classification', 'ACCEPTED_STATE_MAINTENANCE', 'CARRY_FORWARD_RESOLUTION'],
    'core/commands/continue.md': ['Accepted-state maintenance continue gate', 'accepted-state-only write boundary', 'Resolved Carry-Forward Register'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['Carry-forward lifecycle consolidation', 'Carry-Forward Attention block', 'CF-YYYYMMDD-NNN', 'single accepted-state authority', 'Active Carry-Forward Register', 'Resolved Carry-Forward Register', 'source_ref', 'Removal / Resolution Concordance Rule', 'Accepted-State Maintenance Flow', 'Only items with close-time disposition `APPROVED_CARRY_FORWARD` may appear', 'Approval / deferral source', 'Carry-Forward Lifecycle Rule', 'explicit approval/deferral source'],
    'integrations/agent-tools/capsules/commands/status.md': ['Carry-forward concordance', 'CARRY_FORWARD.md', 'hirmos start'],
    'integrations/agent-tools/capsules/commands/close.md': ['Carry-Forward Attention', 'CF-YYYYMMDD-NNN'],
    'integrations/agent-tools/capsules/commands/start.md': ['ACCEPTED_STATE_MAINTENANCE', 'CARRY_FORWARD_RESOLUTION'],
    'integrations/agent-tools/capsules/commands/continue.md': ['ACCEPTED_STATE_MAINTENANCE', 'Resolved'],
    'integrations/agent-tools/capsules/invariants.md': ['Carry-forward lifecycle is consolidated in `CARRY_FORWARD.md`', 'CF-YYYYMMDD-NNN'],
}.items():
    _body = (root / _rel).read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            fail(f'PROD-L8.33G {_rel} missing carry-forward lifecycle phrase: {_phrase}')
print('PASS: HIRMOS PROD-L8.33G carry-forward lifecycle consolidation static check')


# PROD-L8.33H implementation completion convergence and purposeful continue routing checks
for _rel, _phrases in {
    'core/authority/INTERACTION_POSTURE.md': ['Same-stage convergence and pause minimality', 'It must not stop merely because project-file edits or IU execution finished', 'Pause only when the next safe step depends on meaningful user-owned input'],
    'core/commands/continue.md': ['PROD-L8.33H Implementation Completion Convergence', 'authorization gate, not a mandatory terminal pause', 'recommend `hirmos close`', 'Recovery rule for a bare `hirmos continue`'],
    'core/protocol/COMMAND_STATE_MACHINE.md': ['Implementation completion convergence rule', 'two planned user pauses before execution', 'Purposeful continue rendering'],
    'core/protocol/COMMANDS.md': ['Implementation continuation convergence', 'implementation-completion decision', 'purpose-specific `hirmos continue "..."` invocation'],
    'extensions/implementation-agent/entrypoints/default.md': ['Same-pass implementation convergence', 'Model-owned review is not by itself a user-owned pause'],
    'extensions/implementation-agent/capabilities/session-implementation-review/entrypoints/default.md': ['Invocation timing', 'does not require a separate user request'],
    'integrations/agent-tools/capsules/commands/continue.md': ['Implementation completion convergence', 'recommend `hirmos close`', 'infer close-preparation / implementation-completion review'],
    'docs/1-use-hirmos/getting-started/quickstart.md': ['two planned pauses before execution', 'An extra pause is warranted only when the review needs user-owned evidence/decision'],
}.items():
    _body = (root / _rel).read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            fail(f'PROD-L8.33H {_rel} missing implementation convergence phrase: {_phrase}')
print('PASS: HIRMOS PROD-L8.33H implementation completion convergence static check')
_l833h_fixture = root / 'tools/test_l833h_implementation_completion_convergence.py'
if not _l833h_fixture.exists():
    fail('PROD-L8.33H missing focused fixture runner: tools/test_l833h_implementation_completion_convergence.py')
_l833g_fixture = root / 'tools/test_l833g_carry_forward_lifecycle.py'
if not _l833g_fixture.exists():
    fail('PROD-L8.33G missing focused fixture runner: tools/test_l833g_carry_forward_lifecycle.py')
print('PASS: HIRMOS PROD-L8.33G focused fixture coverage static check')

print('PASS: HIRMOS PROD-L8.33C-2 generated command and per-command skill projection static check')

print('PASS: HIRMOS SESSION_LEDGER command ledger integrity static check')

# extended execution-ledger alignment Beyond Clear Specs alignment for SESSION_LEDGER.
for phrase in [
    'Beyond Clear Specs Application',
    'execution-control subset of `_hirmos/core/authority/BEYOND_CLEAR_SPECS.md`',
    'clear execution controls for each lifecycle boundary',
    'strict local self-validation before surfacing readiness',
    'fail-closed behavior when the ledger',
]:
    if phrase not in execution_template:
        fail(f'extended execution-ledger alignment SESSION_LEDGER.md missing Beyond Clear Specs alignment phrase: {phrase}')

for phrase in [
    'Beyond Clear Specs alignment for command execution',
    'Command execution applies the execution-control subset',
    'minimum execution-control subset needed to keep command transitions honest',
]:
    if phrase not in command_state_protocol:
        fail(f'extended execution-ledger alignment COMMAND_STATE_MACHINE.md missing Beyond Clear Specs alignment phrase: {phrase}')

for name, body in [('continue', continue_command), ('close', close_command)]:
    for phrase in [
        'Beyond Clear Specs execution-control subset',
        'clear command/boundary controls',
        'strict self-validation before surfaced claims',
        'fail-closed behavior when the active artifacts do not support the claim',
    ]:
        if phrase not in body:
            fail(f'extended execution-ledger alignment hirmos {name} command missing Beyond Clear Specs execution-control phrase: {phrase}')

print('PASS: HIRMOS extended execution-ledger alignment Beyond Clear Specs SESSION_LEDGER alignment static check')

print('PASS: HIRMOS session scaffold semantic validator and fixture realignment static check')

print('PASS: HIRMOS no-deprecated-reference cleanup static check')


# canonical entrypoint surface cleanup checks
capability_routing = (root/'core/protocol/CAPABILITY_ROUTING.md').read_text()
for phrase in [
    'Canonical capability entrypoint surface',
    'entrypoints/default.md',
    'Legacy redirect wrappers',
    'entrypoint.md` are not allowed',
    'without the complete execution surface',
]:
    if phrase not in capability_routing:
        print(f'FAIL: CAPABILITY_ROUTING.md missing canonical entrypoint phrase: {phrase}')
        sys.exit(1)

legacy_entrypoint_wrappers = sorted(root.glob('extensions/*-agent/capabilities/*/entrypoint.md'))
if legacy_entrypoint_wrappers:
    rels = ', '.join(str(p.relative_to(root)) for p in legacy_entrypoint_wrappers)
    print(f'FAIL: legacy capability entrypoint wrapper(s) are not allowed after: {rels}')
    sys.exit(1)

for manifest in root.glob('extensions/*-agent/capabilities/*/capability.json'):
    data = json.loads(manifest.read_text())
    entrypoints = data.get('entrypoints', {})
    if entrypoints.get('default') != 'entrypoints/default.md':
        print(f'FAIL: capability manifest must point default entrypoint to entrypoints/default.md: {manifest.relative_to(root)}')
        sys.exit(1)
    if any(value == 'entrypoint.md' for value in entrypoints.values()):
        print(f'FAIL: capability manifest references removed legacy entrypoint.md wrapper: {manifest.relative_to(root)}')
        sys.exit(1)

print('PASS: HIRMOS canonical entrypoint surface cleanup static check')

# PROD-L4 runtime command / capability routing checks
for rel, phrases in {
    'core/protocol/CAPABILITY_ROUTING.md': ['PROD-L8.9 focus-aware routing matrix', 'DELIVERY_BASELINE / delivery_baseline', 'DELIVERY_PHASE_SESSION / phase_session_baseline', 'Fail-closed rule: if the Delivery Shape Decision is `UNCERTAIN`'],
    'core/protocol/COMMANDS.md': ['PROD-L8.9 command-to-capability routing behavior', 'hirmos start` must perform Delivery Shape Decision and `session_focus` routing', 'hirmos close` must reconcile the route and focus'],
    'core/protocol/DELIVERY_GOVERNANCE.md': ['PROD-L8.9 runtime command and capability route binding', 'phase-baseline → session-scope → implementation-readiness', 'implementation-readiness` must fail closed'],
    'core/commands/start.md': ['PROD-L8.9 focus-aware route runtime behavior', 'must not create a per-delivery `DELIVERY_PLAN.md`'],
    'core/commands/continue.md': ['PROD-L8.9 focus-aware continuation behavior', 'must not expand delivery scope silently'],
    'core/commands/status.md': ['PROD-L8.9 focus-aware status reporting', 'Status Blocked By Delivery Route Conflict'],
    'core/commands/close.md': ['PROD-L8.9 focus-aware close reconciliation', 'focus route claims and durable artifacts disagree'],
    'extensions/design-agent/entrypoints/default.md': ['PROD-L8.9 command-selected focus route', 'DELIVERY_PHASE_SESSION / phase_session_baseline'],
    'extensions/design-agent/capabilities/delivery-baseline/entrypoints/default.md': ['Execution Contract', 'delivery baseline'],
    'extensions/design-agent/capabilities/phase-baseline/entrypoints/default.md': ['Execution Contract', 'next phase authority'],
    'extensions/design-agent/capabilities/session-scope/entrypoints/default.md': ['PROD-L8.9 focus-aware runtime route obligations', 'must not compensate for missing authority'],
    'extensions/design-agent/capabilities/implementation-readiness/entrypoints/default.md': ['PROD-L8.9 focus-aware runtime route obligations', 'must not compensate for missing authority'],
    'docs/reference/runtime-surfaces.md': ['focus-aware runtime command and capability routing', 'hirmos status` reports route readiness'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: PROD-L4 runtime routing {rel} missing {phrase}')
            sys.exit(1)
print('PASS: HIRMOS PROD-L4 runtime command / capability routing static check')

# PROD-L5 validator and regression fixture migration checks
command_state_protocol = (root/'core/protocol/COMMAND_STATE_MACHINE.md').read_text(errors='ignore')
for phrase in [
    'session_scope',
    '| active | session_scope | `hirmos continue`, `hirmos status` |',
]:
    if phrase not in command_state_protocol:
        print(f'FAIL: PROD-L5 command-state lifecycle migration missing phrase: {phrase}')
        sys.exit(1)
if 'session_contract' in command_state_protocol:
    print('FAIL: PROD-L5 command-state lifecycle migration still references session_contract')
    sys.exit(1)

regression_text = (root/'tools/test_validator_regressions.py').read_text(errors='ignore')
for phrase in [
    'single-session NOT_APPLICABLE readiness passes',
    'delivery missing DELIVERY_SCOPE fails',
    'delivery legacy per-delivery plan path fails',
]:
    if phrase not in regression_text:
        print(f'FAIL: PROD-L5 regression suite missing migrated fixture: {phrase}')
        sys.exit(1)

validator_text = (root/'tools/validate.py').read_text(errors='ignore')
for phrase in [
    'missing durable delivery scope',
    'legacy per-delivery DELIVERY_PLAN.md',
    'durable roadmap/register _hirmos/system/delivery/DELIVERY_PLAN.md',
]:
    if phrase not in validator_text:
        print(f'FAIL: PROD-L5 validator missing delivery-scope migration guard: {phrase}')
        sys.exit(1)

print('PASS: HIRMOS PROD-L5 validator and regression fixture migration static check')

# PROD-L6 accepted-state and history/archive alignment checks
for rel, phrases in {
    'core/templates/system/history/sessions/ARCHIVE_MANIFEST.md': ['history-only archive manifest', 'Archived Session State Normalization', 'Active-Session Reset Verification', 'Post-Close Concordance'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L6 accepted-state/history alignment', 'ARCHIVE_MANIFEST.md is history-only', 'Current System State delivery pointers refreshed'],
    'core/protocol/CURRENT_SYSTEM_STATE.md': ['PROD-L6 accepted-state delivery pointer model', 'Delivery roadmap: `_hirmos/system/delivery/DELIVERY_PLAN.md`', 'Active delivery scope:', 'Archive manifest concordance'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['Delivery roadmap | none / `_hirmos/system/delivery/DELIVERY_PLAN.md`', 'Active delivery scope | none / `_hirmos/system/delivery/<delivery-id>/DELIVERY_SCOPE.md`', 'Archive manifest concordance'],
    'core/commands/status.md': ['Delivery roadmap path', 'Active delivery scope path', 'Status Blocked By Delivery Pointer Conflict'],
    'core/commands/close.md': ['PROD-L6 accepted-state/history/archive alignment', 'ARCHIVE_MANIFEST.md', 'Current System State delivery pointers'],
    'docs/2-methodology/close-archive-and-accepted-state.md': ['ARCHIVE_MANIFEST.md', 'history-only archive manifest', 'accepted-state concordance'],
    'docs/reference/artifact-model.md': ['ARCHIVE_MANIFEST.md', 'Delivery roadmap/register', 'Delivery scope authority'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            print(f'FAIL: PROD-L6 accepted-state/history alignment {rel} missing {phrase}')
            sys.exit(1)

for rel in ['core/templates/system/CURRENT_SYSTEM_STATE.md', 'system/accepted-state/CURRENT_SYSTEM_STATE.md']:
    body = (root/rel).read_text(errors='ignore')
    if '_hirmos/system/delivery/<delivery-id>/DELIVERY_PLAN.md' in body or re.search(r'_hirmos/system/delivery/[A-Za-z0-9._-]+/DELIVERY_PLAN\.md', body):
        print(f'FAIL: PROD-L6 accepted-state delivery pointer model has legacy per-delivery plan path in {rel}')
        sys.exit(1)

regression_text = (root/'tools/test_validator_regressions.py').read_text(errors='ignore')
for phrase in ['accepted-state legacy per-delivery plan pointer fails', 'archive manifest missing normalization fails']:
    if phrase not in regression_text:
        print(f'FAIL: PROD-L6 regression suite missing fixture: {phrase}')
        sys.exit(1)

print('PASS: HIRMOS PROD-L6 accepted-state and history/archive alignment static check')


# PROD-L8 legacy surface removal and first-version alignment checks
first_version_forbidden_markers = [
    'REQUIREMENTS_BASELINE.md',
    'REQUIREMENTS_BASELINE',
    'SESSION_CONTRACT.md',
    'SESSION_CONTRACT',
    'session_contract',
    'legacy-compatible',
    'During PROD-L migration',
    'PROD-L scope-authority transition',
    'current artifact model',
    'Existing archived sessions do not need migration',
    'No breaking framework migration',
]
project_specific_forbidden_markers = [
    'MenuGen',
    'SAM.gov',
    'Hermes',
    'OpenSpec',
    'AI-assisted content-processing',
    'content-processing web app',
    'payment checkout',
    'credit/usage',
    'credits/usage',
    'credit-like allowance',
]
first_version_excluded = {
    'tools/validate.py',
    'tools/test_validator_regressions.py',
}
text_suffixes = {'.md', '.json', '.txt', '.yml', '.yaml'}
# Framework text hygiene must not interpret user source material, historical
# prose, product names or independent extension content as framework doctrine.
for candidate in _framework_files():
    if not candidate.is_file():
        continue
    rel = candidate.relative_to(root).as_posix()
    if rel in first_version_excluded or candidate.suffix not in text_suffixes:
        continue
    body = candidate.read_text(errors='ignore')
    for marker in first_version_forbidden_markers:
        if marker in body:
            fail(f'PROD-L8 first-version surface contains forbidden legacy marker {marker!r}: {rel}')
    if not (rel.startswith(('core/', 'docs/', 'extensions/', 'integrations/', 'stacks/', 'tools/'))
            or rel in {'AGENTS.md', 'README.md', 'CHANGELOG.md', 'UPGRADE_GUIDE.md'}):
        continue
    project_example_doc = rel == 'docs/1-use-hirmos/getting-started/first-real-run.md'
    for marker in project_specific_forbidden_markers:
        if project_example_doc and marker in {'MenuGen'}:
            continue
        if marker in body:
            fail(f'PROD-L8 project-agnostic framework surface contains forbidden marker {marker!r}: {rel}')
for legacy_path in [
    root/'core/protocol/REQUIREMENTS_BASELINE.md',
    root/'core/templates/session/REQUIREMENTS_BASELINE.md',
    root/'system/accepted-state/REQUIREMENTS_BASELINE.md',
    root/'core/templates/session/SESSION_CONTRACT.md',
]:
    if legacy_path.exists():
        fail(f'PROD-L8 legacy artifact path still exists: {legacy_path.relative_to(root)}')
for required_path in [
    root/'core/protocol/REQUIREMENTS.md',
    root/'core/templates/session/REQUIREMENTS.md',
    root/'docs/2-methodology/requirements-and-coverage.md',
]:
    if not required_path.exists():
        fail(f'PROD-L8 canonical requirements path missing: {required_path.relative_to(root)}')
print('PASS: HIRMOS PROD-L8 legacy surface removal and first-version alignment static check')

# PROD-L8.14 accepted-state navigation authority checks
for phrase in ['accepted-state navigation authority', 'Work History Ledger', 'Source Artifact Index', 'concise navigation summary only', 'not the complete requirements, design, scope']:
    if phrase.lower() not in (root/'core/templates/system/CURRENT_SYSTEM_STATE.md').read_text(errors='ignore').lower():
        fail(f'PROD-L8.14 current-state template missing navigation/ledger phrase: {phrase}')
for forbidden in ['system/accepted-state/REQUIREMENTS.md', 'system/accepted-state/DESIGN.md', 'system/accepted-state/SYSTEM_SCOPE.md', 'system/accepted-state/DECISIONS.md', 'system/accepted-state/ACCEPTED_CHANGES.md', 'system/accepted-state/DECISION_LOG.md']:
    path = root / forbidden
    if path.exists():
        body = path.read_text(errors='ignore')
        if 'Cumulative accepted requirements governance: ACTIVE' not in body and 'Explicit accepted-state artifact governance: ACTIVE' not in body:
            fail(f'PROD-L8.14 default root accepted-state artifact exists without explicit governance activation: {forbidden}')
for rel in ['core/protocol/CURRENT_SYSTEM_STATE.md', 'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md', 'core/commands/close.md', 'docs/2-methodology/requirements-and-coverage.md']:
    body = (root/rel).read_text(errors='ignore')
    for phrase in ['Work History Ledger', 'Source Artifact Index']:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.14 {rel} missing {phrase}')
print('PASS: HIRMOS PROD-L8.14 accepted-state navigation authority static check')


# PROD-L8.15 current-state-first source reading and runtime freshness hardening checks
for rel, phrases in {
    'core/authority/LIFECYCLE.md': ['Current-State-First Source Reading Discipline', 'CURRENT_SYSTEM_STATE.md` first', 'source-complete, not content-complete'],
    'core/protocol/CURRENT_SYSTEM_STATE.md': ['Current-State-First Navigation Spine', 'Transition Updates vs Close Updates', 'Source Reading Contract for Future Sessions'],
    'core/commands/start.md': ['Current-State-First Source Reading Contract'],
    'core/commands/continue.md': ['Current-State-First Source Reading Gate', 'Runtime Freshness Gate', 'Implementation-Unit Instantiation Timing'],
    'core/commands/status.md': ['Current-State Navigation Status Contract'],
    'core/templates/session/SESSION_LEDGER.md': ['Current-State Source Reading Record', 'Runtime Freshness Reconciliation Record', 'Implementation-Unit Instantiation Timing Record'],
    'core/templates/session/SESSION_SCOPE.md': ['Implementation Shape Preview Reconciliation'],
    'core/templates/system/delivery/phases/PHASE.md': ['Phase Lifecycle Freshness Rule'],
    'core/templates/session/EVIDENCE.md': ['Evidence Claim Reconciliation Freshness'],
    'core/protocol/UNRESOLVED_ITEMS.md': ['Gated Item Continue Semantics'],
    'core/authority/ARTIFACT_MODEL.md': ['Reuse-First Complexity Control'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.15 {rel} missing hardening phrase: {phrase}')

if (root/'system/accepted-state/DECISION_LOG.md').exists():
    decision_log_body = (root/'system/accepted-state/DECISION_LOG.md').read_text(errors='ignore')
    if 'Explicit decision-log governance: ACTIVE' not in decision_log_body and 'Explicit accepted-state artifact governance: ACTIVE' not in decision_log_body:
        fail('PROD-L8.15 DECISION_LOG.md must be conditional; default baseline must not include it without explicit governance activation')

if 'pending user input' in (root/'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md').read_text(errors='ignore').lower() and 'explicitly adopt the surfaced recommendation' not in (root/'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md').read_text(errors='ignore'):
    fail('PROD-L8.15 delivery checkpoint missing gated item adoption/blocking semantics')

print('PASS: HIRMOS PROD-L8.15 current-state source reading and runtime freshness static check')


# PROD-L8.5 session ledger ledger slimming and responsibility realignment checks
execution_template = (root / 'core/templates/session/SESSION_LEDGER.md').read_text()
execution_lines = execution_template.splitlines()
if len(execution_lines) > 600:
    fail(f'PROD-L8.5 SESSION_LEDGER.md is too large for the slim ledger model: {len(execution_lines)} lines')
for phrase in [
    'active-session ledger ledger',
    'must not own scope, requirements, design decisions, evidence details, unresolved-item details, accepted-state truth, or archive transaction details',
    'Pointer-only summary',
    'Pointers only. Evidence details belong in `EVIDENCE.md`',
    'Detailed archive transaction belongs in `ARCHIVE_MANIFEST.md`',
    'Use this only when a separate `REQUIREMENTS.md` authority exists',
]:
    if phrase not in execution_template:
        fail(f'PROD-L8.5 SESSION_LEDGER.md missing slim-ledger phrase: {phrase}')
for forbidden in [
    '## Requirements Baseline Controls',
    '## Production-Shaped Engineering Gate Execution',
    '## Material Artifact References',
    '## Evidence Log\n\n| Seq | Evidence type',
]:
    if forbidden in execution_template:
        fail(f'PROD-L8.5 SESSION_LEDGER.md retains broad/duplicative authority section: {forbidden}')
if execution_template.count('## Phase Progress / Carry-Forward Record') != 1:
    fail('PROD-L8.5 SESSION_LEDGER.md must contain exactly one Phase Progress / Carry-Forward Record section')
if execution_template.count('## Phase Acceptance Enforcement Record') != 1:
    fail('PROD-L8.5 SESSION_LEDGER.md must contain exactly one Phase Acceptance Enforcement Record section')
print('PASS: HIRMOS PROD-L8.5 session ledger ledger slimming static check')


# PROD-L8.7 start checkpoint, unresolved disclosure, validator scope, and date concordance hardening checks
start_checkpoint_template = root / 'core/templates/checkpoints/START_CHECKPOINT_OUTPUT.md'
if not start_checkpoint_template.exists():
    fail('PROD-L8.7 missing START_CHECKPOINT_OUTPUT.md template')
start_checkpoint_body = start_checkpoint_template.read_text(errors='ignore')
for phrase in [
    'Recommended Baseline — Review or Change',
    '_hirmos/session/unresolved-items.md#Current Checkpoint Feed',
    'The selected focus-specific template is the sole publication authority',
    'Accept baseline',
    'Do not create or reference full implementation-unit artifacts before the session scope baseline has been accepted or amended',
]:
    if phrase not in start_checkpoint_body:
        fail(f'PROD-L8.7 START_CHECKPOINT_OUTPUT.md missing required phrase: {phrase}')
start_command_body = (root / 'core/commands/start.md').read_text(errors='ignore')
for phrase in [
    'before the session scope baseline has been accepted or amended',
    'Implementation-unit artifacts are created only after the session scope baseline is accepted or amended',
    'START_CHECKPOINT_OUTPUT.md',
    'SESSION_STATE.json` → `run_context',
]:
    if phrase not in start_command_body:
        fail(f'PROD-L8.7 hirmos start missing hardening phrase: {phrase}')
continue_command_body = (root / 'core/commands/continue.md').read_text(errors='ignore')
for phrase in [
    'accepts the recommended baseline unless the user requested changes before continuing',
    'instantiate implementation-unit artifacts when the accepted Session Scope requires them',
]:
    if phrase not in continue_command_body:
        fail(f'PROD-L8.7 hirmos continue missing baseline/IU phrase: {phrase}')
scope_template = (root / 'core/templates/session/SESSION_SCOPE.md').read_text(errors='ignore')
for phrase in [
    'Implementation Shape Preview',
    'Full implementation-unit artifacts must not be created until the session scope baseline is accepted or amended',
    'Optional authority artifact justification and adoption',
]:
    if phrase not in scope_template:
        fail(f'PROD-L8.7 SESSION_SCOPE.md missing start checkpoint authority phrase: {phrase}')
unresolved_template = (root / 'core/templates/session/unresolved-items.md').read_text(errors='ignore')
for phrase in [
    'Why it is safe enough for now',
    'How to challenge or change it',
    'Current Checkpoint Feed',
]:
    if phrase not in unresolved_template:
        fail(f'PROD-L8.7 unresolved-items.md missing checkpoint-feed phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.7 start checkpoint, unresolved disclosure, validator scope, and date concordance static check')


# PROD-L8.8 runtime context consolidation and optional authority responsibility hardening checks
session_state_template = root / 'core/templates/session/SESSION_STATE.json'
session_state = json.loads(session_state_template.read_text())
if 'run_context' not in session_state:
    fail('PROD-L8.8 SESSION_STATE.json missing run_context')
for key in ['run_started_at_utc', 'run_started_date_utc', 'timezone_basis', 'source']:
    if key not in session_state['run_context']:
        fail(f'PROD-L8.8 SESSION_STATE.json run_context missing key: {key}')
if (root / 'core/templates/session/bootstrap/RUN_CONTEXT.json').exists():
    fail('PROD-L8.8 separate RUN_CONTEXT.json template must not exist')
for rel in ['core/commands/start.md', 'core/protocol/SESSION_ARTIFACTS.md', 'core/templates/session/bootstrap/BOOTSTRAP_REPORT.md']:
    body = (root / rel).read_text(errors='ignore')
    if 'RUN_CONTEXT.json' in body:
        fail(f'PROD-L8.8 {rel} still references RUN_CONTEXT.json')
scope_body = (root / 'core/templates/session/SESSION_SCOPE.md').read_text(errors='ignore')
for phrase in [
    'complete active session authority',
    'Optional `REQUIREMENTS.md` and `DESIGN.md` may provide detailed requirement/design authority only when this file explicitly adopts them',
    'Adopted requirements / sections',
    'Adopted design decisions / sections',
    'Close must evaluate satisfaction against `SESSION_SCOPE.md` first',
]:
    if phrase not in scope_body:
        fail(f'PROD-L8.8 SESSION_SCOPE.md missing complete-authority/adoption phrase: {phrase}')
req_body = (root / 'core/templates/session/REQUIREMENTS.md').read_text(errors='ignore')
for phrase in [
    'subordinate to `SESSION_SCOPE.md`',
    'Only requirement IDs or sections explicitly adopted in `SESSION_SCOPE.md` are in scope',
    'This artifact owns:',
    'This artifact does not own:',
    'Requirements Self-Check',
]:
    if phrase not in req_body:
        fail(f'PROD-L8.8 REQUIREMENTS.md missing responsibility phrase: {phrase}')
for forbidden in ['Baseline Identity', 'Baseline Self-Check', 'Baseline Input-to-Requirement Coverage Check']:
    if forbidden in req_body:
        fail(f'PROD-L8.8 REQUIREMENTS.md retains old baseline section: {forbidden}')
design_body = (root / 'core/templates/session/DESIGN.md').read_text(errors='ignore')
for phrase in [
    'subordinate to `SESSION_SCOPE.md`',
    'Only design decisions or sections explicitly adopted in `SESSION_SCOPE.md` govern implementation',
    'This artifact owns:',
    'This artifact does not own:',
    'No full implementation-unit artifacts or detailed implementation-unit plans are created here before baseline acceptance',
]:
    if phrase not in design_body:
        fail(f'PROD-L8.8 DESIGN.md missing responsibility phrase: {phrase}')
for forbidden in ['Delivery / Slice / Phase / Implementation-Unit Mapping', 'Contract artifact']:
    if forbidden in design_body:
        fail(f'PROD-L8.8 DESIGN.md retains implementation-unit planning section: {forbidden}')
print('PASS: HIRMOS PROD-L8.8 runtime context consolidation and optional authority responsibility static check')


# PROD-L8.9A/B runtime focus model and delivery baseline artifact checks
session_state_template = json.loads((root / 'core/templates/session/SESSION_STATE.json').read_text())
for key in ['session_focus', 'active_authority', 'active_delivery_id', 'active_delivery_scope', 'active_phase']:
    if key not in session_state_template:
        fail(f'PROD-L8.9A SESSION_STATE.json missing runtime focus key: {key}')
capability_routing_body = (root / 'core/protocol/CAPABILITY_ROUTING.md').read_text()
for phrase in ['SINGLE_SESSION_MINIMAL', 'DELIVERY_BASELINE', 'DELIVERY_PHASE_SESSION', 'session_focus = delivery_baseline', 'phase coverage plan']:
    if phrase not in capability_routing_body:
        fail(f'PROD-L8.9A CAPABILITY_ROUTING.md missing focus-routing phrase: {phrase}')
commands_body = (root / 'core/protocol/COMMANDS.md').read_text()
for phrase in ['runtime session envelope', 'session_focus', 'SESSION_SCOPE.md is required when the session focus has a bounded phase/session work scope']:
    if phrase not in commands_body:
        fail(f'PROD-L8.9A COMMANDS.md missing runtime focus phrase: {phrase}')
delivery_scope_body = (root / 'core/templates/system/delivery/DELIVERY_SCOPE.md').read_text()
for phrase in ['READY_FOR_BASELINE_REVIEW', 'Optional Authority Artifact Justification and Adoption', 'Delivery-Level Unresolved Items', 'Phase Coverage Plan', 'Delivery Coverage Self-Check', 'not instantiated']:
    if phrase not in delivery_scope_body:
        fail(f'PROD-L8.9B DELIVERY_SCOPE.md missing delivery-baseline phrase: {phrase}')
for rel in ['core/templates/system/delivery/unresolved-items.md', 'core/templates/system/delivery/REQUIREMENTS.md', 'core/templates/system/delivery/DESIGN.md']:
    if not (root / rel).exists():
        fail(f'PROD-L8.9B missing delivery baseline template: {rel}')
delivery_unresolved_body = (root / 'core/templates/system/delivery/unresolved-items.md').read_text()
for phrase in ['Current Checkpoint Feed', 'Gated delivery items', 'Non-gating delivery assumptions', 'Technical-review delivery items', 'survives across all sessions']:
    if phrase not in delivery_unresolved_body:
        fail(f'PROD-L8.9B delivery unresolved template missing phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.9A/B runtime focus and delivery baseline artifact static check')

# PROD-L8.9E/F checkpoint templates, validators, and regression fixture checks
for rel in [
    'core/templates/checkpoints/START_CHECKPOINT_OUTPUT.md',
    'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md',
    'core/templates/checkpoints/SESSION_BASELINE_CHECKPOINT_OUTPUT.md',
]:
    if not (root / rel).exists():
        fail(f'PROD-L8.9E missing checkpoint template: {rel}')
start_checkpoint_body = (root / 'core/templates/checkpoints/START_CHECKPOINT_OUTPUT.md').read_text(errors='ignore')
for phrase in ['checkpoint output selector', 'DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md', 'SESSION_BASELINE_CHECKPOINT_OUTPUT.md', 'session_focus', 'Do not treat delivery-level unresolved items as session-level unresolved items']:
    if phrase not in start_checkpoint_body:
        fail(f'PROD-L8.9E START_CHECKPOINT_OUTPUT.md missing focus selector phrase: {phrase}')
delivery_checkpoint_body = (root / 'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md').read_text(errors='ignore')
for phrase in ['Delivery Baseline — Review or Change', '_hirmos/system/delivery/<delivery-id>/unresolved-items.md#Current Checkpoint Feed', 'All in-scope delivery requirements have planned phase coverage', 'Do not create or reference concrete future `PHASE-xx.md` paths unless those files exist', 'pause again for Session Baseline — Review or Change before implementation begins']:
    if phrase not in delivery_checkpoint_body:
        fail(f'PROD-L8.9E DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md missing phrase: {phrase}')
session_checkpoint_body = (root / 'core/templates/checkpoints/SESSION_BASELINE_CHECKPOINT_OUTPUT.md').read_text(errors='ignore')
for phrase in ['Session Baseline — Review or Change', '_hirmos/session/unresolved-items.md#Current Checkpoint Feed', 'Delivery assumptions resurfaced in this session', 'No accepted delivery assumptions were challenged by this session baseline', 'instantiate implementation-unit artifacts if needed and begin governed implementation']:
    if phrase not in session_checkpoint_body:
        fail(f'PROD-L8.9E SESSION_BASELINE_CHECKPOINT_OUTPUT.md missing phrase: {phrase}')
for rel, phrases in {
    'core/protocol/CAPABILITY_ROUTING.md': ['PROD-L8.9E/F Checkpoint and Validation Routing', 'delivery_baseline` must use `DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md`', 'session-level unresolved items'],
    'core/protocol/COMMANDS.md': ['PROD-L8.9E/F Checkpoint Template Enforcement', 'must not skip from delivery-baseline acceptance directly into implementation'],
    'core/commands/start.md': ['PROD-L8.9E/F Focus-Aware Checkpoint Output', 'A delivery-baseline pause must not create `_hirmos/session/SESSION_SCOPE.md`'],
    'core/commands/continue.md': ['PROD-L8.9E/F Baseline Acceptance Boundary', 'must not implement directly from the delivery-baseline checkpoint'],
    'core/commands/status.md': ['PROD-L8.9E/F Checkpoint Status Reporting', 'prematurely instantiated'],
    'core/commands/close.md': ['PROD-L8.9E/F Focus-Aware Close Guard', 'must not claim implementation completion from a delivery-baseline session'],
}.items():
    text = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase not in text:
            fail(f'PROD-L8.9E/F {rel} missing phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.9E/F checkpoint template and focus-aware validator static check')


# PROD-L8.10 delivery-baseline session-surface minimality and validator concordance checks
for rel, phrases in {
    'core/protocol/COMMANDS.md': ['PROD-L8.10 delivery-baseline session-surface minimality', 'session unresolved as `NOT_APPLICABLE`', 'must not create `_hirmos/session/unresolved-items.md`'],
    'core/protocol/CAPABILITY_ROUTING.md': ['PROD-L8.10 Delivery-Baseline Surface Minimality Routing', 'must not create `_hirmos/session/unresolved-items.md`', 'Status and checkpoints must report session unresolved as `NOT_APPLICABLE`'],
    'core/protocol/DELIVERY_GOVERNANCE.md': ['PROD-L8.10 Delivery-Baseline Surface Minimality', '_hirmos/session/SESSION_SCOPE.md` and `_hirmos/session/unresolved-items.md` are not applicable', 'project-agnostic'],
    'core/commands/start.md': ['PROD-L8.10 delivery-baseline surface rule', 'must not create `_hirmos/session/SESSION_SCOPE.md` or `_hirmos/session/unresolved-items.md`'],
    'core/commands/continue.md': ['PROD-L8.10 delivery-baseline continuation surface rule', 'session-level unresolved items remain `NOT_APPLICABLE`'],
    'core/commands/status.md': ['PROD-L8.10 delivery-baseline unresolved reporting', 'session-level unresolved register in this focus is a surface-minimality conflict'],
    'core/commands/close.md': ['PROD-L8.10 delivery-baseline close guard', 'presence of `_hirmos/session/unresolved-items.md` during delivery-baseline focus is a concordance defect'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.10 Delivery-Baseline Session Surface Minimality Record', 'Session unresolved register', 'Delivery unresolved register'],
    'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md': ['Surface Minimality Requirement', 'Do not list `_hirmos/session/unresolved-items.md`'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.10 delivery-baseline minimality {rel} missing phrase: {phrase}')

print('PASS: HIRMOS PROD-L8.10 delivery-baseline session-surface minimality static check')


# PROD-L8.11 delivery-baseline optional authority location hardening checks
for rel, phrases in {
    'core/protocol/COMMANDS.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location', 'must not create, update, list, or depend on `_hirmos/session/REQUIREMENTS.md` or `_hirmos/session/DESIGN.md`'],
    'core/protocol/CAPABILITY_ROUTING.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location', '_hirmos/system/delivery/<delivery-id>/REQUIREMENTS.md', '_hirmos/system/delivery/<delivery-id>/DESIGN.md'],
    'core/protocol/DELIVERY_GOVERNANCE.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location', 'If separate optional authority is not justified, requirements and design decisions remain inside `DELIVERY_SCOPE.md` only'],
    'core/commands/start.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location', 'During `delivery_baseline`, HIRMOS must not create, update, list, or depend on `_hirmos/session/REQUIREMENTS.md` or `_hirmos/session/DESIGN.md`'],
    'core/commands/continue.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location', 'Session-level optional authority artifacts become applicable only after the flow advances to a bounded `phase_session_baseline` or `session_baseline` focus'],
    'core/commands/status.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location'],
    'core/commands/close.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location', 'During `delivery_baseline`, HIRMOS must not create, update, list, or depend on `_hirmos/session/REQUIREMENTS.md` or `_hirmos/session/DESIGN.md`'],
    'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location', 'Do not list `_hirmos/session/REQUIREMENTS.md` or `_hirmos/session/DESIGN.md` during `delivery_baseline`'],
    'extensions/design-agent/capabilities/delivery-baseline/entrypoints/default.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location'],
    'extensions/design-agent/capabilities/requirements-design/entrypoints/default.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location'],
    'extensions/design-agent/capabilities/system-design/entrypoints/default.md': ['PROD-L8.11 Delivery-Baseline Optional Authority Location'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.11 optional authority location {rel} missing phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.11 delivery-baseline optional authority location static check')


# PROD-L8.13 delivery review wording and current-state-first generated artifact cleanup checks
for rel, phrases in {
    'core/protocol/COMMANDS.md': ['PROD-L8.13 Delivery Review Wording', 'Candidate Delivery', 'current-state-first evidence'],
    'core/protocol/CAPABILITY_ROUTING.md': ['PROD-L8.13 Delivery Review Wording', 'current-state-first explanations'],
    'core/protocol/DELIVERY_GOVERNANCE.md': ['PROD-L8.13 Delivery Review Wording and Current-State-First Generated Artifacts', 'Project-type labels', 'supporting evidence metadata'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['PROD-L8.13 Status-Aware Delivery Wording', 'Candidate Delivery', 'Delivery Under Baseline Review'],
    'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md': ['PROD-L8.13 Current-State-First Wording', 'Candidate Delivery', 'current system state'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.13 Delivery Review Wording Record', 'current-state-first routing explanation'],
    'extensions/design-agent/entrypoints/default.md': ['PROD-L8.13 Current-State-First Generated Artifact Cleanup'],
    'extensions/design-agent/capabilities/delivery-baseline/entrypoints/default.md': ['PROD-L8.13 Current-State-First Generated Artifact Cleanup'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.13 delivery wording/current-state-first {rel} missing phrase: {phrase}')

plan_template_body = (root/'core/templates/system/delivery/DELIVERY_PLAN.md').read_text(errors='ignore')
if re.search(r'^##\s+Active Delivery\s*$', plan_template_body, re.I | re.M):
    fail('PROD-L8.13 DELIVERY_PLAN.md template must not use a bare Active Delivery heading for pre-acceptance contexts')
print('PASS: HIRMOS PROD-L8.13 delivery review wording static check')

# PROD-L8.21 IU set authority, minimum unit contract, and close-time concordance checks
for rel, phrases in {
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.21 IU Set Authority Checkpoint', 'IMPLEMENTATION_AUTHORIZED', 'IU Set Coverage Map', 'Minimum IU content standard'],
    'core/templates/session/implementation-units/IU.md': ['PROD-L8.21 Minimum IU Contract', 'Source Scope Traceability', 'Minimum Contract Self-Check', 'Failure / route-back condition'],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': ['PROD-L8.21 IU set authority planning', 'IU Set Authority Checkpoint', 'IMPLEMENTATION_AUTHORIZED'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['PROD-L8.21 execution authorization proof', 'Authorization decision: IMPLEMENTATION_AUTHORIZED', 'thin IU stubs'],
    'core/templates/session/SESSION_SCOPE.md': ['PROD-L8.21 Session-to-IU Coverage Requirement', 'Implementation Shape Preview is not execution authority'],
    'core/templates/system/delivery/phases/PHASE.md': ['PROD-L8.21 Close-Time Phase Concordance Sweep', 'not yet closed', 'explicitly labeled historical'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['PROD-L8.21 Delivery Close Concordance Sweep', 'stale active/pointer sections block delivery-close success claims'],
    'core/templates/session/EVIDENCE.md': ['PROD-L8.21 Acceptance Evidence Semantics', 'Implementation accepted', 'Runtime verified', 'Production verified'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.21 Acceptance Evidence Semantics', 'implementation accepted', 'runtime verified', 'production verified'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['PROD-L8.21 Source Artifact Index Placeholder Rule', 'none', 'not separately created'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.21 close-time concordance hardening', 'timestamp completeness and monotonicity', 'evidence semantics separation'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.21 IU/close concordance surface {rel} missing phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.21 IU set authority and close-time concordance static check')


# PROD-L8.22 phase and delivery evidence-backed review gate checks
for rel, phrases in {
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.22 Evidence-Backed Review Gate Salvage', 'Aggregate review gate rule', 'Actual-codebase review rule'],
    'core/templates/session/EVIDENCE.md': ['PROD-L8.22 Review Gate Evidence', 'Actual codebase reviewed', 'What is not claimed'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.22 Session / Phase / Delivery Review Gate Ledger', 'Review boundary', 'What is not claimed'],
    'core/templates/system/delivery/phases/PHASE.md': ['PROD-L8.22 Phase Review Gate', 'Actual final codebase reviewed', 'Why this result is honest'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['PROD-L8.22 Delivery Review Gate', 'End-to-end workflow evidence', 'What is not claimed'],
    'core/templates/system/delivery/DELIVERY_SCOPE.md': ['PROD-L8.22 Delivery Review Gate Authority', 'Requirements/scope coverage posture', 'Production evidence level'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.22 phase and delivery evidence-backed review gates', 'Phase review gate', 'Delivery review gate'],
    'extensions/implementation-agent/capabilities/session-implementation-review/entrypoints/default.md': ['PROD-L8.22 Session Implementation Review Gate', 'actual final codebase reviewed', 'what is not claimed'],
    'extensions/implementation-agent/capabilities/validation-review/entrypoints/default.md': ['PROD-L8.22 Validation Review Gate Discipline', 'claims not supported'],
    'docs/2-methodology/evidence-backed-review.md': ['## Review Gate Salvage', 'A passing static check is not a delivery review'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.22 review gate surface {rel} missing phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.22 phase and delivery review gate static check')


# PROD-L8.23 generated-run IU enforcement and runtime artifact validator hardening
for rel, phrases in {
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.23 Generated-Run IU Enforcement Checkpoint', 'IU files created before material edits', 'IU Set Coverage Map'],
    'core/templates/session/implementation-units/IU.md': ['PROD-L8.23 Generated IU Runtime-Enforcement Notes', 'thin IU self-attestation'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.23 Generated-Run Runtime Artifact Validation', 'generated-run validation', 'minimum IU contract'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.23 Generated-Run Close Concordance Validation', 'timestamp completeness', 'delivery-plan status-log coverage'],
    'core/templates/system/delivery/phases/PHASE.md': ['PROD-L8.23 Generated Phase Close Concordance', 'NOT_ASSESSED'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['PROD-L8.23 Delivery Status Log Completeness', 'phase close chronology'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['PROD-L8.23 Generated Source Index Concordance', 'Blank requirement/design/evidence source rows'],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': ['PROD-L8.23 Generated-Run Enforcement Duty', 'Thin generated IU stubs'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['PROD-L8.23 Runtime Authority Enforcement', 'must not proceed on transcript claims'],
    'docs/2-methodology/implementation-evidence-and-claim-reconciliation.md': ['## Generated-Run Validation Boundary', 'generated session archives'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.23 generated-run enforcement surface {rel} missing phrase: {phrase}')


def _generated_session_dirs():
    dirs = []
    history = root / 'system/history/sessions'
    if history.exists():
        for child in sorted(history.iterdir()):
            if child.is_dir() and ((child / 'SESSION_LEDGER.md').exists() or (child / 'SESSION_STATE.json').exists()):
                dirs.append(child)
    active = root / 'session'
    if active.exists() and ((active / 'SESSION_LEDGER.md').exists() or any((active / 'implementation-units').glob('IU-*.md'))):
        # The shipped framework idle template has no real session id and no IUs; runtime checks below no-op unless real artifacts exist.
        dirs.append(active)
    return dirs


def _nonblank_lines(text):
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def _runtime_session_state_is_real(state):
    sid = (state.get('session_id') or '').strip()
    status = (state.get('status') or '').strip()
    return bool(sid) or status not in ('idle', '')

for session_dir in _generated_session_dirs():
    iu_paths = _iu_files(session_dir)
    execution_path = session_dir / 'SESSION_LEDGER.md'
    execution_body = execution_path.read_text(errors='ignore') if execution_path.exists() else ''

    if iu_paths:
        required_execution_markers = [
            'PROD-L8.21 IU Set Authority Checkpoint',
            'IU Set Coverage Map',
        ]
        for marker in required_execution_markers:
            if marker.lower() not in execution_body.lower():
                fail(f'PROD-L8.23 generated IU-mode session {session_dir.relative_to(root)} missing SESSION_LEDGER marker: {marker}')
        if not re.search(r'Authorization decision\s*:\s*(IMPLEMENTATION_AUTHORIZED|BLOCKED|LIGHTWEIGHT_NO_IU)', execution_body, re.I):
            fail(f'PROD-L8.23 generated IU-mode session {session_dir.relative_to(root)} missing authorization decision')
        if not re.search(r'IU files created before material edits\s*:\s*YES', execution_body, re.I):
            fail(f'PROD-L8.23 generated IU-mode session {session_dir.relative_to(root)} missing pre-material-edit IU timing proof')

    for iu_path in iu_paths:
        txt = iu_path.read_text(errors='ignore')
        low = txt.lower()
        lines = _nonblank_lines(txt)
        if len(lines) < 30:
            fail(f'PROD-L8.23 generated IU too thin: {iu_path.relative_to(root)} has {len(lines)} nonblank lines')
        required_iw = ['objective', 'source scope', 'in scope', 'out of scope', 'implementation requirements', 'verification', 'evidence', 'acceptance criteria', 'pre-execution', 'failure']
        missing_iw = [p for p in required_iw if p not in low]
        if missing_iw:
            fail(f'PROD-L8.23 generated IU missing minimum contract fields in {iu_path.relative_to(root)}: {missing_iw}')

    state_path = session_dir / 'SESSION_STATE.json'
    if state_path.exists() and session_dir.name != 'session':
        try:
            state = json.loads(state_path.read_text())
        except Exception as exc:
            fail(f'PROD-L8.23 archived SESSION_STATE.json invalid JSON at {state_path.relative_to(root)}: {exc}')
        if _runtime_session_state_is_real(state):
            for key in ['created_at', 'updated_at']:
                if not state.get(key):
                    fail(f'PROD-L8.23 archived SESSION_STATE.json missing {key}: {state_path.relative_to(root)}')
            if state.get('run_context') is None:
                fail(f'PROD-L8.23 archived SESSION_STATE.json missing run_context: {state_path.relative_to(root)}')

# Phase close freshness checks for generated delivery phase files only.
delivery_root = root / 'system/delivery'
if delivery_root.exists():
    for phase_path in delivery_root.glob('*/phases/PHASE-*.md'):
        txt = phase_path.read_text(errors='ignore')
        if re.search(r'Lifecycle status\s*:\s*ACCEPTED', txt, re.I):
            # A current accepted phase may preserve older NOT_ASSESSED only if those sections are explicitly historical.
            if re.search(r'Binary Exit Criteria[\s\S]{0,2500}(NOT_ASSESSED|PENDING)', txt, re.I) and not re.search(r'historical|superseded|prior state', txt, re.I):
                fail(f'PROD-L8.23 accepted generated phase has current stale binary exit criteria: {phase_path.relative_to(root)}')

    plan = delivery_root / 'DELIVERY_PLAN.md'
    if plan.exists():
        plan_txt = plan.read_text(errors='ignore')
        # A status pointer is a projection of the actual phase owner, not a
        # keyword anywhere in the roadmap (nor a same-numbered sibling phase).
        for problem in _phase_status_pointer_problems(root, plan_txt, _read_optional_text(root / 'session/SESSION_STATE.json')):
            fail('PROD-L8.23 phase navigation FACT: ' + problem)

# Current system state source index placeholder check for generated current-state files.
css = root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md'
if css.exists():
    css_txt = css.read_text(errors='ignore')
    if re.search(r'\|\s*(Requirement Sources|Design Sources|Evidence Sources)\s*\|\s*\|', css_txt, re.I):
        fail('PROD-L8.23 CURRENT_SYSTEM_STATE.md contains blank Source Artifact Index placeholder rows')

print('PASS: HIRMOS PROD-L8.23 generated-run IU enforcement and runtime artifact validator hardening static/runtime check')

# PROD-L8.24 pre-execution ledger enforcement and generated review gate validation
for rel, phrases in {
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.24 Pre-Execution Ledger Enforcement', 'Pre-Material-Edit Ledger Row', 'Material Edit Start Record', 'Retrospective checkpoint or IU expansion'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.24 Pre-Execution Ledger and Generated Review Validation', 'retrospective validator compliance', 'generated phase and delivery close artifacts'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.24 Retrospective Governance Close Guard', 'must not create or expand pre-execution authority for the first time'],
    'core/templates/system/delivery/phases/PHASE.md': ['PROD-L8.24 Generated Phase Review Gate Validation', 'Actual final codebase reviewed', 'What is not claimed'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['PROD-L8.24 Generated Delivery Review Gate Validation', 'end-to-end workflow evidence', 'why the result is honest'],
    'core/templates/system/delivery/DELIVERY_SCOPE.md': ['PROD-L8.24 Delivery Scope Close Concordance', 'planned', 'NOT_STARTED'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['PROD-L8.24 Source Artifact Index Runtime Placeholder Guard', 'delivery / session / archive / generated synthesis'],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': ['PROD-L8.24 Pre-Execution Ledger Duty', 'Retrospective checkpoint or IU expansion: NO'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['PROD-L8.24 Material Edit Start Gate', 'Material Edit Start Record'],
    'extensions/implementation-agent/capabilities/session-implementation-review/entrypoints/default.md': ['PROD-L8.24 Generated Review Gate Validation', 'what is not claimed'],
    'docs/2-methodology/implementation-evidence-and-claim-reconciliation.md': ['## Retrospective Compliance Boundary', 'active ledger must prove pre-execution authorization'],
}.items():
    body = (root/rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.24 pre-execution/review surface {rel} missing phrase: {phrase}')

_RETROSPECTIVE_GOVERNANCE_PATTERNS = [
    r'adding the required IU authority checkpoint',
    r'expanding archived IU files',
    r'to satisfy the validator',
    r'retrofit(?:ted|ting)?\s+(?:the\s+)?IU',
    r'backfill(?:ed|ing)?\s+(?:the\s+)?IU',
    r'validator cleanup',
    r'patching historical archives',
    r'patch(?:ed|ing)?\s+(?:the\s+)?historical archives?\s+so\s+.*validator\s+passes',
    r'patch(?:ed|ing)?\s+(?:historical\s+)?archives?\s+.*to\s+satisfy\s+the\s+validator',
]

def _section_after_heading(body: str, heading_pattern: str, max_chars: int | None = None) -> str:
    match = re.search(heading_pattern, body, re.I)
    if not match:
        return ''
    tail = body[match.start():]
    nxt = re.search(r'\n##\s+', tail[len(match.group(0)):])
    section = tail if not nxt else tail[:len(match.group(0)) + nxt.start()]
    return section[:max_chars] if max_chars else section


def _contains_concrete_review_gate(body: str, gate: str, required_fields: list[str]) -> tuple[bool, list[str]]:
    # Accept both exact PROD-L8.22 heading and generated headings that include the gate name.
    if gate.lower() not in body.lower():
        return False, required_fields
    section = _section_after_heading(body, rf'##[^\n]*{re.escape(gate)}[^\n]*') or body
    missing = []
    for field in required_fields:
        if not re.search(rf'{re.escape(field)}\s*:\s*(?!\s*$)(?!\s*(TBD|TODO|PENDING|NOT_STARTED|NOT_ASSESSED)\s*$).+', section, re.I | re.M):
            missing.append(field)
    return not missing, missing


def _delivery_scope_stale_after_close(scope_txt: str) -> bool:
    finalish = re.search(r'(Delivery close|Final delivery|Delivery status|Lifecycle status)[^\n]{0,80}(ACCEPTED|CLOSED|PARTIAL|PASS)', scope_txt, re.I)
    stale = re.search(r'\b(ready_for_adoption|planned|PENDING|NOT_STARTED)\b', scope_txt, re.I)
    if finalish and stale and not re.search(r'historical|superseded|prior state|baseline snapshot', scope_txt, re.I):
        return True
    return False

for session_dir in _generated_session_dirs():
    iu_paths = _iu_files(session_dir)
    execution_path = session_dir / 'SESSION_LEDGER.md'
    execution_body = execution_path.read_text(errors='ignore') if execution_path.exists() else ''
    if iu_paths:
        for pattern in _RETROSPECTIVE_GOVERNANCE_PATTERNS:
            if re.search(pattern, execution_body, re.I):
                fail(f'PROD-L8.24 generated session contains retrospective IU governance wording in {session_dir.relative_to(root)}: {pattern}')
        required_l824 = [
            'PROD-L8.24 Pre-Execution Ledger Enforcement',
            'Pre-Material-Edit Ledger Row',
            'Material Edit Start Record',
        ]
        for marker in required_l824:
            if marker.lower() not in execution_body.lower():
                fail(f'PROD-L8.24 generated IU-mode session {session_dir.relative_to(root)} missing pre-execution ledger marker: {marker}')
        pre_idx = execution_body.lower().find('pre-material-edit ledger row')
        start_idx = execution_body.lower().find('material edit start record')
        auth_idx = execution_body.lower().find('prod-l8.21 iu set authority checkpoint')
        if not (pre_idx >= 0 and auth_idx >= 0 and pre_idx <= auth_idx):
            fail(f'PROD-L8.24 generated IU-mode session {session_dir.relative_to(root)} must record pre-material-edit ledger before/with IU authority checkpoint')
        if start_idx < 0 or not (pre_idx < start_idx):
            fail(f'PROD-L8.24 generated IU-mode session {session_dir.relative_to(root)} must record material edit start after pre-material-edit ledger')
        pre_section = execution_body[pre_idx:start_idx if start_idx > pre_idx else len(execution_body)]
        if not re.search(r'Material implementation started\s*:\s*NO', pre_section, re.I):
            fail(f'PROD-L8.24 generated IU-mode session {session_dir.relative_to(root)} missing Material implementation started: NO before edits')
        if not re.search(r'Retrospective checkpoint or IU expansion\s*:\s*NO', pre_section, re.I):
            fail(f'PROD-L8.24 generated IU-mode session {session_dir.relative_to(root)} missing Retrospective checkpoint or IU expansion: NO before edits')
        if re.search(r'Retrospective checkpoint or IU expansion\s*:\s*YES', execution_body, re.I):
            fail(f'PROD-L8.24 generated IU-mode session {session_dir.relative_to(root)} admits retrospective IU checkpoint/expansion; not clean governance')

# Generated phase review-gate instantiation checks.
if delivery_root.exists():
    phase_required = [
        'Actual final codebase reviewed',
        'Scope coverage result',
        'Runtime evidence level',
        'Production evidence level',
        'Final phase review result',
        'Why this result is honest',
        'What is not claimed',
    ]
    for phase_path in delivery_root.glob('*/phases/PHASE-*.md'):
        txt = phase_path.read_text(errors='ignore')
        if re.search(r'Lifecycle status\s*:\s*(ACCEPTED|CLOSED|PARTIAL)', txt, re.I):
            ok, missing = _contains_concrete_review_gate(txt, 'Phase Review Gate', phase_required)
            if not ok:
                fail(f'PROD-L8.24 generated phase missing concrete review gate fields in {phase_path.relative_to(root)}: {missing}')

    delivery_required = [
        'Phases reviewed',
        'Accepted source artifacts reviewed',
        'Cross-phase integration reviewed',
        'End-to-end workflow evidence',
        'Requirements/scope coverage posture',
        'Runtime evidence level',
        'Production evidence level',
        'Final delivery result',
        'What is not claimed',
        'Why this result is honest',
    ]
    plan = delivery_root / 'DELIVERY_PLAN.md'
    if plan.exists():
        plan_txt = plan.read_text(errors='ignore')
        if re.search(r'(Final delivery result|Delivery status|Lifecycle status)\s*:\s*(PASS|PARTIAL|ACCEPTED|CLOSED|FAILED|BLOCKED)', plan_txt, re.I):
            ok, missing = _contains_concrete_review_gate(plan_txt, 'Delivery Review Gate', delivery_required)
            if not ok:
                fail(f'PROD-L8.24 DELIVERY_PLAN.md missing concrete delivery review gate fields: {missing}')
    for scope_path in delivery_root.glob('*/DELIVERY_SCOPE.md'):
        scope_txt = scope_path.read_text(errors='ignore')
        if _delivery_scope_stale_after_close(scope_txt):
            fail(f'PROD-L8.24 generated DELIVERY_SCOPE.md has stale close concordance: {scope_path.relative_to(root)}')

# Stronger source-index placeholder validation for generated current-state files.
css = root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md'
if css.exists():
    css_txt = css.read_text(errors='ignore')
    source_section = _section_after_heading(css_txt, r'##\s*\d*\.?\s*Source Artifact Index[^\n]*') or css_txt
    placeholder_patterns = [
        r'^\|\s*\|\s*delivery\s*/\s*session\s*/\s*archive\s*/\s*generated synthesis\s*\|',
        r'^\|\s*\|\s*[^|]+\|\s*(active\s*/\s*accepted\s*/\s*archived\s*/\s*superseded\s*/\s*not source authority)',
        r'^\|\s*(Requirement Sources|Design Sources|Evidence Sources)\s*\|\s*\|',
    ]
    for pattern in placeholder_patterns:
        if re.search(pattern, css_txt, re.I | re.M):
            fail('PROD-L8.24 CURRENT_SYSTEM_STATE.md contains generated Source Artifact Index placeholder row')

# Scoped runtime/provider claim concordance. Do not allow broad verified claims when corresponding critical-flow evidence is explicitly not run.
combined_generated_text = ''
for rel_root in [root / 'system/accepted-state', root / 'system/delivery']:
    if rel_root.exists():
        for md in rel_root.rglob('*.md'):
            combined_generated_text += '\n' + md.read_text(errors='ignore')[:200000]
if re.search(r'LOCAL_RUNTIME_VERIFIED|USER_ENVIRONMENT_VERIFIED|PRODUCTION_READINESS_VERIFIED', combined_generated_text, re.I) and re.search(r'critical[- ]flow|end[- ]to[- ]end|browser|provider|openai|image', combined_generated_text, re.I) and re.search(r'NOT_RUN|not run|not verified|absent', combined_generated_text, re.I):
    if not re.search(r'(scoped per|per DAC|per requirement|limited to|not claimed for|except|partial)', combined_generated_text, re.I):
        fail('PROD-L8.24 runtime/provider verification claim is not scoped while related critical-flow evidence is not run')

print('PASS: HIRMOS PROD-L8.24 pre-execution ledger enforcement and generated review gate validation static/runtime check')

# PROD-L8.26 delivery close concordance simplification and evidence posture hardening
for rel, phrases in {
    'core/templates/system/delivery/DELIVERY_SCOPE.md': ['PROD-L8.26 Delivery Close Concordance Simplification and Evidence Posture Hardening', 'Compact Derived Delivery Close Posture', 'pointer', 'must not claim `LOCAL_E2E_VERIFIED`'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['PROD-L8.26 Delivery Close Concordance Simplification', 'roadmap/register records delivery navigation and status pointers only'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['PROD-L8.26 Accepted-State Navigation Simplification and Evidence Posture', 'pointer-complete, not evidence-complete'],
    'core/templates/system/delivery/unresolved-items.md': ['PROD-L8.26 Live-Only Close Reconciliation', 'live delivery-level unresolved items only'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.26 Delivery Close Concordance Simplification and Evidence Posture Hardening', 'reduce duplicated close truth', 'dangerous evidence contradictions'],
    'core/commands/close.md': ['PROD-L8.26 Delivery Close Concordance Simplification and Evidence Posture Hardening', 'simplified close ownership model'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.26 Evidence Posture Simplification', 'Implementation coverage', 'Local runtime evidence', 'Production evidence'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.26 Delivery Close Simplification Control', 'Runtime evidence claim scope'],
}.items():
    body = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.26 delivery/evidence simplification surface {rel} missing phrase: {phrase}')

# Generated archive SESSION_STATE normalization guard.
for session_dir in _generated_session_dirs():
    if session_dir == root / 'session':
        continue
    state_path = session_dir / 'SESSION_STATE.json'
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(errors='ignore'))
        except Exception:
            state = {}
        serialized = json.dumps(state).lower()
        status = str(state.get('status', '')).lower()
        lifecycle = str(state.get('lifecycle_stage', '')).lower()
        if status in {'active', 'in_progress'} or lifecycle in {'implementation', 'implementation_complete', 'close_ready', 'active'}:
            fail(f'PROD-L8.26 archived SESSION_STATE.json remains active in {state_path.relative_to(root)}')
        if re.search(r'_hirmos/session/(SESSION_SCOPE|SESSION_LEDGER|unresolved-items|EVIDENCE|implementation-units/IU-)', serialized, re.I):
            if not re.search(r'history|archiv|closed|terminal', serialized, re.I):
                fail(f'PROD-L8.26 archived SESSION_STATE.json points to active session authority without history normalization in {state_path.relative_to(root)}')

# Generated delivery-close item concordance: actual owned disposition, not
# global lexical presence of the template's allowed outcomes.
if delivery_root.exists():
    plan_path = delivery_root / 'DELIVERY_PLAN.md'
    plan_text = plan_path.read_text(encoding='utf-8') if plan_path.is_file() else ''
    for scope_path in delivery_root.glob('*/DELIVERY_SCOPE.md'):
        for problem in _delivery_close_problems(root, scope_path, plan_text):
            fail(f'PROD-L8.26 {problem}: {scope_path.parent.relative_to(root)}; inspect {scope_path.relative_to(root)} and {scope_path.with_name("unresolved-items.md").relative_to(root)}')

# Generated delivery/current-state runtime overclaim guard.
combined_delivery_state_text = ''
for rel_root in [root / 'system/accepted-state', root / 'system/delivery']:
    if rel_root.exists():
        for md in rel_root.rglob('*.md'):
            combined_delivery_state_text += '\n' + md.read_text(errors='ignore')[:200000]
if re.search(r'\b(PASS|CLOSED_ACCEPTED|LOCAL_E2E_VERIFIED|LOCAL_RUNTIME_VERIFIED|USER_ENVIRONMENT_VERIFIED|PRODUCTION_VERIFIED|PRODUCTION_READINESS_VERIFIED)\b', combined_delivery_state_text, re.I):
    if re.search(r'(critical[- ]flow|end[- ]to[- ]end|browser|provider|openai|image|production|database)', combined_delivery_state_text, re.I) and re.search(r'\b(NOT_RUN|not run|not verified|absent|BLOCKED)\b', combined_delivery_state_text, re.I):
        if not re.search(r'(CLOSED_PARTIAL|ACCEPTED_WITH_LIMITATIONS|implementation accepted|implementation-only|limited to|not claimed for|partial|downgraded|carry-forward)', combined_delivery_state_text, re.I):
            fail('PROD-L8.26 delivery/current-state runtime or production claim is overbroad while material evidence is not run/blocked/absent')

print('PASS: HIRMOS PROD-L8.26 delivery close concordance simplification and evidence posture hardening static/runtime check')

# PROD-L8.27 pre-archive validation gate and archive immutability
for rel, phrases in {
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.27 Pre-Archive Validation Gate and Archive Immutability', 'ACTIVE_FIXABLE', 'ARCHIVE_TRANSACTION_REPAIRABLE', 'ARCHIVE_HISTORICAL_IMMUTABLE', 'do not rewrite history'],
    'core/commands/close.md': ['PROD-L8.27 Pre-Archive Validation Gate and Archive Immutability', 'run the active-session validator before archive preservation', 'Historical governance/evidence failures must not be patched'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.27 Pre-Archive Validation and Historical Archive Integrity', 'lifecycle-aware', 'archive-historical-immutable'],
    'core/protocol/SESSION_ARTIFACTS.md': ['PROD-L8.27 Archive Immutability Artifact Rule', 'archive is historical evidence'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.27 Pre-Archive Validation / Archive Immutability Control', 'Pre-archive validation gate run on active artifacts', 'Historical archive mutation after snapshot'],
    'core/templates/system/history/sessions/ARCHIVE_MANIFEST.md': ['PROD-L8.27 Pre-Archive Validation and Archive Immutability', 'Archive snapshot is historical evidence, not a workspace'],
}.items():
    body = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.27 archive immutability surface {rel} missing phrase: {phrase}')

# Runtime guard: generated archives must not admit historical governance patching as the way to satisfy validation.
_ARCHIVE_PATCHING_PATTERNS = [
    r'patching historical archives',
    r'patch(?:ed|ing)?\s+(?:the\s+)?historical archives?\s+so\s+.*validator\s+passes',
    r'patch(?:ed|ing)?\s+(?:historical\s+)?archives?\s+.*to\s+satisfy\s+the\s+validator',
    r'expanding archived IU files',
    r'adding the required IU authority checkpoint\s+to\s+the\s+archived',
]
for session_dir in _generated_session_dirs():
    if session_dir == root / 'session':
        continue
    archive_text = ''
    for md in session_dir.rglob('*.md'):
        archive_text += '\n' + md.read_text(errors='ignore')[:200000]
    for pattern in _ARCHIVE_PATCHING_PATTERNS:
        if re.search(pattern, archive_text, re.I):
            fail(f'PROD-L8.27 archived session admits historical governance patching instead of archive immutability in {session_dir.relative_to(root)}: {pattern}')

# Runtime guard: if an archive records historical immutable defects, it must not also claim clean normal-close success.
for session_dir in _generated_session_dirs():
    if session_dir == root / 'session':
        continue
    manifest = session_dir / 'ARCHIVE_MANIFEST.md'
    execp = session_dir / 'SESSION_LEDGER.md'
    combined = ''
    if manifest.exists():
        combined += manifest.read_text(errors='ignore')
    if execp.exists():
        combined += '\n' + execp.read_text(errors='ignore')
    if re.search(r'ARCHIVE_HISTORICAL_IMMUTABLE|GOVERNANCE_DEVIATION', combined, re.I):
        if re.search(r'Close output may claim normal close success\s*\|\s*YES|Terminal state\s*:\s*(Closed\s*/\s*Archived|CLOSED_ACCEPTED)', combined, re.I):
            fail(f'PROD-L8.27 archive with historical immutable defect claims clean normal close: {session_dir.relative_to(root)}')

print('PASS: HIRMOS PROD-L8.27 pre-archive validation gate and archive immutability static/runtime check')

# PROD-L8.28 generated IU instantiation and active close concordance
for rel, phrases in {
    'core/templates/session/implementation-units/IU.md': ['PROD-L8.28 Generated IU Full Instantiation and Active Close Concordance', 'thin generated IU stub is invalid', 'Review status: PENDING'],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': ['PROD-L8.28 Generated IU Instantiation Duty', 'not a short status stub', 'do not rely on later close/archive cleanup'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['PROD-L8.28 Execution-Time Full-IU Guard', 'reject thin generated IU stubs', 'Test / Fixture / Validator Change Rationale'],
    'extensions/implementation-agent/capabilities/implementation-unit-review/entrypoints/default.md': ['PROD-L8.28 Active Close Unit Review Gate', 'Review status: PENDING', 'Do not repair sealed contract authority during review'],
    'extensions/implementation-agent/capabilities/session-implementation-review/entrypoints/default.md': ['PROD-L8.28 Active Close Concordance Review', 'must not claim implementation complete', 'Aggregate review'],
    'extensions/implementation-agent/capabilities/retry-escalation/entrypoints/default.md': ['PROD-L8.28 Retry Boundary for Thin or Incomplete IUs', 'not a normal retry target after implementation', 'archive immutability'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.28 Generated IU Instantiation and Active Close Concordance', 'Historical archives must not be expanded'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.28 Generated IU Instantiation and Active Close Concordance', 'Active close must fail closed', 'Historical archives must not be expanded'],
    'core/protocol/SESSION_ARTIFACTS.md': ['PROD-L8.28 Generated IU Instantiation and Active Close Concordance', 'close-eligible', 'Historical archives must not be expanded'],
    'core/commands/close.md': ['PROD-L8.28 Generated IU Active Close Gate', 'Do not archive first and then expand historical IU files'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.28 Generated IU Instantiation / Active Close Concordance Control', 'No applicable IU remains `Execution status: NOT_STARTED`'],
}.items():
    body = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.28 generated IU/active close surface {rel} missing phrase: {phrase}')

_L8_28_CONTRACT_MARKERS = [
    'Unit Identity / Contract Metadata',
    'Unit Scope / Authority',
    'Objective',
    'In Scope',
    'Out of Scope',
    'Implementation Requirements',
    'Verification Commands / Checks',
    'Evidence Requirements',
    'Runtime Integration Posture',
    'Binary Acceptance Criteria',
    'Pre-Execution Checks',
    'PROD-L8.21 Minimum IU Contract',
]
_L8_28_RECORD_MARKERS = [
    'Execution Record',
    'Actions Performed',
    'Files / Artifacts Changed',
    'Validation / Checks Performed',
    'Claim Evidence Produced',
    'Execution Result',
    'Unit Review',
    'Request-to-Result Review',
    'Validation Review',
    'Claim Reconciliation',
    'Unit Result',
]

def _session_claims_implementation_complete(session_dir, execution_body):
    if not _is_archived_session_dir(session_dir):
        return _active_lifecycle_claim(session_dir, execution_body)
    combined = execution_body
    for name in ['SESSION_SCOPE.md', 'EVIDENCE.md']:
        p = session_dir / name
        if p.exists():
            combined += '\n' + p.read_text(errors='ignore')[:120000]
    return bool(re.search(r'(implementation\s+(?:complete|completed)|phase\s+(?:accepted|closed)|delivery\s+(?:accepted|closed)|CLOSED_PARTIAL|CLOSED_ACCEPTED|PASS_WITH_LIMITATIONS|Unit Result\s*:\s*PASS)', combined, re.I))

for session_dir in _generated_session_dirs():
    iu_paths = _iu_files(session_dir)
    if not iu_paths:
        continue
    execution_path = session_dir / 'SESSION_LEDGER.md'
    execution_body = execution_path.read_text(errors='ignore') if execution_path.exists() else ''
    claims_complete = _session_claims_implementation_complete(session_dir, execution_body)
    for iu_path in iu_paths:
        txt = iu_path.read_text(errors='ignore')
        low = txt.lower()
        lines = _nonblank_lines(txt)
        if len(lines) < 55:
            fail(f'PROD-L8.28 generated IU full instantiation missing: {iu_path.relative_to(root)} has only {len(lines)} nonblank lines')
        permission_count = len(re.findall(r'LLM Write Permission\s*:', txt, re.I))
        if permission_count < 7:
            fail(f'PROD-L8.28 generated IU missing section write-permission prominence in {iu_path.relative_to(root)}: found {permission_count}')
        missing_contract = [m for m in _L8_28_CONTRACT_MARKERS if m.lower() not in low]
        if missing_contract:
            fail(f'PROD-L8.28 generated IU missing full sealed-contract markers in {iu_path.relative_to(root)}: {missing_contract}')
        if claims_complete or re.search(r'Execution status\s*:\s*(COMPLETED|BLOCKED|FAILED|ROUTE_BACK_REQUIRED)', txt, re.I):
            missing_records = [m for m in _L8_28_RECORD_MARKERS if m.lower() not in low]
            if missing_records:
                fail(f'PROD-L8.28 generated IU missing append-only execution/review markers in {iu_path.relative_to(root)}: {missing_records}')
        if claims_complete:
            if re.search(r'Execution status\s*:\s*NOT_STARTED', txt, re.I):
                fail(f'PROD-L8.28 IU status contradicts implementation-complete close claim in {iu_path.relative_to(root)}: Execution status NOT_STARTED')
            if re.search(r'Review status\s*:\s*PENDING', txt, re.I):
                fail(f'PROD-L8.28 IU status contradicts implementation-complete close claim in {iu_path.relative_to(root)}: Review status PENDING')
            if not re.search(r'Unit Result\s*:\s*(PASS|PASS_WITH_LIMITATIONS|FAIL|BLOCKED|ROUTE_BACK_REQUIRED)', txt, re.I):
                fail(f'PROD-L8.28 IU lacks evidence-backed Unit Result before implementation-complete close claim: {iu_path.relative_to(root)}')

# Delivery active close concordance: closed/partial delivery files must not preserve current planned/not-instantiated phase rows.
delivery_root = root / 'system/delivery'
if delivery_root.exists():
    for scope_path in delivery_root.glob('*/DELIVERY_SCOPE.md'):
        txt = scope_path.read_text(errors='ignore')
        if re.search(r'Delivery status\s*:\s*(CLOSED|CLOSED_PARTIAL|CLOSED_ACCEPTED|ACCEPTED)', txt, re.I):
            if re.search(r'\bplanned\s*\|\s*not instantiated\b|\bPENDING\b|\bNOT_ASSESSED\b', txt, re.I) and not re.search(r'historical|superseded|prior baseline|not current close posture', txt, re.I):
                fail(f'PROD-L8.28 closed delivery scope preserves current stale planned/pending/not-assessed rows: {scope_path.relative_to(root)}')
    plan = delivery_root / 'DELIVERY_PLAN.md'
    if plan.exists():
        plan_txt = plan.read_text(errors='ignore')
        # Compare the status of the same delivery, never a completed predecessor
        # with a different active successor. The existing close reader owns claims.
        for identity, path, status in _delivery_index_rows(plan_txt):
            scope = delivery_root / identity / 'DELIVERY_SCOPE.md'
            if path == f'_hirmos/system/delivery/{identity}/DELIVERY_SCOPE.md' and scope.is_file() and status.upper() == 'ACTIVE' and _delivery_completion_signals(scope.read_text(errors='ignore'), plan_txt, identity)[0]:
                fail('PROD-L8.28 DELIVERY_PLAN.md contradicts closed delivery scope with stale active/current-phase posture')

print('PASS: HIRMOS PROD-L8.28 generated IU instantiation and active close concordance static/runtime check')


# PROD-L8.30A full bootstrap answer reinstatement and IU action-gate correction
l830a_required = {
    'core/bootstrap.md': [
        'Do not answer from memory. Do not recover the answers from prior sessions.',
        'Answer the complete bootstrap quiz again in every session from durable sources.',
        'Archived sessions may be read only as durable source artifacts',
        'archived bootstrap answers do not satisfy the quiz by reference',
        'ANSWERED_FROM_CURRENT_ARTIFACTS',
        'ANSWERED_FROM_ARCHIVED_PROJECT_HISTORY',
        'ANSWERED_FROM_CORE_PROTOCOLS',
    ],
    'core/templates/session/bootstrap/BOOTSTRAP_REPORT.md': [
        'Bootstrap Discipline Answer Sources',
        'Every session must answer the complete bootstrap quiz again',
        'Do not answer from memory',
        'Do not recover the answers from prior sessions',
        'Do not satisfy bootstrap by citing a prior bootstrap report',
        'Answer basis:',
    ],
    'core/protocol/SESSION_ARTIFACTS.md': [
        'complete compact discipline answer set',
        'prior bootstrap answers are not substitutes',
    ],
    'core/commands/start.md': [
        'complete discipline answers',
        'durable answer source/answer basis missing',
    ],
    'core/protocol/COMMANDS.md': [
        'durable source and allowed answer basis',
        'compressed chat summaries',
    ],
    'core/templates/session/SESSION_LEDGER.md': [
        'PROD-L8.30A Bootstrap / IU Action-Gate Control',
        'Active generated-artifact validation result',
        'false clean-seal claim',
    ],
    'core/templates/session/implementation-units/IU.md': [
        'PROD-L8.30A IU Action-Gate Correction',
        'Contract sealed before material edits',
        'false clean-seal claim',
    ],
}
for rel, phrases in l830a_required.items():
    body = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase not in body:
            fail(f'PROD-L8.30A {rel} missing bootstrap/IU action-gate phrase: {phrase}')

for rel in ['core/bootstrap.md', 'core/protocol/SESSION_ARTIFACTS.md', 'core/commands/start.md', 'core/protocol/COMMANDS.md']:
    body = (root / rel).read_text(errors='ignore')
    if ('REVALIDATED_FROM_' + 'ARCHIVED_BOOTSTRAP') in body or ('REANSWERED_FROM_CORE_' + 'BECAUSE_PRIOR_BOOTSTRAP_NOT_FOUND') in body or ('NEWLY_' + 'ANSWERED_FROM_CORE') in body:
        fail(f'PROD-L8.30A {rel} still exposes retired bootstrap recovery-chain labels')

for session_dir in _generated_session_dirs():
    bp = session_dir / 'bootstrap' / 'BOOTSTRAP_REPORT.md'
    if bp.exists():
        for problem in _bootstrap_answer_problems(bp.read_text(errors='ignore')):
            fail(f'PROD-L8.30A bootstrap report {problem} in {bp.relative_to(root)}')

for session_dir in _generated_session_dirs():
    iu_paths = _iu_files(session_dir)
    if not iu_paths:
        continue
    execution_path = session_dir / 'SESSION_LEDGER.md'
    execution_body = execution_path.read_text(errors='ignore') if execution_path.exists() else ''
    claims_complete = _session_claims_implementation_complete(session_dir, execution_body)
    ledger_admits_code_first = bool(re.search(r'code\s+(?:preceded|before)\s+IU|IU\s+(?:seal|contract|authority).*after\s+(?:code|material edits)|recorded deviation.*code preceded IU|Retrospective checkpoint or IU expansion:\s*YES|IU files created before material edits:\s*NO|Contract-before-code.*deviation', execution_body, re.I | re.S))
    if ledger_admits_code_first and claims_complete and not re.search(r'GOVERNANCE_DEVIATION|CLOSED_PARTIAL|ROUTE_BACK_REQUIRED|BLOCKED|FAIL', execution_body, re.I):
        fail(f'PROD-L8.30A code-before-IU deviation cannot support clean implementation_complete in {session_dir.relative_to(root)}')
    for iu_path in iu_paths:
        iu_txt = iu_path.read_text(errors='ignore')
        if ledger_admits_code_first and re.search(r'Contract sealed before material edits:\s*YES', iu_txt, re.I):
            fail(f'PROD-L8.30A IU falsely claims clean pre-edit seal while session ledger admits code-before-IU deviation: {iu_path.relative_to(root)}')
        # The metadata field records a later route-back. Inspect its value for a timing conflict.
        timing_text = re.sub(r'(?im)^ {0,3}(?:[-*+]\s+)?Contract reopened after material edits[ \t]*:', '', _md_content(iu_txt))
        if re.search(r'Contract sealed before material edits:\s*YES', iu_txt, re.I) and re.search(r'(retrospective|backfill|after material edits|code preceded|governance deviation)', timing_text, re.I):
            fail(f'PROD-L8.30A IU contains internal contradiction around pre-edit seal timing: {iu_path.relative_to(root)}')

print('PASS: HIRMOS PROD-L8.30A full bootstrap answer reinstatement and IU action-gate correction static/runtime check')

# PROD-L8.29F run preflight and follow-up command clarity checks
l829f_required = {
    'core/protocol/COMMANDS.md': ['General run preflight', 'PRECHECK_PASS', 'PRECHECK_WARNING', 'PRECHECK_BLOCKER', 'not create special run-category'],
    'core/commands/start.md': ['General run preflight', 'Follow-up work after no active session exists', 'hirmos start "Run local E2E smokes for <delivery-id> and update evidence posture"'],
    'core/commands/status.md': ['Post-close follow-up command clarity', 'There is no active session, so `hirmos continue` is not applicable'],
    'core/commands/close.md': ['Post-close follow-up guidance', 'There is no active session, so `hirmos continue` is not applicable'],
    'core/templates/session/bootstrap/BOOTSTRAP_REPORT.md': ['General Run Preflight', 'PRECHECK_PASS | PRECHECK_WARNING | PRECHECK_BLOCKER'],
    'core/templates/session/SESSION_LEDGER.md': ['General Run Preflight Control', 'PRECHECK_PASS', 'PRECHECK_WARNING', 'PRECHECK_BLOCKER'],
}
for rel, phrases in l829f_required.items():
    text = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase not in text:
            fail(f'PROD-L8.29F {rel} missing run-preflight/follow-up phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.29F run preflight and follow-up command clarity static check')


# PROD-L8.29G delivery shape honesty and cost-aware routing checks
l829g_required = {
    'core/protocol/DELIVERY_GOVERNANCE.md': [
        'Delivery shape honesty and cost-aware routing',
        'real software work',
        'Technically possible simpler shape:',
        'User interaction / token-cost impact:',
        'Token and interaction cost are secondary to honest delivery shape',
    ],
    'core/commands/start.md': [
        'Technically possible simpler shape:',
        'Why selected shape is necessary for this real software work:',
        'User interaction / token-cost impact:',
    ],
    'core/templates/session/SESSION_SCOPE.md': [
        'Technically possible simpler shape:',
        'User interaction / token-cost impact:',
        'Delivery shape must be justified by the real software work',
    ],
    'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md': [
        'Current-state evidence that durable delivery governance is needed for the real software work:',
        'Why added delivery governance is worth the user interaction / token-cost overhead:',
    ],
    'core/templates/checkpoints/SESSION_BASELINE_CHECKPOINT_OUTPUT.md': [
        'Why this shape/focus was chosen for the real software work:',
        'User interaction / token-cost impact:',
    ],
}
for rel, phrases in l829g_required.items():
    text = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase not in text:
            fail(f'PROD-L8.29G {rel} missing delivery-shape honesty phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.29G delivery shape honesty and cost-aware routing static check')

# PROD-L8.30C phase-count honesty and governed pause response clarity checks
l830c_required = {
    'core/protocol/DELIVERY_GOVERNANCE.md': [
        'Phase-count honesty and merge pressure',
        'fewest phases that preserve honest execution',
        'Every phase after phase 2 must pass explicit merge pressure',
        'Phase count considered:',
        'Why this count is the smallest honest count:',
    ],
    'core/commands/start.md': [
        'If multi-session is selected, smallest honest phase count:',
        'Phase-count options considered:',
        'Phase merge pressure applied:',
        'Risk if compressed into fewer phases:',
    ],
    'core/templates/system/delivery/DELIVERY_PLAN.md': [
        'If multi-session, selected phase count:',
        'Phase-count options considered:',
        'Why selected phase count is the smallest honest count:',
        'Risk if compressed into fewer phases:',
    ],
    'core/templates/session/SESSION_SCOPE.md': [
        'If multi-session is selected, smallest honest phase count:',
        'Phase merge pressure result:',
        'the parent delivery must justify the selected phase count as the smallest honest count',
    ],
    'core/templates/checkpoints/DELIVERY_BASELINE_CHECKPOINT_OUTPUT.md': [
        'Phase-count honesty',
        'Why this count is the smallest honest count:',
        'If any proposed phase after phase 2 can be merged',
        'Do not run `hirmos continue`. Reply exactly: Stop / do not continue',
    ],
    'core/templates/checkpoints/SESSION_BASELINE_CHECKPOINT_OUTPUT.md': [
        'Phase merge pressure check for this phase:',
        'Why this phase remains separate instead of merged:',
        'Do not run `hirmos continue`. Reply exactly: Stop / do not continue',
    ],
    'extensions/design-agent/entrypoints/default.md': [
        'selected phase count is the smallest honest count',
        'why any phase after phase 2 cannot be merged',
    ],
}
for rel, phrases in l830c_required.items():
    text = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase not in text:
            fail(f'PROD-L8.30C {rel} missing phase-count/pause-clarity phrase: {phrase}')
print('PASS: HIRMOS PROD-L8.30C phase-count honesty and governed pause response clarity static check')


# PROD-L8.31 generated-run mechanical gate enforcement
l831_required = {
    'core/protocol/VALIDATION_AND_EVIDENCE.md': [
        'PROD-L8.31 Generated-Run Mechanical Gate Enforcement',
        'full bootstrap answers are missing or summary-only',
        'planned IU files must exist once IU planning is complete',
        'aggregate generated-run failures',
    ],
    'core/commands/start.md': ['PROD-L8.31 Generated-Run Start Gate', 'complete bootstrap quiz', 'expected full `IU-xx.md` files exist'],
    'core/commands/continue.md': ['PROD-L8.31 Generated-Run Mechanical Continuation Gate', 'planned IU count and actual full `IU-xx.md` files match', 'narrative compliance statement'],
    'core/commands/close.md': ['PROD-L8.31 Generated-Run Close Gate', 'explicit approval/deferral source', 'Delivery/current-state pointer reconciliation'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.31 Mechanical Close Acceptance Gate', 'planned IU count matches full IU artifacts', 'current-state and delivery pointers are refreshed'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.31 Generated-Run Mechanical Gate Record', 'Planned IU count matches actual full IU files', 'Mechanical gate decision: PASS / FAIL / BLOCKED'],
    'core/templates/session/SESSION_SCOPE.md': ['PROD-L8.31 Planned IU Count Gate', 'Planned IU count:', 'Implementation may begin before full IU artifacts exist: NO'],
    'core/templates/session/implementation-units/IU.md': ['PROD-L8.31 Mechanical IU Completeness Gate', 'Full IU contract sections populated before material edits', 'Unit Result present before implementation-complete claim'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['PROD-L8.31 Generated-Run Pointer Concordance Gate', 'Generated-run mechanical gate result reflected'],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': ['PROD-L8.31 Planned-IU Materialization Gate', 'planned IU count', 'actual full IU files'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['PROD-L8.31 Mechanical Execution Block', 'planned IU count does not match actual full IU files'],
    'docs/2-methodology/implementation-evidence-and-claim-reconciliation.md': ['## Generated-Run Mechanical Gates', 'report all generated-run gate failures'],
}
for rel, phrases in l831_required.items():
    body = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase not in body:
            fail(f'PROD-L8.31 {rel} missing generated-run mechanical gate phrase: {phrase}')

_L831_IU_PLAN_PATTERNS = [
    r'Implementation units required:\s*YES',
    r'IU mode / IU planned:\s*YES',
    r'implementation units?\s+(?:are\s+)?(?:required|planned)',
    r'planned\s+\d+\s+IUs?',
]
_L831_LIFECYCLE_CLAIM = r'(implementation[_ -]complete|implementation complete|ready to close|phase acceptance|phase accepted|delivery acceptance|delivery accepted|CLOSED_ACCEPTED|CLOSED_PARTIAL|close claim|clean close)'

def _l831_claims_lifecycle(session_dir, execution_body):
    if not _is_archived_session_dir(session_dir):
        return _active_lifecycle_claim(session_dir, execution_body)
    combined = execution_body
    for name in ['SESSION_SCOPE.md', 'EVIDENCE.md']:
        p = session_dir / name
        if p.exists():
            combined += '\n' + p.read_text(errors='ignore')[:120000]
    return _l832k_completion_stage_claimed(session_dir) or bool(re.search(_L831_LIFECYCLE_CLAIM, combined, re.I))

def _completion_result_problem(session_dir, ledger):
    """Read the latest owning record, not PASS text elsewhere in the ledger.

    A candidate may await its own result but cannot reuse a prior boundary.
    Close uses a fresh record even if it occurs in the same continuation pass.
    """
    records = _md_section_records(ledger, 'Generated-Run Mechanical Gate Record')
    if not records:
        return 'lifecycle claim without mechanical gate record'
    _, suffix, body = records[-1]
    name = 'PRE_CLOSE_SESSION_STATE.json' if _is_archived_session_dir(session_dir) and (session_dir / 'PRE_CLOSE_SESSION_STATE.json').is_file() else 'SESSION_STATE.json'
    number = _session_state_value(session_dir, 'continuation_pass', name)
    stage = _session_state_value(session_dir, 'lifecycle_stage', name)
    scope = _read_optional_text(session_dir / 'SESSION_SCOPE.md')
    boundary = 'pre-close' if _is_archived_session_dir(session_dir) or stage == 'close_ready' or _recorded_final_close(scope, ledger) else 'implementation completion'
    match = re.fullmatch(r'\s*[—–-]\s*Pass (\d+) \((implementation completion|pre-close)\)\s*', suffix, re.I)
    if type(number) is not int or not match or int(match[1]) != number or match[2].lower() != boundary:
        return f'current mechanical gate record must identify Pass {number} ({boundary})'
    tables = _md_tables(re.split(r'(?m)^#{1,6}[ \t]+', body, maxsplit=1)[0])
    if len(tables) != 1 or sorted(tables[0][0]) != ['gate', 'value']:
        return 'current mechanical gate record requires one Gate / Value table'
    header, table = tables[0]
    rows = {}
    for cells in table:
        key = _named_cell(header, cells, 'gate')
        if key in ('Active generated-artifact validation result', 'Mechanical gate decision: PASS / FAIL / BLOCKED'):
            rows.setdefault(key, []).append(_named_cell(header, cells, 'value') if len(cells) == len(header) else None)
    candidate = _checking_completion_candidate(session_dir)
    for label, allowed in (
        ('Active generated-artifact validation result', ('PASS', 'FAIL', 'BLOCKED', 'NOT_RUN', 'PENDING')),
        ('Mechanical gate decision: PASS / FAIL / BLOCKED', ('PASS', 'FAIL', 'BLOCKED', 'NOT_RUN', 'PENDING')),
    ):
        values = rows.get(label, [])
        if len(values) != 1 or values[0] is None:
            return f'current mechanical gate record requires exactly one readable {label} row'
        value = values[0]
        if candidate and value == 'PENDING':
            continue
        status, problem = _leading_status(value, allowed, approving='PASS')
        if problem or status != 'PASS' or value != 'PASS':
            return f'current mechanical gate record {label} is not PASS: {problem or value!r}'
    return None


def _l831_planned_iu_count(text):
    patterns = [
        r'Planned IU count:\s*(\d+)',
        r'planned\s+(\d+)\s+IUs?',
        r'IU-0?1\b.*IU-0?(\d+)\b',
    ]
    counts = []
    for pat in patterns:
        for m in re.finditer(pat, text, re.I | re.S):
            try:
                counts.append(int(m.group(1)))
            except Exception:
                pass
    return max(counts) if counts else None

def _l831_iu_required(text):
    return any(re.search(p, text, re.I) for p in _L831_IU_PLAN_PATTERNS)

def _l831_neutral_entry_iu_marker(session_dir, scope, ledger, planned_count, actual_iu_paths, claims_lifecycle):
    """A blocked, unadopted phase can record future IU applicability only.

    The exact deferred marker is not an operative IU plan. Require the
    independent machine, scope and nonauthorizing gate facts before ignoring
    this one marker; concrete planning and materialization remain prohibited.
    """
    if (_is_archived_session_dir(session_dir) or planned_count is not None or actual_iu_paths or claims_lifecycle
            or _session_state_value(session_dir, 'status') != 'blocked'
            or _session_state_value(session_dir, 'lifecycle_stage') != 'blocked'
            or _session_state_value(session_dir, 'session_focus') != 'phase_session_baseline'
            or _session_state_value(session_dir, 'active_phase') is not None
            or _session_state_value(session_dir, 'recommended_next_command') != 'hirmos continue'
            or _baseline_scope_values(scope) != (['BLOCKED'], ['NO'])):
        return False
    marker = 'TO_BE_DETERMINED_AFTER_SCOPE_ACCEPTANCE'
    sections = _md_sections(scope, 'Implementation Boundary and IU Planning Pointers')
    if (len(sections) != 1 or _md_fields(sections[0], 'Implementation units required') != [marker]
            or _md_fields(_md_content(scope + '\n' + ledger), 'Implementation units required') != [marker]):
        return False
    without = re.sub(r'(?m)^[-*+] Implementation units required: ' + marker + r'[ \t]*$', '', _md_content(scope + '\n' + ledger))
    if (_l831_iu_required(without) or re.search(r'(?i)\bPlanned IU ID\b|\bIU-\d+\b', sections[0])
            or _material_start_evidence(ledger) or _l832z_has_material_edit_signal(without)):
        return False
    adoption = _md_sections(scope, 'Active Durable Phase Adoption')
    entry = _md_sections(scope, 'Phase Entry Gate Evidence')
    if (len(adoption) != 1 or _md_fields(adoption[0], 'Adoption status') != ['BLOCKED']
            or len(entry) != 1 or _md_fields(entry[0], 'Phase Entry Gate status') != ['BLOCKED']):
        return False
    rows, defects = _continuation_register(ledger)
    if (_pass_register_problem(rows, defects, _session_state_value(session_dir, 'continuation_pass'))
            or any(set(row['types']) & {'INITIAL_IMPLEMENTATION', 'IU_EXECUTION_AUTHORIZATION', 'CORRECTIVE_PASS', 'CLOSE_PREPARATION'} for row in rows)):
        return False
    for name in ('BASELINE_ACCEPTED_OR_AMENDED', _PRE_EDIT_GATE):
        records, problem = _start_gate_structure(ledger, name)
        if problem or len(records) != 1 or _named_cell(*records[0], 'status') != 'BLOCKED':
            return False
    gate_sections = _md_sections(ledger, 'IU Planning / IU Execution Boundary Record')
    if len(gate_sections) != 1:
        return False
    tables = list(_owner_tables(ledger, 'IU Planning / IU Execution Boundary Record'))
    if len(tables) != 1:
        return False
    h, entries = tables[0]
    gate_rows = [(_named_cell(h, cells, 'gate'), _named_cell(h, cells, 'status')) for cells in entries]
    direct = re.split(r'(?m)^#{1,6}[ \t]+', gate_sections[0], maxsplit=1)[0]
    if (len(gate_rows) != 3 or set(gate_rows) != {('IU_PLANNING_REQUIRED', 'PENDING'), ('IU_PLANNING_COMPLETE', 'PENDING'), ('IU_EXECUTION_AUTHORIZED', 'BLOCKED')}
            or sum(_md_row_cells(line) is not None for line in direct.splitlines()) != len(entries) + 2
            or any(len(cells) != len(h) for cells in entries)):
        return False
    gate = _iu_execution_gate(session_dir, ledger)
    return gate['status'] == 'BLOCKED' and not (gate['claims_approval'] or gate['claims_plan_complete'] or gate['structure_problems'] or gate['evidence_problems'])

def _l831_full_iu(path):
    txt = path.read_text(errors='ignore')
    low = txt.lower()
    if len(_nonblank_lines(txt)) < 55:
        return False
    required = [
        'unit identity / contract metadata', 'unit scope / authority', 'implementation requirements',
        'binary acceptance criteria', 'pre-execution checks', 'execution record', 'unit review', 'unit result'
    ]
    if any(r not in low for r in required):
        return False
    if len(re.findall(r'LLM Write Permission\s*:', txt, re.I)) < 7:
        return False
    return True

for session_dir in _generated_session_dirs():
    scope_path = session_dir / 'SESSION_SCOPE.md'
    execution_path = session_dir / 'SESSION_LEDGER.md'
    scope_body = scope_path.read_text(errors='ignore') if scope_path.exists() else ''
    execution_body = execution_path.read_text(errors='ignore') if execution_path.exists() else ''
    combined = scope_body + '\n' + execution_body
    claims_lifecycle = _l831_claims_lifecycle(session_dir, execution_body)

    # Full bootstrap is a start gate, not only an end gate.
    bp = session_dir / 'bootstrap' / 'BOOTSTRAP_REPORT.md'
    if (execution_path.exists() or scope_path.exists()) and bp.exists():
        if _bootstrap_answer_problems(bp.read_text(errors='ignore')):
            fail(f'PROD-L8.31 generated session did not mechanically start: incomplete or invalid bootstrap answers in {bp.relative_to(root)}')
    elif execution_path.exists() and not bp.exists():
        fail(f'PROD-L8.31 generated session has execution ledger but no bootstrap report: {session_dir.relative_to(root)}')

    iu_required = _l831_iu_required(combined)
    planned_count = _l831_planned_iu_count(combined)
    actual_iu_paths = _iu_files(session_dir)
    full_iu_paths = [p for p in actual_iu_paths if _l831_full_iu(p)]
    light_no_iu = bool(re.search(r'LIGHTWEIGHT_NO_IU', combined, re.I))
    active_pass = _session_state_value(session_dir, 'continuation_pass')
    before_planning = False
    neutral_entry = iu_required and _l831_neutral_entry_iu_marker(session_dir, scope_body, execution_body, planned_count, actual_iu_paths, claims_lifecycle)
    pre_adoption = (not _is_archived_session_dir(session_dir)
                    and _session_state_value(session_dir, 'status') == 'blocked'
                    and _session_state_value(session_dir, 'lifecycle_stage') == 'blocked'
                    and _session_state_value(session_dir, 'session_focus') == 'phase_session_baseline'
                    and _session_state_value(session_dir, 'active_phase') is None)
    explicit_plan = bool(re.search(r'(?im)^\s*[-*+]?[ \t]*(?:Implementation units required|IU mode / IU planned):[ \t]*YES\b', _md_content(combined)))
    if pre_adoption and (actual_iu_paths or (iu_required and (planned_count is not None or explicit_plan))):
        fail(f'PROD-L8.31 operative IU planning or materialization before phase adoption in {session_dir.relative_to(root)}')
    if neutral_entry:
        iu_required = False
    if iu_required and not light_no_iu:
        statuses, approvals = _baseline_scope_values(scope_body)
        rows, register_problems = _continuation_register(execution_body)
        # A delivery decision or a blocked pass can precede the first session
        # baseline. Only the current owned session authority determines when
        # full IU contracts become required. The register still must reconcile.
        baseline_rows, baseline_problem = _start_gate_structure(execution_body, 'BASELINE_ACCEPTED_OR_AMENDED')
        pending_baseline = (not baseline_problem and len(baseline_rows) == 1
                            and _leading_status(_named_cell(*baseline_rows[0], 'status') or '', ('PASS', 'PENDING', 'BLOCKED', 'NOT_APPLICABLE', 'FAIL', 'FAILED')) == ('PENDING', None))
        edit_rows, edit_problem = _start_gate_structure(execution_body, _PRE_EDIT_GATE, required=False)
        pending_edit = (not edit_problem and (not edit_rows or (len(edit_rows) == 1
                        and _leading_status(_named_cell(*edit_rows[0], 'status') or '', ('PASS', 'PENDING', 'BLOCKED', 'NOT_APPLICABLE', 'FAIL', 'FAILED')) in (('PENDING', None), ('BLOCKED', None), ('NOT_APPLICABLE', None)))))
        gate = _iu_execution_gate(session_dir, execution_body)
        iu_gate_sections = _md_sections(execution_body, 'IU Planning / IU Execution Boundary Record')
        # The IU gate table may be absent before planning. If present, require
        # one unambiguous nonauthorizing plan and execution record.
        pending_iu = (not iu_gate_sections or (len(iu_gate_sections) == 1
                      and gate['status'] == 'PENDING' and not gate['structure_problems']
                      and not gate['evidence_problems']))
        before_planning = (
            not _is_archived_session_dir(session_dir)
            and _session_state_value(session_dir, 'status') == 'active'
            and _session_state_value(session_dir, 'session_focus') in ('session_baseline', 'phase_session_baseline')
            and _session_state_value(session_dir, 'lifecycle_stage') == 'implementation_readiness'
            and _session_state_value(session_dir, 'recommended_next_command') == 'hirmos continue'
            and not _pass_register_problem(rows, register_problems, active_pass)
            and not any(set(row['types']) & {'INITIAL_IMPLEMENTATION', 'IU_EXECUTION_AUTHORIZATION', 'CORRECTIVE_PASS', 'CLOSE_PREPARATION'} for row in rows)
            and len(statuses) == 1 and _md_plain(statuses[0]) == 'UNDER_BASELINE_REVIEW'
            and len(approvals) == 1 and _md_plain(approvals[0]) == 'PENDING'
            and pending_baseline and pending_edit and pending_iu
            and not gate['claims_approval'] and not gate['claims_plan_complete']
            and not actual_iu_paths and not claims_lifecycle
            and not _material_start_evidence(execution_body)
            and not _l832z_has_material_edit_signal(_md_content(combined))
        )
    if iu_required and not light_no_iu:
        if planned_count is None:
            fail(f'PROD-L8.31 IU mode/planning without concrete planned IU count in {session_dir.relative_to(root)}')
        elif not before_planning and len(full_iu_paths) != planned_count:
            fail(f'PROD-L8.31 planned IU count mismatch in {session_dir.relative_to(root)}: planned {planned_count}, full IU files {len(full_iu_paths)}, total IU files {len(actual_iu_paths)}')
        if not before_planning and planned_count and not actual_iu_paths:
            fail(f'PROD-L8.31 planned IUs but no IU files exist in {session_dir.relative_to(root)}')
    if actual_iu_paths and len(full_iu_paths) != len(actual_iu_paths):
        thin = [str(p.relative_to(root)) for p in actual_iu_paths if p not in full_iu_paths]
        fail(f'PROD-L8.31 thin or placeholder IU files detected: {thin}')

    if claims_lifecycle:
        problem = _completion_result_problem(session_dir, execution_body)
        if problem:
            _report_session_finding(session_dir, f'PROD-L8.31 {problem} in {session_dir.relative_to(root)}', source=execution_path)

# Carry-forward approval-source gate: the actual active register, not the
# instructional examples formerly copied into the mutable record. This is a
# record-consistency check, not authentication of an approval's human origin.
def _accepted_carry_forward_approval_problems(body):
    problems = []

    def missing_source(value):
        return (_is_placeholder(value, or_negative=True)
                or re.match(r'(?i)^(?:TBD|TODO|UNKNOWN|PENDING)(?:\b|$)', _md_plain(value)) is not None
                or _md_plain(value).lower() in {'direct user response approving deferral',
                    'accepted partial-close decision', 'accepted baseline clause',
                    'approval / deferral source', 'explicit approval/deferral source'})

    def register(title):
        sections = _md_sections(body, title)
        if len(sections) != 1:
            return []
        own = re.split(r'(?m)^#{1,6}[ \t]+', sections[0], maxsplit=1)[0]
        own = re.sub(r'(?m)^(\|[^\n]*\|)[ \t]*\n(?:[ \t]*\n)+(?=\|)', r'\1\n', own)
        tables = _md_tables(own)
        # Do not silently drop disconnected data rows outside a readable table.
        if len(tables) != 1 or sum(_md_row_cells(line) is not None for line in own.splitlines()) != len(tables[0][1]) + 2:
            return []
        return tables
    active = register('Active Carry-Forward Register')
    resolved = register('Resolved Carry-Forward Register')
    if len(active) != 1 or len(resolved) != 1:
        problems.append('expected one active and one resolved carry-forward register table')
    else:
        header, rows = active[0]
        if header.count('cf id') != 1 or header.count('approval / deferral source') != 1:
            problems.append('active register lacks unique CF ID / Approval / deferral source columns')
        else:
            for row in rows:
                item = _named_cell(header, row, 'cf id')
                source = _named_cell(header, row, 'approval / deferral source')
                if re.fullmatch(r'(?i)none(?:[ \t]*(?:[—–(]|-[ \t]).*)?', item) and all(_is_placeholder(cell, or_negative=True) for index, cell in enumerate(row) if index != header.index('cf id')):
                    continue
                if len(row) != len(header) or _is_placeholder(item, or_negative=True) or missing_source(source):
                    problems.append(f'active row {item!r}: APPROVED_CARRY_FORWARD without explicit approval/deferral source')
    # Preserve the existing explicit disposition-field check, including legacy
    # bullet records. Rule prose and fenced examples never supply approval.
    content = _md_content(body)
    records = list(re.finditer(r'(?im)^ {0,3}(?:[-*+]\s+)?Disposition\s*:\s*`?APPROVED_CARRY_FORWARD`?\s*$', content))
    for i, match in enumerate(records):
        following = content[match.end():records[i+1].start() if i+1 < len(records) else len(content)]
        following = re.split(r'(?m)^#{1,6}\s+', following, maxsplit=1)[0]
        sources = re.findall(r'(?im)^ {0,3}(?:[-*+]\s+)?Approval\s*/?\s*deferral source\s*:\s*(.*)$', following)
        if len(sources) != 1 or missing_source(sources[0]):
            problems.append('APPROVED_CARRY_FORWARD without explicit approval/deferral source')
    return problems


accepted_cf = root / 'system/accepted-state/CARRY_FORWARD.md'
for problem in _accepted_carry_forward_approval_problems(accepted_cf.read_text(errors='ignore')):
    fail(f'PROD-L8.31 {problem} in {accepted_cf.relative_to(root)}')

# Keep the existing delivery-specific legacy checks unchanged in I1b.
# Carry-forward approval-source gate.
for cf_path in (root / 'system/delivery').glob('*/CARRY_FORWARD.md'):
    if not cf_path.exists():
        continue
    body = cf_path.read_text(errors='ignore')
    if re.search(r'APPROVED_CARRY_FORWARD', body, re.I):
        invalid_approval_source = re.search(
            r'(?im)^\s*[-*]?\s*Approval\s*/?\s*deferral source\s*:\s*(?:$|TBD\b|TODO\b|UNKNOWN\b|NONE\b)',
            body,
        )
        approval_patterns = [
            r'(?im)^\s*[-*]?\s*Approval / deferral source\s*:\s*(?!\s*(?:$|TBD|TODO|UNKNOWN|NONE)\b).+',
            r'(?im)^\s*[-*]?\s*approval/deferral source\s*:\s*(?!\s*(?:$|TBD|TODO|UNKNOWN|NONE)\b).+',
            r'direct user response approving deferral',
            r'accepted partial-close decision',
            r'accepted baseline clause',
        ]
        if invalid_approval_source or not any(re.search(p, body, re.I | re.M) for p in approval_patterns):
            fail(f'PROD-L8.31 APPROVED_CARRY_FORWARD without explicit approval/deferral source in {cf_path.relative_to(root)}')

# Delivery/current-state pointer concordance as generated-run aggregate failure.
css = root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md'
css_body = css.read_text(errors='ignore') if css.exists() else ''
delivery_text = ''
for p in (root / 'system/delivery').rglob('*.md') if (root / 'system/delivery').exists() else []:
    delivery_text += '\n' + p.read_text(errors='ignore')[:120000]
if re.search(r'(CLOSED|CLOSED_PARTIAL|CLOSED_ACCEPTED|phase accepted|delivery accepted|Delivery result\s*:)', delivery_text, re.I):
    # The close gate itself is validated in the owning session ledger.
    # Its instruction heading is not evidence of pointer concordance.
    if re.search(r'Next recommended (delivery|phase)\s*:\s*(TBD|UNKNOWN|PENDING|NOT_ASSESSED|)$', css_body, re.I | re.M):
        fail('PROD-L8.31 current-system-state retains placeholder next delivery/phase pointer after generated delivery activity')

print('PASS: HIRMOS PROD-L8.31 generated-run mechanical gate enforcement static/runtime check')

# PROD-L8.31A focused generated-run gate fixture coverage
l831a_fixture_runner = root / 'tools/test_l831_generated_run_gates.py'
l831a_fixture_readme = root / 'tools/fixtures/README.md'
if not l831a_fixture_runner.exists():
    fail('PROD-L8.31A missing focused generated-run gate fixture runner: tools/test_l831_generated_run_gates.py')
else:
    runner_body = l831a_fixture_runner.read_text(errors='ignore')
    for phrase in ['Focused fixtures for PROD-L8.31 generated-run mechanical gates', 'expected at least 7 L8.31 focused cases']:
        if phrase not in runner_body:
            fail(f'PROD-L8.31A focused fixture runner missing phrase: {phrase}')
if '## Generated-Run Mechanical Gate Fixtures' not in l831a_fixture_readme.read_text(errors='ignore'):
    fail('PROD-L8.31A fixtures README missing generated-run mechanical gate fixture section')
print('PASS: HIRMOS PROD-L8.31A generated-run mechanical gate fixture coverage static check')

# PROD-L8.32K runtime boundary and validator invocation fixture hardening
l832k_required = {
    'core/commands/README.md': ['## Command-First Runtime Boundary', 'command file first', 'active gate validator result'],
    'core/commands/start.md': ['PROD-L8.32K start boundary clarity', 'next governed boundary', 'validation before any later transition claim'],
    'core/commands/continue.md': ['PROD-L8.32K Runtime Boundary and Validator Invocation Fixture Hardening', 'IU_EXECUTION_AUTHORIZED', 'Material Edit Start Record'],
    'core/commands/close.md': ['PROD-L8.32K close validator invocation', 'active gate validator result recorded before the claim'],
    'core/commands/status.md': ['PROD-L8.32K status boundary report', 'latest active gate validator result', 'IU execution is authorized'],
    'core/commands/continue.md': ['PROD-L8.32K Runtime Boundary and Validator Invocation Fixture Hardening', 'IU_EXECUTION_AUTHORIZED', 'implementation-complete claim'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.32K Runtime Boundary Validation Record', 'Command file used', 'Active gate validator result', 'Material project-file edits before authorization'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.32K Runtime Boundary Validation', 'lifecycle transition claim', 'retrospective IU files are not substitutes'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['PROD-L8.32K Runtime Boundary Execution Block', 'active gate validator result allows execution'],
    'tools/test_l832k_runtime_boundary_gates.py': ['Focused fixtures for PROD-L8.32K runtime boundary gates', 'expected at least 3 L8.32K focused cases'],
    'tools/fixtures/README.md': ['## Runtime Boundary Fixtures', 'IU planning and IU execution remain separate'],
}
for rel, phrases in l832k_required.items():
    p = root / rel
    if not p.exists():
        fail(f'PROD-L8.32K missing runtime-boundary surface: {rel}')
    body = p.read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.32K {rel} missing runtime-boundary phrase: {phrase}')

_RECORDED_PROJECT_EDIT = r'material project-file edits?\s*:\s*(?:YES|STARTED)|project-file diff\s*:\s*(?:YES|PRESENT)'
_L832K_MATERIAL_EDIT_FIELDS = _RECORDED_PROJECT_EDIT + r'|Files/areas about to be edited\s*:'

def _l832k_material_edit_started(ledger_text):
    """Material edits are recorded as started: a material-edit field, or a Material Edit
    Start Record with any content beyond its reserved not-started status."""
    return bool(re.search(_L832K_MATERIAL_EDIT_FIELDS, ledger_text, re.I) or _material_start_evidence(ledger_text))

def _l832k_iu_execution_recorded(session_dir):
    """An IU's own Execution Record says execution began. Only that section is read, so a
    fenced example or a field elsewhere in the IU file is not a start signal; every status
    entry in the record counts, so an earlier NOT_STARTED cannot hide a later entry."""
    for path in _iu_files(session_dir):
        for record in _md_sections(path.read_text(errors='ignore'), 'Execution Record'):
            values = _md_fields(record, 'Execution status')
            for _header, data in _md_tables(record):
                values.extend(cells[1] for cells in data if len(cells) >= 2 and _md_plain(cells[0]).lower() == 'execution status')
            if any(re.match(r'(?:IN_PROGRESS|COMPLETED?|FAILED)' + _MD_TOKEN_END, value.strip('`* ')) for value in values):
                return True
    return False


def _runtime_entry_validation_problem(session_dir, ledger):
    """Use actual execution-entry results, not a PASS mirror or a planning PASS.

    The named runtime table owns new execution-entry validation evidence. The
    old scalar form in a prospective/edit record remains readable for legacy
    active producers that have no applicable table. Keep the existing archive
    lexical compatibility check only for previously represented scalar evidence.
    Completion/pre-close results belong to their own mechanical records.
    """
    archived = _is_archived_session_dir(session_dir)
    legacy = re.search(r'Active gate validator result\s*:\s*PASS|Active generated-artifact validation result\s*:\s*PASS', ledger, re.I)
    # Preserve the old historical verdict; a new table-only archive can also
    # establish the fact with the same reader used at the active boundary.
    if archived and legacy:
        return None
    state_pass = _session_state_value(session_dir, 'continuation_pass')
    passes = _iu_pass_register_rows(ledger, session_dir)
    decisions = [row['number'] for row in passes if _IU_AUTHORIZATION_PASS_TYPE in row['types']]
    earliest = decisions[0] if len(decisions) == 1 else None
    first_edit = _material_first_edit_pass(ledger)
    # Older actual records may identify the pass in the named Continue pass
    # field rather than the first-edit sentence.
    if first_edit is None:
        for record in _md_sections(ledger, 'Material Edit Start Record'):
            values = _md_fields(record, 'Continue pass') + _md_fields(record, 'Pass')
            if len(values) == 1 and _md_plain(values[0]).isdecimal():
                first_edit = int(_md_plain(values[0]))
                break
    records = []
    entry_rows = 0
    for header, rows in _owner_tables(ledger, 'Runtime Boundary Validation Record'):
        for cells in rows:
            boundary = _named_cell(header, cells, 'boundary') or ''
            # Baseline, planning, review, completion and close are not entry.
            # The established producer forms name pre-edit, execution or live
            # integration explicitly. The pass must be in that Boundary cell.
            if not re.search(r'(?i)\b(?:pre[- ]edit|execution|live integration|material edit)\b', boundary):
                continue
            if re.search(r'(?i)\b(?:planning|completion|close|review)\b', boundary) and not re.search(r'(?i)\bpre[- ]edit\b', boundary):
                continue
            entry_rows += 1
            cited = _iu_pass_citations(boundary)
            if first_edit is not None and cited and cited != {first_edit}:
                continue
            records.append((header, cells, cited))
    if records:
        header, cells, cited = records[-1]
        def value(label):
            return _named_cell(header, cells, label) or ''
        if (len(cited) != 1 or type(state_pass) is not int or earliest is None
                or not earliest <= min(cited) <= state_pass
                or (first_edit is not None and cited != {first_edit})):
            return 'execution-entry Runtime Boundary Validation Record must identify the applicable authorized Continue pass'
        verdict = value('active gate validator result')
        if _leading_status(verdict, ('PASS', 'FAIL', 'BLOCKED', 'NOT_RUN', 'PENDING'), approving='PASS') != ('PASS', None):
            return f'execution-entry Runtime Boundary Validation Record Active gate validator result is not PASS: {verdict!r} (FACT: Continue pass {min(cited)}; require actual successful gate, never replace the failed result)'
        mismatches = []
        for label, expected in (('command file used', '_hirmos/core/commands/continue.md'),
                                ('iu_execution_authorized present?', 'YES'),
                                ('material project-file edits before authorization', 'NO')):
            if value(label) != expected:
                mismatches.append(f'{label}: actual {value(label)!r}, expected {expected!r}')
        if _leading_status(value('transition claim allowed?'), ('YES', 'NO', 'NOT_APPLICABLE'), approving='YES') != ('YES', None):
            mismatches.append(f'transition claim allowed?: actual {value("transition claim allowed?")!r}, expected YES')
        if _is_placeholder(value('evidence pointer'), or_negative=True):
            mismatches.append('evidence pointer: missing/placeholder/negative, expected recorded evidence')
        if mismatches:
            return ('execution-entry Runtime Boundary Validation Record lacks agreeing command, authorization, transition or evidence '
                    f'(FACT: Continue pass {min(cited)}; ' + '; '.join(mismatches) + ')')
        return None
    if entry_rows:
        return 'execution-entry Runtime Boundary Validation Record does not identify the applicable authorized Continue pass'
    if archived:
        return 'no recorded historical validator PASS or applicable execution-entry table result'
    # Compatibility for earlier active records: only actual whole-line fields
    # in the owned prospective/edit/runtime sections, not a global text hit.
    values = []
    for title in ('Pre-Material-Edit Ledger Row', 'Material Edit Start Record', 'Runtime Boundary Validation Record'):
        for body in _md_sections(ledger, title):
            direct = re.split(r'(?m)^#{1,6}[ \t]+', body, maxsplit=1)[0]
            for label in ('Active gate validator result', 'Active generated-artifact validation result'):
                values.extend(_md_fields(direct, label))
    if values and all(_leading_status(value, ('PASS', 'FAIL', 'BLOCKED', 'NOT_RUN', 'PENDING'), approving='PASS') == ('PASS', None) for value in values):
        return None
    # Stage 01's evidenced pre-table record used a scoped result with a
    # disclosed package-hygiene caveat. Preserve that legacy interpretation
    # only in its named owner, not as a clean run or a substitute for an
    # applicable execution-entry table. F09 governs retirement of this form.
    for body in _md_sections(ledger, 'Active Generated-Artifact Validation Record'):
        direct = re.split(r'(?m)^#{1,6}[ \t]+', body, maxsplit=1)[0]
        values = _md_fields(direct, 'Active generated-artifact validation result')
        if len(values) == 1 and re.match(r'PASS\b', values[0]) and re.search(r'(?i)\bscoped to the generated session artifacts\b', values[0]) and re.search(r'(?i)\bpackage.hygiene\b', direct):
            return None
    return 'no applicable owned execution-entry validation PASS'


for session_dir in _generated_session_dirs():
    scope_body = (session_dir / 'SESSION_SCOPE.md').read_text(errors='ignore') if (session_dir / 'SESSION_SCOPE.md').exists() else ''
    execution_body = (session_dir / 'SESSION_LEDGER.md').read_text(errors='ignore') if (session_dir / 'SESSION_LEDGER.md').exists() else ''
    combined = scope_body + '\n' + execution_body
    iu_required = _l831_iu_required(combined)
    if not iu_required or re.search(r'LIGHTWEIGHT_NO_IU', combined, re.I):
        continue
    rel_session = session_dir.relative_to(root)
    execution_body = _md_content(execution_body)
    material_signal = (_l832k_material_edit_started(execution_body) or _l832k_iu_execution_recorded(session_dir)
                       if not _is_archived_session_dir(session_dir)
                       else re.search(r'Material Edit Start Record|' + _L832K_MATERIAL_EDIT_FIELDS, execution_body, re.I))
    lifecycle_claim = _l831_claims_lifecycle(session_dir, execution_body)
    # Authorization and the claims that require it are read structurally.
    gate = _iu_execution_gate(session_dir, execution_body)
    authorized = gate['authorized']
    findings = []
    # Once the IU plan is materialized (IU files exist), exactly one readable gate record is
    # required even while the gate is pending. Before that, and in no-IU sessions, it is not.
    if gate['structure_problems'] and (_iu_files(session_dir) or gate['claims_approval']):
        findings.append(f'PROD-L8.32K IU_EXECUTION_AUTHORIZED gate record is missing or malformed in {rel_session}: ' + '; '.join(gate['structure_problems']))
    if gate['evidence_problems']:
        findings.append(f'PROD-L8.32K IU_EXECUTION_AUTHORIZED gate record is not valid authorization evidence in {rel_session}: ' + '; '.join(gate['evidence_problems']))
    if (_l832k_material_edit_started(execution_body) or _l832k_iu_execution_recorded(session_dir)) and not gate['edits_covered']:
        findings.append(f'PROD-L8.32K IU-mode material edit before IU_EXECUTION_AUTHORIZED in {rel_session}')
    if (_l832k_completion_stage_claimed(session_dir)
            or (lifecycle_claim and not _is_archived_session_dir(session_dir))) and not authorized:
        findings.append(f'PROD-L8.32K IU-mode lifecycle transition claim before IU_EXECUTION_AUTHORIZED in {rel_session}')
    for finding in findings:
        _report_session_finding(session_dir, finding, source=session_dir / 'SESSION_LEDGER.md')
    if material_signal:
        runtime_problem = _runtime_entry_validation_problem(session_dir, execution_body)
        if runtime_problem:
            fail(f'PROD-L8.32K lifecycle/material transition claim without active gate validator PASS in {session_dir.relative_to(root)}: {runtime_problem}; owner {(session_dir / "SESSION_LEDGER.md").relative_to(root)}')

if _session_state_value(root / 'session', 'status') in {'active', 'blocked'}:
    _session_dir = root / 'session'
    _ledger_path = _session_dir / 'SESSION_LEDGER.md'
    _ledger = _md_content(_read_optional_text(_ledger_path))
    _scope = _md_content(_read_optional_text(_session_dir / 'SESSION_SCOPE.md'))
    _lightweight = (re.search(r'\bLIGHTWEIGHT_NO_IU\b', _scope + '\n' + _ledger)
                    or 'NO' in _md_fields(_scope, 'Implementation units required')
                    or any(_leading_token(value) == 'AUTHORIZED_WITHOUT_IU'
                           for value in _md_fields(_scope, 'Material project/source edit authorization')))
    _edit_started = (_material_start_evidence(_ledger) or re.search(
        _RECORDED_PROJECT_EDIT + r'|material (?:project/source edits?|implementation started)\s*:\s*(?:YES|STARTED)' + _MD_TOKEN_END,
        _ledger, re.I))
    _completion = _active_lifecycle_claim(_session_dir, _ledger)
    _iu_route = (_l833a_ius_required_or_requested(_scope, _ledger)
                 or 'YES' in _md_fields(_scope, 'IU mode / IU planned') or _iu_files(_session_dir))
    if _lightweight and not _iu_route and (_edit_started or _completion):
        _problem = _lightweight_pre_edit_problem(_session_dir, _scope, _ledger)
        if _problem:
            _report_session_finding(
                _session_dir,
                f'{_ledger_path.relative_to(root)} {_PRE_EDIT_GATE} (engineering review required): {_problem}',
                source=_ledger_path,
            )

print('PASS: HIRMOS PROD-L8.32K runtime boundary and validator invocation fixture hardening static/runtime check')


# Unresolved-register close-time concordance (session-level register).
#
# At active pre-close validation, each item's current status in the Inventory
# Summary and in its detail block must agree with its latest status-bearing
# disposition in the append-only Disposition History, the ledger's close-time
# candidate review must not contradict the register, and the Register Controls
# summary must agree with the inventory and the history. Nothing new is recorded:
# the check maps the existing close-time dispositions onto the existing
# current-status vocabulary (documented in core/protocol/UNRESOLVED_ITEMS.md).
# An archived register is checked the same way and is never rewritten.
def _unresolved_register_problems(register_text, ledger_text, scope_text, final) -> list:
    inventory, details, latest, history_items, controls, problems = _unresolved_records(register_text)

    if final:
        for section, required in (
            ('Inventory Summary', {'item id', 'classification', 'current status'}),
            ('Disposition History', {'seq', 'item id', 'disposition'}),
        ):
            if not any(all(header.count(name) == 1 for name in required) for header, _ in _owner_tables(register_text, section)):
                problems.append(f'{section} lacks a readable table with {", ".join(sorted(required))} columns')
        # These earlier counts establish a lower bound on the cumulative inventory.
        # They are not claims about which items remain open at close.
        for section in _md_sections(scope_text, 'Unresolved Items Control'):
            for label in ('Gated unresolved items', 'Non-gating assumptions/items', 'Technical-review items', 'Resolved items this session'):
                for value in _md_fields(section, label):
                    count = re.match(r'(\d+)\b', value)
                    if count and int(count[1]) > len(inventory):
                        problems.append(f'SESSION_SCOPE.md {label} records {count[1]} items but inventory has {len(inventory)}')
                    for ids in re.findall(r'\(([^()]*)\)', value):
                        for missing in _unresolved_item_refs(ids, inventory)[1]:
                            problems.append(f'SESSION_SCOPE.md {label} names {missing}, which has no Inventory Summary row')
        for header, rows in _owner_tables(ledger_text, 'Unresolved Register Direct Review Log'):
            for row in rows:
                for label in ('gated count', 'non-gating count', 'technical-review count'):
                    count = re.match(r'(\d+)\b', _named_cell(header, row, label) or '')
                    if count and int(count[1]) > len(inventory):
                        problems.append(f'ledger direct review {label} records {count[1]} items but inventory has {len(inventory)}')

    for item_id, row in inventory.items():
        detail = details.get(item_id)
        disposition = latest.get(item_id)
        if final and item_id not in history_items:
            problems.append(f'item {item_id}: no Disposition History entry at final close')
        if final and row['classification'] not in ('GATED', 'NON_GATING', 'TECHNICAL_REVIEW', 'RESOLVED', 'DUPLICATE', 'NOT_APPLICABLE'):
            problems.append(f'item {item_id}: Inventory Summary lacks a readable classification')
        if row['status_problem']:
            problems.append(f'item {item_id}: Inventory Summary row {row["status_problem"]}')
        if detail is None:
            if row['status'] != 'NOT_APPLICABLE' and row['classification'] != 'NOT_APPLICABLE':
                problems.append(f'item {item_id}: material item has no detail block')
        elif detail['status_problem']:
            problems.append(f'item {item_id}: detail block {detail["status_problem"]}')
        expected = disposition['status'] if disposition else None
        observed = [('Inventory Summary', row['status'])] + ([('detail block', detail['status'])] if detail else [])
        statuses = {status for _where, status in observed if status}
        contradiction = False
        if expected is not None:
            stale = [f'{where} says {status}' for where, status in observed if status is not None and status != expected]
            if stale:
                contradiction = True
                problems.append(
                    f'item {item_id}: latest disposition Seq {disposition["seq"]} {disposition["token"]} means current status {expected}, but '
                    + ' and '.join(stale)
                )
        elif len(statuses) > 1:
            contradiction = True
            problems.append(f'item {item_id}: Inventory Summary says {row["status"]} but detail block says {detail["status"]}')
        if contradiction:
            continue
        if 'RESOLVED' in statuses and not disposition:
            problems.append(f'item {item_id}: RESOLVED without a resolution entry in Disposition History')
        if 'CARRIED' in statuses or expected == 'CARRIED':
            if not disposition or disposition['token'] != 'APPROVED_CARRY_FORWARD':
                problems.append(f'item {item_id}: carry-forward claimed at close without an APPROVED_CARRY_FORWARD disposition')
            elif _is_placeholder(disposition['source'], or_negative=True):
                problems.append(f'item {item_id}: APPROVED_CARRY_FORWARD at Seq {disposition["seq"]} has no approval/deferral source')
    for item_id in details:
        if item_id not in inventory:
            problems.append(f'item {item_id}: detail block has no Inventory Summary row')

    # The ledger's close-time candidate review must not contradict the register for an item it
    # names. A candidate that names no register item is a legitimate ledger-only candidate.
    reviews = _md_sections(ledger_text, 'Close-Time Carry-Forward Candidate Review')
    if final and not reviews:
        problems.append('missing ledger Close-Time Carry-Forward Candidate Review table')
    for section in reviews:
        tables = _md_tables(re.split(r'(?m)^#{1,6}[ \t]+', section, maxsplit=1)[0])
        if not tables:
            problems.append('ledger Close-Time Carry-Forward Candidate Review requires named Candidate and Disposition columns')
        for header, data in tables:
            if header.count('candidate') != 1 or header.count('disposition') != 1:
                problems.append('ledger Close-Time Carry-Forward Candidate Review requires named Candidate and Disposition columns')
                continue
            candidate_col, disposition_col = header.index('candidate'), header.index('disposition')
            approval_col = next((i for i, name in enumerate(header) if name.startswith('user approval')), None)
            for cells in data:
                if len(cells) <= max(candidate_col, disposition_col) or _is_placeholder(cells[candidate_col]):
                    problems.append('ledger Close-Time Carry-Forward Candidate Review row lacks a Candidate or Disposition')
                    continue
                token = _leading_token(cells[disposition_col])
                if token not in _UNRESOLVED_CLOSE_DISPOSITION_STATUS:
                    continue
                ledger_status = _UNRESOLVED_CLOSE_DISPOSITION_STATUS[token]
                candidate = _md_plain(cells[candidate_col]).replace('`', ' ')
                matched = _unresolved_known_ids_in(candidate, inventory)
                pointer = _named_cell(header, cells, 'evidence pointer') or ''
                if not matched and re.search(r'(?i)\b(?:register|unresolved-items\.md)\s+(?:seq|disposition)\b', pointer):
                    problems.append(f'ledger candidate {candidate!r} points to register history but has no Inventory Summary item')
                for item_id in matched:
                    register = latest.get(item_id)
                    register_status = register['status'] if register else inventory[item_id]['status']
                    if not register or (register['token'] != token and register_status == ledger_status):
                        problems.append(f'item {item_id}: ledger disposition {token} lacks a matching Disposition History entry'
                                        + (f' (latest {register["token"]})' if register else ''))
                    if register_status and register_status != ledger_status:
                        basis = f'latest disposition Seq {register["seq"]} {register["token"]}' if register else 'Inventory Summary'
                        problems.append(
                            f'item {item_id}: the ledger Close-Time Carry-Forward Candidate Review records {token} ({ledger_status}) '
                            f'but the register {basis} means {register_status}'
                        )
                if token == 'APPROVED_CARRY_FORWARD' and (
                    approval_col is None or len(cells) <= approval_col or _is_placeholder(cells[approval_col], or_negative=True)
                ):
                    problems.append(
                        f'ledger Close-Time Carry-Forward Candidate Review: APPROVED_CARRY_FORWARD for '
                        f'{_md_plain(cells[candidate_col])[:40]!r} has no user approval for deferral'
                    )

    for control, classification in _UNRESOLVED_COUNT_CONTROLS.items():
        value = re.match(r'(\d+)\b[ \t]*(open\b)?', controls.get(control, ''), re.I)
        if not value:
            if final:
                problems.append(f'Register Controls "{control}" requires a recorded count at final close')
            continue
        stated = int(value.group(1))
        open_items = sorted(i for i, row in inventory.items() if row['classification'] == classification and row['status'] in ('OPEN', 'BLOCKED'))
        if final and stated > len(inventory):
            problems.append(f'Register Controls "{control}" states {stated} but inventory has only {len(inventory)} items')
        elif stated < len(open_items) or (value.group(2) and stated != len(open_items)):
            problems.append(
                f'Register Controls "{control}" states {controls[control][:40]!r} but the Inventory Summary has '
                f'{len(open_items)} {classification} item(s) with current status OPEN or BLOCKED ({", ".join(open_items) or "none"})'
            )
    resolved_control = 'resolved item count this session'
    stated_resolved = re.match(r'(\d+)\b', controls.get(resolved_control, ''))
    resolved_items = sorted(item_id for item_id, disposition in latest.items() if disposition['status'] == 'RESOLVED')
    if final:
        if not stated_resolved:
            problems.append(f'Register Controls "{resolved_control}" requires a recorded count at final close')
        for label, permitted in (
            ('blocking status', ('BLOCKED', 'NOT_BLOCKED')),
            ('last direct review result', ('CLEAR', 'BLOCKED', 'PARTIAL', 'NOT_REVIEWED')),
            ('direct review required before every lifecycle boundary', ('YES', 'NO')),
        ):
            if not _leading_status(controls.get(label, ''), permitted)[0]:
                problems.append(f'Register Controls requires a readable {label} at final close')
        if _is_placeholder(controls.get('last direct review boundary', ''), or_negative=True):
            problems.append('Register Controls requires a recorded last direct review boundary at final close')
    if stated_resolved and int(stated_resolved.group(1)) != len(resolved_items):
        problems.append(
            f'Register Controls "{resolved_control}" states {controls[resolved_control][:40]!r} but Disposition History '
            f'records {len(resolved_items)} item(s) resolved this session ({", ".join(resolved_items) or "none"})'
        )
    blocked_items = sorted(i for i, row in inventory.items() if row['status'] == 'BLOCKED')
    if blocked_items and re.match(r'NOT[_ ]BLOCKED\b', controls.get('blocking status', '')):
        problems.append(f'Register Controls blocking status is NOT_BLOCKED but item(s) {", ".join(blocked_items)} are BLOCKED')
    return problems


def _unresolved_close_stage(scope_text, register_text, ledger_text, *, active_state=None):
    """Actual close evidence, not a historical status-bearing token alone."""
    if _recorded_final_close(scope_text, ledger_text):
        return 'final'
    # A historical candidate review or register token alone cannot activate
    # close rules during a later implementation pass. The current direct
    # review identifies the close boundary as well.
    _, _, _, _, controls, _ = _unresolved_records(register_text)
    boundary = controls.get('last direct review boundary', '')
    if re.search(r'(?i)\b(?:close(?:[- ]time)?|pre[- ]archive)\b', boundary):
        for header, data in _owner_tables(ledger_text, 'Close-Time Carry-Forward Candidate Review'):
            if any(_leading_token(_named_cell(header, cells, 'disposition') or '') in _UNRESOLVED_CLOSE_DISPOSITION_STATUS for cells in data):
                return 'triage'
        # A stale register-only close label and historical disposition must
        # not bypass an actual implementation boundary. For active sessions
        # the register-only route requires a close-eligible machine boundary
        # and the independent current direct-review record.
        allow_register_only = active_state is None
        if active_state is not None and active_state.get('lifecycle_stage') in ('implementation_complete', 'close_ready'):
            rows = [(_named_cell(header, cells, 'boundary') or '') for header, data in _owner_tables(ledger_text, 'Unresolved Register Direct Review Log') for cells in data]
            if rows and re.search(r'(?i)\b(?:close(?:[- ]time)?|pre[- ]archive)\b', rows[-1]):
                pass_ids = _iu_pass_citations(boundary) | _iu_pass_citations(rows[-1])
                allow_register_only = pass_ids == {active_state.get('continuation_pass')} or not pass_ids and active_state.get('continuation_pass') == 0
        if allow_register_only:
            for header, data in _owner_tables(register_text, 'Disposition History'):
                if any(_leading_token(_named_cell(header, cells, 'disposition') or '') in _UNRESOLVED_CLOSE_DISPOSITION_STATUS for cells in data):
                    return 'triage'
    return None


for session_dir in _generated_session_dirs():
    register_path = session_dir / 'unresolved-items.md'
    if not register_path.exists() and any(_session_state_value(session_dir, 'session_focus', name) == 'delivery_baseline'
                                          for name in ('SESSION_STATE.json', 'PRE_CLOSE_SESSION_STATE.json')):
        continue
    register_body = register_path.read_text(errors='ignore') if register_path.exists() else ''
    ledger_path = session_dir / 'SESSION_LEDGER.md'
    ledger_body = ledger_path.read_text(errors='ignore') if ledger_path.exists() else ''
    archived = _is_archived_session_dir(session_dir)
    scope_path = session_dir / 'SESSION_SCOPE.md'
    scope_body = scope_path.read_text(errors='ignore') if scope_path.exists() else ''
    state_path = session_dir / 'SESSION_STATE.json'
    state = json.loads(state_path.read_text()) if not archived and state_path.is_file() else None
    stage = _unresolved_close_stage(scope_body, register_body, ledger_body, active_state=state)
    if not archived and register_path.exists():
        state = state or {}
        # During actual close triage the existing close checker owns current
        # concordance; an accepted close must additionally not claim success
        # over an open gated obligation. Do not infer a clean close from this
        # limited check (I3b owns full obligation transfer and coverage).
        if not stage:
            for problem in _unresolved_boundary_problems(register_body, ledger_body, scope_body, state):
                fail(f'unresolved-items active boundary: {problem} in {register_path.relative_to(root)}')
        elif stage == 'final' and state.get('status') == 'active' and (any(
                _leading_status(value, ('ACCEPTED', 'PARTIAL', 'BLOCKED', 'FAILED', 'PENDING'))[0] == 'ACCEPTED'
                for sec in _md_sections(scope_body, 'Close verdict') for value in _md_fields(sec, 'Verdict')) or any(
                _leading_token(value) == 'CLOSED_ACCEPTED' for value in _md_fields(_md_content(ledger_body), 'Close result'))):
            inventory, _, _, _, _, _ = _unresolved_records(register_body, active=True)
            for item_id, item in inventory.items():
                if item['classification'] == 'GATED' and item['status'] in ('OPEN', 'BLOCKED', 'CARRIED'):
                    fail(f'unresolved-items active boundary: item {item_id}: unresolved GATED obligation prevents accepted close in {register_path.relative_to(root)}')
    if not stage and not (archived and register_path.exists()):
        continue
    final = archived or stage == 'final'
    # Validate prospective close and recorded final archives for producer,
    # disclosure and disposition coverage. Preserve immutable history and use
    # the existing explicit non-normal-close finding disposition.
    if register_path.is_file() and (archived or state and state.get('status') == 'active'):
        current = state or {'lifecycle_stage': 'close_ready'}
        accepted_close = any(_leading_status(value, ('ACCEPTED','PARTIAL','BLOCKED','FAILED','PENDING'))[0] == 'ACCEPTED'
            for sec in _md_sections(scope_body, 'Close verdict') for value in _md_fields(sec, 'Verdict')) or any(
                _leading_token(value) == 'CLOSED_ACCEPTED' for value in _md_fields(_md_content(ledger_body), 'Close result'))
        if final and accepted_close:
            inventory, _, _, _, _, _ = _unresolved_records(register_body, active=True)
            for item_id, item in inventory.items():
                if item['classification'] == 'GATED' and item['status'] in ('OPEN','BLOCKED','CARRIED'):
                    _report_session_finding(session_dir, f'unresolved-items I3b: item {item_id}: unresolved GATED obligation prevents accepted close', source=register_path)
        coverage = (_unresolved_coverage_problems(register_body, ledger_body, scope_body, current, final=final)
                    if not archived or _recorded_final_close(scope_body, ledger_body) else [])
        for problem in coverage:
            if archived:
                _report_session_finding(session_dir, f'unresolved-items obligation coverage: {problem}', source=register_path)
            else:
                fail(f'unresolved-items obligation coverage: {problem} in {register_path.relative_to(root)}')
        if final:
            sid = session_dir.name if archived else current.get('session_id')
            for problem in _unresolved_transfer_problems(register_body, accepted_cf.read_text(errors='ignore'), sid, ledger_text=ledger_body, archived=archived):
                _report_session_finding(session_dir, f'unresolved-items durable transfer: {problem} in {register_path.relative_to(root)}', source=register_path)
    register_problems = _unresolved_register_problems(register_body, ledger_body, scope_body, final)
    if archived and register_problems:
        # One line per archive, carrying the register identity; the active register gets one FAIL per problem.
        register_problems = [f'{len(register_problems)} discrepancy(ies): ' + ' | '.join(register_problems)]
    for problem in register_problems:
        _report_session_finding(
            session_dir,
            f'unresolved-items close concordance: {problem} in {register_path.relative_to(root)}',
            source=register_path,
        )

print('PASS: HIRMOS unresolved-items close-time concordance runtime check')


# PROD-L8.32L just-in-time artifact creation and derived pointer indexes
_l832l_required = {
    'core/commands/README.md': ['## Just-in-Time Artifact Creation and Derived Pointer Indexes', 'Pointer indexes', 'derived navigation caches'],
    'core/commands/start.md': ['PROD-L8.32L Just-in-Time Artifact Creation', 'Optional artifacts are not created to satisfy a template checklist', 'Pointer indexes'],
    'core/commands/continue.md': ['PROD-L8.32L Just-in-Time Artifact Creation', 'source artifacts win', 'fail closed'],
    'core/commands/close.md': ['PROD-L8.32L Just-in-Time Artifact Creation', 'archive manifests', 'stale pointer row'],
    'core/commands/status.md': ['PROD-L8.32L Just-in-Time Artifact Creation', 'derived navigation caches', 'source artifacts win'],
    'core/templates/session/SESSION_STATE.json': ['_jit_artifact_creation_notice'],
    'core/templates/session/SESSION_LEDGER.md': ['PROD-L8.32L Artifact Instantiation Boundary', 'Created now?', 'absent-valid'],
    'core/templates/session/SESSION_SCOPE.md': ['PROD-L8.32L Optional Artifact Applicability Rule', 'not created because not applicable', 'expected future path'],
    'core/templates/session/EVIDENCE.md': ['PROD-L8.32L Evidence JIT Creation Rule', 'Do not create this artifact by default', 'claim reconciliation'],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': ['PROD-L8.32L Derived Pointer Index Contract', 'navigation caches', 'source artifacts win'],
    'core/templates/system/delivery/DELIVERY_PLAN.md': ['PROD-L8.32L Derived Delivery Index Contract', 'filesystem paths', 'source artifact wins'],
    'core/templates/system/delivery/DELIVERY_SCOPE.md': ['PROD-L8.32L Just-in-Time Delivery Artifact Rule', 'do not instantiate future phase files', 'not authority until the files are created'],
    'core/templates/system/delivery/phases/PHASE.md': ['PROD-L8.32L Derived Phase Progress Index Contract', 'derived navigation cache', 'STALE'],
    'core/protocol/COMMANDS.md': ['PROD-L8.32L Artifact Creation / Derived Pointer Doctrine', 'created just in time', 'Stale pointer rows are defects'],
    'core/protocol/CURRENT_SYSTEM_STATE.md': ['PROD-L8.32L Artifact Creation / Derived Pointer Doctrine', 'filesystem paths', 'derived pointer indexes'],
    'core/protocol/DELIVERY_GOVERNANCE.md': ['PROD-L8.32L Artifact Creation / Derived Pointer Doctrine', 'delivery/phase directories', 'archive manifests'],
    'core/protocol/SESSION_ARTIFACTS.md': ['PROD-L8.32L Artifact Creation / Derived Pointer Doctrine', 'Optional artifacts', 'created just in time'],
    'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md': ['PROD-L8.32L Artifact Creation / Derived Pointer Doctrine', 'archive manifests', 'Stale pointer rows'],
    'tools/derive_pointer_indexes.py': ['hirmos-derived-pointer-index-v1', 'read-only', 'active_session_optional_artifacts'],
    'tools/test_l832l_jit_derived_indexes.py': ['test_absent_optional_artifacts_are_reported_without_creation', 'test_delivery_and_archive_pointers_are_derived_from_filesystem'],
}
for _rel, _phrases in _l832l_required.items():
    _p = root / _rel
    if not _p.exists():
        fail(f'PROD-L8.32L missing JIT/derived pointer surface: {_rel}')
    _body = _p.read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            fail(f'PROD-L8.32L {_rel} missing JIT/derived pointer phrase: {_phrase}')

# I1c: validate actual mutable navigation at the idle boundary. Do not judge
# archived engineering evidence under a new grammar or change any archive.
def _navigation_table(css, title, columns, problem, *, aliases=None):
    sections = _md_sections(css, title)
    # As with the owning carry-forward table, tolerate blank lines between
    # rows, but never borrow a row from prose, examples or another section.
    own = re.split(r'(?m)^#{1,6}[ \t]+', sections[0], maxsplit=1)[0] if len(sections) == 1 else ''
    own = re.sub(r'(?m)^(\|[^\n]*\|)[ \t]*\n(?:[ \t]*\n)+(?=\|)', r'\1\n', own)
    matches = [([ (aliases or {}).get(c, c) for c in h], r) for h, r in _md_tables(own)]
    matches = [(h, r) for h, r in matches if set(columns) <= set(h)]
    if len(sections) != 1 or len(matches) != 1:
        problem(f'{title} requires one owning table with {", ".join(columns)} columns')
        return []
    header, rows = matches[0]
    if any(header.count(c) != 1 for c in columns):
        problem(f'{title} has ambiguous columns')
        return []
    result = []
    for row in rows:
        if len(row) != len(header):
            problem(f'{title} has an unreadable row')
            continue
        result.append(dict(zip(header, row)))
    return result

def _navigation_fields(rows, owner, problem):
    result = {}
    for row in rows:
        key = _md_plain(row['field']).casefold()
        if key in result:
            problem(f'{owner}: duplicate {key} row')
        result[key] = row['value'].strip()
    return result


def _navigation_local_paths(raw):
    # Read only explicit HIRMOS-rooted paths in owning path/value cells.
    # External evidence and descriptive source references are not paths
    # that this local checker can verify. Anchors do not identify a file.
    return [m.rstrip('.,;:)').split('#', 1)[0].rstrip('/') for m in re.findall(r'_hirmos/[^`\s,;<>|\]"\)]+', raw)]


def _idle_navigation_problems(project_root, state, css):
    if state.get('status') != 'idle':
        return []
    problems = []
    prefix = 'idle navigation FACT: '
    def problem(message):
        problems.append(prefix + message)

    def table(title, columns, *, aliases=None):
        return _navigation_table(css, title, columns, problem, aliases=aliases)

    def fields(rows, owner):
        return _navigation_fields(rows, owner, problem)

    def value(mapping, key, owner, required=False):
        if required and key not in mapping:
            problem(f'{owner}: missing {key} row')
        return mapping.get(key, '')

    head = fields(table('Current State Header', ('field', 'value')), 'Current State Header')
    gov = fields(table('Current Governance Context', ('field', 'value')), 'Current Governance Context')
    close = fields(table('Latest Accepted Close', ('field', 'value')), 'Latest Accepted Close')
    history = table('Work History Ledger', ('work id', 'status', 'authority', 'source artifacts'))
    index = table('Source Artifact Index', ('source path',), aliases={'source artifact': 'source path'})
    manifests = {p.parent.name: p for p in sorted((project_root / 'system/history/sessions').glob('*/ARCHIVE_MANIFEST.md')) if p.is_file()}
    real_history = [r for r in history if _md_plain(r['work id']).casefold() not in ('', 'none', 'n/a', 'not_applicable', '-', '—')]
    # An actual never-used legacy seed has blank history, version zero and the
    # original choice lists. Those lists are not valid current values after work.
    fresh = not manifests and not real_history and _md_plain(head.get('state version', '')) == '0'
    def absent(raw):
        raw = _md_plain(raw)
        return '_hirmos/' not in raw and bool(re.fullmatch(r'(?i)(?:|none|n/?a|not[_ ]applicable|[-—–])(?:\s*\([^\n]*\))?', raw))

    def check_path(path, label):
        rel = Path(path.removeprefix('_hirmos/'))
        if rel.is_absolute() or '..' in rel.parts:
            problem(f'{label}: unsafe HIRMOS path {path}')
            return False
        target = project_root / rel
        try:
            present = target.resolve().is_relative_to(project_root.resolve()) and target.exists()
        except (OSError, RuntimeError):
            present = False
        if not present:
            problem(f'{label}: missing or out-of-root HIRMOS path {path}')
            return False
        return True

    def pointer(raw, label, pattern, *, legacy=None, required=False):
        if absent(raw) or (fresh and legacy is not None and _md_plain(raw).replace('`', '') == legacy):
            if required:
                problem(f'{label}: required pointer is unset')
            return None
        plain = _md_plain(raw).rstrip('/')
        if not re.fullmatch(pattern, plain):
            problem(f'{label}: not a single applicable pointer: {raw!r}')
            return None
        check_path(plain, label)
        return plain

    for key, old in (('active session scope', 'none / _hirmos/session/SESSION_SCOPE.md'),
                     ('session unresolved register', 'none / _hirmos/session/unresolved-items.md')):
        raw = value(gov, key, 'Current Governance Context', required=True)
        if not absent(raw) and not (fresh and _md_plain(raw).replace('`', '') == old):
            problem(f'Current Governance Context: {key} must be none while session is idle')
    command = value(gov, 'next governed command', 'Current Governance Context', required=True)
    old_commands = 'hirmos start / hirmos status / hirmos continue / hirmos close / none'
    if not (fresh and command.replace('`', '') == old_commands):
        match = re.match(r'^`?(hirmos (?:start|status|continue|close))`?(?:$|\s+)', command)
        mentioned = re.findall(r'\bhirmos (?:start|status|continue|close)\b', command)
        if not match or len(mentioned) != 1 or match[1] not in state.get('allowed_next_commands', []):
            problem(f'Current Governance Context: next governed command {command!r} is not a single legal idle command')

    # An idle *session* is not necessarily an inactive delivery. Check concrete
    # delivery paths without requiring their absence or inventing a delivery.
    delivery_path = r'_hirmos/system/delivery/[^/\s`]+/DELIVERY_SCOPE\.md'
    for key, pattern, old in (
        ('delivery roadmap', r'_hirmos/system/delivery/DELIVERY_PLAN\.md', 'none / _hirmos/system/delivery/DELIVERY_PLAN.md'),
        ('active delivery scope', delivery_path, 'none / _hirmos/system/delivery/<delivery-id>/DELIVERY_SCOPE.md'),
        ('next recommended delivery scope', delivery_path, 'none / _hirmos/system/delivery/<delivery-id>/DELIVERY_SCOPE.md'),
        ('active phase', r'_hirmos/system/delivery/[^/\s`]+/phases/PHASE-[^/\s`]+\.md', 'none / _hirmos/system/delivery/<delivery-id>/phases/PHASE-xx.md'),
        ('delivery unresolved register', r'_hirmos/system/delivery/[^/\s`]+/unresolved-items\.md', 'none / _hirmos/system/delivery/<delivery-id>/unresolved-items.md'),
    ):
        pointer(gov.get(key, ''), f'Current Governance Context: {key}', pattern, legacy=old)
    active_scope = _md_plain(gov.get('active delivery scope', ''))
    active_id = _md_plain(gov.get('active delivery id', ''))
    if re.fullmatch(delivery_path, active_scope) and not absent(active_id) and active_id != active_scope.split('/')[-2]:
        problem('Current Governance Context: active delivery ID disagrees with active delivery scope')
    phase = _md_plain(gov.get('active phase', ''))
    if re.fullmatch(delivery_path, active_scope) and phase.startswith('_hirmos/system/delivery/') and not phase.startswith(active_scope.rsplit('/', 1)[0] + '/phases/'):
        problem('Current Governance Context: active phase belongs to a different delivery')

    path_by_row = []
    for row in real_history:
        paths = _navigation_local_paths(row['authority']) + _navigation_local_paths(row['source artifacts'])
        for path in paths:
            if path.startswith(('_hirmos/system/', '_hirmos/session/')):
                check_path(path, f'Work History Ledger {row["work id"]}')
        path_by_row.append((row, set(paths)))
    index_paths = set()
    for row in index:
        # The older template uses a catalogue of potential artifacts. NONE
        # means an inactive row, not a live pointer. Only its exact unused
        # choice-list forms are tolerated on an initial project.
        legacy_status = _md_plain(row.get('current pointer status', ''))
        if legacy_status == 'NONE' or (fresh and legacy_status in ('ACTIVE / ACCEPTED / NONE', 'LATEST / HISTORICAL / NONE', 'ACTIVE / NONE / BLOCKED')):
            continue
        for path in _navigation_local_paths(row['source path']):
            if path.startswith(('_hirmos/system/', '_hirmos/session/')):
                check_path(path, 'Source Artifact Index')
            index_paths.add(path)

    archive_root = '_hirmos/system/history/sessions/'
    def archive_ref(path, sid):
        base = archive_root + sid
        return path == base or path.startswith(base + '/')
    eligible = {}
    archive_identities = {}
    for sid, manifest in manifests.items():
        body = manifest.read_text(errors='ignore')
        def archive_field(section, key):
            values = [_named_cell(h, cells, 'value') for h, rows in _owner_tables(body, section) for cells in rows
                      if (_named_cell(h, cells, 'field') or '').casefold() == key.casefold()]
            return values[0] if len(values) == 1 else None
        archive_identities[sid] = archive_field('Archive Identity', 'Session ID')
        verdict = archive_field('Final Archive Verdict', 'Archive manifest verdict')
        eligibility = archive_field('Final Archive Verdict', 'Latest archive pointer eligible for CURRENT_SYSTEM_STATE.md')
        legacy_prose = False
        if verdict is None:
            # Observed older prose form: first line of the owning verdict
            # section starts with the exact disposition, not a word elsewhere.
            sections = _md_sections(body, 'Final Archive Verdict')
            match = re.match(r'\s*(ACCEPTED|PARTIAL|BLOCKED|ABORT_HISTORY_ONLY|REJECTED)\.', sections[0]) if len(sections) == 1 else None
            verdict = match[1] if match else None
            legacy_prose = bool(match)
        applied = [_named_cell(h, cells, 'applied to accepted state?') for h, rows in _owner_tables(body, 'Accepted-State Application') for cells in rows
                   if (_named_cell(h, cells, 'outcome class') or '').casefold() == 'accepted outcomes']
        if ((verdict == 'ACCEPTED' and (eligibility == 'YES' or (legacy_prose and eligibility is None)) and applied != ['NO'])
                or (verdict == 'PARTIAL' and eligibility == 'YES' and applied == ['YES'])):
            eligible[sid] = archive_field('Archive Identity', 'Archive timestamp UTC') or archive_field('Archive Identity', 'Archive date')
        matching = [(r, paths) for r, paths in path_by_row if _md_plain(r['work id']) == sid or any(archive_ref(p, sid) for p in paths)]
        if not matching:
            problem(f'Work History Ledger: missing outcome for archive {sid}')
        refs = index_paths | {p for _, paths in matching for p in paths}
        if not any(archive_ref(p, sid) for p in refs):
            problem(f'Work History Ledger / Source Artifact Index: archive {sid} has no source reference')
        for row, _ in matching:
            status = _md_plain(row['status']).upper().replace(' ', '_').replace('-', '_')
            if status in ('ACCEPTED', 'CLOSED_ACCEPTED') and verdict in ('PARTIAL', 'BLOCKED', 'ABORT_HISTORY_ONLY', 'REJECTED'):
                problem(f'Work History Ledger: {sid} claims full acceptance but archive verdict is {verdict}')
        # Do not require every optional archived payload to have an index row;
        # a session's actual scope is its material source authority.
        scope = archive_root + sid + '/SESSION_SCOPE.md'
        if sid in eligible and (manifest.parent / 'SESSION_SCOPE.md').is_file() and scope not in refs:
            problem(f'Work History Ledger / Source Artifact Index: accepted archive {sid} has no session scope reference')

    archive_pattern = r'_hirmos/system/history/sessions/[^/\s`]+'
    latest_path = pointer(value(close, 'archive path', 'Latest Accepted Close', True), 'Latest Accepted Close: archive path', archive_pattern, required=bool(eligible))
    gov_path = pointer(value(gov, 'last accepted session/archive', 'Current Governance Context', True), 'Current Governance Context: last accepted session/archive', archive_pattern, legacy='none / <archive path>', required=bool(eligible))
    head_path = pointer(value(head, 'last accepted close archive', 'Current State Header', True), 'Current State Header: last accepted close archive', archive_pattern, required=bool(eligible))
    latest_manifest = pointer(value(close, 'archive manifest', 'Latest Accepted Close', True), 'Latest Accepted Close: archive manifest', archive_pattern + '/ARCHIVE_MANIFEST\\.md', required=bool(eligible))
    sid = _md_plain(value(close, 'session id', 'Latest Accepted Close', True))
    if latest_path:
        expected_id = latest_path.rsplit('/', 1)[-1]
        if sid != expected_id or head_path != latest_path or gov_path != latest_path or latest_manifest != latest_path + '/ARCHIVE_MANIFEST.md':
            problem('Latest Accepted Close: session identity and archive pointers disagree with Current State Header / Current Governance Context')
        if absent(head.get('state version', '')) or _md_plain(head.get('state version', '')) == '0' or absent(close.get('accepted outcomes summary', '')):
            problem('Latest Accepted Close: accepted archive requires a populated accepted-state version and outcome summary')
        current_version = _md_plain(head.get('state version', ''))
        close_version = _md_plain(close.get('current system state version', ''))
        if current_version.isdecimal() and close_version.isdecimal() and (int(close_version) < 1 or int(close_version) > int(current_version)):
            problem('Latest Accepted Close: accepted version contradicts current state version')
        if archive_identities.get(expected_id) and archive_identities[expected_id] != expected_id:
            problem('Latest Accepted Close: archive manifest session identity disagrees with its referenced directory')
        if expected_id not in eligible:
            problem(f'Latest Accepted Close: archive {expected_id} has no established eligible accepted outcome')
        else:
            # Only compare dates at their actual precision; no lexical ordering
            # of session IDs or guessed order for same-day date-only archives.
            def later(a, b):
                if not a or not b:
                    return False
                try:
                    da, db = datetime.fromisoformat(a.replace('Z', '+00:00')), datetime.fromisoformat(b.replace('Z', '+00:00'))
                    if len(a) == 10 or len(b) == 10 or (da.tzinfo is None) != (db.tzinfo is None):
                        return da.date() > db.date()
                    return da > db
                except ValueError:
                    return False
            for other, date in eligible.items():
                if other != expected_id and later(date, eligible[expected_id]):
                    problem(f'Latest Accepted Close: {other} is demonstrably newer than {expected_id}')
    elif head_path or gov_path or latest_manifest or not absent(sid):
        problem('Latest Accepted Close: populated accepted identity without a corresponding archive path')
    return problems




def _active_delivery_baseline_navigation_problems(project_root, state, css, ledger):
    if state.get('status') != 'active' or state.get('session_focus') != 'delivery_baseline':
        return []
    paths, path_problem = _delivery_scope_candidates(state, '', True)
    # Parent-register validation owns malformed/missing selection. Reuse its
    # readiness interpretation here; do not turn incomplete drafts into pauses.
    if path_problem or len(paths) != 1:
        return []
    scope_path = next(iter(paths))
    match = re.fullmatch(r'_hirmos/system/delivery/([A-Za-z0-9][A-Za-z0-9._-]*)/DELIVERY_SCOPE\.md', scope_path)
    if not match:
        return []
    scope = project_root / scope_path.removeprefix('_hirmos/')
    if not scope.is_file() or not _delivery_baseline_ready(state, ledger, scope.read_text(errors='ignore')):
        return []
    identity = match[1]
    plan_path = '_hirmos/system/delivery/DELIVERY_PLAN.md'
    register_path = scope_path.rsplit('/', 1)[0] + '/unresolved-items.md'
    problems = []
    def problem(message):
        problems.append('active delivery navigation FACT: ' + message)
    owner = 'Current Governance Context'
    gov = _navigation_fields(_navigation_table(css, owner, ('field','value'), problem), owner, problem)
    def value(key):
        if key not in gov:
            problem(f'{owner}: missing {key} row')
        return gov.get(key, '').strip()
    def absent(raw):
        return bool(re.fullmatch(r'(?i)(?:none|n/?a|not[_ ]applicable|[-—–])', _md_plain(raw)))
    def concrete_path(key, expected):
        raw = value(key)
        if _md_plain(raw) != expected:
            problem(f'{owner}: {key} does not identify the selected authority: {expected}')
            return
        f = project_root / expected.removeprefix('_hirmos/')
        if not f.is_file() or f.resolve() != f.absolute():
            problem(f'{owner}: {key} missing or invalid local file: {expected}')
    # The machine envelope identifies the candidate, not accepted outcomes.
    concrete_path('delivery roadmap', plan_path)
    concrete_path('delivery unresolved register', register_path)
    concrete_path('next recommended delivery scope', scope_path)
    def leading_value(raw, expected):
        return bool(re.fullmatch(r'`?' + re.escape(expected) + r'`?(?:\s+\([^\n]*\))?', raw))
    def unadopted_note(raw, expected, *, identity_note=False):
        if absent(raw):
            return True
        note = re.fullmatch(r'(?i:none)\s*\(([^\n]*)\)', raw)
        if not note:
            return False
        # Notes may explain the unaccepted state. Explicit identity/path
        # references within them must not contradict the selected authority.
        references = re.findall(r'_hirmos/[^`\s,;<>|\]\)]+', note[1])
        if identity_note:
            ids = re.findall(r'(?i)\bcandidate\s+`?([A-Za-z0-9][A-Za-z0-9._-]*)`?', note[1])
            return not references and (not ids or set(ids)=={expected})
        return not references or references == [expected]
    if not leading_value(value('next recommended delivery'), identity):
        problem(f'{owner}: next recommended delivery does not identify selected candidate {identity}')
    active_id = value('active delivery id')
    active_scope = value('active delivery scope')
    # Explicitly not-yet-active candidate notes are an observed valid form.
    id_is_candidate = leading_value(active_id, identity)
    scope_is_candidate = _md_plain(active_scope) == scope_path
    if not (id_is_candidate or unadopted_note(active_id, identity, identity_note=True)):
        problem(f'{owner}: active delivery ID contradicts selected candidate {identity}')
    if not (scope_is_candidate or unadopted_note(active_scope, scope_path)):
        problem(f'{owner}: active delivery scope contradicts selected candidate {identity}')
    if id_is_candidate != scope_is_candidate:
        problem(f'{owner}: active delivery identity and scope disagree')
    for key in ('active phase','active session scope','session unresolved register'):
        if not absent(value(key)):
            problem(f'{owner}: {key} must be unset before phase/session adoption')
    command = value('next governed command')
    commands = re.findall(r'\bhirmos (?:start|continue|status|close)\b', command)
    next_command = re.match(r'^`?(hirmos (?:start|continue|status|close))`?(?:$|\s+)', command)
    if (not next_command or len(commands) != 1 or next_command[1] != state.get('recommended_next_command')
            or next_command[1] not in state.get('allowed_next_commands', [])):
        problem(f'{owner}: next governed command disagrees with machine recommendation')
    # Corroborate the selection with the actual index and the current ledger
    # authority (when a path is declared there), not arbitrary history/prose.
    plan = project_root / plan_path.removeprefix('_hirmos/')
    if plan.is_file():
        selected = [row for row in _delivery_index_rows(plan.read_text(errors='ignore')) if row[0] == identity]
        if len(selected) != 1 or selected[0][1] != scope_path:
            problem('Delivery Index does not bind one selected candidate scope')
    # Legacy bare active-authority field belongs to the leading record, not
    # to arbitrary append-only history below it.
    leading = re.sub(r'(?m)\A# [^\n]*\n', '', _md_content(ledger), count=1)
    leading = re.split(r'(?m)^#{1,6}[ \t]+', leading, maxsplit=1)[0]
    sources = _md_fields(leading, 'Active authority')
    for header, rows in _owner_tables(ledger, 'Current Continuation Snapshot'):
        for row in rows:
            if (_named_cell(header, row, 'field') or '').casefold() == 'active authority / scope / delivery-phase-unit':
                sources.extend(v for key in ('current value','backing authority / evidence') if (v := _named_cell(header,row,key)))
    ledger_scopes = set(re.findall(r'_hirmos/system/delivery/[A-Za-z0-9][A-Za-z0-9._-]*/DELIVERY_SCOPE\.md', '\n'.join(sources)))
    if ledger_scopes and ledger_scopes != {scope_path}:
        problem('Current Continuation Snapshot / active authority disagrees with selected candidate')
    return problems

def _active_session_baseline_navigation_problems(project_root, state, css):
    """Concordance of the published/prospective Session Baseline navigation.

    This is a navigation check, not an acceptance or implementation gate.
    Ready, published blocked-entry and explicit live completion boundaries
    have real local scope/register sources; EVIDENCE and DESIGN are JIT.
    Archived rows remain historical and cannot replace the current source row.
    """
    ready = (state.get('status') == 'active' and state.get('lifecycle_stage') == 'implementation_readiness'
             and state.get('session_focus') in ('session_baseline', 'phase_session_baseline'))
    # Decision-only phase entry is a published current session, not idle and
    # not a ready baseline. Do not require a material phase or optional Design.
    blocked_entry = (state.get('status') == state.get('lifecycle_stage') == 'blocked'
                     and state.get('session_focus') == 'phase_session_baseline'
                     and state.get('active_phase') is None
                     and state.get('active_authority') == '_hirmos/session/SESSION_SCOPE.md'
                     and (project_root / 'session/SESSION_SCOPE.md').is_file()
                     and (project_root / 'session/unresolved-items.md').is_file())
    # A modern machine envelope with actual current scope/register is still
    # live during completion and prearchive validation. Never substitute the
    # prospective archive or terminal idle pointer for that current action.
    completing = (state.get('status') == 'active'
                  and state.get('lifecycle_stage') in ('implementation_complete', 'close_ready')
                  and state.get('active_authority') == '_hirmos/session/SESSION_SCOPE.md'
                  and (project_root / 'session/SESSION_SCOPE.md').is_file()
                  and (project_root / 'session/unresolved-items.md').is_file())
    if not (ready or blocked_entry or completing):
        return []
    problems = []
    def problem(message):
        problems.append('active session navigation FACT: ' + message)
    scope_path = '_hirmos/session/SESSION_SCOPE.md'
    register_path = '_hirmos/session/unresolved-items.md'
    evidence_path = '_hirmos/session/EVIDENCE.md'
    design_path = '_hirmos/session/DESIGN.md'
    owner = 'Current Governance Context'
    gov = _navigation_fields(_navigation_table(css, owner, ('field', 'value'), problem), owner, problem)
    for key, expected in (('active session scope', scope_path), ('session unresolved register', register_path)):
        if _md_plain(gov.get(key, '')) != expected:
            problem(f'{owner}: {key} must identify {expected}')
    if state.get('active_phase') and _md_plain(gov.get('active phase', '')) != state['active_phase']:
        problem(f'{owner}: active phase disagrees with adopted phase {state["active_phase"]}')
    if blocked_entry and not re.fullmatch(r'(?i)(?:none|n/?a|not[_ ]applicable|[-—–])', _md_plain(gov.get('active phase', ''))):
        problem(f'{owner}: active phase must be unset before phase adoption')
    command = gov.get('next governed command', '')
    commands = re.findall(r'\bhirmos (?:start|continue|status|close)\b', command)
    next_command = re.match(r'^`?(hirmos (?:start|continue|status|close))`?(?:$|\s+)', command)
    if (not next_command or len(commands) != 1 or next_command[1] != state.get('recommended_next_command')
            or next_command[1] not in state.get('allowed_next_commands', [])):
        problem(f'{owner}: next governed command disagrees with machine recommendation')

    owner = 'Source Artifact Index'
    rows = _navigation_table(css, owner, ('source path', 'status'), problem,
        aliases={'source artifact': 'source path', 'current pointer status': 'status', 'source class': 'class'})
    kinds = {scope_path: 'session authorities', evidence_path: 'evidence sources', design_path: 'design sources'}
    expected = {path: kind for path, kind in kinds.items()
                if path == scope_path or (project_root / path.removeprefix('_hirmos/')).is_file()}
    # Both observed Class / ID / name tables and the earlier path / Owns
    # catalogue are navigation representations. Status describes the current
    # pointer, not whether the baseline has been accepted by the user.
    current_statuses = {'active', 'current', 'proposed', 'under_baseline_review', 'ready_for_baseline_review'}
    if blocked_entry:
        current_statuses.add('blocked')
    if _l832z_scope_has_accepted_baseline(_read_optional_text(project_root / 'session/SESSION_SCOPE.md')):
        current_statuses.add('accepted')
    current = {path: 0 for path in expected}
    sid = state.get('session_id')
    for row in rows:
        kind = _md_plain(row.get('class', '')).casefold()
        status = _md_plain(row['status']).casefold().replace('-', '_').replace(' ', '_')
        identity = _md_plain(row.get('id / name', ''))
        path_list = _navigation_local_paths(row['source path'])
        paths = set(path_list)
        active_paths = paths & kinds.keys()
        # A prior accepted scope or archived evidence is a valid historical
        # source. It is not the current session source, even if a path is real.
        if kind in kinds.values():
            target = next(p for p, k in kinds.items() if k == kind)
            archived = bool(paths) and all(p.startswith('_hirmos/system/history/sessions/') for p in paths)
            # Do not reject other material evidence sources (e.g. parent
            # delivery or ledger evidence). An explicit absence of the current
            # source is contradictory once that source actually exists.
            if target in expected and not paths and (not identity or identity == sid or identity.casefold() == 'none'):
                problem(f'{owner}: {kind} row does not identify {target}')
            if archived and (status in current_statuses - {'accepted'} or identity == sid):
                problem(f'{owner}: archived {kind} row cannot identify the current session')
        for path in active_paths:
            # A session scope may also be indexed as a requirement/design
            # source. Only count its session-authority row (or path catalogue).
            kind_matches = not kind or kind == kinds[path]
            if not kind_matches:
                # A scope may legitimately be a requirement/design source as
                # well; a separate actual Design/evidence file must not be
                # disguised under the wrong class to bypass its owning row.
                if path == design_path:
                    problem(f'{owner}: {path} is indexed under the wrong source class')
                continue
            if path == design_path and paths != {path}:
                problem(f'{owner}: {path} must be a distinct current source pointer')
                continue
            if path_list.count(path) != 1:
                problem(f'{owner}: {path} is repeated within one pointer row')
                continue
            f = project_root / path.removeprefix('_hirmos/')
            if path not in expected or not f.is_file() or f.resolve() != f.absolute():
                problem(f'{owner}: missing or invalid local source {path}')
                continue
            if status not in current_statuses:
                problem(f'{owner}: {path} has non-current pointer status {row["status"]!r}')
                continue
            if 'id / name' in row and identity != sid:
                problem(f'{owner}: {path} identity disagrees with active session {sid}')
                continue
            if any(p.startswith('_hirmos/system/history/sessions/') for p in paths):
                problem(f'{owner}: {path} mixes current and archived authority in one pointer row')
                continue
            current[path] += 1
    for path, count in current.items():
        if count != 1:
            problem(f'{owner}: requires one current source row for {path}; found {count}')
    return problems

# Active scaffold must remain minimal in idle state: no empty future optional active artifacts.
_session_root = root / 'session'
_state_obj = json.loads((_session_root / 'SESSION_STATE.json').read_text()) if (_session_root / 'SESSION_STATE.json').exists() else {}
if _state_obj.get('status') == 'idle':
    for _rel in ['SESSION_SCOPE.md', 'SESSION_LEDGER.md', 'EVIDENCE.md', 'unresolved-items.md', 'REQUIREMENTS.md', 'DESIGN.md']:
        if (_session_root / _rel).exists():
            fail(f'PROD-L8.32L idle scaffold must not pre-create optional active artifact: session/{_rel}')
    _iu_files = list((_session_root / 'implementation-units').glob('IU-*.md')) if (_session_root / 'implementation-units').exists() else []
    if _iu_files:
        fail('PROD-L8.32L idle scaffold must not pre-create implementation-unit files')

for _finding in _idle_navigation_problems(root, _state_obj, (root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md').read_text(errors='ignore')):
    fail(_finding)

for _finding in _active_delivery_baseline_navigation_problems(
        root, _state_obj, _read_optional_text(root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md'),
        _read_optional_text(_session_root / 'SESSION_LEDGER.md')):
    fail(_finding)

for _finding in _active_session_baseline_navigation_problems(
        root, _state_obj, _read_optional_text(root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md')):
    fail(_finding)

print('PASS: HIRMOS PROD-L8.32L just-in-time artifact creation and derived pointer indexes static/runtime check')


# PROD-L8.32D session-scope / IU authority boundary compression
l832d_required = {
    'core/templates/session/SESSION_SCOPE.md': [
        'Implementation Boundary and IU Planning Pointers',
        'SESSION_SCOPE may contain only compact IU planning pointers',
        'must not contain full IU contracts',
        'Full IU authority belongs in `_hirmos/session/implementation-units/IU-xx.md`',
    ],
    'core/templates/session/implementation-units/IU.md': [
        'Canonical owner: implementation-unit contract',
        'Full IU authority lives here, not in `SESSION_SCOPE.md`',
    ],
    'core/commands/start.md': ['PROD-L8.32D Session Scope / IU Boundary', 'planned IU IDs, one-line objectives, covered scope item IDs'],
    'core/commands/continue.md': ['PROD-L8.32D IU Authority Boundary Continuation Rule', 'not an implementation plan, not a sealed contract'],
    'core/protocol/VALIDATION_AND_EVIDENCE.md': ['PROD-L8.32D Scope/IU Boundary Validation', 'use `SESSION_SCOPE.md` as IU authority'],
    'core/protocol/SESSION_ARTIFACTS.md': ['PROD-L8.32D Session Scope / IU Ownership Boundary', '`implementation-units/IU-xx.md` owns IU contract'],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': ['PROD-L8.32D Session Scope / IU Authority Boundary', 'Full IU contract authority exists only'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['PROD-L8.32D Execution Authority Boundary', 'must not start from a `SESSION_SCOPE.md` IU table'],
}
for rel, phrases in l832d_required.items():
    body = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase not in body:
            fail(f'PROD-L8.32D {rel} missing scope/IU boundary phrase: {phrase}')

_SCOPE_IU_FORBIDDEN_PATTERNS = [
    r'(?im)^\s*Contract status\s*:',
    r'(?im)^\s*Execution status\s*:',
    r'(?im)^\s*Review status\s*:',
    r'(?im)^\s*Contract sealed before material edits\s*:',
    r'(?im)^\s*LLM Write Permission\s*:',
    r'(?im)^\s*##\s*Binary Acceptance Criteria\s*$',
    r'(?im)^\s*##\s*Pre-Execution Checks\s*$',
    r'(?im)^\s*##\s*Execution Record\s*$',
    r'(?im)^\s*##\s*Unit Review\s*$',
]
for session_dir in _generated_session_dirs():
    scope_path = session_dir / 'SESSION_SCOPE.md'
    if not scope_path.exists():
        continue
    scope_body = scope_path.read_text(errors='ignore')
    for pat in _SCOPE_IU_FORBIDDEN_PATTERNS:
        if re.search(pat, scope_body):
            fail(f'PROD-L8.32D SESSION_SCOPE contains IU-contract authority detail forbidden outside IU files: {scope_path.relative_to(root)}')
    if re.search(r'(?is)\|\s*IU-\d+\s*\|.*?(Binary Acceptance|Pre-Execution|Contract status|Execution status|Review status|Files / Artifacts Changed)', scope_body):
        fail(f'PROD-L8.32D SESSION_SCOPE contains detailed IU table instead of compact pointers: {scope_path.relative_to(root)}')
print('PASS: HIRMOS PROD-L8.32D session-scope / IU authority boundary compression static/runtime check')


# PROD-L8.32F evidence and current-state pointer compression
l832f_required = {
    'core/templates/session/EVIDENCE.md': [
        'compact source authority for material command, runtime, provider, production-shaped engineering, claim reconciliation, review-gate, and close/archive evidence',
        'Do not duplicate scope, IU contracts, session ledger events, delivery posture, or accepted-state summaries',
        'Claim Reconciliation Summary',
        'Evidence Claim Reconciliation Freshness',
        'PROD-L8.21 Acceptance Evidence Semantics',
        'PROD-L8.22 Review Gate Evidence',
    ],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': [
        'pointer-complete, not content-complete',
        'must not duplicate delivery scope, phase scope, session scope, requirements, design, implementation, evidence detail',
        'Work History Ledger',
        'Source Artifact Index',
        'Evidence State',
        'pointer-complete, not evidence-complete',
        'Generated-Run Pointer Concordance Gate',
    ],
}
for rel, phrases in l832f_required.items():
    body = (root / rel).read_text(errors='ignore')
    for phrase in phrases:
        if phrase.lower() not in body.lower():
            fail(f'PROD-L8.32F {rel} missing evidence/current-state compression phrase: {phrase}')

css_template = (root / 'core/templates/system/CURRENT_SYSTEM_STATE.md').read_text(errors='ignore')
if len(css_template.splitlines()) > 380:
    fail('PROD-L8.32F CURRENT_SYSTEM_STATE template remains too large for pointer-compression target (>380 lines)')
print('PASS: HIRMOS PROD-L8.32F evidence and current-state pointer compression static check')

# Finder metadata is advisory in projects. Release archive verification
# independently rejects it before extraction.
_project_root = root.parent if root.name == '_hirmos' else root
_excluded_artifact_parts = {'.git', 'node_modules', '.next', 'dist', 'build'}
for _directory, _subdirs, _files in os.walk(_project_root):
    _metadata = next((name for name in ('.DS_Store', '__MACOSX') if name in _subdirs or name in _files), None)
    if _metadata is not None:
        _location = (Path(_directory) / _metadata).relative_to(_project_root)
        print(f'NOTICE: Finder metadata present: {_location}. Exclude it from packages.')
        break
    _subdirs[:] = [name for name in _subdirs if name not in _excluded_artifact_parts]

if VALIDATION_ERRORS:
    print(f'FAIL: HIRMOS validation reported {len(VALIDATION_ERRORS)} failure(s)')
    sys.exit(1)
if VALIDATION_NOTICES:
    print(f'NOTICE: {len(VALIDATION_NOTICES)} recorded-deviation notice(s) above; those archives are immutable evidence and are not qualified as clean by this run')


# PROD-L8.32I IU planning / execution boundary restoration
_l832i_required = {
    'core/commands/start.md': ['IU Planning', 'not implementation or IU execution', 'Baseline acceptance authorizes IU planning/materialization only'],
    'core/commands/continue.md': ['IU Planning / IU Execution boundary', 'IU_PLANNING_COMPLETE', 'IU_EXECUTION_AUTHORIZED', 'must not edit project files or execute IUs in the same continuation'],
    'core/commands/continue.md': ['IU Planning / IU Execution boundary', 'IU_PLANNING_COMPLETE', 'IU_EXECUTION_AUTHORIZED'],
    'core/templates/checkpoints/SESSION_BASELINE_CHECKPOINT_OUTPUT.md': ['next step is IU Planning only', 'IU Plan — Review or Change', 'will not edit project files or begin IU execution until you later accept the IU plan'],
    'core/templates/checkpoints/IU_PLAN_CHECKPOINT_OUTPUT.md': ['IU Plan — Review or Change', 'IU execution has not started', 'Accept IU plan and begin IU execution'],
    'core/templates/session/SESSION_LEDGER.md': ['IU Planning / IU Execution Boundary Record', 'IU_PLANNING_COMPLETE', 'IU_EXECUTION_AUTHORIZED'],
    'extensions/implementation-agent/capabilities/implementation-unit-planning/entrypoints/default.md': ['IU Plan — Review or Change', 'must not edit project files or start IU execution in the same continuation'],
    'extensions/implementation-agent/capabilities/implementation-execution/entrypoints/default.md': ['IU_EXECUTION_AUTHORIZED', 'Implementation execution must not start after `hirmos continue "Accept session baseline"`'],
}
for _rel, _phrases in _l832i_required.items():
    _body = (root / _rel).read_text()
    for _phrase in _phrases:
        if _phrase not in _body:
            print(f'FAIL: PROD-L8.32I surface {_rel} missing phrase: {_phrase}')
            sys.exit(1)
print('PASS: HIRMOS PROD-L8.32I IU planning / execution boundary restoration static check')

# PROD-L8.32O shared capability controls and gate marker map consolidation
_l832o_shared = root / 'core/authority/SHARED_CAPABILITY_CONTROLS.md'
if not _l832o_shared.exists():
    print('FAIL: PROD-L8.32O missing shared capability controls authority file')
    sys.exit(1)
_l832o_shared_body = _l832o_shared.read_text(errors='ignore')
for _phrase in ['Required behavior baseline', 'Canonical interaction posture visibility', 'Unresolved-item producer obligation', 'Runtime integration responsibilities']:
    if _phrase not in _l832o_shared_body:
        print(f'FAIL: PROD-L8.32O shared capability controls missing phrase: {_phrase}')
        sys.exit(1)
_l832o_entrypoint_refs = 0
for _entrypoint in (root / 'extensions').glob('**/entrypoints/default.md'):
    _body = _entrypoint.read_text(errors='ignore')
    if 'SHARED_CAPABILITY_CONTROLS.md' in _body:
        _l832o_entrypoint_refs += 1
    if '## Required behavior' in _body and 'capabilities' in str(_entrypoint) and 'SHARED_CAPABILITY_CONTROLS.md' not in _body:
        print(f'FAIL: PROD-L8.32O capability entrypoint missing shared controls reference: {_entrypoint.relative_to(root)}')
        sys.exit(1)
if _l832o_entrypoint_refs < 15:
    print(f'FAIL: PROD-L8.32O expected broad shared-control adoption; found only {_l832o_entrypoint_refs} entrypoint refs')
    sys.exit(1)
_l832o_ledger = (root / 'core/templates/session/SESSION_LEDGER.md').read_text(errors='ignore')
for _phrase in ['Gate Marker Map', 'PROD-L8.19', 'PROD-L8.21', 'PROD-L8.23', 'PROD-L8.24', 'PROD-L8.30A', 'PROD-L8.31', 'PROD-L8.32K', 'PROD-L8.32L']:
    if _phrase not in _l832o_ledger:
        print(f'FAIL: PROD-L8.32O SESSION_LEDGER.md gate marker map missing phrase: {_phrase}')
        sys.exit(1)
print('PASS: HIRMOS PROD-L8.32O shared capability controls and gate marker map static check')


# PROD-L8.32Q delivery completion concordance simplification and archive-state semantics
_l832q_required = {
    'core/templates/system/delivery/DELIVERY_SCOPE.md': [
        'PROD-L8.32Q Delivery Completion Concordance Simplification',
        'Authority status:',
        'Requirement rows must not maintain close-time',
    ],
    'core/templates/system/delivery/phases/PHASE.md': [
        'PROD-L8.32Q Parent Delivery Status Simplification',
        'Parent delivery status source: derived',
    ],
    'core/templates/system/delivery/DELIVERY_PLAN.md': [
        'PROD-L8.32Q Delivery Status Log Removal',
        'must not contain a narrative `Delivery Status Update Log`',
    ],
    'core/templates/system/CURRENT_SYSTEM_STATE.md': [
        'PROD-L8.32Q Accepted-State Concordance Simplification',
        'must not require duplicated delivery status logs',
    ],
    'core/templates/session/SESSION_LEDGER.md': [
        'PROD-L8.32Q Archive-State Semantics',
        'Archived Session State Concordance',
        'PRE_CLOSE_SESSION_STATE.json',
    ],
    'core/templates/session/implementation-units/IU.md': [
        'Close Evidence Contribution',
        'before close-time external or user-environment verification',
    ],
    'tools/derive_pointer_indexes.py': [
        'delivery_concordance',
        'derived_completion_signals',
        'conflicts',
    ],
    'tools/test_l832q_delivery_concordance.py': [
        'test_delivery_scope_active_conflict_fails',
        'test_delivery_status_update_log_fails',
        'test_pre_close_archive_concordance_label_passes',
    ],
}
for _rel, _phrases in _l832q_required.items():
    _p = root / _rel
    if not _p.exists():
        print(f'FAIL: PROD-L8.32Q missing delivery concordance surface: {_rel}')
        sys.exit(1)
    _body = _p.read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            print(f'FAIL: PROD-L8.32Q {_rel} missing phrase: {_phrase}')
            sys.exit(1)

# Static guard: framework templates should no longer require narrative Delivery Status Update Log.
for _rel in ['core/templates/system/delivery/DELIVERY_PLAN.md', 'core/templates/system/CURRENT_SYSTEM_STATE.md', 'system/accepted-state/CURRENT_SYSTEM_STATE.md']:
    _body = (root / _rel).read_text(errors='ignore')
    if re.search(r'(?m)^##\s*Delivery Status Update Log\b', _body, re.I):
        print(f'FAIL: PROD-L8.32Q {_rel} still contains narrative Delivery Status Update Log heading')
        sys.exit(1)


_delivery_root = root / 'system/delivery'
if _delivery_root.exists():
    _plan_txt = (_delivery_root / 'DELIVERY_PLAN.md').read_text(errors='ignore') if (_delivery_root / 'DELIVERY_PLAN.md').exists() else ''
    _roadmap_problems = _delivery_roadmap_problems(root, _plan_txt)
    if _roadmap_problems:
        for _problem in _roadmap_problems:
            print('FAIL: project delivery roadmap: ' + _problem)
        sys.exit(1)
    if re.search(r'(?m)^##\s*Delivery Status Update Log\b', _plan_txt, re.I):
        print('FAIL: PROD-L8.32Q generated DELIVERY_PLAN.md recreates narrative Delivery Status Update Log')
        sys.exit(1)
    for _scope in _delivery_root.glob('*/DELIVERY_SCOPE.md'):
        _delivery_id = _scope.parent.name
        _scope_txt = _scope.read_text(errors='ignore')
        _complete = bool(_delivery_completion_signals(_scope_txt, _plan_txt, _delivery_id)[0])
        if _complete and re.search(r'(?m)^Status\s*:\s*ACTIVE\b', _scope_txt, re.I):
            print(f'FAIL: PROD-L8.32Q delivery completion conflict: {_scope.relative_to(root)} keeps Status: ACTIVE while completion is derived elsewhere')
            sys.exit(1)
        if _complete and _delivery_has_proposed_requirement_rows(_scope_txt):
            print(f'FAIL: PROD-L8.32Q completed delivery scope preserves PROPOSED requirement/status rows: {_scope.relative_to(root)}')
            sys.exit(1)
        if _complete:
            for _phase in (_scope.parent / 'phases').glob('PHASE-*.md'):
                if re.search(r'Parent delivery status\s*:\s*ACTIVE\b', _phase.read_text(errors='ignore'), re.I):
                    print(f'FAIL: PROD-L8.32Q phase mirrors stale parent delivery ACTIVE after completion: {_phase.relative_to(root)}')
                    sys.exit(1)

_history = root / 'system/history/sessions'
if _history.exists():
    for _ledger in _history.glob('*/SESSION_LEDGER.md'):
        _txt = _ledger.read_text(errors='ignore')
        _state_txt = (_ledger.parent / 'SESSION_STATE.json').read_text(errors='ignore') if (_ledger.parent / 'SESSION_STATE.json').exists() else ''
        _archived = re.search(r'"status"\s*:\s*"?(archived|closed)', _state_txt, re.I) or re.search(r'archived|closed', _txt[:1200], re.I)
        if _archived and re.search(r'##\s*Machine Command State Concordance\b', _txt, re.I) and re.search(r'\b(active|implementation_complete|hirmos close)\b', _txt, re.I):
            if not re.search(r'Pre-Close Machine Command State Concordance|PRE_CLOSE_SESSION_STATE\.json|pre-close', _txt, re.I):
                print(f'FAIL: PROD-L8.32Q archived ledger has current-looking active machine concordance without pre-close label: {_ledger.relative_to(root)}')
                sys.exit(1)

print('PASS: HIRMOS PROD-L8.32Q delivery completion concordance simplification and archive-state semantics static/runtime check')


# PROD-L8.32R installed-project fixture isolation and residual status hygiene
_l832r_required = {
    'core/templates/system/delivery/DELIVERY_PLAN.md': [
        'PROD-L8.32R Roadmap Status Derivation',
        'must not maintain a writable top-level `Roadmap status:` field',
    ],
    'core/templates/system/delivery/phases/PHASE.md': [
        'PROD-L8.32R Parent Delivery Posture Derivation',
        'must not contain writable `Parent delivery status:` fields',
    ],
    'tools/test_l832q_delivery_concordance.py': [
        'Fixture isolation',
        'Remove live generated project state',
    ],
    'tools/derive_pointer_indexes.py': [
        'roadmap_status',
        'Roadmap status',
    ],
    'tools/test_l832r_installed_fixture_hygiene.py': [
        'test_q_fixture_isolation_inside_installed_project_passes',
        'test_roadmap_status_field_fails',
        'test_finder_metadata_is_advisory',
    ],
}
for _rel, _phrases in _l832r_required.items():
    _p = root / _rel
    if not _p.exists():
        print(f'FAIL: PROD-L8.32R missing residual-status hygiene surface: {_rel}')
        sys.exit(1)
    _body = _p.read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            print(f'FAIL: PROD-L8.32R {_rel} missing phrase: {_phrase}')
            sys.exit(1)

# Runtime/status surfaces must use pointer-index language, not the old ledger label.
for _rel in [
    'core/commands/start.md',
    'core/commands/continue.md',
    'core/commands/status.md',
    'core/commands/close.md',
    'core/templates/system/CURRENT_SYSTEM_STATE.md',
]:
    _body = (root / _rel).read_text(errors='ignore')
    if 'Phase Progress Ledger' in _body:
        print(f'FAIL: PROD-L8.32R {_rel} still uses Phase Progress Ledger wording instead of Phase Progress Pointer Index')
        sys.exit(1)

# Preserve the actual obsolete generated-section guard, not the vocabulary ban
# on descriptions of previous project/history formats.
if re.search(r'(?m)^##\s*Phase Progress Ledger\b', _md_content((root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md').read_text(errors='ignore')), re.I):
    fail('PROD-L8.32R generated CURRENT_SYSTEM_STATE.md recreates narrative Phase Progress Ledger heading')

# Framework templates must not expose top-level writable roadmap lifecycle status fields.
for _rel in ['core/templates/system/delivery/DELIVERY_PLAN.md']:
    _body = (root / _rel).read_text(errors='ignore')
    if re.search(r'(?m)^Roadmap status\s*:', _body):
        print(f'FAIL: PROD-L8.32R {_rel} still contains writable Roadmap status field')
        sys.exit(1)

_delivery_complete_anywhere = False
if _delivery_root.exists():
    _plan_txt = (_delivery_root / 'DELIVERY_PLAN.md').read_text(errors='ignore') if (_delivery_root / 'DELIVERY_PLAN.md').exists() else ''
    if re.search(r'(?m)^Roadmap status\s*:', _plan_txt, re.I):
        print('FAIL: PROD-L8.32R generated DELIVERY_PLAN.md recreates top-level Roadmap status field; roadmap posture must be derived')
        sys.exit(1)
    if re.search(r'(?m)^##\s*Phase Progress Ledger\b', _plan_txt, re.I):
        print('FAIL: PROD-L8.32R generated DELIVERY_PLAN.md recreates Phase Progress Ledger heading')
        sys.exit(1)
    for _scope in _delivery_root.glob('*/DELIVERY_SCOPE.md'):
        _delivery_id = _scope.parent.name
        _scope_txt = _scope.read_text(errors='ignore')
        _complete = bool(_delivery_completion_signals(_scope_txt, _plan_txt, _delivery_id)[0])
        _delivery_complete_anywhere = _delivery_complete_anywhere or _complete
        for _phase in (_scope.parent / 'phases').glob('PHASE-*.md'):
            _phase_txt = _phase.read_text(errors='ignore')
            if re.search(r'(?m)^Parent delivery status\s*:', _phase_txt, re.I):
                print(f'FAIL: PROD-L8.32R phase contains writable Parent delivery status field; use derived source pointer instead: {_phase.relative_to(root)}')
                sys.exit(1)
            if re.search(r'(?m)^##\s*Phase Progress Ledger\b', _phase_txt, re.I):
                print(f'FAIL: PROD-L8.32R phase recreates narrative Phase Progress Ledger; use Phase Progress Pointer Index: {_phase.relative_to(root)}')
                sys.exit(1)

_readme = _project_root / 'README.md'
if _delivery_complete_anywhere and _readme.exists():
    _readme_txt = _readme.read_text(errors='ignore')
    if re.search(r'bootstrapped with\s+create-next-app|create-next-app', _readme_txt, re.I):
        print('FAIL: PROD-L8.32R completed generated project still has create-next-app boilerplate README; close must produce a project handoff README or mark README cleanup unresolved')
        sys.exit(1)

print('PASS: HIRMOS PROD-L8.32R installed-project fixture isolation and residual status hygiene static/runtime check')


# PROD-L8.32S runtime command surface unification
_l832s_required = {
    'core/commands/README.md': [
        '## Runtime Command Surface Unification',
        'single compact runtime command surface',
        'former `_hirmos/core/runtime/*.packet.md` layer is removed',
    ],
    'core/commands/start.md': [
        'Status: compact command authority.',
        'PROD-L8.32S Runtime Command Surface Unification',
        'read this command file first',
    ],
    'core/commands/continue.md': [
        'Status: compact command authority.',
        'PROD-L8.32S Runtime Command Surface Unification',
        'read this command file first',
        'IU_EXECUTION_AUTHORIZED',
    ],
    'core/commands/status.md': [
        'Status: compact command authority.',
        'PROD-L8.32S Runtime Command Surface Unification',
        'read this command file first',
    ],
    'core/commands/close.md': [
        'Status: compact command authority.',
        'PROD-L8.32S Runtime Command Surface Unification',
        'read this command file first',
        'active gate validator result recorded before the claim',
    ],
    'tools/test_l832s_command_surface_unification.py': [
        'Focused fixtures for PROD-L8.32S runtime command surface unification',
        'test_runtime_directory_removed',
        'test_no_active_packet_references',
    ],
    'tools/fixtures/README.md': [
        '## Runtime Command Surface Unification Fixtures',
        'canonical compact command runtime authority',
    ],
}
for _rel, _phrases in _l832s_required.items():
    _p = root / _rel
    if not _p.exists():
        print(f'FAIL: PROD-L8.32S missing command surface: {_rel}')
        sys.exit(1)
    _body = _p.read_text(errors='ignore')
    for _phrase in _phrases:
        if _phrase.lower() not in _body.lower():
            print(f'FAIL: PROD-L8.32S {_rel} missing phrase: {_phrase}')
            sys.exit(1)

if (root / 'core/runtime').exists():
    print('FAIL: PROD-L8.32S obsolete core/runtime directory still exists')
    sys.exit(1)

for _rel in ['core/commands/start.md', 'core/commands/continue.md', 'core/commands/status.md', 'core/commands/close.md']:
    _body = (root / _rel).read_text(errors='ignore')
    for _forbidden in ['Primary runtime surface:', 'Do not use this slim command file as a substitute for the packet', 'Runtime Packet:']:
        if _forbidden in _body:
            print(f'FAIL: PROD-L8.32S {_rel} retained obsolete packet-wrapper wording: {_forbidden}')
            sys.exit(1)

for _path in _framework_files():
    if not _path.is_file():
        continue
    try:
        _body = _path.read_text(errors='ignore')
    except UnicodeDecodeError:
        continue
    _rel = _path.relative_to(root).as_posix()
    if _rel.startswith('core/commands/'):
        continue
    if _rel in {'CHANGELOG.md', 'UPGRADE_GUIDE.md', 'tools/validate.py', 'tools/test_l832s_command_surface_unification.py'}:
        continue
    for _token in ['_hirmos/core/runtime/', 'core/runtime/', '.packet.md']:
        if _token in _body:
            print(f'FAIL: PROD-L8.32S obsolete runtime packet reference in {_rel}: {_token}')
            sys.exit(1)

print('PASS: HIRMOS PROD-L8.32S runtime command surface unification static/runtime check')

if _CHECK_COMPLETION_CANDIDATE:
    print('NOTICE: Completion candidate checks passed. Completion still requires the recorded result and governing authority.')
