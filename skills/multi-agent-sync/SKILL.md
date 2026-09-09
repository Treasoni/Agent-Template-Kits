---
name: multi-agent-sync
description: Use when generating declared shared agent assets into multiple coding agents, checking sync drift or conflicts, or migrating legacy cross-agent synchronization to an independent shared source.
---

# Multi-Agent Sync

Generate declared shared capabilities from independent sources. `skills/` holds
canonical skill packages, `templates/` holds shared templates and scripts, and
`agent-sync.json` selects assets and targets. Public `profiles/*.yaml` defines
layouts. Agent runtime directories are outputs, never implicit sources.

## Workflow

1. Read `agent-sync.json` and the selected public profiles. Edit the declared
   source, not generated targets. Ordinary edits to platform-specific files do
   not require synchronization.
2. Preview the affected scope with `sync_agents.py --check --scope <scope>`.
   Add `--target <name>` to limit the target. Both options are repeatable.
3. Resolve conflicts at their source before applying the same selection with
   `--apply`. A conflict blocks the whole invocation; do not bypass it by
   deleting ownership state or force-copying over the target.
4. Only when hooks change: sync their scripts, preview `bootstrap.py --check`,
   apply it, and check it again. Bootstrap manages only declared hook entries.
5. Check all scopes and run the target project's applicable verification.
   Use `validate_portability.py` to inspect declared shared sources. Confirm
   real agent loading when that runtime is available; otherwise report the
   integration as unverified.

Supported scopes: `skills`, `rules`, `hooks`, `scripts`, `workflows`, `mcp`.
Exit codes: `0` current/applied, `1` drift or pending cleanup, `2` conflict/error.
Default execution is read-only. Run scripts with Python 3.10+: `python3` on
macOS/Linux, or `py -3` on Windows.

## Ownership and preservation

- Copy files unchanged by default. Only assets explicitly using `template` or
  `block` mode expand `{{profile_field}}` placeholders. Never globally replace
  platform names, paths, or instruction filenames in ordinary text or code.
- Entry instructions use marked shared blocks; other prose remains independent.
  Hooks and MCP use per-entry ownership, preserving unrelated configuration.
- An unowned existing unit can be adopted only if it exactly matches the
  generated unit. A changed managed unit is a conflict unless it already equals
  the desired result. Extra files, including extras inside a skill, remain.
- Removing an asset/file reports pending cleanup. `--prune` removes only
  unchanged previously managed units; it never deletes an unknown file.
- All paths must remain inside the project without symlinks. Keep real
  credentials out of shared sources; never print secret values in diagnostics.
- `.agent-sync/local/` contains ownership fingerprints, the latest transaction
  backup and recovery journal. Keep it and host-local settings ignored. An
  interrupted transaction blocks new writes until `sync_agents.py --recover`
  restores it. Do not erase state to make a conflict disappear.

## Install or migrate

Install from this self-contained skill package:

```bash
python3 <skill-dir>/scripts/install.py <project> --dry-run
python3 <skill-dir>/scripts/install.py <project> --apply
```

The installer seeds public profiles and an empty shared manifest only when
missing, and appends missing runtime/settings ignore entries to `.gitignore`. Declare reviewed sources before syncing. `--force` upgrades runtime
tools with transaction backups; it never replaces public profiles or manifests.

For an old installation, run `sync_agents.py --migrate`. Legacy `canonical`,
`canonical_scopes`, and `.agent-sync/agents/` are migration evidence only.
`--from <agent> --scope <scope>` is accepted only with `--migrate`; it cannot
promote a runtime directory into a writable source.

- [Manifest and adapter contract](references/profile-schema.md): asset modes,
  template placeholders, supported configuration formats, and standalone use.
- [Migration and recovery](references/migration.md): reconcile legacy sources,
  preserve conflicts, manage cleanup, and recover failed writes.
