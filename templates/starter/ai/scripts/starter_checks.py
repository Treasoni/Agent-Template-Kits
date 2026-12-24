"""Read-only checks for source files, workflow definitions and shared handoff."""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

from project_workflow import state_pattern
from workflow_state import State, fields

SECTIONS = {
    "overview": ("用途", "使用入口"),
    "architecture": ("技术栈", "目录与模块", "扩展与验证"),
    "progress": ("已完成", "正在进行", "验证记录", "当前问题", "下一步"),
    "tasks": ("任务表", "交接约定"),
    "issues": ("待验证", "已处理"),
    "decisions": ("已采纳",),
    "changelog": (),
}
TEXT = {".py", ".pl", ".sh", ".md", ".txt", ".yaml", ".yml", ".json", ".jsonc", ".toml", ".js", ".ts"}
LOCAL_PATH = re.compile(r"/(?:Users|home)/[^\s/]+/|(?<![\w])[A-Za-z]:[\\/]")
TASK_HEADER = ["编号", "任务", "负责人", "状态", "修改范围"]


def source_files(root: Path) -> list[Path]:
    paths = [root / ".ai", *sorted((root / ".ai").rglob("*"))]
    files = []
    for path in paths:
        rel = path.relative_to(root)
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise ValueError(f"{rel}: source symlink")
        if path.name == "__pycache__" or path.suffix in {".pyc", ".pyo"}:
            raise ValueError(f"{rel}: remove Python cache")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError(f"{rel}: missing or unsupported file")
        if path.suffix.lower() in TEXT:
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                raise ValueError(f"{rel}: invalid UTF-8") from None
            if LOCAL_PATH.search(text):
                raise ValueError(f"{rel}: absolute path in shared source")
        files.append(rel)
    return files


def task_table(text: str) -> list[str]:
    rows = [line.strip() for line in text.splitlines() if line.strip()]
    cells = [[cell.strip() for cell in re.split(r"(?<!\\)\|", row.strip("|"))] for row in rows]
    if len(cells) < 2 or cells[0] != TASK_HEADER or len(cells[1]) != 5 or not all(
        re.fullmatch(r":?-{3,}:?", cell) for cell in cells[1]
    ):
        return ["tasks.md: invalid task table header"]
    seen = set()
    errors = []
    for index, row in enumerate(cells[2:], 1):
        if (len(row) != 5 or not all(row) or row[0] in seen
                or row[3] not in {"待处理", "进行中", "阻塞", "已完成"}):
            errors.append(f"tasks.md: invalid or duplicated task (row {index})")
        seen.add(row[0])
    return errors


def memory(root: Path, entries: list[str], project: Path) -> list[str]:
    errors = []
    for name, required in SECTIONS.items():
        relative = f"docs/ai/{name}.md"
        path = root / relative
        if not path.is_file():
            errors.append(f"missing {relative}")
            continue
        body = path.read_text(encoding="utf-8")
        parts = re.split(r"^## (.+)$", body, flags=re.M)
        headings = parts[1::2]
        sections = dict(zip(headings, parts[2::2]))
        if not body.startswith("# ") or not any(s.strip() for s in sections.values()):
            errors.append(f"{relative}: expected title and section")
        for title in required:
            if headings.count(title) != 1 or not sections.get(title, "").strip():
                errors.append(f"{relative}: missing, empty or repeated section {title}")
        if name == "tasks":
            errors.extend(task_table(sections.get("任务表", "")))
        for link in re.findall(r"\]\(([^)\s#]+)", body):
            if re.match(r"^[a-z]+:", link, re.I):
                continue
            dest = (path.parent / unquote(link)).resolve()
            if not dest.is_relative_to(root) or not (dest.exists() or (project / dest.relative_to(root)).exists()):
                errors.append(f"{relative}: broken link {link}")
        for entry in entries:
            file = root / entry
            if not file.is_file() or relative not in file.read_text(encoding="utf-8"):
                errors.append(f"{entry}: missing reference to {relative}")
    return errors


def workflows(root: Path) -> list[str]:
    errors = []
    for folder in sorted((root / ".ai/workflows").iterdir()):
        if not folder.is_dir():
            continue
        for filename in ("routing.yaml", "state-template.md", "workflow.md"):
            if not (folder / filename).is_file():
                errors.append(f"{folder.name}: missing {filename}")
        routing = folder / "routing.yaml"
        if routing.is_file():
            values = fields(routing.read_text(encoding="utf-8"))
            try:
                state_pattern(folder.name, values)
            except ValueError as exc:
                errors.append(str(exc))
            if not all(
                values.get(key) for key in ("required", "when_to_use", "triggers", "state_file_pattern")
            ):
                errors.append(f"{folder.name}: incomplete or mismatched routing.yaml")
        state = folder / "state-template.md"
        if state.is_file():
            try:
                template = State(state.read_text(encoding="utf-8"))
                if template.meta.get("workflow_id") != folder.name or set(template.phases.values()) != {"not_started"}:
                    errors.append(f"{folder.name}: incorrect template ID or initial phases")
            except ValueError as exc:
                errors.append(f"{folder.name}: {exc}")
        definition = folder / "workflow.md"
        if definition.is_file() and re.search(r"sed -i .*\[P\d|\$\{?PROJECT_DIR\}?/todo\.md",
                                              definition.read_text(encoding="utf-8")):
            errors.append(f"{folder.name}: use named states and agent.py workflow")
    return errors
