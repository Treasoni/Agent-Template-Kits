#!/usr/bin/env python3
"""Load target layouts from public profiles, never infer a canonical agent."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from sync_engine import safe_path

FIELDS = ('agent_dir', 'skills_dir', 'rules_dir', 'scripts_dir', 'hooks_dir', 'entry_file', 'hook_config', 'skill_registry', 'prompt_cache_rule')
SUPPORTED = {'codex', 'claude', 'codebuddy'}


def flat_profile(path: Path) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if line.startswith((' ', '\t')) or ':' not in line:
            raise ValueError(f'{path}: expected scalar YAML profile')
        key, value = line.split(':', 1)
        if key in values:
            raise ValueError(f'{path}: duplicate profile key {key}')
        value = value.strip().strip('\"\'')
        values[key] = {'true': True, 'false': False}.get(value, value)
    if values.get('name') != path.stem:
        raise ValueError(f'{path}: profile name must match filename')
    return values


def validate_profile(root: Path, profile: dict[str, Any]) -> dict[str, Any]:
    for field in FIELDS:
        safe_path(root, profile.get(field))
    if not isinstance(profile.get('include_openai_yaml'), bool):
        raise ValueError('profile requires include_openai_yaml boolean')
    return profile


def load_profiles(root: Path, names: list[str]) -> dict[str, dict[str, Any]]:
    profiles: dict[str, dict[str, Any]] = {}
    for name in names:
        if not isinstance(name, str) or not name or '/' in name or '\\' in name or name in {'.', '..'}:
            raise ValueError('invalid target profile name')
        path = safe_path(root, f'profiles/{name}.yaml')
        if not path.is_file():
            raise ValueError(f'missing public profile: profiles/{name}.yaml; install or migrate profiles first')
        profiles[name] = validate_profile(root, flat_profile(path))
    return profiles


def render_template(text: str, profile: dict[str, Any]) -> str:
    import re
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in FIELDS and key != 'name':
            raise ValueError(f'unsupported template placeholder: {key}')
        return str(profile[key])
    return re.sub(r'\{\{([A-Za-z_][A-Za-z_0-9]*)\}\}', replace, text)


def mcp_value(profile: dict[str, Any], server: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
    name = profile['name']
    if name not in SUPPORTED:
        raise ValueError(f'{name}: MCP adapter is not supported')
    if not isinstance(server, dict):
        raise ValueError('MCP server must be an object')
    transport = server.get('type', 'stdio')
    if transport == 'stdio':
        if not isinstance(server.get('command'), str) or not server['command']:
            raise ValueError('stdio MCP server requires command')
        if not isinstance(server.get('args', []), list) or not all(isinstance(x, str) for x in server.get('args', [])):
            raise ValueError('MCP args must be strings')
        env = server.get('env', {})
        if not isinstance(env, dict) or not all(isinstance(v, str) for v in env.values()):
            raise ValueError('MCP env must be a string mapping')
        allowed = {'type', 'command', 'args', 'env'}
    elif transport in {'http', 'streamable-http'}:
        if not isinstance(server.get('url'), str) or not server['url']:
            raise ValueError('HTTP MCP server requires url')
        headers = server.get('headers', {})
        if not isinstance(headers, dict) or not all(isinstance(v, str) for v in headers.values()):
            raise ValueError('MCP headers must be a string mapping')
        allowed = {'type', 'url', 'headers'}
    else:
        raise ValueError('unsupported MCP transport')
    if set(server) - allowed:
        raise ValueError('unsupported MCP fields: ' + ', '.join(sorted(set(server) - allowed)))
    if name != 'codex':
        output = dict(server)
        if transport == 'streamable-http':
            output['type'] = 'http'
        return '.mcp.json', 'mcp-json', output
    output = {k: v for k, v in server.items() if k != 'type'}
    for key in ('command', 'url'):
        if '${' in str(output.get(key, '')):
            raise ValueError(f'Codex does not support environment expansion in MCP {key}')
    if any('${' in arg for arg in output.get('args', [])):
        raise ValueError('Codex does not support environment expansion in MCP args')
    forwarded = []
    environment = dict(output.pop('env', {}))
    for key, value in list(environment.items()):
        if '${' not in value:
            continue
        if value != '${' + key + '}' or not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', key):
            raise ValueError('Codex stdio environment references must forward the same variable name')
        forwarded.append(key)
        environment.pop(key)
    if environment:
        output['env'] = environment
    if forwarded:
        output['env_vars'] = sorted(forwarded)
    static_headers, env_headers = {}, {}
    for header, value in output.pop('headers', {}).items():
        reference = re.fullmatch(r'\$\{([A-Za-z_][A-Za-z_0-9]*)\}', value)
        bearer = re.fullmatch(r'Bearer \$\{([A-Za-z_][A-Za-z_0-9]*)\}', value)
        if reference:
            env_headers[header] = reference.group(1)
        elif header.lower() == 'authorization' and bearer:
            output['bearer_token_env_var'] = bearer.group(1)
        elif '${' in value:
            raise ValueError('unsupported Codex MCP header environment expression')
        else:
            static_headers[header] = value
    if static_headers:
        output['http_headers'] = static_headers
    if env_headers:
        output['env_http_headers'] = env_headers
    return profile['agent_dir'] + '/config.toml', 'mcp-toml', output


def hook_value(profile: dict[str, Any], event: str, script: str, python: str) -> tuple[str, bytes]:
    if profile['name'] not in SUPPORTED or event not in {'SessionStart', 'Stop'}:
        raise ValueError(f'{profile["name"]}: unsupported hook event {event}')
    if any(c in python or c in script for c in ('"', '\n', '\r', '`', '$')):
        raise ValueError('hook executable or script cannot be safely quoted')
    from sync_formats import canonical
    entry = {'matcher': '', 'hooks': [{'type': 'command', 'command': f'"{python}" "{script}"'}]}
    return json.dumps([event, script], separators=(',', ':')), canonical(entry)
