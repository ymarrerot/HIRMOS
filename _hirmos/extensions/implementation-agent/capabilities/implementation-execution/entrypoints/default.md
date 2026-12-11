# implementation-execution

## Execution Contract

### Purpose

Execute the authorized assignment under the accepted Session Scope for explicit lightweight no-IU work or the applicable full sealed IU when IU mode applies. Delegation alone is not an IU trigger.

### Produces

- authorized project/file changes and direct validation evidence
- append-only IU Execution Record when applicable, otherwise existing session ledger/evidence; use EVIDENCE.md when evidence cannot fit cleanly
- `_hirmos/session/SESSION_LEDGER.md` execution-control updates

### Terminal States

- COMPLETED — authorized execution finished and evidence was recorded.
- BLOCKED — execution cannot continue under current authority.
- FAILED — execution was attempted and failed within scope.
- ROUTE_BACK_REQUIRED — execution exposes invalid design/scope/current-state assumptions.
- NOT_APPLICABLE — no implementation execution is required.

## Activation triggers

- implementation stage is active and current command permits material execution
- accepted lightweight Session Scope with prospective execution authorization, or accepted IU plan, `IU_EXECUTION_AUTHORIZED` and a ready sealed IU

## Required inputs

- `_hirmos/session/SESSION_SCOPE.md`, current state and ledger, `_hirmos/session/unresolved-items.md`
- when IU mode applies, complete sealed `_hirmos/session/implementation-units/IU-xx.md` and predecessor results as applicable
- relevant stack/project context, criteria, files and tests

## Execution controls contributed

- implementation execution control
- validation/evidence control (unit evidence when IU mode applies)

## Method

This capability inherits shared extension rules from `_hirmos/extensions/implementation-agent/entrypoints/default.md`; confirm the parent extension entrypoint has been read before executing this capability.

1. Verify current accepted scope, command, continuation, and no gated blocker. In IU mode: Read the target `IU-xx.md` artifact directly, verify the full sealed IU contract and non-placeholder authority, plan acceptance, `IU_EXECUTION_AUTHORIZED` and predecessor review as applicable. Do not execute from prose, checkpoint summaries or old split artifacts; stop and route back if authority is inadequate.
2. For `LIGHTWEIGHT_NO_IU`, require explicit accepted scope, zero IUs, `NOT_REQUIRED`, plan `NOT_APPLICABLE`, substantive rationale and prospective `Pre-Material-Edit Ledger Row` with `LIGHTWEIGHT_NO_IU`. Do not fabricate an IU or extra acceptance checkpoint. Hold if the task actually needs IU mode or accepted scope is inadequate.
3. Confirm exact permitted files and the actual prospective authorization. Use the existing ledger pre-edit form (`core/templates/session/SESSION_LEDGER.md`, PROD-L8.24); bind the actual execution pass, session, scope/target and timestamp before validation. Record the actual current pre-edit validator PASS before any material edit or delegated execution. At actual first edit, complete the reserved Material Edit Start Record with the later observed event/timestamp; never rewrite planning or prior execution chronology. Inspect current project and relevant existing tests/tooling. Run targeted baseline when practical under accepted testing posture; otherwise record NOT_RUN with reason/risk.
4. Evaluate the declared collaboration point as below, or proceed inline where permitted. Modify only files/areas authorized by the accepted assignment and preserve valid tests. Directly validate actual candidate and integrated result as applicable. Do not change sealed contract authority; route back if implementation reality invalidates authority.
5. Record actual actions, files, validation, runtime posture, evidence, limitations, test-change rationale, and result in the applicable existing execution/evidence owner. Record blockers and route-back in ledger and unresolved register. Do not claim unit or lightweight completion before required review, integration and direct validation.

### Optional isolated implementation handoff

At `authorized_assignment_ready`, after applicable ordinary authority and pre-edit gates pass, apply project policy and `_hirmos/core/protocol/CAPABILITY_COLLABORATION.md`. Use the same declared role, milestone and request helper for accepted lightweight Scope or sealed IU. The selected coding tool performs native execution; the worker creates a separate candidate, not a live edit or governance decision. The Runner verifies current authority, returned scope, tests, exact candidate and required independent review before integration. For an IU, required independent candidate review precedes integration and normal local Unit Review follows. For the entire lightweight assignment, required independent aggregate review precedes integration and normal local aggregate reconciliation follows. Integrate only exact satisfactory bytes and directly validate. Do not duplicate review solely because governance records changed. Required unavailable collaboration or unsafe/stale candidate holds; recommended collaboration may fall back inline only where normal authority and assurance permit and no worker remains in an uncertain state. No new launcher or execution infrastructure.

### Governed automated-testing execution

Apply `_hirmos/core/protocol/VALIDATION_AND_EVIDENCE.md`. Required tests are implementation deliverables, not optional validation cleanup.

- Add meaningful unit tests for material isolated deterministic behavior when the accepted testing posture requires them.
- Extend existing tests when governed behavior changes and preserve still-valid assertions for unchanged behavior.
- Remove/update logically orphaned tests and stale fixtures when the governed behavior they represent was explicitly changed or removed.
- Do not respond to a failing valid test by deleting it, skipping it, loosening assertions, trivializing fixtures, regenerating expected outputs, increasing mocks, or otherwise weakening evidence merely to obtain PASS.
- If an existing test appears invalid while its governing behavior remains authoritative, record `INVALID_TEST_CORRECTION` with why the test was invalid and what replacement evidence preserves/improves behavioral coverage.
- If behavior authority must change to make the intended implementation correct, route back/amend/reseal before using that change to justify a different test expectation.
- For material test/fixture/validator deltas, complete the Test / Fixture / Validator Change Rationale in the applicable IU Execution Record or existing session evidence before review.




## Required behavior

### Governance posture check

Implementation execution is not autonomous code editing followed by HIRMOS reporting. Before editing, confirm current command state and accepted execution authority (sealed IU when IU mode applies, otherwise accepted lightweight Session Scope). If not, stop before mutation. During and after execution, append only to applicable execution/evidence sections; do not update contract status, scope, acceptance criteria, or authority fields to make the record look compliant.

Apply the shared Required behavior baseline in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md`. This entrypoint retains only capability-specific obligations below; do not duplicate the shared checklist here.

## Canonical interaction posture visibility

Apply the shared interaction-posture rules in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md` and the canonical posture authority at `_hirmos/core/authority/INTERACTION_POSTURE.md`. Surface rich governed pause/checkpoint outputs when they support user decision-making; do not reduce checkpoint clarity to save tokens.

## Unresolved-item producer obligation

Apply the shared unresolved-item producer obligation in `_hirmos/core/authority/SHARED_CAPABILITY_CONTROLS.md` and the owning protocol: this capability MUST apply `_hirmos/core/protocol/UNRESOLVED_ITEMS.md`. It must record exactly one producer outcome in the focus-appropriate unresolved register: `ITEMS_FOUND`, `NONE_FOUND`, `NOT_APPLICABLE`, or `BLOCKED`. When items exist, preserve current status, downstream impact, and revalidation point.

## IU-specific authority and execution controls

The following IU-specific checks apply only when IU mode is active. The common prospective, mechanical and baseline authority gates above apply to both routes.

## PROD-L8.19 execution authority gate

Before editing project files, implementation execution must verify that the target `IU-xx.md` existed before material changes, contains non-placeholder Unit Scope / Authority, Files / Areas, Binary Acceptance Criteria, Verification Commands / Checks, and Evidence Requirements, and records `Contract status: SEALED`.

If the IU is missing, placeholder-only, unsealed, or was created/expanded retrospectively after implementation began, implementation execution must stop and route to correction/deviation handling. Do not execute from `SESSION_SCOPE.md` implementation-shape preview alone when IU mode is active.

## PROD-L8.21 execution authorization proof

Before material edits, implementation execution must verify `SESSION_LEDGER.md` contains a current `PROD-L8.21 IU Set Authority Checkpoint`, `IU_PLANNING_COMPLETE`, and `IU_EXECUTION_AUTHORIZED`, unless the session explicitly declared `LIGHTWEIGHT_NO_IU` before implementation began. Legacy ledger rows may also include `Authorization decision: IMPLEMENTATION_AUTHORIZED`, but under L8.32I that phrase is not sufficient unless `IU_EXECUTION_AUTHORIZED` is also present.

Do not treat thin IU stubs, unsealed IU contracts, retrospective IU files, or post-execution contract edits as execution authority.


## PROD-L8.23 Runtime Authority Enforcement
Before material edits, implementation execution must inspect generated `SESSION_LEDGER.md` and generated IU files. If the IU Set Authority Checkpoint, authorization decision, coverage map, sealed contract status, or minimum IU contract is missing, execution must fail closed or route back to IU planning. It must not proceed on transcript claims or IU self-attestation alone.


## PROD-L8.24 Material Edit Start Gate
Before the first material project-file edit, confirm that `_hirmos/session/SESSION_LEDGER.md` already contains the `Pre-Material-Edit Ledger Row`, `IU_EXECUTION_AUTHORIZED`, and `Retrospective checkpoint, IU expansion, or sealed-contract mutation: NO`. Then append a `Material Edit Start Record` that points back to the authorization row. If the authorization row is absent, appears only in an archive/close cleanup context, or was created to satisfy the validator after edits, fail closed and route back to IU planning/correction.


## PROD-L8.25 Sealed IU Contract Mutation Guard

After `Contract status: SEALED` and before the first material project-file edit, the executor must treat Unit Identity / Contract Metadata, Unit Scope / Authority, Pre-Execution Checks, Automated Testing Posture, Verification Commands / Checks, Evidence Requirements, Runtime Integration Posture, and Binary Acceptance Criteria as immutable contract authority. Execution may append only to Execution Record, applicable retry evidence, and external evidence surfaces. If implementation reality requires changing sealed contract authority, record `ROUTE_BACK_REQUIRED` and stop before further project-file mutation.

## PROD-L8.28 Execution-Time Full-IU Guard

Before material edits, implementation execution must reject thin generated IU stubs. `Contract status: SEALED` is not sufficient unless the IU also contains the full non-placeholder sealed contract areas, `LLM Write Permission:` lines, verification/evidence requirements, binary acceptance criteria, and failure/route-back condition.

During execution, append concrete evidence under the existing IU template `Execution Record` headings: `Actions Performed`, `Files / Artifacts Changed`, `Validation / Checks Performed During Execution`, `Claim Evidence Produced`, and `Execution Result`. Reopen those sections before declaring execution complete; preserve all applicable testing/runtime/issue fields. Use pointers to actual logs and file evidence rather than re-copying output. `Execution status: COMPLETED` requires the actual actions, files, checks, claim evidence, limitations and result; it is not Unit Review. If tests, fixtures, mocks, snapshots, validators, expected-output files, or regression fixtures changed, the Test / Fixture / Validator Change Rationale must classify the test delta, trace behavioral-authority changes when applicable, identify weakening risk, and be completed before review.

## PROD-L8.31 Mechanical Execution Block

Applies to both routes; IU count and contract checks apply only in IU mode.

Implementation execution must block when generated-run mechanical gates fail. Do not execute if:

- the current session lacks complete fresh bootstrap answers;
- IU mode is planned but planned IU count does not match actual full IU files;
- any target IU is thin, placeholder-only, unsealed, or retrospectively created;
- `SESSION_LEDGER.md` lacks a current generated-artifact validation PASS when completion/close readiness is being claimed.

Execution may resume only after artifact correction, route-back, or an explicit blocked/partial decision is recorded.


## PROD-L8.32D Execution Authority Boundary

## PROD-L8.32I Execution Authorization Boundary

Implementation execution must not start after `hirmos continue "Accept session baseline"` when IU mode applies. That continuation authorizes IU planning only. Execution may start only after the separate IU-plan review pause is accepted and `SESSION_LEDGER.md` records `IU_EXECUTION_AUTHORIZED`. If the ledger has `IU_PLANNING_COMPLETE` but not `IU_EXECUTION_AUTHORIZED`, block execution and surface `IU Plan — Review or Change`.


Implementation execution must not start from a `SESSION_SCOPE.md` IU table, preview, or planned-IU pointer list. Execution authority for IU mode requires full non-placeholder IU files under `_hirmos/session/implementation-units/` plus a `SESSION_LEDGER.md` gate PASS. If only `SESSION_SCOPE.md` contains IU-like detail, block execution and route to implementation-unit planning.


## PROD-L8.32K Runtime Boundary Execution Block

When IU mode applies, implementation execution must not start from session baseline acceptance or IU planning completion. It may start only after `SESSION_LEDGER.md` records `IU_EXECUTION_AUTHORIZED` after IU plan review and the active gate validator result allows execution. If the validator is not run or fails, do not edit project files.

## PROD-L8.32Z baseline acceptance gate

Material project/source edits require accepted baseline authority recorded in `SESSION_SCOPE.md` and `SESSION_LEDGER.md`. When IU mode applies, accepted baseline authority authorizes IU planning only; implementation execution still requires full IU artifacts, IU plan review, and `IU_EXECUTION_AUTHORIZED`.


For the IU template Execution Result, record the actual immediate next action at the time of that result (Unit Review after completed execution, or the applicable retry/route-back/hold), not the pre-execution IU Plan acceptance or authorization. Later session navigation is owned by the current state and ledger. Preserve earlier execution and review evidence append-only.
