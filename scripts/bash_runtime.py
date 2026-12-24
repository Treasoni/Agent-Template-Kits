"""Locate the shell used by legacy components and repository validation."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def find_bash() -> str | None:
    """Use an explicit path so Windows CreateProcess cannot select the WSL stub."""
    found = shutil.which("bash")
    if sys.platform != "win32":
        return found
    if found and Path(found).parent.name.casefold() not in {"system32", "sysnative", "syswow64"}:
        return str(Path(found).absolute())
    roots = []
    git = shutil.which("git.exe")
    if git:
        roots.append(Path(git).parent.parent)
    locations = {
        "ProgramFiles": "Git",
        "ProgramW6432": "Git",
        "ProgramFiles(x86)": "Git",
        "LOCALAPPDATA": "Programs/Git",
    }
    for variable, folder in locations.items():
        if base := os.environ.get(variable):
            roots.append(Path(base) / folder)
    return next((str(root / "bin/bash.exe") for root in roots if (root / "bin/bash.exe").is_file()), None)
