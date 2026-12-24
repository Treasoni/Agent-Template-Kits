"""No network: simulate GitHub releases and prove lock and installation safety."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "templates/starter/ai/scripts"))
sys.path.insert(0, str(ROOT / "skills/workflow-todo-state/scripts"))
import rulesync_updates as updates
from project_files import digest, encode
from rulesync_tool import ASSETS, LOCK, STATE, parse_lock


def pin(version: str) -> dict:
    return {"version": version, "digests": {name: digest((name + version).encode()) for name in ASSETS}}


def release(candidate: dict, trailer: bytes = b"") -> tuple[dict, bytes]:
    sums = candidate["digests"]
    manifest = "".join(f"{value}  {name}\n" for name, value in sums.items()).encode() + trailer
    assets = {**sums, "SHA256SUMS": hashlib.sha256(manifest).hexdigest()}
    return {
        "tag_name": "v" + candidate["version"], "draft": False, "prerelease": False,
        "assets": [{"name": name, "digest": "sha256:" + value} for name, value in assets.items()]
    }, manifest


def args(*argv: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    updates.configure(parser)
    return parser.parse_args(argv)


class RulesyncUpdates(unittest.TestCase):
    def setUp(self) -> None:
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.path = self.root / LOCK
        self.path.parent.mkdir()
        self.state = self.root / STATE
        self.state.parent.mkdir()
        self.old, self.new = pin("1.9.0"), pin("1.10.0")
        self.initial = {"current": self.old, "history": []}
        self.path.write_bytes(encode(self.initial))
        self.state.write_bytes(encode({
            "mode": "rulesync", "schema_version": 3, "rulesync_version": self.old["version"],
            "managed_files": {LOCK: digest(self.path.read_bytes())}, "targets": ["codexcli"],
        }))
        stack.enter_context(patch.object(updates, "LOCK_PATH", self.path))
        stack.enter_context(patch.object(updates, "LOCK_DATA", self.initial))
        self.fetch = stack.enter_context(patch.object(updates, "fetch"))
        self.resolve = stack.enter_context(patch.object(updates, "resolve", return_value="verified"))
        self.matches = stack.enter_context(patch.object(updates, "matches", return_value=True))
        self.prepare = stack.enter_context(patch.object(updates, "prepare"))
        self.output = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def publish(self, candidate: dict) -> None:
        metadata, sums = release(candidate)
        self.fetch.side_effect = [encode(metadata), sums]

    def snapshot(self) -> dict:
        return {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}

    def test_check_and_preview_do_not_write_or_execute(self) -> None:
        before = self.snapshot()
        for argv in ((), ("upgrade",), ("upgrade", "--version", "1.10.0")):
            self.publish(self.new)
            updates.manage(args(*argv))
            self.assertEqual(self.snapshot(), before)
        self.assertIn("1.9.0 -> 1.10.0", self.output.getvalue())
        self.assertIn("/tags/v1.10.0", self.fetch.call_args_list[-2].args[0])
        self.resolve.assert_not_called()
        self.prepare.assert_not_called()

    def test_stable_tags_and_asset_integrity(self) -> None:
        for key, value in (("draft", True), ("prerelease", True), ("tag_name", "v1.0.0-rc1"),
                           ("tag_name", "v../other"), ("assets", [])):
            metadata, sums = release(self.new)
            metadata[key] = value
            self.fetch.side_effect = [encode(metadata), sums]
            with self.assertRaises(ValueError):
                updates.official_pin(None)
        for defect in ("manifest", "digest", "duplicate", "missing", "wrong-tag"):
            metadata, sums = release(self.new)
            if defect == "manifest":
                sums += b"tampered"
            if defect == "digest":
                metadata["assets"][0]["digest"] = "sha256:" + "f" * 64
            if defect == "duplicate":
                metadata, sums = release(self.new, sums.splitlines(True)[0])
            if defect == "missing":
                metadata["assets"].pop(0)
            self.fetch.side_effect = [encode(metadata), sums]
            with self.assertRaises(ValueError):
                updates.official_pin("2.0.0" if defect == "wrong-tag" else None)
        self.resolve.assert_not_called()

    def test_no_silent_repin_downgrade_or_implicit_rollback(self) -> None:
        before = self.snapshot()
        self.publish(self.old)
        updates.manage(args("upgrade", "--apply"))
        for candidate in (pin("1.8.0"), {**self.new, "version": "1.9.0"}):
            self.publish(candidate)
            with self.assertRaises(ValueError):
                updates.manage(args("upgrade", "--apply"))
        with self.assertRaisesRegex(ValueError, "No previous"):
            updates.manage(args("rollback", "--apply"))
        self.assertEqual(before, self.snapshot())
        self.resolve.assert_not_called()

    def test_no_switch_if_binary_or_project_generation_fails(self) -> None:
        before = self.snapshot()
        for match in (False, True):
            self.publish(self.new)
            self.matches.return_value = match
            self.prepare.side_effect = ValueError("incompatible")
            with self.assertRaises(ValueError):
                updates.manage(args("upgrade", "--apply"))
            self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.prepare.call_count, 1)
        self.path.write_bytes(self.path.read_bytes() + b"\n")
        self.publish(self.new)
        with self.assertRaisesRegex(ValueError, "Inconsistent"):
            updates.manage(args("upgrade", "--apply"))

    def test_project_upgrade_and_offline_rollback(self) -> None:
        self.publish(self.new)
        updates.manage(args("upgrade", "--apply"))
        changed = parse_lock(self.path.read_bytes())
        self.assertEqual(changed, {"current": self.new, "history": [self.old]})
        self.assertEqual([call.args[1] for call in self.resolve.call_args_list], [self.old, self.new])
        state = json.loads(self.state.read_bytes())
        self.assertTrue(state["rulesync_override"])
        self.assertEqual(state["managed_files"][LOCK], digest(self.path.read_bytes()))
        self.fetch.reset_mock()
        with patch.object(updates, "LOCK_DATA", changed):
            updates.manage(args("rollback", "--offline", "--apply"))
        self.resolve.assert_called_with(False, self.old, standalone=True)
        self.fetch.assert_not_called()
        self.assertEqual(parse_lock(self.path.read_bytes()), self.initial)
        self.assertEqual(json.loads(self.state.read_bytes())["rulesync_version"], "1.9.0")

    def test_template_smoke_test_precedes_lock_change(self) -> None:
        before = self.snapshot()
        smoke = Mock(side_effect=ValueError("unsupported option"))
        self.publish(self.new)
        with self.assertRaisesRegex(ValueError, "unsupported option"):
            updates.manage(args("upgrade", "--apply"), template_test=smoke)
        self.assertEqual(before, self.snapshot())
        self.publish(self.new)
        smoke.side_effect = None
        updates.manage(args("upgrade", "--apply"), template_test=smoke)
        self.assertEqual(self.path.read_bytes(), smoke.call_args.args[1])
        self.assertEqual(before[self.state], self.state.read_bytes())
