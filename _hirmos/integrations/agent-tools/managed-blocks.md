# Integration File Ownership and Managed Block Rules

These rules govern terminal `hirmos init` and `hirmos update` integration projections, not Core engineering execution. The installed registry and templates are the source for canonical previous and intended generated content. No ownership manifest is required.

## Managed guidance

Reserved markers delimit HIRMOS-owned guidance:

```md
<!-- HIRMOS:START -->
...
<!-- HIRMOS:END -->
```

- Create missing guidance from the canonical template. If a valid UTF-8 file has no block, append the block with necessary separation without changing existing bytes.
- Replace only the marker-delimited region of a valid single block; preserve every exterior byte, including BOM, whitespace, line endings and an unterminated consumer suffix. Refuse malformed or multiple blocks, invalid encoding, or an incompatible marker transition.
- Retire a known obsolete guidance file only if its entire content equals the previous generated file. Otherwise remove only the reserved block; retain exterior bytes or an unmarked user file.

## Whole-file commands and skills

Create missing projections and leave exact intended matches unchanged. Replace different existing content only when it exactly matches the previous registered projection. Remove an obsolete whole-file projection only with that same ownership evidence. Preserve and refuse customized or uncertain targets. The generated path name and registration alone do not establish ownership.

## Shared targets and preflight

Intentional shared targets with identical content/kind are planned once; for example `agents,codex,opencode` share `AGENTS.md`. Preflight all affected current, selected and retired targets, including config, before live writes. Refuse linked or multiply linked targets, linked ancestors, nonregular file targets, conflicting ancestors, outside/reserved paths and incompatible target aliases. This protects ordinary ownership and path integrity, not hostile packages or concurrent filesystem mutation.

## Configuration and failures

Record selected integrations only after successful projection. Retain unknown registered IDs and report unavailable projections. Updates preserve the current installed selection and entire collaboration property, including its absence; fresh installation uses explicit integration selection without importing a source package's policy or registration. Unrelated existing project configuration is preserved according to its ownership rules.

Refuse the whole operation on unresolved collisions. Ordinary application failure restores affected contents and file modes and removes only invocation-created files and empty directories; a newly installed framework is removed on ordinary init failure. Report rollback failures and retain recovery material. This is not crash-atomic recovery. Do not run agents, execute workflow commands, or infer authorization from installation.
