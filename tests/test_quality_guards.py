from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from bash_runtime import find_bash

RUN_BASH = find_bash() or "bash"
PROFILE_VALUES = {
    "name": "codex",
    "description": "Test profile.",
    "agent_dir": ".codex",
    "skills_dir": ".agents/skills",
    "rules_dir": ".codex/rules",
    "scripts_dir": ".codex/scripts",
    "hooks_dir": ".codex/hooks",
    "entry_file": "AGENTS.md",
    "hook_config": ".codex/hooks.json",
    "hook_template": "codex-hooks.json.template",
    "include_openai_yaml": "true",
    "env_template": "codex",
    "skill_registry": ".codex/rules/common/skill-invocation.md",
    "prompt_cache_rule": ".codex/rules/common/prompt-cache.md",
}


def load_script(module_name: str, relative_path: str):
    spec = importlib.util.spec_from_file_location(module_name, ROOT / relative_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def profile_text(**overrides: str) -> str:
    values = {**PROFILE_VALUES, **overrides}
    return "\n".join(f"{key}: {value}" for key, value in values.items()) + "\n"


class QualityGuardTests(unittest.TestCase):
    def test_public_documents_cover_all_installer_components(self) -> None:
        checker = load_script("check_docs", "scripts/check-docs.py")

        self.assertEqual(checker.check_documents(checker.DOCUMENTS, checker.component_names()), [])
        self.assertEqual(checker.check_local_links((checker.README, checker.GUIDE)), [])
        self.assertEqual(checker.check_profile_table(checker.GUIDE), [])
        self.assertEqual(checker.check_generated_html(), [])

    def test_document_guard_reports_missing_component(self) -> None:
        checker = load_script("check_docs", "scripts/check-docs.py")
        with tempfile.TemporaryDirectory() as directory:
            document = Path(directory) / "guide.md"
            document.write_text("self-learning\n", encoding="utf-8")

            findings = checker.check_documents((document,), ("self-learning", "manifest-platform"))

        self.assertEqual(findings, ["guide.md does not mention manifest-platform"])

    def test_repository_profiles_match_the_contract(self) -> None:
        validator = load_script("validate_profiles", "scripts/validate-profiles.py")

        self.assertEqual(validator.validate_profiles(ROOT / "profiles"), [])

    def test_profile_validator_rejects_filename_name_mismatch(self) -> None:
        validator = load_script("validate_profiles", "scripts/validate-profiles.py")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "codex.yaml"
            path.write_text(profile_text(name="other"), encoding="utf-8")

            findings = validator.validate_profiles(Path(directory))

        self.assertIn("codex.yaml: name must match filename: codex", findings)

    def test_profile_validator_rejects_windows_style_unsafe_paths(self) -> None:
        validator = load_script("validate_profiles", "scripts/validate-profiles.py")
        for unsafe_path in (r"..\escape", r"C:\escape", r"\rooted"):
            with self.subTest(unsafe_path=unsafe_path), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "codex.yaml"
                path.write_text(profile_text(skills_dir=unsafe_path), encoding="utf-8")

                findings = validator.validate_profiles(Path(directory))

            self.assertIn("codex.yaml: skills_dir must be a safe relative path", findings)

    def test_secret_detector_redacts_values(self) -> None:
        detector = ROOT / "skills/security-secret-audit/scripts/detect-secrets.pl"
        synthetic_key = "sk-" + "a" * 20
        secret_name = "_".join(("OPENAI", "API", "KEY"))
        result = subprocess.run(
            ["perl", str(detector), "--label", "fixture.env", "--path", "fixture.env"],
            input=f"{secret_name}={synthetic_key}\n",
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn("fixture.env:1:openai-style-api-key", result.stdout)
        self.assertFalse(synthetic_key in result.stdout)
        self.assertFalse(synthetic_key in result.stderr)

    def test_project_audit_reports_risks_and_strict_mode_blocks(self) -> None:
        auditor = ROOT / "skills/security-secret-audit/scripts/audit-secrets.sh"
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            subprocess.run(["git", "init", "--quiet"], cwd=project, check=True)
            source = "requests.get('https://example.invalid', verify=" + "False)\n"
            (project / "app.py").write_text(source, encoding="utf-8")

            warning = subprocess.run(
                [RUN_BASH, str(auditor), "--project"],
                cwd=project,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            strict = subprocess.run(
                [RUN_BASH, str(auditor), "--project", "--strict"],
                cwd=project,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(warning.returncode, 0)
        self.assertIn("untracked:app.py:1:transport-security-disabled", warning.stdout)
        self.assertNotIn(source.strip(), warning.stdout)
        self.assertEqual(strict.returncode, 2)
        self.assertIn("Project security audit found blocking risks.", strict.stderr)

    def test_project_audit_fix_previews_and_adds_ignore_block(self) -> None:
        auditor = ROOT / "skills/security-secret-audit/scripts/audit-secrets.sh"
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            subprocess.run(["git", "init", "--quiet"], cwd=project, check=True)
            result = subprocess.run(
                [RUN_BASH, str(auditor), "--project", "--fix"],
                cwd=project,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            gitignore = (project / ".gitignore").read_text(encoding="utf-8")
            ignored = project / ".env.production"
            allowed = (
                project / ".env.template",
                project / ".env.production.example",
                project / ".env.local.sample",
            )
            ignored.write_text("", encoding="utf-8")
            for path in allowed:
                path.write_text("", encoding="utf-8")
            ignored_result = subprocess.run(
                ["git", "check-ignore", "--quiet", ignored.name],
                cwd=project,
                check=False,
            )
            allowed_results = [
                subprocess.run(
                    ["git", "check-ignore", "--quiet", path.name],
                    cwd=project,
                    check=False,
                ).returncode
                for path in allowed
            ]
            repeated = subprocess.run(
                [RUN_BASH, str(auditor), "--project", "--fix"],
                cwd=project,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(result.returncode, 0)
        self.assertIn("remediation-preview:.gitignore:0:append-local-credential-ignore-block", result.stdout)
        self.assertIn("remediation-applied:.gitignore:0:append-local-credential-ignore-block", result.stdout)
        self.assertIn("# security-secret-audit: local credentials", gitignore)
        self.assertIn("!.env.example", gitignore)
        self.assertEqual(ignored_result.returncode, 0)
        self.assertEqual(allowed_results, [1, 1, 1])
        self.assertEqual(repeated.returncode, 0)
        self.assertIn("local-credential-ignore-block-already-present", repeated.stdout)

    def test_strict_env_check_supports_crlf_and_drive_colons(self) -> None:
        for source in (".codex", "templates/env/codex", "templates/env/claude"):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as directory:
                project = Path(directory) / ("demo" if os.name == "nt" else "D: demo")
                script = project / ".agent/scripts/check-env-template.sh"
                script.parent.mkdir(parents=True)
                shutil.copyfile(ROOT / source / "scripts/check-env-template.sh", script)
                (project / ".gitignore").write_bytes(b".env\r\n.env.local\r\n")
                (project / ".env.example").write_bytes(b"APP_PORT=3000\r\n")
                (project / "app.sh").write_bytes(
                    b'LOCAL_PATH=here\r\necho "${LOCAL_PATH} ${APP_PORT}"\r\n')
                cmd = [RUN_BASH, str(script), "--strict"]
                good = subprocess.run(cmd, cwd=project, capture_output=True, text=True)
                self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
                (project / ".gitignore").write_bytes(b".env.local\r\n")
                bad = subprocess.run(cmd, cwd=project, capture_output=True, text=True)
                self.assertNotEqual(bad.returncode, 0)
                self.assertIn("standalone .env entry", bad.stdout)

    def test_crlf_ignore_policy_remains_strict_and_idempotent(self) -> None:
        auditor = ROOT / "skills/security-secret-audit/scripts/audit-secrets.sh"
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            subprocess.run(["git", "init", "--quiet"], cwd=project, check=True)
            ignore = project / ".gitignore"
            original = (ROOT / ".gitignore").read_text(encoding="utf-8").replace("\n", "\r\n").encode()
            ignore.write_bytes(original)
            cmd = [RUN_BASH, str(auditor), "--project"]
            subprocess.run([*cmd, "--strict"], cwd=project, capture_output=True, check=True)
            subprocess.run([*cmd, "--fix"], cwd=project, capture_output=True, check=True)
            self.assertEqual(ignore.read_bytes(), original)
            ignore.write_bytes(original.replace(b"*.pfx\r\n", b"") + b"personal/\r\n")
            bad = subprocess.run([*cmd, "--strict"], cwd=project, capture_output=True, text=True)
            self.assertEqual(bad.returncode, 2)
            self.assertIn("incomplete-local-credential-ignore-block", bad.stdout)
            subprocess.run([*cmd, "--fix"], cwd=project, capture_output=True, check=True)
            self.assertEqual(ignore.read_bytes().count(b"# security-secret-audit: local credentials"), 1)
            self.assertIn(b"personal/", ignore.read_bytes())
            subprocess.run([*cmd, "--strict"], cwd=project, capture_output=True, check=True)

    def test_project_only_options_require_project_mode(self) -> None:
        auditor = ROOT / "skills/security-secret-audit/scripts/audit-secrets.sh"
        for option in ("--fix", "--strict"):
            with self.subTest(option=option), tempfile.TemporaryDirectory() as directory:
                project = Path(directory)
                subprocess.run(["git", "init", "--quiet"], cwd=project, check=True)
                result = subprocess.run(
                    [RUN_BASH, str(auditor), option],
                    cwd=project,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )

            self.assertEqual(result.returncode, 2)
            self.assertIn(f"{option} requires --project", result.stderr)

    def test_repository_passes_strict_project_audit(self) -> None:
        auditor = ROOT / "skills/security-secret-audit/scripts/audit-secrets.sh"
        result = subprocess.run(
            [RUN_BASH, str(auditor), "--project", "--strict"],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
