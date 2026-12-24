"""Resolve a locked Rulesync CLI. Ordinary sync never fetches new trust data."""
from __future__ import annotations

import hashlib
import json
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.request import urlopen

RELEASES = "https://github.com/dyoshikawa/rulesync/releases"
ASSETS = {
    "rulesync-darwin-arm64", "rulesync-darwin-x64", "rulesync-linux-arm64",
    "rulesync-linux-x64", "rulesync-windows-x64.exe",
}
LOCK = ".ai/rulesync.lock.json"
STATE = ".agent-template-kits/install-state.json"


def version_key(version: str) -> tuple[int, ...]:
    if not isinstance(version, str) or not re.fullmatch(r"(?:0|[1-9]\d{0,8})(?:\.(?:0|[1-9]\d{0,8})){2}", version, re.ASCII):
        raise ValueError("Expected a stable Rulesync version X.Y.Z")
    return tuple(map(int, version.split(".")))


def validate_pin(pin: dict) -> None:
    if not isinstance(pin, dict) or set(pin) != {"version", "digests"}:
        raise ValueError("Invalid Rulesync pin")
    version_key(pin["version"])
    sums = pin["digests"]
    if (not isinstance(sums, dict) or set(sums) != ASSETS
            or not all(isinstance(s, str) and re.fullmatch("[0-9a-f]{64}", s) for s in sums.values())):
        raise ValueError("Expected a SHA-256 for each supported Rulesync binary")


def parse_lock(data: bytes) -> dict:
    lock = json.loads(data)
    if (not isinstance(lock, dict) or set(lock) != {"current", "history"}
            or not isinstance(lock["history"], list)):
        raise ValueError("Invalid Rulesync lock")
    for pin in [lock["current"], *lock["history"]]:
        validate_pin(pin)
    return lock


LOCK_PATH = Path(__file__).resolve().parents[1] / "rulesync.lock.json"
try:
    if LOCK_PATH.is_symlink():
        raise ValueError("refusing symlink")
    LOCK_DATA = parse_lock(LOCK_PATH.read_bytes())
except (ValueError, OSError) as error:
    raise SystemExit(f"[ERROR] rulesync.lock.json: {error}") from None
CURRENT = LOCK_DATA["current"]
VERSION = CURRENT["version"]
DIGESTS = CURRENT["digests"]


def asset_name() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64"}.get(machine, machine)
    return f"rulesync-{system}-{arch}" + (".exe" if system == "windows" else "")


def verify(path: Path, expected: str) -> None:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"Rulesync SHA-256 mismatch: {path.name}")


def matches(program: str, version: str) -> bool:
    try:
        result = subprocess.run([program, "--version"], capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and result.stdout.strip().removeprefix(b"v") == version.encode()


def resolve(download: bool, pin: dict = CURRENT, *, standalone: bool = False) -> str:
    version = pin["version"]
    program = None if standalone else shutil.which("rulesync")
    if program and matches(program, version):
        return str(Path(program).absolute())

    name = asset_name()
    cache = Path.home() / ".cache" / "agent-template-kits" / version
    binary = cache / name
    if name not in pin["digests"]:
        raise ValueError(f"No pinned download for {name}. Provide a compatible Rulesync {version} on PATH.")
    if cache.is_symlink() or binary.is_symlink():
        raise ValueError(f"Unexpected cache symlink: {binary}")
    if binary.is_file():
        verify(binary, pin["digests"][name])
        return str(binary)
    if not download:
        raise FileNotFoundError(f"Rulesync {version} missing. Run init --apply or agent.py sync first.")
    cache.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {name} (Rulesync {version})")
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        temporary = Path(folder) / name
        url = f"{RELEASES}/download/v{version}/{name}"
        with urlopen(url, timeout=60) as response, temporary.open("xb") as out:
            shutil.copyfileobj(response, out)
        verify(temporary, pin["digests"][name])
        temporary.chmod(0o755)
        temporary.replace(binary)
    return str(binary)
