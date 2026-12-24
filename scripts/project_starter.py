"""Build a standalone Rulesync project from canonical template and skill sources."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STARTER = ROOT / "templates/starter"
WORKFLOW = ROOT / "skills/workflow-todo-state"
sys.dont_write_bytecode = True
sys.path.insert(0, str(STARTER / "ai/scripts"))
sys.path.insert(0, str(WORKFLOW / "scripts"))
sys.path.append(str(ROOT / "skills/multi-agent-sync/scripts"))
from project_files import Project, digest, encode, normalized
from project_sync import CLIENTS, DIRECTORIES, INDEX, ROUTES, configuration, load_sources, prepare, protect_local_settings
from rulesync_tool import CURRENT, LOCK, LOCK_DATA, STATE, parse_lock, resolve
import rulesync_updates

PLATFORM = ROOT / "skills/manifest-platform/assets/platform"
SCRIPTS = {
    "registry": ROOT / "skills/sync-skill-registry/scripts/sync_skill_registry.py",
    "manifest": PLATFORM / "manifest-registry.py",
}
IGNORE = """\
/.agent-template-kits/local/
/.agent-template-kits/rulesync-state.json
/workspace/workflow-runs/
/.ai/**/__pycache__/
/.agents/skills/
/.codex/agents/
/.codex/config.toml
/.codex/hooks.json
/.codex/.rulesync-hooks-lock.json
/.claude/agents/
/.claude/skills/
/.claude/settings.json
/.claude/settings.local.json
/.claude/.rulesync-hooks-lock.json
/.codebuddy/agents/
/.codebuddy/skills/
/.codebuddy/settings.json
/.codebuddy/settings.local.json
/.codebuddy/.rulesync-hooks-lock.json
/.mcp.json
/rulesync.local.jsonc
/CLAUDE.local.md
"""


def seed_files() -> dict[str, bytes]:
    result = {}

    def add_tree(source: Path, dest: str) -> None:
        for path in sorted(source.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"Unexpected link in template: {path}")
            if not path.is_file() or "__pycache__" in path.parts or path.name == ".DS_Store":
                continue
            if path.suffix not in {".pyc", ".pyo"}:
                data = path.read_bytes()
                if path.suffix in {".py", ".sh", ".md", ".yaml", ".json", ".jsonc"}:
                    data = data.replace(b"\r\n", b"\n")
                result[f"{dest}/{path.relative_to(source).as_posix()}"] = data

    add_tree(STARTER / "ai", ".ai")
    add_tree(STARTER / "docs", "docs")
    add_tree(ROOT / "templates/self-learning/learnings", ".learnings")
    for skill in ("digest", "maintain-learnings", "prompt-cache-optimizer"):
        dest = f".ai/skills/{skill}"
        add_tree(ROOT / "skills" / skill, dest)
        # Rulesync emits agents/openai.yaml for Codex from its native metadata.
        interface = result.pop(f"{dest}/agents/openai.yaml", None)
        if interface:
            metadata = b"codexcli:\n" + b"".join(b"  " + line for line in interface.splitlines(True))
            source = f"{dest}/SKILL.md"
            result[source] = result[source].replace(b"\n---\n", b"\n" + metadata.rstrip() + b"\n---\n", 1)
    add_tree(ROOT / "skills/multi-agent-sync/scripts/_vendor/tomli", ".ai/scripts/_vendor/tomli")
    shared = ROOT / "templates/agent-shared/workflows/shared-assets"
    for filename in ("routing.yaml", "state-template.md"):
        result[f".ai/workflows/shared-assets/{filename}"] = (shared / filename).read_text(encoding="utf-8").encode()
    for name, path in {
        "scripts/sync_skill_registry.py": SCRIPTS["registry"],
        "scripts/workflow_state.py": WORKFLOW / "scripts/workflow_state.py",
        "platform/manifest-registry.py": SCRIPTS["manifest"],
        "platform/manifest.schema.json": PLATFORM / "manifest.schema.json",
        "hooks/read_learnings.py": ROOT / "templates/self-learning/hooks/read_learnings.py",
        "guides/common/prompt-cache.md": ROOT / "templates/cache/prompt-cache-rules.md",
    }.items():
        result[f".ai/{name}"] = path.read_text(encoding="utf-8").encode()
    result[".ai/platform/registry.yaml"] = (
        (PLATFORM / "registry.yaml").read_text(encoding="utf-8")
        .replace(".codex/agents", ".ai/subagents").replace(".agents/skills", ".ai/skills")
        .replace(".codex/hooks.json", ".ai/hooks.jsonc").replace(".codex/", ".ai/")
    ).encode()
    result[ROUTES] = (
        (WORKFLOW / "references/workflow-routing-template.md").read_text(encoding="utf-8")
        .replace("__WORKFLOWS_DIR__", ".ai/workflows").replace("__SCRIPTS_DIR__/todo-state.sh", ".ai/agent.py workflow")
        .replace("__SCRIPTS_DIR__/sync-workflow-routing.sh --check", ".ai/agent.py check")
        .replace("__SCRIPTS_DIR__/sync-workflow-routing.sh", ".ai/agent.py sync")
    ).encode()
    return result


def seed(project: Project, previous: dict, codebuddy: bool, *, follow_template: bool = False) -> dict:
    managed = previous.get("managed_files", {})
    if not isinstance(managed, dict):
        raise ValueError(f"Invalid fingerprints in {STATE}")
    updated = dict(managed)
    override = previous.get("rulesync_override", False) and not follow_template
    lock = {"current": CURRENT, "history": []}
    conflicts = []
    for name, data in seed_files().items():
        old = project.original_bytes(name)
        if old is not None:
            old = normalized(name, old)
        if previous and old is None and name in managed:
            raise ValueError(f"[CONFLICT] {name}: previously installed file removed")
        if name == LOCK:
            if old is not None:
                if digest(old) != managed.get(name):
                    raise ValueError(f"[CONFLICT] {name}: unowned or edited version lock")
                installed = parse_lock(old)
                if override or installed["current"] == CURRENT:
                    lock = installed
                else:
                    lock["history"] = [*installed["history"], installed["current"]]
            elif previous:
                # An older starter embedded the pin directly in rulesync_tool.py.
                lock["history"] = [pin for pin in LOCK_DATA["history"]
                                   if pin["version"] == previous.get("rulesync_version")]
            data = encode(lock)
        if name.startswith(("docs/ai/", ".learnings/")):
            if old is None:
                project.put(name, data)
            continue
        if name == ROUTES and old is not None and name in managed:
            # Only the routing script owns the generated table after installation.
            project.put(name, old.replace(b"`.ai/scripts/todo-state.sh`", b"`.ai/agent.py workflow`")
                        .replace(b"`.ai/scripts/sync-workflow-routing.sh --check`", b"`.ai/agent.py check`")
                        .replace(b"`.ai/scripts/sync-workflow-routing.sh`", b"`.ai/agent.py sync`"))
            continue
        if old is not None and old != data and digest(old) != managed.get(name):
            if name not in managed or managed[name] != digest(data):
                conflicts.append(name)
            else:
                print(f"[KEEP] {name}")
            continue
        project.put(name, data)
        updated[name] = digest(data)
    if not previous:
        for name in ("rulesync.jsonc", INDEX):
            if project.original_bytes(name) is not None:
                conflicts.append(name)
        config = json.loads((STARTER / "rulesync.jsonc").read_bytes())
    else:
        configuration(project.stage)
        config = json.loads((project.stage / "rulesync.jsonc").read_bytes())
    if conflicts:
        raise ValueError("\n".join(f"[CONFLICT] {name}" for name in conflicts))
    if codebuddy and "codebuddy" not in config["targets"]:
        config["targets"].append("codebuddy")
        project.put("rulesync.jsonc", encode(config))
    elif not previous:
        project.put("rulesync.jsonc", encode(config))
    old_ignore = project.original_bytes(".gitignore") or b""
    lines = old_ignore.decode("utf-8").splitlines()
    missing = [p for p in IGNORE.splitlines() if p not in lines]
    if missing:
        extra = "\n# Agent Template Kits local outputs\n" + "\n".join(missing) + "\n"
        project.put(".gitignore", old_ignore + extra.encode())
    return {"schema_version": 3, "mode": "rulesync", "rulesync_version": lock["current"]["version"],
            "rulesync_override": override,
            "targets": config["targets"], "managed_files": updated}


def install(target: Path, *, apply: bool, codebuddy: bool, offline: bool, update: bool = False,
            follow_template: bool = False) -> int:
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise ValueError(f"Expected an unlinked project directory: {target}")
    with tempfile.TemporaryDirectory(prefix="agent-starter-") as scratch:
        project = Project(target.resolve(), Path(scratch).resolve())
        raw = project.original_bytes(STATE)
        previous = json.loads(raw) if raw is not None else {}
        if raw is not None and (not isinstance(previous, dict) or previous.get("mode") != "rulesync"
                                or previous.get("schema_version") != 3):
            raise ValueError(f"Existing installer state: {STATE}. Use its original update command.")
        if update and not previous:
            raise ValueError(f"Missing {STATE}")
        load_sources(project)
        state = seed(project, previous, codebuddy, follow_template=follow_template)
        protect_local_settings(project.root, state["targets"])
        pin = parse_lock((project.stage / LOCK).read_bytes())["current"]
        version = pin["version"]
        installed = previous.get("rulesync_version")
        change = f"{installed} -> " if installed and installed != version else ""
        print(f"Rulesync {change}{version}: {', '.join(state['targets'])}")
        if state["rulesync_override"]:
            print("[KEEP] Project pin. Use update --follow-template to resume template version tracking.")
        try:
            tool = resolve(download=apply and not offline, pin=pin)
        except FileNotFoundError:
            if apply:
                raise
            print("[DRY RUN] Rulesync unavailable. Client rendering deferred until --apply.")
            for client in state["targets"]:
                print("[CLIENT]", *CLIENTS[client])
        else:
            prepare(project, tool, "sync", SCRIPTS)
            if not previous:
                state["managed_files"][ROUTES] = digest((project.stage / ROUTES).read_bytes())
        project.put(STATE, encode(state))
        changes = project.finish(apply, DIRECTORIES)
    print(f"[{'OK' if apply else 'DRY RUN'}] {target} ({len(changes)} changes)")
    if apply:
        launcher = "py -3" if sys.platform == "win32" else "python3"
        print(f"Run {launcher} .ai/agent.py check in the project. Reload your clients.")
    return 0


def test_candidate(tool: str, data: bytes) -> None:
    for extra in (False, True):
        with tempfile.TemporaryDirectory(prefix="rulesync-smoke-") as scratch:
            root = Path(scratch).resolve()
            project = Project(root / "project", root / "stage")
            state = seed(project, {}, extra)
            project.put(LOCK, data)
            prepare(project, tool, "sync", SCRIPTS)
            print("[OK] generate + check + doctor:", ", ".join(state["targets"]))


def rulesync_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="install.py rulesync", description="Manage the starter Rulesync lock")
    rulesync_updates.configure(parser)
    try:
        rulesync_updates.manage(parser.parse_args(argv), template_test=test_candidate)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str], *, update: bool = False) -> int:
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, type=Path, help="New or existing project directory")
    parser.add_argument("--with-codebuddy", action="store_true", help="Also configure CodeBuddy")
    parser.add_argument("--apply", action="store_true", help="Write after preflight. Default: preview only.")
    parser.add_argument("--yes", action="store_true", help="Skip the interactive confirmation")
    parser.add_argument("--offline", action="store_true", help="Never download Rulesync")
    if update:
        parser.add_argument("--follow-template", action="store_true", help="Reset the project's Rulesync override")
    args = parser.parse_args(argv)
    target = args.target.expanduser().absolute()
    if args.apply and not args.yes:
        if not sys.stdin.isatty():
            parser.error("--apply without a TTY requires --yes")
        if input(f"Apply the Rulesync starter to {target}? [y/N] ").lower() not in {"y", "yes"}:
            return 0
    try:
        return install(target, apply=args.apply, codebuddy=args.with_codebuddy, offline=args.offline, update=update,
                       follow_template=update and args.follow_template)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        return 1
