#!/usr/bin/env python3
"""Bundle public profile sources for offline installation of multi-agent-sync."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'skills/multi-agent-sync/assets/profiles.generated.json'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = {name: (ROOT / 'profiles' / f'{name}.yaml').read_text(encoding='utf-8') for name in ('codex', 'claude', 'codebuddy')}
    expected = json.dumps({'generated_from': 'profiles/*.yaml', 'profiles': data}, ensure_ascii=False, indent=2) + '\n'
    if OUTPUT.exists() and OUTPUT.read_text(encoding='utf-8') == expected:
        return 0
    if args.apply:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(expected, encoding='utf-8')
        return 0
    print('profile bundle drift: run python3 scripts/sync-agent-profile-bundle.py --apply')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
