"""Limit writes to reviewed, project-relative outputs, after a successful rehearsal."""
from __future__ import annotations

import base64
import hashlib
import os
import json
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

LOCAL_DIR = ".agent-template-kits/local"
JOURNAL = LOCAL_DIR + "/pending.json"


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
            stream.flush()
            os.fsync(stream.fileno())
        tmp.chmod(mode)
        tmp.replace(path)


@contextmanager
def writer(root: Path) -> Iterator[None]:
    """An OS lock is released even if the process is killed."""
    folder = safe_path(root, LOCAL_DIR)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    ignore = safe_path(root, LOCAL_DIR + "/.gitignore")
    if not ignore.exists():
        atomic(ignore, b"*\n", 0o600)
    with safe_path(root, LOCAL_DIR + "/write.lock").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError("Another project write is in progress") from None
        yield


def require_clean(root: Path) -> None:
    if safe_path(root, JOURNAL).exists():
        raise ValueError("Interrupted project write. Preview recover, then use recover --apply.")


def restore(root: Path, apply: bool) -> None:
    journal = safe_path(root, JOURNAL)
    if not journal.is_file():
        print("[OK] No interrupted write")
        return
    records = json.loads(journal.read_bytes())
    if not isinstance(records, dict) or not records:
        raise ValueError("Invalid recovery journal")
    changes = []
    for name, record in records.items():
        path = safe_path(root, name)
        if (not isinstance(record, dict) or set(record) != {"before", "after", "mode"}
                or ".git" in name.lower().split("/") or path.is_relative_to(root / LOCAL_DIR)
                or "\\" in name or Path(name).as_posix() != name
                or type(record["mode"]) is not int or not 0 <= record["mode"] <= 0o777):
            raise ValueError("Invalid recovery record")
        value = record["before"]
        if value is not None and not isinstance(value, str):
            raise ValueError("Invalid recovery data")
        before = base64.b64decode(value, validate=True) if value is not None else None
        current = read(path)
        if current == before:
            continue
        if (digest(current) if current is not None else None) != record["after"]:
            raise ValueError(f"[CONFLICT] Changed since interrupted write: {name}")
        print(f"[RESTORE] {name}")
        changes.append((path, before, record["mode"]))
    if not apply:
        print("[DRY RUN] recover --apply to restore")
        return
    for path, before, mode in reversed(changes):
        if before is None:
            path.unlink()
        else:
            atomic(path, before, mode)
    journal.unlink()
    print("[OK] Restored interrupted write")


def recover(root: Path, apply: bool) -> None:
    if not apply or not safe_path(root, JOURNAL).exists():
        restore(root, False)
        return
    with writer(root):
        restore(root, True)


class Project:
    def __init__(self, root: Path, stage: Path):
        self.root = root
        self.stage = stage
        require_clean(root)
        self.removals: set[str] = set()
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

    def remove(self, name: str) -> None:
        if self.original_bytes(name) is not None:
            self.removals.add(name)
        safe_path(self.stage, name).unlink(missing_ok=True)

    def finish(self, apply: bool, directories: tuple[str, ...] = (), *, single: bool = False) -> list[str]:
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
        for name in sorted(self.removals):
            print(f"[DELETE] {name}")
            changes.append(name)
        for name in directories:
            path = safe_path(self.root, name)
            if path.exists() and not path.is_dir():
                raise ValueError(f"Not a directory: {name}")
        if apply:
            if single and (len(changes) > 1 or self.removals):
                raise ValueError("Expected a single file replacement")
            # Keep the template lock outside the distributable .ai tree.
            with writer(self.root.parent if single else self.root):
                require_clean(self.root)
                self.publish(changes, directories, journaled=not single)
        return changes

    def publish(self, changes: list[str], directories: tuple[str, ...], *, journaled: bool) -> None:
        for name, before in self.original.items():
            if read(safe_path(self.root, name)) != before:
                raise ValueError(f"Changed during preview: {name}")
        for name in directories:
            safe_path(self.root, name).mkdir(parents=True, exist_ok=True)
        if not changes:
            return
        records = {}
        for name in changes:
            path = safe_path(self.root, name)
            before = self.original[name]
            private = name.startswith((".codex/", ".claude/", ".codebuddy/", ".mcp.json"))
            default = 0o600 if private else (0o755 if path.suffix == ".sh" else 0o644)
            records[name] = {
                "mode": path.stat().st_mode & 0o777 if before is not None else default,
                "before": None if before is None else base64.b64encode(before).decode(),
                "after": None if name in self.removals else digest((self.stage / name).read_bytes()),
            }
        journal = safe_path(self.root, JOURNAL)
        if journaled:
            atomic(journal, encode(records), 0o600)
        try:
            for name in changes:
                path = safe_path(self.root, name)
                if read(path) != self.original[name]:
                    raise ValueError(f"Changed during write: {name}")
                if name in self.removals:
                    path.unlink()
                else:
                    atomic(path, (self.stage / name).read_bytes(), records[name]["mode"])
            if journaled:
                journal.unlink()
        except BaseException:
            if journaled:
                restore(self.root, True)
            raise
