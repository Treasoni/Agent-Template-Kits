#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

log() {
  printf 'validate: %s\n' "$*"
}

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    printf 'validate: missing required command: %s\n' "$1" >&2
    exit 1
  fi
}

require_command bash

is_python3() {
  "$1" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1
}

find_python() {
  if [ -n "${PYTHON:-}" ] && is_python3 "$PYTHON"; then
    printf '%s\n' "$PYTHON"
    return 0
  fi
  if command -v python3 >/dev/null 2>&1 && is_python3 python3; then
    printf '%s\n' python3
    return 0
  fi
  if command -v python >/dev/null 2>&1 && is_python3 python; then
    printf '%s\n' python
    return 0
  fi
  return 1
}

PYTHON_BIN="$(find_python)" || {
  printf '%s\n' 'validate: missing required command: Python 3.10+ (python3 or python)' >&2
  exit 1
}

log "python syntax"
"$PYTHON_BIN" -m py_compile \
  scripts/bash_runtime.py \
  scripts/install.py \
  scripts/project_starter.py \
  templates/starter/ai/agent.py \
  templates/starter/ai/scripts/jsonc.py \
  templates/starter/ai/scripts/managed_settings.py \
  templates/starter/ai/scripts/project_files.py \
  templates/starter/ai/scripts/project_sync.py \
  templates/starter/ai/scripts/project_workflow.py \
  templates/starter/ai/scripts/verification.py \
  skills/workflow-todo-state/scripts/workflow_state.py \
  templates/starter/ai/scripts/rulesync_tool.py \
  templates/starter/ai/scripts/rulesync_updates.py \
  templates/starter/ai/scripts/starter_checks.py \
  templates/starter/ai/hooks/post_conversation.py \
  scripts/profile_contract.py \
  scripts/render-user-guide.py \
  templates/self-learning/install.py \
  templates/self-learning/hooks/read_learnings.py \
  templates/env/install.py \
  skills/sync-skill-registry/scripts/sync_skill_registry.py \
  skills/maintain-learnings/scripts/audit_learnings.py \
  skills/manifest-platform/assets/platform/manifest-registry.py \
  scripts/check-docs.py \
  scripts/sync-runtime-skills.py \
  scripts/validate-profiles.py \
  skills/multi-agent-sync/scripts/install.py \
  skills/multi-agent-sync/scripts/sync_agents.py \
  skills/multi-agent-sync/scripts/sync_engine.py \
  skills/multi-agent-sync/scripts/sync_formats.py \
  skills/multi-agent-sync/scripts/sync_profiles.py \
  scripts/sync-agent-profile-bundle.py \
  skills/multi-agent-sync/scripts/bootstrap.py \
  skills/multi-agent-sync/scripts/validate_portability.py \
  .codex/platform/manifest-registry.py

log "shell syntax"
bash -n \
  templates/cache/prompt-cache-bootstrap.sh \
  skills/prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh \
  skills/security-secret-audit/scripts/audit-secrets.sh \
  skills/manifest-platform/scripts/install.sh \
  skills/workflow-todo-state/scripts/install.sh \
  skills/workflow-todo-state/scripts/todo-state.sh \
  skills/workflow-todo-state/scripts/sync-workflow-routing.sh \
  templates/self-learning/hooks/read-learnings.sh \
  templates/env/codex/scripts/check-env-template.sh \
  templates/env/claude/scripts/check-env-template.sh

if command -v perl >/dev/null 2>&1; then
  log "perl syntax"
  perl -c skills/security-secret-audit/scripts/detect-secrets.pl >/dev/null
  perl -c skills/security-secret-audit/scripts/detect-risks.pl >/dev/null
fi

TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/agent-template-kits-validate.XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT

log "self-learning generic install"
"$PYTHON_BIN" templates/self-learning/install.py --target "$TMP_DIR" --profile generic --overwrite >/dev/null

log "env generic install"
"$PYTHON_BIN" templates/env/install.py --target "$TMP_DIR" --profile generic --overwrite >/dev/null
test -f "$TMP_DIR/.agent/rules/common/env.md"
test -x "$TMP_DIR/.agent/scripts/check-env-template.sh"

log "prompt-cache generic install"
bash templates/cache/prompt-cache-bootstrap.sh --apply --platform none --agent generic,.agent,AGENTS.md --target "$TMP_DIR" >/dev/null
bash skills/prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh --apply --platform none --agent generic,.agent,AGENTS.md --with-skill --target "$TMP_DIR" >/dev/null
bash skills/prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh --check --platform none --agent generic,.agent,AGENTS.md --target "$TMP_DIR" >/dev/null
test -f "$TMP_DIR/.agent/skills/prompt-cache-optimizer/SKILL.md"
test ! -e "$TMP_DIR/.llm"
bash skills/prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh --apply --platform none --agent generic,.agent,AGENTS.md --with-observability --target "$TMP_DIR" >/dev/null
bash skills/prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh --check --platform none --agent generic,.agent,AGENTS.md --with-observability --target "$TMP_DIR" >/dev/null
test -f "$TMP_DIR/.llm/prompt-cache/llm-usage-event.schema.json"
test -f "$TMP_DIR/.llm/prompt-cache/regression-cases.json"

log "workflow generic install"
bash skills/workflow-todo-state/scripts/install.sh "$TMP_DIR" --agent-dir .agent --with-skill --init-layout --update-agents --force >/dev/null
mkdir -p "$TMP_DIR/.agent/workflows/demo-flow"
{
  printf '%s\n' 'workflow_id: demo-flow'
  printf '%s\n' 'required: true'
  printf '%s\n' 'when_to_use: "Demo workflow"'
  printf '%s\n' 'triggers: "demo; test"'
  printf '%s\n' 'excludes: "read-only"'
  printf '%s\n' 'state_file_pattern: "workspace/workflow-runs/demo-{task}.workflow.md"'
} > "$TMP_DIR/.agent/workflows/demo-flow/routing.yaml"
printf '%s\n' '# Demo' > "$TMP_DIR/.agent/workflows/demo-flow/workflow.md"
bash "$TMP_DIR/.agent/scripts/sync-workflow-routing.sh" >/dev/null
bash "$TMP_DIR/.agent/scripts/sync-workflow-routing.sh" --check >/dev/null

log "manifest platform generic install"
MANIFEST_TMP="$TMP_DIR/manifest-platform-target"
mkdir -p "$MANIFEST_TMP"
bash skills/manifest-platform/scripts/install.sh --target "$MANIFEST_TMP" --agent-dir .agent --validate >/dev/null
test -x "$MANIFEST_TMP/.agent/platform/manifest-registry.py"
test -f "$MANIFEST_TMP/.agent/platform/registry.yaml"

log "skill registry generic dry-run/apply"
"$PYTHON_BIN" skills/sync-skill-registry/scripts/sync_skill_registry.py --profile generic --root "$TMP_DIR" --create --with-skill --dry-run >/dev/null
test ! -e "$TMP_DIR/.agent/rules/common/skill-invocation.md"
"$PYTHON_BIN" skills/sync-skill-registry/scripts/sync_skill_registry.py --profile generic --root "$TMP_DIR" --create --with-skill >/dev/null
test -f "$TMP_DIR/.agent/skills/sync-skill-registry/SKILL.md"

log "learning hook"
"$PYTHON_BIN" "$TMP_DIR/.agent/hooks/read_learnings.py" --project-root "$TMP_DIR" >/dev/null

log "portable profile bundle"
"$PYTHON_BIN" scripts/sync-agent-profile-bundle.py --check

log "runtime skill sources"
"$PYTHON_BIN" scripts/sync-runtime-skills.py --validate >/dev/null

log "public documentation"
"$PYTHON_BIN" scripts/check-docs.py >/dev/null

log "profile contracts"
"$PYTHON_BIN" scripts/validate-profiles.py >/dev/null

log "strict environment template"
bash .codex/scripts/check-env-template.sh --strict

log "strict project security audit"
bash skills/security-secret-audit/scripts/audit-secrets.sh --project --strict

log "regression tests"
"$PYTHON_BIN" -m unittest discover -s tests -p 'test_*.py'

log "ok"
