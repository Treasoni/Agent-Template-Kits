"""Validate the project contract without executing it until an explicit verify."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path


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
