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
sys.path.insert(0, str(ROOT / "skills/workflow-todo-state/scripts"))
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
            if os.environ.get("GITHUB_ACTIONS") == "true":
                self.fail("CI must provision the verified Rulesync cache before starter tests")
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

    def test_frontend_design_install_and_upgrade_alongside_third_party_skill(self) -> None:
        self.require_cli()
        name = "atk-frontend-design"
        source = self.project / ".ai/skills" / name
        index = self.project / ".ai/guides/common/skill-invocation.md"
        third_party = self.write(".agents/skills/frontend-design/SKILL.md", "Existing local skill\n")
        self.init("--apply", "--yes", "--with-codebuddy")
        self.assertTrue((source / "manifest.yaml").is_file())
        self.assertIn(f"`{name}`", index.read_text(encoding="utf-8"))
        guides = {path: content for path, content in files(ROOT / "skills" / name / "references").items()
                  if Path(path).name != ".DS_Store"}
        self.assertTrue(any(path.endswith(".md") and content.strip() for path, content in guides.items()))
        self.assertEqual(files(source / "references"), guides)
        clients = ((".agents", "AGENTS.md"), (".claude", "CLAUDE.md"), (".codebuddy", "CODEBUDDY.md"))
        for folder, entry in clients:
            skill = self.project / folder / "skills" / name
            self.assertIn(name, (self.project / entry).read_text(encoding="utf-8"))
            self.assertIn(name, (skill / "SKILL.md").read_text(encoding="utf-8"))
            self.assertEqual(files(skill / "references"), guides)
            self.assertEqual((skill / "agents/openai.yaml").is_file(), folder == ".agents")
        self.assertEqual(third_party.read_bytes(), b"Existing local skill\n")
        installed = files(self.project)

        # Recreate an older installation where the template never owned this skill.
        shutil.rmtree(source)
        state = self.project / ".agent-template-kits/install-state.json"
        data = json.loads(state.read_bytes())
        data["managed_files"] = {path: value for path, value in data["managed_files"].items()
                                 if not path.startswith(f".ai/skills/{name}/")}
        state.write_text(json.dumps(data), encoding="utf-8")
        self.cli("sync", "--offline", "--prune")
        self.assertNotIn(f"`{name}`", index.read_text(encoding="utf-8"))
        for folder, _ in clients:
            self.assertFalse((self.project / folder / "skills" / name / "SKILL.md").exists())
        self.execute(INSTALL, "update", "--target", str(self.project), "--apply", "--yes", "--offline")
        self.assertEqual(files(self.project), installed)
        self.agent("sync")
        self.agent("check")
        self.assertEqual(files(self.project), installed)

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

    def cli(self, *args: str, ok: bool = True) -> str:
        return self.execute(self.project / ".ai/agent.py", *args, ok=ok)

    def test_platform_asset_selection_and_unsupported_download(self) -> None:
        for system, machine, asset in (
            ("Darwin", "arm64", "rulesync-darwin-arm64"),
            ("Darwin", "x86_64", "rulesync-darwin-x64"),
            ("Linux", "x86_64", "rulesync-linux-x64"),
            ("Linux", "aarch64", "rulesync-linux-arm64"),
            ("Windows", "AMD64", "rulesync-windows-x64.exe"),
        ):
            with patch.object(tool.platform, "system", return_value=system), \
                    patch.object(tool.platform, "machine", return_value=machine):
                self.assertEqual(tool.asset_name(), asset)
                self.assertIn(asset, tool.DIGESTS)
        with patch.object(tool, "asset_name", return_value="rulesync-windows-arm64.exe"), \
                patch.object(tool.shutil, "which", return_value="rulesync"), \
                patch.object(tool.subprocess, "run") as run, patch.object(tool, "urlopen") as request:
            run.return_value = subprocess.CompletedProcess([], 0, b"v0.0.0")
            with self.assertRaisesRegex(ValueError, "No pinned download"):
                tool.resolve(download=True)
            run.return_value = subprocess.CompletedProcess([], 0, tool.VERSION.encode())
            self.assertEqual(Path(tool.resolve(download=True)).name, "rulesync")
            request.assert_not_called()

    def test_state_recovery_waiver_and_legacy_markers(self) -> None:
        from workflow_state import State
        original = (ROOT / "templates/agent-shared/workflows/shared-assets/state-template.md").read_text("utf-8")
        state = State(original.replace(" {not_started}", ""))
        state = State(state.transition("start", "P0"))
        state = State(state.transition("block", "P0", "waiting"))
        self.assertEqual(state.meta["blocked_reason"], "waiting")
        state = State(state.transition("start", "P0"))
        state = State(state.transition("complete", "P0"))
        state = State(state.transition("skip", "P1", "covered"))
        state = State(state.transition("start", "P2"))
        with self.assertRaisesRegex(ValueError, "quality_gate"):
            state.transition("complete", "P2")
        state.set("quality_gate", "waived")
        for owner, due in (("", "2099-01-01"), ("owner", ""), ("owner", "2000-01-01")):
            state.set("quality_gate_owner", owner)
            state.set("quality_gate_due", due)
            with self.assertRaises(ValueError):
                state.transition("complete", "P2")
        state.set("quality_gate_due", "2099-01-01")
        self.assertEqual(State(state.transition("complete", "P2")).current, "done")
        with self.assertRaisesRegex(ValueError, "duplicate phase"):
            State(original.replace("[P2]", "[P1]"))
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            State(original.replace("current_phase: P0", "current_phase: P1"))

    def test_verification_contract(self) -> None:
        from verification import commands
        config = ".ai/verification.json"
        check = {"name": "suite", "command": {"default": ["go", "test"], "windows": ["npm.cmd", "test"]}}
        self.write(config, json.dumps({"checks": [check]}))
        for platform, executable in (("darwin", "go"), ("linux", "go"), ("win32", "npm.cmd")):
            with patch.object(sys, "platform", platform):
                self.assertEqual(commands(self.project)["suite"][0], executable)
        for invalid in ([check, check], [{"name": "test", "command": "echo test"}],
                        [{"name": "test", "command": []}], [{"name": "test", "command": {"win": ["run"]}}]):
            self.write(config, json.dumps({"checks": invalid}))
            with self.assertRaises(ValueError):
                commands(self.project)

    def test_no_shell_tools_and_native_hook(self) -> None:
        self.project = self.base / "中文 project"
        with patch.dict(os.environ, PATH=str(self.base)):
            self.require_cli()  # Needs the standalone cache, independent of any PATH shim.
            self.init("--apply", "--yes", "--with-codebuddy")
            self.assertIn(tool.VERSION, self.cli("doctor"))
            for action in ("preview", "sync", "check"):
                self.agent(action)
            self.cli("workflow", "open", "shared-assets", "任务-01")
            for phase in ("P0", "P1", "P2"):
                self.cli("workflow", "start", "shared-assets", "任务-01", phase)
                self.cli("workflow", "complete", "shared-assets", "任务-01", phase)
            self.assertFalse((self.project / ".ai/scripts/todo-state.sh").exists())
            settings = json.loads((self.project / ".codex/hooks.json").read_bytes())
            command = settings["hooks"]["SessionStart"][0]["hooks"][0]["command"]
            self.assertIn(Path(sys.executable).as_posix(), command)
            self.assertNotIn(str(self.base), (self.project / ".ai/hooks.jsonc").read_text("utf-8"))
            import shlex
            invocation = command if os.name == "nt" else shlex.split(command)
            result = subprocess.run(invocation, cwd=self.base, capture_output=True, check=True)
            self.assertIn(b"Learnings Reminder", result.stdout)

    def test_portable_crlf_checkout_and_version_preview(self) -> None:
        self.require_cli()
        self.write("AGENTS.md", "# project\r\nIndependent text.\r\n")
        self.init("--apply", "--yes")
        for name in (".ai/agent.py", ".ai/guides/workflow-routing.md", ".ai/skills/digest/SKILL.md",
                     ".agents/skills/digest/SKILL.md", "AGENTS.md", "docs/ai/tasks.md"):
            path = self.project / name
            path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        first = files(self.project)
        self.agent("check")
        self.agent("sync")
        self.init("--apply", "--yes")
        self.assertEqual(first, files(self.project))
        state = self.project / ".agent-template-kits/install-state.json"
        data = json.loads(state.read_bytes())
        data["rulesync_version"] = "1.0.0"
        state.write_text(json.dumps(data), encoding="utf-8")
        before = files(self.project)
        self.assertIn(f"1.0.0 -> {tool.VERSION}", self.init())
        self.assertEqual(before, files(self.project))
        self.execute(INSTALL, "update", "--target", str(self.project), "--offline", "--apply", "--yes")
        self.assertEqual(json.loads(state.read_bytes())["rulesync_version"], tool.VERSION)

    def test_relocated_project_preserves_personal_hooks(self) -> None:
        self.require_cli()
        self.init("--apply", "--yes", "--with-codebuddy")
        old = self.project
        self.project = self.base / "项目 moved"
        old.rename(self.project)
        names = (".claude/settings.json", ".codex/hooks.json", ".codebuddy/settings.json")
        for name in names:
            settings = json.loads((self.project / name).read_bytes())
            settings["hooks"]["SessionStart"].append({"hooks": [{"type": "command", "command": "echo private"}]})
            self.write(name, json.dumps(settings))
        self.agent("sync")
        self.agent("sync")
        self.agent("check")
        for name in names:
            body = (self.project / name).read_text("utf-8")
            self.assertEqual(body.count("echo private"), 1)
            self.assertEqual(body.count("read_learnings.py"), 1)
            self.assertNotIn(old.name, body)

    def test_workflow_and_verify_handoff(self) -> None:
        self.require_cli()
        self.init("--apply", "--yes")
        routes = (self.project / ".ai/guides/workflow-routing.md").read_text("utf-8")
        self.assertIn("小修复", routes)
        self.assertIn("明确要求", routes)
        run = ("development", "T-01")
        self.cli("workflow", "open", *run)
        self.cli("workflow", "start", *run, "P1", ok=False)
        self.cli("workflow", "complete", *run, "P0", ok=False)
        self.cli("workflow", "start", *run, "P0")
        self.cli("workflow", "block", *run, "P0", "等待确认")
        before = files(self.project)
        self.assertIn("blocked_reason", self.cli("workflow", "open", *run))
        self.assertEqual(files(self.project), before)
        self.cli("workflow", "complete", *run, "P0", ok=False)
        self.cli("workflow", "open", "release", "../outside", ok=False)
        for i in range(4):
            self.cli("workflow", "start", *run, f"P{i}")
            if i < 3:
                self.cli("workflow", "complete", *run, f"P{i}")
        self.cli("workflow", "skip", *run, "P3", "no", ok=False)
        self.assertIn("No checks configured", self.cli("verify", "--run", *run, ok=False))
        self.cli("workflow", "complete", *run, "P3", ok=False)
        self.write("proof.py", "from pathlib import Path\nPath('build').mkdir(exist_ok=True)\n"
                   "Path('build/proof.txt').write_text('verified')\n")
        config = ".ai/verification.json"
        self.write(config, json.dumps({"checks": [{"name": "suite", "command": ["python", "proof.py"]}]}))
        self.agent("check")
        self.agent("preview")
        self.agent("sync")
        self.init("--apply", "--yes")
        self.assertFalse((self.project / "build/proof.txt").exists())
        self.cli("verify", "--run", *run)
        self.assertTrue((self.project / "build/proof.txt").exists())
        self.cli("workflow", "complete", *run, "P3")
        self.cli("workflow", "start", *run, "P4")
        self.cli("workflow", "complete", *run, "P4")
        self.cli("workflow", "start", *run, "P5")
        self.cli("workflow", "skip", *run, "P5", "no", ok=False)
        for argv in (["python", "-c", "raise SystemExit(7)"], ["missing-atk-command"]):
            self.write(config, json.dumps({"checks": [{"name": "build", "command": argv}]}))
            self.assertIn("[FAIL] build", self.cli("verify", "--run", *run, ok=False))
            self.assertIn("quality_gate: failed", self.cli("workflow", "show", *run))
            self.cli("workflow", "complete", *run, "P5", ok=False)
        self.write(config, json.dumps({"checks": [{"name": "test", "command": ["python", "proof.py"]}]}))
        self.cli("verify", "--run", *run)
        self.assertIn("done complete", self.cli("workflow", "complete", *run, "P5"))
        self.cli("workflow", "open", "release", "v1")
        self.cli("workflow", "start", "release", "v1", "P0")
        status = self.project / "workspace/workflow-runs/release-v1.workflow.md"
        status.write_text(status.read_text("utf-8").replace("[P1]", "[P0]"), encoding="utf-8")
        self.assertIn("duplicate phase", self.agent("check", ok=False))

    def test_git_tracked_settings_are_never_localized(self) -> None:
        self.require_cli()
        subprocess.run(["git", "init", "-q", str(self.base)], check=True)
        names = [".claude/settings.json", ".codebuddy/settings.json", ".codex/hooks.json",
                 ".claude/.rulesync-hooks-lock.json"]
        for name in names:
            self.write(name, "{}")
        subprocess.run(["git", "add", "--", *names], cwd=self.project, check=True)
        before = files(self.project)
        for args in ((), ("--apply", "--yes")):
            output = self.init("--with-codebuddy", *args, ok=False)
            for name in names:
                self.assertIn(name, output)
            self.assertEqual(before, files(self.project))
        subprocess.run(["git", "rm", "--cached", "-q", "--", *names], cwd=self.project, check=True)
        (self.project / names[-1]).unlink()
        self.init("--apply", "--yes", "--with-codebuddy")
        subprocess.run(["git", "add", "-f", names[0]], cwd=self.project, check=True)
        before = files(self.project)
        for action in ("check", "preview", "sync"):
            self.assertIn(names[0], self.agent(action, ok=False))
        self.assertEqual(before, files(self.project))

    def test_interrupted_write_requires_review_and_recovery(self) -> None:
        from project_files import JOURNAL, Project, writer

        original = self.write("a.md", "original")
        self.write("b.md", "retiring")
        original_mode = original.stat().st_mode
        stage = self.base / "stage"
        program = """
import sys, os
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import project_files as f
p = f.Project(Path(sys.argv[2]), Path(sys.argv[3]))
p.put("a.md", b"after")
p.put("c.md", b"new")
p.remove("b.md")
real = Path.unlink
def crash(path, *args, **kwargs):
    real(path, *args, **kwargs)
    if path.name == "b.md":
        os._exit(71)
Path.unlink = crash
p.finish(True)
"""
        result = subprocess.run([sys.executable, "-B", "-c", program, TEMPLATE / "ai/scripts", self.project, stage])
        self.assertEqual(result.returncode, 71)
        self.assertTrue((self.project / JOURNAL).exists())
        self.assertEqual(original.read_bytes(), b"after")
        with self.assertRaisesRegex(ValueError, "recover"):
            Project(self.project, stage)
        command = ["recover", "--target", str(self.project)]
        before = files(self.project)
        self.assertIn("[DRY RUN]", self.execute(INSTALL, *command))
        self.assertEqual(files(self.project), before)
        self.write("c.md", "personal")
        self.assertIn("[CONFLICT]", self.execute(INSTALL, *command, "--apply", ok=False))
        self.assertEqual(original.read_bytes(), b"after")
        self.write("c.md", "new")
        with writer(self.project):
            self.assertIn("in progress", self.execute(INSTALL, *command, "--apply", ok=False))
        self.write(".ai/agent.py", (TEMPLATE / "ai/agent.py").read_text(encoding="utf-8"))
        self.write(".ai/scripts/project_files.py", (TEMPLATE / "ai/scripts/project_files.py").read_text(encoding="utf-8"))
        self.assertIn("recover", self.cli("sync", ok=False))
        self.assertIn("Restored", self.cli("recover", "--apply"))
        self.assertEqual(original.read_bytes(), b"original")
        self.assertEqual(original.stat().st_mode, original_mode)
        self.assertEqual((self.project / "b.md").read_bytes(), b"retiring")
        self.assertFalse((self.project / "c.md").exists())
        self.assertFalse((self.project / JOURNAL).exists())

    def test_failed_write_rolls_back_immediately(self) -> None:
        import project_files as f

        original = self.write("a.md", "before")
        project = f.Project(self.project, self.base / "stage")
        project.put("a.md", b"after")
        project.put("b.md", b"fail")
        real = f.atomic

        def fail(path: Path, data: bytes, mode: int) -> None:
            if path.name == "b.md":
                raise OSError("no space")
            real(path, data, mode)

        with patch.object(f, "atomic", fail), self.assertRaisesRegex(OSError, "no space"):
            project.finish(True)
        self.assertEqual(original.read_bytes(), b"before")
        self.assertFalse((self.project / f.JOURNAL).exists())

    def test_explicit_prune_retires_only_unchanged_managed_outputs(self) -> None:
        self.require_cli()
        self.init("--with-codebuddy", "--apply", "--yes")
        toml = self.write(".codex/config.toml", '# private\nmodel = "mine"\n[mcp_servers.local]\ncommand = "mine"\n')
        mcp = self.write(".mcp.json", '{"mcpServers":{"local":{"command":"mine"}}}')
        skill = self.write(".ai/skills/demo/SKILL.md", "---\nname: demo\ndescription: New skill\n---\n\nTest.\n")
        role = self.write(".ai/subagents/checker.md", "---\nname: checker\ndescription: Check\n---\n\nTest.\n")
        self.write(".ai/mcp.jsonc", '{"mcpServers":{"old":{"command":"one","env":{"MODE":"abc"}}}}')
        self.write(".ai/hooks.jsonc", '{"hooks":{"sessionStart":[{"type":"command","command":"echo old"}]}}')
        self.cli("sync", "--offline", "--prune")
        hooks = (".codex/hooks.json", ".claude/settings.json", ".codebuddy/settings.json")
        for name in hooks:
            settings = json.loads((self.project / name).read_bytes())
            settings["hooks"]["SessionStart"][0]["hooks"].append({"type": "command", "command": "echo private"})
            self.write(name, json.dumps(settings))
        self.write(".ai/hooks.jsonc", '{"hooks":{"sessionStart":[{"type":"command","command":"echo new"}]}}')
        self.write(".ai/mcp.jsonc", '{"mcpServers":{"new":{"command":"two"}}}')
        role.unlink()
        skill.unlink()
        skill.parent.rmdir()
        before = files(self.project)
        self.assertIn("[STALE]", self.cli("preview", "--prune"))
        self.assertEqual(files(self.project), before)
        self.assertIn("[STALE]", self.agent("sync"))
        self.assertIn("[STALE]", self.agent("check", ok=False))
        self.assertIn("old", toml.read_text())
        self.assertIn("old", mcp.read_text())
        for name in hooks:
            self.assertIn(b"echo old", (self.project / name).read_bytes())
        generated = self.project / ".agents/skills/demo/SKILL.md"
        content = generated.read_bytes()
        generated.write_bytes(b"local edit")
        before = files(self.project)
        self.assertIn("CONFLICT", self.cli("sync", "--prune", ok=False))
        self.assertEqual(before, files(self.project))
        generated.write_bytes(content)
        self.cli("sync", "--prune")
        self.agent("check")
        self.assertFalse(generated.exists())
        self.assertFalse((self.project / ".codex/agents/checker.toml").exists())
        self.assertIn("# private", toml.read_text())
        self.assertNotIn("old", toml.read_text())
        self.assertEqual(set(json.loads(mcp.read_bytes())["mcpServers"]), {"local", "new"})
        for name in hooks:
            body = (self.project / name).read_bytes()
            self.assertNotIn(b"echo old", body)
            self.assertEqual(body.count(b"echo private"), 1)
            self.assertEqual(body.count(b"echo new"), 1)
        self.write(".ai/mcp.jsonc", '{"mcpServers":{}}')
        self.write(".ai/hooks.jsonc", '{"hooks":{}}')
        self.assertIn("[STALE]", self.agent("check", ok=False))
        self.cli("sync", "--prune")
        self.agent("check")
        before = files(self.project)
        self.cli("sync", "--prune")
        self.assertEqual(files(self.project), before)
        self.assertNotIn("new", toml.read_text())
        self.assertIn("mine", toml.read_text())
        for name in hooks:
            self.assertNotIn(b"echo new", (self.project / name).read_bytes())
            self.assertIn(b"echo private", (self.project / name).read_bytes())

    def test_prune_disabled_client_and_private_collisions(self) -> None:
        self.require_cli()
        self.write("CODEBUDDY.md", "# private")
        self.write(".mcp.json", '{"mcpServers":{"mine":{"command":"local"}}}')
        self.init("--apply", "--yes", "--with-codebuddy")
        self.write(".ai/mcp.jsonc", '{"mcpServers":{"mine":{"command":"local"},"other":{"command":"two"}}}')
        self.agent("sync")
        self.write(".ai/mcp.jsonc", '{"mcpServers":{}}')
        self.write("rulesync.jsonc", (TEMPLATE / "rulesync.jsonc").read_text(encoding="utf-8"))
        path = self.project / ".mcp.json"
        old = path.read_bytes()
        path.write_bytes(old.replace(b"two", b"private"))
        before = files(self.project)
        self.assertIn("CONFLICT", self.cli("sync", "--prune", ok=False))
        self.assertEqual(files(self.project), before)
        path.write_bytes(old)
        self.cli("sync", "--prune")
        self.agent("check")
        self.assertEqual(json.loads(path.read_bytes())["mcpServers"], {"mine": {"command": "local"}})
        self.assertEqual((self.project / "CODEBUDDY.md").read_text().strip(), "# private")
        self.assertFalse((self.project / ".codebuddy/skills/digest/SKILL.md").exists())
        self.assertNotIn(b"read_learnings", (self.project / ".codebuddy/settings.json").read_bytes())

    def test_release_requires_current_proof_before_execution(self) -> None:
        self.require_cli()
        self.init("--apply", "--yes")
        if shutil.which("git"):
            subprocess.run(["git", "init", "--quiet"], cwd=self.project, check=True)
        run = ("release", "v2")
        self.cli("workflow", "open", *run)
        for i in range(3):
            self.cli("workflow", "start", *run, f"P{i}")
            if i < 2:
                self.cli("workflow", "complete", *run, f"P{i}")
        config = ".ai/verification.json"
        self.write(config, '{"checks":[{"name":"test","command":["python","-c","exit(3)"]}]}')
        self.cli("verify", "--run", *run, ok=False)
        self.cli("workflow", "complete", *run, "P2", ok=False)
        self.cli("workflow", "skip", *run, "P2", "no", ok=False)
        self.cli("workflow", "start", *run, "P3", ok=False)
        source = self.write("src/app.py", "pass\n")
        check = '{"checks":[{"name":"test","command":["python","src/app.py"]}]}'
        self.write(config, check)
        self.cli("verify", "--run", *run)
        self.write(config, '{"checks":[]}')
        self.assertIn("Stale", self.cli("workflow", "complete", *run, "P2", ok=False))
        self.write(config, check)
        self.cli("workflow", "complete", *run, "P2")
        source.write_bytes(b"raise SystemExit(1)\n")
        self.assertIn("Stale", self.cli("workflow", "start", *run, "P3", ok=False))
        self.agent("verify", ok=False)
        source.write_bytes(b"pass\n")
        self.assertIn("Stale", self.cli("workflow", "start", *run, "P3", ok=False))
        self.cli("verify", "--run", *run)
        self.cli("workflow", "start", *run, "P3")
        self.cli("workflow", "block", *run, "P3", "waiting")
        self.write("src/extra.py", "pass\n")
        self.cli("workflow", "start", *run, "P3", ok=False)
        self.cli("verify", "--run", *run)
        self.cli("workflow", "start", *run, "P3")
        progress = self.project / "docs/ai/progress.md"
        progress.write_bytes(progress.read_bytes() + b"\nHandoff.\n")
        self.assertIn("done complete", self.cli("workflow", "complete", *run, "P3"))

    def test_check_rejects_unusable_routes_and_missing_active_hooks(self) -> None:
        self.require_cli()
        self.init("--apply", "--yes")
        name = ".ai/workflows/release/routing.yaml"
        routing = (self.project / name).read_text(encoding="utf-8")
        for pattern in ("../{task}.workflow.md", "workspace/workflow-runs/fixed.workflow.md",
                        "workspace/workflow-runs/{task}-{task}.workflow.md"):
            self.write(name, routing.replace("workspace/workflow-runs/release-{task}.workflow.md", pattern))
            self.assertIn("state_file_pattern", self.agent("check", ok=False))
            self.assertIn("state_file_pattern", self.cli("workflow", "open", "release", "bad", ok=False))
        self.write(name, routing)
        hook = self.project / ".ai/hooks/read_learnings.py"
        original = hook.read_bytes()
        hook.unlink()
        self.assertIn("read_learnings.py", self.agent("check", ok=False))
        hook.write_bytes(original)
        (self.project / ".ai/hooks/post_conversation.py").unlink()
        self.agent("check")
        self.write(".ai/hooks.jsonc", '{"hooks":{"stop":[{"type":"command",'
                   '"command":"python3 .ai/hooks/post_conversation.py"}]}}')
        self.assertIn("post_conversation.py", self.agent("check", ok=False))

    def test_jsonc_sources_preserve_comments_and_strings_across_update(self) -> None:
        self.require_cli()
        self.init("--apply", "--yes")
        name = "rulesync.jsonc"
        raw = (self.project / name).read_text("utf-8").replace(
            '"targets": ["codexcli", "claudecode"]',
            '// "targets": [ignored]\n  "targets": /* clients */ ["codexcli", "claudecode", /* end */ ]')
        self.write(name, raw)
        hooks = (self.project / ".ai/hooks.jsonc").read_text("utf-8").replace(
            '"command":', '"command": /* launcher */ ')
        self.write(".ai/hooks.jsonc", "// hooks\n" + hooks)
        url = 'https://example.org/v1/*literal*/?q=",}"'
        config = '{"mcpServers": {"demo":{"command":"demo", "args": [' + json.dumps(url) + ',],},}, // end\n}'
        self.write(".ai/mcp.jsonc", config)
        before = files(self.project)
        self.agent("preview")
        self.assertEqual(files(self.project), before)
        self.agent("sync")
        self.agent("check")
        self.init("--with-codebuddy", "--apply", "--yes")
        self.agent("check")
        self.assertEqual((self.project / name).read_text("utf-8"), raw.replace('"claudecode",', '"claudecode", "codebuddy",'))
        for key in (".ai/mcp.jsonc", ".ai/hooks.jsonc"):
            self.assertEqual((self.project / key).read_bytes(), before[key])
        self.assertEqual(json.loads((self.project / ".mcp.json").read_bytes())["mcpServers"]["demo"]["args"], [url])
        self.assertIn(b" -X utf8 ", (self.project / ".codebuddy/settings.json").read_bytes())
        for bad in ('{"hooks": {}, "hooks": {}}', '{"hooks": {} /*'):
            self.write(".ai/hooks.jsonc", bad)
            self.assertIn("hooks.jsonc", self.agent("check", ok=False))
