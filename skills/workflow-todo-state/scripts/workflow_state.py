"""Portable routing and transitions for the named Markdown workflow format."""
from __future__ import annotations

import difflib
import json
import re
from datetime import date
from pathlib import Path

START = "<!-- workflow-routing:generated:start -->"
END = "<!-- workflow-routing:generated:end -->"
LABELS = {
    "not_started": "⬜ 未开始", "in_progress": "🔲 进行中", "blocked": "🔲 进行中",
    "complete": "✅ 已完成", "skipped": "⏭️ 跳过",
}
PHASE = re.compile(r"^> \[(P\d+)\] (.*)$", re.M)


def fields(text: str) -> dict[str, str]:
    """The routing and recovery contracts use one top-level scalar per line."""
    result = {}
    for key, value in re.findall(r"^([\w-]+):[ \t]*(.*)$", text, re.M):
        if key in result:
            raise ValueError(f"duplicate field: {key}")
        result[key] = value.strip().strip("'\"")
    return result


def routing(ai: Path, output: Path, action: str) -> None:
    rows = [
        "| Workflow ID | Required | When To Use | Positive Triggers | Excludes | Definition | State File Pattern |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for folder in sorted((ai / "workflows").iterdir()):
        if not folder.is_dir():
            continue
        data = fields((folder / "routing.yaml").read_text(encoding="utf-8"))
        required = data.get("required", "").lower()
        if required in ("true", "yes", "y", "1", "required"):
            required = "yes"
        elif required in ("false", "no", "n", "0", "optional"):
            required = "no"
        else:
            raise ValueError(f"{folder.name}: invalid required flag")
        definition = f"{ai.name}/workflows/{folder.name}/workflow.md"
        cells = (f"`{folder.name}`", required, data["when_to_use"], data["triggers"],
                 data.get("excludes", ""), f"`{definition}`", f"`{data['state_file_pattern']}`")
        rows.append("| " + " | ".join(cell.replace("|", r"\|") for cell in cells) + " |")
    before = output.read_text(encoding="utf-8")
    if before.count(START) != 1 or before.count(END) != 1 or before.index(END) < before.index(START):
        raise ValueError(f"invalid routing markers: {output.name}")
    after = before.split(START)[0] + "\n".join([START, *rows, END]) + before.split(END)[1]
    if after == before:
        return
    if action == "check":
        raise ValueError(f"stale routing table: {output.name}")
    if action == "preview":
        print("".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                           fromfile=output.name, tofile="generated")), end="")
    output.write_text(after, encoding="utf-8", newline="\n")


class State:
    """Validate the recovery header against the visible phase lines before editing."""

    def __init__(self, text: str):
        header, separator, self.body = text.removeprefix("---\n").partition("\n---\n")
        if not text.startswith("---\n") or not separator:
            raise ValueError("missing workflow frontmatter")
        self.header = header
        self.meta = fields(header)
        self.phases: dict[str, str] = {}
        for phase, label in PHASE.findall(self.body):
            if phase in self.phases:
                raise ValueError(f"duplicate phase {phase}")
            status = next((key for key, title in LABELS.items()
                           if label.endswith("{" + key + "}") or label == title), None)
            if not status:
                raise ValueError(f"unknown status for {phase}")
            self.phases[phase] = status
        ids = list(self.phases)
        if not ids or ids != sorted(ids, key=lambda item: int(item[1:])):
            raise ValueError("missing or unordered phases")
        self.last = ids[-1]
        if self.phases[self.last] == "skipped":
            raise ValueError("cannot skip final phase")
        remaining = [p for p in ids if self.phases[p] not in ("complete", "skipped")]
        self.current = remaining[0] if remaining else "done"
        later = ids[ids.index(self.current) + 1:] if remaining else []
        status = self.phases.get(self.current, "complete")
        allowed = {"not_started", "ready"} if status == "not_started" else {status}
        if (self.meta.get("current_phase") != self.current or self.meta.get("current_status") not in allowed
                or any(self.phases[p] != "not_started" for p in later)):
            raise ValueError("workflow recovery metadata or phase order is inconsistent")
        if self.current == "done":
            self.require_gate()

    def set(self, key: str, value: str) -> None:
        self.meta[key] = value
        line = key + ": " + (value if re.fullmatch(r"[\w-]+", value) else json.dumps(value, ensure_ascii=False))
        pattern = rf"^{key}:.*$"
        if re.search(pattern, self.header, re.M):
            self.header = re.sub(pattern, lambda _: line, self.header, flags=re.M)
        else:
            self.header += "\n" + line

    def require_gate(self) -> None:
        gate = self.meta.get("quality_gate")
        if gate == "passed":
            return
        if gate == "waived" and self.meta.get("quality_gate_owner", "").strip():
            try:
                due = date.fromisoformat(self.meta.get("quality_gate_due", ""))
            except ValueError:
                raise ValueError("quality_gate_due must use YYYY-MM-DD") from None
            if self.current == "done" or due >= date.today():
                return
        raise ValueError("final phase requires quality_gate: passed or waived with owner and due date")

    def render(self) -> str:
        self.set("last_updated", date.today().isoformat())
        return f"---\n{self.header}\n---\n{self.body}"

    def transition(self, action: str, phase: str, reason: str = "") -> str:
        if phase != self.current or phase not in self.phases:
            raise ValueError(f"expected {self.current}, got {phase}")
        if action == "complete" and self.phases[phase] != "in_progress":
            raise ValueError("start or resume this phase before completion")
        if action in ("block", "skip") and not reason.strip():
            raise ValueError(f"{action} requires a reason")
        if action == "skip" and phase == self.last:
            raise ValueError("cannot skip final phase")
        if phase == self.last and action == "complete":
            self.require_gate()
        status = {"start": "in_progress", "block": "blocked", "skip": "skipped", "complete": "complete"}[action]
        label = f"> [{phase}] {LABELS[status]} {{{status}}}"
        self.body = re.sub(rf"^> \[{phase}\] .*$", label, self.body, flags=re.M)
        if action in ("block", "skip"):
            reason = " ".join(reason.splitlines())
            self.body += f"\n- {date.today()} {phase} {status} — {reason}\n"
        self.set("blocked_reason", reason if action == "block" else "")
        if action in ("complete", "skip"):
            ids = list(self.phases)
            phase = "done" if phase == self.last else ids[ids.index(phase) + 1]
            status = "complete" if phase == "done" else "ready"
        self.set("current_phase", phase)
        self.set("current_status", status)
        visible = "完成" if phase == "done" else "阶段 " + phase[1:]
        self.body = re.sub(r"^> 当前阶段：.*$", "> 当前阶段：" + visible, self.body, flags=re.M)
        return self.render()
