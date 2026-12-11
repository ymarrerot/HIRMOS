# technical-review

## Execution Contract

### Purpose

Create reviewer-facing technical assumption, risk, decision, and inspection material without overloading Domain Expert output.

### Produces

- Technical assumptions and review disposition in the active baseline authority or its adopted `DESIGN.md`.
- Technical-review items in the focus-appropriate unresolved register when applicable.
- `_hirmos/session/SESSION_LEDGER.md technical-review control updates`

### Terminal States

- COMPLETED — technical review material is recorded or explicitly not applicable.
- NEEDS_USER_DECISION — technical risk creates a user-owned domain/risk/resource decision.
- BLOCKED — technical evidence is insufficient.
- ROUTE_BACK_REQUIRED — technical review exposes missing system-state or Design evidence.
- NOT_APPLICABLE — no material technical assumptions or review path is needed.

## Activation triggers

- technical assumptions or tradeoffs exist
- security/data/integration/performance/migration/preservation risk exists
- third-party review pointer is needed
- canonical user-facing output should progressively disclose technical detail

## Required inputs

- Active baseline authority selected by `SESSION_STATE.json.active_authority` and any adopted Design artifact.
- Relevant current-state evidence and the focus-appropriate unresolved register when applicable.
- stack/project-type evidence when applicable

## Execution controls contributed

- technical-review control
- Design control
- snapshot-backed checkpoint control

## Method

This capability inherits shared extension rules from `_hirmos/extensions/design-agent/entrypoints/default.md`; confirm the parent extension entrypoint has been read before executing this capability.

## Required behavior

Apply the shared Required behavior baseline in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md`. This entrypoint retains only capability-specific obligations below; do not duplicate the shared checklist here.

## Capability-specific obligations

- Third-party review pointers.
- challenge/change path.

## Baseline challenge

When project policy enables `baseline_challenge`, apply the declaration at `baseline_draft_ready` in the actual `hirmos start` or `hirmos continue` that drafts the baseline, including recovery of an outstanding required challenge. Under `follow_capability`, select recommended independent consultation at `delivery_baseline` focus; other baseline focuses stay inline. `require` selects every actual applicable baseline milestone regardless of the Runner's technical concerns. Use the recorded `session_focus`; invalid canonical records follow ordinary fail-closed rules. This selection does not limit other legitimate consultation.

Apply `_hirmos/core/protocol/CAPABILITY_COLLABORATION.md`. Review the complete focus-appropriate baseline before publication: for delivery focus, bind the delivery roadmap/coverage matrix, active delivery scope, relevant preliminary scopes and existing delivery-level requirements/design/register; for session focus, bind Session Scope, applicable parent authority and existing session requirements/design/register. Include relevant current-state evidence and material source inputs; authorize exploration of the complete relevant source corpus, including inputs the draft did not cite. Exclude unrelated or unauthorized data. Avoid binding mutable bookkeeping unless material; verify current authority separately.

Reconcile the verified result in existing owners and apply the shared plan-stage correction and disclosure rule. An outstanding required challenge remains a readiness blocker, including on Continue; prepare a current request after lawful recovery, not a fictitious Start event. Baseline acceptance and implementation authorization remain separate.
## Canonical interaction posture visibility

Apply the shared interaction-posture rules in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md` and the canonical posture authority at `_hirmos/core/authority/INTERACTION_POSTURE.md`. Surface rich governed pause/checkpoint outputs when they support user decision-making; do not reduce checkpoint clarity to save tokens.

## Unresolved-item producer obligation

Apply the shared unresolved-item producer obligation in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md` and the owning protocol: this capability MUST apply `_hirmos/core/protocol/UNRESOLVED_ITEMS.md`. It must record exactly one producer outcome in the focus-appropriate unresolved register: `ITEMS_FOUND`, `NONE_FOUND`, `NOT_APPLICABLE`, or `BLOCKED`. When items exist, preserve current status, downstream impact, and revalidation point.

## Runtime integration responsibilities

Apply the shared runtime-integration responsibilities in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md` and `_hirmos/core/protocol/RUNTIME_INTEGRATION_AND_PRODUCTION_READINESS.md`. Keep detailed evidence in the owning IU, `EVIDENCE.md`, or accepted-state/archive source; this entrypoint should point rather than duplicate.

## PROD-L8.11 Delivery-Baseline Optional Authority Location

When `SESSION_STATE.json.session_focus = delivery_baseline`, the active authority is delivery-level. Optional requirements/design authority must be located under `_hirmos/system/delivery/<delivery-id>/` only:

- `_hirmos/system/delivery/<delivery-id>/REQUIREMENTS.md` when separate delivery-level requirements authority is justified.
- `_hirmos/system/delivery/<delivery-id>/DESIGN.md` when separate delivery-level design authority is justified.

During `delivery_baseline`, HIRMOS must not create, update, list, or depend on `_hirmos/session/REQUIREMENTS.md` or `_hirmos/session/DESIGN.md`. If separate optional authority is not justified, requirements and design decisions remain inside `DELIVERY_SCOPE.md` only. Session-level optional authority artifacts become applicable only after the flow advances to a bounded `phase_session_baseline` or `session_baseline` focus.
