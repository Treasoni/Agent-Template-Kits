from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from bash_runtime import find_bash

RUN_BASH = find_bash() or "bash"
RUN_PYTHON = sys.executable
HOOK_PYTHON = Path(RUN_PYTHON).name if os.name == "nt" else "python3"


def run(*args: str, cwd: Path = ROOT, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*args],
        cwd=cwd,
        check=check,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


class RefactorRegressionTests(unittest.TestCase):
    def test_windows_bash_resolution_avoids_system32_wsl_launcher(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shell = root / "Portable Git/bin/bash.exe"
            shell.parent.mkdir(parents=True)
            shell.touch()
            binaries = {"bash": str(root / "System32/bash.exe"), "git.exe": str(root / "Portable Git/cmd/git.exe")}
            with patch.object(sys, "platform", "win32"), patch("shutil.which", side_effect=binaries.get), \
                    patch.dict(os.environ, {}, clear=True):
                self.assertEqual(find_bash(), str(shell))
                shell.unlink()
                self.assertIsNone(find_bash())
                binaries["bash"] = str(root / "Other Git/usr/bin/bash.exe")
                self.assertEqual(find_bash(), binaries["bash"])

    def test_ci_runs_python_agent_sync_checks_across_existing_os_matrix(self) -> None:
        workflow = (ROOT / ".github/workflows/validate.yml").read_text(encoding="utf-8")

        for runner in ("ubuntu-latest", "macos-latest", "windows-latest"):
            self.assertIn(runner, workflow)
        self.assertIn('python: ["3.10", "3.x"]', workflow)
        self.assertRegex(workflow, r"actions/checkout@[0-9a-f]{40}")
        self.assertRegex(workflow, r"actions/setup-python@[0-9a-f]{40}")
        self.assertIn("python-version: ${{ matrix.python }}", workflow)
        self.assertIn("shell: pwsh", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("sync --prune --offline", workflow)
        self.assertIn("Invoke-Starter verify --run release R-01", workflow)
        self.assertIn("Invoke-Starter workflow complete release R-01 P3", workflow)
        self.assertIn("$env:RUNNER_TEMP", workflow)
        self.assertIn(".agent-sync/sync_agents.py", workflow)
        self.assertIn("--root $project --apply", workflow)
        self.assertIn(".agent-sync/bootstrap.py", workflow)
        self.assertIn(".agent-sync/validate_portability.py", workflow)
        self.assertIn("bash scripts/validate.sh", workflow)
        self.assertIn("audit-secrets.sh --project --strict", workflow)

    def test_ci_exits_after_every_native_python_failure(self) -> None:
        lines = (ROOT / ".github/workflows/validate.yml").read_text(
            encoding="utf-8"
        ).splitlines()
        python_commands = [
            index
            for index, line in enumerate(lines)
            if line.strip().startswith("python ")
        ]
        guard = "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }"

        self.assertGreater(len(python_commands), 0)
        for index in python_commands:
            self.assertLess(index + 1, len(lines))
            self.assertEqual(
                lines[index + 1].strip(),
                guard,
                f"native failure after {lines[index].strip()!r} could be masked",
            )

    def test_host_local_claude_settings_are_ignored_and_untracked(self) -> None:
        ignored = run(
            "git",
            "check-ignore",
            "--no-index",
            ".claude/settings.local.json",
            check=False,
        )
        tracked = run(
            "git",
            "ls-files",
            "--error-unmatch",
            ".claude/settings.local.json",
            check=False,
        )

        self.assertEqual(ignored.returncode, 0, ignored.stderr + ignored.stdout)
        self.assertNotEqual(tracked.returncode, 0, tracked.stderr + tracked.stdout)

    def test_repository_shared_assets_pass_portability_validation(self) -> None:
        for platform_name in ("windows", "macos", "linux"):
            result = run(
                RUN_PYTHON,
                "skills/multi-agent-sync/scripts/validate_portability.py",
                "--root",
                ".",
                "--platform",
                platform_name,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_mainstream_profiles_install_to_their_declared_layouts(self) -> None:
        profiles = {
            "codebuddy": (".codebuddy/skills", ".codebuddy/rules", ".codebuddy/scripts", "CODEBUDDY.md"),
            "cursor": (".cursor/skills", ".cursor/rules", ".cursor/scripts", "AGENTS.md"),
            "gemini": (".gemini/skills", ".gemini/rules", ".gemini/scripts", "GEMINI.md"),
            "github-copilot": (".github/skills", ".github/instructions", ".github/scripts", ".github/copilot-instructions.md"),
            "cline": (".cline/skills", ".clinerules", ".cline/scripts", "AGENTS.md"),
            "roo-code": (".roo/skills", ".roo/rules", ".roo/scripts", "AGENTS.md"),
            "windsurf": (".windsurf/skills", ".windsurf/rules", ".windsurf/scripts", "AGENTS.md"),
            "opencode": (".opencode/skills", ".opencode/rules", ".opencode/scripts", "AGENTS.md"),
            "qwen-code": (".qwen/skills", ".qwen/rules", ".qwen/scripts", "QWEN.md"),
        }

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for profile, (skills_dir, rules_dir, scripts_dir, entry_file) in profiles.items():
                run(
                    RUN_PYTHON,
                    "templates/self-learning/install.py",
                    "--target",
                    str(target),
                    "--profile",
                    profile,
                    "--no-hooks",
                )
                run(
                    RUN_PYTHON,
                    "templates/env/install.py",
                    "--target",
                    str(target),
                    "--profile",
                    profile,
                    "--overwrite",
                )
                self.assertTrue((target / skills_dir / "digest" / "SKILL.md").is_file())
                self.assertTrue((target / rules_dir / "common" / "env.md").is_file())
                self.assertTrue((target / scripts_dir / "check-env-template.sh").is_file())
                self.assertTrue((target / entry_file).is_file())

    def test_unified_installer_detects_and_installs_codebuddy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            (target / ".codebuddy").mkdir()
            (target / "CODEBUDDY.md").write_text("# CodeBuddy\n", encoding="utf-8")

            detection = run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--detect",
            )
            self.assertIn("codebuddy", detection.stdout)
            self.assertIn(".codebuddy", detection.stdout)

            preview = run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--profile",
                "codebuddy",
                "--components",
                "self-learning,env",
            )
            self.assertIn("[DRY RUN]", preview.stdout)
            self.assertFalse((target / ".learnings").exists())

            run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--use-detected",
                "--apply",
                "--yes",
            )
            self.assertTrue((target / ".codebuddy/skills/digest/SKILL.md").is_file())
            self.assertTrue((target / ".codebuddy/rules/common/env.md").is_file())
            self.assertTrue((target / ".codebuddy/rules/common/prompt-cache.md").is_file())
            self.assertTrue((target / ".codebuddy/scripts/todo-state.sh").is_file())
            self.assertTrue((target / ".codebuddy/rules/workflow-routing.md").is_file())
            self.assertTrue((target / ".codebuddy/rules/common/skill-invocation.md").is_file())
            settings = json.loads((target / ".codebuddy/settings.json").read_text(encoding="utf-8"))
            commands = [
                hook["command"]
                for entry in settings["hooks"]["SessionStart"]
                for hook in entry["hooks"]
            ]
            self.assertIn(f"{HOOK_PYTHON} '.codebuddy/hooks/read_learnings.py'", commands)
            self.assertFalse((target / ".agent-sync").exists())

    def test_unified_installer_installs_every_component_for_every_profile(self) -> None:
        """Every profile gets all callable skills and their declared support files."""
        for profile_path in sorted((ROOT / "profiles").glob("*.yaml")):
            values = {}
            for raw_line in profile_path.read_text(encoding="utf-8").splitlines():
                if not raw_line or raw_line.startswith("#") or ":" not in raw_line:
                    continue
                key, value = raw_line.split(":", 1)
                values[key.strip()] = value.strip().strip("\"'")

            with self.subTest(profile=values["name"]), tempfile.TemporaryDirectory() as directory:
                target = Path(directory)
                run(
                    RUN_PYTHON,
                    "scripts/install.py",
                    "--target",
                    str(target),
                    "--profile",
                    values["name"],
                    "--components",
                    "self-learning,env,prompt-cache,workflow,registry",
                    "--apply",
                    "--yes",
                )

                skills_dir = target / values["skills_dir"]
                for skill in (
                    "digest",
                    "maintain-learnings",
                    "prompt-cache-optimizer",
                    "workflow-todo-state",
                    "sync-skill-registry",
                ):
                    self.assertTrue((skills_dir / skill / "SKILL.md").is_file())

                self.assertTrue((target / values["prompt_cache_rule"]).is_file())
                self.assertTrue((target / values["rules_dir"] / "common" / "env.md").is_file())
                self.assertTrue((target / values["scripts_dir"] / "check-env-template.sh").is_file())
                self.assertTrue((target / values["rules_dir"] / "workflow-routing.md").is_file())

                registry_path = target / values.get(
                    "skill_registry",
                    f'{values["rules_dir"]}/common/skill-invocation.md',
                )
                registry = registry_path.read_text(encoding="utf-8")
                for skill in (
                    "digest",
                    "maintain-learnings",
                    "prompt-cache-optimizer",
                    "workflow-todo-state",
                    "sync-skill-registry",
                ):
                    self.assertIn(skill, registry)

                run(
                    RUN_BASH,
                    str(skills_dir / "prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh"),
                    "--check",
                    "--platform",
                    values["name"],
                    "--target",
                    str(target),
                )
                run(
                    RUN_PYTHON,
                    str(skills_dir / "sync-skill-registry/scripts/sync_skill_registry.py"),
                    "--profile",
                    values["name"],
                    "--root",
                    str(target),
                    "--dry-run",
                )
                run(
                    RUN_BASH,
                    str(skills_dir / "workflow-todo-state/scripts/install.sh"),
                    str(target),
                    "--profile",
                    values["name"],
                    "--init-layout",
                    "--update-agents",
                )

    def test_mainstream_profiles_are_available_to_registry_and_shell_installers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            run(
                RUN_PYTHON,
                "templates/self-learning/install.py",
                "--target",
                str(target),
                "--profile",
                "github-copilot",
                "--no-hooks",
            )
            run(
                RUN_PYTHON,
                "skills/sync-skill-registry/scripts/sync_skill_registry.py",
                "--profile",
                "github-copilot",
                "--root",
                str(target),
                "--create",
            )
            self.assertTrue((target / ".github/instructions/common/skill-invocation.md").is_file())

            run(
                RUN_BASH,
                "templates/cache/prompt-cache-bootstrap.sh",
                "--apply",
                "--platform",
                "github-copilot",
                "--target",
                str(target),
            )
            self.assertTrue((target / ".github/instructions/common/prompt-cache.md").is_file())

            run(
                RUN_BASH,
                "skills/workflow-todo-state/scripts/install.sh",
                str(target),
                "--profile",
                "cline",
                "--with-skill",
                "--init-layout",
                "--update-agents",
            )
            self.assertTrue((target / ".cline/skills/workflow-todo-state/SKILL.md").is_file())
            self.assertTrue((target / ".clinerules/workflow-routing.md").is_file())
            self.assertTrue((target / ".cline/scripts/sync-workflow-routing.sh").is_file())

    def test_self_learning_overwrite_preserves_records_and_custom_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            (target / ".learnings").mkdir()
            learning = target / ".learnings/LEARNINGS.md"
            learning.write_text("# User learning\n\nvaluable record\n", encoding="utf-8")
            config = target / ".codex/hooks.json"
            config.parent.mkdir()
            config.write_text(
                json.dumps(
                    {
                        "custom": {"keep": True},
                        "hooks": {
                            "SessionStart": [
                                {
                                    "matcher": "",
                                    "hooks": [{"type": "command", "command": "keep-me"}],
                                }
                            ]
                        },
                    }
                ),
                encoding="utf-8",
            )

            run(
                RUN_PYTHON,
                "templates/self-learning/install.py",
                "--target",
                str(target),
                "--profile",
                "codex",
                "--overwrite",
            )

            self.assertIn("valuable record", learning.read_text(encoding="utf-8"))
            merged = json.loads(config.read_text(encoding="utf-8"))
            self.assertEqual(merged["custom"], {"keep": True})
            commands = [
                hook["command"]
                for entry in merged["hooks"]["SessionStart"]
                for hook in entry["hooks"]
            ]
            self.assertIn("keep-me", commands)
            self.assertIn(f"{HOOK_PYTHON} '.codex/hooks/read_learnings.py'", commands)
            self.assertNotIn(str(target), config.read_text(encoding="utf-8"))

    def test_env_profiles_can_share_one_entry_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            run(
                RUN_PYTHON,
                "templates/env/install.py",
                "--target",
                str(target),
                "--profile",
                "codex",
                "--profile",
                "generic",
                "--overwrite",
            )
            entry = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("<!-- env-template:codex:begin -->", entry)
            self.assertIn("<!-- env-template:generic:begin -->", entry)
            self.assertIn(".codex/rules/common/env.md", entry)
            self.assertIn(".agent/rules/common/env.md", entry)

    def test_self_learning_accepts_a_profile_file_without_adding_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            profile = target / "custom.yaml"
            profile.write_text(
                "name: custom\n"
                "skills_dir: .custom/skills\n"
                "hooks_dir: .custom/hooks\n"
                "entry_file: INSTRUCTIONS.md\n",
                encoding="utf-8",
            )
            run(
                RUN_PYTHON,
                "templates/self-learning/install.py",
                "--target",
                str(target),
                "--profile-file",
                str(profile),
            )
            self.assertTrue((target / ".custom/skills/digest/SKILL.md").is_file())
            self.assertFalse((target / ".agents").exists())
            self.assertFalse((target / ".claude").exists())

    def test_template_installers_keep_standalone_profile_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            sandbox = Path(directory)
            self_learning = sandbox / "self-learning"
            env_template = sandbox / "env"
            shutil.copytree(ROOT / "templates/self-learning", self_learning)
            shutil.copytree(ROOT / "templates/env", env_template)
            target = sandbox / "target"
            target.mkdir()

            run(
                RUN_PYTHON,
                str(self_learning / "install.py"),
                "--target",
                str(target),
                "--profile",
                "generic",
            )
            run(
                RUN_PYTHON,
                str(env_template / "install.py"),
                "--target",
                str(target),
                "--profile",
                "generic",
            )
            self.assertTrue((target / ".agent/skills/digest/SKILL.md").is_file())
            self.assertTrue((target / ".agent/rules/common/env.md").is_file())

    def test_workflow_install_is_idempotent_after_rendering(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            command = (
                RUN_BASH,
                "skills/workflow-todo-state/scripts/install.sh",
                directory,
                "--profile",
                "generic",
                "--with-skill",
                "--init-layout",
                "--update-agents",
            )
            run(*command)
            run(*command)

    def test_workflow_codex_profile_separates_skills_and_rules(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run(
                RUN_BASH,
                "skills/workflow-todo-state/scripts/install.sh",
                directory,
                "--profile",
                "codex",
                "--with-skill",
                "--init-layout",
                "--update-agents",
            )
            target = Path(directory)
            self.assertTrue((target / ".agents/skills/workflow-todo-state/SKILL.md").is_file())
            self.assertTrue((target / ".codex/rules/workflow-routing.md").is_file())
            self.assertFalse((target / ".codex/skills").exists())

    def test_completed_workflow_phase_is_terminal(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.md"
            shutil.copy2(
                ROOT / "skills/workflow-todo-state/references/basic-state-template.md",
                state,
            )
            script = "skills/workflow-todo-state/scripts/todo-state.sh"
            run(RUN_BASH, script, str(state), "start", "P0")
            run(RUN_BASH, script, str(state), "complete", "P0")
            result = run(RUN_BASH, script, str(state), "block", "P0", "late", check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("cannot block completed", result.stderr)
            self.assertIn("> [P0] ✅ 已完成", state.read_text(encoding="utf-8"))

    def test_final_workflow_phase_requires_a_quality_gate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.md"
            shutil.copy2(
                ROOT / "skills/workflow-todo-state/references/basic-state-template.md",
                state,
            )
            script = "skills/workflow-todo-state/scripts/todo-state.sh"
            for phase in ("P0", "P1"):
                run(RUN_BASH, script, str(state), "start", phase)
                run(RUN_BASH, script, str(state), "complete", phase)
            run(RUN_BASH, script, str(state), "start", "P2")

            rejected = run(RUN_BASH, script, str(state), "complete", "P2", check=False)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("final phase requires quality_gate", rejected.stderr)

            text = state.read_text(encoding="utf-8").replace(
                "quality_gate: pending",
                "quality_gate: passed",
            )
            # Simulate editing an LF run in a Windows editor on every runner.
            state.write_text(text, encoding="utf-8", newline="\r\n")
            completed = run(RUN_BASH, script, str(state), "complete", "P2", check=False)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn(b"current_status: complete\r\n", state.read_bytes())

    def test_workflow_updates_external_state_with_spaces_and_exception_rows(self) -> None:
        with tempfile.TemporaryDirectory(prefix="workflow state ") as directory:
            state = Path(directory) / "task 01.md"
            source = ROOT / "skills/workflow-todo-state/references/basic-state-template.md"
            state.write_bytes(source.read_bytes())
            cmd = (RUN_BASH, "skills/workflow-todo-state/scripts/todo-state.sh", str(state))
            for args in (("start", "P0"), ("block", "P0", "waiting for review"),
                         ("start", "P0"), ("complete", "P0"), ("skip", "P1", "already covered")):
                completed = run(*cmd, *args, check=False)
                self.assertEqual(completed.returncode, 0, completed.stderr)
            content = state.read_text(encoding="utf-8")
            self.assertIn("waiting for review", content)
            self.assertIn("already covered", content)
            self.assertIn("current_phase: P2", content)
            self.assertEqual(list(state.parent.iterdir()), [state])

    def test_crlf_workflow_preserves_line_endings_and_gate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.md"
            source = ROOT / "skills/workflow-todo-state/references/basic-state-template.md"
            state.write_bytes(source.read_text(encoding="utf-8").replace("\n", "\r\n").encode())
            script = (RUN_BASH, "skills/workflow-todo-state/scripts/todo-state.sh", str(state))
            for phase in ("P0", "P1"):
                run(*script, "start", phase)
                self.assertIn(b"current_status: in_progress\r\n", state.read_bytes())
                run(*script, "complete", phase)
            run(*script, "start", "P2")
            before = state.read_bytes()
            rejected = run(*script, "complete", "P2", check=False)
            self.assertIn("final phase requires quality_gate", rejected.stderr)
            self.assertEqual(state.read_bytes(), before)
            state.write_bytes(before.replace(b"quality_gate: pending", b"quality_gate: passed"))
            run(*script, "complete", "P2")
            body = state.read_bytes()
            self.assertIn(b"current_status: complete\r\n", body)
            self.assertNotIn(b"\n", body.replace(b"\r\n", b""))
            self.assertEqual(body.count(b"current_status:"), 1)

    def test_registry_removes_only_previously_managed_skills(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            skills = target / ".agent/skills/demo"
            skills.mkdir(parents=True)
            (skills / "SKILL.md").write_text(
                "---\nname: demo\ndescription: Demo skill\ncategory: Tools\n---\n# Demo\n",
                encoding="utf-8",
            )
            registry = target / ".agent/rules/common/skill-invocation.md"
            registry.parent.mkdir(parents=True)
            registry.write_text(
                "# Skill Invocation\n\n"
                "## 技能列表\n\n"
                "#### External\n\n"
                "| 技能 | 触发场景 | 关键触发词 |\n"
                "|---|---|---|\n"
                "| `external` | Manual | manual |\n\n"
                "### 1. 分析意图\n\nKeep.\n",
                encoding="utf-8",
            )
            command = (
                RUN_PYTHON,
                "skills/sync-skill-registry/scripts/sync_skill_registry.py",
                "--profile",
                "generic",
                "--root",
                str(target),
            )
            run(*command)
            (skills / "SKILL.md").unlink()
            run(*command)

            text = registry.read_text(encoding="utf-8")
            self.assertNotIn("`demo`", text)
            self.assertIn("`external`", text)
            self.assertIn("<!-- skill-registry:managed [] -->", text)

    def test_runtime_skill_sources_and_strict_env_template_are_current(self) -> None:
        run(RUN_PYTHON, "scripts/sync-runtime-skills.py", "--validate")
        result = run(RUN_BASH, ".codex/scripts/check-env-template.sh", "--strict")
        self.assertIn("Env template check passed.", result.stdout)

    def test_runtime_skill_bootstrap_reconciles_only_managed_skills(self) -> None:
        with tempfile.TemporaryDirectory() as source_directory, tempfile.TemporaryDirectory() as target_directory:
            source = Path(source_directory)
            target = Path(target_directory)
            shutil.copytree(ROOT / "profiles", source / "profiles")
            (source / "skills").mkdir()
            for name in ("alpha", "beta"):
                skill = source / "skills" / name
                (skill / "agents").mkdir(parents=True)
                (skill / "SKILL.md").write_text(f"# {name}\n", encoding="utf-8")
                (skill / "agents/openai.yaml").write_text("interface:\n  display_name: Test\n", encoding="utf-8")
            (source / "skills-lock.json").write_text(
                json.dumps({"version": 2, "sources": {}, "skills": {}}) + "\n",
                encoding="utf-8",
            )
            (source / "agent-sync.json").write_text(json.dumps({
                "version": 2, "targets": ["codex", "claude"],
                "assets": [{"id": f"skill:{name}", "scope": "skills", "source": f"skills/{name}",
                            "destination": name, "mode": "copy"} for name in ("alpha", "beta")],
            }))
            command = (
                RUN_PYTHON,
                "scripts/sync-runtime-skills.py",
                "--source-root",
                str(source),
                "--root",
                str(target),
                "--profile",
                "codex",
                "--profile",
                "claude",
            )
            run(*command, "--apply")

            self.assertTrue((target / ".agents/skills/alpha/agents/openai.yaml").is_file())
            self.assertFalse((target / ".claude/skills/alpha/agents").exists())
            manual = target / ".agents/skills/manual/SKILL.md"
            manual.parent.mkdir(parents=True)
            manual.write_text("# Manual\n", encoding="utf-8")
            stale_file = target / ".agents/skills/alpha/stale.txt"
            stale_file.write_text("stale\n", encoding="utf-8")

            drift = run(*command, "--check", check=False)
            self.assertEqual(drift.returncode, 0)
            run(*command, "--apply")
            self.assertTrue(stale_file.exists())

            shutil.rmtree(source / "skills/beta")
            manifest = json.loads((source / "agent-sync.json").read_text())
            manifest["assets"] = [a for a in manifest["assets"] if a["id"] != "skill:beta"]
            (source / "agent-sync.json").write_text(json.dumps(manifest))
            pending = run(*command, "--apply", check=False)
            self.assertEqual(pending.returncode, 1)
            self.assertTrue((target / ".agents/skills/beta/SKILL.md").exists())
            run(*command, "--apply", "--prune")
            self.assertFalse((target / ".agents/skills/beta/SKILL.md").exists())
            self.assertFalse((target / ".claude/skills/beta/SKILL.md").exists())
            self.assertTrue(manual.is_file())

    def test_agent_runtime_workflow_installer_uses_all_profile_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run(
                RUN_BASH,
                "skills/workflow-todo-state/scripts/install.sh",
                directory,
                "--profile",
                "codebuddy",
                "--with-skill",
                "--init-layout",
                "--update-agents",
            )
            target = Path(directory)
            self.assertTrue((target / ".codebuddy/skills/workflow-todo-state/SKILL.md").is_file())
            self.assertTrue((target / ".codebuddy/rules/workflow-routing.md").is_file())

    def test_unified_installer_supports_optional_platform_components(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--profile",
                "codex",
                "--components",
                "manifest-platform",
                "--apply",
                "--yes",
            )
            self.assertTrue((target / ".agents/skills/manifest-platform/SKILL.md").is_file())
            run(RUN_PYTHON, str(target / ".codex/platform/manifest-registry.py"), "--root", str(target), "validate")

            run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--profile",
                "codex",
                "--components",
                "multi-agent-sync",
                "--apply",
                "--yes",
            )
            runtime = target / ".agent-sync/sync_agents.py"
            self.assertTrue(runtime.is_file())
            state = json.loads((target / ".agent-template-kits/install-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["profiles"], ["codex"])
            self.assertIn("manifest-platform", state["components"])
            self.assertIn("multi-agent-sync", state["components"])
            drift = run(RUN_PYTHON, str(runtime), "--root", str(target), "--check", "--scope", "skills", check=False)
            # Installation seeds an empty manifest; runtime files are not promoted to source.
            self.assertEqual(drift.returncode, 0, drift.stderr)
            manifest = json.loads((target / "agent-sync.json").read_text())
            self.assertEqual(manifest["assets"], [])
            self.assertTrue((target / "profiles/codex.yaml").exists())
            run(RUN_PYTHON, str(runtime), "--root", str(target), "--apply", "--scope", "skills")
            run(RUN_PYTHON, str(runtime), "--root", str(target), "--check", "--scope", "skills")

    def test_unified_installer_update_detects_modified_managed_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--profile",
                "generic",
                "--components",
                "env",
                "--apply",
                "--yes",
            )
            state = json.loads((target / ".agent-template-kits/install-state.json").read_text(encoding="utf-8"))
            rule = target / ".agent/rules/common/env.md"
            self.assertIn(".agent/rules/common/env.md", state["managed_files"])
            rule.write_text("# User customization\n", encoding="utf-8")

            result = run(
                RUN_PYTHON,
                "scripts/install.py",
                "update",
                "--target",
                str(target),
                check=False,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("[CONFLICT] .agent/rules/common/env.md", result.stdout)
            self.assertEqual(rule.read_text(encoding="utf-8"), "# User customization\n")

    def test_unified_installer_update_accepts_and_backs_up_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--profile",
                "generic",
                "--components",
                "env",
                "--apply",
                "--yes",
            )
            rule = target / ".agent/rules/common/env.md"
            expected = rule.read_text(encoding="utf-8")
            rule.write_text("# User customization\n", encoding="utf-8")

            result = run(
                RUN_PYTHON,
                "scripts/install.py",
                "update",
                "--target",
                str(target),
                "--accept",
                ".agent/rules/common/env.md",
                "--apply",
                "--yes",
            )

            self.assertIn("[BACKUP] .agent/rules/common/env.md", result.stdout)
            self.assertEqual(rule.read_text(encoding="utf-8"), expected)
            backups = list((target / ".agent-template-kits/backups").glob("*/.agent/rules/common/env.md"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), "# User customization\n")

    def test_legacy_update_ignores_unrelated_dependency_links(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            run(RUN_PYTHON, "scripts/install.py", "--target", str(target), "--profile", "generic",
                "--components", "registry", "--apply", "--yes")
            tool = target / "program"
            tool.write_text("private", encoding="utf-8")
            for name in ("node_modules/.bin/tool", "packages/demo/.venv/bin/python", "src/local-link"):
                link = target / name
                link.parent.mkdir(parents=True, exist_ok=True)
                try:
                    link.symlink_to(tool)
                except OSError as error:
                    self.skipTest(f"symbolic links are unavailable: {error}")
            update = (RUN_PYTHON, "scripts/install.py", "update", "--target", str(target))
            self.assertIn("[DRY RUN]", run(*update).stdout)
            self.assertIn("[OK] Update complete", run(*update, "--apply", "--yes").stdout)
            self.assertEqual(tool.read_bytes(), b"private")
            self.assertTrue((target / "node_modules/.bin/tool").is_symlink())

    def test_unified_installer_update_refuses_symlinked_managed_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--profile",
                "generic",
                "--components",
                "env",
                "--apply",
                "--yes",
            )
            rule = target / ".agent/rules/common/env.md"
            external = target / "outside-project.md"
            external.write_text("# External customization\n", encoding="utf-8")
            rule.unlink()
            try:
                rule.symlink_to(external)
            except OSError as error:
                self.skipTest(f"symbolic links are unavailable: {error}")

            result = run(
                RUN_PYTHON,
                "scripts/install.py",
                "update",
                "--target",
                str(target),
                "--accept",
                ".agent/rules/common/env.md",
                "--apply",
                "--yes",
                check=False,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("[ERROR] update refuses targets containing symbolic links", result.stderr)
            self.assertEqual(external.read_text(encoding="utf-8"), "# External customization\n")

    def test_unified_installer_update_keeps_profile_component_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--profile",
                "generic",
                "--components",
                "env",
                "--apply",
                "--yes",
            )
            run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--profile",
                "codex",
                "--components",
                "workflow",
                "--apply",
                "--yes",
            )

            state = json.loads((target / ".agent-template-kits/install-state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["profile_components"], {"generic": ["env"], "codex": ["workflow"]})
            run(
                RUN_PYTHON,
                "scripts/install.py",
                "update",
                "--target",
                str(target),
                "--apply",
                "--yes",
            )

            self.assertTrue((target / ".agent/rules/common/env.md").is_file())
            self.assertTrue((target / ".codex/rules/workflow-routing.md").is_file())
            self.assertFalse((target / ".codex/rules/common/env.md").exists())
            self.assertFalse((target / ".agent/rules/workflow-routing.md").exists())

    def test_unified_installer_update_protects_user_bak_named_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            run(
                RUN_PYTHON,
                "scripts/install.py",
                "--target",
                str(target),
                "--profile",
                "generic",
                "--components",
                "self-learning",
                "--apply",
                "--yes",
            )
            user_file = target / ".agent/skills/digest/user.bak.md"
            user_file.write_text("# User notes\n", encoding="utf-8")

            result = run(
                RUN_PYTHON,
                "scripts/install.py",
                "update",
                "--target",
                str(target),
                check=False,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("[CONFLICT] .agent/skills/digest/user.bak.md", result.stdout)
            self.assertEqual(user_file.read_text(encoding="utf-8"), "# User notes\n")

    def test_prompt_cache_overwrite_is_explicit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            command = (
                RUN_BASH,
                "skills/prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh",
                "--apply",
                "--platform",
                "generic",
                "--with-skill",
                "--target",
                str(target),
            )
            run(*command)
            rule = target / ".agent/rules/common/prompt-cache.md"
            rule.write_text("# User prompt-cache customization\n", encoding="utf-8")

            run(*command)
            self.assertEqual(rule.read_text(encoding="utf-8"), "# User prompt-cache customization\n")

            run(*command, "--overwrite")
            self.assertNotEqual(rule.read_text(encoding="utf-8"), "# User prompt-cache customization\n")
            self.assertIn("# Prompt Cache Rules", rule.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
