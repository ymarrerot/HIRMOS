# phase-baseline

## Execution Contract

### Purpose

Instantiate the next phase authority just in time and prepare SESSION_SCOPE.md for the bounded phase/session.

### Produces

- focus-specific authority artifacts defined by `_hirmos/core/protocol/CAPABILITY_ROUTING.md`
- `_hirmos/session/SESSION_LEDGER.md` control updates

### Terminal States

- COMPLETED — required focus-specific authority is ready for the next checkpoint.
- NEEDS_USER_DECISION — the checkpoint has gated user-owned decisions.
- BLOCKED — required evidence or authority is missing.
- ROUTE_BACK_REQUIRED — current-state or delivery evidence invalidates the selected route.
- NOT_APPLICABLE — this focus is not active.

## Required behavior

1. Confirm `SESSION_STATE.json.session_focus` before producing artifacts.
2. Use the active authority and unresolved-item target required by `_hirmos/core/protocol/CAPABILITY_ROUTING.md`.
3. Do not create artifacts outside the selected focus. At a blocked entry before phase adoption, record the actual decision-only scope/testing posture and current unresolved obligations; put a non-required unit-test rationale on the separate `If NOT_APPLICABLE or COVERED_ELSEWHERE, rationale` field (not on the posture status line); IU applicability is not yet determined (`TO_BE_DETERMINED_AFTER_SCOPE_ACCEPTANCE` if explicitly needed). Do not record a concrete planned IU count/list or create full IU files for an unadopted phase. Once entry is authorized, prepare the actual phase/session baseline and determine the applicable implementation shape at that boundary.
4. Record capability status in `_hirmos/session/SESSION_LEDGER.md`.

## Activation triggers

- Active `SESSION_STATE.json.session_focus` matches this capability focus.
- Command routing requires this focus before the next governed checkpoint.

## Required inputs

- `_hirmos/session/SESSION_STATE.json`
- `_hirmos/session/SESSION_LEDGER.md`
- Current System State when available

## Execution controls contributed

- active-authority control
- focus-specific checkpoint control
- unresolved-item target control

## Canonical interaction posture visibility

Apply the shared interaction-posture rules in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md` and the canonical posture authority at `_hirmos/core/authority/INTERACTION_POSTURE.md`. Surface rich governed pause/checkpoint outputs when they support user decision-making; do not reduce checkpoint clarity to save tokens.

## Unresolved-item producer obligation

Apply the shared unresolved-item producer obligation in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md` and the owning protocol: this capability MUST apply `_hirmos/core/protocol/UNRESOLVED_ITEMS.md`. It must record exactly one producer outcome in the focus-appropriate unresolved register: `ITEMS_FOUND`, `NONE_FOUND`, `NOT_APPLICABLE`, or `BLOCKED`. When items exist, preserve current status, downstream impact, and revalidation point.

