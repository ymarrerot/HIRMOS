# Selective engineering collaboration

HIRMOS works with one Runner by default. You do not need a team, a second coding tool, Git-based assignments or implementation units for ordinary solo work. Enable independent engineering participation only where the additional assurance or implementation support is useful. It is not a guarantee of lower cost, faster completion or better results on every task.

## Set up the project

Install HIRMOS and the appropriate tool integration (for example, `hirmos init --integration codex` or `hirmos init --integration claude`). Open the project in a fresh coding-tool context. The installer generates instructions; it does not configure native model access, permissions or billing.

Native Consulting Engineer, Implementation Engineer and Review Engineer workflows have been demonstrated in bounded Codex and Claude Code sessions on macOS. Sequential continuation from Codex to Claude Code was demonstrated at a quiescent checkpoint. This is not a guarantee of equivalent behavior across tool releases, subscriptions, models or hosts. Other registered integrations provide generated instructions and ordinary framework entry; native collaboration parity has not been established for them. The Runner must check the actual available native facilities and project permissions before assigning work.

At an idle boundary, the project owner can edit the existing `_hirmos/hirmos.config.json`. Add an optional top-level `collaboration` property, leaving the other configuration unchanged. For example, the following property enables selective baseline and IU Plan challenge and independent implementation review, without delegating implementation:

```json
{
  "collaboration": {
    "enabled": true,
    "activities": {
      "baseline_challenge": "follow_capability",
      "iu_plan_challenge": "follow_capability",
      "implementation_execution": "off",
      "implementation_review": "follow_capability"
    }
  }
}
```

This is a configuration fragment, not a replacement for the whole file. The default installation has no collaboration property. Absent or disabled collaboration, an absent activity/declaration, or `off` takes the ordinary inline route. `follow_capability` applies the capability's declared participation and factual selection conditions. `require` overrides selection conditions at an actual eligible milestone; it does not create a milestone, authorize edits, or override access and safety requirements. Enabling implementation execution does not create IUs. Changing policy cannot cancel an outstanding required review or assignment. For the bundled baseline and IU Plan capabilities, `follow_capability` selects recommended consultation at delivery-baseline focus and when an actual IU Plan has at least two planned units, respectively. `require` selects any actual eligible baseline or IU Plan milestone. The bundled unit and aggregate implementation review declarations are required when that activity is enabled; use `off` or absence for ordinary prospective inline review, not to waive an attached obligation.

## What the Runner may involve another engineer for

| Activity | Role | Applicable milestone |
| --- | --- | --- |
| `baseline_challenge` | Consulting Engineer | Complete proposed baseline before its acceptance, at Start or Continue |
| `iu_plan_challenge` | Consulting Engineer | Complete IU Plan before acceptance, only when IU planning is already required |
| `implementation_execution` | Implementation Engineer | Authorized assignment after the applicable pre-edit gate |
| `implementation_review` | Review Engineer | Exact unit or aggregate implementation candidate at the declared review boundary |

The baseline and IU Plan challenges are separate, substantive engineering checks. The reviewer examines the complete relevant subject, not just the fact that triggered the review. The Runner remains responsible for reconciling findings, obtaining the owner's decisions at the ordinary checkpoints, and recording current evidence. A revised plan is not automatically independently reviewed; material redesign may require renewed assurance. An implementation candidate that changes materially must receive applicable current review before integration. Status and close consume existing evidence, not new worker assignments.

For version 1 isolated implementation, the assignment is limited to existing regular tracked product files, a clean pinned Git base, no remotes, and no dependency or configuration changes. One worker uses a separate checkout, never the authoritative working tree or shared Git metadata; no concurrent editing. The applicable accepted Session Scope (lightweight no-IU) or accepted sealed IU and actual pre-edit gate are required. The Runner freezes the returned bytes, verifies the authorized delta and obtains required independent review of the exact candidate before integrating it. Direct validation of the integrated result still applies. This limited path does not imply a general parallel-development or branch-management system. Use ordinary inline implementation when permitted and more appropriate.

## Evidence, fallback and safety

The Runner binds current request inputs, checks the actual receipt and observed independent context, compares candidate and relevant project state, records supported or disputed findings, and validates the current result. The request helper binds file identities; it does not launch agents or authenticate the host, model, human approval or cost. The native tool manages execution, permissions, communication and completion. HIRMOS governs engineering authority and evidence; your development environment owns repository protection, access, backups, credentials, confidentiality and CI/security rules.

Read-only consultation/review means no engineering write authority. Native permissions may still permit writes or broad reads. Explicit instructions and before/after checks are not preventive read-only isolation, a guarantee against transient writes, or read confinement. Use a suitably protected disposable review environment and authorize only necessary repository context; exclude secrets and unrelated data. Isolated implementation with inherited shared permissions was qualified only for explicitly authorized disposable trials with no valuable source, secrets or remotes. Do not infer authorization for valuable-source delegation from those trials. If stronger project or organizational protection is required, hold until the actual host can provide it. Never widen permissions to make a test or assignment pass.

If recommended collaboration cannot be used, the Runner records the actual reason and may use the lawful inline path. If required assurance cannot be met, hold the affected boundary; use a separately authorized eligible route only if it satisfies the same current request, evidence and protection requirements. Do not silently substitute a model/provider, waive review, or treat an inline diagnostic as independent assurance. Unknown worker completion is a hold: do not assume cancellation or automatically retry, redo inline or integrate. Resolve outstanding assignments and preserve their evidence before moving between tools. For sequential continuation use a fresh context, read the same authoritative working copy and current state, and verify the legal next action. No migration of running workers or simultaneous cross-tool collaboration is implied.

Normal owner acceptance and implementation gates stay in effect, including the separate IU Plan acceptance when IUs apply. Use `hirmos status` to inspect; use the next legal command only when the governing records allow it. If close is interrupted, preserve the active session and trustworthy recovery material; see [Close, Archive, and Accepted State](../../2-methodology/close-archive-and-accepted-state.md).

For the governing details see [Capability collaboration](../../../core/protocol/CAPABILITY_COLLABORATION.md) and [Integration tools](../../reference/integration-tools.md). The installed protocol and current project authority take precedence over this guide.
