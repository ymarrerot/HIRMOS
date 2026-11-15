#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="${1:-$(cd "$SCRIPT_DIR/../.." && pwd)}"
cd "$ROOT"

fail() {
  echo "ERROR: $*" >&2
  exit 1
}

# This verifier must stay standalone: public CI runs it without the private
# maintainer workspace. It creates no temporary files, so concurrent runs
# against different (or the same unchanged) trees cannot affect each other.

# run_quiet <operation> <command...>
# Successful checks stay silent. A failing check names the operation and
# prints the command's captured output before failing.
run_quiet() {
  local label="$1" output rc
  shift
  if output="$("$@" 2>&1)"; then
    return 0
  else
    rc=$?
  fi
  [ -z "$output" ] || printf '%s\n' "$output" >&2
  fail "$label failed (exit $rc) in $ROOT"
}

# scan_forbidden <grep arguments...>
# Prints matching lines to stderr and returns 1 when forbidden content is found,
# returns 0 when nothing matches, and fails immediately when grep itself cannot
# complete (an operational failure is never treated as absence of matches).
scan_forbidden() {
  local output rc
  if output="$(grep "$@" 2>&1)"; then
    rc=0
  else
    rc=$?
  fi
  case "$rc" in
    0) printf '%s\n' "$output" >&2; return 1 ;;
    1) return 0 ;;
    *)
      [ -z "$output" ] || printf '%s\n' "$output" >&2
      fail "content scan could not complete (grep exit $rc) in $ROOT"
      ;;
  esac
}

require_path() {
  local p="$1"
  [ -e "$p" ] || fail "required path missing: $p"
}

for p in \
  README.md \
  LICENSE \
  .github \
  .github/scripts/verify-public-repo.sh \
  _hirmos \
  _hirmos/AGENTS.md \
  _hirmos/README.md \
  _hirmos/hirmos.config.json \
  _hirmos/CHANGELOG.md \
  _hirmos/UPGRADE_GUIDE.md \
  _hirmos/core \
  _hirmos/docs \
  _hirmos/extensions \
  _hirmos/integrations \
  _hirmos/inputs \
  _hirmos/inputs/README.md \
  _hirmos/inputs/uploads/README.md \
  _hirmos/tools/validate.py; do
  require_path "$p"
done

for p in \
  playbook.md \
  _internal \
  ops \
  tools \
  AGENTS.md \
  HIRMOS_ORCHESTRATOR.md \
  CHANGELOG.md \
  UPGRADE_GUIDE.md; do
  [ ! -e "$p" ] || fail "local-only or obsolete public repo path present: $p"
done

run_quiet "framework config JSON check (_hirmos/hirmos.config.json)" python3 -m json.tool _hirmos/hirmos.config.json
run_quiet "framework validator (_hirmos/tools/validate.py)" python3 _hirmos/tools/validate.py

# Public-facing markdown should not point users at local maintainer workspace paths.
if ! scan_forbidden -RInE '(^|[^[:alnum:]_])(playbook\.md|_internal/|ops/|tools/cli)([^[:alnum:]_]|$)' \
  README.md .github _hirmos/docs _hirmos/integrations/agent-tools \
  --include='*.md' --include='*.yml' --include='*.yaml'; then
  fail "public-facing docs reference local maintainer workspace paths"
fi

# Public documentation must use released behavior names rather than maintainer project-plan identifiers.
# Runtime authority/validator diagnostics may retain internal provenance, but READMEs and docs may not.
INTERNAL_ID_PATTERN='PROD-L[0-9]+([.][[:alnum:].-]+)?|(^|[^[:alnum:]_])L[0-9]+[.][0-9]+'
internal_ids_found=0
scan_forbidden -RInE "$INTERNAL_ID_PATTERN" _hirmos/docs --include='*.md' || internal_ids_found=1
scan_forbidden -RInE "$INTERNAL_ID_PATTERN" _hirmos --include='README.md' || internal_ids_found=1
scan_forbidden -nE "$INTERNAL_ID_PATTERN" README.md _hirmos/CHANGELOG.md _hirmos/UPGRADE_GUIDE.md || internal_ids_found=1
if [ "$internal_ids_found" -ne 0 ]; then
  fail "public documentation contains maintainer project-plan identifiers"
fi

echo "PASS: public repository surface is ready"
