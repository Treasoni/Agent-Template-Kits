"""Validate the project contract without executing it until an explicit verify."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
import re
import subprocess
import sys
from pathlib import Path

from project_files import LOCAL_DIR, atomic, read, safe_path

FAILURE = LOCAL_DIR + "/verification-failure"
IGNORED_DIRS = {".git", ".venv", "venv", "node_modules", "build", "dist", "target", "__pycache__",
                ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", "coverage", ".gradle"}
SKIP = (".agent-template-kits/", "workspace/workflow-runs/", "docs/ai/", ".learnings/",
        ".agents/", ".codebuddy/", ".claude/", ".codex/")


def record_failure(root: Path) -> None:
    # A failed standalone check also invalidates evidence from earlier named runs.
    atomic(safe_path(root, FAILURE), uuid.uuid4().hex.encode(), 0o600)


def inputs(root: Path) -> set[str]:
    if any((folder / ".git").exists() for folder in (root, *root.parents)):
        if not shutil.which("git"):
            raise ValueError("Git required to identify verification inputs in a Git project")
        listing = subprocess.run(["git", "--no-optional-locks", "ls-files", "-z", "--cached", "--others",
                                  "--exclude-standard", "--", "."], cwd=root, capture_output=True, check=True)
        return {os.fsdecode(path) for path in listing.stdout.split(b"\0") if path}
    names = set()
    for directory, folders, files in os.walk(root):
        parent = Path(directory).relative_to(root)
        folders[:] = [n for n in folders if n not in IGNORED_DIRS
                      and not ((parent / n).as_posix() + "/").startswith(SKIP)]
        names.update((parent / name).as_posix() for name in files if not name.endswith((".pyc", ".pyo")))
    return names


def fingerprint(root: Path) -> str:
    """Fingerprint the working files, not just the last commit or Git status."""
    result = hashlib.sha256(read(safe_path(root, FAILURE)) or b"")
    for name in sorted(inputs(root) | {".ai/verification.json"}):
        if name.startswith(SKIP) or name == ".mcp.json":
            continue
        path = root / name
        result.update(os.fsencode(name) + b"\0")
        if path.is_symlink():
            result.update(b"link" + os.fsencode(os.readlink(path)))
        elif path.is_file():
            content = hashlib.sha256()
            with path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    content.update(chunk)
            result.update(b"file" + content.digest())
        else:
            result.update(b"absent")
    return result.hexdigest()



def commands(root: Path) -> dict[str, list[str]]:
    path = root / ".ai/verification.json"
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or set(data) != {"checks"} or not isinstance(data["checks"], list):
        raise ValueError("verification.json: expected a checks array")
    result = {}
    platform = "windows" if sys.platform == "win32" else sys.platform
    for check in data["checks"]:
        if not isinstance(check, dict) or set(check) != {"name", "command"}:
            raise ValueError("verification.json: expected name and command")
        name = check["name"]
        if not isinstance(name, str) or not re.fullmatch(r"[\w.-]+", name) or name in result:
            raise ValueError("verification.json: invalid or duplicate check name")
        cmd = check["command"]
        options = cmd if isinstance(cmd, dict) else {"default": cmd}
        if set(options) - {"windows", "linux", "darwin", "default"}:
            raise ValueError(f"{name}: unknown platform")
        for args in options.values():
            if (not isinstance(args, list) or not args or
                    not all(isinstance(arg, str) and "\0" not in arg for arg in args) or not args[0].strip()):
                raise ValueError(f"{name}: command must be a nonempty argument array")
        selected = options.get(platform, options.get("default"))
        if not selected:
            raise ValueError(f"{name}: no command configured for {platform}")
        if selected[0] in ("python", "python3"):
            selected[0] = sys.executable
        result[name] = selected
    return result


def verify(root: Path) -> list[str]:
    checks = commands(root)
    if not checks:
        raise ValueError("No checks configured in .ai/verification.json. 业务验证尚未配置，未验收。")
    for name, argv in checks.items():
        print(f"[RUN] {name}", flush=True)
        try:
            result = subprocess.run(argv, cwd=root, shell=False)
        except OSError as exc:
            raise ValueError(f"[FAIL] {name}: cannot launch program ({exc.strerror})") from None
        if result.returncode:
            raise ValueError(f"[FAIL] {name}: exit {result.returncode}")
        print(f"[PASS] {name}")
    return list(checks)
