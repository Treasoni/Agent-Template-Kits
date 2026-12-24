"""Resolve a pinned Rulesync CLI without changing the application's dependencies."""
from __future__ import annotations

import hashlib
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.request import urlopen

VERSION = "53.1.0"
RELEASE = f"https://github.com/dyoshikawa/rulesync/releases/download/v{VERSION}"
# Pin the release's SHA256SUMS here. Never obtain a new trusted digest at runtime.
DIGESTS = {
    "rulesync-darwin-arm64": "99190a3be725eaa82764bb37566ebc5cb5921dc9dc2cdb2626f04e4c5ea59e50",
    "rulesync-darwin-x64": "94dd7144cd9eff06cbbf08794f3c507bc868e0b867342098ffb8cde2eeede791",
    "rulesync-linux-arm64": "74ed465e0d1f0caca4abade1be712d2bb3fbcdfccb7d60509d9d5af7274afb20",
    "rulesync-linux-x64": "45cd4e7218195da1b9827b6c595fbbb21b52d77a3eb878b69ebddf50086f3e5d",
    "rulesync-windows-x64.exe": "c0b2b50007757cb3eadc6626d54fb2fe3e8663586d0a24ad5ba44a7b9ec10655",
}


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


def resolve(download: bool) -> str:
    program = shutil.which("rulesync")
    if program:
        try:
            result = subprocess.run([program, "--version"], capture_output=True, timeout=15)
        except (OSError, subprocess.TimeoutExpired):
            pass
        else:
            if result.returncode == 0 and result.stdout.strip().lstrip(b"v") == VERSION.encode():
                return str(Path(program).absolute())

    name = asset_name()
    cache = Path.home() / ".cache" / "agent-template-kits" / VERSION
    binary = cache / name
    if name not in DIGESTS:
        raise ValueError(f"No pinned download for {name}. Provide a compatible Rulesync {VERSION} on PATH.")
    if binary.is_symlink():
        raise ValueError(f"Unexpected cache symlink: {binary}")
    if binary.is_file():
        verify(binary, DIGESTS[name])
        return str(binary)
    if not download:
        raise FileNotFoundError(f"Rulesync {VERSION} missing. Run init --apply or agent.py sync first.")
    cache.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {name} (Rulesync {VERSION})")
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        temporary = Path(folder) / name
        with urlopen(f"{RELEASE}/{name}", timeout=60) as response, temporary.open("xb") as out:
            shutil.copyfileobj(response, out)
        verify(temporary, DIGESTS[name])
        temporary.chmod(0o755)
        temporary.replace(binary)
    return str(binary)
