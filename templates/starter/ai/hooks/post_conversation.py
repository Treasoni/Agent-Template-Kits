#!/usr/bin/env python3
"""Report changes without staging files or refreshing the Git index."""

import subprocess
from pathlib import Path

if __name__ == "__main__":
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "status", "--short"],
            cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, errors="replace",
        )
    except OSError:
        result = None
    if result is None or result.returncode:
        print("Git status unavailable.")
    else:
        print(result.stdout.rstrip() or "No project changes.")
