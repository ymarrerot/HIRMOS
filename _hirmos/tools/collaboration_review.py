"""Prepare and check a capability collaboration request without running a worker."""

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path, PurePosixPath
import sys

# Import the same installed reader as the ordinary validator, even under -I.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from governance_records import (
    _baseline_acceptance_pass, _baseline_gate_problem, _continuation_register,
    _evaluate_iu_execution_gate, _iu_files, _iu_pass_citations,
    _iu_pass_result_conflict, _lightweight_pre_edit_problem, _lightweight_scope_problem,
    _is_placeholder, _leading_status, _md_content, _md_fields, _md_plain,
    _md_section_records, _pass_register_problem, _pre_edit_timestamp,
    _start_gate_problem, _start_gate_rows, _unresolved_boundary_problems,
    _delivery_unresolved_problems, _current_prospective_iu,
)
sys.path.pop(0)


def object_value(value, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    return value


def required_text(record, field):
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing or invalid {field}")
    return value


def input_manifest(project, paths):
    if not isinstance(paths, list) or not paths or not all(isinstance(p, str) for p in paths):
        raise ValueError("inputs must be a nonempty list of project-relative paths")
    if len(set(paths)) != len(paths):
        raise ValueError("duplicate review input")
    project = project.resolve(strict=True)
    manifest = []
    for name in sorted(paths):
        relative = PurePosixPath(name)
        if (relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name
                or not relative.parts or "\\" in name):
            raise ValueError(f"invalid review input path: {name}")
        source = project.joinpath(*relative.parts)
        resolved = source.resolve(strict=True)
        # The reviewed name and the original path must identify the same regular file.
        if resolved != source or not resolved.is_file():
            raise ValueError(f"review input must be a regular file without symlinks: {name}")
        manifest.append({"path": name, "sha256": hashlib.sha256(source.read_bytes()).hexdigest()})
    return manifest


def request_digest(request):
    return hashlib.sha256(json.dumps(request, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def isolated_authority(project, event, paths):
    """Procedural, prospective admission for the version-1 isolated candidate.

    The Runner still owns the normal lifecycle/pre-edit validator and IU ordering.
    These checks do not establish human-origin provenance.
    """
    session = project / "_hirmos/session"
    state = load_object(session / "SESSION_STATE.json")
    if (state.get("status") != "active" or state.get("lifecycle_stage") != "implementation"
            or state.get("session_focus") == "delivery_baseline"
            or state.get("pending_correction") is not False or state.get("blocking_reason") is not None
            or type(state.get("continuation_pass")) is not int or state["continuation_pass"] < 1
            or event.get("session_id") != state.get("session_id")
            or type(event.get("continuation_pass")) is not int
            or event["continuation_pass"] != state["continuation_pass"]):
        raise ValueError("isolated implementation requires current active implementation authority")
    scope = _md_content((session / "SESSION_SCOPE.md").read_text(encoding="utf-8"))
    ledger = _md_content((session / "SESSION_LEDGER.md").read_text(encoding="utf-8"))
    register_path = "_hirmos/session/unresolved-items.md"
    if register_path not in paths:
        raise ValueError("missing bound current unresolved register")
    unresolved = (project / register_path).read_text(encoding="utf-8")
    problems = _unresolved_boundary_problems(unresolved, ledger, scope, state, assignment=event.get("authority"))
    problems.extend(_delivery_unresolved_problems(project, state, scope, ledger, unresolved, bound_inputs=paths))
    if problems:
        raise ValueError("unresolved-items active boundary: " + "; ".join(problems))
    number = state["continuation_pass"]
    def fields(body, field):
        return [_md_plain(value) for value in _md_fields(_md_content(body), field)]
    register, problems = _continuation_register(ledger)
    problem = _pass_register_problem(register, problems, number)
    if problem:
        raise ValueError("Continuation Pass Register: " + problem)
    decision, problem = _baseline_acceptance_pass(scope, ledger, register, number)
    if problem or _iu_pass_result_conflict(decision["raw"]) in ("DECLINED", "REJECTED", "DENIED"):
        raise ValueError(problem or "recorded baseline refusal")
    # Isolated admission still requires both explicit canonical gates, even
    # where ordinary validation accepts an older solo representation.
    for problem in (_baseline_gate_problem(ledger, True), _start_gate_problem(ledger, "PRE_MATERIAL_EDIT_GATE")):
        if problem:
            raise ValueError(problem)
    for header, cells in _start_gate_rows(ledger, "PRE_MATERIAL_EDIT_GATE"):
        if _iu_pass_citations(" ".join(cells)) - {number}:
            raise ValueError("PRE_MATERIAL_EDIT_GATE cites a different Continue pass")
    authority = required_text(event, "authority")
    if fields(scope, "Session ID") != [state["session_id"]]:
        raise ValueError("scope does not identify the active session")
    lightweight = authority == "_hirmos/session/SESSION_SCOPE.md"
    current = register[-1]
    accepted_types = {"INITIAL_IMPLEMENTATION", "SCOPE_AMENDMENT", "CORRECTIVE_PASS"}
    accepted_types.add("ACCEPTANCE_ONLY" if lightweight else "IU_EXECUTION_AUTHORIZATION")
    if (current["number"] != number or current["type_declined"] or not set(current["types"]) & accepted_types
            or _iu_pass_result_conflict(current["raw"]) in ("DECLINED", "REJECTED", "DENIED", "unrecorded")):
        raise ValueError("current continuation does not support isolated implementation")
    if re.fullmatch(r"_hirmos/session/implementation-units/IU-[0-9]+\.md", authority):
        # Bind all units read by the same ordinary IU gate evaluator. No
        # additional filesystem discovery or unbound contract authority.
        units = _iu_files(session)
        if not {p.relative_to(project).as_posix() for p in units} <= set(paths):
            raise ValueError("missing bound IU plan inputs")
        gate = _evaluate_iu_execution_gate(session, ledger, register)
        if not gate["authorized"]:
            raise ValueError("IU execution authority: " + ("; ".join(gate["structure_problems"] + gate["evidence_problems"]) or "not authorized"))
        if _current_prospective_iu(ledger, number) != authority.rsplit('/', 1)[-1].removesuffix('.md'):
            raise ValueError("isolated IU target does not match the current prospective unit authority")
        unit = (project / authority).read_text(encoding="utf-8")
        if fields(unit, "Contract status") != ["SEALED"]:
            raise ValueError("implementation unit is not sealed")
    elif lightweight:
        if (fields(scope, "IU mode / IU planned") != ["LIGHTWEIGHT_NO_IU"]
                or fields(scope, "Planned IU count") != ["0"]
                or fields(scope, "IU required/requested decision") != ["NOT_REQUIRED"]
                or fields(scope, "IU plan status") != ["NOT_APPLICABLE"]
                or fields(scope, "Material project/source edit authorization") != ["AUTHORIZED_WITHOUT_IU"]
                or fields(scope, "Session ID") != [state["session_id"]]
                or _iu_files(session)):
            raise ValueError("lightweight candidate requires explicit accepted no-IU scope and zero IU files")
        rationale = fields(scope, "No-IU rationale, if applicable")
        if len(rationale) != 1 or _is_placeholder(rationale[0], or_negative=True) or rationale[0].upper() == "NOT_APPLICABLE":
            raise ValueError("lightweight candidate requires a recorded no-IU rationale")
    else:
        raise ValueError("isolated candidate requires sealed IU or explicit lightweight scope authority")
    # The prospective record is still a single current, top-level owner;
    # the shared section reader excludes examples and handles heading notes.
    lines = ledger.splitlines()
    rows = [(index, body) for index, suffix, body in _md_section_records(ledger, "Pre-Material-Edit Ledger Row")
            if re.fullmatch(rf"\s*(?:[—–-]\s*Pass {number}|\(Pass {number}\))\s*", suffix, re.I)]
    if len(rows) != 1 or not re.match(r"^##[ \t]", lines[rows[0][0]]):
        raise ValueError("no current prospective implementation authorization record")
    _, record = rows[0]
    expected = "LIGHTWEIGHT_NO_IU" if lightweight else "IMPLEMENTATION_AUTHORIZED"
    if (fields(record, "Session ID") != [state["session_id"]]
            or fields(record, "Continue pass") != [str(number)]
            or fields(record, "Authorization decision") != [expected]
            or fields(record, "Material implementation started") != ["NO"]
            or fields(record, "First material-edit command/event") != ["NOT_STARTED"]
            or fields(record, "Retrospective checkpoint or IU expansion") != ["NO"]
            or fields(record, "Retrospective sealed-contract mutation") not in ([], ["NO"])
            or not _pre_edit_timestamp(fields(record, "Timestamp") + fields(record, "Recorded at"))):
        raise ValueError("no current prospective implementation authorization record")
    if lightweight:
        source = fields(record, "Source authority")
        if len(source) != 1 or (problem := _lightweight_scope_problem(scope, source[0], ledger, register, number)):
            raise ValueError("lightweight candidate lacks current prospective no-IU edit authority" + (": " + problem if len(source) == 1 else ""))
        # If the Runner has recorded its normal execution entry, the ordinary
        # chronology check must agree; this helper never starts an edit.
        if _md_section_records(ledger, "Material Edit Start Record") and any(
                "AUTHORIZED_EXECUTION_ENTRY" in fields(body, "Status")
                for _, _, body in _md_section_records(ledger, "Material Edit Start Record")):
            problem = _lightweight_pre_edit_problem(session, scope, ledger)
            if problem:
                raise ValueError(problem)
    base = required_text(event, "git_base")
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise ValueError("git_base must be a full SHA-1 commit ID for this isolated candidate")
    allowed = event.get("allowed_paths")
    if (not isinstance(allowed, list) or not allowed or not all(isinstance(p, str) for p in allowed)
            or len(set(allowed)) != len(allowed) or not set(allowed) <= set(paths)):
        raise ValueError("allowed_paths must be a nonempty unique subset of inputs")
    for name in allowed:
        parts = [unicodedata.normalize("NFC", p).casefold() for p in PurePosixPath(name).parts]
        if (not parts or parts[0] == "_hirmos" or any(p.startswith(".") or p in ("agents.md", "claude.md", "package.json", "package-lock.json", "node_modules") for p in parts)):
            raise ValueError("protected implementation path: " + name)
    needed = ["_hirmos/hirmos.config.json", "_hirmos/session/SESSION_STATE.json",
              "_hirmos/session/SESSION_SCOPE.md", "_hirmos/session/SESSION_LEDGER.md", authority]
    if not set(needed) <= set(paths):
        raise ValueError("missing current governing inputs")
    return {"session_id": state["session_id"], "continuation_pass": state["continuation_pass"],
            "git_base": base, "allowed_paths": sorted(allowed)}


def prepare(project, config, capability_path, event_path):
    policy = config.get("collaboration")
    if policy is None:
        return {"outcome": "inline", "reason": "collaboration is disabled"}
    policy = object_value(policy, "collaboration policy")
    if policy.get("enabled", False) is False:
        return {"outcome": "inline", "reason": "collaboration is disabled"}
    if policy.get("enabled") is not True:
        raise ValueError("collaboration.enabled must be a boolean")
    capability = load_object(capability_path)
    if "collaboration" not in capability:
        return {"outcome": "inline", "reason": "capability has no collaboration declaration"}
    point = object_value(capability["collaboration"], "capability collaboration")
    activity = required_text(point, "activity")
    activities = object_value(policy.get("activities", {}), "collaboration activities")
    mode = activities.get(activity, "off")
    if mode == "off":
        return {"outcome": "inline", "reason": "activity is disabled"}
    if mode not in ("follow_capability", "require"):
        raise ValueError("unsupported collaboration mode")
    if type(point.get("version")) is not int or point["version"] != 1 or point.get("access") not in ("read_only", "isolated_candidate"):
        raise ValueError("unsupported version 1 collaboration access")
    if point["access"] == "isolated_candidate" and (point.get("role") != "implementation_engineer" or point.get("command") != "hirmos continue" or capability.get("lifecycle_stage") != "implementation"):
        raise ValueError("isolated candidates require an implementation capability, role and command")
    if point.get("participation") not in ("required", "recommended"):
        raise ValueError("unsupported collaboration participation")
    commands = point.get("command")
    commands = [commands] if isinstance(commands, str) else commands
    if (not isinstance(commands, list) or not commands
            or any(c not in ("hirmos start", "hirmos continue") for c in commands)
            or len(set(commands)) != len(commands)):
        raise ValueError("unsupported collaboration command declaration")
    event = load_object(event_path)
    if event.get("command") not in commands or event.get("milestone") != required_text(point, "milestone"):
        return {"outcome": "inline", "reason": "capability condition has not fired"}
    required = mode == "require" or point["participation"] == "required"
    if point["access"] == "isolated_candidate":
        paths = event.get("inputs")
        register_path = "_hirmos/session/unresolved-items.md"
        if not isinstance(paths, list) or register_path not in paths or not (project / register_path).is_file():
            return {"outcome": "hold", "reason": "missing bound current unresolved register"}
    request = {
        "version": 1,
        "activity": activity,
        "role": required_text(point, "role"),
        "capability": required_text(capability, "id"),
        "command": event["command"],
        "milestone": point["milestone"],
        "authority": required_text(event, "authority"),
        "case": required_text(event, "case"),
        "required": required,
        "access": point["access"],
        "task": required_text(point, "task"),
        "inputs": input_manifest(project, event.get("inputs")),
    }
    if point["access"] == "isolated_candidate":
        try:
            request["implementation"] = isolated_authority(project, event, event["inputs"])
            manifest_path = capability_path.resolve(strict=True).relative_to(project.resolve(strict=True)).as_posix()
            if not manifest_path.startswith("_hirmos/extensions/") or manifest_path not in event["inputs"]:
                raise ValueError("installed capability declaration must be a bound input")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return {"outcome": "hold", "reason": str(exc)}
    return {"outcome": "prepared", "request_sha256": request_digest(request), "request": request}


def verify_candidate(project, prepared):
    request = object_value(prepared.get("request"), "prepared request")
    if prepared.get("outcome") != "prepared" or request_digest(request) != prepared.get("request_sha256"):
        raise ValueError("invalid prepared request or identity")
    expected = request["inputs"]
    try:
        current = input_manifest(project, [entry["path"] for entry in expected])
    except (OSError, ValueError) as exc:
        return {"outcome": "stale", "reason": str(exc)}
    if current != expected:
        return {"outcome": "stale", "reason": "review inputs changed"}
    return {"outcome": "current", "request_sha256": prepared["request_sha256"]}


def load_object(path):
    return object_value(json.loads(path.read_text(encoding="utf-8")), str(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--capability", required=True, type=Path)
    prepare_parser.add_argument("--event", required=True, type=Path)
    verify_parser = commands.add_parser("verify-candidate")
    verify_parser.add_argument("--prepared", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            config = load_object(args.project / "_hirmos/hirmos.config.json")
            result = prepare(args.project, config, args.capability, args.event)
        else:
            result = verify_candidate(args.project, load_object(args.prepared))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 1 if result["outcome"] in ("stale", "hold") else 0


if __name__ == "__main__":
    sys.exit(main())
