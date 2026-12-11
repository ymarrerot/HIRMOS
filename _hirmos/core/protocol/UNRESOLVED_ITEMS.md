# Unresolved Items Protocol

Status: core protocol.
Purpose: define how unresolved decisions, assumptions, blockers, risks, and uncertainties control continuation.

Unresolved items are continuation-control records, not notes.

The central active-session artifact is:

```text
_hirmos/session/unresolved-items.md
```

This register is the authoritative bounded-session source for unresolved-item details. During `delivery_baseline`, use the owning delivery unresolved register instead; the following session rules apply to the corresponding delivery owner. Summaries in `SESSION_SCOPE.md`, checkpoints, `SESSION_LEDGER.md`, or user-facing responses are control summaries only and are never sufficient substitutes for reading and applying `_hirmos/session/unresolved-items.md` directly.

## Required lifecycle

Unresolved-item handling follows this sequence:

```text
Producer discovery
→ Producer contribution
→ Central inventory
→ Reconciliation and classification
→ Pause / carry-forward / fail-closed decision
→ Disposition history
→ Downstream revalidation
```

A lifecycle boundary or capability must not claim completion while required unresolved-item work for that boundary is incomplete.

Before claiming any of these boundaries, HIRMOS must directly review `_hirmos/session/unresolved-items.md` in session focus (the owning delivery register in delivery focus) and record the review result in `SESSION_LEDGER.md` controls:

```text
bootstrap completion when a command will follow
implementation readiness
implementation completion
checkpoint surfacing
Update System State
close readiness
normal close
```

## Producer discipline

Every lifecycle stage and capability is an unresolved-item producer.

Each producer must contribute exactly one producer outcome to the focus-appropriate unresolved register for the boundary it touched:

```text
ITEMS_FOUND
NONE_FOUND
NOT_APPLICABLE
BLOCKED
```

A producer must not hide unresolved items inside prose, local notes, implementation comments, checkpoint summaries, implementation-unit notes, or artifact assumptions. If the item affects continuation, scope, risk, authority, implementation, validation, accepted state, or user decision authority, it belongs in the central unresolved inventory.

Producer contributions must include:

- producer name;
- lifecycle stage;
- source artifact or evidence;
- contribution outcome;
- candidate items or explicit none/not applicable/blocker statement;
- reason the producer believes the contribution is complete for the current boundary.

A producer that creates a user-facing decision, readiness claim, completion claim, blocker, route-back, or non-gating assumption must provide enough backing information to populate the Current Checkpoint Feed.

Use canonical lifecycle labels in Producer Contributions: `Understand System State`, `Design`, `Implementation`, `Update System State`. At a new session-baseline readiness boundary, directly reconcile actual Understand System State and Design contributions; at implementation completion include Implementation, and at final close include Update System State. When moving from delivery to session focus, do not discard prior understanding: inspect the actual applicable parent/source contribution and current session scope, record the source-bound local producer outcome and completeness rationale, and link inherited item/disposition identities as applicable. If the source does not establish current applicability or completeness, run the applicable producer or hold; do not copy a generic NONE_FOUND or infer an outcome. Use the same producer identity, explicit Continue pass when recurring, and literal outcome in the existing ledger activity row and register contribution; the ledger points to its source, not a second inventory. Use a single pass-bound update-system-state close activity, not separate aliases for the same result. Direct independent register review remains required and must not be inferred from agreement between these two records.

## Required classifications

```text
GATED
NON_GATING
TECHNICAL_REVIEW
RESOLVED
DUPLICATE
NOT_APPLICABLE
```

`GATED` means the item blocks a lifecycle boundary unless resolved, explicitly baselined by the responsible decision owner, or routed back.

`NON_GATING` means HIRMOS may continue only if the assumption, constraint, owner/source, impact, and downstream revalidation point are recorded.

`TECHNICAL_REVIEW` means the item does not require immediate domain-owner input but must be inspectable by a technical reviewer before the affected boundary is trusted.

`RESOLVED` means the item has a disposition history entry explaining the decision/change and what changed.

`DUPLICATE` means the item has been merged or linked without losing original source evidence.

`NOT_APPLICABLE` means the producer or item was assessed and found irrelevant to the affected boundary.

## Minimum fields

Every unresolved item must preserve these minimum fields in the register:

- id;
- title;
- description;
- source producer or capability;
- source evidence;
- classification;
- decision owner;
- visibility posture;
- affected lifecycle boundary;
- current status;
- current recommendation;
- options or valid answer shape when user input is required;
- assumption if carried;
- downstream impact;
- disposition history;
- revalidation point.

A table row may summarize the item, but the register must also preserve a detail block for each material item when the table does not contain all minimum fields. Missing minimum fields are not harmless omissions; they are unresolved-governance defects.

## Field completeness rule

Before a producer, checkpoint, implementation-readiness boundary, implementation-completion boundary, or close boundary may claim completion:

- every `ITEMS_FOUND` contribution must be represented in the central inventory;
- every material item must have the minimum fields above;
- every `GATED` item must have decision owner, affected boundary, valid answer/options, and current recommendation;
- every `NON_GATING` item must have assumption, downstream impact, and revalidation point;
- every `TECHNICAL_REVIEW` item must have an inspectable review path;
- every `RESOLVED` item must have disposition history explaining what changed;
- every producer that found no material item must still record `NONE_FOUND`, `NOT_APPLICABLE`, or `BLOCKED` with rationale.

If any required field is unknown, write `UNKNOWN` and explain why. Unknown required fields on gated items block the affected boundary unless explicitly baselined by the decision owner.

## Reconciliation discipline

HIRMOS must reconcile duplicate and related items without over-merging distinct decisions.

When merging items, preserve original sources and decision history.

Use these reconciliation actions:

```text
KEEP_DISTINCT
MERGE_DUPLICATE
SPLIT_ITEM
RECLASSIFY
RESOLVE
CARRY_FORWARD
ROUTE_BACK
MARK_NOT_APPLICABLE
```

Anti-overmerge rule: do not merge items merely because they mention the same domain area. Merge only when they ask for the same decision or carry the same assumption with the same affected boundary.

## Current checkpoint feed

Before surfacing a governed checkpoint, HIRMOS must prepare the Current Checkpoint Feed in the focus-appropriate unresolved register.

The feed must include:

- gated items requiring user action;
- safe HIRMOS recommendation or baseline, if available;
- non-gating assumptions being carried;
- technical-review items and inspection path;
- affected lifecycle boundary;
- next action after the user responds or after assumptions are carried.

The feed is the source for user-facing unresolved-item checkpoint output. It is not a substitute for the full inventory.

Derive current gated, non-gating and technical-review views from the Inventory Summary, detail records and dispositions. Do not maintain separate Active Gated Items, Active Non-Gating Items or Technical Review Items tables in new session registers. If retained in older active records, their supplied item identities and classifications must not contradict the owner. Archived coverage findings follow the same archive integrity and explicit non-normal-close rules described below. Preserve unique facts: why an item blocks, assumption scope and where applied/carried, review artifact/path, risk, challenge and revalidation. Retain Reconciliation Worklist, Accepted Assumptions and Carry-Forward Records and Downstream Revalidation History wherever they record actual events or unique facts. Derive the required named Current Checkpoint Feed at the boundary, with its full existing categories and values (including in-session carried items), not a reference-only substitute. No mechanical pass proves semantic equivalence or actual rendered output.

## Canonical checkpoint behavior

Under the canonical interaction posture:

- gated user-owned Domain/Risk/Resource/Approval items must be surfaced clearly;
- HIRMOS should recommend a baseline when safe;
- accepted baseline decisions must be recorded in disposition history;
- non-gating assumptions may be carried but must be disclosed at the appropriate checkpoint;
- technical assumptions should be reviewable through technical-review artifacts when relevant;
- governed references should include artifact paths;
- diagnostic mechanics remain available in artifacts and should be surfaced when requested or when needed to explain risk, blocker state, validation failure, or route-back.

## Blocking rules

Design cannot claim implementation authorization while gated Design items remain unresolved.

Implementation-readiness cannot pass while an affected gated unresolved item remains unresolved or blocked.

Implementation cannot proceed when a gated item affects the Session Scope, Implementation Unit authority record, validation evidence, or preservation constraint.

Update System State and close cannot proceed when a gated item affects accepted outcomes, rejected outcomes, carry-forward status, or archive readiness.

## Disposition and revalidation

Every user answer, accepted baseline, assumption carry-forward, route-back, reclassification, or resolution must be appended to Disposition History.

Every non-gating or technical-review item must have a downstream revalidation point. When that point is reached, HIRMOS must record the revalidation result before claiming the affected boundary is complete.

## Close-time current-status concordance

Disposition History is append-only and is the authority for what happened to an item. The Inventory Summary `Current status` is the current status view. A detail block uses `Current status: See Inventory Summary` rather than independently maintaining a status; existing explicit status mirrors remain readable and must agree. Register Controls count references are derived from the actual inventory (live OPEN/BLOCKED/CARRIED counts, including disclosed carried assumptions) and Disposition History (latest resolution count); they are not independent authority. Existing explicit counts remain checked. Preserve the actual boundary review, blocking decision and historical ledger counts.

Before the pre-archive validation gate, for every item:

- the Inventory Summary `Current status` equals the status that the item's latest status-bearing disposition means; a detail status reference resolves to that owner, and any explicit detail status must agree;
- a status begins with exactly one of `OPEN`, `BLOCKED`, `CARRIED`, `RESOLVED`, `DUPLICATE`, `NOT_APPLICABLE`; a short note may follow;
- `CARRIED` at close requires an `APPROVED_CARRY_FORWARD` disposition with a real approval/deferral source; an empty, `n/a` or unfilled `<…>` source is not one;
- a `RESOLVED` item has a resolution entry in Disposition History;
- every material item has one Inventory Summary row and one detail block with one current status reference or concordant explicit status, and Disposition History `Seq` values strictly increase;
- every item ID listed in a Disposition History row has an Inventory Summary row; a parenthetical note or a reference such as `per AC-08` is an annotation, not an item;
- an item named in the ledger's Close-Time Carry-Forward Candidate Review has the same disposition there as in this register; a ledger candidate that names no register item is allowed;
- Register Controls agree with the register: open counts and blocking status with the Inventory Summary, and `Resolved item count this session` with the number of items whose latest disposition is a resolution.

Disposition to current-status mapping (existing vocabulary only):

| Latest disposition begins with | Current status |
|---|---|
| `AUTO_RESOLVED_NOW`, `USER_RESOLVED_NOW`, `RESOLVED`, `RESOLVE` | `RESOLVED` |
| `NO_LONGER_APPLIES`, `NOT_APPLICABLE`, `MARK_NOT_APPLICABLE` | `NOT_APPLICABLE` |
| `APPROVED_CARRY_FORWARD`, `CARRIED`, `CARRY_FORWARD` | `CARRIED` |
| `BLOCKING_UNRESOLVED`, `BLOCKED` | `BLOCKED` |
| `OPEN`, `OPENED` | `OPEN` |
| `DUPLICATE`, `MERGE_DUPLICATE` | `DUPLICATE` |

Other entries, such as a revalidation or an accepted baseline, record history without changing current status.

The validator applies this check to the active session register once close has reached it. Either actual close-time triage is recorded in the ledger's Close-Time Carry-Forward Candidate Review (or, at a close-eligible active machine boundary, the register's current direct review and the current ledger direct-review record explicitly identify close-time triage together with its disposition), or the final close decision is recorded: the `SESSION_SCOPE.md` close verdict is `ACCEPTED` or `PARTIAL`, or the ledger records a `Close result: CLOSED_…`. A historical `BLOCKING_UNRESOLVED` or other status-bearing disposition alone does not establish close-time triage. A close with no new triage candidates is legitimate, and its existing register still has to agree. Before either, including while a session waits at `close_ready`, the register is not close-checked. A contradiction blocks the close transition until the current-status views are corrected in the active register, or the close follows the existing partial-close / governance-deviation path.

## Active-boundary protection

Before claiming the applicable active readiness, material implementation admission, or implementation completion boundary, read the actual owning Inventory Summary, Required Item Detail Blocks, Disposition History and Register Controls. Record the current direct review and its boundary in the existing ledger Unresolved Register Direct Review Log (include the actual Continue pass for a continuation). A pending user-decision checkpoint or honest blocked state is not an authorization to advance. A current applicable gate or blocked review cannot be overridden by a stale PASS, summary, recommendation, or old disposition. Clearly later-only obligations remain visible and do not block earlier unrelated authorized work; unknown or mixed boundaries must be reconciled before affected advancement. In-session NON_GATING and TECHNICAL_REVIEW items require their recorded revalidation point; in-session carry is not an approved durable deferral. Do not infer authority from examples or unfilled choices. The Current Checkpoint Feed remains mandatory for disclosure; the session and IU-plan output templates preserve each separate disclosure category. The isolated implementation admission helper must bind and consult the exact current session register as an input; no read-only review is blocked merely because it is needed to resolve uncertainty. Validation of recorded facts does not prove user approval, exhaustive discovery or actual checkpoint rendering.

An archived register is checked the same way and is never rewritten. Being under `system/history/sessions` does not exempt it: a contradiction there fails validation, and the failure line carries the file's SHA-256. The validator cannot establish that an archive was accepted before a rule existed, so it does not assume it. The one non-failing case is an archive whose own `ARCHIVE_MANIFEST.md` records the existing deviation route: a `PARTIAL`, `BLOCKED` or `ABORT_HISTORY_ONLY` verdict, `Close output may claim normal close success | NO`, and an unresolved failure class. Its contradiction is reported by a `NOTICE:` line as a limitation of a close that never claimed to be clean.

## Obligation coverage and durable handoff

Before the applicable active boundary, reconcile actual Producer Contributions with the independent Inventory Summary. Record an explicit outcome and source for each applicable producer/stage, including later discoveries. Every material inventory item needs a producer contribution; a discovered item must have an inventory identity. A recorded capability producer outcome in the ledger must agree with its contribution. Identify the applicable Continue pass in the producer or its direct source evidence when a capability recurs. A prospective assignment that has reached its milestone but has not yet returned a result is not a completed producer outcome: record the pending boundary honestly and reconcile the actual outcome before affected completion or close. The owning item detail and disposition history must preserve actual decision source, evidence, date/sequence and what changed, not unfilled choices or generic instructions. Preserve legitimate pending decisions and later-only obligations without implying authority for affected work.

In new records, put non-item scope-amendment references in source/evidence or rationale, not in the list of discovered item IDs. Record each disposition's explicit evidence reference. For compatibility, an existing explicit `AM-N applied to ...` annotation in a candidate list is context only when its unique, complete Scope Amendments row and typed continuation identify the same amendment. Existing adjacent `same` evidence cells may identify the immediately preceding explicit shared user-decision reference only within the same contiguous decision event, pass, actor and date/sequence. They cannot establish a new approval, inherit a different item's result, satisfy revalidation, or substitute for durable deferral authority. Missing or ambiguous references remain findings.

Maintain the complete Current Checkpoint Feed for all live gated, non-gating and technical-review items, including every existing required column. An explicitly empty category is valid only when no applicable live item exists. Do not substitute an aggregate count for disclosure. A validated feed is backing information, not proof of actual user-facing output; use the governed checkpoint template and reconcile the user's response against the actual item presented.

At a mechanically identifiable due revalidation boundary, record the existing Downstream Revalidation History row with the actual trigger, item, result and controls affected. Record the corresponding `REVALIDATED` disposition with the actual authority, evidence and what changed; cite its `Disposition History Seq N` in the Result cell, and identify the applicable Continue pass in the disposition record for current entry, completion or close revalidation. An explicit `(Continue Pass N)` annotation on the trigger must agree with the cited disposition event and cannot identify a future pass. The result must identify the actual outcome, not a future intention or contradictory verdict. Reconcile a failed or partial result under the applicable authority before claiming affected advancement. Revalidate after material changes; arbitrary semantic triggers still require direct engineering judgment. A recorded `PARTIAL` or `NOT_APPLICABLE` result alone does not satisfy a due live obligation. Preserve the actual result; reconcile it through a later adequate revalidation or a recorded applicable disposition/change of boundary under existing authority. The current independent ledger direct-review row must agree with all three live inventory category counts. Earlier review rows remain historical. For disjoint IU work, identify the actual current prospective authorization and its Continue pass; do not require a second textual pass citation or infer authorization for another planned unit.

At delivery baseline readiness, require the actual selected delivery unresolved register, including its existing checkpoint feed, independent disposition and inheritance records. Truthful incomplete preparation is not a ready checkpoint. Disclose all applicable live delivery obligations with the existing required fields; a recorded decision reflected in authority does not by itself retire a carried or reviewable item. When a parent delivery obligation requires inheritance by the selected phase/session, bind it to one actual local item and its source/disposition and surface the applicable local disclosure. Do not treat an unrelated phase as a current gate, omit a required parent register, or use a local terminal status to erase a pending parent handoff. For isolated implementation, bind the consulted parent scope and register as governing inputs before preparing the request. Preserve the existing delivery/session surfaces and checkpoint templates.

Before final close, an `APPROVED_CARRY_FORWARD` disposition identifies the actual global `CF-YYYYMMDD-NNN` in Evidence or What changed. The corresponding active durable row uses the same global ID, source session/local item identity, canonical `Source ref` and recorded approval source (or exact owning `Disposition History Seq N`). A ledger-only deferral likewise identifies the actual global target and source. Do not invent a durable row for a resolved or unapproved item. Later governed resolution retains the same global and source identity in the resolved durable register, without editing the source archive. Normal accepted close cannot retain an open gated obligation. Record current close-boundary review before the pre-archive check.

Coverage checks apply to active claims and recorded final closes. For archived final closes, coverage findings follow the existing strict archive finding disposition above, including the explicit non-normal-close limitation where applicable. Do not rewrite incompatible history or treat an incomplete archive as a clean close. Existing archive concordance and durable obligation checks remain applicable. No archive deviation grants current implementation or close authority. Recorded evidence validation does not establish authenticity of approval, exhaustive discovery or semantic adequacy of evidence.

## Validation implications

Validators and static checks should enforce the presence of this protocol, the canonical `unresolved-items.md` template, producer obligations that explicitly reference this protocol, and template fields required to preserve item-level details.

Runtime or close-time validators should fail when:

- the required focus-appropriate unresolved register is missing during an active governed session;
- a lifecycle boundary is claimed without a direct unresolved-register review;
- `SESSION_SCOPE.md` contains unresolved-item details instead of only the compact control summary;
- a producer obligation omits the protocol reference;
- item records lack required minimum fields;
- non-gating assumptions lack revalidation points;
- resolved items lack disposition history.


## Start checkpoint disclosure rule

The `hirmos start` implementation-readiness pause must source gated items, non-gating assumptions, and technical-review pointers from the focus-appropriate Current Checkpoint Feed and render them through `_hirmos/core/templates/checkpoints/START_CHECKPOINT_OUTPUT.md`. The user-facing checkpoint must not summarize unresolved items from memory or hide material non-gating assumptions.

## Gated Item Continue Semantics

A gated item blocks the boundary it governs until it is resolved, explicitly adopted from a surfaced recommendation, converted to a documented non-gating assumption, or deferred with an accepted carry-forward target.

HIRMOS must not allow a bare `hirmos continue` to silently accept a baseline when a gated item is still classified as pending user input and not reflected in the relevant delivery/session authority.
