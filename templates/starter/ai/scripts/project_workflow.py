"""Project-local named runs. Never execute commands declared by a workflow."""
from __future__ import annotations

import re
import stat
from datetime import date, datetime, timezone
from pathlib import Path

from project_files import atomic, read, safe_path
from verification import fingerprint
from workflow_state import State, fields

RUNS = "workspace/workflow-runs"


def state_pattern(workflow: str, values: dict[str, str]) -> str:
    name = values.get("state_file_pattern", "")
    if (values.get("workflow_id") != workflow or not re.fullmatch(r"[\w-]+", workflow)
            or not name.startswith(RUNS + "/")
            or not re.fullmatch(r"[\w.-]*\{task\}[\w.-]*\.workflow\.md", name[len(RUNS)+1:])):
        raise ValueError(f"{workflow}: invalid workflow or state_file_pattern")
    return name


def load_state(path: Path, workflow: str, template: Path | None = None) -> State:
    state = State(path.read_text(encoding="utf-8"))
    if state.meta.get("workflow_id") != workflow:
        raise ValueError(f"{path.name}: incorrect workflow_id")
    if template and state.current != "done" and state.phases.keys() != load_state(template, workflow).phases.keys():
        raise ValueError(f"{path.name}: phases do not match workflow definition")
    return state


def health(root: Path, ai: Path) -> None:
    folder = safe_path(root, RUNS)
    for path in sorted(folder.glob("*.workflow.md")):
        safe_path(root, path.relative_to(root).as_posix())
        workflow = fields(path.read_text(encoding="utf-8").split("\n---\n", 1)[0]).get("workflow_id")
        if not workflow or not re.fullmatch(r"[\w-]+", workflow):
            raise ValueError(f"{path.name}: missing or invalid workflow_id")
        if not (ai / "workflows" / workflow / "workflow.md").is_file():
            raise ValueError(f"{path.name}: missing workflow {workflow}")
        try:
            load_state(path, workflow, ai / "workflows" / workflow / "state-template.md")
        except ValueError as exc:
            raise ValueError(f"{path.name}: {exc}") from None


class Run:
    def __init__(self, root: Path, workflow: str, task: str, *, create: bool = False):
        if not all(re.fullmatch(r"[\w-]+", s) for s in (workflow, task)):
            raise ValueError("Use letters, digits, hyphens or underscores for workflow and task IDs")
        folder = f".ai/workflows/{workflow}"
        template = safe_path(root, folder + "/state-template.md")
        pattern = fields(safe_path(root, folder + "/routing.yaml").read_text(encoding="utf-8"))
        name = state_pattern(workflow, pattern)
        self.root = root
        self.gate_phase = {"release": "P2", "development": "P3"}.get(workflow)
        self.path = safe_path(root, name.replace("{task}", task))
        if create and not self.path.exists():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fresh = load_state(template, workflow)
            fresh.set("task", task)
            fresh.set("created_at", date.today().isoformat())
            with self.path.open("x", encoding="utf-8", newline="\n") as out:
                out.write(fresh.render())
        self.before = self.path.read_bytes()
        self.state = load_state(self.path, workflow, template)

    def save(self, text: str) -> None:
        state = State(text)
        if read(self.path) != self.before:
            raise ValueError(f"{self.path.name}: workflow changed concurrently")
        newline = "\r\n" if b"\r\n" in self.before else "\n"
        data = text.replace("\n", newline).encode()
        atomic(self.path, data, stat.S_IMODE(self.path.stat().st_mode))
        self.before, self.state = data, state

    def require_evidence(self, operation: str, phase: str) -> None:
        state = self.state
        if operation == "block" or phase != state.current or phase not in state.phases:
            return
        gate = self.gate_phase or state.last
        phases = list(state.phases)
        if gate not in phases:
            raise ValueError(f"Missing verification phase {gate}")
        if phases.index(phase) < phases.index(gate) or (phase == gate and operation == "start"):
            return
        state.require_gate()
        if state.meta["quality_gate"] == "waived":
            return
        if state.meta.get("verified_inputs") != fingerprint(self.root):
            raise ValueError("Stale verification evidence. Repeat verify --run for this task.")

    def gate(self, status: str, message: str, evidence: str = "") -> None:
        if self.state.current == "done":
            raise ValueError("cannot verify a completed run")
        self.state.set("quality_gate", status)
        self.state.set("verified_inputs", evidence)
        self.state.set("verified_at", datetime.now(timezone.utc).isoformat(timespec="seconds") if evidence else "")
        if message:
            self.state.body += f"\n- {date.today()} verify {status} — {message}\n"
        self.save(self.state.render())
