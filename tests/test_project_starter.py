"""Exercise the standalone starter, including a real pinned CLI when available."""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "templates/starter/ai/scripts"))
import rulesync_tool as tool
from starter_checks import memory, source_files, task_table

INSTALL = ROOT / "scripts/install.py"
TEMPLATE = ROOT / "templates/starter"


def files(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}


class StarterTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix="starter tests ")
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name).resolve()
        self.project = self.base / "existing or new"

    def execute(self, script: Path, *args: str, ok: bool = True) -> str:
        result = subprocess.run(
            [sys.executable, "-B", str(script), *args], cwd=self.base, text=True,
            capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"},
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, ok, output)
        self.assertNotIn("Traceback", output)
        return output

    def init(self, *args: str, ok: bool = True) -> str:
        return self.execute(INSTALL, "init", "--target", str(self.project), "--offline", *args, ok=ok)

    def agent(self, action: str, *, ok: bool = True) -> str:
        return self.execute(self.project / ".ai/agent.py", action, "--offline", ok=ok)

    def write(self, name: str, content: str) -> Path:
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        return path

    def require_cli(self) -> None:
        try:
            tool.resolve(download=False)
        except FileNotFoundError:
            self.skipTest(f"Install Rulesync {tool.VERSION} or populate its verified cache")

    def test_read_only_preview_and_legacy_mode(self) -> None:
        self.assertIn("DRY RUN", self.init())
        self.assertFalse(self.project.exists())
        self.write("agent-sync.json", "{}")
        before = files(self.project)
        self.assertIn("Python sync", self.init("--apply", "--yes", ok=False))
        self.assertEqual(files(self.project), before)
        self.write(".agent-template-kits/install-state.json", '{"schema_version":2}')
        self.assertIn("original update", self.init("--apply", "--yes", ok=False))

    def test_offline_download_failure_and_verified_cache(self) -> None:
        name = "rulesync-darwin-arm64"
        self.assertEqual(len(tool.DIGESTS), 5)
        for value in tool.DIGESTS.values():
            self.assertRegex(value, r"^[0-9a-f]{64}$")
        with patch.object(tool.shutil, "which", return_value=None), patch.object(Path, "home", return_value=self.base), \
                patch.object(tool, "asset_name", return_value=name), patch.object(tool, "urlopen") as request:
            with self.assertRaises(FileNotFoundError):
                tool.resolve(download=False)
            request.assert_not_called()
            request.return_value = io.BytesIO(b"bad")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                tool.resolve(download=True)
            self.assertFalse(files(self.base))
            data = b"test-only"
            with patch.dict(tool.DIGESTS, {name: hashlib.sha256(data).hexdigest()}):
                request.return_value = io.BytesIO(data)
                cached = Path(tool.resolve(download=True))
                self.assertEqual(cached.read_bytes(), data)
                self.assertEqual(tool.resolve(download=False), str(cached))
                cached.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    tool.resolve(download=False)
            self.assertEqual(request.call_count, 2)

    def test_no_write_on_conflict_or_unsafe_source(self) -> None:
        path = self.write(".ai/agent.py", "original")
        self.assertIn(".ai/agent.py", self.init("--apply", "--yes", ok=False))
        self.assertEqual(files(self.project), {".ai/agent.py": b"original"})
        path.unlink()
        self.write("rulesync.jsonc", "{}")
        sample = self.write(".ai/skills/portable/SKILL.md", "# portable")
        for body, reason in [(b"\xff", "UTF-8"), (b"/home/person/reference", "absolute path"),
                             (b"C:\\local\\data", "absolute path")]:
            sample.write_bytes(body)
            with self.assertRaisesRegex(ValueError, reason):
                source_files(self.project)
        sample.write_bytes(b"clean")
        cache = self.write(".ai/skills/portable/__pycache__/tool.pyc", "")
        with self.assertRaisesRegex(ValueError, "Python cache"):
            source_files(self.project)
        cache.unlink()
        cache.parent.rmdir()
        if os.name != "nt":
            (sample.parent / "extra").symlink_to(self.base)
            with self.assertRaisesRegex(ValueError, "symlink"):
                source_files(self.project)

    def test_memory_accepts_empty_project_and_rejects_bad_handoff(self) -> None:
        for path in (TEMPLATE / "docs/ai").glob("*.md"):
            self.write(f"docs/ai/{path.name}", path.read_text(encoding="utf-8"))
        self.write(".ai/guides/sync.md", "# Guide")
        for name in ("AGENTS.md", "CLAUDE.md"):
            self.write(name, (TEMPLATE / "ai/rules/00-project.md").read_text(encoding="utf-8"))
        self.assertFalse(memory(self.project, ["AGENTS.md", "CLAUDE.md"], self.project))
        (self.project / "docs/ai/issues.md").unlink()
        with (self.project / "docs/ai/progress.md").open("a", encoding="utf-8") as file:
            file.write("\n[missing](gone.md)\n")
        errors = "\n".join(memory(self.project, ["AGENTS.md"], self.project))
        self.assertIn("broken link gone.md", errors)
        self.assertIn("missing docs/ai/issues.md", errors)
        header = "| 编号 | 任务 | 负责人 | 状态 | 修改范围 |\n|---|---|---|---|---|\n"
        row = "| 01 | 开发 | Claude | 进行中 | src |\n"
        self.assertFalse(task_table(header + row))
        self.assertTrue(task_table(header + row + row))
        self.assertTrue(task_table(header + row.replace("进行中", "未知")))

    def test_real_generation_update_and_handoff(self) -> None:
        self.require_cli()
        self.init("--apply", "--yes")
        self.assertFalse((self.project / ".codebuddy").exists())
        self.assertFalse((self.project / "package.json").exists())
        self.assertTrue((self.project / "workspace/workflow-runs").is_dir())
        self.assertEqual(len(list((self.project / "docs/ai").glob("*.md"))), 7)
        self.assertTrue((self.project / ".agents/skills/maintain-learnings/agents/openai.yaml").is_file())
        self.assertFalse((self.project / ".claude/skills/maintain-learnings/agents/openai.yaml").exists())
        first = files(self.project)
        self.agent("check")
        self.agent("preview")
        self.agent("sync")
        self.init("--apply", "--yes")
        self.assertEqual(first, files(self.project))
        self.init("--with-codebuddy", "--apply", "--yes")
        for entry in ("AGENTS.md", "CLAUDE.md", "CODEBUDDY.md"):
            self.assertIn("docs/ai/progress.md", (self.project / entry).read_text(encoding="utf-8"))
        progress = self.project / "docs/ai/progress.md"
        with progress.open("a", encoding="utf-8") as file:
            file.write("\nTask 15, verify the next step.\n")
        self.write(".learnings/RULES.md", "preserved")
        source = self.project / ".ai/skills/digest/SKILL.md"
        with source.open("a", encoding="utf-8") as file:
            file.write("\nshared revision\n")
        self.write(".ai/subagents/reviewer.md", "---\nname: reviewer\ndescription: Inspect changes\n---\n\nReview the changes.\n")
        snapshot = files(self.project)
        self.agent("check", ok=False)
        self.agent("preview")
        self.assertEqual(files(self.project), snapshot)
        self.agent("sync")
        self.agent("check")
        for folder in (".agents", ".claude", ".codebuddy"):
            out = self.project / folder / "skills/digest/SKILL.md"
            self.assertIn("shared revision", out.read_text(encoding="utf-8"))
        for path in (".codex/agents/reviewer.toml", ".claude/agents/reviewer.md", ".codebuddy/agents/reviewer.md"):
            self.assertTrue((self.project / path).is_file())
        current = files(self.project)
        self.agent("sync")
        self.execute(INSTALL, "update", "--target", str(self.project), "--apply", "--yes", "--offline")
        self.assertEqual(current, files(self.project))
        self.write(".agents/skills/digest/SKILL.md", "local revision")
        self.assertIn("CONFLICT", self.agent("check", ok=False))
        self.agent("sync", ok=False)
        self.assertEqual((self.project / ".agents/skills/digest/SKILL.md").read_bytes(), b"local revision")

    def test_fresh_checkout_optional_hook_and_portable_update(self) -> None:
        self.require_cli()
        self.init("--apply", "--yes")
        original = self.project
        self.project = self.base / "fresh clone"
        shutil.copytree(original, self.project, ignore=shutil.ignore_patterns(
            ".agents", ".claude", ".codex", "workspace", "rulesync-state.json", ".mcp.json"
        ))
        self.agent("sync")
        self.assertTrue((self.project / "workspace/workflow-runs").is_dir())
        self.agent("check")
        temp_skill = self.write(".ai/skills/local/SKILL.md", "---\nname: local\ndescription: Test skill\n---\n\nInspect.\n")
        self.agent("sync")
        temp_skill.unlink()
        temp_skill.parent.rmdir()
        self.assertIn("[STALE]", self.agent("sync"))
        self.assertTrue((self.project / ".agents/skills/local/SKILL.md").is_file())
        self.assertIn("[STALE]", self.agent("check", ok=False))
        for client in (".agents", ".claude"):
            (self.project / client / "skills/local/SKILL.md").unlink()
        self.agent("sync")
        self.agent("check")
        path = self.project / ".ai/hooks.jsonc"
        hooks = json.loads(path.read_bytes())
        hooks["codexcli"] = {"hooks": {"stop": [
            {"type": "command", "command": "python3 .ai/hooks/post_conversation.py"}
        ]}}
        self.write(".ai/hooks.jsonc", json.dumps(hooks))
        self.agent("sync")
        self.agent("sync")
        self.assertEqual((self.project / ".codex/hooks.json").read_bytes().count(b"post_conversation.py"), 1)
        self.assertNotIn(b"post_conversation.py", (self.project / ".claude/settings.json").read_bytes())
        state = self.project / ".agent-template-kits/install-state.json"
        content = json.loads(state.read_bytes())
        self.assertEqual(content["mode"], "rulesync")
        content["managed_files"][".ai/hooks.jsonc"] = "0" * 64
        state.write_text(json.dumps(content), encoding="utf-8")
        original_files = files(self.project)
        output = self.execute(INSTALL, "update", "--target", str(self.project), "--apply", "--yes", "--offline", ok=False)
        self.assertIn("[CONFLICT] .ai/hooks.jsonc", output)
        self.assertEqual(original_files, files(self.project))

    def test_real_existing_project_keeps_private_settings(self) -> None:
        self.require_cli()
        self.write("AGENTS.md", "# Private project\n")
        self.write(".gitignore", "/my-local-file\n")
        local = self.write(".claude/settings.local.json", '{"env":{"LANG":"C"}}')
        self.write(".claude/settings.json", '{"permissions":{"allow":["Read"]},"hooks":{"SessionStart":'
                   '[{"hooks":[{"type":"command","command":"echo local"}]}]}}')
        self.write(".mcp.json", '{"mcpServers":{"private":{"command":"mine"}}}')
        self.write(".codex/config.toml", 'model = "local"\n[mcp_servers.private]\ncommand = "mine"\n')
        extra = self.write(".agents/skills/extra/SKILL.md", "local")
        collision = self.write(".claude/skills/digest/SKILL.md", "local")
        before = files(self.project)
        self.assertIn("CONFLICT", self.init("--apply", "--yes", ok=False))
        self.assertEqual(before, files(self.project))
        collision.unlink()
        self.init("--apply", "--yes", "--with-codebuddy")
        self.write(".ai/mcp.jsonc", '{"mcpServers":{"sample":{"command":"tool"}}}')
        self.agent("sync")
        self.agent("check")
        self.assertTrue((self.project / "AGENTS.md").read_bytes().startswith(b"# Private project"))
        self.assertEqual(extra.read_bytes(), b"local")
        self.assertEqual(local.read_bytes(), b'{"env":{"LANG":"C"}}')
        self.assertEqual(set(json.loads((self.project / ".mcp.json").read_bytes())["mcpServers"]), {"private", "sample"})
        self.assertIn("mine", (self.project / ".codex/config.toml").read_text(encoding="utf-8"))
        settings = (self.project / ".claude/settings.json").read_text(encoding="utf-8")
        self.assertIn("echo local", settings)
        self.assertEqual(settings.count("read_learnings.py"), 1)
        self.assertIn("Read", settings)
        self.write(".ai/mcp.jsonc", '{"mcpServers":{"private":{"command":"conflict"}}}')
        before = files(self.project)
        self.agent("sync", ok=False)
        self.assertEqual(files(self.project), before)

    def test_real_registry_routing_and_manifest_checks(self) -> None:
        self.require_cli()
        self.init("--apply", "--yes")
        route = self.project / ".ai/workflows/shared-assets/routing.yaml"
        route.write_text(route.read_text(encoding="utf-8").replace("Review and", "Inspect and"), encoding="utf-8")
        self.assertIn("stale routing", self.agent("check", ok=False))
        self.assertIn("Inspect and", self.agent("preview"))
        self.agent("sync")
        index = self.project / ".ai/guides/common/skill-invocation.md"
        index.write_text(index.read_text(encoding="utf-8").replace("| `digest` |",
                         "| `manual` | local | manual |\n| `digest` |"), encoding="utf-8")
        snapshot = index.read_bytes()
        self.assertIn("索引过期", self.agent("check", ok=False))
        self.assertEqual(snapshot, index.read_bytes())
        self.agent("sync")
        self.assertIn("manual", index.read_text(encoding="utf-8"))
        manifest = self.project / ".ai/skills/maintain-learnings/manifest.yaml"
        manifest.write_text(manifest.read_text(encoding="utf-8").replace("dependsOn: []", "dependsOn:\n    - Skill/digest"),
                            encoding="utf-8")
        self.assertIn("dependency cycle", self.agent("check", ok=False))
