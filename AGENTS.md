# Project Instructions

## Repository Context

This repository is Agent Template Kits: a template source for installing agent engineering assets into other projects. It is not a deployable application.

## Repository Layout

| Path | Purpose |
| --- | --- |
| `profiles/` | Built-in agent layout contracts in YAML. |
| `templates/` | Installable rules, hooks, and seed files for self-learning, env, and cache components. |
| `skills/` | Distributable skill packages. |
| `scripts/` | Repository-level tooling such as install, validation, docs checks, and runtime skill sync. |
| `.agents/skills/` | Gitignored Codex runtime adapter generated from canonical and locked sources. |
| `.codex/` | This repository's Codex rules, hooks, scripts, and workflows. |
| `.claude/skills/` | Gitignored Claude Code runtime adapter. |
| `agent-sync.json` | Explicit shared assets, source paths, targets, and render modes. |
| `.agent-sync/` | Gitignored sync tools, ownership fingerprints, and recovery journal. |
| `tests/` | Regression and quality guard tests. |
| `docs/` | Portability docs, design plans, and user-facing documentation. |
| `.learnings/` | Self-learning records and distilled rules. |

## Verification Commands

```bash
./scripts/validate.sh
bash .codex/scripts/check-env-template.sh --strict
bash .codex/scripts/sync-workflow-routing.sh --check
skills/security-secret-audit/scripts/audit-secrets.sh --project --strict
python3 scripts/validate-profiles.py
python3 scripts/sync-agent-profile-bundle.py --check
python3 scripts/check-docs.py
python3 scripts/sync-runtime-skills.py --validate
git diff --check
```

## Core Workflows

### Add an Agent Profile

1. Create a YAML file under `profiles/` based on the existing profile schema.
2. Include `name`, `description`, `agent_dir`, `skills_dir`, `rules_dir`, `scripts_dir`, `hooks_dir`, `entry_file`, `hook_config`, `hook_template`, `include_openai_yaml`, `env_template`, `skill_registry`, and `prompt_cache_rule`.
3. Update the profile tables in `README.md` and docs.
4. Validate with `python3 scripts/validate-profiles.py`; if Codex/Claude/CodeBuddy layouts changed, refresh the offline bundle with `python3 scripts/sync-agent-profile-bundle.py --apply` and verify `--check`.

### Add a Skill

1. Create `skills/<skill-name>/` as the canonical distributable source.
2. Include `SKILL.md`; add `scripts/`, `references/`, `assets/`, and `agents/openai.yaml` only when useful.
3. For distribution, add an explicit `skills` asset to `agent-sync.json` with ID `skill:<skill-name>`, source `skills/<skill-name>`, destination `<skill-name>`, and mode `copy`.
4. Run `python3 scripts/sync-runtime-skills.py --validate`; use `--apply` only to refresh ignored local runtime adapters.
5. Update `README.md` and docs.

### Release

1. Update `CHANGELOG.md`.
2. Ensure `./scripts/validate.sh` passes.
3. Tag and push the release.

## Coding Conventions

- Python targets 3.10+, with type annotations, `pathlib.Path`, and f-strings.
- Bash scripts use `#!/usr/bin/env bash` and `set -euo pipefail`.
- YAML profile files are UTF-8 and do not use tabs.
- Markdown docs in Chinese should stay Chinese; `SKILL.md` files should stay English.
- Use `/` paths for portability and avoid relying on `~` expansion.
- Hook scripts are Python 3 and generate host-local config through bootstrap scripts.
- Security audit output must never include raw secret values.
- Installers default to dry-run or non-destructive behavior unless an explicit apply or overwrite flag is given.

## Key Conventions

- `.agents/skills/`, `.claude/skills/`, `.codebuddy/skills/`, `.agent-runtime/`, `.agent-sync/`, and host settings files are generated and gitignored.
- After a fresh clone, run `python3 scripts/sync-runtime-skills.py --apply`; add `--with-external` only for locked third-party development skills.
- Cross-profile generation reads `agent-sync.json` and public `profiles/`; never promote a runtime directory to a shared source. Preview before apply. Run bootstrap only after syncing declared hooks; use explicit `--prune` for unchanged retired outputs.
- `scripts/install.py` previews by default; use `--apply` to write changes.
- Skill registries preserve manually added external entries.
- After workflow routing changes, run `.codex/scripts/sync-workflow-routing.sh --check`.
- `validate.sh` is the main CI quality gate for push and PR checks.

## Dependencies

| Tool | Purpose | Required |
| --- | --- | --- |
| Python 3.10+ | Installers, hooks, registries, and tests. | Yes |
| Bash | Shell installers and checks. | Linux, macOS, WSL, or Git Bash |
| Git | Clone workflows and secret audit history mode. | Recommended |
| ripgrep (`rg`) | Strict env checks and fast repository search. | Required for env checks |
| Perl | Workflow state transitions and secret detection. | Required for those components |

<!-- self-learning:start -->
## Self-Learning

- Before task work, apply `.learnings/RULES.md`, `.learnings/ERRORS.md`, and recent `.learnings/LEARNINGS.md`.
- Codex loads the learning reminder through `.codex/hooks/read_learnings.py`. After a fresh clone, install `.agent-sync`, preview/apply its `sync_agents.py --scope hooks`, then preview/apply `bootstrap.py` to create host-local hook settings. Native agent trust is separate from generation.
- Record real recurring mistakes or reusable lessons in `.learnings/`, but fix the source skill, template, hook, script, or project rule before archiving resolved records.
- Shared skill sources live under `skills/`; local runtime adapters are generated with:

```bash
python3 scripts/sync-runtime-skills.py --validate
python3 scripts/sync-runtime-skills.py --apply
```

- Cross-profile configuration synchronization belongs to `multi-agent-sync`. When `.agent-sync/` is installed, preview with `python3 .agent-sync/sync_agents.py --check --scope skills` and apply only the affected scope.
<!-- self-learning:end -->

<!-- prompt-cache-bootstrap:begin -->
## Prompt Cache

- Follow `.codex/rules/common/prompt-cache.md` for high-frequency prompt design.
- Keep stable instructions and output formats before dynamic user input, file excerpts, dates, IDs, and runtime state.
- Reuse canonical templates and load long context only when needed.
<!-- prompt-cache-bootstrap:end -->

<!-- workflow-todo-state:start -->
## Workflow Todo State

Named workflow state files are the source of truth while a routed workflow is active.

- Workflow definitions live under `.codex/workflows/{workflow-id}/`.
- Workflow state files live under `workspace/workflow-runs/` and should be named after the task, for example `payment-refactor.workflow.md`.
- Before any action that changes project files, runs project commands, or calls external services, read `.codex/rules/workflow-routing.md` and match the user's original request against its triggers and exclusions.
- When a `Required: yes` workflow matches, read its `workflow.md`, create or resume its state file, and start the current phase before doing the work. Do not take the ordinary execution path instead.
- If the route is ambiguous, ask the user before acting.
- Read the active workflow state file before starting any phase; do not skip prerequisite phases.
- Change phase state only through `.codex/scripts/todo-state.sh`.
- Use one unique phase status line per phase, for example `> [P0] ⬜ 未开始 {not_started}`.
- The final phase requires `quality_gate: passed`; a temporary waiver also requires an owner and due date.
- Completed run states are removed or archived according to repository policy and do not replace changelogs or release notes.
- On resume after interruption, inspect the YAML frontmatter and current phase before acting.
- Each workflow directory must contain a `routing.yaml`. After creating, changing, renaming, or deleting a workflow, run `.codex/scripts/sync-workflow-routing.sh`; the update is incomplete until `.codex/scripts/sync-workflow-routing.sh --check` passes.
<!-- workflow-todo-state:end -->

<!-- env-template:codex:begin -->
## Environment Variables

- Follow `.codex/rules/common/env.md` whenever creating, updating, migrating, or auditing `.env`, `.env.example`, or environment-variable documentation.
- Keep committed env templates minimal, project-specific, and free of real secrets or machine-local absolute paths.
- After env template changes, run `.codex/scripts/check-env-template.sh`. Use `--strict` when you want unused documented variables to fail the check.
<!-- env-template:codex:end -->
