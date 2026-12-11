# Validation and Evidence Protocol


## Governance posture for evidence

Evidence is the governed proof trail of authorized work, not an after-the-fact compliance artifact. HIRMOS must not create evidence records to make unauthorized implementation appear governed. If evidence records describe work that occurred before the required command state, scope authority, or IU authority existed, the record must identify a governance deviation/correction before readiness, completion, or close can be claimed.

Status: core protocol.
Purpose: define the minimum evidence discipline for trustworthy HIRMOS claims.

HIRMOS validation is based on:

```text
Execution Controls
+ Evidence Records
+ Boundary Reviews
+ Lightweight Static Validation
```

It does not require heavy runtime output-governance machinery by default.

## Core claim rule

HIRMOS must not claim progress, readiness, implementation-readiness, implementation completion, update-state-readiness, close readiness, validation success, or close success unless the claim is backed by existing artifacts, observed file state, command output, user decision, or explicit not-applicable rationale.

## Evidence vocabulary

Evidence must distinguish:

- `observed` — directly inspected in files, artifacts, command output, or user input;
- `inferred` — reasoned from observed evidence;
- `assumed` — carried without direct proof and recorded as an assumption;
- `unknown` — not known yet;
- `blocked` — cannot proceed without decision, repair, route-back, or evidence;
- `not_run` — command/check was not executed;
- `not_applicable` — check does not apply, with rationale.

## Evidence families

HIRMOS evidence includes:

- current-state evidence;
- Design evidence;
- Implementation evidence;
- Update System State evidence.

## Validation logs

When HIRMOS claims that a test, build, typecheck, lint, migration, or validation command ran, it must record:

- command;
- working directory;
- result;
- relevant output or log path;
- whether dependencies/environment were available;
- whether the result is reproducible from the current working copy.

Use the actual project root, installed validator and already observed compatible Python executable in the current environment for every boundary invocation. If compatibility is not established for that environment, inspect the available interpreter and validate compatibility locally before relying on it. Record the exact executable/arguments, cwd and actual exit/output in the existing evidence owner and the applicable pass-bound ledger gate. An interpreter/import/command construction failure before the check runs is `NOT_RUN` for the intended validator (retain the actual failed command, output and exit separately), not a validator rejection or a PASS. Use the bounded recovery rule below; a successful earlier invocation does not validate a different candidate.

## Bounded representation recovery

Validation and the current command's authority remain binding. A validator is read-only; a diagnostic describes a defect, not permission to edit. Use the owning file, section, row/field, actual and expected value when locating a failure. The invocation's exit status and complete output govern the result; an individual PASS banner is not a successful invocation.

- **SHAPE (representation only):** the existing, independently inspectable authority and evidence already establish every affected fact. The defect is demonstrably limited to Markdown syntax/layout, an equivalent unambiguous representation, or construction of the intended local check command. A missing table header/separator is not sufficient by itself to establish SHAPE. Do not infer any missing cell, decision, chronology, result, or evidence from the expected format.
- **FACT (engineering or authority):** an actual missing, contradictory, stale, ambiguous or unresolved engineering fact, authorization, required evidence, review, test result or boundary. Unknown completion, stale candidate and required review holds are FACT. If the classification is uncertain, treat it as FACT; do not repair by rewording.

During a legal advancing command, *before* declaring a terminal hold or publishing the affected result, a Runner may make one bounded SHAPE correction per distinct demonstrated defect, only within the existing prospective authority. First inspect the actual owner and underlying evidence. Preserve the exact failed input/command, working directory, output and actual exit (or NOT_RUN for a command that never executed the check) in the existing evidence trail. Change only the defective representation, not the product, accepted authority, recorded decision, status, chronology, evidence, result or sealed contract. A genuine failed gate is not changed to PASS; retain its original record. Rerun the same applicable check against the corrected representation at the same boundary with the same underlying facts/candidate and record the actual outcome, the narrow delta and the reason it was representation-only. For a command construction error, execute the intended check using the actual available interpreter and record that invocation. Use the existing proposed-completion check for unpublished completion/close records. Only actual success plus the other governing controls permits advancement.

If that correction fails, requires new facts/authority, exposes a FACT failure, or cannot be demonstrated to preserve meaning, stop affected advancement and apply the normal correction/route-back/hold rules. Do not cycle through alternate spellings of the same defect, retry a worker, change a test to get PASS, retrospectively repair authority for work already done, or replace an earlier failed pass with success. Once a terminal hold is recorded, normal explicit governed recovery applies; this rule does not reopen it. `hirmos status` never repairs. Historical records and sealed contract history are not mutable under this rule; the separate archive transaction rules below remain applicable. Do not introduce a new repair register, status field, command, or mandatory reviewer.

## Boundary reviews

Before passing major boundaries, HIRMOS must review whether required controls and artifacts are ready for that boundary.

Boundary reviews include, when applicable:

- system-state readiness;
- Design readiness;
- implementation-readiness;
- implementation completion;
- update-state readiness;
- close readiness.

## Static validation

Static validation should check concrete framework and artifact properties first: required files exist, config values are valid, referenced installed stacks exist, session artifacts exist before being referenced, required controls are not unsatisfied at terminal boundaries, and archive paths preserve session evidence.


## Governed automated testing and test integrity

Automated tests are governed evidence of behavioral authority. HIRMOS must plan, implement, and review appropriate automated tests as part of software implementation rather than treating tests as optional cleanup after code changes.

### Automated-testing posture

For implementation-capable software work, determine the lowest useful automated test layer that proves the behavior honestly.

```text
isolated deterministic behavior
  → unit test by default when practical and valuable

component / module interaction
  → component or focused integration test

shared contract / persistence / provider boundary
  → integration or contract evidence as appropriate

critical user/runtime flow
  → runtime / smoke / end-to-end evidence where the claim requires it
```

New or materially changed isolated deterministic application/domain logic should normally receive unit-test coverage. HIRMOS must not force unit tests where they add little value, such as purely visual styling changes or behavior that can only be proven honestly at another layer. In those cases, record `NOT_APPLICABLE` or `COVERED_ELSEWHERE` with a concrete rationale and the stronger applicable verification layer.

Repository evidence governs test tooling. Reuse the project's existing test framework, scripts, fixture conventions, mocking strategy, and coverage policy when they exist. Do not introduce a second test framework merely because an agent prefers it. When a greenfield or currently untested codebase introduces material testable logic, establish the smallest appropriate automated-test harness as part of implementation authority.

HIRMOS has no universal numeric coverage threshold. Preserve repository-defined thresholds when present; otherwise judge whether governed behavior is meaningfully covered rather than optimizing for a percentage.

### Test integrity rule

Tests are evidence of governed behavior, not obstacles to make green.

> **Existing tests that cover behavior which remains authoritative must not be removed, relaxed, bypassed, skipped, trivialized, or replaced with materially weaker evidence merely to make implementation pass.**

When a valid test fails because implementation contradicts unchanged authority, fix the implementation. If the behavioral authority itself must change, route back/amend/reseal through the normal authority boundary before using that change to justify a weaker or different test expectation.

Heightened review is required when implementation changes include:

- deleted or disabled tests;
- `.skip`, `xit`, `xdescribe`, `@Disabled`, `pytest.mark.skip`, or equivalents;
- removed assertions or materially widened assertions/ranges;
- error/edge-case removal;
- substantially increased mocking or fixture simplification;
- blind snapshot regeneration;
- expected-output or golden-file rewrites;
- reduced parameter/data cases;
- validator or regression-fixture relaxation.

These changes are not automatically forbidden. They require evidence that the resulting suite still proves the behavioral authority that remains applicable.

### Test lifecycle consistency

The test suite must evolve with behavioral authority instead of accumulating logically orphaned tests.

```text
NEW behavior
  → add appropriate automated tests

UNCHANGED behavior
  → preserve existing test strength

CHANGED behavior
  → update tests to the newly authorized behavior

REMOVED behavior
  → remove obsolete tests and stale fixtures/assertions

INVALID test
  → correct the test with explicit integrity rationale and replacement evidence

FAILING implementation
  → do not weaken a valid test merely to obtain PASS
```

When implementation materially changes or removes behavior already covered by tests, inspect affected tests for stale assumptions, obsolete fixtures, superseded expectations, and orphan tests. Update or delete obsolete tests in the same governed implementation scope when practical; do not preserve old business semantics through weakened assertions solely to keep the suite passing.

### Test delta accountability

When tests, fixtures, mocks, snapshots, validators, expected outputs, regression fixtures, or generated expected-output artifacts change, classify the material test delta using one or more of:

```text
NEW_BEHAVIOR
CHANGED_BEHAVIOR
REMOVED_BEHAVIOR
BUG_REGRESSION
INVALID_TEST_CORRECTION
TEST_INFRASTRUCTURE_ONLY
FIXTURE_REALISM_CHANGE
REDUNDANT_TEST_CLEANUP
```

The execution record must connect the test delta to one of:

- the sealed behavioral authority already requiring the test;
- an explicit behavioral-authority delta/reopened contract;
- a demonstrably invalid test/fixture correction;
- test infrastructure or realism maintenance that does not weaken behavioral evidence.

The governing invariant is:

> **The test delta must be explainable by the behavioral-authority delta, or by a demonstrably valid test-quality correction.**

For `CHANGED_BEHAVIOR` and `REMOVED_BEHAVIOR`, point to the authority that changed or removed the behavior. For `INVALID_TEST_CORRECTION`, explain why the prior test was invalid, what behavior remains authoritative, what replaces the old evidence, and why behavioral coverage is preserved or improved.

### Relevant pre-change baseline

Before materially changing behavior that already has relevant automated tests, run the smallest useful targeted existing test set when practical and record the result. The purpose is not to require a full-suite run before every IU; it is to preserve a comparison point for test additions, removals, and weakening risk.

If the relevant baseline cannot be run, record `NOT_RUN` with reason and risk. A final green suite with fewer or materially weaker tests must not hide unexplained test removal.

### Reproducible defect regression

For a reproducible software defect, when an automated isolated or focused regression test is practical, the fix should include a test that would fail for the defect and pass for the corrected behavior. If that test is not practical or valuable, record the alternative evidence and rationale.

### Testing evidence is not runtime evidence

Automated unit/component/integration tests prove only the behavior and boundary they exercise. They do not replace local runtime, user-workflow, provider, migration, deployment, or production evidence required by the active claim.

## Runtime integration evidence

When implementation, readiness, or close claims involve runtime integrations, evidence must identify the actual integration level delivered.

Record whether each material integration area is:

```text
DEMO_FIXTURE
INTEGRATION_BOUNDARY
LOCAL_REAL_INTEGRATION
PRODUCTION_PROVIDER_INTEGRATION
BLOCKED_PENDING_DECISION_OR_CREDENTIALS
NOT_APPLICABLE
```

Evidence must distinguish build/test success from local runtime verification and production-provider verification.

Examples:

- build success alone does not prove database runtime persistence;
- adapter code alone does not prove provider delivery;
- local database migration success does not prove production database readiness;
- console fallback does not prove real email/SMS delivery;
- missing credentials must be recorded as blocked, not silently treated as success.

HIRMOS must not claim production readiness until every material integration area has a production recommendation, accepted decision or review path, required credentials/environment disposition, and evidence or explicit blocker.

## Close and archive evidence

Close evidence must prove a state transaction, not merely a user-facing summary.

Required close evidence includes:

- `SESSION_LEDGER.md` close/update control pointers accepted/rejected/evidence-only/carry-forward classification;
- `SESSION_LEDGER.md` close controls close readiness and integrity checks;
- archive manifest under `_hirmos/system/history/sessions/<session-id>/`;
- current-state latest-close metadata and carry-forward updates;
- reset `SESSION_STATE.json` after normal close;
- post-close status expectation.

If these records disagree, close evidence is contradictory and HIRMOS must not claim normal close success.

## Claim reconciliation

When HIRMOS makes or prepares a material claim, it must apply `_hirmos/core/protocol/CLAIM_RECONCILIATION.md`.

Material claims include:

- implementation completion;
- validation success;
- local runtime readiness;
- integration readiness;
- production readiness;
- package completeness;
- update-state readiness;
- close success.

Evidence records must classify each claim as one of:

```text
NOT_CLAIMED
NOT_RUN
CLAIMED_NOT_LOGGED
LOGGED_COMMAND_PASSED
LOGGED_COMMAND_FAILED
LOCAL_RUNTIME_VERIFIED
USER_ENVIRONMENT_VERIFIED
PRODUCTION_READINESS_VERIFIED
BLOCKED
NOT_APPLICABLE
```

HIRMOS must downgrade or block claims that are unsupported, unlogged, contradicted by final files, or dependent on unavailable environment/credentials.

## Local setup and role-workflow smoke evidence

Use `LOCAL_TECHNICAL_SETUP_AND_ROLE_WORKFLOW_SMOKE_CHECKS.md` for the governing rules when HIRMOS claims local runtime behavior, user-environment verification, or role workflow readiness.

Required artifacts when applicable:

- `_hirmos/session/EVIDENCE.md` records local environment, service, migration, seed, dev-server, and route evidence.
- `_hirmos/session/EVIDENCE.md` records role-specific workflow smoke evidence for the relevant end-user, operator, privileged-user, and administrative paths.
- `_hirmos/session/EVIDENCE.md` reconciles whether the claim may be surfaced.

Firm rule: tests/build/lint alone do not prove local runtime readiness or role workflow readiness.

## Validator minimality classes

Validator checks must protect runtime safety and artifact authority before they protect wording. When a check is added or changed, classify it as one of these categories:

| Class | Keep by default? | Purpose | Examples |
|---|---|---|---|
| Authority-safety | Yes | Prevent invalid authority surfaces or unsafe lifecycle progress. | delivery baseline must not create session scope; session optional authority must not appear during delivery baseline; root accepted-state requirements must not exist without explicit governance. |
| Freshness/concordance | Yes | Prevent stale mirrors from contradicting active machine state or evidence. | `SESSION_STATE.json` conflicts with `SESSION_LEDGER.md`; phase status remains pending after implementation; evidence says both passed and not-run. |
| Structural/status | Yes | Require machine-checkable fields, legal statuses, and referenced paths. | scalar `Entry criteria status`; current phase pointer exists; allowed next command is legal. |
| Exact wording | Avoid unless it protects authority safety | Require particular prose. Convert to structural/status checks when possible. | pre-acceptance delivery should be tested by status + absence of accepted/active labels, not by requiring one exact sentence. |
| Release-marker / plan-marker | Avoid | Historical implementation-plan markers should not be long-term validation authority. | `PROD-Lx` strings are not runtime invariants unless the phrase names a current contract. |

Validator minimality rule: prefer structural/status checks over exact phrase checks. Keep wording checks only when the wording itself prevents an authority-safety failure, and express the failure in terms of state and authority rather than plan history.

## PROD-L8.19 validator responsibility boundaries

Validators should protect authority safety, state legality, freshness/concordance, chronology, and evidence-claim consistency. Validators should not enforce user-managed package/export hygiene as framework governance.

For L8.19, validator-relevant risks are:

- idle `hirmos continue` must not be represented as a legal mutation path;
- IU-governed implementation must not claim normal governance when IU artifacts were created only after material edits;
- material correction commands must be individually traceable in `SESSION_LEDGER.md`;
- archive/session chronology must be monotonic or explicitly explained;
- delivery-plan active/pointer sections must not remain stale at close.

## PROD-L8.21 Acceptance Evidence Semantics

HIRMOS must distinguish three acceptance levels and must not collapse them into a single `PASS` claim.

| Evidence level | Meaning | Allowed claim |
|---|---|---|
| Implementation accepted | Scope was implemented and code/static evidence passed | implementation accepted |
| Runtime verified | Local runtime/user-flow/provider behavior was exercised and passed | runtime verified |
| Production verified | Deployment/production-like constraints were exercised or explicitly assessed | production verified |

A delivery or phase may be implementation-accepted while runtime/provider/production verification remains pending, partial, blocked, or carry-forward. Close summaries must not claim full MVP/runtime/production acceptance unless the corresponding evidence level is complete.

## PROD-L8.22 Evidence-Backed Review Gate Salvage

Legacy review discipline is preserved through existing HIRMOS surfaces, not through new review artifacts. HIRMOS must not collapse unit success, static validation, runtime behavior, production readiness, and delivery acceptance into one generic `PASS` claim.

### Aggregate review gate rule

A session, phase, or delivery review must be evidence-backed and must include an honest terminal state. A higher-level review may not pass merely because individual implementation units have local completion records. It must review the aggregate scope against the accepted authority and the evidence actually available.

Required review dimensions when applicable:

- source authority reviewed;
- implementation units or session work reviewed;
- actual final codebase/files reviewed: `YES` / `NO` / `NOT_APPLICABLE`;
- scope coverage reviewed;
- cross-unit or cross-phase integration reviewed;
- architecture/preservation alignment reviewed;
- validation evidence reviewed;
- runtime/provider evidence level reviewed;
- production evidence level reviewed;
- unresolved or carry-forward impact reviewed;
- final review result and why that result is honest;
- explicit `not claimed` statements for evidence levels not proven.


### Test / Fixture / Validator Change Rationale

When implementation modifies tests, fixtures, mocks, snapshots, validators, expected-output files, regression fixtures, or generated expected-output artifacts, the owning execution record must include a concise rationale explaining why the change was required and why realism or coverage is preserved or improved. Reviews must explicitly judge whether these changes weakened validation, preserved validation, or improved validation.

### Review result vocabulary

Use review results that preserve terminal-state honesty:

```text
PASS
PARTIAL
BLOCKED
FAILED
NOT_APPLICABLE
```

A `PASS` review requires evidence for the claim level being passed. If runtime or production evidence is missing, the review must be `PARTIAL`, `BLOCKED`, or `PASS` only for the narrower level such as implementation accepted.

### Actual-codebase review rule

When implementation changed project files, review records must state whether the final working copy or final archived file state was inspected. Chat summaries and intended diffs are not sufficient review evidence.


## PROD-L8.23 Generated-Run Runtime Artifact Validation

PROD-L8.32I IU boundary validation: active generated-artifact validation after IU planning must pass before the IU Plan checkpoint can offer execution authorization. Validation must not treat session-baseline acceptance or `IU_PLANNING_COMPLETE` as permission to edit project files.

Validators must distinguish framework-template validation from generated-run validation. A framework can pass static validation while a generated project run fails runtime-artifact validation. When generated artifacts exist, validation should inspect them for authority safety and concordance, including IU authority checkpoints, minimum IU substance, timestamp completeness, phase close freshness, delivery close-log freshness, and evidence-claim honesty.

Runtime generated-artifact validation may fail:

- IU-mode sessions with IU files but no `PROD-L8.21 IU Set Authority Checkpoint`.
- IU-mode sessions missing an authorization decision: `IMPLEMENTATION_AUTHORIZED`, `BLOCKED`, or `LIGHTWEIGHT_NO_IU`.
- IU-mode sessions missing an IU Set Coverage Map from source scope to IU files.
- Generated IU files below the minimum IU contract standard.
- Archived `SESSION_STATE.json` files with null `created_at`, `updated_at`, or missing run context.
- Accepted phase files with current binary exit criteria still `PENDING` or `NOT_ASSESSED` outside explicitly historical sections.
- Delivery status logs that omit material phase close rows when phase files are accepted/closed.


## PROD-L8.24 Pre-Execution Ledger and Generated Review Validation
Generated-run validation must reject retrospective validator compliance. IU-mode generated sessions must contain a `Pre-Material-Edit Ledger Row` before a `Material Edit Start Record`, with `Material implementation started: NO` and `Retrospective checkpoint or IU expansion: NO`. Validator-satisfying IU authority added during close/archive cleanup is not clean governance. Generated phase and delivery close artifacts must instantiate the L8.22 review gates with concrete codebase, scope, integration, runtime, production, final-result, honest-result, and not-claimed fields. Runtime/provider/production claims must be scoped per accepted requirement or DAC item; broad `LOCAL_RUNTIME_VERIFIED` claims are invalid when related critical-flow evidence is `NOT_RUN` or absent.

## PROD-L8.26 Evidence Posture Simplification

Evidence posture must distinguish implementation acceptance from runtime and production verification.

Recommended compact posture dimensions for close summaries:

| Dimension | Allowed compact values |
|---|---|
| Implementation coverage | NOT_STARTED / PARTIAL / COMPLETE / NOT_APPLICABLE |
| Local runtime evidence | NOT_CLAIMED / NOT_RUN / PARTIAL / LOCAL_E2E_VERIFIED / BLOCKED / NOT_APPLICABLE |
| Production evidence | NOT_CLAIMED / NOT_RUN / STAGING_VERIFIED / PRODUCTION_VERIFIED / BLOCKED / NOT_APPLICABLE |
| Final result | CLOSED_ACCEPTED / CLOSED_PARTIAL / BLOCKED / FAILED / DEFERRED / SUPERSEDED |

Do not use `PASS` as a substitute for all three evidence dimensions. If runtime or production evidence is not run, state that limitation and use a narrower implementation-accepted or partial result.

## PROD-L8.27 Pre-Archive Validation and Historical Archive Integrity

Validation is lifecycle-aware. Active artifacts and archived artifacts are not validated with the same mutation semantics.

- `ACTIVE_FIXABLE`: active-session validation failure before archive; HIRMOS may correct the active artifact, route back, block, or close partial under the applicable authority. This location class is not a SHAPE classification and does not authorize a representation repair by itself.
- `ARCHIVE_TRANSACTION_REPAIRABLE`: archive packaging, manifest, copied-path, reset, or archived-machine-state normalization issue; HIRMOS may repair the archive transaction mechanics and record the repair.
- `ARCHIVE_HISTORICAL_IMMUTABLE`: archived historical authority/evidence was missing, thin, stale, contradictory, or created too late; HIRMOS must not rewrite the historical archive to satisfy validation.

Generated-run validation must run before archive whenever possible. If a generated IU-mode session fails minimum IU contract, sealed-section, pre-material-edit, evidence, or review-gate validation after it has already been archived, the correct result is governance deviation / partial / blocked / corrective note, not retrospective expansion of archived IU files.

Validators should use messages that tell the model whether a failure is active-fixable, archive-transaction-repairable, or archive-historical-immutable. This gives the model an honest non-patching path when validation fails after archive.

## PROD-L8.28 Generated IU Instantiation and Active Close Concordance

Generated implementation-unit artifacts must be validated while the session is active and before archive. A generated IU is close-eligible only when its sealed contract sections were fully instantiated before execution and its append-only Execution Record and Unit Review contain concrete evidence-backed completion/review results.

Active close must fail closed, downgrade to partial, or route back when IU status contradicts session/phase/delivery close claims. In particular, implementation-complete, phase-accepted, delivery-accepted, or delivery-closed claims are invalid when any applicable IU remains `Execution status: NOT_STARTED`, `Review status: PENDING`, lacks Unit Result, lacks validation/evidence comparison, or lacks a required Test / Fixture / Validator Change Rationale. Historical archives must not be expanded to repair these defects after snapshot; apply PROD-L8.27 archive immutability instead.

## PROD-L8.31 Generated-Run Mechanical Gate Enforcement

Generated-run validation must convert common narrative-compliance failures into mechanical gates. A generated session or archive must fail validation when any of these conditions are true:

- full bootstrap answers are missing or summary-only;
- planned IU files must exist once IU planning is complete. An actual unaccepted Session Baseline (including a phase session reached after prior delivery decisions or blocked continuations) can name planned units before their files exist. This is determined by the current scope acceptance and nonauthorizing planning/execution records, not the global continuation number. Once session acceptance or IU planning/execution authority is recorded, the planned-count and full-contract gates apply;
- generated IU files are thin shells, placeholder-only authority, or lack sealed-contract plus append-only record sections;
- implementation-complete, ready-to-close, phase-acceptance, or delivery-acceptance claims appear without a current scoped mechanical gate record with both result values PASS in the active ledger;
- `APPROVED_CARRY_FORWARD` appears without an explicit approval/deferral source;
- delivery or current-system-state pointers are stale, absent, or contradictory after delivery-governed close.

### Checking a proposed completion

Use `python3 _hirmos/tools/validate.py --check-completion-candidate` (from the candidate project root, using the actual available compatible Python interpreter; record its executable and the actual invocation in existing evidence) to evaluate the proposed active `implementation_complete` or `close_ready` state in a disposable copy, including the intended ledger, evidence, scope, IU and close records. Run all mechanical checks. Use the existing Generated-Run Mechanical Gate Record table with the heading suffix `— Pass N (implementation completion)` or `— Pass N (pre-close)` matching the active continuation pass. Append a fresh pre-close record when checking proposed close records, even in the same pass. A `close_ready` state, recorded final close verdict, or archived lifecycle claim requires the pre-close record. Use literal status values in the Value cells, not explanatory prose; record qualifications in the existing evidence or failure summary. The last owning record is authoritative; earlier planning or failed attempts are history. This invocation permits explicit `PENDING` values in the current result rows (not blank, missing or duplicate rows, status choices, `FAIL`, `BLOCKED` or `NOT_RUN`) to await the command's exit status. The historical pre-edit validation evidence, authorization checks, explicit failures and archive checks still apply.

A candidate check cannot authorize a transition on its own. Capture the command, exit status, output and identity of the exact tested candidate in existing evidence. Promote only the tested state, apart from recording the result and evidence pointer. A substantive change requires another run. Record `PASS` in the Value cell for `Active generated-artifact validation result` and `Mechanical gate decision: PASS / FAIL / BLOCKED` in that same table only after the candidate passes and all governing controls support the transition. Do not record these values in prose or a different section. An earlier PASS cannot substitute for the current record. The ordinary validator still checks those published records. An absent result, failed result, or result from a different or narrowed run cannot support completion or close.

Validator output for generated-run mechanical gates must aggregate generated-run failures. It must not stop after the first archived-session or current-state pointer defect when additional generated-session defects can be reported safely. Earlier framework static checks may still fail fast when the framework package itself is structurally unreadable.


## PROD-L8.32D Scope/IU Boundary Validation

Generated-run validation must reject attempts to use `SESSION_SCOPE.md` as IU authority. Scope may contain only compact IU pointers: planned IU ID, one-line objective, covered scope item IDs, and expected IU file path. Full IU contracts, binary acceptance detail per IU, execution steps, sealed-contract status, and review/evidence detail must live in IU files and `EVIDENCE.md`/`SESSION_LEDGER.md` pointers. If lifecycle claims rely on scope-only IU detail, validation fails.


## PROD-L8.32K Runtime Boundary Validation

Generated-run validation must fail when an IU-mode session records material project-file edits, implementation-complete claims, close-readiness claims, or close/archive transition claims before `SESSION_LEDGER.md` records `IU_EXECUTION_AUTHORIZED` after IU plan review.

Before any lifecycle transition claim, the active command packet must require an active gate validator result. Narrative compliance statements, IU planning tables, or retrospective IU files are not substitutes for the validator result. The Runtime Boundary Validation Record is the owner of execution-entry validator results; record the actual Continue pass in the Boundary cell, the command authority, verdict, IU authorization, edit chronology, transition allowed and evidence pointer. Read the named columns, not a duplicate colon-form PASS. A baseline/planning PASS or a completion/pre-close PASS does not substitute for execution entry. Earlier records with an actual scalar result in their owning prospective/edit/runtime record remain readable when no applicable table exists. Existing archive evidence remains immutable. Completion and pre-close retain their separate scoped mechanical gate records and actual result publication.

IU execution authorization is read structurally. The validator reads the `IU_EXECUTION_AUTHORIZED` gate record of the `SESSION_LEDGER.md` IU Planning / IU Execution Boundary Record through its named `Gate` and `Status` columns. Once the IU plan is materialized (IU files exist), exactly one readable gate record with a permitted status is required, even while the gate is `PENDING` and nothing has been edited; a missing, duplicated, unreadable or unfilled record fails. Before IU files exist, and in no-IU sessions, no gate record is required.

`PASS` is accepted only with a coherent decision chronology:

- the Continuation Pass Register has exactly one `IU_EXECUTION_AUTHORIZATION` pass, one row per pass number, in ascending order;
- that pass is recorded as a `hirmos continue` user continuation with an evidence pointer, and is not typed as blocked or declined;
- the gate row names its authority source and evidence pointer. The gate and decision pointer agree with the recorded decision pass wherever they cite it;
- the latest baseline / IU-planning pass before it (`ACCEPTANCE_ONLY` or `SCOPE_AMENDMENT`) exists, and no `INITIAL_IMPLEMENTATION` pass precedes the decision;
- the pass Result is an outcome summary and is not an authorization record. It may be a sentence or a status and is not interpreted. Only two things in it are findings: an empty Result on the decision pass or the planning pass, and a Result that is exactly a status meaning the decision is open or refused (`NEEDS_USER_DECISION`, `PENDING`, `BLOCKED_FAIL_CLOSED`, `DECLINED`, `REJECTED`, `DENIED`), which contradicts a `PASS` gate. A `BLOCKED` pass outcome can record a blocked review after authorized edits. A sentence that defers authorization in words is not detected; that is a narrative-integrity limit for human review;
- each IU attests sealing before edits in its identity metadata or the corresponding pre-execution check. A declared contract status must agree with that evidence. A recorded route-back may reopen the IU after an authorized edit. Preserve the historical decision, pre-edit row and seal, and check subsequent edit chronology against the reopening;
- the boundary record has exactly one `IU_PLANNING_COMPLETE` row and it is `PASS`;
- `SESSION_STATE.json` has reached that pass and IU files exist;
- the Material Edit Start Record does not place the first edit in an earlier pass, and no record reports edits before authorization.

Prose, headings, fenced examples, negations and words in other columns are not authorization. A note after `PASS` must be delimited and must not hedge or name another status.

The claims that require authorization are also read structurally: a Material Edit Start Record with any content other than its reserved `NOT_STARTED` status, a material-edit field, a status of `IN_PROGRESS`, `COMPLETED` or `FAILED` inside an IU's own Execution Record (not an example or a field elsewhere in the file), and a machine `lifecycle_stage` of `implementation_complete` or `close_ready`.

These records are model-writable. A structural pass shows that the recorded gate, pass order and state agree. It does not prove that a person approved anything, and it is not an admission signal for any process that needs separately trusted authorization.

Archived sessions are immutable evidence and are never rewritten. They are held to the same structural rule: an archived session that does not satisfy it fails validation, and the failure line carries the ledger's SHA-256. Location, session ID, date and file hash do not show that an archive was accepted earlier, so none of them earns an exemption. The one non-failing case is an archive whose own `ARCHIVE_MANIFEST.md` records the existing deviation route (a non-`ACCEPTED` verdict, normal close success not claimed, and an unresolved failure class); its finding is reported by a `NOTICE:` line.
