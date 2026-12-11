# implementation-unit-review

## Execution Contract

### Purpose

Review one completed implementation unit against its sealed `IU-xx.md` contract authority, append-only execution record, validation, and evidence.

### Produces

- append-only updates to `_hirmos/session/implementation-units/IU-xx.md` Unit Review section
- retry or route-back decision appended inside the same IU artifact without editing sealed contract sections
- `_hirmos/session/SESSION_LEDGER.md` unit-review control update

### Terminal States

- PASS — implementation satisfies 100% of the unit authority record.
- PASS_WITH_LIMITATIONS — implementation is acceptable with explicit limitations.
- FAIL — implementation does not satisfy the unit authority record.
- BLOCKED — review cannot complete due to missing evidence or blocker.
- ROUTE_BACK_REQUIRED — review exposes invalid design/scope/current-state assumptions.
- NOT_APPLICABLE — no unit review is required.

## Activation triggers

- an implementation unit execution record is complete or blocked
- unit completion is being considered
- a frozen isolated IU candidate has returned and independent review is required before integration

## Required inputs

- `_hirmos/session/SESSION_SCOPE.md`
- `_hirmos/session/unresolved-items.md`
- target `_hirmos/session/implementation-units/IU-xx.md` with sealed contract sections, Execution Record, and evidence sections

## Execution controls contributed

- implementation unit review control
- retry / route-back decision control

## Method

This capability inherits shared extension rules from `_hirmos/extensions/implementation-agent/entrypoints/default.md`; confirm the parent extension entrypoint has been read before executing this capability.


### Pre-integration independent review of an isolated candidate

At the declared `unit_candidate_ready` milestone, apply `_hirmos/core/protocol/CAPABILITY_COLLABORATION.md` before integration. This is an independent candidate assessment, not the final local Unit Review or an assertion that live execution has completed. Read the sealed contract and current accepted scope, include dependent IU contracts and authorized repository context, and bind findings to the exact candidate and criteria. Record the pending obligation, disposition and evidence in the existing ledger and, when appropriate, the append-only IU records. Do not mark the unit complete until the Runner integrates an eligible reviewed candidate, performs direct current validation and completes the normal local review. No automatic dispatch if policy is off; an already-attached required independent review remains unresolved until satisfied or explicitly reconciled through applicable governance authority. A missing eligible independent reviewer is a hold, not local review in disguise.

Unit review is local, specific, and evidence-based. A unit is not complete until local review is appended in the same `IU-xx.md` artifact. Unit review must not modify sealed contract sections; if review discovers invalid or incomplete contract authority, it must record route-back instead of repairing the contract.

The review must literally answer inside the IU artifact:

```text
Does the actual implementation satisfy 100% of this implementation unit authority record?
Answer: YES / NO / PARTIAL.
Evidence:
Gaps:
Deferred items:
```

The review must compare:

- Unit Scope requirements to actual result;
- in-scope / out-of-scope conformance;
- validation requirements to actual evidence;
- requested runtime posture to delivered posture;
- claims to concrete file/log/runtime evidence;
- Automated Testing Posture to the actual test delta and results;
- changed/removed behavioral tests to the governing authority delta or valid test-correction rationale.

Retry decisions must be appended in the same `IU-xx.md` artifact under `## 6. Retries`. Do not create standalone retry-request artifacts. Retry within the sealed scope may proceed by append-only retry records; scope, authority, or acceptance-criteria changes require route-back and a new/reopened sealed contract version.

### Test integrity and lifecycle review

Apply `_hirmos/core/protocol/VALIDATION_AND_EVIDENCE.md` and review tests as evidence of the sealed behavioral contract.

The reviewer must determine:

- whether required unit/component/integration tests were actually added or updated;
- whether tests exercise the governed behavior and meaningful failure/edge cases rather than only implementation detail or existence checks;
- whether relevant pre-change tests/baseline were considered when practical;
- whether existing valid tests for unchanged behavior retained equivalent or stronger behavioral assertions;
- whether changed/removed tests trace to `CHANGED_BEHAVIOR`, `REMOVED_BEHAVIOR`, another valid classification, or a demonstrably invalid prior test;
- whether logically orphaned tests/fixtures were cleaned up when behavior changed/disappeared;
- whether any test was skipped, deleted, loosened, trivialized, over-mocked, snapshot-regenerated, or expected-output-rewritten merely to obtain PASS;
- whether a practical regression test was added for a reproducible defect, or a concrete alternative rationale/evidence exists.

If a valid test was weakened while its behavioral authority remained unchanged, the unit cannot receive a clean PASS. Fix the implementation or route back; do not normalize the weakening in review.




## Required behavior

Apply the shared Required behavior baseline in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md`. This entrypoint retains only capability-specific obligations below; do not duplicate the shared checklist here.

## Canonical interaction posture visibility

Apply the shared interaction-posture rules in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md` and the canonical posture authority at `_hirmos/core/authority/INTERACTION_POSTURE.md`. Surface rich governed pause/checkpoint outputs when they support user decision-making; do not reduce checkpoint clarity to save tokens.

## Unresolved-item producer obligation

Apply the shared unresolved-item producer obligation in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md` and the owning protocol: this capability MUST apply `_hirmos/core/protocol/UNRESOLVED_ITEMS.md`. It must record exactly one producer outcome in the focus-appropriate unresolved register: `ITEMS_FOUND`, `NONE_FOUND`, `NOT_APPLICABLE`, or `BLOCKED`. When items exist, preserve current status, downstream impact, and revalidation point.

## PROD-L8.25 Sealed IU Review Guard

During review, compare the final implementation against the sealed contract as it existed before material edits. Do not improve contract wording, scope mapping, acceptance criteria, verification commands, or evidence requirements during review. If tests, fixtures, mocks, snapshots, validators, expected-output files, or regression fixtures changed, the review must check that the Execution Record includes a Test / Fixture / Validator Change Rationale, valid test-delta classification/authority trace where applicable, and must judge whether behavioral realism/coverage was preserved or improved rather than weakened. Deletion, skips, materially loosened assertions, fixture simplification, snapshot/expected-output regeneration, reduced cases, and increased mocking require heightened scrutiny.

## PROD-L8.28 Active Close Unit Review Gate

Before a unit may contribute to phase/session close, reopen the IU template and append the concrete `Unit Review` using its existing required headings, including `Request-to-Result Review`, `Validation Review`, `Claim Reconciliation`, and `Unit Result`. Compare the actual contract, result and evidence independently; cite the executor's `Claim Evidence Produced` and actual checks instead of re-copying logs or relabeling executor claims as review. Preserve all applicable scope, testing, runtime, not-run and retry/route-back fields. A generated IU with `Review status: PENDING`, missing Unit Result, missing Request-to-Result Review, or missing validation/evidence comparison cannot support implementation-complete, phase-accepted, or delivery-close claims.

If the sealed contract is thin, placeholder-only, missing required generated IU sections, or appears to have been expanded after implementation, review must record `ROUTE_BACK_REQUIRED` or a governance deviation. Do not repair sealed contract authority during review.
