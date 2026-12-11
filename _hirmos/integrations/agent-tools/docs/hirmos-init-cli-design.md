# hirmos init CLI Implementation Design

## Status

**Status:** Terminal installer behavior contract, including ownership-aware init and update. Version selection and distribution qualification remain separate. Maintainer implementation source is outside the public repository surface.

## Purpose

Define the product-facing TypeScript CLI design for:

```bash
hirmos init [project-path] [--integration <ids>] [--source <path>] [--version <version>] [--offline]
```

The CLI exists to make an installed HIRMOS project discoverable to agent-native tools. It does not replace the HIRMOS agent instructions and does not run HIRMOS workflows.

## Product boundary

`hirmos init` is a developer-product entrypoint.

It must:

- make HIRMOS discoverable to selected agent tools;
- preserve user-owned files through managed blocks and exact-content ownership of whole-file projections;
- update `_hirmos/hirmos.config.json` with installed integration metadata;
- keep the canonical HIRMOS agent instruction authority at `_hirmos/AGENTS.md`.

It must not:

- invoke Claude, Cursor, Copilot, Codex, Gemini, OpenCode, Windsurf, Kiro, or any other agent;
- run HIRMOS workflow commands;
- implement independent workflow authority in native commands or skills;
- duplicate HIRMOS agent-instruction doctrine in integration files;
- make `_hirmos/integrations/agent-tools/` part of Core runtime behavior.

## Package and ownership boundary

The public framework payload owns the integration registry and templates consumed by `hirmos init`:

```text
_hirmos/integrations/agent-tools/
```

The CLI implementation source is maintained outside the public repository surface. Public docs should describe the CLI behavior specification, not local maintainer source paths.

Do not place CLI implementation authority under:

```text
_hirmos/core/
_hirmos/integrations/agent-tools/
_hirmos/extensions/
```

Rationale:

- `_hirmos/core/` is framework/bootstrap authority, not product CLI source.
- `_hirmos/integrations/agent-tools/` contains integration templates consumed by the CLI, not the CLI implementation.
- `_hirmos/extensions/` contains workflow capabilities.
- local maintainer automation remains outside the public repository surface.

## CLI implementation note

The CLI is implemented and released as product tooling by the maintainer. The public repository documents the expected behavior of `hirmos init`; it does not expose the local maintainer workspace source layout for the CLI.

## Command surface

The CLI implements:

```bash
hirmos init [project-path] [--integration <comma-separated-list>] [--source <path>] [--version <version>] [--offline]
```

Defaults:

```text
project-path = .
integration = agents
source = existing _hirmos/ inside project-path, otherwise latest GitHub release
version = latest
```

Accepted integration ids:

```text
agents
claude
cursor
copilot
codex
opencode
gemini
windsurf
kiro
```

Special integration shorthands are deferred.

Do not implement framework workflow commands as terminal CLI commands:

```bash
hirmos start
hirmos status
hirmos continue
hirmos close
```

Those commands are interpreted inside the AI-agent conversation after HIRMOS bootstrap. The terminal CLI remains focused on installation and integration setup for this release.

## Source behavior

### Existing project mode

If the target project already contains:

```text
_hirmos/AGENTS.md
```

then `hirmos init` uses the existing `_hirmos/` folder and does not reinstall HIRMOS.

### Local source mode

If `_hirmos/` does not exist and `--source` is provided, the CLI supports source paths that are either:

```text
/path/to/hirmos-framework.zip
/path/to/folder-containing-_hirmos
/path/to/_hirmos
```

The installer should copy the `_hirmos/` payload into the target project.

### Remote release install

If `_hirmos/` does not exist and `--source` is not provided, the CLI downloads the HIRMOS framework release package from GitHub Releases.

Supported forms:

```bash
hirmos init
hirmos init --version latest
hirmos init --version 1.3.1
hirmos init --version v1.3.1
```

`--source` remains the deterministic local/offline path. `--offline` disables remote download and requires an existing `_hirmos/` or `--source`.

## Init algorithm

For `hirmos init`:

1. Resolve and inspect the selected project root. Stage a missing framework from the chosen local or remote source; do not publish it yet.
2. Validate required payload surfaces, registry, configuration and selected integration IDs.
3. Derive canonical registered previous projections from the installed payload and intended projections from the selected/registered integrations. A fresh source does not grant previous registration or policy.
4. Plan all affected paths against the real project and refuse unresolved ownership/path conflicts before mutation.
5. Publish the staged framework if missing, apply necessary projection changes and record selected IDs. Leave exact matches unchanged.
6. Restore affected files/modes and created directories on ordinary failures; report rollback failure and retain recovery material. Report actual changes, unchanged targets and unavailable IDs.

`hirmos update` uses the same projection planning and the existing idle, staged-validation, framework backup and rollback boundary. Previous ownership is derived from the installed registry and payload; the intended render uses the incoming payload. Preserve consumer policy and installed selection, including absence.

## Integration target update behavior

The CLI must consume:

```text
_hirmos/integrations/agent-tools/registry.json
_hirmos/integrations/agent-tools/templates/
```

It must not hardcode integration targets in CLI source except as defensive tests.

If multiple selected integrations share the same target path, the target file is updated once.

Example:

```bash
hirmos init --integration agents,codex,opencode
```

Updates:

```text
AGENTS.md
```

Records:

```json
{
  "integrations": {
    "installed": ["agents", "codex", "opencode"]
  }
}
```

## Managed-block algorithm

The registry markers delimit only always-on guidance. Whole-file commands and skills have a different ownership rule. Use [Integration File Ownership and Managed Block Rules](../managed-blocks.md) for the canonical file-update, conflict and retirement rules.

## `_hirmos/hirmos.config.json` merge behavior

The CLI must treat `_hirmos/hirmos.config.json` as project-local HIRMOS configuration metadata.

It is not runtime truth and not workflow authority. It must not configure user-facing interaction modes; HIRMOS uses the single canonical interaction posture authority.

Expected shape:

```json
{
  "schema_version": 1,
  "hirmos": {
    "framework_path": "_hirmos"
  },
  "stack": {
    "active_stack": "generic"
  },
  "integrations": {
    "installed": []
  }
}
```

Merge rules:

- parse JSON strictly;
- fail clearly if invalid;
- preserve unknown fields;
- preserve existing `stack`, `hirmos`, and unknown fields;
- create `integrations.installed` if missing;
- append selected integration ids if missing;
- do not remove existing integration ids;
- normalize installed integration order according to registry order;
- preserve ids already present but unknown to the current registry only if they are already installed;
- write formatted JSON only when the selected configuration changes; preserve the entire existing collaboration property including absence. On fresh installation, use explicit selected integrations without importing a package registration or policy.
- interaction posture is not configurable through project config; HIRMOS uses the canonical posture authority in `_hirmos/core/authority/INTERACTION_POSTURE.md`.

Example:

Before:

```json
{
  "schema_version": 1,
  "hirmos": {
    "framework_path": "_hirmos"
  },
  "stack": {
    "active_stack": "generic"
  },
  "integrations": {
    "installed": ["agents"]
  }
}
```

Command:

```bash
hirmos init --integration claude,cursor,copilot
```

After:

```json
{
  "schema_version": 1,
  "hirmos": {
    "framework_path": "_hirmos"
  },
  "stack": {
    "active_stack": "generic"
  },
  "integrations": {
    "installed": ["agents", "claude", "cursor", "copilot"]
  }
}
```

## Output behavior

### First initialization

If no integrations were previously installed, print:

```text
HIRMOS initialized.

Installed integrations:
- agents

Next step:
Open your AI coding tool in this project. The generated integration file is the normal bootstrap path. Then run a HIRMOS workflow command inside the AI-agent conversation, for example:

```text
hirmos start "<your request>"
hirmos status
hirmos continue
hirmos close
```

Fallback initialization:
If your tool does not automatically pick up the selected agent/tool integration files, copy and paste this prompt into your agent:

```text
Read and follow the instructions on _hirmos/AGENTS.md.
```

To add more integrations later:
hirmos init --integration claude,cursor,copilot
```

### Adding integrations later

If integrations were already installed, print:

```text
HIRMOS integrations updated.

Added:
- claude
- cursor
- copilot

Already installed:
- agents
```

Avoid printing a long first-run tutorial on every re-run.

## Error behavior

The CLI should fail closed and preserve files when a blocking condition appears.

Blocking errors include:

- target project path does not exist;
- missing `_hirmos/` and no `--source` provided;
- malformed source package;
- missing `_hirmos/AGENTS.md`;
- invalid `_hirmos/hirmos.config.json` JSON;
- invalid integration id;
- malformed registry;
- template missing or lacking exactly one managed block;
- target file contains malformed or multiple HIRMOS managed blocks.

Use clear, actionable messages. Do not partially update project config if integration file generation failed.

## Failure recovery boundary

Complete preflight before live mutation. Stage a new installation and use the existing update framework backup. Back up only affected integration/config files and their permission bits; restore those on ordinary failure, removing only invocation-created files and empty directories. Report failures in recovery and retain the recovery material. No crash-atomic guarantee, concurrent-writer lock, persistent ownership registry or security sandbox is implied.

## Validation commands for CLI implementation

Minimum validation:

```bash
npm test
npm run build
hirmos init <fixture> --integration agents
hirmos init <fixture> --integration claude,cursor,copilot
hirmos init <fixture> --integration agents,codex,opencode
python3 -m json.tool <fixture>/_hirmos/hirmos.config.json
python3 <fixture>/_hirmos/tools/validate.py
```

Fixture cases:

```text
fresh project with existing _hirmos/
project without _hirmos/ using --source zip
project without _hirmos/ using --source folder
existing AGENTS.md without HIRMOS block
existing AGENTS.md with HIRMOS block
malformed AGENTS.md with duplicate HIRMOS blocks
shared target agents,codex,opencode
invalid integration id
invalid hirmos.config.json
```

## Release packaging impact

The public framework package includes the framework payload consumed by `hirmos init`. CLI implementation source is maintained outside the public repository surface.

The Core package must continue to include:

```text
_hirmos/integrations/agent-tools/
```

because installed projects need the registry and templates for idempotent `hirmos init` re-runs.

The public repository may include:

```text
```

for npm publishing and contributor visibility.

## CLI implementation checklist

- [x] Implement `hirmos init` argument parsing.
- [x] Implement local `_hirmos/` verification.
- [x] Implement `--source` zip/folder install.
- [x] Implement registry loading from `_hirmos/integrations/agent-tools/registry.json`.
- [x] Implement managed-block update algorithm.
- [x] Implement shared-target deduplication.
- [x] Implement `_hirmos/hirmos.config.json` merge.
- [x] Add unit tests for managed-block and project config merge behavior.
- [x] Add fixture/integration tests for init scenarios.
- [x] Update README/docs after CLI behavior was validated.

## Non-goals

- No direct agent invocation.
- No shell workflow commands for Requirements/System Design/Implementation.
- No separate native workflow engine.
- No extension installation.
- No integration removal command.
- No package publishing automation.


## General run preflight note

Installed projects should treat missing generated integration files as general run preflight issues, not special run-category failures. If a user installed from `dist` without generating an integration, HIRMOS can still bootstrap through `_hirmos/AGENTS.md` when that fallback is sufficient, but integration-specific affordances require the corresponding `hirmos init --integration <tool>` output and registry/templates.
