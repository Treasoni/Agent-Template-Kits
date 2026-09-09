#!/usr/bin/env python3
"""Generate declared shared assets into target agents without overwriting local edits."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from sync_engine import Unit, plan_sync, safe_path, recover
from sync_formats import canonical, strict_json
from sync_profiles import load_profiles, render_template, mcp_value, hook_value

SCOPES = ('skills', 'rules', 'hooks', 'scripts', 'workflows', 'mcp')
MANIFEST = 'agent-sync.json'
IGNORED = {'__pycache__', '.DS_Store'}


def load_manifest(root: Path) -> dict[str, Any]:
    path = safe_path(root, MANIFEST)
    if not path.is_file():
        raise ValueError('missing agent-sync.json; run --migrate for a read-only legacy inventory')
    manifest = strict_json(path.read_bytes())
    if not isinstance(manifest, dict) or manifest.get('version') != 2:
        raise ValueError('agent-sync.json requires version 2')
    if set(manifest) != {'version', 'targets', 'assets'}:
        raise ValueError('agent-sync.json requires only version, targets, assets')
    if not isinstance(manifest['targets'], list) or not manifest['targets'] or not all(isinstance(n, str) for n in manifest['targets']):
        raise ValueError('targets must be a nonempty list of profile names')
    if len(set(manifest['targets'])) != len(manifest['targets']):
        raise ValueError('duplicate manifest targets')
    if not isinstance(manifest['assets'], list):
        raise ValueError('assets must be a list')
    ids: set[str] = set()
    for asset in manifest['assets']:
        if not isinstance(asset, dict) or not isinstance(asset.get('id'), str) or not re.fullmatch(r'[a-z0-9][a-z0-9:._-]*', asset['id']):
            raise ValueError('asset requires a stable lowercase id')
        if asset['id'] in ids:
            raise ValueError(f'duplicate asset id: {asset["id"]}')
        ids.add(asset['id'])
        if set(asset) - {'id', 'scope', 'source', 'destination', 'mode', 'targets', 'event'}:
            raise ValueError(f'{asset["id"]}: unknown asset fields')
        if asset.get('scope') not in SCOPES or asset.get('mode') not in {'copy', 'template', 'block', 'mcp'}:
            raise ValueError(f'{asset["id"]}: invalid scope or mode')
        source = safe_path(root, asset.get('source'))
        if not source.relative_to(root).parts[0] in {'skills', 'templates'}:
            raise ValueError(f'{asset["id"]}: source must live under skills/ or templates/')
        if source.exists() and not (source.is_file() or source.is_dir()):
            raise ValueError('shared source must be a regular file or directory')
        if not source.exists():
            raise ValueError(f'missing shared source: {asset["source"]}; remove the asset declaration to retire it')
        if asset.get('mode') == 'block' and asset['scope'] != 'rules':
            raise ValueError('block mode is only supported for rules/entry instructions')
        if (asset.get('mode') == 'mcp') != (asset['scope'] == 'mcp'):
            raise ValueError('MCP scope requires mcp mode')
        if asset['scope'] == 'skills':
            if asset['mode'] != 'copy' or not source.is_dir() or not (source / 'SKILL.md').is_file():
                raise ValueError('skills require a package directory with SKILL.md and copy mode')
            if asset['id'] != f'skill:{source.name}' or asset.get('destination') != source.name:
                raise ValueError('skill declarations require id skill:<name> and destination <name>')
        names = asset.get('targets', manifest['targets'])
        if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names) or not set(names) <= set(manifest['targets']):
            raise ValueError(f'{asset["id"]}: invalid asset targets')
        if asset['scope'] == 'hooks' and (not source.is_file() or source.suffix != '.py' or asset.get('event') not in {'SessionStart', 'Stop'}):
            raise ValueError('hooks require a Python source file and supported event')
        if asset['mode'] not in {'block', 'mcp'}:
            safe_path(root, asset.get('destination'))
        elif not source.is_file():
            raise ValueError('block and MCP sources must be files')
    return manifest


def tree_files(root: Path, source: Path) -> list[tuple[Path, Path]]:
    if source.is_file():
        return [(Path('.'), source)]
    files: list[tuple[Path, Path]] = []
    for path in sorted(source.rglob('*')):
        relative = path.relative_to(source)
        if IGNORED.intersection(relative.parts) or path.suffix == '.pyc':
            continue
        safe_path(root, path.relative_to(root).as_posix())
        if path.is_file():
            files.append((relative, path))
    return files


def file_units(root: Path, source: Path, destination: str, *, owner: str,
               scope: str, profile: dict[str, Any], mode: str = 'copy') -> list[Unit]:
    units = []
    for relative, path in tree_files(root, source):
        if scope == 'skills' and not profile['include_openai_yaml'] and relative.parts and relative.parts[0] == 'agents':
            continue
        content = path.read_bytes()
        if mode == 'template':
            content = render_template(content.decode('utf-8'), profile).encode()
        output = (Path(destination) / relative).as_posix()
        units.append(Unit(output, content, owner, scope, {profile['name']}, executable=bool(path.stat().st_mode & 0o111)))
    return units


def build_units(root: Path, manifest: dict[str, Any], *, scopes: set[str], targets: list[str],
                bootstrap: bool = False) -> list[Unit]:
    # Validate every configured profile even for a scoped run.
    profiles = load_profiles(root, manifest['targets'])
    unknown = set(targets) - set(profiles)
    if unknown:
        raise ValueError('unknown target: ' + ', '.join(sorted(unknown)))
    units: list[Unit] = []
    for asset in manifest['assets']:
        scope = asset['scope']
        if scope not in scopes:
            continue
        source = safe_path(root, asset['source'])
        for name in sorted(set(asset.get('targets', manifest['targets'])) & set(targets)):
            profile = profiles[name]
            if bootstrap:
                if scope != 'hooks':
                    continue
                script = (Path(profile['hooks_dir']) / asset['destination']).as_posix()
                if not safe_path(root, script).is_file():
                    raise ValueError(f'missing generated hook: {script}; sync --scope hooks first')
                selector, content = hook_value(profile, asset['event'], script, sys.executable)
                units.append(Unit(profile['hook_config'], content, asset['id'], 'hook-settings', {name}, 'hook-json', selector))
            elif scope == 'mcp':
                data = strict_json(source.read_bytes())
                if not isinstance(data, dict) or set(data) != {'mcpServers'} or not isinstance(data['mcpServers'], dict):
                    raise ValueError('MCP source must contain exactly mcpServers object')
                for server_name, server in sorted(data['mcpServers'].items()):
                    if not server_name or not isinstance(server_name, str):
                        raise ValueError('MCP server name must be nonempty')
                    path, kind, value = mcp_value(profile, server)
                    units.append(Unit(path, canonical(value), asset['id'], scope, {name}, kind, server_name))
            elif asset['mode'] == 'block':
                content = render_template(source.read_text(encoding='utf-8'), profile).rstrip('\n')
                block = f'<!-- agent-sync:{asset["id"]}:begin -->\n{content}\n<!-- agent-sync:{asset["id"]}:end -->'
                units.append(Unit(profile['entry_file'], block.encode(), asset['id'], scope, {name}, 'block', asset['id']))
            else:
                if scope == 'hooks':
                    # Validate adapter support before generating any script.
                    hook_value(profile, asset['event'], asset['destination'], sys.executable)
                field = 'agent_dir' if scope == 'workflows' else scope + '_dir'
                base = str(Path(profile[field]) / 'workflows') if scope == 'workflows' else profile[field]
                destination = (Path(base) / asset['destination']).as_posix()
                units.extend(file_units(root, source, destination, owner=asset['id'], scope=scope, profile=profile, mode=asset['mode']))
    return units


def migration_report(root: Path, source_id: str | None = None, scopes: list[str] | None = None) -> dict[str, Any]:
    """Legacy layouts are evidence for human reconciliation, never writable inputs."""
    profiles = []
    for path in sorted((root / '.agent-sync/agents').glob('*.yaml')):
        safe_path(root, path.relative_to(root).as_posix())
        data: dict[str, Any] = {'profile_file': path.relative_to(root).as_posix(), 'paths': {}}
        for line in path.read_text(encoding='utf-8').splitlines():
            if not line.strip() or line.lstrip().startswith('#') or ':' not in line:
                continue
            key, value = line.strip().split(':', 1)
            value = value.strip().strip('\"\'')
            if line.startswith('  ') and value:
                if key not in {'skills', 'rules', 'hooks', 'scripts', 'workflows', 'instructions', 'hook_config', 'mcp'}:
                    raise ValueError('unknown legacy profile path field; inspect it locally')
                safe_path(root, value)
                data['paths'][key] = value
            elif value:
                if key not in {'id', 'name', 'canonical', 'canonical_scopes', 'mcp_format'}:
                    raise ValueError('unknown legacy profile field; inspect it locally')
                data[key] = value
        profiles.append(data)
    if source_id and source_id not in {p.get('id') for p in profiles}:
        raise ValueError('unknown legacy source profile')
    candidates: dict[str, list[dict[str, Any]]] = {}
    for profile in profiles:
        for scope in scopes or list(SCOPES):
            base = profile['paths'].get(scope)
            if not base:
                continue
            directory = safe_path(root, base)
            if not directory.is_dir():
                continue
            for relative, path in tree_files(root, directory):
                key = f'{scope}/{relative.as_posix()}'
                candidates.setdefault(key, []).append({'profile': profile.get('id'), 'path': path.relative_to(root).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    for item in candidates.values():
        differs = len({p['sha256'] for p in item}) > 1
        for p in item:
            p['conflict'] = differs
    entrypoints = []
    for profile in profiles:
        relative = profile['paths'].get('instructions')
        if relative and safe_path(root, relative).is_file():
            entrypoints.append({'profile': profile.get('id'), 'path': relative,
                                'sha256': hashlib.sha256(safe_path(root, relative).read_bytes()).hexdigest()})
    old_mcp_path = safe_path(root, '.agent-sync/mcp-servers.json')
    old_mcp = {'path': '.agent-sync/mcp-servers.json', 'sha256': hashlib.sha256(old_mcp_path.read_bytes()).hexdigest()} if old_mcp_path.is_file() else None
    return {'mode': 'read-only-migration', 'entrypoints': entrypoints, 'mcp_manifest': old_mcp, 'requested_source': source_id, 'profiles': profiles,
            'candidates': candidates, 'next_step': 'Move reviewed common assets to skills/ or templates/, declare agent-sync.json, then --check. Divergent and extra target files stay untouched.'}


def synchronize(root: Path, scopes: list[str], apply: bool, source_id: str | None = None,
                *, targets: list[str] | None = None, prune: bool = False):
    if source_id:
        raise ValueError('--from is migration-only; use --migrate --from to inspect candidates')
    root = root.resolve()
    manifest = load_manifest(root)
    selected = targets or manifest['targets']
    if set(selected) - set(manifest['targets']):
        raise ValueError('unknown target selection')
    all_units = build_units(root, manifest, scopes=set(scopes), targets=manifest['targets'])
    producers = {}
    for unit in all_units:
        value = (unit.content, unit.owner, unit.scope)
        if unit.key in producers and producers[unit.key] != value:
            raise ValueError(f'incompatible producers for {unit.path} ({unit.selector})')
        producers[unit.key] = value
    units = [unit for unit in all_units if unit.targets & set(selected)]
    plan = plan_sync(root, units, scopes=set(scopes), targets=set(selected), prune=prune)
    if apply:
        plan.execute()
    return plan


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--apply', action='store_true')
    action.add_argument('--check', action='store_true')
    action.add_argument('--migrate', action='store_true', help='read-only legacy inventory')
    action.add_argument('--recover', action='store_true', help='restore an interrupted transaction')
    parser.add_argument('--scope', choices=SCOPES, action='append')
    parser.add_argument('--target', action='append')
    parser.add_argument('--prune', action='store_true')
    parser.add_argument('--from', dest='source_id', help='legacy migration candidate only')
    args = parser.parse_args(argv)
    if args.source_id and not args.migrate:
        parser.error('--from is migration-only: use --migrate --from <agent> --scope <scope>')
    if args.source_id and not args.scope:
        parser.error('--from requires at least one --scope')
    try:
        root = Path(args.root).resolve()
        if args.migrate:
            print(json.dumps(migration_report(root, args.source_id, args.scope), ensure_ascii=False, indent=2))
            return 0
        if args.recover:
            recover(root)
            print('[OK] transaction recovered')
            return 0
        plan = synchronize(root, args.scope or list(SCOPES), args.apply, targets=args.target, prune=args.prune)
        for finding in plan.findings:
            print('[DRIFT] ' + finding)
        for conflict in plan.conflicts:
            print('[CONFLICT] ' + conflict, file=sys.stderr)
        if plan.conflicts:
            return 2
        if plan.pending or (plan.findings and not args.apply):
            return 1
        print('[OK] shared assets are synchronized')
        return 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f'[ERROR] {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
