#!/usr/bin/env python3
"""Regression fixtures for HIRMOS command-state validation.

Regression fixtures for HIRMOS command-state, delivery-governance, phase-entry-gate, and phase progress/carry-forward validation.

This runner intentionally mutates temporary framework copies and verifies that
`_hirmos/tools/validate.py` fails closed for known-bad command/session states.
It is not a replacement for the main validator; it protects the validator itself.
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import os
import re
import runpy
import select
import signal
import stat
import subprocess
import shutil
import sys
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PREFIX = "hirmos-validator-regression-"
TIMEOUT_ENV = "HIRMOS_VALIDATOR_FIXTURE_TIMEOUT_SECONDS"
WORKERS_ENV = "HIRMOS_VALIDATOR_FIXTURE_WORKERS"
DEFAULT_VALIDATOR_TIMEOUT_SECONDS = 30
DEFAULT_WORKERS = 8
# validate.py reports every rejection through sys.exit(1); a completed
# rejection is therefore a normal exit with status 1 and nothing else.
VALIDATOR_REJECTION_EXIT = 1
POLL_SECONDS = 0.02
GROUP_EXIT_GRACE_SECONDS = 5


@dataclass(frozen=True)
class Case:
    name: str
    mutate: Callable[[Path], None]
    should_pass: bool
    expected: str


@dataclass(frozen=True)
class ValidationResult:
    """How a validator run ended.

    ``outcome`` is ``completed`` only when the validator process exited on its
    own; ``returncode`` is set only then. ``timed_out``, ``interrupted`` and
    ``launch_failed`` are infrastructure outcomes that no assertion accepts.
    """

    outcome: str
    returncode: int | None
    output: str


# Lifecycle and ownership
#
# Every invocation creates one temporary root with mkdtemp and removes only
# that root. Names, prefixes, ages and process IDs never establish ownership,
# so there is no startup sweep of the temporary directory.
#
# Each case is owned by exactly one call of _run_case: it allocates the case
# directory inside the root, starts at most one validator as the leader of a
# new process group, and enforces the deadline. It observes the validator's
# exit without reaping it, sends SIGKILL to the group while the leader's PID
# (the group ID) is still reserved, then reaps the validator, confirms with the
# null signal that no group member remains, and only then removes the case
# directory. There is no process registry and no second process layer.
#
# _run_case always returns a complete outcome. An unexpected error after the
# validator started is reported only once its group has been confirmed gone;
# if that cannot be confirmed, the case directory is kept and reported. The
# invocation root is removed only when every started case reported a
# successful cleanup.
#
# Catchable termination signals (SIGHUP, SIGINT, SIGTERM) never raise inside
# that sequence: the handler only records a stop request, which each owner
# observes at its next check. A signal therefore cannot arrive between
# creating a process or directory and taking responsibility for it.


class ConfigError(Exception):
    """An invalid runner setting, reported before any validator starts."""


class CleanupError(Exception):
    """An owned temporary resource could not be removed."""


class _StopRequest:
    def __init__(self) -> None:
        self.event = threading.Event()
        self.signum = 0

    def request(self, signum: int, _frame: object = None) -> None:
        if not self.signum:
            self.signum = signum
        self.event.set()

    def reset(self) -> None:
        self.signum = 0
        self.event.clear()


STOP = _StopRequest()
STOP_SIGNALS = tuple(getattr(signal, name) for name in ("SIGHUP", "SIGINT", "SIGTERM") if hasattr(signal, name))


@contextlib.contextmanager
def stop_on_signals() -> Iterator[None]:
    """Turn catchable termination signals into a cooperative stop request."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    previous = {}
    try:
        for signum in STOP_SIGNALS:
            previous[signum] = signal.signal(signum, STOP.request)
        yield
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


def validator_timeout_seconds() -> float:
    raw = os.environ.get(TIMEOUT_ENV)
    if raw is None:
        return float(DEFAULT_VALIDATOR_TIMEOUT_SECONDS)
    try:
        value = float(raw)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or value <= 0:
        raise ConfigError(
            f"{TIMEOUT_ENV} must be a finite number of seconds greater than 0, got {raw!r}; "
            f"unset it to use the default of {DEFAULT_VALIDATOR_TIMEOUT_SECONDS} seconds"
        )
    return value


def fixture_workers() -> int:
    raw = os.environ.get(WORKERS_ENV)
    if raw is None:
        return DEFAULT_WORKERS
    try:
        value = int(raw)
    except ValueError:
        value = 0
    if value < 1:
        raise ConfigError(f"{WORKERS_ENV} must be a whole number of at least 1, got {raw!r}; unset it to use the default of {DEFAULT_WORKERS}")
    return value


def _grant_owner_access(top: str) -> None:
    """Give the owner rwx on every real directory inside ``top`` (never via symlinks)."""
    pending = [top]
    while pending:
        directory = pending.pop()
        mode = os.lstat(directory).st_mode
        if not stat.S_ISDIR(mode):
            continue
        if mode & stat.S_IRWXU != stat.S_IRWXU:
            os.chmod(directory, stat.S_IMODE(mode) | stat.S_IRWXU)
        with os.scandir(directory) as entries:
            pending.extend(entry.path for entry in entries if entry.is_dir(follow_symlinks=False))


def remove_owned_tree(path: Path) -> None:
    """Remove a directory this invocation created, or raise CleanupError naming it.

    Copied fixtures keep the source permissions, so a read-only directory can
    block removal. On failure, owner access is restored on directories inside
    the owned tree only, and removal is retried once.
    """
    top = os.path.abspath(path)
    try:
        shutil.rmtree(top)
    except FileNotFoundError:
        pass
    except OSError:
        try:
            _grant_owner_access(top)
            shutil.rmtree(top)
        except OSError as exc:
            raise CleanupError(f"could not remove owned temporary directory {top}: {exc}") from exc
    if os.path.lexists(top):
        raise CleanupError(f"could not remove owned temporary directory {top}: it still exists")


def lifecycle_support_error() -> str | None:
    """Why this Python cannot run the validator lifecycle safely, or None."""
    if not hasattr(os, "killpg"):
        return None  # no process groups: validators are stopped through their handles
    if hasattr(os, "waitid") or hasattr(select, "kqueue"):
        return None
    return (
        "this Python provides neither os.waitid nor select.kqueue, so the runner cannot observe a "
        "validator's exit without reaping it, and its process group could not be terminated safely"
    )


_EXIT_CODES = tuple(getattr(os, name) for name in ("CLD_EXITED", "CLD_KILLED", "CLD_DUMPED") if hasattr(os, name))
GROUP_KILL_ROUNDS = 3


class _ExitWatch:
    """Observe a child's exit without reaping it.

    An exited but unreaped leader keeps its PID, which is also its process
    group ID, reserved, so the group can still be signalled safely. Uses
    os.waitid(WNOWAIT) where Python provides it (Linux; macOS from Python
    3.13) and kqueue NOTE_EXIT otherwise (macOS and the BSDs before 3.13).
    Without process groups (no os.killpg) reaping is harmless and poll() is used.
    """

    def __init__(self, proc: subprocess.Popen) -> None:
        self.proc = proc
        self.kqueue = None
        self.done = False
        if hasattr(os, "killpg") and not hasattr(os, "waitid"):
            self.kqueue = select.kqueue()
            event = select.kevent(proc.pid, select.KQ_FILTER_PROC, select.KQ_EV_ADD | select.KQ_EV_ONESHOT, select.KQ_NOTE_EXIT)
            try:
                self.kqueue.control([event], 0, 0)
            except ProcessLookupError:
                self.done = True  # our unreaped child has already exited

    def exited(self) -> bool:
        if not self.done:
            if not hasattr(os, "killpg"):
                self.done = self.proc.poll() is not None
            elif self.kqueue is None:
                info = os.waitid(os.P_PID, self.proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                # macOS also reports a stopped child here; only exit counts.
                self.done = info is not None and info.si_code in _EXIT_CODES
            else:
                self.done = bool(self.kqueue.control(None, 1, 0))
        return self.done

    def close(self) -> None:
        if self.kqueue is not None:
            self.kqueue.close()


def _wait_for_exit(watch: "_ExitWatch") -> bool:
    deadline = time.monotonic() + GROUP_EXIT_GRACE_SECONDS
    while not watch.exited():
        if time.monotonic() >= deadline:
            return False
        time.sleep(POLL_SECONDS)
    return True


def _stop_process_group(proc: subprocess.Popen, watch: "_ExitWatch | None" = None) -> None:
    """Terminate the validator's process group, reap the validator, confirm the group is gone.

    The group was created for this validator alone (start_new_session) and its
    leader has not been reaped yet, so SIGKILL can reach only that group.
    SIGKILL is repeated a few times after the leader has exited, still before
    it is reaped, to catch a child that a member was creating when the first
    one arrived. After reaping, only the null signal is used, to observe
    whether any member remains. Raises CleanupError when that cannot be
    confirmed within the grace period or the sequence fails; the caller then
    keeps the fixture.
    """
    try:
        if not hasattr(os, "killpg"):
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            return
        def kill_group() -> None:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(proc.pid, signal.SIGKILL)

        kill_group()
        try:
            leader_exited = watch is not None and _wait_for_exit(watch)
        except Exception:
            leader_exited = False  # cannot observe safely: no further SIGKILL
        if leader_exited:
            for _ in range(GROUP_KILL_ROUNDS):
                time.sleep(POLL_SECONDS)
                kill_group()
        proc.wait()
        deadline = time.monotonic() + GROUP_EXIT_GRACE_SECONDS
        while True:
            try:
                os.killpg(proc.pid, 0)
            except ProcessLookupError:
                return
            except PermissionError:
                pass  # a member is still exiting
            if time.monotonic() >= deadline:
                raise CleanupError(f"validator process group {proc.pid} was still present {GROUP_EXIT_GRACE_SECONDS}s after SIGKILL")
            time.sleep(POLL_SECONDS)
    except CleanupError:
        raise
    except Exception as exc:
        raise CleanupError(f"could not confirm that validator process group {proc.pid} stopped: {exc!r}") from exc


def run_validator(root: Path, timeout: float | None = None) -> ValidationResult:
    """Run the validator against a temporary _hirmos copy.

    Output goes to a file inside the case directory instead of a pipe, so many
    fixture subprocesses cannot block on captured buffers. Whatever the
    outcome, the validator's process group is terminated, the validator is
    reaped, and the group is confirmed gone before this returns; otherwise it
    raises CleanupError. Other errors after the start are returned as the
    ``runner_error`` outcome, never raised.
    """
    if timeout is None:
        timeout = validator_timeout_seconds()
    if STOP.event.is_set():
        return ValidationResult("interrupted", None, "")
    output_path = root.parent / "validator-output.txt"
    with output_path.open("w+", encoding="utf-8", errors="replace") as output_file:
        try:
            proc = subprocess.Popen(
                [sys.executable, str(root / "tools" / "validate.py")],
                cwd=str(root.parent),
                stdin=subprocess.DEVNULL,
                stdout=output_file,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except OSError as exc:
            return ValidationResult("launch_failed", None, f"could not start validator: {exc}\n")
        outcome = "completed"
        error = ""
        watch = None
        deadline = time.monotonic() + timeout
        try:
            watch = _ExitWatch(proc)
            while not watch.exited():
                if STOP.event.is_set():
                    outcome = "interrupted"
                    break
                if time.monotonic() >= deadline:
                    outcome = "timed_out"
                    break
                time.sleep(POLL_SECONDS)
        except Exception:
            outcome = "runner_error"
            error = traceback.format_exc()
        finally:
            try:
                _stop_process_group(proc, watch)
            finally:
                if watch is not None:
                    watch.close()
        try:
            output_file.seek(0)
            output = output_file.read()
        except Exception:
            outcome, error = "runner_error", error + traceback.format_exc()
            output = ""
    if outcome == "runner_error":
        return ValidationResult(outcome, None, output + error)
    return ValidationResult(outcome, proc.returncode if outcome == "completed" else None, output)


def read_state(root: Path) -> dict:
    return json.loads((root / "session" / "SESSION_STATE.json").read_text())


def write_state(root: Path, state: dict) -> None:
    (root / "session" / "SESSION_STATE.json").write_text(json.dumps(state, indent=2) + "\n")


def activate_session(root: Path, stage: str = "implementation_readiness", recommended: str = "hirmos continue") -> None:
    state = read_state(root)
    allowed_by_stage = {
        "implementation_readiness": ["hirmos continue", "hirmos status"],
        "close_ready": ["hirmos close", "hirmos status"],
        "implementation_complete": ["hirmos close", "hirmos status"],
    }
    state.update({
        "status": "active",
        "session_id": "fixture-delivery-001",
        "lifecycle_stage": stage,
        "continuation_pass": 1,
        "pending_correction": False,
        "allowed_next_commands": allowed_by_stage.get(stage, [recommended, "hirmos status"]),
        "recommended_next_command": recommended,
        "updated_at": "2026-01-01T00:00:00Z",
    })
    write_state(root, state)
    (root / "session" / "implementation-units").mkdir(exist_ok=True)


def _l834_fixture_testing_posture() -> str:
    return """
## Automated Testing Posture

- Software behavior in scope: NO
- Existing repository test architecture / commands: fixture validator only
- Unit-test posture: NOT_APPLICABLE
- New or materially changed isolated deterministic logic expected: NO
- Material behaviors requiring unit tests / isolated automated tests: NOT_APPLICABLE
- Relevant existing tests / targeted baseline: NOT_APPLICABLE
- Reproducible defect regression test expected: NOT_APPLICABLE
- Other required test layers: framework validator regression
- If NOT_APPLICABLE or COVERED_ELSEWHERE, rationale: fixture exercises HIRMOS governance rather than product software behavior
- Repository coverage policy, if any: NOT_APPLICABLE
"""


def write_basic_active_artifacts(root: Path) -> None:
    session = root / "session"
    (session / "bootstrap").mkdir(exist_ok=True)
    (session / "bootstrap" / "BOOTSTRAP_REPORT.md").write_text(_l831a_full_bootstrap())
    (session / "SESSION_SCOPE.md").write_text("# SESSION_SCOPE.md\n" + _l834_fixture_testing_posture())
    (session / "SESSION_LEDGER.md").write_text("# SESSION_LEDGER.md\n")
    from _fixture_support import write_empty_unresolved_review_fixture
    write_empty_unresolved_review_fixture(root)
    (session / "SESSION_SCOPE.md close verification").write_text("# SESSION_SCOPE.md close verification\n")


def write_delivery_artifacts(
    root: Path,
    *,
    include_plan: bool = True,
    include_scope: bool = True,
    use_legacy_per_delivery_plan: bool = False,
    current_state_matches: bool = True,
    close_transaction: bool = False,
    close_applied: bool = True,
    classification: str = "YES",
    phase_status: str | None = "READY_FOR_ADOPTION",
    phase_type: str = "GREENFIELD",
    entry_gate_status: str = "PASS",
    include_greenfield_controls: bool = True,
    include_brownfield_controls: bool = True,
    resulting_phase_status: str = "ACCEPTED",
    carry_forward_recorded: bool = False,
    include_acceptance_evidence: bool = True,
    include_status_report: bool = True,
    status_report_complete: bool = True,
    entry_criteria_scalar: bool = True,
    stale_post_continue_ledger: bool = False,
    delivery_plan_current_phase_none: bool = False,
) -> None:
    activate_session(root, stage="close_ready" if close_transaction else "implementation_readiness", recommended="hirmos close" if close_transaction else "hirmos continue")
    session = root / "session"
    (session / "bootstrap").mkdir(exist_ok=True)
    (session / "bootstrap" / "BOOTSTRAP_REPORT.md").write_text(_l831a_full_bootstrap())
    delivery_id = "fixture-delivery"
    plan_path = f"_hirmos/system/delivery/{delivery_id}/DELIVERY_PLAN.md" if use_legacy_per_delivery_plan else "_hirmos/system/delivery/DELIVERY_PLAN.md"
    scope_path = f"_hirmos/system/delivery/{delivery_id}/DELIVERY_SCOPE.md"
    phase_path = f"_hirmos/system/delivery/{delivery_id}/phases/PHASE-01.md"
    css_plan = plan_path if current_state_matches else "_hirmos/system/delivery/DELIVERY_PLAN.md"
    css_scope = scope_path if current_state_matches else "_hirmos/system/delivery/other-delivery/DELIVERY_SCOPE.md"
    css_phase = phase_path if current_state_matches else "_hirmos/system/delivery/other-delivery/phases/PHASE-01.md"

    acceptance_execution = ""
    acceptance_review = ""
    acceptance_phase = ""
    acceptance_update = ""
    if close_transaction and resulting_phase_status == "ACCEPTED" and include_acceptance_evidence:
        acceptance_execution = """
## Phase Acceptance Enforcement Record

Phase Acceptance Evidence Gate inspected: PASS
All adopted Session Scope items reviewed: PASS
Implementation Unit evidence complete: PASS
Greenfield acceptance evidence complete when applicable: PASS
Brownfield acceptance evidence complete when applicable: PASS
Delivery Plan / Phase / Current System State updates prepared: PASS
"""
        gf_value = "COMPLETE" if phase_type in {"GREENFIELD", "MIXED"} else "NOT_APPLICABLE"
        bf_value = "COMPLETE" if phase_type in {"BROWNFIELD", "MIXED"} else "NOT_APPLICABLE"
        acceptance_review = f"""
## Phase Acceptance Review

Phase acceptance verdict: ACCEPTED
Phase acceptance evidence status: COMPLETE
All adopted Session Scope items satisfied or explicitly deferred/excluded: yes
All implementation units reviewed: yes
Unresolved adopted work remaining: no
Greenfield acceptance evidence complete when applicable: yes
Brownfield acceptance evidence complete when applicable: yes
Acceptance decision can update durable phase to ACCEPTED: yes
"""
        acceptance_phase = f"""
## Phase Acceptance Evidence Gate

Acceptance gate status: PASS
Phase acceptance evidence status: COMPLETE
All exit criteria satisfied or explicitly deferred/excluded: yes
Session Scope close verification review acceptance verdict: ACCEPTED
Implementation Unit evidence complete: yes
Unresolved adopted work remaining: no
Delivery Plan status updated: yes
Current System State pointers refreshed: yes

### Greenfield Acceptance Evidence

Greenfield acceptance evidence: {gf_value}
MVP slice verified against phase objective: yes
Architecture-to-implementation claims reconciled: yes
Prototype-vs-production claims controlled: yes
Known gaps carried forward or explicitly deferred: yes

### Brownfield Acceptance Evidence

Brownfield acceptance evidence: {bf_value}
Preservation evidence complete: yes
Affected surfaces reviewed: yes
Regression-sensitive behavior reviewed: yes
Compatibility/data-safety constraints reviewed: yes
Do-not-touch boundaries respected: yes
"""
        acceptance_update = f"""
## Phase Acceptance Transaction

Phase acceptance status: ACCEPTED
Phase acceptance evidence status: COMPLETE
Adopted phase path: {phase_path}
Delivery Plan status update applied: yes
Durable Phase status update applied: yes
CURRENT_SYSTEM_STATE.md delivery pointers refreshed: yes
Remaining adopted work: NONE
Greenfield acceptance evidence: {gf_value}
Brownfield acceptance evidence: {bf_value}
"""

    (session / "SESSION_SCOPE.md").write_text(f"""# SESSION_SCOPE.md

## Delivery Shape Decision

What is the smallest sufficient governed delivery shape for this request?
Answer: {classification}
Evidence: fixture evidence.
Decision factors: fixture factors.
Single-session safety justification: not applicable when YES.

## Active Durable Phase Adoption

Adoption status: ADOPTED
Delivery roadmap path: {plan_path}
Delivery scope path: {scope_path}
Active phase path: {phase_path}

## Phase Entry Gate Evidence

Phase Entry Gate status: {entry_gate_status}
Lifecycle status supports adoption: YES
Phase type supports implementation: YES
Entry criteria satisfied: YES
Type-specific entry controls satisfied: YES
Pointer concordance satisfied: YES
Blocking open items absent or resolved: YES
""" + _l834_fixture_testing_posture())
    cf_review_answer = "YES" if carry_forward_recorded or resulting_phase_status == "ACCEPTED" else "NO"
    if include_status_report:
        status_report = f"""
## Phase Lifecycle Status Report Record

Phase lifecycle status: {phase_status or 'UNKNOWN'}
Phase type: {phase_type}
Phase Entry Gate status: {entry_gate_status}
Phase Progress Pointer Index status: REVIEWED
Carry-forward status: {"RECORDED" if carry_forward_recorded else "NOT_APPLICABLE"}
Phase Acceptance Evidence Gate status: {"PASS" if include_acceptance_evidence else "MISSING"}
Greenfield status group: {"COMPLETE" if phase_type in {"GREENFIELD", "MIXED"} and include_greenfield_controls else "NOT_APPLICABLE"}
Brownfield status group: {"COMPLETE" if phase_type in {"BROWNFIELD", "MIXED"} and include_brownfield_controls else "NOT_APPLICABLE"}
Status Blocked By Phase Lifecycle Conflict: NO
Exactly one recommended next command: {"hirmos close" if close_transaction else "hirmos continue"}
"""
        if not status_report_complete:
            status_report = """
## Phase Lifecycle Status Report Record

Phase lifecycle status:
Phase type:
Phase Entry Gate status:
Phase Acceptance Evidence Gate status:
Exactly one recommended next command:
"""
    else:
        status_report = ""

    phase_route_status = "PENDING" if stale_post_continue_ledger else "COMPLETED"
    session_route_status = "PENDING" if stale_post_continue_ledger else "COMPLETED"
    phase_concordance_status = "NOT_APPLICABLE" if stale_post_continue_ledger else "SATISFIED"
    session_concordance_status = "NOT_APPLICABLE" if stale_post_continue_ledger else "SATISFIED"
    (session / "SESSION_LEDGER.md").write_text(f"""# SESSION_LEDGER.md

## Continuation Pass Register

| Pass | Command | Pass type | Scope effect | SESSION_SCOPE.md impact | Artifacts updated | Evidence pointer | Result | Next governed command |
|---:|---|---|---|---|---|---|---|---|
| 1 | hirmos continue | {"CLOSE_PREPARATION" if close_transaction else "VALIDATION_ONLY"} | NONE | NO_SCOPE_CHANGE | fixture governance artifacts | SESSION_LEDGER.md | PASS | {"hirmos close" if close_transaction else "hirmos continue"} |

## Focus-Aware Capability Routing Log

| Capability | Expected durable/session output | Status | Evidence path | Notes |
|---|---|---|---|---|
| delivery-baseline | `_hirmos/system/delivery/DELIVERY_PLAN.md` and `<delivery-id>/DELIVERY_SCOPE.md` | COMPLETED | {scope_path} | fixture |
| phase-baseline | `_hirmos/system/delivery/<delivery-id>/phases/PHASE-xx.md` when phase files are selected | {phase_route_status} | {phase_path} | fixture |
| session-scope | `_hirmos/session/SESSION_SCOPE.md` adopts and narrows active delivery/phase authority | {session_route_status} | `_hirmos/session/SESSION_SCOPE.md` | fixture |
| implementation-readiness | `SESSION_SCOPE.md` authorizes implementation and required controls are satisfied | READY_FOR_REVIEW | `_hirmos/session/SESSION_SCOPE.md` | fixture |

## Current System State Delivery Pointer Concordance

| Check | Result | Evidence | Notes |
|---|---|---|---|
| Current System State delivery pointers read | SATISFIED | `_hirmos/system/accepted-state/CURRENT_SYSTEM_STATE.md` | fixture |
| Delivery roadmap pointer exists when required | SATISFIED | `_hirmos/system/delivery/DELIVERY_PLAN.md` | fixture |
| Delivery scope pointer exists when required | SATISFIED | `_hirmos/system/delivery/<delivery-id>/DELIVERY_SCOPE.md` | fixture |
| Active Phase pointer exists when required | {phase_concordance_status} | `_hirmos/system/delivery/<delivery-id>/phases/PHASE-xx.md` | fixture |
| Session Scope adopts the same delivery/phase authority | {session_concordance_status} | `SESSION_SCOPE.md` | fixture |
| Next phase / next command concordance checked | SATISFIED | `DELIVERY_PLAN.md`, `SESSION_STATE.json` | fixture |

## Durable Phase Adoption Gate
Gate status: PASS

## Phase Entry Gate Execution Log
Entry criteria status: SATISFIED
Implementation readiness authorized: YES

## Phase Progress / Carry-Forward Record
Adopted phase progress reviewed: PASS
Carry-forward obligations recorded: PASS

## PROD-L8.31 Generated-Run Mechanical Gate Record — Pass 1 ({"pre-close" if close_transaction else "implementation completion"})
| Gate | Value |
|---|---|
| Active generated-artifact validation result | PASS |
| Planned IU count matches actual full IU files | YES |
| Mechanical gate decision: PASS / FAIL / BLOCKED | PASS |

{status_report}
{acceptance_execution}
""")
    from _fixture_support import write_empty_unresolved_review_fixture
    write_empty_unresolved_review_fixture(root)
    (session / "SESSION_SCOPE.md").write_text((session / "SESSION_SCOPE.md").read_text() + f"\n\n## Phase Entry Gate Review\nWas the Phase Entry Gate status PASS? YES\n\n## Phase Progress / Carry-Forward Review\nDid the session update or verify the durable Phase Progress Pointer Index? YES\nIf phase outcome is not ACCEPTED, are carry-forward obligations recorded? {cf_review_answer}\n{acceptance_review}\n")

    delivery_root = root / "system" / "delivery"
    delivery_dir = delivery_root / delivery_id
    (delivery_dir / "phases").mkdir(parents=True, exist_ok=True)
    (delivery_dir / "unresolved-items.md").write_text("# Delivery Unresolved Items\n\n## Current Checkpoint Feed\n\n### Gated delivery items\n\nNone.\n\n### Non-gating delivery assumptions\n\nNone.\n\n### Technical-review delivery items\n\nNone.\n\n## Delivery Baseline Disposition\n\n| Item ID | Classification | Decision / disposition | Reflected in delivery authority? | Evidence / pointer |\n|---|---|---|---|---|\n\n## Phase / Session Inheritance\n\n| Item ID | Affects phase/session | Required inheritance action | Session unresolved item needed? | Status |\n|---|---|---|---|---|\n")
    if include_plan:
        if use_legacy_per_delivery_plan:
            (delivery_dir / "DELIVERY_PLAN.md").write_text("# DELIVERY_PLAN.md\n\n## Legacy per-delivery plan\n")
        else:
            current_phase_value = "none" if delivery_plan_current_phase_none else phase_path
            (delivery_root / "DELIVERY_PLAN.md").write_text(f"# DELIVERY_PLAN.md\n\n## Delivery Index\n\n## Delivery Status Pointer Index\n\n## Active Development Context\n\n- Active delivery: {delivery_id}\n- Active delivery scope: {scope_path}\n- Current phase: {current_phase_value}\n- Next recommended delivery: none\n- Next recommended delivery scope: none\n- Next recommended phase: none\n")
    if include_scope:
        (delivery_dir / "DELIVERY_SCOPE.md").write_text("# DELIVERY_SCOPE.md\n\n## Delivery Close Verification\n\n## Session Adoption Rules\n")

    lifecycle_line = f"Lifecycle status: {phase_status}\n" if phase_status is not None else ""
    greenfield_controls = """
## Greenfield Controls

MVP boundary: defined fixture MVP boundary.
Primary user/workflow slice: defined fixture slice.
Prototype vs production intent: production-intent fixture.
Architecture dependency status: resolved enough for this phase.
Out-of-scope expansion guard: defined fixture guard.
Validation level required: fixture validation.
Production-readiness claim allowed: PARTIAL
""" if include_greenfield_controls else """
## Greenfield Controls

MVP boundary:
Primary user/workflow slice:
Architecture dependency status:
Out-of-scope expansion guard:
"""
    cf_row = "| fixture remaining item | PARTIAL | continue in PHASE-02 | _hirmos/system/delivery/fixture-delivery/phases/PHASE-02.md | no | fixture |" if carry_forward_recorded else "| | | | | | |"

    brownfield_controls = """
## Brownfield Controls

Preservation baseline: defined fixture baseline.
Affected existing surfaces: defined fixture surfaces.
Regression-sensitive behavior: defined fixture behavior.
Do-not-touch boundaries: defined fixture boundaries.
Compatibility constraints: defined fixture compatibility.
Data/migration safety constraints: defined fixture data safety.
Rollback/recovery considerations: defined fixture rollback.
Regression evidence required: defined fixture regression evidence.
""" if include_brownfield_controls else """
## Brownfield Controls

Preservation baseline:
Affected existing surfaces:
Regression-sensitive behavior:
Do-not-touch boundaries:
"""
    (delivery_dir / "phases" / "PHASE-01.md").write_text(f"""# PHASE-01.md

{lifecycle_line}Phase type: {phase_type}

## Phase Entry Gate

Entry gate status: {entry_gate_status}
{("Entry criteria status: SATISFIED" if entry_criteria_scalar else "| Entry criteria | Delivery baseline accepted | SATISFIED |")}

{greenfield_controls}
{brownfield_controls}

## Phase Acceptance Review
{acceptance_phase}
## Phase Progress Pointer Index

| Session/archive | Scope/result pointer | Evidence pointer | Remaining-work pointer | Status impact |
|---|---|---|---|---|
| fixture-session | `_hirmos/session/SESSION_SCOPE.md` | `_hirmos/session/SESSION_LEDGER.md` | {"_hirmos/system/delivery/fixture-delivery/phases/PHASE-02.md" if carry_forward_recorded else "none"} | {resulting_phase_status} |

## Carry-Forward Enforcement

Carry-forward status: {"RECORDED" if carry_forward_recorded else "NOT_APPLICABLE"}

| Remaining item | Classification | Required next action | Carry-forward target | Blocking? | Owner/source |
|---|---|---|---|---:|---|
{cf_row}
""")

    css_file = root / "system" / "accepted-state" / "CURRENT_SYSTEM_STATE.md"
    css_existing = css_file.read_text(errors="ignore")
    css_file.write_text(css_existing + f"""

## Active Development Context and Delivery Pointers - Fixture

Delivery governance active: YES
Active delivery ID: {delivery_id}
Delivery roadmap: {css_plan}
Active delivery scope: {css_scope}
Active phase: {css_phase}
Active phase lifecycle status: {phase_status or 'UNKNOWN'}
Active phase type: {phase_type}
Last accepted phase: none
Last accepted session/archive: none
Next recommended phase: _hirmos/system/delivery/fixture-delivery/phases/PHASE-02.md
Next governed command: hirmos continue
""")

    if close_transaction:
        status = "DELIVERY_STATUS_UPDATE_APPLIED" if close_applied else "DELIVERY_STATUS_PENDING"
        cf_status = "RECORDED" if carry_forward_recorded else "NOT_APPLICABLE"
        cf_target = "_hirmos/system/delivery/fixture-delivery/phases/PHASE-02.md" if carry_forward_recorded else ""
        (session / "SESSION_LEDGER.md").write_text((session / "SESSION_LEDGER.md").read_text() + f"""

## Close-Time Delivery / Phase Status Transaction

Transaction status: {status}
Delivery roadmap path: {plan_path}
Delivery scope path: {scope_path}
Active phase path: {phase_path}
New lifecycle status: {resulting_phase_status}

## Phase Progress / Carry-Forward Transaction

Resulting phase lifecycle status: {resulting_phase_status}
Carry-forward required: {"yes" if resulting_phase_status in {"PARTIAL", "BLOCKED", "DEFERRED"} else "no"}
Carry-forward status: {cf_status}
Carry-forward target: {cf_target}
{acceptance_update}
""")

def mutate_none(root: Path) -> None:
    return None


def mutate_idle_stale_scope(root: Path) -> None:
    (root / "session" / "SESSION_SCOPE.md").write_text("# stale scope\n")


def mutate_active_missing_unresolved_items(root: Path) -> None:
    activate_session(root)
    session = root / "session"
    for filename in ["SESSION_SCOPE.md", "SESSION_LEDGER.md"]:
        (session / filename).write_text(f"# {filename}\n")
    # Deliberately omit unresolved-items.md.


def mutate_unsupported_legacy_command(root: Path) -> None:
    state = read_state(root)
    state["allowed_next_commands"] = ["hirmos build"]
    state["recommended_next_command"] = "hirmos build"
    write_state(root, state)


def mutate_readiness_wrong_recommendation(root: Path) -> None:
    state = read_state(root)
    state.update({
        "status": "active",
        "session_id": "fixture-active-002",
        "lifecycle_stage": "implementation_readiness",
        "allowed_next_commands": ["hirmos close", "hirmos status"],
        "recommended_next_command": "hirmos close",
    })
    write_state(root, state)


def mutate_delivery_governed_active_readiness(root: Path) -> None:
    write_delivery_artifacts(root)


def mutate_single_session_not_applicable_readiness(root: Path) -> None:
    activate_session(root, stage="implementation_readiness", recommended="hirmos continue")
    session = root / "session"
    (session / "bootstrap").mkdir(exist_ok=True)
    (session / "bootstrap" / "BOOTSTRAP_REPORT.md").write_text(_l831a_full_bootstrap())
    (session / "SESSION_SCOPE.md").write_text("""# SESSION_SCOPE.md

## Delivery Shape Decision

Delivery governance active: NOT_APPLICABLE
Selected delivery shape: SINGLE_SESSION_WITH_IMPLEMENTATION_UNITS
Single-session safety justification: fixture bounded scope.
""" + _l834_fixture_testing_posture())
    (session / "SESSION_LEDGER.md").write_text("# SESSION_LEDGER.md\n\n## Runtime Route Record\nSelected route: SINGLE_SESSION_WITH_IMPLEMENTATION_UNITS\n\n## Continuation Pass Register\n\n| Pass | Command | Type | Result |\n|---:|---|---|---|\n| 1 | hirmos continue | VALIDATION_ONLY | PASS |\n")
    from _fixture_support import write_empty_unresolved_review_fixture
    write_empty_unresolved_review_fixture(root)


def mutate_delivery_missing_delivery_scope(root: Path) -> None:
    write_delivery_artifacts(root, include_scope=False)


def mutate_delivery_legacy_per_delivery_plan_path(root: Path) -> None:
    write_delivery_artifacts(root, use_legacy_per_delivery_plan=True)


def mutate_phase_entry_gate_valid_brownfield(root: Path) -> None:
    write_delivery_artifacts(root, phase_type="BROWNFIELD")


def mutate_phase_entry_gate_valid_mixed(root: Path) -> None:
    write_delivery_artifacts(root, phase_type="MIXED")


def mutate_phase_status_report_missing_required_fields(root: Path) -> None:
    write_delivery_artifacts(root, status_report_complete=False)


def mutate_phase_status_report_complete(root: Path) -> None:
    write_delivery_artifacts(root, status_report_complete=True)


def mutate_delivery_missing_durable_plan(root: Path) -> None:
    write_delivery_artifacts(root, include_plan=False)


def mutate_delivery_uncertain_at_readiness(root: Path) -> None:
    write_delivery_artifacts(root, classification="UNCERTAIN")


def mutate_delivery_pointer_mismatch(root: Path) -> None:
    write_delivery_artifacts(root, current_state_matches=False)


def mutate_delivery_close_missing_status_transaction(root: Path) -> None:
    write_delivery_artifacts(root)
    activate_session(root, stage="close_ready", recommended="hirmos close")


def mutate_delivery_close_applied_status(root: Path) -> None:
    write_delivery_artifacts(root, close_transaction=True, close_applied=True)




def mutate_phase_partial_close_missing_carry_forward(root: Path) -> None:
    write_delivery_artifacts(root, close_transaction=True, close_applied=True, resulting_phase_status="PARTIAL", carry_forward_recorded=False)


def mutate_phase_partial_close_with_carry_forward(root: Path) -> None:
    write_delivery_artifacts(root, close_transaction=True, close_applied=True, resulting_phase_status="PARTIAL", carry_forward_recorded=True)



def mutate_phase_accepted_missing_acceptance_evidence(root: Path) -> None:
    write_delivery_artifacts(root, close_transaction=True, close_applied=True, resulting_phase_status="ACCEPTED", include_acceptance_evidence=False)


def mutate_phase_accepted_with_acceptance_evidence(root: Path) -> None:
    write_delivery_artifacts(root, close_transaction=True, close_applied=True, resulting_phase_status="ACCEPTED", include_acceptance_evidence=True)

def mutate_phase_missing_lifecycle_status(root: Path) -> None:
    write_delivery_artifacts(root, phase_status=None)


def mutate_phase_blocked_lifecycle_status(root: Path) -> None:
    write_delivery_artifacts(root, phase_status="BLOCKED")


def mutate_phase_unknown_type(root: Path) -> None:
    write_delivery_artifacts(root, phase_type="UNKNOWN")


def mutate_greenfield_missing_mvp_boundary(root: Path) -> None:
    write_delivery_artifacts(root, phase_type="GREENFIELD", include_greenfield_controls=False)


def mutate_brownfield_missing_preservation_baseline(root: Path) -> None:
    write_delivery_artifacts(root, phase_type="BROWNFIELD", include_brownfield_controls=False)


def mutate_mixed_missing_brownfield_controls(root: Path) -> None:
    write_delivery_artifacts(root, phase_type="MIXED", include_brownfield_controls=False)


def mutate_legacy_capability_entrypoint_wrapper(root: Path) -> None:
    wrapper = root / "extensions" / "design-agent" / "capabilities" / "session-scope" / "entrypoint.md"
    wrapper.write_text("# legacy wrapper\n\nThis capability entrypoint has moved to `entrypoints/default.md`.\n")


def mutate_accepted_state_legacy_per_delivery_plan_pointer(root: Path) -> None:
    css = root / "system" / "accepted-state" / "CURRENT_SYSTEM_STATE.md"
    body = css.read_text()
    body += "\nLegacy bad pointer: _hirmos/system/delivery/fixture-delivery/DELIVERY_PLAN.md\n"
    css.write_text(body)


def mutate_archive_manifest_missing_normalization(root: Path) -> None:
    manifest = root / "core" / "templates" / "system" / "history" / "sessions" / "ARCHIVE_MANIFEST.md"
    body = manifest.read_text()
    body = body.replace("## 6. Archived Session State Normalization", "## 6. Archived State")
    manifest.write_text(body)



def mutate_delivery_baseline_without_session_scope_passes(root: Path) -> None:
    state = read_state(root)
    state.update({
        "status": "active",
        "session_id": "fixture-delivery-baseline-001",
        "session_focus": "delivery_baseline",
        "lifecycle_stage": "design",
        "active_authority": "_hirmos/system/delivery/fixture-delivery/DELIVERY_SCOPE.md",
        "active_delivery_id": "fixture-delivery",
        "active_delivery_scope": "_hirmos/system/delivery/fixture-delivery/DELIVERY_SCOPE.md",
        "active_phase": None,
        "continuation_pass": 0,
        "pending_correction": False,
        "allowed_next_commands": ["hirmos continue", "hirmos status"],
        "recommended_next_command": "hirmos continue",
        "updated_at": "2026-01-01T00:00:00Z",
    })
    write_state(root, state)
    session = root / "session"
    (session / "bootstrap").mkdir(exist_ok=True)
    (session / "bootstrap" / "BOOTSTRAP_REPORT.md").write_text(_l831a_full_bootstrap())
    for rel in ["SESSION_SCOPE.md", "unresolved-items.md"]:
        p = session / rel
        if p.exists():
            p.unlink()
    (session / "SESSION_LEDGER.md").write_text("# SESSION_LEDGER.md\n\nCurrent focus: delivery_baseline\nActive authority: _hirmos/system/delivery/fixture-delivery/DELIVERY_SCOPE.md\nCheckpoint: Delivery Baseline — Review or Change\n")
    delivery = root / "system" / "delivery" / "fixture-delivery"
    delivery.mkdir(parents=True, exist_ok=True)
    (root / "system" / "delivery" / "DELIVERY_PLAN.md").write_text(
        "# DELIVERY_PLAN.md\n\n## Delivery Index\n\n| Delivery ID | Name | Status | Scope file |\n|---|---|---|---|\n"
        "| fixture-delivery | Fixture delivery | READY_FOR_BASELINE_REVIEW | _hirmos/system/delivery/fixture-delivery/DELIVERY_SCOPE.md |\n")
    # A ready candidate has current navigation, not accepted outcomes. The
    # old synthetic fixture accidentally retained the idle seed here.
    css = root / "system/accepted-state/CURRENT_SYSTEM_STATE.md"
    body = css.read_text()
    before, rest = body.split("## 2. Current Governance Context", 1)
    context, after = rest.split("## 3. Accepted-State Navigation", 1)
    for key, value in {
        "Delivery governance active": "NO",
        "Active delivery ID": "none",
        "Active delivery scope": "none",
        "Active phase": "none",
        "Active phase lifecycle status": "NOT_APPLICABLE",
        "Active phase type": "NOT_APPLICABLE",
        "Active session scope": "none",
        "Session unresolved register": "none",
        "Delivery roadmap": "`_hirmos/system/delivery/DELIVERY_PLAN.md`",
        "Delivery unresolved register": "`_hirmos/system/delivery/fixture-delivery/unresolved-items.md`",
        "Next recommended delivery": "fixture-delivery",
        "Next recommended delivery scope": "`_hirmos/system/delivery/fixture-delivery/DELIVERY_SCOPE.md`",
        "Next governed command": "`hirmos continue`",
    }.items():
        context, n = re.subn(r"(?m)^\| " + re.escape(key) + r" \|[^\n]*$", f"| {key} | {value} | Fixture candidate navigation only |", context)
        assert n == 1, key
    css.write_text(before + "## 2. Current Governance Context" + context + "## 3. Accepted-State Navigation" + after)
    (delivery / "DELIVERY_SCOPE.md").write_text("# DELIVERY_SCOPE.md\n\nStatus: READY_FOR_BASELINE_REVIEW\n\n## Phase Plan / Phase Coverage Plan\n\n| Phase | Purpose | Delivery requirements covered | Design areas covered | Production gates covered | Entry condition | Exit condition | Status | Phase file |\n|---|---|---|---|---|---|---|---|---|\n| PHASE-01 | Test | REQ-01 | DD-01 | Gate | Accepted delivery baseline | Done | planned | not instantiated |\n\n## Delivery Coverage Self-Check\n\n- All in-scope delivery requirements assigned to one or more phases: YES\n- All required design/engineering decisions assigned to one or more phases: YES\n- All production-shaped gates assigned to delivery-level or phase-level evidence: YES\n- No future concrete `PHASE-xx.md` paths referenced unless the files exist: YES\n")
    (delivery / "unresolved-items.md").write_text("# Delivery Unresolved Items\n\n## Current Checkpoint Feed\n\n### Gated delivery items\n\nNone.\n\n### Non-gating delivery assumptions\n\nNone.\n\n### Technical-review delivery items\n\nNone.\n\n## Delivery Baseline Disposition\n\n| Item ID | Classification | Decision / disposition | Reflected in delivery authority? | Evidence / pointer |\n|---|---|---|---|---|\n\n## Phase / Session Inheritance\n\n| Item ID | Affects phase/session | Required inheritance action | Session unresolved item needed? | Status |\n|---|---|---|---|---|\n")


def mutate_delivery_baseline_with_session_scope_fails(root: Path) -> None:
    mutate_delivery_baseline_without_session_scope_passes(root)
    (root / "session" / "SESSION_SCOPE.md").write_text("# SESSION_SCOPE.md\n\nThis should not exist during delivery_baseline focus.\n")


def mutate_delivery_baseline_with_session_unresolved_fails(root: Path) -> None:
    mutate_delivery_baseline_without_session_scope_passes(root)
    (root / "session" / "unresolved-items.md").write_text("# unresolved-items.md\n\nDelivery-level unresolved items were incorrectly stored here.\n")


def mutate_delivery_baseline_with_session_requirements_fails(root: Path) -> None:
    mutate_delivery_baseline_without_session_scope_passes(root)
    (root / "session" / "REQUIREMENTS.md").write_text("# REQUIREMENTS.md\n\nDelivery-level requirements were incorrectly stored in the session surface.\n")


def mutate_delivery_baseline_with_session_design_fails(root: Path) -> None:
    mutate_delivery_baseline_without_session_scope_passes(root)
    (root / "session" / "DESIGN.md").write_text("# DESIGN.md\n\nDelivery-level design was incorrectly stored in the session surface.\n")


def mutate_delivery_baseline_with_delivery_optional_authority_passes(root: Path) -> None:
    mutate_delivery_baseline_without_session_scope_passes(root)
    delivery = root / "system" / "delivery" / "fixture-delivery"
    (delivery / "REQUIREMENTS.md").write_text("# REQUIREMENTS.md\n\nStatus: delivery-level optional requirements authority.\n")
    (delivery / "DESIGN.md").write_text("# DESIGN.md\n\nStatus: delivery-level optional design authority.\n")


def mutate_phase_entry_gate_table_only_fails(root: Path) -> None:
    write_delivery_artifacts(root, entry_criteria_scalar=False)


def write_ready_session_navigation_fixture(root: Path) -> None:
    """Populate current navigation, not accepted outcomes, in ready fixtures."""
    css = root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md'
    state = read_state(root)
    for key, value in (
        ('Active session scope', '`_hirmos/session/SESSION_SCOPE.md`'),
        ('Session unresolved register', '`_hirmos/session/unresolved-items.md`'),
        ('Next governed command', '`'+state['recommended_next_command']+'`'),
    ):
        i1c_set(css, key, value)
    if state.get('active_phase'):
        i1c_set(css, 'Active phase', '`'+state['active_phase']+'`')
    text = css.read_text()
    for kind, rel in (('Session Authorities', 'SESSION_SCOPE.md'), ('Evidence Sources', 'EVIDENCE.md'), ('Design Sources', 'DESIGN.md')):
        if not (root / 'session' / rel).is_file():
            continue
        text, count = re.subn(r'(?m)^\| ' + kind + r' \| none \|[^\n]*$',
            f'| {kind} | {state["session_id"]} | active | `_hirmos/session/{rel}` | Fixture current source |', text)
        assert count == 1, kind
    css.write_text(text)


def mutate_phase_session_baseline_fresh_ledger_passes(root: Path) -> None:
    write_delivery_artifacts(root, stale_post_continue_ledger=False, delivery_plan_current_phase_none=False)
    state = read_state(root)
    state["session_focus"] = "phase_session_baseline"
    state["active_phase"] = "_hirmos/system/delivery/fixture-delivery/phases/PHASE-01.md"
    write_state(root, state)
    write_ready_session_navigation_fixture(root)


def mutate_phase_session_baseline_stale_routing_log_fails(root: Path) -> None:
    write_delivery_artifacts(root, stale_post_continue_ledger=True, delivery_plan_current_phase_none=False)
    state = read_state(root)
    state["session_focus"] = "phase_session_baseline"
    state["active_phase"] = "_hirmos/system/delivery/fixture-delivery/phases/PHASE-01.md"
    write_state(root, state)
    write_ready_session_navigation_fixture(root)


def mutate_phase_session_baseline_stale_delivery_plan_current_phase_fails(root: Path) -> None:
    write_delivery_artifacts(root, stale_post_continue_ledger=False, delivery_plan_current_phase_none=True)
    state = read_state(root)
    state["session_focus"] = "phase_session_baseline"
    state["active_phase"] = "_hirmos/system/delivery/fixture-delivery/phases/PHASE-01.md"
    write_state(root, state)
    write_ready_session_navigation_fixture(root)


def mutate_delivery_baseline_active_wording_fails(root: Path) -> None:
    mutate_delivery_baseline_without_session_scope_passes(root)
    (root / "system" / "delivery" / "DELIVERY_PLAN.md").write_text("""# DELIVERY_PLAN.md

Status: READY_FOR_BASELINE_REVIEW

## Active Delivery

- Active delivery ID: fixture-delivery
- Active delivery scope: _hirmos/system/delivery/fixture-delivery/DELIVERY_SCOPE.md
""")


def mutate_root_accepted_requirements_without_governance_fails(root: Path) -> None:
    (root / "system" / "accepted-state" / "REQUIREMENTS.md").write_text("# REQUIREMENTS.md\n\nStatus: accepted requirements catalog.\n")


def mutate_root_accepted_requirements_with_governance_passes(root: Path) -> None:
    (root / "system" / "accepted-state" / "REQUIREMENTS.md").write_text("# REQUIREMENTS.md\n\nCumulative accepted requirements governance: ACTIVE\n\nStatus: explicitly governed cumulative accepted requirements baseline.\n")



def _write_generated_history_session(root: Path, *, checkpoint: bool = True, thin_iu: bool = False, null_timestamps: bool = False, no_iu: bool = False) -> Path:
    sess = root / "system" / "history" / "sessions" / "2026-01-01-iu-fixture"
    iu_dir = sess / "implementation-units"
    iu_dir.mkdir(parents=True, exist_ok=True)
    state = {
        "schema_version": "session-state-v1",
        "status": "archived",
        "session_id": "2026-01-01-iu-fixture",
        "lifecycle_stage": "implementation_complete",
        "created_at": None if null_timestamps else "2026-01-01T00:00:00Z",
        "updated_at": None if null_timestamps else "2026-01-01T00:10:00Z",
        "run_context": None if null_timestamps else {"run_started_at_utc": "2026-01-01T00:00:00Z", "source": "fixture"},
    }
    (sess / "SESSION_STATE.json").write_text(json.dumps(state, indent=2) + "\n")
    if checkpoint:
        (sess / "SESSION_LEDGER.md").write_text("""# SESSION_LEDGER.md

## PROD-L8.24 Pre-Execution Ledger Enforcement

### Pre-Material-Edit Ledger Row
Timestamp: 2026-01-01T00:01:00Z
Active session id: 2026-01-01-iu-fixture
Source phase/session authority: SESSION_SCOPE.md SR-01
IU files verified: implementation-units/IU-01.md
IU Set Authority Checkpoint present: YES
Authorization decision: IMPLEMENTATION_AUTHORIZED
IU_EXECUTION_AUTHORIZED: PASS
Active gate validator result: PASS
Active generated-artifact validation result: PASS
Material implementation started: NO
First material-edit command/event: NOT_STARTED
Retrospective checkpoint or IU expansion: NO
Evidence path(s): SESSION_LEDGER.md, implementation-units/IU-01.md

## PROD-L8.21 IU Set Authority Checkpoint
Authorization decision: IMPLEMENTATION_AUTHORIZED
IU files created before material edits: YES
Non-placeholder IU review: PASS
IU Set Coverage Map
| Source scope item | Source artifact | IU file(s) | Coverage status | Notes |
|---|---|---|---|---|
| SR-01 | SESSION_SCOPE.md | IU-01.md | COVERED | fixture |

## Material Edit Start Record
Timestamp: 2026-01-01T00:02:00Z
Command/trigger: fixture implementation
Files/areas about to be edited: app/fixture.ts
Authorization pointer: Pre-Material-Edit Ledger Row
""")
    else:
        (sess / "SESSION_LEDGER.md").write_text("# SESSION_LEDGER.md\n\nImplementation completed.\n")
    if no_iu:
        return sess
    if thin_iu:
        (iu_dir / "IU-01.md").write_text("# IU-01\nStatus: complete\nObjective: fixture\nPre-Execution: IU created before code changes — YES\n")
    else:
        (iu_dir / "IU-01.md").write_text("""# IU-01 — Fixture Implementation Unit

## 1. Unit Identity
- Unit ID: IU-01
- Objective source: fixture
- Source Scope item(s): SR-01

## 2. Unit Scope
### Objective
Implement fixture behavior.
### Context
Fixture context.
### In Scope
- Fixture file change.
### Out of Scope
- Unrelated work.
### Files / Areas
- app/fixture.ts
### Preservation Rules
- Preserve fixture boundaries.
### Implementation Requirements
- Implement the requested fixture behavior.
### Automated Testing Posture
- Unit-test posture: NOT_APPLICABLE
- Existing repository test framework / conventions: fixture-only validator regression
- If NOT_APPLICABLE or COVERED_ELSEWHERE, rationale: framework validator fixture has no product behavior
### Verification Commands / Checks
- fixture check
### Evidence Requirements
- fixture evidence
### Runtime Integration Posture
| Area | Authorized posture | Allowed fallback | Required environment/config | Evidence required |
|---|---|---|---|---|
| fixture | boundary | none | none | command output |
### Binary Acceptance Criteria
| Criterion | Evidence required | Pass/Fail basis |
|---|---|---|
| fixture works | command output | pass/fail |

## 3. Pre-Execution Checks
| Check | Result | Evidence / notes |
|---|---|---|
| Unit authority record is non-placeholder | YES | fixture |
| Failure / route-back condition recorded | YES | route back if fixture check fails |

## 4. Execution Record
### Failure / route-back condition
Route back if required fixture verification fails.
### Actions Performed
Pending.
""")
    return sess


def mutate_generated_iu_session_missing_checkpoint_fails(root: Path) -> None:
    _write_generated_history_session(root, checkpoint=False, thin_iu=False)


def mutate_generated_iu_session_thin_iu_fails(root: Path) -> None:
    _write_generated_history_session(root, checkpoint=True, thin_iu=True)


def mutate_generated_archived_session_null_timestamps_fails(root: Path) -> None:
    _write_generated_history_session(root, checkpoint=True, thin_iu=False, null_timestamps=True, no_iu=True)



def mutate_generated_iu_session_retrospective_cleanup_fails(root: Path) -> None:
    sess = _write_generated_history_session(root, checkpoint=True, thin_iu=False)
    p = sess / "SESSION_LEDGER.md"
    p.write_text(p.read_text() + "\n## Close Cleanup\nAdding the required IU authority checkpoint to satisfy the validator.\n")


def mutate_generated_phase_missing_review_gate_fails(root: Path) -> None:
    phase = root / "system" / "delivery" / "fixture-delivery" / "phases" / "PHASE-01.md"
    phase.parent.mkdir(parents=True, exist_ok=True)
    phase.write_text("""# PHASE-01
Lifecycle status: ACCEPTED

## Binary Exit Criteria
| Criterion | Status |
|---|---|
| fixture | PASS |
""")


def mutate_generated_current_state_placeholder_row_fails(root: Path) -> None:
    css = root / "system" / "accepted-state" / "CURRENT_SYSTEM_STATE.md"
    css.write_text(css.read_text() + """

## 6. Source Artifact Index
| Source class | Source path | Status | Notes |
|---|---|---|---|
| | delivery / session / archive / generated synthesis | active / accepted / archived / superseded / not source authority | |
""")



# PROD-L8.31A generated-run mechanical gate fixture helpers

def _l831a_full_bootstrap() -> str:
    lines = ["# BOOTSTRAP_REPORT.md", "", "## Bootstrap Discipline Answers", ""]
    for i in range(1, 17):
        lines += [
            f"Q{i} — Fixture bootstrap question {i}",
            "Answer: Fixture answer written again for this session from durable sources.",
            "Source: _hirmos/core/bootstrap.md; _hirmos/session/SESSION_STATE.json",
            "Answer basis: ANSWERED_FROM_CURRENT_AND_CORE_SOURCES",
            "",
        ]
    return "\n".join(lines) + "\n"


def _l831a_write_generated_session(root: Path, name: str = "2026-01-02-l831a-fixture", *, bootstrap: str | None = None, scope: str = "", execution: str = "", iu_bodies: list[str] | None = None, continuation_pass: int = 0) -> Path:
    sess = root / "system" / "history" / "sessions" / name
    (sess / "bootstrap").mkdir(parents=True, exist_ok=True)
    (sess / "implementation-units").mkdir(parents=True, exist_ok=True)
    (sess / "SESSION_STATE.json").write_text(json.dumps({
        "schema_version": "session-state-v1",
        "status": "archived",
        "session_id": name,
        "lifecycle_stage": "implementation_complete" if "implementation_complete" in execution.lower() else "implementation_readiness",
        "continuation_pass": continuation_pass,
        "created_at": "2026-01-02T00:00:00Z",
        "updated_at": "2026-01-02T00:10:00Z",
        "run_context": {"run_started_at_utc": "2026-01-02T00:00:00Z", "source": "fixture"},
    }, indent=2) + "\n")
    (sess / "bootstrap" / "BOOTSTRAP_REPORT.md").write_text(bootstrap if bootstrap is not None else _l831a_full_bootstrap())
    (sess / "SESSION_SCOPE.md").write_text(scope or "# SESSION_SCOPE.md\n")
    (sess / "SESSION_LEDGER.md").write_text(execution or "# SESSION_LEDGER.md\n")
    if iu_bodies:
        for idx, body in enumerate(iu_bodies, 1):
            (sess / "implementation-units" / f"IU-{idx:02d}.md").write_text(body)
    return sess


def _l831a_incomplete_bootstrap() -> str:
    return """# BOOTSTRAP_REPORT.md

## Bootstrap Discipline Answers

Q1 — Only one answer
Answer: incomplete fixture answer.
Source: _hirmos/core/bootstrap.md
Answer basis: ANSWERED_FROM_CORE_PROTOCOLS
"""


def _l831a_thin_iu() -> str:
    return """# IU-01
Status: complete
Objective: thin fixture
Contract sealed before material edits: YES
"""



def _full_fixture_iu(
    *, label: str = "L8.32K",
    unit_result: str = "PASS — Evidence: active gate validator result PASS and fixture validation output.",
) -> str:
    sections = [
        f"# IU-01 — {label} Fixture Implementation Unit",
        "",
        "## PROD-L8.21 Minimum IU Contract",
        "",
        "## Unit Identity / Contract Metadata",
        "- Unit ID: IU-01",
        "- Contract sealed before material edits: YES",
        "",
        "## Unit Scope / Authority",
        "### Objective",
        f"Implement the {label} fixture behavior.",
        "### Source Scope",
        "- SR-01 from SESSION_SCOPE.md",
        "### In Scope",
        "- Fixture implementation only.",
        "### Out of Scope",
        "- Any unrelated behavior.",
        "### Files / Areas",
        "- app/fixture.ts",
        "",
        "## Implementation Requirements",
        "- Implement fixture behavior exactly.",
        "- Preserve route-back conditions.",
        "",
        "## Automated Testing Posture",
        "- Unit-test posture: NOT_APPLICABLE",
        "- Existing repository test framework / conventions: fixture-only validator regression",
        "- If NOT_APPLICABLE or COVERED_ELSEWHERE, rationale: framework validator fixture has no product behavior",
        "",
        "## Verification Commands / Checks",
        "- fixture verification check",
        "",
        "## Evidence Requirements",
        "- Provide command output for fixture validation.",
        "",
        "## Runtime Integration Posture",
        "| Area | Authorized posture | Evidence required |",
        "|---|---|---|",
        "| fixture | local only | validator output |",
        "",
        "## Binary Acceptance Criteria",
        "| Criterion | Status | Evidence |",
        "|---|---|---|",
        "| fixture passes | PENDING | validator output |",
        "",
        "## Pre-Execution Checks",
        "| Check | Result | Evidence / notes |",
        "|---|---|---|",
        "| Full IU contract sections populated before material edits | YES | fixture |",
        "| Failure / route-back condition recorded | YES | fixture |",
        "",
        "## Execution Record",
        "### Actions Performed",
        "- Pending until IU execution is authorized.",
        "### Files / Artifacts Changed",
        "- Pending.",
        "### Validation / Checks Performed",
        "- Pending.",
        "### Claim Evidence Produced",
        "- Pending.",
        "### Execution Result",
        "- Pending.",
        "",
        "## Unit Review",
        "### Request-to-Result Review",
        "- Pending.",
        "### Validation Review",
        "- Pending.",
        "### Claim Reconciliation",
        "- Pending.",
        "### Unit Result",
        f"Unit Result: {unit_result}",
        "",
        "## Retries",
        "- None.",
    ]
    for i in range(7):
        sections.append(f"LLM Write Permission: fixture permission {i+1}")
    return "\n".join(sections) + "\n"

def mutate_l831_generated_session_incomplete_bootstrap_fails(root: Path) -> None:
    _l831a_write_generated_session(
        root,
        name="2026-01-02-l831a-incomplete-bootstrap",
        bootstrap=_l831a_incomplete_bootstrap(),
        execution="# SESSION_LEDGER.md\n\nStarted generated session.\n",
    )


def mutate_l831_planned_ius_no_files_fails(root: Path) -> None:
    _l831a_write_generated_session(
        root,
        name="2026-01-02-l831a-planned-no-iu",
        scope="# SESSION_SCOPE.md\n\n## PROD-L8.31 Planned IU Count Gate\nImplementation units required: YES\nPlanned IU count: 3\nImplementation may begin before full IU artifacts exist: NO\n",
        execution="# SESSION_LEDGER.md\n\nIU mode / IU planned: YES\nPlanned IU count: 3\n",
    )


def mutate_l831_initial_iu_baseline(root: Path) -> None:
    mutate_single_session_not_applicable_readiness(root)
    state = read_state(root)
    state["continuation_pass"] = 0
    state["session_focus"] = "session_baseline"
    state["active_authority"] = "_hirmos/session/SESSION_SCOPE.md"
    write_state(root, state)
    scope = root / "session/SESSION_SCOPE.md"
    scope.write_text(scope.read_text() + """
## Session Identity
- Scope status: UNDER_BASELINE_REVIEW

## Authorized Scope / Outcome
- Baseline acceptance authority recorded: PENDING

## IU Planning
- Implementation units required: YES
- Planned IU count: 4
- Phase acceptance may be claimed by this session: NO (no phases)
""")
    (root / "session/SESSION_LEDGER.md").write_text("""# Session Ledger

## Start / Baseline Pre-Edit Gate
| Gate | Status | Authority source | Evidence pointer |
|---|---|---|---|
| BASELINE_ACCEPTED_OR_AMENDED | PENDING | user continuation | proposed scope |
| PRE_MATERIAL_EDIT_GATE | PENDING | later authority | proposed scope |

## IU Planning / IU Execution Boundary Record
| Gate | Status |
|---|---|
| IU_PLANNING_COMPLETE | PENDING |
| IU_EXECUTION_AUTHORIZED | PENDING |

## Material Edit Start Record
- Status: NOT_STARTED
""")
    from _fixture_support import write_empty_unresolved_review_fixture
    write_empty_unresolved_review_fixture(root)
    write_ready_session_navigation_fixture(root)


def mutate_l831_claimed_plan_without_iu_files(root: Path) -> None:
    mutate_l831_initial_iu_baseline(root)
    ledger = root / "session/SESSION_LEDGER.md"
    ledger.write_text(ledger.read_text().replace(
        "| IU_PLANNING_COMPLETE | PENDING |", "| IU_PLANNING_COMPLETE | PASS |"
    ))


def mutate_l831_thin_ius_fail(root: Path) -> None:
    _l831a_write_generated_session(
        root,
        name="2026-01-02-l831a-thin-ius",
        scope="# SESSION_SCOPE.md\n\n## 1. Session Identity\n\n- Scope status: ACCEPTED\n\n## 3. Authorized Scope / Outcome\n\n- Baseline acceptance authority recorded: YES\n- Material project/source edit authorization: REQUIRES_IU_EXECUTION_AUTHORIZATION\n\nImplementation units required: YES\nPlanned IU count: 1\n",
        execution="""# SESSION_LEDGER.md

## Start / Baseline Pre-Edit Gate
| Gate | Required before | Status | Authority source | Evidence pointer | Next allowed transition |
|---|---|---|---|---|---|
| BASELINE_ACCEPTED_OR_AMENDED | material project/source edits | PASS | user continuation + `SESSION_SCOPE.md` status | Continuation Pass Register | IU planning |

## Continuation Pass Register
| Pass | Command | Pass type | Scope effect | SESSION_SCOPE.md impact | Artifacts updated | Evidence pointer | Result | Next governed command |
|---:|---|---|---|---|---|---|---|---|
| 1 | hirmos continue | ACCEPTANCE_ONLY | BASELINE_ACCEPTED | BASELINE_ACCEPTED | SESSION_SCOPE.md SESSION_LEDGER.md | fixture | PASS | hirmos continue |

## PROD-L8.21 IU Set Authority Checkpoint
Authorization decision: IMPLEMENTATION_AUTHORIZED
IU files created before material edits: YES
Non-placeholder IU review: PASS

Execution Result: PASS
Unit Review: PASS
Request-to-Result Review: PASS
Validation Review: PASS
Claim Reconciliation: PASS
Unit Result: PASS
""",
        iu_bodies=[_l831a_thin_iu()],
    )


def mutate_l831_lifecycle_claim_without_active_validation_fails(root: Path) -> None:
    _l831a_write_generated_session(
        root,
        name="2026-01-02-l831a-no-active-validation",
        execution="# SESSION_LEDGER.md\n\nimplementation_complete\n\n## PROD-L8.31 Generated-Run Mechanical Gate Record — Pass 0 (pre-close)\n| Gate | Value |\n|---|---|\n| Mechanical gate decision: PASS / FAIL / BLOCKED | PASS |\n",
    )


def mutate_l831_lifecycle_claim_without_mechanical_gate_fails(root: Path) -> None:
    _l831a_write_generated_session(
        root,
        name="2026-01-02-l831a-no-mechanical-record",
        execution="# SESSION_LEDGER.md\n\nimplementation_complete\nActive generated-artifact validation result: PASS\n",
    )



def mutate_l832k_material_edit_before_iu_execution_authorized_fails(root: Path) -> None:
    _l831a_write_generated_session(
        root,
        name="2026-01-02-l832k-material-before-auth",
        scope="# SESSION_SCOPE.md\n\nImplementation units required: YES\nPlanned IU count: 1\nImplementation may begin before full IU artifacts exist: NO\n",
        execution="""# SESSION_LEDGER.md

## PROD-L8.21 IU Set Authority Checkpoint
Authorization decision: IMPLEMENTATION_AUTHORIZED
IU files created before material edits: YES
Non-placeholder IU review: PASS
IU Set Coverage Map
| Source scope item | Source artifact | IU file(s) | Coverage status | Notes |
|---|---|---|---|---|
| SR-01 | SESSION_SCOPE.md | IU-01.md | COVERED | fixture |

## IU Planning / IU Execution Boundary Record
| Gate | Required before | Status | Authority source | Evidence pointer | Next allowed transition |
|---|---|---|---|---|---|
| IU_PLANNING_COMPLETE | before IU plan review checkpoint | PASS | implementation-units/IU-01.md | validation PASS | pause for IU Plan Review |

## Material Edit Start Record
Timestamp: 2026-01-02T00:02:00Z
Files/areas about to be edited: app/fixture.ts
""",
        iu_bodies=[_full_fixture_iu()],
    )


def mutate_l832k_lifecycle_claim_before_iu_execution_authorized_fails(root: Path) -> None:
    _l831a_write_generated_session(
        root,
        name="2026-01-02-l832k-lifecycle-before-auth",
        scope="# SESSION_SCOPE.md\n\n## 1. Session Identity\n\n- Scope status: ACCEPTED\n\n## 3. Authorized Scope / Outcome\n\n- Baseline acceptance authority recorded: YES\n- Material project/source edit authorization: REQUIRES_IU_EXECUTION_AUTHORIZATION\n\nImplementation units required: YES\nPlanned IU count: 1\n",
        execution="""# SESSION_LEDGER.md

## Start / Baseline Pre-Edit Gate
| Gate | Required before | Status | Authority source | Evidence pointer | Next allowed transition |
|---|---|---|---|---|---|
| BASELINE_ACCEPTED_OR_AMENDED | material project/source edits | PASS | user continuation + `SESSION_SCOPE.md` status | Continuation Pass Register | IU planning |

## Continuation Pass Register
| Pass | Command | Pass type | Scope effect | SESSION_SCOPE.md impact | Artifacts updated | Evidence pointer | Result | Next governed command |
|---:|---|---|---|---|---|---|---|---|
| 1 | hirmos continue | ACCEPTANCE_ONLY | BASELINE_ACCEPTED | BASELINE_ACCEPTED | SESSION_SCOPE.md SESSION_LEDGER.md | fixture | PASS | hirmos continue |

## PROD-L8.21 IU Set Authority Checkpoint
Authorization decision: IMPLEMENTATION_AUTHORIZED
IU files created before material edits: YES
Non-placeholder IU review: PASS
IU Set Coverage Map
| Source scope item | Source artifact | IU file(s) | Coverage status | Notes |
|---|---|---|---|---|
| SR-01 | SESSION_SCOPE.md | IU-01.md | COVERED | fixture |

Active generated-artifact validation result: PASS
implementation_complete
""",
        iu_bodies=[_full_fixture_iu()],
    )


def mutate_l832k_authorized_material_transition_passes(root: Path) -> None:
    sess = _l831a_write_generated_session(
        root,
        name="2026-01-02-l832k-authorized-transition",
        scope="# SESSION_SCOPE.md\n\n## 1. Session Identity\n\n- Scope status: ACCEPTED\n\n## 3. Authorized Scope / Outcome\n\n- Baseline acceptance authority recorded: YES\n- Material project/source edit authorization: REQUIRES_IU_EXECUTION_AUTHORIZATION\n\nImplementation units required: YES\nPlanned IU count: 1\n",
        execution="""# SESSION_LEDGER.md

## Start / Baseline Pre-Edit Gate
| Gate | Required before | Status | Authority source | Evidence pointer | Next allowed transition |
|---|---|---|---|---|---|
| BASELINE_ACCEPTED_OR_AMENDED | material project/source edits | PASS | user continuation + `SESSION_SCOPE.md` status | Continuation Pass Register | IU planning |

## Continuation Pass Register
| Pass | Command | Pass type | Scope effect | SESSION_SCOPE.md impact | Artifacts updated | Evidence pointer | Result | Next governed command |
|---:|---|---|---|---|---|---|---|---|
| 1 | hirmos continue | ACCEPTANCE_ONLY | BASELINE_ACCEPTED | BASELINE_ACCEPTED | SESSION_SCOPE.md SESSION_LEDGER.md | fixture | PASS | hirmos continue |
| 2 | hirmos continue | IU_EXECUTION_AUTHORIZATION | NO_SCOPE_CHANGE | NO_SCOPE_CHANGE | SESSION_LEDGER.md | User authorization to begin IU execution | PASS | hirmos continue |

## IU Planning / IU Execution Boundary Record
| Gate | Required before | Status | Authority source | Evidence pointer | Next allowed transition |
|---|---|---|---|---|---|
| IU_PLANNING_COMPLETE | before IU plan review checkpoint | PASS | implementation-units/IU-01.md | validation PASS | pause for IU Plan Review |
| IU_EXECUTION_AUTHORIZED | before material project/source edits | PASS | user accepted IU plan + sealed IU files | Continuation Pass Register pass 2 | implementation execution may start |

## PROD-L8.24 Pre-Execution Ledger Enforcement

### Pre-Material-Edit Ledger Row
Timestamp: 2026-01-02T00:01:00Z
Active session id: 2026-01-02-l832k-authorized-transition
Source phase/session authority: SESSION_SCOPE.md SR-01
IU files verified: implementation-units/IU-01.md
IU Set Authority Checkpoint present: YES
Authorization decision: IMPLEMENTATION_AUTHORIZED
IU_EXECUTION_AUTHORIZED: PASS
Active gate validator result: PASS
Active generated-artifact validation result: PASS
Material implementation started: NO
First material-edit command/event: NOT_STARTED
Retrospective checkpoint or IU expansion: NO
Evidence path(s): SESSION_LEDGER.md, implementation-units/IU-01.md

## PROD-L8.21 IU Set Authority Checkpoint
Authorization decision: IMPLEMENTATION_AUTHORIZED
IU files created before material edits: YES
Non-placeholder IU review: PASS
IU Set Coverage Map
| Source scope item | Source artifact | IU file(s) | Coverage status | Notes |
|---|---|---|---|---|
| SR-01 | SESSION_SCOPE.md | IU-01.md | COVERED | fixture |

## PROD-L8.32K Runtime Boundary Validation Record
Command file used: _hirmos/core/commands/continue.md
Active gate validator result: PASS
IU_EXECUTION_AUTHORIZED: PASS
Material project-file edits before authorization: NO
Transition claim allowed: YES

## Material Edit Start Record
Timestamp: 2026-01-02T00:02:00Z
Command/trigger: fixture implementation
Files/areas about to be edited: app/fixture.ts
Authorization pointer: Pre-Material-Edit Ledger Row

Implementation complete

## PROD-L8.31 Generated-Run Mechanical Gate Record — Pass 2 (pre-close)
| Gate | Value |
|---|---|
| Active generated-artifact validation result | PASS |
| Mechanical gate decision: PASS / FAIL / BLOCKED | PASS |
""",
        iu_bodies=[_full_fixture_iu()], continuation_pass=2,
    )
    state_path = sess / "SESSION_STATE.json"
    state = json.loads(state_path.read_text())
    state["lifecycle_stage"] = "closed"
    state_path.write_text(json.dumps(state, indent=2) + "\n")
    pre_close = {**state, "status": "active", "lifecycle_stage": "close_ready"}
    (sess / "PRE_CLOSE_SESSION_STATE.json").write_text(json.dumps(pre_close, indent=2) + "\n")

def mutate_l831_approved_carry_forward_without_source_fails(root: Path) -> None:
    cf = root / "system" / "accepted-state" / "CARRY_FORWARD.md"
    cf.write_text(cf.read_text() + """

## Fixture Bad Active Carry-Forward

- CF-01
  - Disposition: APPROVED_CARRY_FORWARD
  - Approval / deferral source: TBD
""")


def mutate_l831_current_state_pointer_concordance_fails(root: Path) -> None:
    delivery = root / "system" / "delivery" / "fixture-delivery"
    delivery.mkdir(parents=True, exist_ok=True)
    (delivery / "DELIVERY_SCOPE.md").write_text("""# DELIVERY_SCOPE.md

Delivery result: CLOSED_PARTIAL
Delivery accepted: yes
""")
    css = root / "system" / "accepted-state" / "CURRENT_SYSTEM_STATE.md"
    css.write_text(css.read_text() + """

## Fixture Bad Generated Pointer
Next recommended phase: TBD
""")

def _shipped_bootstrap_report(root: Path) -> str:
    template = root / "core/templates/session/bootstrap/BOOTSTRAP_REPORT.md"
    return (
        template.read_text()
        .replace("PENDING / PASSED / FAILED", "PASSED", 1)
        .replace("PRECHECK_PASS / PRECHECK_WARNING / PRECHECK_BLOCKER", "PRECHECK_PASS", 1)
        .replace("<question summary>", "Fixture question")
        .replace("- Answer:\n", "- Answer: Fixture answer.\n")
        .replace("- Source:\n", "- Source: _hirmos/core/bootstrap.md\n")
        .replace("- Answer basis:\n", "- Answer basis: ANSWERED_FROM_CORE_PROTOCOLS\n")
    )


def _shipped_scope_coverage(root: Path) -> str:
    template = root / "core/templates/session/SESSION_SCOPE.md"
    coverage_fields = [
        line.split(" | ", 1)[0]
        for line in template.read_text().splitlines()
        if line.startswith(("- Answer:", "- Phase adoption coverage result:", "- Coverage result:", "- Satisfaction result:"))
        and ": YES | NO | PARTIAL" in line
    ]
    if len(coverage_fields) != 3:
        raise ValueError("expected three scope coverage and satisfaction fields")
    return "\n".join(coverage_fields)


def mutate_shipped_bootstrap_and_scope_pass(root: Path) -> None:
    mutate_single_session_not_applicable_readiness(root)
    session = root / "session"
    (session / "bootstrap/BOOTSTRAP_REPORT.md").write_text(_shipped_bootstrap_report(root))
    scope = session / "SESSION_SCOPE.md"
    scope.write_text(scope.read_text() + "\n" + _shipped_scope_coverage(root) + "\n")


def mutate_shipped_bootstrap_missing_answer(root: Path) -> None:
    mutate_shipped_bootstrap_and_scope_pass(root)
    report = root / "session/bootstrap/BOOTSTRAP_REPORT.md"
    text = report.read_text()
    start = text.index("\nQ16.")
    end = text.index("\nIf current artifacts", start)
    report.write_text(text[:start] + text[end:])


def mutate_shipped_bootstrap_forbidden_shortcut(root: Path) -> None:
    mutate_shipped_bootstrap_and_scope_pass(root)
    report = root / "session/bootstrap/BOOTSTRAP_REPORT.md"
    report.write_text(report.read_text().replace("Fixture answer.", "See prior session.", 1))


def mutate_shipped_bootstrap_missing_source(root: Path) -> None:
    mutate_shipped_bootstrap_and_scope_pass(root)
    report = root / "session/bootstrap/BOOTSTRAP_REPORT.md"
    report.write_text(report.read_text().replace("- Source: _hirmos/core/bootstrap.md\n", "", 1))


def mutate_shipped_bootstrap_invalid_basis(root: Path) -> None:
    mutate_shipped_bootstrap_and_scope_pass(root)
    report = root / "session/bootstrap/BOOTSTRAP_REPORT.md"
    report.write_text(report.read_text().replace(
        "- Answer basis: ANSWERED_FROM_CORE_PROTOCOLS",
        "- Answer basis: INVALID_FIXTURE_BASIS",
        1,
    ))


def write_shipped_delivery_artifacts(root: Path, *, phase: bool = True, **kwargs) -> None:
    write_delivery_artifacts(root, **kwargs)
    template = (root / "core/templates/session/SESSION_SCOPE.md").read_text()

    def fill_section(heading: str, next_heading: str, fields: dict[str, str]) -> str:
        start = template.index(heading)
        end = template.index(next_heading, start)
        block = template[start:end]
        for label, value in fields.items():
            block, count = re.subn(rf"(?m)^- {re.escape(label)}:[^\n]*$", f"- {label}: {value}", block)
            assert count == 1, label
        return block

    delivery = "_hirmos/system/delivery/fixture-delivery"
    phase_path = f"{delivery}/phases/PHASE-01.md"
    scope = root / "session/SESSION_SCOPE.md"
    # Use the shipped routing and adoption sections. Keep the fixture's
    # unrelated testing posture and phase review evidence intact.
    original = scope.read_text()
    rest = original[original.index("## Phase Entry Gate Evidence"):]
    scope.write_text("# Session Scope\n\n" + fill_section(
        "## 6. Delivery Shape Decision", "## 7. Production-Shaped Engineering Gate",
        {"Shape": "MULTI_SESSION_DELIVERY_WITH_PHASE_FILES" if phase else "MULTI_SESSION_DELIVERY"},
    ) + fill_section(
        "### Active Durable Phase Adoption", "### Phase Entry Gate Evidence",
        {"Adoption status": "ADOPTED" if phase else "NOT_APPLICABLE",
         "Phase adoption coverage result": "YES" if phase else "NOT_APPLICABLE"},
    ) + fill_section(
        "## Delivery-Governed Adoption", "## Implementation Shape Preview Reconciliation",
        {"Delivery scope": f"`{delivery}/DELIVERY_SCOPE.md`",
         "Active phase": f"`{phase_path}`" if phase else "NOT_APPLICABLE"},
    ) + rest)
    state = read_state(root)
    state.update(
        session_focus="implementation" if kwargs.get("close_transaction") else (
            "phase_session_baseline" if phase else "session_baseline"
        ),
        active_delivery_id="fixture-delivery",
        active_delivery_scope=f"{delivery}/DELIVERY_SCOPE.md",
        active_phase=phase_path if phase else None,
    )
    write_state(root, state)
    if not kwargs.get("close_transaction"):
        write_ready_session_navigation_fixture(root)
    if not phase:
        (root / "system/delivery/fixture-delivery/phases/PHASE-01.md").unlink()
        css = root / "system/accepted-state/CURRENT_SYSTEM_STATE.md"
        css.write_text(css.read_text().replace(f"Active phase: {phase_path}", "Active phase: none"))


def mutate_shipped_phase_missing_adopted_pointer(root: Path) -> None:
    write_shipped_delivery_artifacts(root)
    scope = root / "session/SESSION_SCOPE.md"
    scope.write_text(scope.read_text().replace(
        "- Active phase: `_hirmos/system/delivery/fixture-delivery/phases/PHASE-01.md`",
        "- Active phase:",
    ))


def mutate_shipped_phase_multiple_adopted_pointers(root: Path) -> None:
    write_shipped_delivery_artifacts(root)
    scope = root / "session/SESSION_SCOPE.md"
    phase = "_hirmos/system/delivery/fixture-delivery/phases/PHASE-01.md"
    other = phase.replace("PHASE-01.md", "PHASE-02.md")
    scope.write_text(scope.read_text().replace(
        f"- Active phase: `{phase}`", f"- Active phase: `{phase}` and `{other}`"
    ))


def mutate_shipped_phase_contradictory_machine_pointer(root: Path) -> None:
    write_shipped_delivery_artifacts(root)
    state = read_state(root)
    state["active_phase"] = state["active_phase"].replace("PHASE-01.md", "PHASE-02.md")
    write_state(root, state)


def mutate_shipped_phase_route_from_state(root: Path) -> None:
    write_shipped_delivery_artifacts(root, phase_status="BLOCKED")
    scope = root / "session/SESSION_SCOPE.md"
    scope.write_text(scope.read_text().replace("- Shape: MULTI_SESSION_DELIVERY_WITH_PHASE_FILES",
                                               "- Shape:"))
    state = read_state(root)
    state["session_focus"] = "implementation"
    write_state(root, state)


def mutate_shipped_scope_delivery_without_paths(root: Path) -> None:
    mutate_shipped_bootstrap_and_scope_pass(root)
    scope = root / "session/SESSION_SCOPE.md"
    scope.write_text(scope.read_text().replace(
        "Delivery governance active: NOT_APPLICABLE",
        "Delivery governance active: YES\n\n## Active Durable Phase Adoption\nAdoption status: ADOPTED",
    ))


def mutate_shipped_iu_unit_result_passes(root: Path) -> None:
    mutate_l832k_authorized_material_transition_passes(root)
    session = root / "system/history/sessions/2026-01-02-l832k-authorized-transition"
    template = root / "core/templates/session/implementation-units/IU.md"
    iu = session / "implementation-units/IU-01.md"
    # Reuse the authorized completed-session fixture and instantiate the
    # shipped Unit Result section inside its existing Unit Review.
    unit_result = template.read_text().split("### Unit Result\n", 1)[1].split("## 6. Retries", 1)[0]
    unit_result = unit_result.replace("- Unit Result:\n", "- Unit Result: PASS\n")
    body = iu.read_text()
    start = body.index("### Unit Result\n") + len("### Unit Result\n")
    end = body.index("## Retries", start)
    iu.write_text(body[:start] + unit_result + body[end:])


def mutate_shipped_iu_missing_unit_result(root: Path) -> None:
    mutate_shipped_iu_unit_result_passes(root)
    iu = root / "system/history/sessions/2026-01-02-l832k-authorized-transition/implementation-units/IU-01.md"
    iu.write_text(iu.read_text().replace("- Unit Result: PASS\n", "- Unit Result:\n"))


# retained marker: accepted-state index reappears
# IMP-01 I1b: the same words are legitimate project evidence and defects in
# framework doctrine. Build the forbidden tokens only in disposable fixtures.
def i1b_marker_text():
    return '\n'.join([
        'legacy-' + 'compatible', 'SESSION_' + 'CONTRACT.md',
        'src/core/' + 'runtime/scheduler.py', 'old' + '.packet' + '.md',
        'reference to _' + 'internal/notes', 'source at _' + 'workspace/reference',
        'canonical surfaced-' + 'output hashes', 'Menu' + 'Gen',
    ]) + '\n'


def i1b_consumer_text(root: Path) -> None:
    mutate_l831_initial_iu_baseline(root)
    marker = '\n## Historical comparison / project vocabulary\n\n' + i1b_marker_text()
    for rel in ('session/SESSION_SCOPE.md', 'session/SESSION_LEDGER.md',
                'system/accepted-state/CURRENT_SYSTEM_STATE.md', 'system/accepted-state/CARRY_FORWARD.md',
                'inputs/README.md', 'inputs/uploads/README.md'):
        p = root / rel
        p.write_text(p.read_text() + marker)
    # Unreconciled inputs can even contain instructions from another framework.
    (root / 'inputs/references/old-method.md').write_text(marker)
    d = root / 'system/delivery/source-notes'; d.mkdir(parents=True)
    (d / 'notes.md').write_text(marker)
    h = root / 'system/history/source-notes.md'; h.write_text(marker)


def i1b_independent_extension_text(root: Path, *, invalid=False) -> None:
    src = root / 'extensions/design-agent'
    dst = root / 'extensions/fixture-independent'
    cap = 'fixture-req'
    dst.mkdir()
    (dst / 'entrypoints').mkdir()
    (dst / 'entrypoints/default.md').write_text((src / 'entrypoints/default.md').read_text() + '\n' + i1b_marker_text())
    ext = json.loads((src / 'extension.json').read_text())
    ext.update(id='fixture-independent', capabilities=[cap])
    (dst / 'extension.json').write_text(json.dumps(ext))
    old = src / 'capabilities/requirements-design'
    new = dst / 'capabilities' / cap
    shutil.copytree(old, new)
    manifest = json.loads((new / 'capability.json').read_text())
    manifest.update(id='not-the-directory' if invalid else cap, extension='fixture-independent')
    (new / 'capability.json').write_text(json.dumps(manifest))
    entry = new / 'entrypoints/default.md'
    entry.write_text(entry.read_text() + '\n' + i1b_marker_text())


def i1b_framework_marker(root: Path, marker: str) -> None:
    # Extra doctrine file: the static checks must still examine it.
    (root / 'core/protocol/fixture-doctrine.md').write_text(marker + '\n')


def i1b_cf_row(root: Path, source: str, *, second_missing=False, detached=False) -> None:
    cf = root / 'system/accepted-state/CARRY_FORWARD.md'
    text = cf.read_text()
    original = '| none | none | none | none | none | none | none | none | none | none |'
    row = '| CF-20261203-001 | risk | owner | Verify deployment | test evidence | fixture-session | CF-01 | fixture-session:CF-01 | ' + source + ' | ACTIVE |'
    if second_missing:
        row += '\n| CF-20261203-002 | risk | owner | Verify backup | log | fixture-session | CF-02 | fixture-session:CF-02 | none | ACTIVE |'
    assert text.count(original) == 1
    cf.write_text(text.replace(original, ('\n' if detached else '') + row))


def i1b_cf_examples_only(root: Path) -> None:
    i1b_cf_row(root, 'TBD')
    cf = root / 'system/accepted-state/CARRY_FORWARD.md'
    cf.write_text(cf.read_text() + '\n## Examples\n\nDirect user response approving deferral\n\n```text\nApproval / deferral source: invented sample\n```\n')


def i1b_cf_instruction_only(root: Path) -> None:
    cf = root / 'system/accepted-state/CARRY_FORWARD.md'
    cf.write_text(cf.read_text().replace('## Active Carry-Forward Register','## Example Active Carry-Forward Register',1))


def i1b_static_protocol_missing(root: Path) -> None:
    p = root / 'core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md'
    p.write_text(p.read_text().replace('Removal / Resolution Concordance Rule', 'Removal Rule'))


def i1b_inputs_readme_consumer_edit(root: Path) -> None:
    (root / 'inputs/README.md').write_text('Project-supplied input index.\n')


# I1c fixtures exercise the shipped navigation shape. Historical full close
# transactions are replayed separately using their original evidence.
def i1c_set(css, field, new):
    pattern = rf'(?m)^(\| {re.escape(field)} \| )[^|\n]*(\|[^\n]*)$'
    updated, count = re.subn(pattern, lambda m: m[1] + new + ' ' + m[2], css.read_text(), count=1)
    assert count == 1, field
    css.write_text(updated)


def i1c_archive(root, sid, verdict='ACCEPTED', *, accepted_pointer=False, date='2026-01-02', applied=None):
    css = root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md'
    archive = root / 'system/history/sessions' / sid
    archive.mkdir(parents=True, exist_ok=True)
    rel = f'_hirmos/system/history/sessions/{sid}'
    eligible = 'YES' if accepted_pointer else 'NO'
    applied = applied or ('YES' if verdict == 'ACCEPTED' else 'NO')
    (archive / 'SESSION_SCOPE.md').write_text('# Archived scope\n')
    (archive / 'ARCHIVE_MANIFEST.md').write_text(f'''# Archive manifest

## Archive Identity
| Field | Value |
|---|---|
| Session ID | {sid} |
| Archive date | {date} |

## Accepted-State Application
| Outcome class | Applied to accepted state? |
|---|---|
| Accepted outcomes | {applied} |

## Final Archive Verdict
| Field | Value |
|---|---|
| Archive manifest verdict | {verdict} |
| Latest archive pointer eligible for CURRENT_SYSTEM_STATE.md | {eligible} |
''')
    s = css.read_text()
    history = f'| {date} | {sid} | single-session | {"CLOSED_ACCEPTED" if verdict == "ACCEPTED" else verdict} | `{rel}/SESSION_SCOPE.md` | `{rel}/ARCHIVE_MANIFEST.md` | Scoped outcome recorded |\n'
    s = s.replace('| none | none | none | none | none | none | No governed work recorded |\n', '')
    s = s.replace('\n\nLedger rules:', '\n'+history+'\nLedger rules:')
    css.write_text(s)
    if accepted_pointer:
        for key, val in [('State version','1'), ('Last updated by session',sid), ('Last accepted close archive', f'`{rel}/`'), ('Last accepted session/archive',f'`{rel}/`'), ('Session ID',sid), ('Archive path', f'`{rel}/`'), ('Archive manifest',f'`{rel}/ARCHIVE_MANIFEST.md`'), ('Current system state version','1'), ('Accepted outcomes summary','Scoped result with traceable evidence')]:
            i1c_set(css, key, val)
    return css


def i1c_mutate(root, case):
    css = root / 'system/accepted-state/CURRENT_SYSTEM_STATE.md'
    if case == 'legacy seed':
        shutil.copyfile(root / 'core/templates/system/CURRENT_SYSTEM_STATE.md', css)
        return
    if case == 'delivery persists':
        delivery = root / 'system/delivery/next-work'
        delivery.mkdir(parents=True)
        (delivery / 'DELIVERY_SCOPE.md').write_text('# Delivery scope\nAuthority status: BASELINED\n')
        (delivery.parent / 'DELIVERY_PLAN.md').write_text('# Delivery plan\n')
        i1c_set(css,'Delivery governance active','YES')
        i1c_set(css,'Active delivery ID','next-work')
        i1c_set(css,'Active delivery scope','`_hirmos/system/delivery/next-work/DELIVERY_SCOPE.md`')
        i1c_set(css,'Delivery roadmap','`_hirmos/system/delivery/DELIVERY_PLAN.md`')
        return
    if case == 'fresh stale pointer':
        i1c_set(css,'Active session scope','`_hirmos/session/SESSION_SCOPE.md`')
        return
    if case == 'fresh wrong command':
        i1c_set(css,'Next governed command','`hirmos continue`')
        return
    if case == 'first partial':
        i1c_archive(root,'partial-1','PARTIAL')
        return
    css = i1c_archive(root,'accepted-1',accepted_pointer=True)
    if case == 'accepted':
        return
    if case == 'detached history':
        css.write_text(css.read_text().replace('| 2026-01-02 | accepted-1 |','\n| 2026-01-02 | accepted-1 |',1))
        return
    if case == 'later rejected':
        i1c_archive(root,'abort-2','ABORT_HISTORY_ONLY', date='2026-01-03')
        return
    if case == 'later partial':
        i1c_archive(root,'partial-2','PARTIAL',date='2026-01-03')
        return
    if case == 'later partial applied':
        i1c_archive(root,'partial-2','PARTIAL',accepted_pointer=True,date='2026-01-03',applied='YES')
        return
    if case in ('two accepted','stale latest'):
        old = css.read_text()
        i1c_archive(root,'accepted-2',accepted_pointer=True,date='2026-01-03')
        if case == 'stale latest':
            now = css.read_text()
            start = old.index('## 4. Accepted State Summary')
            css.write_text(old[:start] + now[now.index('## 4. Accepted State Summary'):])
        return
    if case == 'wrong archive':
        i1c_set(css,'Last accepted session/archive','`_hirmos/system/history/sessions/missing/`')
    elif case == 'wrong manifest':
        i1c_set(css,'Archive manifest','`_hirmos/system/history/sessions/accepted-1/SESSION_SCOPE.md`')
    elif case == 'missing history':
        css.write_text(re.sub(r'(?m)^\| 2026-01-02 \| accepted-1[^\n]*\n','',css.read_text()))
    elif case == 'missing source':
        css.write_text(css.read_text().replace('`_hirmos/system/history/sessions/accepted-1/SESSION_SCOPE.md`','none'))
    elif case == 'seed after close':
        shutil.copyfile(root / 'core/templates/system/CURRENT_SYSTEM_STATE.md',css)
    elif case == 'examples only':
        css.write_text('```markdown\n'+css.read_text()+'\n```\n')
    elif case == 'duplicate field':
        css.write_text(css.read_text().replace('| Active session scope | none | |','| Active session scope | none | |\n| Active session scope | `_hirmos/session/SESSION_SCOPE.md` | |',1))
    elif case == 'bad index reference':
        css.write_text(css.read_text().replace('| Archive Sources | none | not yet created | none |','| Archive Sources | accepted-1 | archived | `_hirmos/system/history/sessions/missing/ARCHIVE_MANIFEST.md` |',1))
    elif case == 'partial full claim':
        i1c_archive(root,'partial-2','PARTIAL',date='2026-01-03')
        css.write_text(css.read_text().replace('| partial-2 | single-session | PARTIAL |','| partial-2 | single-session | CLOSED_ACCEPTED |'))
    elif case == 'wrong archive identity':
        p = root / 'system/history/sessions/accepted-1/ARCHIVE_MANIFEST.md'
        p.write_text(p.read_text().replace('| Session ID | accepted-1 |','| Session ID | another-session |'))
    elif case == 'wrong version':
        i1c_set(css,'Current system state version','9')
    elif case == 'ineligible latest':
        p = root / 'system/history/sessions/accepted-1/ARCHIVE_MANIFEST.md'
        p.write_text(p.read_text().replace('eligible for CURRENT_SYSTEM_STATE.md | YES','eligible for CURRENT_SYSTEM_STATE.md | NO'))
    else:
        raise ValueError(case)


CASES = [
    Case("valid baseline", mutate_none, True, "PASS:"),
    Case("shipped bootstrap and scope shapes pass", mutate_shipped_bootstrap_and_scope_pass, True, "PASS:"),
    Case("shipped bootstrap missing answer fails", mutate_shipped_bootstrap_missing_answer, False, "bootstrap report missing Q16"),
    Case("shipped bootstrap shortcut fails", mutate_shipped_bootstrap_forbidden_shortcut, False, "forbidden memory/prior-bootstrap shortcut"),
    Case("shipped bootstrap missing source fails", mutate_shipped_bootstrap_missing_source, False, "does not include Answer/Source/Answer basis"),
    Case("shipped bootstrap invalid basis fails", mutate_shipped_bootstrap_invalid_basis, False, "invalid answer basis labels"),
    Case("shipped adopted phase passes readiness", write_shipped_delivery_artifacts, True, "PASS:"),
    Case("shipped adopted phase passes close", lambda root: write_shipped_delivery_artifacts(root, close_transaction=True), True, "PASS:"),
    Case("shipped non-phase delivery passes", lambda root: write_shipped_delivery_artifacts(root, phase=False), True, "PASS:"),
    Case("shipped phase BLOCKED fails", lambda root: write_shipped_delivery_artifacts(root, phase_status="BLOCKED"), False, "lifecycle status does not support implementation adoption"),
    Case("shipped phase entry gate FAIL fails", lambda root: write_shipped_delivery_artifacts(root, entry_gate_status="FAIL"), False, "phase entry gate status must be PASS"),
    Case("shipped phase missing durable plan fails", lambda root: write_shipped_delivery_artifacts(root, include_plan=False), False, "missing durable plan"),
    Case("shipped phase accepted-state pointer mismatch fails", lambda root: write_shipped_delivery_artifacts(root, current_state_matches=False), False, "pointer mismatch between SESSION_SCOPE.md and CURRENT_SYSTEM_STATE.md"),
    Case("shipped phase missing acceptance evidence fails", lambda root: write_shipped_delivery_artifacts(root, close_transaction=True, include_acceptance_evidence=False), False, "accepted outcome missing  Phase Acceptance Evidence Gate"),
    Case("shipped phase missing adoption pointer fails", mutate_shipped_phase_missing_adopted_pointer, False, "must cite durable Delivery Plan, Delivery Scope, and Phase paths"),
    Case("shipped phase multiple adoption pointers fail", mutate_shipped_phase_multiple_adopted_pointers, False, "must cite durable Delivery Plan, Delivery Scope, and Phase paths"),
    Case("shipped phase conflicting machine-state pointer fails", mutate_shipped_phase_contradictory_machine_pointer, False, "adopted phase pointer conflicts"),
    Case("shipped adopted phase remains checked after focus changes", mutate_shipped_phase_route_from_state, False, "lifecycle status does not support implementation adoption"),
    Case("explicit delivery without paths fails", mutate_shipped_scope_delivery_without_paths, False, "must cite durable Delivery Plan, Delivery Scope, and Phase paths"),
    Case("shipped IU result shape passes", mutate_shipped_iu_unit_result_passes, True, "PASS:"),
    Case("shipped IU with missing result fails", mutate_shipped_iu_missing_unit_result, False, "IU lacks evidence-backed Unit Result"),
    Case("L8.32K material edit before IU execution authorization fails", mutate_l832k_material_edit_before_iu_execution_authorized_fails, False, "PROD-L8.32K IU-mode material edit before IU_EXECUTION_AUTHORIZED"),
    Case("L8.32K lifecycle claim before IU execution authorization fails", mutate_l832k_lifecycle_claim_before_iu_execution_authorized_fails, False, "PROD-L8.32K IU-mode lifecycle transition claim before IU_EXECUTION_AUTHORIZED"),
    Case("L8.32K authorized material transition passes", mutate_l832k_authorized_material_transition_passes, True, "PASS:"),
    Case("idle stale SESSION_SCOPE", mutate_idle_stale_scope, False, "stale active-session"),
    Case("active missing unresolved-items", mutate_active_missing_unresolved_items, False, "missing canonical root artifact"),
    Case("unsupported legacy command", mutate_unsupported_legacy_command, False, "unsupported command"),
    Case("implementation readiness wrong recommendation", mutate_readiness_wrong_recommendation, False, "implementation_readiness"),
    Case("delivery governed active readiness passes", mutate_delivery_governed_active_readiness, True, "PASS:"),
    Case("single-session NOT_APPLICABLE readiness passes", mutate_single_session_not_applicable_readiness, True, "PASS:"),
    Case("delivery missing DELIVERY_SCOPE fails", mutate_delivery_missing_delivery_scope, False, "missing durable delivery scope"),
    Case("delivery legacy per-delivery plan path fails", mutate_delivery_legacy_per_delivery_plan_path, False, "durable roadmap/register"),
    Case("accepted-state legacy per-delivery plan pointer fails", mutate_accepted_state_legacy_per_delivery_plan_pointer, False, "legacy per-delivery plan path"),
    Case("archive manifest missing normalization fails", mutate_archive_manifest_missing_normalization, False, "Archived Session State Normalization"),
    Case("phase entry gate valid brownfield passes", mutate_phase_entry_gate_valid_brownfield, True, "PASS:"),
    Case("phase entry gate valid mixed passes", mutate_phase_entry_gate_valid_mixed, True, "PASS:"),
    Case("phase entry gate table-only evidence fails", mutate_phase_entry_gate_table_only_fails, False, "scalar evidence"),
    Case("phase session baseline fresh ledger passes", mutate_phase_session_baseline_fresh_ledger_passes, True, "PASS:"),
    Case("phase session baseline stale routing log fails", mutate_phase_session_baseline_stale_routing_log_fails, False, "routing log leaves phase-baseline PENDING"),
    Case("phase session baseline stale delivery plan current phase fails", mutate_phase_session_baseline_stale_delivery_plan_current_phase_fails, False, "Current phase as none"),
    Case("phase lifecycle status report missing fields fails", mutate_phase_status_report_missing_required_fields, False, "Phase Lifecycle Status Report"),
    Case("phase lifecycle status report complete passes", mutate_phase_status_report_complete, True, "PASS:"),
    Case("legacy capability entrypoint wrapper fails", mutate_legacy_capability_entrypoint_wrapper, False, "legacy capability entrypoint wrapper"),
    Case("delivery missing durable plan fails", mutate_delivery_missing_durable_plan, False, "missing durable plan"),
    Case("delivery uncertain at readiness fails", mutate_delivery_uncertain_at_readiness, False, "UNCERTAIN"),
    Case("delivery pointer mismatch fails", mutate_delivery_pointer_mismatch, False, "pointer mismatch"),
    Case("delivery close missing status transaction fails", mutate_delivery_close_missing_status_transaction, False, "missing status transaction"),
    Case("delivery close applied status passes", mutate_delivery_close_applied_status, True, "PASS:"),
    Case("phase partial close missing carry-forward fails", mutate_phase_partial_close_missing_carry_forward, False, "carry-forward obligations"),
    Case("phase partial close with carry-forward passes", mutate_phase_partial_close_with_carry_forward, True, "PASS:"),
    Case("phase accepted missing acceptance evidence fails", mutate_phase_accepted_missing_acceptance_evidence, False, "acceptance evidence"),
    Case("phase accepted with acceptance evidence passes", mutate_phase_accepted_with_acceptance_evidence, True, "PASS:"),
    Case("phase missing lifecycle status fails", mutate_phase_missing_lifecycle_status, False, "missing lifecycle status"),
    Case("phase blocked lifecycle status fails", mutate_phase_blocked_lifecycle_status, False, "lifecycle status"),
    Case("phase unknown type fails", mutate_phase_unknown_type, False, "UNKNOWN phase type"),
    Case("greenfield phase missing MVP boundary fails", mutate_greenfield_missing_mvp_boundary, False, "MVP boundary"),
    Case("brownfield phase missing preservation baseline fails", mutate_brownfield_missing_preservation_baseline, False, "Preservation baseline"),
    Case("mixed phase missing brownfield controls fails", mutate_mixed_missing_brownfield_controls, False, "Preservation baseline"),
    Case("delivery baseline without SESSION_SCOPE passes", mutate_delivery_baseline_without_session_scope_passes, True, "PASS:"),
    Case("delivery baseline with SESSION_SCOPE fails", mutate_delivery_baseline_with_session_scope_fails, False, "delivery_baseline focus must not create SESSION_SCOPE.md"),
    Case("delivery baseline with session unresolved fails", mutate_delivery_baseline_with_session_unresolved_fails, False, "delivery_baseline focus must store delivery unresolved items"),
    Case("delivery baseline with session REQUIREMENTS fails", mutate_delivery_baseline_with_session_requirements_fails, False, "delivery_baseline focus must store optional requirements authority"),
    Case("delivery baseline with session DESIGN fails", mutate_delivery_baseline_with_session_design_fails, False, "delivery_baseline focus must store optional design authority"),
    Case("delivery baseline with delivery optional authority passes", mutate_delivery_baseline_with_delivery_optional_authority_passes, True, "PASS:"),
    Case("delivery baseline active wording fails", mutate_delivery_baseline_active_wording_fails, False, "delivery wording conflict"),
    Case("root accepted-state requirements without governance fails", mutate_root_accepted_requirements_without_governance_fails, False, "default root accepted-state artifact exists"),
    Case("root accepted-state requirements with governance passes", mutate_root_accepted_requirements_with_governance_passes, True, "PASS:"),
    Case("generated IU session missing checkpoint fails", mutate_generated_iu_session_missing_checkpoint_fails, False, "missing SESSION_LEDGER marker"),
    Case("generated IU session thin IU fails", mutate_generated_iu_session_thin_iu_fails, False, "generated IU too thin"),
    Case("generated archived session null timestamps fails", mutate_generated_archived_session_null_timestamps_fails, False, "missing created_at"),
    Case("generated IU retrospective cleanup fails", mutate_generated_iu_session_retrospective_cleanup_fails, False, "retrospective IU governance"),
    Case("generated accepted phase missing review gate fails", mutate_generated_phase_missing_review_gate_fails, False, "missing concrete review gate"),
    Case("generated current state placeholder row fails", mutate_generated_current_state_placeholder_row_fails, False, "placeholder row"),
    Case("L8.31 incomplete bootstrap start gate fails", mutate_l831_generated_session_incomplete_bootstrap_fails, False, "generated session did not mechanically start"),
    Case("L8.31 initial IU baseline passes without IU files", mutate_l831_initial_iu_baseline, True, "PASS:"),
    Case("L8.31 claimed complete plan without IU files fails", mutate_l831_claimed_plan_without_iu_files, False, "planned IUs but no IU files exist"),
    Case("L8.31 planned IUs with no files fails", mutate_l831_planned_ius_no_files_fails, False, "planned IUs but no IU files exist"),
    Case("L8.31 thin IU files fail", mutate_l831_thin_ius_fail, False, "thin or placeholder IU files detected"),
    Case("L8.31 lifecycle claim without active validation fails", mutate_l831_lifecycle_claim_without_active_validation_fails, False, "requires exactly one readable Active generated-artifact validation result row"),
    Case("L8.31 lifecycle claim without mechanical gate record fails", mutate_l831_lifecycle_claim_without_mechanical_gate_fails, False, "lifecycle claim without mechanical gate record"),
    Case("L8.31 approved carry-forward without source fails", mutate_l831_approved_carry_forward_without_source_fails, False, "APPROVED_CARRY_FORWARD without explicit approval/deferral source"),
    Case("L8.31 current-state pointer placeholder fails", mutate_l831_current_state_pointer_concordance_fails, False, "placeholder next delivery/phase pointer"),
    Case("I1b consumer vocabulary and historical references pass", i1b_consumer_text, True, "PASS:"),
    Case("I1b independent extension vocabulary passes", i1b_independent_extension_text, True, "PASS:"),
    Case("I1b independent extension invalid manifest still fails", lambda root: i1b_independent_extension_text(root, invalid=True), False, "capability identity or summary invalid"),
    Case("I1b input index may contain consumer prose", i1b_inputs_readme_consumer_edit, True, "PASS:"),
    Case("I1b shipped non-shipping reference fails", lambda root: i1b_framework_marker(root, "_" + "internal/notes"), False, "non-shipping path"),
    Case("I1b shipped deprecated authority reference fails", lambda root: i1b_framework_marker(root, "SESSION_" + "CONTRACT.md"), False, "deprecated artifact/command reference"),
    Case("I1b shipped obsolete mechanism phrase fails", lambda root: i1b_framework_marker(root, "canonical surfaced-" + "output hashes"), False, "forbidden shipped-framework phrase"),
    Case("I1b shipped legacy marker fails", lambda root: i1b_framework_marker(root, "legacy-" + "compatible"), False, "first-version surface contains forbidden legacy marker"),
    Case("I1b shipped project-specific phrase fails", lambda root: i1b_framework_marker(root, "Menu" + "Gen"), False, "project-agnostic framework surface"),
    Case("I1b shipped obsolete packet path fails", lambda root: i1b_framework_marker(root, "src/core/" + "runtime/scheduler.py"), False, "obsolete runtime packet reference"),
    Case("I1b carry-forward actual approval passes without prose", lambda root: i1b_cf_row(root, "User close response 8 explicitly defers CF-01"), True, "PASS:"),
    Case("I1b carry-forward detached row actual approval passes", lambda root: i1b_cf_row(root, "User close response 8 explicitly defers CF-01", detached=True), True, "PASS:"),
    Case("I1b carry-forward missing source fails", lambda root: i1b_cf_row(root, ""), False, "APPROVED_CARRY_FORWARD without explicit approval/deferral source"),
    Case("I1b carry-forward approval category is not source", lambda root: i1b_cf_row(root, "accepted baseline clause"), False, "APPROVED_CARRY_FORWARD without explicit approval/deferral source"),
    Case("I1b carry-forward examples cannot grant approval", i1b_cf_examples_only, False, "APPROVED_CARRY_FORWARD without explicit approval/deferral source"),
    Case("I1b carry-forward one approval cannot cover another row", lambda root: i1b_cf_row(root, "User close response 8 explicitly defers CF-01", second_missing=True), False, "APPROVED_CARRY_FORWARD without explicit approval/deferral source"),
    Case("I1b carry-forward actual register missing fails", i1b_cf_instruction_only, False, "expected one active and one resolved carry-forward register table"),
    Case("I1b framework carry-forward rule still required", i1b_static_protocol_missing, False, "missing carry-forward lifecycle phrase: Removal / Resolution Concordance Rule"),
    Case("I1c legacy seed", lambda root: i1c_mutate(root, 'legacy seed'), True, "PASS:"),
    Case("I1c delivery persists", lambda root: i1c_mutate(root, 'delivery persists'), True, "PASS:"),
    Case("I1c first partial", lambda root: i1c_mutate(root, 'first partial'), True, "PASS:"),
    Case("I1c detached history", lambda root: i1c_mutate(root, "detached history"), True, "PASS:"),
    Case("I1c wrong archive identity", lambda root: i1c_mutate(root, "wrong archive identity"), False, "archive manifest session identity disagrees"),
    Case("I1c wrong version", lambda root: i1c_mutate(root, "wrong version"), False, "accepted version contradicts current state version"),
    Case("I1c accepted", lambda root: i1c_mutate(root, 'accepted'), True, "PASS:"),
    Case("I1c later rejected", lambda root: i1c_mutate(root, 'later rejected'), True, "PASS:"),
    Case("I1c later partial", lambda root: i1c_mutate(root, 'later partial'), True, "PASS:"),
    Case("I1c later partial applied", lambda root: i1c_mutate(root, 'later partial applied'), True, "PASS:"),
    Case("I1c two accepted", lambda root: i1c_mutate(root, 'two accepted'), True, "PASS:"),
    Case("I1c fresh stale pointer", lambda root: i1c_mutate(root, 'fresh stale pointer'), False, 'active session scope must be none'),
    Case("I1c fresh wrong command", lambda root: i1c_mutate(root, 'fresh wrong command'), False, 'not a single legal idle command'),
    Case("I1c stale latest", lambda root: i1c_mutate(root, 'stale latest'), False, 'demonstrably newer'),
    Case("I1c wrong archive", lambda root: i1c_mutate(root, 'wrong archive'), False, 'missing or out-of-root'),
    Case("I1c wrong manifest", lambda root: i1c_mutate(root, 'wrong manifest'), False, 'not a single applicable pointer'),
    Case("I1c missing history", lambda root: i1c_mutate(root, 'missing history'), False, 'missing outcome for archive'),
    Case("I1c missing source", lambda root: i1c_mutate(root, 'missing source'), False, 'has no session scope reference'),
    Case("I1c seed after close", lambda root: i1c_mutate(root, 'seed after close'), False, 'missing outcome for archive'),
    Case("I1c examples only", lambda root: i1c_mutate(root, 'examples only'), False, 'requires one owning table'),
    Case("I1c duplicate field", lambda root: i1c_mutate(root, 'duplicate field'), False, 'duplicate active session scope row'),
    Case("I1c bad index reference", lambda root: i1c_mutate(root, 'bad index reference'), False, 'Source Artifact Index: missing or out-of-root'),
    Case("I1c partial full claim", lambda root: i1c_mutate(root, 'partial full claim'), False, 'claims full acceptance'),
    Case("I1c ineligible latest", lambda root: i1c_mutate(root, 'ineligible latest'), False, 'no established eligible accepted outcome'),
]


def _assess(case: Case, result: ValidationResult) -> str | None:
    """Compare a validator run with the case expectation.

    Only a completed run can satisfy a case: an expected diagnostic printed
    before a timeout, interruption, launch failure or abnormal exit never
    counts as a validator rejection.
    """
    output = result.output
    if result.outcome == "timed_out":
        return f"{case.name}: validator did not complete: timed out (expected {'pass' if case.should_pass else 'rejection'}):\n{output}FAIL: validator fixture subprocess timed out"
    if result.outcome != "completed":
        return f"{case.name}: validator did not complete: {result.outcome}:\n{output}"
    if case.should_pass:
        if result.returncode != 0:
            return f"{case.name}: expected pass, got failure (exit {result.returncode}):\n{output}"
        return None
    if result.returncode == 0:
        return f"{case.name}: expected failure, got pass"
    if result.returncode != VALIDATOR_REJECTION_EXIT:
        how = f"killed by signal {-result.returncode}" if result.returncode < 0 else f"exit {result.returncode}"
        return f"{case.name}: validator ended abnormally ({how}), not a completed rejection (exit {VALIDATOR_REJECTION_EXIT}):\n{output}"
    diagnostics = (line.lower() for line in output.splitlines() if line.startswith("FAIL:"))
    if not any(case.expected.lower() in line for line in diagnostics):
        return f"{case.name}: no failure diagnostic mentions {case.expected!r}:\n{output}"
    return None


def _exercise_case(case: Case, case_dir: Path, timeout: float) -> str | None:
    fixture_root = case_dir / "_hirmos"
    try:
        shutil.copytree(ROOT, fixture_root, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    except Exception:
        return f"{case.name}: fixture setup failed:\n{traceback.format_exc()}"
    try:
        case.mutate(fixture_root)
    except Exception:
        return f"{case.name}: fixture mutation failed:\n{traceback.format_exc()}"
    return _assess(case, run_validator(fixture_root, timeout))


def _run_case(case: Case, parent: Path, timeout: float) -> tuple[str | None, str | None]:
    """Own one case end to end; return (assertion failure, cleanup failure).

    Never raises for ordinary errors. A cleanup failure keeps the case's
    resources and names them; it also stops the invocation root from being
    removed.
    """
    if STOP.event.is_set():
        return None, None
    try:
        case_dir = Path(tempfile.mkdtemp(prefix="case-", dir=parent))
    except Exception:
        return f"{case.name}: could not create the case directory:\n{traceback.format_exc()}", None
    try:
        failure = _exercise_case(case, case_dir, timeout)
    except CleanupError as exc:
        # The validator group could not be confirmed gone: keep its fixture.
        return None, f"{case.name}: {exc}; owned fixture left in place: {case_dir}"
    except Exception:
        # Raised outside run_validator, or by it only after its group was
        # confirmed gone, so no owned process can still use the case directory.
        failure = f"{case.name}: unexpected runner error:\n{traceback.format_exc()}"
    try:
        remove_owned_tree(case_dir)
    except CleanupError as exc:
        return failure, f"{case.name}: {exc}"
    return failure, None


def run_fixture_cases(
    cases: list[Case],
    *,
    workers: int,
    title: str,
    summary: str | None,
    report_each: bool = False,
) -> int:
    """Run cases with bounded parallelism inside one invocation-owned root.

    Returns 0 on success, 1 on assertion or cleanup failure, 2 on invalid
    configuration or an unsupported runtime, and 128 + signal number after
    SIGHUP/SIGINT/SIGTERM. The root is removed only when every submitted case
    reported its outcome and none reported a cleanup failure.
    """
    unsupported = lifecycle_support_error()
    if unsupported:
        print(f"FAIL: {title}: unsupported Python runtime: {unsupported}", flush=True)
        return 2
    try:
        timeout = validator_timeout_seconds()
    except ConfigError as exc:
        print(f"FAIL: {title}: configuration error: {exc}", flush=True)
        return 2
    failures: list[str] = []
    cleanup_failures: list[str] = []
    accounted = False
    STOP.reset()
    with stop_on_signals():
        root = Path(tempfile.mkdtemp(prefix=FIXTURE_PREFIX))
        pool = ThreadPoolExecutor(max_workers=max(1, min(workers, len(cases))))
        try:
            futures = {pool.submit(_run_case, case, root, timeout): case for case in cases}
            for future in as_completed(futures):
                name = futures[future].name
                try:
                    failure, cleanup_failure = future.result()
                except BaseException:
                    # Not expected: the case's resource state is unknown.
                    failure = f"{name}: case runner raised:\n{traceback.format_exc()}"
                    cleanup_failure = f"{name}: cleanup outcome unknown after the case runner raised"
                if cleanup_failure:
                    cleanup_failures.append(cleanup_failure)
                if failure:
                    failures.append(failure)
                if report_each and not STOP.event.is_set():
                    print(f"{'FAIL' if failure or cleanup_failure else 'PASS'}: {name}", flush=True)
            accounted = True
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
            if accounted and not cleanup_failures:
                try:
                    remove_owned_tree(root)
                except CleanupError as exc:
                    cleanup_failures.append(str(exc))
            else:
                if not accounted:
                    cleanup_failures.append("not every case reported its cleanup outcome")
                    # The exception propagating from here skips the report below.
                    print(f"FAIL: {title}: run aborted before every case reported; owned fixture root left in place: {root}", file=sys.stderr, flush=True)
                cleanup_failures.append(f"owned fixture root left in place: {root}")

    if STOP.event.is_set():
        if cleanup_failures:
            print(f"INTERRUPTED: {title}; owned temporary resources could not be removed:", flush=True)
            for item in cleanup_failures:
                print("- " + item.replace("\n", "\n "), flush=True)
        else:
            print(f"INTERRUPTED: {title}; owned fixtures removed", flush=True)
        return 128 + STOP.signum
    if failures or cleanup_failures:
        print(f"FAIL: {title}")
        for item in sorted(failures) + [f"cleanup failed: {item}" for item in cleanup_failures]:
            print("- " + item.replace("\n", "\n "))
        return 1
    if summary:
        print(f"PASS: {title} {summary}")
    return 0


def run_focused_cli(cases: list[Case], argv: list[str], *, label: str, title: str, case_title: str, workers: int) -> int:
    """Entry point shared by the focused runners: all cases, or ``--case NAME``."""
    if len(argv) == 3 and argv[1] == "--case":
        matching = [case for case in cases if case.name == argv[2]]
        if len(matching) != 1:
            print(f"FAIL: expected exactly one {label} focused case named {argv[2]!r}, found {len(matching)}")
            return 1
        return run_fixture_cases(matching, workers=1, title=case_title, summary=None, report_each=True)
    print(f"RUN: {len(cases)} {label} focused cases with bounded parallelism", flush=True)
    return run_fixture_cases(cases, workers=workers, title=title, summary=f"({len(cases)} cases)", report_each=True)


def main() -> int:
    try:
        workers = min(fixture_workers(), len(CASES))
    except ConfigError as exc:
        print(f"FAIL: HIRMOS validator regression fixtures: configuration error: {exc}")
        return 2
    return run_fixture_cases(
        CASES,
        workers=workers,
        title="HIRMOS validator regression fixtures",
        summary=f"({len(CASES)} cases, {workers} workers)",
    )


if __name__ == "__main__":
    raise SystemExit(main())
