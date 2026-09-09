#!/usr/bin/env python3
"""Ownership-aware generation shared by the portable and repository entrypoints."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import stat
import tempfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Iterable

from sync_formats import Document, strict_json

STATE = '.agent-sync/local/state.json'
JOURNAL = '.agent-sync/local/transaction.json'
LOCK = '.agent-sync/local/write.lock'


def safe_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or '\\' in relative or '\x00' in relative:
        raise ValueError('expected a nonempty project-relative POSIX path')
    p, w = PurePosixPath(relative), PureWindowsPath(relative)
    if p.is_absolute() or w.drive or '..' in p.parts or not p.parts:
        raise ValueError(f'unsafe path: {relative}')
    current = root
    for index, part in enumerate(p.parts):
        current = current / part
        if current.exists() and index < len(p.parts) - 1 and not current.is_dir():
            raise ValueError(f'non-directory ancestor: {relative}')
        if current.is_symlink():
            raise ValueError(f'symlink is not allowed: {relative}')
    if not current.resolve().is_relative_to(root.resolve()):
        raise ValueError(f'path escapes project: {relative}')
    return current


def digest(data: bytes | None) -> str | None:
    return hashlib.sha256(data).hexdigest() if data is not None else None


def json_bytes(data: Any) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()


def read_bytes(path: Path) -> bytes | None:
    if path.exists() and not path.is_file():
        raise ValueError(f'expected regular file: {path}')
    return path.read_bytes() if path.exists() else None


@dataclass
class Unit:
    path: str
    content: bytes
    owner: str
    scope: str
    targets: set[str]
    kind: str = 'file'
    selector: str = ''
    executable: bool = False

    @property
    def key(self) -> str:
        return json.dumps([self.path, self.kind, self.selector], separators=(',', ':'))

    def record(self) -> dict[str, Any]:
        return dict(path=self.path, kind=self.kind, selector=self.selector,
                    owner=self.owner, scope=self.scope, targets=sorted(self.targets),
                    hash=digest(self.content), executable=self.executable)


@dataclass
class Plan:
    root: Path
    before: dict[str, bytes | None]
    after: dict[str, bytes | None]
    modes: dict[str, int]
    findings: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    pending: bool = False

    def execute(self) -> None:
        if self.conflicts:
            raise ValueError('; '.join(self.conflicts))
        if self.after:
            transact(self.root, self.before, self.after, self.modes)


def load_state(root: Path) -> dict[str, Any]:
    data = read_bytes(safe_path(root, STATE))
    if data is None:
        return {'version': 2, 'units': {}}
    state = strict_json(data)
    if not isinstance(state, dict) or state.get('version') != 2 or not isinstance(state.get('units'), dict):
        raise ValueError('invalid shared sync state; restore it from the transaction backup')
    for key, record in state['units'].items():
        if not isinstance(record, dict):
            raise ValueError('invalid ownership record')
        required = {'path', 'kind', 'selector', 'owner', 'scope', 'targets', 'hash', 'executable'}
        if (set(record) != required or not isinstance(record['targets'], list)
                or not all(isinstance(t, str) for t in record['targets'])
                or not all(isinstance(record[k], str) for k in ('path', 'kind', 'selector', 'owner', 'scope'))
                or not isinstance(record['executable'], bool)):
            raise ValueError('invalid ownership record fields')
        unit = Unit(record['path'], b'', record['owner'], record['scope'], set(record['targets']),
                    record['kind'], record['selector'], record['executable'])
        safe_path(root, unit.path)
        if unit.key != key or not isinstance(record['hash'], str) or len(record['hash']) != 64:
            raise ValueError('invalid ownership key or fingerprint')
    return state


def plan_sync(root: Path, units: Iterable[Unit], *, scopes: set[str], targets: set[str],
              prune: bool = False, owner_prefix: str | None = None) -> Plan:
    root = root.resolve()
    journal = read_bytes(safe_path(root, JOURNAL))
    if journal and json.loads(journal).get('status') not in {'committed', 'rolled_back'}:
        raise ValueError('unfinished transaction; run --recover before syncing')
    state = load_state(root)
    previous = state['units']
    records = dict(previous)
    documents: dict[str, Document] = {}
    originals: dict[str, bytes | None] = {}
    modes: dict[str, int] = {}
    result = Plan(root, originals, {}, modes)
    desired: dict[str, Unit] = {}
    for unit in units:
        safe_path(root, unit.path)
        if (unit.path.startswith('.agent-sync/') or unit.path == 'agent-sync.json'
                or PurePosixPath(unit.path).parts[0] in {'skills', 'templates', 'profiles', '.git'}):
            raise ValueError(f'reserved output: {unit.path}')
        if unit.key in desired:
            other = desired[unit.key]
            if (other.content, other.owner, other.scope, other.executable) != (unit.content, unit.owner, unit.scope, unit.executable):
                raise ValueError(f'multiple producers for {unit.path} ({unit.selector})')
            other.targets |= unit.targets
        else:
            desired[unit.key] = unit
    paths: dict[str, set[str]] = {}
    for key in set(desired) | set(previous):
        rec = desired[key].record() if key in desired else previous[key]
        paths.setdefault(rec['path'], set()).add(rec['kind'])
    for path, kinds in paths.items():
        if any(parent.as_posix() in paths for parent in PurePosixPath(path).parents):
            raise ValueError(f'overlapping output paths: {path}')
        if len(kinds) > 1 or ('file' in kinds and sum(json.loads(k)[0] == path for k in set(desired) | set(previous)) > 1):
            raise ValueError(f'overlapping file and structured owners: {path}')

    def document(path: str, kind: str) -> Document:
        if path not in documents:
            p = safe_path(root, path)
            originals[path] = read_bytes(p)
            modes[path] = stat.S_IMODE(p.stat().st_mode) if p.exists() else 0o644
            documents[path] = Document(originals[path], kind)
        return documents[path]

    for key, unit in sorted(desired.items()):
        doc = document(unit.path, unit.kind)
        actual = doc.get(unit.selector)
        old = previous.get(key)
        if old and (old['owner'], old['scope']) != (unit.owner, unit.scope):
            result.conflicts.append(f'owner conflict: {unit.path} ({unit.selector})')
            continue
        if actual != unit.content and ((old and digest(actual) != old['hash']) or (not old and actual is not None)):
            result.conflicts.append(f'content conflict: {unit.path} ({unit.selector}); preserve or move local changes first')
            continue
        record = unit.record()
        if old:
            record['targets'] = sorted((set(old['targets']) - targets) | unit.targets)
        records[key] = record
        if actual != unit.content:
            doc.set(unit.selector, unit.content)
            result.findings.append(f'{"created" if actual is None else "updated"}: {unit.path} ({unit.selector})')
        if unit.kind == 'file' and os.name != 'nt':
            actual_exec = bool(modes[unit.path] & 0o111)
            if actual is not None and actual_exec != unit.executable:
                if not old or actual_exec != old['executable']:
                    result.conflicts.append(f'permission conflict: {unit.path}')
                    continue
            expected_mode = modes[unit.path] | 0o111 if unit.executable else modes[unit.path] & ~0o111
            if modes[unit.path] != expected_mode:
                modes[unit.path] = expected_mode
                result.findings.append(f'executable mode: {unit.path}')
        if old != record:
            result.findings.append(f'ownership: {unit.path} ({unit.selector})')

    for key, old in sorted(previous.items()):
        if key in desired or old['scope'] not in scopes or not set(old['targets']) & targets:
            continue
        if owner_prefix and not old['owner'].startswith(owner_prefix):
            continue
        doc = document(old['path'], old['kind'])
        actual = doc.get(old['selector'])
        permission_changed = (actual is not None and old['kind'] == 'file' and os.name != 'nt'
                              and bool(modes[old['path']] & 0o111) != old['executable'])
        if actual is not None and (digest(actual) != old['hash'] or permission_changed):
            result.conflicts.append(f'delete conflict: {old["path"]} ({old["selector"]})')
            continue
        if not prune:
            result.pending = True
            result.findings.append(f'pending prune: {old["path"]} ({old["selector"]})')
            continue
        remaining = set(old['targets']) - targets
        if remaining:
            records[key] = dict(old, targets=sorted(remaining))
        else:
            records.pop(key)
            doc.set(old['selector'], None)
        result.findings.append(f'pruned ownership: {old["path"]} ({old["selector"]})')

    for path, doc in documents.items():
        output = doc.render()
        p = safe_path(root, path)
        mode_changed = p.exists() and os.name != 'nt' and stat.S_IMODE(p.stat().st_mode) != modes[path]
        if output != originals[path] or mode_changed:
            result.after[path] = output
    state_after = json_bytes({'version': 2, 'units': records})
    state_before = read_bytes(safe_path(root, STATE))
    originals[STATE] = state_before
    if records != previous:
        result.after[STATE] = state_after
        modes[STATE] = 0o600
    return result


def atomic_write(path: Path, content: bytes | None, mode: int = 0o644) -> None:
    if content is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.chmod(mode)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def acquire_lock(root: Path) -> Path:
    path = safe_path(root, LOCK)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as error:
        raise ValueError('another sync holds write.lock; verify it has stopped before removing a stale lock') from error
    with os.fdopen(fd, 'w') as handle:
        handle.write(str(os.getpid()))
    return path


def restore(root: Path, journal: dict[str, Any]) -> None:
    # Refuse recovery over edits made after the interrupted generation.
    for item in journal['files']:
        actual = read_bytes(safe_path(root, item['path']))
        if digest(actual) not in {item['before_hash'], item['after_hash']}:
            raise ValueError(f'recovery conflict: {item["path"]}')
    for item in reversed(journal['files']):
        data = base64.b64decode(item['before']) if item['before'] is not None else None
        atomic_write(safe_path(root, item['path']), data, item['mode'])
    journal['status'] = 'rolled_back'
    atomic_write(safe_path(root, JOURNAL), json_bytes(journal), 0o600)


def recover(root: Path) -> None:
    root = root.resolve()
    lock = acquire_lock(root)
    try:
        raw = read_bytes(safe_path(root, JOURNAL))
        if raw is None:
            raise ValueError('no transaction to recover')
        journal = json.loads(raw)
        if journal.get('status') not in {'committed', 'rolled_back'}:
            restore(root, journal)
    finally:
        lock.unlink()


def transact(root: Path, before: dict[str, bytes | None], after: dict[str, bytes | None],
             modes: dict[str, int]) -> None:
    lock = acquire_lock(root)
    try:
        raw = read_bytes(safe_path(root, JOURNAL))
        if raw and json.loads(raw).get('status') not in {'committed', 'rolled_back'}:
            raise ValueError('unfinished transaction; run --recover')
        for relative, expected in before.items():
            if read_bytes(safe_path(root, relative)) != expected:
                raise ValueError(f'changed since preview: {relative}')
        files = []
        for relative in sorted(after, key=lambda p: (p == STATE, p)):
            path = safe_path(root, relative)
            original = before[relative]
            files.append(dict(path=relative,
                              before=base64.b64encode(original).decode() if original is not None else None,
                              before_hash=digest(original), after_hash=digest(after[relative]),
                              mode=stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644))
        journal = {'version': 1, 'status': 'writing', 'completed': [], 'files': files}
        atomic_write(safe_path(root, JOURNAL), json_bytes(journal), 0o600)
        try:
            for item in files:
                relative = item['path']
                atomic_write(safe_path(root, relative), after[relative], modes.get(relative, 0o644))
                journal['completed'].append(relative)
                atomic_write(safe_path(root, JOURNAL), json_bytes(journal), 0o600)
            journal['status'] = 'committed'
            atomic_write(safe_path(root, JOURNAL), json_bytes(journal), 0o600)
        except OSError:
            restore(root, journal)
            raise
    finally:
        lock.unlink()
