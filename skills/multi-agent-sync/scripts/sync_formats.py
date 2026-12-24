#!/usr/bin/env python3
"""Format-aware managed units. Unknown configuration values survive rendering."""
from __future__ import annotations

import json
import re
from typing import Any

try:
    import tomllib
except ImportError:  # Python 3.10
    from _vendor import tomli as tomllib
from _vendor import tomli_w


def strict_json(raw: bytes | str) -> Any:
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate JSON object key')
            result[key] = value
        return result
    def invalid_constant(value):
        raise ValueError('non-finite JSON number')
    return json.loads(raw, object_pairs_hook=object_pairs, parse_constant=invalid_constant)


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def hook_scripts(value: Any) -> set[str]:
    if isinstance(value, dict):
        command = value.get('command', '')
        scripts = {next(g for g in m.groups() if g is not None) for m in
                   re.finditer(r'''(?:"([^"]+\.py)"|'([^']+\.py)'|(\S+\.py))(?:\s|$)''', command)} if isinstance(command, str) else set()
        for child in value.values():
            scripts |= hook_scripts(child)
        return scripts
    if isinstance(value, list):
        return set().union(*(hook_scripts(child) for child in value))
    return set()


class Document:
    def __init__(self, raw: bytes | None, kind: str):
        self.raw, self.kind, self.dirty = raw, kind, False
        if kind == 'file':
            self.value: Any = raw
        elif kind == 'block':
            self.value = (raw or b'').decode('utf-8')
            self.validate_blocks()
        elif kind in {'mcp-json', 'hook-json'}:
            self.value = strict_json(raw) if raw is not None else {}
            if not isinstance(self.value, dict):
                raise ValueError('configuration must be an object')
            section = 'mcpServers' if kind == 'mcp-json' else 'hooks'
            if not isinstance(self.value.get(section, {}), dict):
                raise ValueError(f'{section} must be an object')
        elif kind == 'mcp-toml':
            self.value = tomllib.loads((raw or b'').decode('utf-8'))
            if not isinstance(self.value.get('mcp_servers', {}), dict):
                raise ValueError('mcp_servers must be a table')
        else:
            raise ValueError(f'unsupported managed format: {kind}')

    def validate_blocks(self) -> None:
        opened = None
        seen = set()
        for identifier, side in re.findall(r'<!-- agent-sync:([a-z0-9:._-]+):(begin|end) -->', self.value):
            if side == 'begin':
                if opened is not None or identifier in seen:
                    raise ValueError('nested or duplicate shared instruction blocks')
                opened = identifier
                seen.add(identifier)
            elif opened != identifier:
                raise ValueError('mismatched shared instruction block markers')
            else:
                opened = None
        if opened is not None:
            raise ValueError('unclosed shared instruction block')

    def block_bounds(self, selector: str) -> tuple[int, int] | None:
        begin, end = f'<!-- agent-sync:{selector}:begin -->', f'<!-- agent-sync:{selector}:end -->'
        a, b = self.value.count(begin), self.value.count(end)
        if a == b == 0:
            return None
        if a != 1 or b != 1 or self.value.index(end) < self.value.index(begin):
            raise ValueError(f'invalid shared block markers: {selector}')
        return self.value.index(begin), self.value.index(end) + len(end)

    def hook_match(self, selector: str) -> tuple[list[Any], int | None]:
        event, script = json.loads(selector)
        entries = self.value.get('hooks', {}).get(event, [])
        if not isinstance(entries, list):
            raise ValueError(f'hooks.{event} must be a list')
        matches = [i for i, entry in enumerate(entries) if script in hook_scripts(entry)]
        if len(matches) > 1:
            raise ValueError(f'duplicate hook identity for {event}: {script}')
        return entries, matches[0] if matches else None

    def get(self, selector: str) -> bytes | None:
        if self.kind == 'file':
            return self.value
        if self.kind == 'block':
            bounds = self.block_bounds(selector)
            # Git and editors may convert line endings without changing the owned text.
            return self.value[slice(*bounds)].replace('\r\n', '\n').encode() if bounds else None
        if self.kind == 'hook-json':
            entries, index = self.hook_match(selector)
            return canonical(entries[index]) if index is not None else None
        section = 'mcpServers' if self.kind == 'mcp-json' else 'mcp_servers'
        servers = self.value.get(section, {})
        return canonical(servers[selector]) if selector in servers else None

    def set(self, selector: str, content: bytes | None) -> None:
        self.dirty = True
        if self.kind == 'file':
            self.value = content
        elif self.kind == 'block':
            bounds = self.block_bounds(selector)
            newline = '\r\n' if '\r\n' in self.value else '\n'
            text = content.decode().replace('\n', newline) if content is not None else ''
            if bounds:
                self.value = self.value[:bounds[0]] + text + self.value[bounds[1]:]
            else:
                if self.value:
                    self.value += newline if self.value.endswith('\n') else newline * 2
                self.value += text + newline
        elif self.kind == 'hook-json':
            entries, index = self.hook_match(selector)
            event, _ = json.loads(selector)
            entries = list(entries)
            if index is not None:
                if content is None:
                    entries.pop(index)
                else:
                    entries[index] = json.loads(content)
            elif content is not None:
                entries.append(json.loads(content))
            self.value.setdefault('hooks', {})[event] = entries
        else:
            section = 'mcpServers' if self.kind == 'mcp-json' else 'mcp_servers'
            servers = self.value.setdefault(section, {})
            if content is None:
                servers.pop(selector, None)
            else:
                servers[selector] = json.loads(content)

    def render(self) -> bytes | None:
        if not self.dirty:
            return self.raw
        if self.kind == 'file':
            return self.value
        if self.kind == 'block':
            self.validate_blocks()
            return self.value.encode()
        if self.kind == 'mcp-toml':
            result = tomli_w.dumps(self.value).encode()
            tomllib.loads(result.decode())
            return result
        return (json.dumps(self.value, ensure_ascii=False, indent=2) + '\n').encode()
