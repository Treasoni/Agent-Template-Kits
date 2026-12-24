"""Limit writes to reviewed, project-relative outputs, after a successful rehearsal."""
from __future__ import annotations

import hashlib
import json
import stat
import tempfile
from pathlib import Path


def normalized(name: str, data: bytes) -> bytes:
    """Treat Git line-ending conversions as equivalent only for known text formats."""
    if Path(name).suffix.lower() in {".py", ".md", ".sh", ".yml", ".yaml", ".json", ".jsonc", ".toml", ".txt"}:
        return data.replace(b"\r\n", b"\n")
    return data


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()


def safe_path(root: Path, name: str) -> Path:
    path = root
    relative = Path(name)
    if relative.anchor or ".." in relative.parts or not relative.parts:
        raise ValueError(f"Invalid project path: {name}")
    for part in relative.parts:
        path = path / part
        if path.is_symlink() or (path.exists() and getattr(path.lstat(), "st_file_attributes", 0)
                                 & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"Refusing linked path: {path.relative_to(root)}")
        if path.exists() and not path.is_dir() and path != root / relative:
            raise ValueError(f"Not a directory: {path.relative_to(root)}")
    return path


def read(path: Path) -> bytes | None:
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError(f"Expected regular file: {path}")
    return path.read_bytes()


def atomic(path: Path, data: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        tmp = Path(folder) / "payload"
        with tmp.open("wb") as stream:
            stream.write(data)
        tmp.chmod(mode)
        tmp.replace(path)


class Project:
    def __init__(self, root: Path, stage: Path):
        self.root = root
        self.stage = stage
        self.original: dict[str, bytes | None] = {}

    def original_bytes(self, name: str) -> bytes | None:
        if name not in self.original:
            self.original[name] = read(safe_path(self.root, name))
        return self.original[name]

    def put(self, name: str, data: bytes) -> None:
        path = safe_path(self.stage, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def copy(self, name: str) -> None:
        data = self.original_bytes(name)
        if data is not None:
            self.put(name, normalized(name, data))

    def files(self) -> list[str]:
        return sorted(p.relative_to(self.stage).as_posix() for p in self.stage.rglob("*") if p.is_file())

    def finish(self, apply: bool, directories: tuple[str, ...] = ()) -> list[str]:
        changes = []
        for name in self.files():
            before = self.original_bytes(name)
            after = safe_path(self.stage, name).read_bytes()
            if before is not None:
                prior = normalized(name, before)
                if prior == normalized(name, after):
                    continue
                if prior != before and b"\n" not in before.replace(b"\r\n", b""):
                    self.put(name, normalized(name, after).replace(b"\n", b"\r\n"))
            changes.append(name)
            print(f"[{'CREATE' if before is None else 'UPDATE'}] {name}")
        for name in directories:
            path = safe_path(self.root, name)
            if path.exists() and not path.is_dir():
                raise ValueError(f"Not a directory: {name}")
        if not apply:
            return changes
        for name, before in self.original.items():
            if read(safe_path(self.root, name)) != before:
                raise ValueError(f"Changed during preview: {name}")
        modes = {}
        written = []
        try:
            for name in directories:
                safe_path(self.root, name).mkdir(parents=True, exist_ok=True)
            for name in changes:
                path = safe_path(self.root, name)
                if path.exists():
                    modes[name] = stat.S_IMODE(path.stat().st_mode)
                private = name.startswith((".codex/", ".claude/", ".codebuddy/", ".mcp.json"))
                default = 0o600 if private else (0o755 if path.suffix == ".sh" else 0o644)
                atomic(path, (self.stage / name).read_bytes(), modes.get(name, default))
                written.append(name)
        except BaseException:
            for name in reversed(written):
                path = safe_path(self.root, name)
                before = self.original[name]
                if before is None:
                    path.unlink()
                else:
                    atomic(path, before, modes[name])
            raise
        return changes
