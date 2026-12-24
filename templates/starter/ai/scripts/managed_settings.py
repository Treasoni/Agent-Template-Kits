"""Reconcile only the servers and hook records that this project generated."""
from __future__ import annotations

import json
import re

from project_files import Project, digest, encode, normalized, read, safe_path

MCP = {".codex/config.toml": "mcp_servers", ".mcp.json": "mcpServers"}
HOOKS = (".codex/hooks.json", ".claude/settings.json", ".codebuddy/settings.json")


def retire(name: str, unchanged: bool, action: str, prune: bool) -> bool:
    if not unchanged and prune:
        raise ValueError(f"[CONFLICT] {name}: retired resource has local changes")
    message = f"[STALE] {name}"
    if action == "check":
        raise ValueError(message + ": review preview --prune")
    print(message + (": prune" if prune else ": retained"))
    return prune


def toml_sections(text: str, keys: set[str], keep: bool) -> str:
    """Select complete Rulesync server tables. Validate the assembled TOML separately."""
    parts = re.split(r"(?m)(?=^[ \t]*\[\[?[^\n]+\][ \t]*(?:#.*)?$)", text)
    result = []
    for part in parts:
        match = re.match(r'^[ \t]*\[\[?mcp_servers\.([a-zA-Z0-9_-]+)(?:\.|\])', part)
        if bool(match and match[1] in keys) == keep:
            result.append(part)
    return "".join(result)


def merge_servers(project: Project, name: str, known: dict[str, str], action: str, prune: bool) -> None:
    try:
        import tomllib
    except ImportError:
        from _vendor import tomli as tomllib

    key = MCP[name]
    original = project.original_bytes(name)
    output = read(safe_path(project.stage, name))
    toml = key == "mcp_servers"

    def parse(raw: bytes | None) -> dict:
        value = tomllib.loads((raw or b"").decode()) if toml else json.loads(raw if raw is not None else b"{}")
        if not isinstance(value, dict) or not isinstance(value.get(key, {}), dict):
            raise ValueError(f"[CONFLICT] {name}")
        return value

    old, new = parse(original), parse(output)
    servers = dict(old.get(key, {}))
    desired = new.get(key, {})
    prefix = name + "#"
    changed = set()
    for owner in sorted(list(known)):
        if not owner.startswith(prefix):
            continue
        server = owner[len(prefix):]
        if server in desired:
            continue
        if server in servers:
            if not retire(owner, digest(encode(servers[server])) == known[owner], action, prune):
                continue
            del servers[server]
            changed.add(server)
        del known[owner]
    for server, value in desired.items():
        owner = prefix + server
        if server in servers:
            if servers[server] == value:
                continue  # An identical pre-existing private server stays private.
            if digest(encode(servers[server])) != known.get(owner):
                raise ValueError(f"[CONFLICT] {name}: server {server}")
        servers[server] = value
        changed.add(server)
        known[owner] = digest(encode(value))

    if original is None:
        return
    if not changed:
        if output is not None:
            project.put(name, original)
        return
    merged = {**old, key: servers}
    if not toml:
        project.put(name, encode(merged))
        return
    # Copy generated sections verbatim, preserving unrelated comments and formatting.
    text = toml_sections(normalized(name, original).decode(), changed, False)
    additions = toml_sections((output or b"").decode(), changed, True)
    if additions:
        text += ("\n" if text else "") + additions
    if not servers:
        merged.pop(key)
    if parse(text.encode()) != merged:
        raise ValueError(f"[CONFLICT] {name}: cannot safely rewrite server tables")
    project.put(name, text.encode())


def hook_rows(settings: dict, name: str):
    if not isinstance(settings, dict) or not isinstance(settings.get("hooks", {}), dict):
        raise ValueError(f"[CONFLICT] {name}: invalid settings")
    for event, groups in settings.get("hooks", {}).items():
        if not isinstance(groups, list):
            raise ValueError(f"[CONFLICT] {name}: invalid event")
        for group in groups:
            if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
                raise ValueError(f"[CONFLICT] {name}: invalid hook group")
            attrs = {k: v for k, v in group.items() if k != "hooks"}
            for hook in group["hooks"]:
                if not isinstance(hook, dict):
                    raise ValueError(f"[CONFLICT] {name}: invalid hook")
                yield event, attrs, hook, group


def merge_hooks(project: Project, name: str, known: dict[str, str], replacements: dict[str, str],
                action: str, prune: bool) -> None:
    original = project.original_bytes(name)
    output = read(safe_path(project.stage, name))
    old = json.loads(original if original is not None else b"{}")
    new = json.loads(output if output is not None else b"{}")
    prefix = name + "#hook:"
    previous = {key for key in known if key.startswith(prefix)}
    desired = {digest(encode([event, attrs, hook])): (event, attrs, hook)
               for event, attrs, hook, _ in hook_rows(new, name)}
    present = set()
    retained = set()
    # The first starter stored hashes for the two built-ins, but not private hooks.
    legacy = name in known and "schema:hooks" not in known
    for event, attrs, hook, group in list(hook_rows(old, name)):
        identity = digest(encode([event, attrs, hook]))
        owner = prefix + identity
        managed = owner in previous and known[owner] == identity
        command = hook.get("command")
        if hook.get("type") == "command" and isinstance(command, str) and (managed or legacy):
            for script in ("read_learnings.py", "post_conversation.py"):
                if digest(command.encode()) != known.get(f"hook:{script}"):
                    continue
                managed = True
                if script in replacements:
                    updated = {**hook, "command": replacements[script]}
                    relocated = digest(encode([event, attrs, updated]))
                    if relocated in desired:
                        hook.update(updated)
                        identity = relocated
                break
        if managed and identity not in desired and identity not in present:
            if retire(f"{name} hook {event} ({identity[:10]})", True, action, prune):
                group["hooks"].remove(hook)
                if not group["hooks"]:
                    old["hooks"][event].remove(group)
                    if not old["hooks"][event]:
                        del old["hooks"][event]
                continue
        if managed:
            retained.add(identity)
        present.add(identity)
    for identity, (event, attrs, hook) in desired.items():
        if identity in present:
            continue
        groups = old.setdefault("hooks", {}).setdefault(event, [])
        group = next((g for g in groups if {k: v for k, v in g.items() if k != "hooks"} == attrs), None)
        if group is None:
            groups.append({**attrs, "hooks": [hook]})
        else:
            group["hooks"].append(hook)
        retained.add(identity)
    for owner in previous:
        del known[owner]
    for identity in retained:
        known[prefix + identity] = identity
    if original is None and output is None:
        known.pop(name, None)
        return
    for key, value in new.items():
        old.setdefault(key, value)
    result = original if original and json.loads(original) == old else encode(old)
    project.put(name, result)
    known[name] = digest(normalized(name, result))
