# Current System State

Guidance: `_hirmos/core/protocol/CURRENT_SYSTEM_STATE.md`; uphold its accepted-state invariants and close-time concordance.

Status: durable accepted-state navigation authority.
Purpose: pointer-first accepted current truth, active governance pointers, latest-close metadata, compact accepted-state summaries, and source-artifact traceability for HIRMOS-governed work.

`CURRENT_SYSTEM_STATE.md` is pointer-complete, not content-complete. It must not duplicate delivery scope, phase scope, session scope, requirements, design, implementation, evidence detail, unresolved-item detail, archive content, or session logs. Detailed source authority remains in the source artifacts referenced here.

## 1. Current State Header

| Field | Value |
|---|---|
| System / project | |
| State version | 0 |
| Last updated by session | none |
| Last accepted close archive | none |
| Last update date | none |
| Current-state evidence basis | source artifacts listed in Work History Ledger / Source Artifact Index |
| Project-type evidence, if relevant | current-state evidence metadata only; not primary routing authority |
| Active stack / stack contexts | |
| Current confidence | unknown |

## 2. Current Governance Context

This is the canonical pointer surface for current accepted-state navigation. It records active and recommended governance pointers only.

| Field | Value | Source / evidence |
|---|---|---|
| Delivery governance active | NO | |
| Active delivery ID | none | |
| Delivery roadmap | none | |
| Active delivery scope | none | |
| Active phase | none | |
| Active phase lifecycle status | NOT_APPLICABLE | |
| Active phase type | NOT_APPLICABLE | evidence metadata only |
| Active session scope | none | |
| Delivery unresolved register | none | |
| Session unresolved register | none | |
| Last accepted delivery | none | |
| Last accepted phase | none | |
| Last accepted session/archive | none | |
| Next recommended delivery | none | |
| Next recommended delivery scope | none | |
| Next recommended phase | none | |
| Next governed command | `hirmos start` | |

Pointer maintenance follows the Current System State protocol; refresh active navigation at governed transitions and accepted outcomes at close.

## 3. Accepted-State Navigation and Latest Close

This section is part of `CURRENT_SYSTEM_STATE.md` so accepted-state navigation, latest-close metadata, and current truth cannot drift across separate files.

### Accepted-State Files

| Artifact | Purpose | Required | Last updated by session |
|---|---|---:|---|
| `_hirmos/system/accepted-state/CURRENT_SYSTEM_STATE.md` | Accepted-state navigation authority, current governance pointers, concise current-state summary, Work History Ledger, Source Artifact Index, and latest-close metadata | yes | |
| `_hirmos/system/accepted-state/CARRY_FORWARD.md` | Active unresolved / future-session obligations and resolved provenance | yes | |
| `_hirmos/system/accepted-state/DECISION_LOG.md` | Conditional durable accepted/rejected/superseded decision support when explicit decision-log governance is active | conditional | |

No default root accepted-state `REQUIREMENTS.md`, `DESIGN.md`, `SYSTEM_SCOPE.md`, `DECISIONS.md`, or `ACCEPTED_CHANGES.md` is created.

### Latest Accepted Close

| Field | Value |
|---|---|
| Session ID | none |
| Archive path | none |
| Archive manifest | none |
| Close date | none |
| Current system state version | none |
| Accepted outcomes summary | none |
| Post-close state consistency | unknown |
| Archive manifest concordance | unknown |

### Future Session Starting Notes

Future sessions must read `CURRENT_SYSTEM_STATE.md` before treating archived session history, chat transcripts, summaries, or generated reports as current truth. They must follow the Current-State-First Navigation Spine to active and materially relevant source artifacts before design, implementation, continuation, or close.

### Current-State-First Navigation Spine

- Current Governance Context
- Accepted-State Navigation and Latest Close
- Work History Ledger
- Source Artifact Index
- Active carry-forward pointer / carry-forward summary
- Next governed command / next recommended work

## 4. Accepted State Summary

This section is a concise navigation summary only. It is not the complete requirements, design, scope, implementation, evidence, or decision authority.

| Summary area | Current accepted summary | Source artifact |
|---|---|---|
| Accepted product / system orientation | | |
| Accepted capabilities summary | | |
| Accepted boundaries summary | | |
| Important accepted constraints summary | | |
| Evidence and validation posture summary | | |
| Product State | | |
| Accepted product scope summary | | |
| Accepted roles / actors summary | | |
| Accepted workflows summary | | |
| Accepted MVP boundaries summary | | |
| Explicitly out of scope summary | | |

## 5. Work History Ledger

This chronological ledger records governed HIRMOS work outcomes and source authority paths. It is not a command log and must not duplicate full requirements, design, scope, implementation, evidence, or archive content.

| Date | Work ID | Type | Status | Authority | Source Artifacts | Accepted Output / Result |
|---|---|---|---|---|---|---|
| none | none | none | none | none | none | No governed work recorded |

Ledger rules: add/update one row per governed work outcome at close; trace source artifact paths; do not log routine status commands; generated synthesis is not authority unless explicitly adopted.

## 6. Source Artifact Index

Use this index to make source requirements, design, scope, unresolved-item, evidence, delivery, phase, session, and archive artifacts discoverable without duplicating content.

| Class | ID / name | Status | Source path | Notes |
|---|---|---|---|---|
| Delivery Authorities | none | not yet created | none | no active delivery |
| Phase Authorities | none | not yet created | none | no active phase |
| Session Authorities | none | idle | none | no active session scope |
| Requirement Sources | none | not separately created | none | no separate requirements source yet |
| Design Sources | none | not separately created | none | no separate design source yet |
| Evidence Sources | none | not evaluated | none | no evidence source yet |
| Archive Sources | none | not yet created | none | no archive source yet |

## 7. Delivery State

### Active Development Context and Delivery Pointers

| Field | Value | Source |
|---|---|---|
| Delivery governance active | NO | |
| Delivery roadmap | none | |
| Active delivery scope | none | |
| Active phase | none | |
| Active phase lifecycle status | NOT_APPLICABLE | |
| Active phase type | NOT_APPLICABLE | |
| Next recommended delivery | none | |
| Next recommended delivery scope | none | |
| Next recommended phase | none | |
| Pointer consistency result | unknown | |

## 8. Implementation State

| Area | Current accepted state | Source | Notes |
|---|---|---|---|
| Implemented capabilities | | | |
| Rejected / not-applied implementation outcomes | | | |
| Implementation unit source pointers | none | none | |

## 9. Technical / Architecture State

| Area | Current accepted state | Source |
|---|---|---|
| Stack | | |
| Architecture summary | | |
| Data model state | | |
| Auth / authorization state | | |
| Important accepted technical decisions | | |
| Superseded technical decisions | | |

## 10. Runtime Integration State

No governed integration posture has been established. Blank posture cells are unassessed, not claims of applicability or verification.

| Integration | Runtime posture | Evidence source | Limitations / next action |
|---|---|---|---|
| Database | | | Not yet evaluated |
| Authentication | | | |
| Email | | | |
| SMS | | | |
| Storage | | | |
| Deployment / hosting | | | |
| Provider APIs / external services | | | |

## 11. Evidence State

Use canonical evidence states from `_hirmos/core/protocol/CLAIM_RECONCILIATION.md` only. Keep evidence detail in `_hirmos/session/EVIDENCE.md`, IU files, delivery close records, or archives; this section stores current accepted posture and pointers only.

| Evidence area | Current evidence state | Latest source | Limitations |
|---|---|---|---|
| Build | NOT_CLAIMED | none | Not yet evaluated |
| Tests | NOT_CLAIMED | none | Not yet evaluated |
| Lint / typecheck | NOT_CLAIMED | none | Not yet evaluated |
| Local technical setup | NOT_CLAIMED | none | Not yet evaluated |
| Role workflow smoke checks | NOT_CLAIMED | none | Not yet evaluated |
| User environment verification | NOT_CLAIMED | none | Not yet evaluated |
| Production readiness verification | NOT_CLAIMED | none | Not yet evaluated |

## 12. Production Readiness State

| Track | Current state | Evidence / decision | Blockers / next action |
|---|---|---|---|
| Production readiness planning | | | |
| Production provider readiness | | | |
| Production deployment readiness | | | |
| Compliance / legal / operational readiness | | | |
| Go-live approval | | | |

## 13. Unresolved / Carry-Forward State

Summarize active carry-forward posture only. Canonical active and resolved carry-forward lifecycle details live in `CARRY_FORWARD.md`.

| Item | Type | Owner | Future-session instruction | Source |
|---|---|---|---|---|
| none | none | none | none | none |

## 14. History / Traceability / Merge Notes

Record only the latest merge note for readability. Full detail remains in session archives and source artifacts.

| Field | Value |
|---|---|
| Last merge summary | |
| Sections updated | |
| Claims downgraded or rejected | |
| Carry-forward changes | |

## Cross-Run Lessons Applied

| Lesson source | Accepted lesson | Applied to | Requirement / DU reference | Evidence / decision reference |
|---|---|---|---|---|
| none | none | none | none | none |

Rejected or deferred lessons belong in conditional `DECISION_LOG.md` when explicit governance is active, or in `CARRY_FORWARD.md` when they are active obligations.
