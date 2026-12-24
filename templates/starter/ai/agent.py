#!/usr/bin/env python3
"""Manage shared agent configuration, workflows and explicitly declared checks."""
from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ required. On Windows try py -3.")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
sys.dont_write_bytecode = True
AI = Path(__file__).resolve().parent
ROOT = AI.parent
sys.path.insert(0, str(AI / "scripts"))
from project_files import Project, recover, require_clean

# Recovery must also work if an interrupted update left incompatible imports.
if __name__ == "__main__":
    try:
        if sys.argv[1:2] == ["recover"]:
            recovery = argparse.ArgumentParser(prog="agent.py recover")
            recovery.add_argument("--apply", action="store_true")
            recover(ROOT, recovery.parse_args(sys.argv[2:]).apply)
            raise SystemExit(0)
        require_clean(ROOT)
    except (ValueError, OSError) as error:
        raise SystemExit(f"[ERROR] {error}")

from project_sync import DIRECTORIES, load_sources, prepare
from project_workflow import Run
from rulesync_tool import VERSION, asset_name, resolve
import rulesync_updates
from verification import fingerprint, record_failure, verify


def sync(action: str, offline: bool, prune: bool = False) -> None:
    apply = action == "sync"
    scripts = {
        "registry": AI / "scripts/sync_skill_registry.py",
        "manifest": AI / "platform/manifest-registry.py",
    }
    with tempfile.TemporaryDirectory(prefix="agent-sync-") as scratch:
        project = Project(ROOT, Path(scratch).resolve())
        load_sources(project)
        tool = resolve(download=apply and not offline)
        prepare(project, tool, action, scripts, prune=prune)
        changes = project.finish(apply, DIRECTORIES)
        if changes and action == "check":
            raise ValueError("Generated files out of date. Run .ai/agent.py preview.")
    print(f"[OK] {action} ({len(changes)} changes)")


def doctor() -> None:
    print(f"{platform.system()} {platform.machine()} | {asset_name()}")
    print(f"Python {platform.python_version()} | {sys.executable}")
    print("Git:", shutil.which("git") or "unavailable (optional)")
    tool = resolve(download=False)
    result = subprocess.run([tool, "--version"], capture_output=True, timeout=15)
    if result.returncode or result.stdout.strip().lstrip(b"v") != VERSION.encode():
        raise ValueError(f"Cannot run Rulesync {VERSION} on this host")
    print(f"Rulesync {VERSION} | {tool}")
    print("[OK] doctor")


def workflow(args: argparse.Namespace) -> None:
    run = Run(ROOT, args.workflow, args.task, create=args.operation == "open")
    if args.operation in ("open", "show"):
        print(run.path.relative_to(ROOT))
        print(run.before.decode())
        return
    state = run.state
    if args.workflow == "shared-assets":
        if (args.operation == "complete" and args.phase == state.last
                and state.meta.get("quality_gate") != "waived"):
            sync("check", True)
            state.set("quality_gate", "passed")
    else:
        run.require_evidence(args.operation, args.phase)
    run.save(state.transition(args.operation, args.phase, args.reason))
    print(run.path.name, run.state.current, run.state.meta["current_status"])


def verify_project(target: list[str] | None) -> None:
    run = Run(ROOT, *target) if target else None
    if run:
        run.gate("pending", "")
    try:
        sync("check", True)
        evidence = fingerprint(ROOT) if run else ""
        passed = verify(ROOT)
        if run and fingerprint(ROOT) != evidence:
            raise ValueError("Verification inputs changed during checks. Review changes and verify again.")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        record_failure(ROOT)
        if run:
            message = str(exc).splitlines()[0]
            run.gate("failed", message if message.startswith("[FAIL]") else "检查未通过，请核对终端输出。")
        raise
    if run:
        run.gate("passed", ", ".join(passed), evidence)
    print(f"[OK] verify ({len(passed)} checks)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("recover", help="Preview an interrupted write or restore with --apply")
    rulesync_updates.configure(actions.add_parser("rulesync", help="Check, upgrade or roll back Rulesync"))
    for name in ("preview", "sync", "check", "doctor", "verify"):
        command = actions.add_parser(name)
        command.add_argument("--offline", action="store_true", help="Never download Rulesync")
        if name in ("preview", "sync"):
            command.add_argument("--prune", action="store_true", help="Retire unchanged managed resources")
        if name == "verify":
            command.add_argument("--run", nargs=2, metavar=("WORKFLOW", "TASK"), help="Record the quality gate")
    workflow_cli = actions.add_parser("workflow")
    operations = workflow_cli.add_subparsers(dest="operation", required=True)
    for name in ("open", "show", "start", "block", "skip", "complete"):
        op = operations.add_parser(name)
        op.add_argument("workflow")
        op.add_argument("task")
        if name not in ("open", "show"):
            op.add_argument("phase")
        if name in ("block", "skip"):
            op.add_argument("reason")
        else:
            op.set_defaults(reason="")
    args = parser.parse_args()
    if args.action == "rulesync":
        rulesync_updates.manage(args)
    elif args.action == "doctor":
        doctor()
    elif args.action == "workflow":
        workflow(args)
    elif args.action == "verify":
        verify_project(args.run)
    else:
        sync(args.action, args.offline, getattr(args, "prune", False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"[ERROR] {error}", file=sys.stderr)
        raise SystemExit(1)
