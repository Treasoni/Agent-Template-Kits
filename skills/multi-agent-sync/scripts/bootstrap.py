#!/usr/bin/env python3
"""Generate only declared host-local hooks using the shared ownership engine."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from sync_agents import load_manifest, build_units
from sync_engine import plan_sync


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default='.')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--apply', action='store_true')
    action.add_argument('--check', action='store_true')
    parser.add_argument('--target', '--agent', dest='targets', action='append')
    parser.add_argument('--prune', action='store_true')
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve()
        manifest = load_manifest(root)
        targets = args.targets or manifest['targets']
        units = build_units(root, manifest, scopes={'hooks'}, targets=targets, bootstrap=True)
        plan = plan_sync(root, units, scopes={'hook-settings'}, targets=set(targets), prune=args.prune)
        if args.apply:
            plan.execute()
        for finding in plan.findings:
            print('[DRIFT] ' + finding)
        for conflict in plan.conflicts:
            print('[CONFLICT] ' + conflict, file=sys.stderr)
        if plan.conflicts:
            return 2
        if plan.pending or (plan.findings and not args.apply):
            return 1
        print('[OK] declared host-local hooks are current')
        return 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f'[ERROR] {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
