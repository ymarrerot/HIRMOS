# Close, Archive, and Accepted State

HIRMOS treats close as a governed state transaction, not as the end of a chat. Close is where a run proves what future sessions may trust.

A successful close must prove four things:

1. reviewed session outcomes are classified correctly;
2. accepted outcomes were written to accepted state;
3. the full active session was archived;
4. the active session area was reset without losing unarchived evidence.

## What close means

`hirmos close` runs **Update System State**.

It does not design missing work, implement missing work, manufacture or rewrite missing historical evidence, or silently accept incomplete results. The narrowly authorized archive transaction repair below is distinct from changing historical engineering claims.

## Accepted state vs archive

The archive preserves what happened.

Accepted state records what future sessions may treat as current truth. That makes accepted-state update a governance act, not a summary-writing task.

A file in the archive is not automatically accepted truth. `SESSION_LEDGER.md` close/update control pointers decides what was accepted, rejected, preserved as evidence only, or carried forward.

## After close

After normal close, `hirmos status` should show no active governed session. It should point to the latest archive and current-state latest-close metadata.


## contract-centered close/reset model

New governed sessions close through the contract-centered artifact model. Close verification starts from:

- `_hirmos/session/SESSION_SCOPE.md`;
- `_hirmos/session/SESSION_SCOPE.md` close verification;
- `_hirmos/session/unresolved-items.md`;
- `_hirmos/session/SESSION_LEDGER.md`;
- `_hirmos/session/implementation-units/` when Implementation was active;
- `_hirmos/session/EVIDENCE.md` when evidence is nontrivial or cannot be captured clearly in implementation-unit artifacts.

Do not create separate close checklist, claim reconciliation, local-runtime evidence, runtime-readiness, archive-manifest, or session-scope-review support files for new sessions. Their responsibilities belong in `SESSION_SCOPE.md`, `SESSION_LEDGER.md`, `EVIDENCE.md`, implementation units, and accepted-state records. The source-of-truth close verdict remains `SESSION_SCOPE.md` close verification plus accepted-state merge evidence.

A normal close must archive all active session artifacts, normalize the archived session state, update accepted state, and reset `_hirmos/session/` to idle scaffolding only. Validate the applicable close candidates and verify the actual complete live archive against the expected validated source, including file contents and applicable permissions, **before** removing or resetting active records. Every required comparison must succeed; a later successful shell command or semantic validator PASS does not replace exact preservation evidence. Retain trustworthy staging/recovery material until verification is complete. After reset, validate and check the final live state. If stale active artifacts remain or a gate fails, report `Close Blocked`, not close success.

## Interrupted close

In a fresh context, use read-only `hirmos status` to inspect the active records, accepted state and archive before any repair. Do not start new work, manually clear the session, overwrite an archive, or repeat close blindly if the records conflict. Preserve the remaining records and recovery material. The existing [close protocol](../../core/protocol/CLOSE_ARCHIVE_AND_ACCEPTED_STATE.md) allows a separately authorized `ARCHIVE_TRANSACTION_REPAIRABLE` correction of archive-copy or reset mechanics with trustworthy original evidence. This is not permission to manufacture missing evidence, change accepted scope, rewrite valid historical records or duplicate acceptance. Validate the recovery candidate and verify the live archive before reset; if exact evidence or authority is missing or uncertain, remain blocked. HIRMOS does not guarantee atomic close, arbitrary interruption recovery, or preventive enforcement by a filesystem transaction manager. Maintain appropriate consumer backups and repository protections.


## Archive concordance

Normal close writes `_hirmos/system/history/sessions/<session-id>/ARCHIVE_MANIFEST.md` as a history-only archive manifest. The manifest records archived artifacts, accepted-state application, delivery pointer refresh, archived `SESSION_STATE.json` normalization, active-session reset, and post-close concordance. It supports accepted-state concordance but does not replace `CURRENT_SYSTEM_STATE.md`, `CARRY_FORWARD.md`, or conditional `DECISION_LOG.md` when active.

Accepted-state concordance requires `CURRENT_SYSTEM_STATE.md` latest-close metadata, the archive manifest, active carry-forward records, durable decisions, and post-close idle session state to agree.
