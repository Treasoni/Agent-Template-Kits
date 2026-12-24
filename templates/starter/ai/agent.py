#!/usr/bin/env python3
"""Preview, generate or verify this project's agent configuration."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
AI = Path(__file__).resolve().parent
sys.path.insert(0, str(AI / "scripts"))
from project_files import Project
from project_sync import DIRECTORIES, load_sources, prepare
from rulesync_tool import resolve


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preview", "sync", "check"])
    parser.add_argument("--offline", action="store_true", help="Require local Rulesync")
    args = parser.parse_args()
    apply = args.action == "sync"
    scripts = {
        "routing": AI / "scripts/sync-workflow-routing.sh",
        "registry": AI / "scripts/sync_skill_registry.py",
        "manifest": AI / "platform/manifest-registry.py",
    }
    with tempfile.TemporaryDirectory(prefix="agent-sync-") as scratch:
        project = Project(AI.parent, Path(scratch).resolve())
        load_sources(project)
        tool = resolve(download=apply and not args.offline)
        prepare(project, tool, args.action, scripts)
        changes = project.finish(apply, DIRECTORIES)
        if changes and args.action == "check":
            print("Generated files out of date. Run python3 .ai/agent.py preview.", file=sys.stderr)
            return 1
    print(f"[OK] {args.action} ({len(changes)} changes)")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        raise SystemExit(1)
