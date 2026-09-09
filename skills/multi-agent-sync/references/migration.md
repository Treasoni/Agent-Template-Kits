# Migration and recovery

1. Upgrade runtime tools with the installer. Preview first; existing different
   tools require `--force`. Public configuration is always preserved.
2. Run `.agent-sync/sync_agents.py --migrate`. It reads legacy profile ownership
   and reports source candidates and hashes, without publishing any directory or
   exposing file content. To focus a legacy candidate, add `--from claude
   --scope rules` to the migration command.
3. Review differences. Move reusable skills into `skills/` and other shared
   sources into `templates/`; leave platform-only files in place. Write explicit
   entries in `agent-sync.json`, and commit those sources and public profiles.
4. Run `--check`. Existing identical output is adoptable. Different unowned
   output remains a conflict: reconcile it with the desired shared source, or
   preserve it under an independent filename before generating. Never blindly
   select one platform's copy. Legacy whole-file instruction content and hooks
   need the same reconciliation; the tool does not infer shared boundaries.
5. Apply, then check again. For hooks also run bootstrap preview/apply/check.
   The repository's `sync-runtime-skills.py` uses the same engine and state for
   canonical skills; opt-in locked external skills have a separate scope.

Old `.agent-runtime/skills-state.json` lists are not proof that a file is safe to
replace: they contain no generated-content fingerprint. Keep them as migration
evidence. Adopt current matching files, and reconcile changed files explicitly.

## Cleanup

Removing a file from a source tree or removing an asset declaration reports
pending cleanup (exit `1`), even after `--apply`. Preview with `--check --prune`,
then apply with `--apply --prune`. This removes only owned, unchanged units;
unknown files and nonempty directories remain. A missing declared source root
is a configuration error, not an instruction to delete its generated files.

## Recovery

All writes are preflighted and serialized with a local lock. File changes and
ownership state use atomic replacement; state is committed last. The latest
transaction's original bytes and permissions are backed up in
`.agent-sync/local/transaction.json`, with restrictive permissions. Treat it as
private because configuration backups may contain local values.

An ordinary write failure attempts rollback. A process interruption may leave
an unfinished journal. Verify no synchronizer is running, remove a stale
`.agent-sync/local/write.lock` only after that verification, then run
`sync_agents.py --recover`. Recovery refuses to overwrite content changed since
the interrupted transaction. Resolve that conflict before retrying recovery.
Successfully committed transactions are not undone by `--recover`.
