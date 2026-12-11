# Installation

HIRMOS installs into a target project as one project-local framework folder:

```text
_hirmos/
```

The installed framework folder is self-contained and should live beside your project files.

## Install with the CLI

Install the HIRMOS CLI from npm:

```bash
npm install -g hirmos
```

Then initialize HIRMOS inside your project:

```bash
cd /your/project/path
hirmos init
```

The CLI installs the framework payload and selected AI-tool integration files. It does not own the framework method, session lifecycle, or integration templates.

## Update an existing installation

Use the updater only at an **idle HIRMOS session boundary**. If a governed session is active, finish and close it under the currently installed framework first.

Update the terminal CLI, then update the project-local framework:

```bash
npm install -g hirmos@latest
cd /your/project/path
hirmos update
```

To pin a specific framework release:

```bash
hirmos update --version X.Y.Z
```

The update command replaces framework-owned files while preserving `_hirmos/system/`, `_hirmos/session/`, `_hirmos/inputs/`, independently installed extensions under `_hirmos/extensions/`, and project-local configuration. It reconciles and regenerates the integrations already recorded in the project, validates the staged and installed framework, and rolls back the framework/integration swap if a post-swap step fails. Python 3 is required because validation is part of the update transaction. The installer checks ownership of all affected projections before live mutation and refuses unresolved customization or path conflicts. The consumer collaboration setting and integration selection remain consumer-owned, including absence. A failed update preserves existing records rather than migrating incompatible archives automatically.

After a successful update, open a **new AI-agent context** so the upgraded bootstrap and generated integration surfaces are loaded.

For the complete CLI guide, including version checks, updates, `--integration`, `--source`, `--version`, and `--offline`, see [CLI Reference](../../reference/cli-reference.md).

The canonical integration registry and templates live inside the framework payload:

```text
_hirmos/integrations/agent-tools/
```

## Supported AI-tool integrations

HIRMOS supports these integration targets:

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

Some tools intentionally share the same generated instruction file. For example, `agents`, `codex`, and `opencode` can share `AGENTS.md` where that is the tool-facing instruction surface.

These are installation/instruction targets, not a guarantee that every tool supports native independent engineering roles. See [Selective engineering collaboration](selective-collaboration.md) for actual qualified scope, policy and limitations.

## Manual install

For a **first installation only**, you can also copy the release package's `_hirmos/` folder into the target project root. Do not overwrite an existing project's `_hirmos/` folder manually to perform an upgrade; use `hirmos update` so project state and configuration are preserved.

Manual installation does not generate tool-specific integration files. In that case, initialize the AI tool with this fallback bootstrap prompt:

```text
Read and follow _hirmos/AGENTS.md
```

## What the project root should look like

```text
your-project/
├── your existing project files
├── AGENTS.md or other tool integration files
└── _hirmos/
    ├── AGENTS.md
    ├── hirmos.config.json
    ├── core/
    ├── docs/
    ├── extensions/
    ├── inputs/
    ├── integrations/
    ├── session/
    ├── system/
    ├── stacks/
    └── tools/
```

Do not copy development-only work areas into a normal target project. The installed `_hirmos/` folder is the runtime authority for the framework.

## Framework workflow commands

After bootstrap, the common HIRMOS workflow commands are:

```text
hirmos start "<your request>"
hirmos continue
hirmos status
hirmos close
```

These are agent-facing HIRMOS commands used inside the AI-tool conversation. They are not terminal CLI commands. See [Framework Command Reference](../../reference/framework-command-reference.md).

## Validate an installation

If Python is available, you can check the installed framework surface with:

```bash
python3 _hirmos/tools/validate.py
```

Validation checks the installed framework structure and key static rules. It does not prove that a particular run was correct; active run correctness depends on session artifacts, execution controls, unresolved-item disposition, and evidence.

When you install an AI-tool integration, the framework package should include and install the integration registry and templates:

```text
_hirmos/integrations/agent-tools/registry.json
_hirmos/integrations/agent-tools/templates/
```

If `hirmos init --integration <tool>` reports a missing registry or template, reinstall from a complete framework package before starting a dogfood run.

## Runtime state

A fresh installation includes minimal runtime folders. Active session artifacts are created from templates when HIRMOS commands require them. Do not edit templates as if they were runtime evidence.
