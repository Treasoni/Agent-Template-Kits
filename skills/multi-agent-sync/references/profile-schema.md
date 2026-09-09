# Shared manifest and target profiles

`agent-sync.json` is a tracked JSON object with `version: 2`, a nonempty `targets`
array, and an explicit `assets` array. An empty asset array is valid. Asset IDs
are unique lowercase identifiers containing letters, digits, `.`, `_`, `:`, `-`.

```json
{
  "version": 2,
  "targets": ["codex", "claude"],
  "assets": [
    {"id": "skill:review", "scope": "skills", "source": "skills/review", "destination": "review", "mode": "copy"},
    {"id": "shared-rules", "scope": "rules", "source": "templates/shared/rules.md", "destination": "shared.md", "mode": "template"},
    {"id": "shared-instructions", "scope": "rules", "source": "templates/shared/instructions.md", "mode": "block"},
    {"id": "learning-hook", "scope": "hooks", "source": "templates/shared/read_learnings.py", "destination": "read_learnings.py", "mode": "copy", "event": "SessionStart"},
    {"id": "shared-mcp", "scope": "mcp", "source": "templates/shared/mcp.json", "mode": "mcp"}
  ]
}
```

Every declared source must exist beneath `skills/` or `templates/`. An optional
asset `targets` array narrows the manifest targets. `destination` is relative to
the profile's scope directory; directory sources preserve their subtree. Use
`skill:<directory-name>` IDs and matching destinations for canonical skills so
both entrypoints share the same owner. Skills copy bytes and filter only the
root `agents/` directory when the profile excludes UI metadata. Unknown files
and nested directories named `agents` are preserved.

`template` expands only `{{name}}`, `{{agent_dir}}`, `{{skills_dir}}`,
`{{rules_dir}}`, `{{scripts_dir}}`, `{{hooks_dir}}`, `{{entry_file}}`,
`{{hook_config}}`, `{{skill_registry}}`, and `{{prompt_cache_rule}}`. Unknown
placeholders fail. `block` renders an instruction snippet inside
`<!-- agent-sync:<id>:begin -->` / `<!-- agent-sync:<id>:end -->` in `entry_file`.
Keep each shared block separate; overlapping or broken markers are invalid.

Profiles are the repository's existing scalar YAML contracts under `profiles/`.
Skills/rules/scripts/hooks use their declared directories. Workflows use
`<agent_dir>/workflows`. The installer seeds Codex/Claude by default; add
`--target codebuddy` explicitly when installing that adapter. Custom public
profiles can generate files, but unsupported hook/MCP adapters fail.

Public profile YAML is the layout source of truth. The skill's generated JSON
bundle is an offline installation snapshot, verified with
`scripts/sync-agent-profile-bundle.py --check` and refreshed with `--apply` in
the template repository. Do not edit that bundle independently.

## Configuration adapters

Hooks share a Python source and a declared `SessionStart` or `Stop` event.
Bootstrap renders the existing Codex, Claude Code, or CodeBuddy command-hook
shape with the current Python executable. Ownership covers the full matching
entry, identified by event and exact Python script path. Ambiguous matches or
modified entries fail. Native support must still be checked in the actual agent
version; file-generation tests alone do not establish runtime compatibility.

MCP sources contain exactly `{"mcpServers": {...}}`. Supported server fields:
`type`, `command`, `args`, `env` for stdio; `type`, `url`, `headers` for HTTP.
Unsupported transports/fields fail. Claude and CodeBuddy share `.mcp.json`;
Codex uses `<agent_dir>/config.toml`. Shared physical server entries coalesce
only when their owner and generated values match. A target-specific declaration
cannot silently override another target's shared server.

JSON/TOML is parsed and regenerated when managed entries change: unrelated
values survive, but formatting and TOML comments may be normalized. A no-op
check/apply preserves the original bytes. Python 3.10 TOML parsing and TOML
writing use bundled MIT-licensed libraries; no runtime download is required.

Environment references are rendered without reading their values. For Codex,
`env: {"name": "${name}"}` becomes `env_vars = ["name"]`; a header equal to
`${name}` becomes `env_http_headers`, and `Authorization: Bearer ${name}` uses
`bearer_token_env_var`. Embedded expressions, renamed stdio variables, and
references in Codex command/args/URL fail instead of writing literal broken
expressions. Claude/CodeBuddy retain the reference strings; HTTP transport is
normalized to `http`. Credential expansion by CodeBuddy remains a native
integration acceptance item. See [OpenAI MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).

Codex project hooks also require project trust and trust for the current hook
definition. The synchronizer does not change those trust decisions. See
[OpenAI hook discovery and trust](https://learn.chatgpt.com/docs/hooks).
