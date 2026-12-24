from __future__ import annotations

import importlib.util
import json
import platform
import shutil
import os
from unittest.mock import patch
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "skills/multi-agent-sync/scripts"
PACKAGE = ROOT / "skills/multi-agent-sync"
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))


def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, RUNTIME / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class MultiAgentSyncTests(unittest.TestCase):
    def test_runtime_skill_sources_include_canonical_multi_agent_sync(self):
        registry = load_module(
            "runtime_skill_sync",
            "../../../scripts/sync-runtime-skills.py",
        )

        sources = registry.canonical_skills(ROOT)

        self.assertIn("multi-agent-sync", sources)
        self.assertEqual(sources["multi-agent-sync"].path, PACKAGE)
        self.assertEqual(sources["multi-agent-sync"].origin, "canonical")
        self.assertIn("digest", sources)
        self.assertIn("maintain-learnings", sources)

    def test_validator_reports_absolute_path_shell_hook_and_crlf(self):
        validator = load_module("validate_portability", "validate_portability.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hook = root / ".codex/hooks/demo.py"
            hook.parent.mkdir(parents=True)
            hook.write_bytes(b"#!/usr/bin/env bash\r\nopen /Users/alice/file\r\n")

            findings = validator.validate_tree(root, "windows")

        self.assertTrue(any("absolute-path" in finding for finding in findings))
        self.assertTrue(any("shell-hook" in finding for finding in findings))
        self.assertTrue(any("crlf" in finding for finding in findings))

    def test_validator_reports_shell_shebang_and_windows_drive_path(self):
        validator = load_module("validate_portability", "validate_portability.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hook = root / ".codebuddy/hooks/demo.py"
            hook.parent.mkdir(parents=True)
            hook.write_text("#!/bin/sh\nC:\\Users\\alice\\demo.py\n", encoding="utf-8")

            findings = validator.validate_tree(root, "linux")

        self.assertIn(".codebuddy/hooks/demo.py: absolute-path", findings)
        self.assertIn(".codebuddy/hooks/demo.py: shell-hook", findings)

    def test_validator_reports_powershell_and_pwsh_commands_and_shebangs(self):
        validator = load_module("validate_portability", "validate_portability.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            command_hook = root / ".codex/hooks/command.py"
            shebang_hook = root / ".codex/hooks/shebang.py"
            pwsh_command_hook = root / ".codex/hooks/pwsh-command.py"
            pwsh_shebang_hook = root / ".codex/hooks/pwsh-shebang.py"
            command_hook.parent.mkdir(parents=True)
            command_hook.write_text("powershell.exe -File demo.ps1\n", encoding="utf-8")
            shebang_hook.write_text("#!/usr/bin/powershell.exe\n", encoding="utf-8")
            pwsh_command_hook.write_text("pwsh -File demo.ps1\n", encoding="utf-8")
            pwsh_shebang_hook.write_text("#!/usr/bin/pwsh.exe\n", encoding="utf-8")

            findings = validator.validate_tree(root, "windows")

        self.assertIn(".codex/hooks/command.py: shell-hook", findings)
        self.assertIn(".codex/hooks/shebang.py: shell-hook", findings)
        self.assertIn(".codex/hooks/pwsh-command.py: shell-hook", findings)
        self.assertIn(".codex/hooks/pwsh-shebang.py: shell-hook", findings)

    def test_validator_ignores_binary_skill_assets(self):
        validator = load_module("validate_portability_binary", "validate_portability.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / ".agents/skills/demo/assets/example.png"
            image.parent.mkdir(parents=True)
            image.write_bytes(
                b"\x89PNG\r\n\x1a\n/Users/alice/project pwsh.exe C:\\Users\\alice"
            )

            findings = validator.validate_tree(root, "windows")

        self.assertEqual(findings, [])

    def test_validator_scans_toml_text_files(self):
        validator = load_module("validate_portability_toml", "validate_portability.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / ".codex/rules/shared.toml"
            config.parent.mkdir(parents=True)
            config.write_bytes(b'project = "/Users/alice/project"\r\n')

            findings = validator.validate_tree(root, "linux")

        self.assertEqual(
            findings,
            [
                ".codex/rules/shared.toml: crlf",
                ".codex/rules/shared.toml: absolute-path",
            ],
        )

    def test_validator_reports_invalid_utf8_in_recognized_text(self):
        validator = load_module("validate_portability_encoding", "validate_portability.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / ".codex/scripts/shared.py"
            script.parent.mkdir(parents=True)
            script.write_bytes(b"print('ok')\n\xff")

            findings = validator.validate_tree(root, "macos")

        self.assertEqual(findings, [".codex/scripts/shared.py: invalid-utf8"])

    def test_validator_accepts_portable_sources_on_all_platforms_and_skips_local_outputs(self):
        validator = load_module("validate_portability", "validate_portability.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hook = root / ".codex/hooks/demo.py"
            hook.parent.mkdir(parents=True)
            hook.write_text("#!/usr/bin/env python3\nprint('ok')\n", encoding="utf-8", newline="\n")

            generated_config = root / ".codex/hooks.json"
            generated_config.write_bytes(b'{"command": "C:\\\\Users\\\\alice\\\\python.exe"}\r\n')
            local_state = root / ".agent-sync/local/host.json"
            local_state.parent.mkdir(parents=True)
            local_state.write_bytes(b'{"python": "/Users/alice/python"}\r\n')

            for platform_name in ("windows", "macos", "linux"):
                self.assertEqual(validator.validate_tree(root, platform_name), [])
                checked = subprocess.run(
                    [
                        sys.executable,
                        str(RUNTIME / "validate_portability.py"),
                        "--root",
                        str(root),
                        "--platform",
                        platform_name,
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(checked.returncode, 0, checked.stderr + checked.stdout)
                self.assertIn("[OK]", checked.stdout)

    def test_validator_skips_its_packaged_copies_but_scans_adjacent_shared_files(self):
        validator = load_module("validate_portability_packaged_copies", "validate_portability.py")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            packaged_validator = (
                root
                / ".agents/skills/multi-agent-sync/scripts/validate_portability.py"
            )
            adjacent_script = packaged_validator.with_name("shared_check.py")
            installed_validator = root / ".agent-sync/validate_portability.py"
            local_settings = root / ".claude/settings.local.json"
            shared_settings = root / ".claude/settings.shared.json"
            for path in (
                packaged_validator,
                adjacent_script,
                installed_validator,
                local_settings,
                shared_settings,
            ):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("path = '/Users/alice/project'\n", encoding="utf-8", newline="\n")

            findings = validator.validate_tree(root, "macos")

        self.assertEqual(
            findings,
            [
                ".agents/skills/multi-agent-sync/scripts/shared_check.py: absolute-path",
                ".claude/settings.shared.json: absolute-path",
            ],
        )

    def test_validator_cli_returns_one_for_invalid_source_on_each_platform(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hook = root / ".claude/hooks/demo.py"
            hook.parent.mkdir(parents=True)
            hook.write_text("powershell -File demo.ps1\n", encoding="utf-8")

            for platform_name in ("windows", "macos", "linux"):
                checked = subprocess.run(
                    [
                        sys.executable,
                        str(RUNTIME / "validate_portability.py"),
                        "--root",
                        str(root),
                        "--platform",
                        platform_name,
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                )

                self.assertEqual(checked.returncode, 1, checked.stderr + checked.stdout)
                self.assertIn(".claude/hooks/demo.py", checked.stdout)
                self.assertIn("shell-hook", checked.stdout)



def seed_project(root: Path, targets=None):
    targets = targets or ['codex', 'claude', 'codebuddy']
    shutil.copytree(ROOT / 'profiles', root / 'profiles', dirs_exist_ok=True)
    files = {
        'skills/demo/SKILL.md': b'Compare AGENTS.md with CLAUDE.md; .codex/rules stays literal.\n',
        'skills/demo/assets/icon.png': b'\x89PNG\r\n\x00\xff',
        'skills/demo/agents/openai.yaml': b'interface:\n  display_name: Demo\n',
        'skills/demo/references/agents/example.txt': b'nested agents directory stays\n',
        'templates/shared/rule.md': b'Read {{entry_file}} and {{skills_dir}}.\n',
        'templates/shared/instructions.md': b'Load {{rules_dir}}/shared.md.\n',
        'templates/shared/hook.py': b'print("hook-ok")\n',
        'templates/shared/check.py': b'print(".codex/scripts and .claude/scripts")\n',
        'templates/shared/workflow.md': b'Use {{agent_dir}}/workflows.\n',
        'templates/shared/mcp.json': b'{"mcpServers":{"demo":{"command":"fixture-server","args":["--local"]}}}\n',
        'skills-lock.json': b'{"version":2,"sources":{},"skills":{}}\n',
    }
    for path, data in files.items():
        p = root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    manifest = {'version': 2, 'targets': targets, 'assets': [
        dict(id='skill:demo', scope='skills', source='skills/demo', destination='demo', mode='copy'),
        dict(id='rules', scope='rules', source='templates/shared/rule.md', destination='shared.md', mode='template'),
        dict(id='instructions', scope='rules', source='templates/shared/instructions.md', mode='block'),
        dict(id='hook', scope='hooks', source='templates/shared/hook.py', destination='hook.py', mode='copy', event='SessionStart'),
        dict(id='script', scope='scripts', source='templates/shared/check.py', destination='check.py', mode='copy'),
        dict(id='workflow', scope='workflows', source='templates/shared/workflow.md', destination='shared/workflow.md', mode='template'),
        dict(id='mcp', scope='mcp', source='templates/shared/mcp.json', mode='mcp'),
    ]}
    (root / 'agent-sync.json').write_text(json.dumps(manifest))
    return manifest


def run_sync(root: Path, *arguments: str, script: str = 'sync_agents.py'):
    return subprocess.run([sys.executable, str(RUNTIME / script), '--root', str(root), *arguments], capture_output=True, text=True)


def contents(root: Path):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}


class SharedSourceSyncTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.manifest = seed_project(self.root)

    def save_manifest(self):
        (self.root / 'agent-sync.json').write_text(json.dumps(self.manifest))

    def apply(self, *args):
        result = run_sync(self.root, '--apply', *args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def test_six_scopes_apply_check_and_repeated_apply_are_identical(self):
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--check').returncode, 1)
        self.assertEqual(contents(self.root), before)
        self.apply()
        self.assertEqual(run_sync(self.root, '--check').returncode, 0)
        after = contents(self.root)
        self.apply()
        self.assertEqual(after, contents(self.root))
        for agent in ('codex', 'claude', 'codebuddy'):
            self.assertTrue((self.root / f'.{agent}/rules/shared.md').is_file())
            self.assertTrue((self.root / f'.{agent}/workflows/shared/workflow.md').is_file())

    def test_plain_text_binary_and_metadata_are_preserved(self):
        self.apply('--scope', 'skills')
        original = self.root / 'skills/demo'
        for directory in ('.agents', '.claude', '.codebuddy'):
            target = self.root / directory / 'skills/demo'
            self.assertEqual((target / 'SKILL.md').read_bytes(), (original / 'SKILL.md').read_bytes())
            self.assertEqual((target / 'assets/icon.png').read_bytes(), (original / 'assets/icon.png').read_bytes())
            self.assertTrue((target / 'references/agents/example.txt').exists())
        self.assertTrue((self.root / '.agents/skills/demo/agents/openai.yaml').exists())
        self.assertFalse((self.root / '.claude/skills/demo/agents/openai.yaml').exists())

    def test_templates_expand_only_explicit_placeholders_and_reject_unknown(self):
        self.apply('--scope', 'rules')
        self.assertIn('CLAUDE.md and .claude/skills', (self.root / '.claude/rules/shared.md').read_text())
        (self.root / 'templates/shared/rule.md').write_text('{{unknown}}')
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_unowned_different_file_blocks_every_scope_before_writing(self):
        target = self.root / '.claude/rules/shared.md'
        target.parent.mkdir(parents=True)
        target.write_text('my private rule')
        before = contents(self.root)
        result = run_sync(self.root, '--apply')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(contents(self.root), before)

    def test_identical_existing_file_is_adopted_then_managed_update_is_allowed(self):
        target = self.root / '.claude/skills/demo/SKILL.md'
        target.parent.mkdir(parents=True)
        target.write_bytes((self.root / 'skills/demo/SKILL.md').read_bytes())
        self.apply('--scope', 'skills')
        (self.root / 'skills/demo/SKILL.md').write_text('updated shared skill')
        self.apply('--scope', 'skills')
        self.assertEqual(target.read_text(), 'updated shared skill')

    def test_edited_managed_file_is_never_silently_overwritten(self):
        self.apply()
        target = self.root / '.claude/skills/demo/SKILL.md'
        target.write_text('local change')
        (self.root / 'templates/shared/rule.md').write_text('source update')
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_deleted_target_is_a_conflict_not_implicit_restore(self):
        self.apply('--scope', 'skills')
        (self.root / '.claude/skills/demo/SKILL.md').unlink()
        self.assertEqual(run_sync(self.root, '--apply', '--scope', 'skills').returncode, 2)

    def test_prune_is_explicit_and_preserves_unknown_files_inside_skill(self):
        self.apply('--scope', 'skills')
        target = self.root / '.claude/skills/demo'
        (target / 'manual.txt').write_text('keep me')
        (self.root / 'skills/demo/assets/icon.png').rename(self.root / 'skills/demo/assets/new-icon.png')
        self.assertEqual(run_sync(self.root, '--apply', '--scope', 'skills').returncode, 1)
        self.assertTrue((target / 'assets/icon.png').exists())
        self.apply('--scope', 'skills', '--prune')
        self.assertFalse((target / 'assets/icon.png').exists())
        self.assertTrue((target / 'assets/new-icon.png').exists())
        self.assertEqual((target / 'manual.txt').read_text(), 'keep me')
        self.assertEqual(run_sync(self.root, '--check', '--scope', 'skills').returncode, 0)

    def test_prune_edited_old_output_blocks_new_output(self):
        self.apply('--scope', 'skills')
        (self.root / '.claude/skills/demo/SKILL.md').write_text('edited')
        self.manifest['assets'] = [a for a in self.manifest['assets'] if a['scope'] != 'skills']
        self.save_manifest()
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply', '--prune').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_missing_source_is_not_an_empty_tree(self):
        shutil.rmtree(self.root / 'skills/demo')
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_entry_blocks_preserve_platform_specific_prose(self):
        for file in ('AGENTS.md', 'CLAUDE.md', 'CODEBUDDY.md'):
            (self.root / file).write_text(f'{file} independent prefix\n')
        self.apply('--scope', 'rules')
        (self.root / 'CLAUDE.md').write_text((self.root / 'CLAUDE.md').read_text() + '\nIndependent suffix\n')
        (self.root / 'templates/shared/instructions.md').write_text('Updated {{name}} shared instructions')
        self.apply('--scope', 'rules')
        text = (self.root / 'CLAUDE.md').read_text()
        self.assertTrue(text.startswith('CLAUDE.md independent prefix\n'))
        self.assertTrue(text.endswith('\nIndependent suffix\n'))
        self.assertIn('Updated claude shared instructions', text)

    def test_entry_block_survives_crlf_conversion_but_protects_real_edits(self):
        path = self.root / "CLAUDE.md"
        path.write_bytes(b"personal\r\n")
        self.apply("--scope", "rules")
        first = path.read_bytes()
        self.assertNotIn(b"\n", first.replace(b"\r\n", b""))
        path.write_bytes(first.replace(b"\r\n", b"\n"))
        self.apply("--scope", "rules")
        path.write_bytes(first + b"suffix\r\n")
        (self.root / "templates/shared/instructions.md").write_bytes(b"new instructions\n")
        self.apply("--scope", "rules")
        current = path.read_bytes()
        self.assertTrue(current.startswith(b"personal\r\n"))
        self.assertTrue(current.endswith(b"suffix\r\n"))
        self.assertIn(b"\r\nnew instructions\r\n", current)
        path.write_bytes(current.replace(b"new instructions", b"local edit"))
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, "--scope", "rules", "--apply").returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_malformed_shared_block_prevents_all_writes(self):
        (self.root / 'CLAUDE.md').write_text('<!-- agent-sync:instructions:begin -->\nbroken')
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_mcp_preserves_unrelated_values_and_detects_server_edits(self):
        import sync_formats
        (self.root / '.mcp.json').write_text(json.dumps({'other': True, 'mcpServers': {'manual': {'command': 'mine'}}}))
        codex = self.root / '.codex/config.toml'
        codex.parent.mkdir()
        codex.write_text('model = "example"\n[mcp_servers.manual]\ncommand = "mine"\n')
        self.apply('--scope', 'mcp')
        data = json.loads((self.root / '.mcp.json').read_bytes())
        self.assertTrue(data['other'])
        self.assertEqual(data['mcpServers']['manual']['command'], 'mine')
        toml = sync_formats.tomllib.loads(codex.read_text())
        self.assertEqual(toml['model'], 'example')
        self.assertEqual(toml['mcp_servers']['manual']['command'], 'mine')
        data['mcpServers']['demo']['command'] = 'local-edit'
        (self.root / '.mcp.json').write_text(json.dumps(data))
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply', '--scope', 'mcp').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_unowned_mcp_name_collision_is_not_overwritten(self):
        (self.root / '.mcp.json').write_text('{"mcpServers":{"demo":{"command":"mine"}}}')
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply', '--scope', 'mcp').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_shared_physical_mcp_server_rejects_two_different_producers(self):
        self.manifest['assets'][-1]['targets'] = ['claude']
        (self.root / 'templates/shared/mcp2.json').write_text('{"mcpServers":{"demo":{"command":"other"}}}')
        self.manifest['assets'].append(dict(id='second-mcp', scope='mcp', source='templates/shared/mcp2.json', mode='mcp', targets=['codebuddy']))
        self.save_manifest()
        self.assertEqual(run_sync(self.root, '--apply', '--scope', 'mcp').returncode, 2)
        self.assertFalse((self.root / '.mcp.json').exists())

    def test_invalid_late_mcp_configuration_prevents_earlier_file_writes(self):
        (self.root / 'templates/shared/mcp.json').write_text('{"mcpServers":{"bad":{"type":"unsupported"}}}')
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_malformed_existing_toml_prevents_json_writes(self):
        target = self.root / '.codex/config.toml'
        target.parent.mkdir()
        target.write_text('not valid toml = [')
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply', '--scope', 'mcp').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_bootstrap_preserves_unrelated_entries_and_rejects_managed_edit(self):
        self.apply('--scope', 'hooks')
        path = self.root / '.claude/settings.json'
        manual = {'hooks': [{'type': 'command', 'command': 'my-local-command'}]}
        path.write_text(json.dumps({'theme': 'dark', 'hooks': {'SessionStart': [manual]}}))
        for args in [('--check',), ('--apply',), ('--check',)]:
            result = run_sync(self.root, *args, script='bootstrap.py')
            self.assertEqual(result.returncode, 1 if args == ('--check',) and not (self.root / '.codex/hooks.json').exists() else 0, result.stderr)
        data = json.loads(path.read_bytes())
        self.assertEqual(data['theme'], 'dark')
        self.assertEqual(data['hooks']['SessionStart'][0], manual)
        data['hooks']['SessionStart'][1]['hooks'][0]['timeout'] = 999
        path.write_text(json.dumps(data))
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply', script='bootstrap.py').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_bootstrap_missing_script_is_read_only_error(self):
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply', script='bootstrap.py').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_hook_scripts_execute_for_all_existing_adapters(self):
        self.apply('--scope', 'hooks')
        self.assertEqual(run_sync(self.root, '--apply', script='bootstrap.py').returncode, 0)
        for agent in ('codex', 'claude', 'codebuddy'):
            result = subprocess.run([sys.executable, str(self.root / f'.{agent}/hooks/hook.py')], capture_output=True, text=True)
            self.assertEqual(result.stdout.strip(), 'hook-ok')
        # This verifies the script, not discovery/event dispatch by native agents.

    def test_target_selection_does_not_generate_other_targets(self):
        self.apply('--scope', 'skills', '--target', 'claude')
        self.assertTrue((self.root / '.claude/skills/demo/SKILL.md').exists())
        self.assertFalse((self.root / '.agents').exists())

    def test_symlink_in_source_or_destination_is_rejected_before_writes(self):
        for source in (True, False):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as outside:
                path = self.root / ('skills/demo/link' if source else '.claude')
                try:
                    path.symlink_to(outside, target_is_directory=True)
                except OSError:
                    self.skipTest('symlink creation is unavailable on this host')
                before = contents(self.root)
                self.assertEqual(run_sync(self.root, '--apply').returncode, 2)
                self.assertEqual(contents(self.root), before)
                self.assertEqual(list(Path(outside).iterdir()), [])
                path.unlink()

    def test_unsafe_manifest_or_profile_path_prevents_writes(self):
        for value in ('../escape', '/absolute', 'C:/outside', 'a\\b', ''):
            with self.subTest(value=value):
                self.manifest['assets'][0]['destination'] = value
                self.save_manifest()
                before = contents(self.root)
                self.assertEqual(run_sync(self.root, '--apply').returncode, 2)
                self.assertEqual(contents(self.root), before)

    def test_legacy_from_is_read_only_migration(self):
        legacy = self.root / '.agent-sync/agents'
        legacy.mkdir(parents=True)
        for name in ('codex', 'claude'):
            (legacy / f'{name}.yaml').write_text(f'id: {name}\ncanonical: true\ncanonical_scopes: rules\npaths:\n  rules: .{name}/rules\n')
            path = self.root / f'.{name}/rules/shared.md'
            path.parent.mkdir(parents=True)
            path.write_text(name)
        before = contents(self.root)
        result = run_sync(self.root, '--migrate', '--from', 'claude', '--scope', 'rules')
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertTrue(report['candidates']['rules/shared.md'][0]['conflict'])
        self.assertEqual(run_sync(self.root, '--apply', '--from', 'claude', '--scope', 'rules').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_migration_does_not_echo_unknown_profile_values(self):
        legacy = self.root / '.agent-sync/agents'
        legacy.mkdir(parents=True)
        (legacy / 'codex.yaml').write_text('id: codex\nprivate_value: fixture-do-not-echo\n')
        result = run_sync(self.root, '--migrate')
        self.assertEqual(result.returncode, 2)
        self.assertNotIn('fixture-do-not-echo', result.stdout + result.stderr)

    def test_both_entrypoints_use_one_ownership_state(self):
        command = [sys.executable, str(ROOT / 'scripts/sync-runtime-skills.py'), '--source-root', str(self.root), '--root', str(self.root), '--profile', 'codex', '--profile', 'claude']
        result = subprocess.run([*command, '--apply'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.apply('--scope', 'skills')
        after = contents(self.root)
        result = subprocess.run([*command, '--check'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(after, contents(self.root))
        (self.root / '.claude/skills/demo/manual.txt').write_text('keep')
        (self.root / 'skills/demo/SKILL.md').write_text('shared change')
        self.apply('--scope', 'skills')
        result = subprocess.run([*command, '--apply'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / '.claude/skills/demo/manual.txt').exists())

    def test_standalone_install_is_offline_and_preserves_public_config(self):
        with tempfile.TemporaryDirectory() as package_dir, tempfile.TemporaryDirectory() as project_dir:
            package = Path(package_dir) / 'portable-skill'
            shutil.copytree(PACKAGE, package, ignore=shutil.ignore_patterns('__pycache__'))
            project = Path(project_dir)
            command = [sys.executable, str(package / 'scripts/install.py'), str(project)]
            result = subprocess.run([*command, '--dry-run'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(list(project.iterdir()), [])
            result = subprocess.run([*command, '--apply'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('.agent-sync/', (project / '.gitignore').read_text())
            self.assertIn('.claude/settings.json', (project / '.gitignore').read_text())
            seed_project(project)
            before = (project / 'agent-sync.json').read_bytes()
            result = subprocess.run([*command, '--apply', '--force'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((project / 'agent-sync.json').read_bytes(), before)
            for script in ('sync_agents.py', 'bootstrap.py'):
                command2 = [sys.executable, str(project / '.agent-sync' / script), '--root', str(project)]
                applied = subprocess.run([*command2, '--apply'], capture_output=True, text=True)
                self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                checked = subprocess.run([*command2, '--check'], capture_output=True, text=True)
                self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_profile_bundle_matches_single_public_source(self):
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/sync-agent-profile-bundle.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_portability_checks_declared_sources_instead_of_target_extras(self):
        validator = load_module('validator_shared_sources', 'validate_portability.py')
        target = self.root / '.claude/independent.py'
        target.parent.mkdir()
        target.write_text('path = "/Users/local/something"')
        self.assertEqual(validator.validate_tree(self.root, 'windows'), [])
        (self.root / 'templates/shared/hook.py').write_text('powershell -File demo.ps1')
        self.assertIn('templates/shared/hook.py: shell-hook', validator.validate_tree(self.root, 'windows'))

    def test_failed_write_rolls_back_all_outputs_and_state(self):
        import sync_agents
        import sync_engine
        self.apply('--scope', 'skills')
        (self.root / 'skills/demo/SKILL.md').write_text('changed source')
        plan = sync_agents.synchronize(self.root, ['skills'], False)
        before = contents(self.root)
        original_write = sync_engine.atomic_write
        failed = False
        def fail_once(path, data, mode=0o644):
            nonlocal failed
            if path == self.root / '.claude/skills/demo/SKILL.md' and not failed:
                failed = True
                raise OSError('simulated disk failure')
            original_write(path, data, mode)
        with patch.object(sync_engine, 'atomic_write', side_effect=fail_once):
            with self.assertRaises(OSError):
                plan.execute()
        after = contents(self.root)
        before.pop(sync_engine.JOURNAL)
        after.pop(sync_engine.JOURNAL)
        self.assertEqual(after, before)
        self.assertEqual(json.loads((self.root / sync_engine.JOURNAL).read_bytes())['status'], 'rolled_back')

    def test_interrupted_transaction_recovers_and_rejects_post_crash_edits(self):
        import sync_agents
        import sync_engine
        self.apply('--scope', 'skills')
        old = (self.root / '.agents/skills/demo/SKILL.md').read_bytes()
        (self.root / 'skills/demo/SKILL.md').write_text('new')
        plan = sync_agents.synchronize(self.root, ['skills'], False)
        original = sync_engine.atomic_write
        def crash(path, data, mode=0o644):
            if path == self.root / '.claude/skills/demo/SKILL.md':
                raise RuntimeError('simulated interruption')
            original(path, data, mode)
        with patch.object(sync_engine, 'atomic_write', side_effect=crash):
            with self.assertRaises(RuntimeError):
                plan.execute()
        self.assertEqual(run_sync(self.root, '--apply', '--scope', 'skills').returncode, 2)
        changed = self.root / '.agents/skills/demo/SKILL.md'
        changed.write_text('post-crash user edit')
        self.assertEqual(run_sync(self.root, '--recover').returncode, 2)
        self.assertEqual(changed.read_text(), 'post-crash user edit')
        changed.write_text('new')
        self.assertEqual(run_sync(self.root, '--recover').returncode, 0)
        self.assertEqual(changed.read_bytes(), old)

    def test_change_after_planning_is_detected_before_writes(self):
        import sync_agents
        plan = sync_agents.synchronize(self.root, ['rules'], False)
        (self.root / 'CLAUDE.md').write_text('created during preview')
        before = contents(self.root)
        with self.assertRaisesRegex(ValueError, 'changed since preview'):
            plan.execute()
        after = contents(self.root)
        self.assertEqual(after, before)

    def test_mcp_environment_references_are_adapted_without_reading_values(self):
        from sync_profiles import mcp_value, load_profiles
        profile = load_profiles(self.root, ['codex'])['codex']
        _, _, value = mcp_value(profile, {'command': 'server', 'env': {'name': '${name}', 'static': 'literal'}})
        self.assertEqual(value['env_vars'], ['name'])
        self.assertEqual(value['env'], {'static': 'literal'})
        _, _, value = mcp_value(profile, {'type': 'http', 'url': 'https://example.com/mcp', 'headers': {'X-Auth': '${name}', 'Authorization': 'Bearer ${name}'}})
        self.assertEqual(value['env_http_headers'], {'X-Auth': 'name'})
        self.assertEqual(value['bearer_token_env_var'], 'name')
        with self.assertRaises(ValueError):
            mcp_value(profile, {'command': 'server', 'env': {'other': '${name}'}})
        with self.assertRaises(ValueError):
            mcp_value(profile, {'type': 'http', 'url': 'https://example.com/${name}'})

    def test_nested_instruction_blocks_fail_before_writing(self):
        (self.root / 'CLAUDE.md').write_text('<!-- agent-sync:outer:begin -->\n<!-- agent-sync:instructions:begin -->\nx\n<!-- agent-sync:instructions:end -->\n<!-- agent-sync:outer:end -->')
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_duplicate_json_keys_are_not_silently_collapsed(self):
        (self.root / '.mcp.json').write_text('{"mcpServers":{},"mcpServers":{"manual":{"command":"keep"}}}')
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_shared_mcp_prune_preserves_unselected_target_ownership(self):
        self.apply('--scope', 'mcp')
        self.manifest['assets'][-1]['targets'] = ['codex', 'codebuddy']
        self.save_manifest()
        self.apply('--scope', 'mcp', '--target', 'claude', '--prune')
        self.assertIn('demo', json.loads((self.root / '.mcp.json').read_bytes())['mcpServers'])
        self.manifest['assets'] = [a for a in self.manifest['assets'] if a['scope'] != 'mcp']
        self.save_manifest()
        self.apply('--scope', 'mcp', '--prune')
        self.assertNotIn('demo', json.loads((self.root / '.mcp.json').read_bytes())['mcpServers'])

    def test_profile_cannot_generate_over_shared_sources(self):
        profile = self.root / 'profiles/claude.yaml'
        profile.write_text(profile.read_text().replace('rules_dir: .claude/rules', 'rules_dir: templates/shared'))
        before = contents(self.root)
        self.assertEqual(run_sync(self.root, '--apply', '--scope', 'rules').returncode, 2)
        self.assertEqual(contents(self.root), before)

    def test_two_producers_conflict_even_when_only_one_target_is_selected(self):
        self.manifest['assets'][-1]['targets'] = ['claude']
        (self.root / 'templates/shared/mcp2.json').write_text('{"mcpServers":{"demo":{"command":"other"}}}')
        self.manifest['assets'].append(dict(id='second', scope='mcp', source='templates/shared/mcp2.json', mode='mcp', targets=['codebuddy']))
        self.save_manifest()
        self.assertEqual(run_sync(self.root, '--apply', '--target', 'claude').returncode, 2)
        self.assertFalse((self.root / '.mcp.json').exists())

    def test_python_310_vendored_toml_round_trip(self):
        from _vendor import tomli, tomli_w
        value = {'model': 'example', 'mcp_servers': {'quoted.name': {'command': 'demo', 'env_vars': ['name']}}}
        self.assertEqual(tomli.loads(tomli_w.dumps(value)), value)

    def test_external_scope_is_not_pruned_by_ordinary_shared_sync(self):
        from sync_engine import Unit, plan_sync
        unit = Unit('.claude/skills/external/SKILL.md', b'external', 'external-skill:external', 'external-skills', {'claude'})
        plan_sync(self.root, [unit], scopes={'external-skills'}, targets={'claude'}).execute()
        self.apply('--scope', 'skills', '--prune')
        self.assertTrue((self.root / '.claude/skills/external/SKILL.md').exists())

    @unittest.skipIf(os.name == 'nt', 'POSIX executable permission check')
    def test_executable_scripts_keep_their_executable_mode(self):
        source = self.root / 'templates/shared/check.py'
        source.chmod(0o755)
        self.apply('--scope', 'scripts')
        self.assertTrue((self.root / '.claude/scripts/check.py').stat().st_mode & 0o111)
        self.assertEqual(run_sync(self.root, '--check', '--scope', 'scripts').returncode, 0)


if __name__ == '__main__':
    unittest.main()
