"""Explicit Rulesync release discovery, staged upgrades and local rollback."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from project_files import Project, digest, encode, normalized
from project_sync import DIRECTORIES, load_sources, prepare
from rulesync_tool import (
    ASSETS, LOCK, LOCK_DATA, LOCK_PATH, RELEASES, STATE, matches, parse_lock,
    resolve, validate_pin, version_key,
)

API = "https://api.github.com/repos/dyoshikawa/rulesync/releases"


def fetch(url: str, limit: int) -> bytes:
    try:
        with urlopen(Request(url, headers={"User-Agent": "Agent-Template-Kits"}), timeout=30) as response:
            data = response.read(limit + 1)
    except HTTPError as exc:
        raise ValueError(f"GitHub release request failed (HTTP {exc.code}). Check the tag or retry later.") from None
    if len(data) > limit:
        raise ValueError("Oversized Rulesync release metadata")
    return data


def official_pin(requested: str | None) -> dict:
    if requested is not None:
        version_key(requested)
    endpoint = f"tags/v{requested}" if requested else "latest"
    release = json.loads(fetch(f"{API}/{endpoint}", 2_000_000))
    if (not isinstance(release, dict) or release.get("draft") is not False
            or release.get("prerelease") is not False or not isinstance(release.get("assets"), list)):
        raise ValueError("Expected an official stable Rulesync release")
    tag = release.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v"):
        raise ValueError("Invalid Rulesync release tag")
    version = tag[1:]
    version_key(version)
    if requested and requested != version:
        raise ValueError("Rulesync release tag mismatch")

    # Never execute URLs supplied by release JSON. Cross-check the fixed tag's
    # checksum manifest against GitHub's per-asset digests before trusting it.
    assets = {}
    required = ASSETS | {"SHA256SUMS"}
    for asset in release["assets"]:
        if not isinstance(asset, dict) or not isinstance(asset.get("name"), str):
            raise ValueError("Invalid release asset")
        name = asset["name"]
        if name not in required:
            continue
        value = asset.get("digest")
        if name in assets or not isinstance(value, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
            raise ValueError(f"Duplicate or invalid GitHub digest: {name}")
        assets[name] = value[7:]
    if set(assets) != required:
        raise ValueError("Missing release assets: " + ", ".join(sorted(required - assets.keys())))
    sums = fetch(f"{RELEASES}/download/{tag}/SHA256SUMS", 64_000)
    if hashlib.sha256(sums).hexdigest() != assets.pop("SHA256SUMS"):
        raise ValueError("SHA256SUMS does not match the GitHub release digest")
    digests = {}
    for line in sums.decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})\s+\*?(\S+)", line)
        if not match:
            raise ValueError("Malformed SHA256SUMS")
        value, name = match.groups()
        if name in ASSETS:
            if name in digests or value != assets[name]:
                raise ValueError(f"Duplicate or mismatched SHA-256: {name}")
            digests[name] = value
    pin = {"version": version, "digests": digests}
    validate_pin(pin)
    return pin


def configure(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("operation", nargs="?", choices=("check", "upgrade", "rollback"), default="check")
    parser.add_argument("--apply", action="store_true", help="Apply a verified change. Default: preview")
    parser.add_argument("--version", help="Inspect or upgrade to a specific stable version (X.Y.Z)")
    parser.add_argument("--offline", action="store_true", help="Check local status or roll back using cache only")


def proposal(args: argparse.Namespace, lock: dict) -> dict | None:
    current, history = lock["current"], lock["history"]
    version = current["version"]
    previous = history[-1]["version"] if history else "none"
    print(f"Rulesync | current: {version} | rollback: {previous}")
    if args.operation == "rollback":
        if args.version is not None:
            raise ValueError("rollback uses the previous lock, not --version")
        if not history:
            raise ValueError("No previous Rulesync version recorded")
        return {"current": history[-1], "history": history[:-1]}
    if args.operation == "check" and args.apply:
        raise ValueError("check is read-only. Use upgrade --apply")
    if args.offline:
        if args.operation != "check" or args.version is not None:
            raise ValueError("Release discovery requires network access")
        tool = resolve(False, current)
        if not matches(tool, version):
            raise ValueError(f"Cannot run Rulesync {version}")
        print(f"[OK] local: {tool} (offline, latest version unknown)")
        return None

    candidate = official_pin(args.version)
    target = candidate["version"]
    print(f"{'requested' if args.version else 'latest stable'}: {target} | {RELEASES}/tag/v{target}")
    if target == version:
        if candidate != current:
            raise ValueError("Official checksums changed for the locked version. Refusing replacement.")
        print("[OK] Already up to date")
        return None
    if version_key(target) < version_key(version):
        raise ValueError("Refusing to downgrade via upgrade. Use rollback for a recorded version.")
    if args.operation == "check":
        print(f"[UPDATE] {version} -> {target} | use rulesync upgrade --apply")
        return None
    return {"current": candidate, "history": [*history, current]}


def manage(args: argparse.Namespace, *, template_test: Callable[[str, bytes], None] | None = None) -> None:
    """The template publishes a lock only. A project publishes the entire tested generation."""
    template = template_test is not None
    root = LOCK_PATH.parent if template else LOCK_PATH.parent.parent
    name = LOCK_PATH.name if template else LOCK
    with tempfile.TemporaryDirectory(prefix="rulesync-updates-") as scratch:
        project = Project(root, Path(scratch).resolve())
        before = normalized(name, project.original_bytes(name) or b"")
        lock = parse_lock(before)
        if lock != LOCK_DATA:
            raise ValueError("Rulesync lock changed, retry")
        new = proposal(args, lock)
        if not new:
            return
        current, candidate = lock["current"], new["current"]
        print(f"[{args.operation}] {current['version']} -> {candidate['version']} | {root}")
        if not args.apply:
            print("[DRY RUN] Add --apply to cache, test and switch versions.")
            return

        data = encode(new)
        if not template:
            load_sources(project)
            state = json.loads(project.original_bytes(STATE) or b"{}")
            if (not isinstance(state, dict) or state.get("mode") != "rulesync" or state.get("schema_version") != 3
                    or state.get("rulesync_version") != current["version"]
                    or not isinstance(state.get("managed_files"), dict)
                    or state["managed_files"].get(LOCK) != digest(before)):
                raise ValueError("Inconsistent install state or manually modified Rulesync lock")
            state["rulesync_version"] = candidate["version"]
            state["managed_files"][LOCK] = digest(data)
            state["rulesync_override"] = True
            project.put(STATE, encode(state))
        project.put(name, data)
        if args.operation == "upgrade":
            # A matching PATH shim can disappear on upgrade. Cache the old binary first.
            resolve(True, current, standalone=True)
        tool = resolve(not args.offline, candidate, standalone=True)
        if not matches(tool, candidate["version"]):
            raise ValueError("Candidate Rulesync failed its version check")
        if template_test:
            template_test(tool, data)
        else:
            scripts = {
                "registry": root / ".ai/scripts/sync_skill_registry.py",
                "manifest": root / ".ai/platform/manifest-registry.py",
            }
            prepare(project, tool, "sync", scripts)
        project.finish(True, () if template else DIRECTORIES, single=template)
        print(f"[OK] Rulesync {candidate['version']}")
