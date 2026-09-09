#!/usr/bin/env python3
"""Install self-contained runtime tools and seed editable public configuration."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from sync_engine import safe_path, read_bytes, transact
from sync_profiles import flat_profile

PACKAGE_ROOT = SCRIPT_DIR.parent


def runtime_files() -> list[tuple[Path, str]]:
    files = []
    for path in sorted(SCRIPT_DIR.rglob('*')):
        relative = path.relative_to(SCRIPT_DIR)
        if '__pycache__' in relative.parts or path.suffix == '.pyc' or path.name == 'install.py':
            continue
        if path.is_symlink():
            raise ValueError(f'package symlink is not supported: {relative}')
        if path.is_file():
            files.append((path, '.agent-sync/' + relative.as_posix()))
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target_project')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--apply', action='store_true')
    action.add_argument('--dry-run', action='store_true')
    parser.add_argument('--force', action='store_true', help='replace runtime tools with recoverable backup; never replace public configuration')
    parser.add_argument('--target', action='append', choices=['codex', 'claude', 'codebuddy'], dest='targets')
    args = parser.parse_args()
    try:
        root = Path(args.target_project).resolve()
        if not root.is_dir():
            raise ValueError('target project must exist')
        targets = args.targets or ['codex', 'claude']
        bundle = json.loads((PACKAGE_ROOT / 'assets/profiles.generated.json').read_bytes())['profiles']
        candidates = [(relative, source.read_bytes(), False) for source, relative in runtime_files()]
        candidates += [(f'profiles/{name}.yaml', bundle[name].encode(), True) for name in targets]
        manifest = (json.dumps({'version': 2, 'targets': targets, 'assets': []}, indent=2) + '\n').encode()
        candidates.append(('agent-sync.json', manifest, True))
        ignore_path = safe_path(root, '.gitignore')
        original_ignore = read_bytes(ignore_path)
        ignore_text = (original_ignore or b'').decode('utf-8')
        ignored = ['.agent-sync/', '.agent-runtime/']
        for name in targets:
            public_path = safe_path(root, f'profiles/{name}.yaml')
            profile = flat_profile(public_path) if public_path.exists() else {
                k.strip(): v.strip() for k, v in (line.split(':', 1) for line in bundle[name].splitlines() if ':' in line)
            }
            for field in ('hook_config', 'skills_dir'):
                value = profile[field]
                safe_path(root, value)
                ignored.append(value + ('/' if field == 'skills_dir' else ''))
        missing = [value for value in ignored if value not in ignore_text.splitlines()]
        if missing:
            ignore_text += ('\n' if ignore_text.endswith('\n') else '\n\n') if ignore_text else ''
            ignore_text += '# multi-agent-sync: generated tools and host-local outputs\n' + '\n'.join(missing) + '\n'
            candidates.append(('.gitignore', ignore_text.encode(), False))
        before, after, modes = {}, {}, {}
        conflicts = []
        for relative, expected, preserve in candidates:
            path = safe_path(root, relative)
            actual = read_bytes(path)
            if actual == expected or (actual is not None and preserve):
                continue
            if actual is not None and not args.force and relative != '.gitignore':
                conflicts.append(relative)
                continue
            before[relative], after[relative], modes[relative] = actual, expected, 0o644
            print(f'[{"REPLACE" if actual is not None else "CREATE"}] {relative}')
        if conflicts:
            raise ValueError('runtime conflict; --force backs up tools before replacement: ' + ', '.join(conflicts))
        if args.apply and after:
            transact(root, before, after, modes)
        print('[OK] ' + ('installed runtime; declare reviewed assets in agent-sync.json' if args.apply else 'dry run complete'))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'[ERROR] {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
