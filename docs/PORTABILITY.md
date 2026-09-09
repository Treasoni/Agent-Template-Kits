# Portability Guide

本仓库的目标是让模板能迁移到不同 agent、不同仓库、不同操作系统，而不是只服务某一个本地工具。

## Cross-Agent Synchronization

`skills/multi-agent-sync/` 是可单独复制的分发包。共享源在 `skills/` 和
`templates/`，可提交的 `agent-sync.json` 决定要生成哪些资产。平台路径来自
公共 `profiles/*.yaml`；`.agents/skills/`、`.claude/skills/` 等运行目录不再作为
默认来源。未列入清单的文件不会自动共享。

两种入口复用同一个受管生成引擎：仓库的 `scripts/sync-runtime-skills.py`
保留锁定第三方技能的解析能力；安装后的 `.agent-sync/sync_agents.py` 覆盖
skills、rules、scripts、workflows、hooks 与 MCP。共享文件默认原样复制；显式
模板只展开占位符，不替换普通文档或代码中的平台路径。

```bash
# 公共 profile 有变化时，刷新技能的离线安装快照
python3 scripts/sync-agent-profile-bundle.py --apply
python3 scripts/sync-agent-profile-bundle.py --check

# 安装工具；默认仅创建缺失的 profiles 和空共享清单
python3 skills/multi-agent-sync/scripts/install.py "$TARGET" --dry-run
python3 skills/multi-agent-sync/scripts/install.py "$TARGET" --apply

# 整理并声明共享源后，预览再应用指定范围
python3 "$TARGET/.agent-sync/sync_agents.py" --root "$TARGET" --check --scope skills
python3 "$TARGET/.agent-sync/sync_agents.py" --root "$TARGET" --apply --scope skills
python3 "$TARGET/.agent-sync/sync_agents.py" --root "$TARGET" --check
```

仅涉及 hooks 时，先同步脚本，再运行 `bootstrap.py --check`、`--apply` 和
`--check`。入口文件只维护带标记的区块，hooks/MCP 按条目合并。JSON/TOML
修改可能统一格式并移除 TOML 注释，但保留未受管配置值；无变化时不改写文件。

未受管的同名内容只有完全一致时才能接管；不同内容或被手工修改的受管内容会
阻止本次所有写入。删除源默认只报告待清理项；显式 `--prune` 才会清理未修改的
历史受管输出。未知文件及包含它们的目录保留。

`.agent-sync/local/` 保存文件/区块/配置条目的指纹和最新事务备份，需保持
gitignored。共享清单、公共 profiles、源模板必须提交；本机 hook settings
不能提交。异常写入尝试回滚，进程中断可使用 `sync_agents.py --recover` 恢复，
但恢复不会覆盖中断后产生的人工改动。

旧项目使用 `--migrate` 查看旧 profiles 的来源和差异；`canonical_scopes` 和
`--from` 仅用于迁移诊断，不能把运行目录提升为写入来源。旧项目中的额外功能
留在原处，有分歧的内容需先整理。详见 [迁移与恢复](../skills/multi-agent-sync/references/migration.md)。

Windows 使用 `py -3`，macOS/Linux 使用 Python 3.10+ 的 `python3`。
安装及同步无需联网；兼容 Python 3.10 的 TOML 库已附许可证随技能分发。
路径必须为项目内 POSIX 相对路径，不允许符号链接。可移植性检查读取清单中的
源文件；生成文件的格式测试不能替代真实 agent 的加载、技能发现与 hook 触发测试。

## Agent Profile Model

每个 agent profile 只描述目标项目里的目录布局：

| 字段 | 含义 | 示例 |
| --- | --- | --- |
| `skills_dir` | skill 模板安装目录 | `.agent/skills` |
| `rules_dir` | agent 专属规则目录 | `.agent/rules` |
| `scripts_dir` | 受管检查和辅助脚本目录 | `.agent/scripts` |
| `hooks_dir` | agent hook 脚本目录 | `.agent/hooks` |
| `entry_file` | 项目入口规则文件 | `AGENTS.md` |

内置 profile：

```text
codex   -> .agents/skills + .codex/rules + .codex/hooks + AGENTS.md
claude  -> .claude/skills + .claude/rules + .claude/hooks + CLAUDE.md
codebuddy -> .codebuddy/skills + .codebuddy/rules + .codebuddy/hooks + CODEBUDDY.md
cursor  -> .cursor/skills + .cursor/rules + AGENTS.md
gemini  -> .gemini/skills + .gemini/rules + GEMINI.md
github-copilot -> .github/skills + .github/instructions + .github/copilot-instructions.md
cline   -> .cline/skills + .clinerules + AGENTS.md
roo-code -> .roo/skills + .roo/rules + AGENTS.md
windsurf -> .windsurf/skills + .windsurf/rules + AGENTS.md
opencode -> .opencode/skills + .opencode/rules + AGENTS.md
qwen-code -> .qwen/skills + .qwen/rules + QWEN.md
generic -> .agent/skills + .agent/rules + .agent/hooks + AGENTS.md
```

第三方 agent 不需要修改模板内容，只需要指定自己的目录：

```bash
python3 templates/self-learning/install.py --target . --custom-agent myagent:.my-agent/skills:.my-agent/hooks
python3 templates/env/install.py --target . --custom-agent myagent:.my-agent:INSTRUCTIONS.md
bash skills/prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh --apply --platform none --agent myagent,.my-agent,INSTRUCTIONS.md --with-skill --target .
bash skills/workflow-todo-state/scripts/install.sh . --agent-dir .my-agent --entry-file INSTRUCTIONS.md --with-skill --init-layout --update-agents
python3 skills/sync-skill-registry/scripts/sync_skill_registry.py --root . --skills-dir .my-agent/skills --registry-file .my-agent/rules/common/skill-invocation.md --create --with-skill --dry-run
```

确认注册表预览后，去掉 `--dry-run` 执行；首次应用会复制 `sync-skill-registry` skill。

需要在多个安装器中复用同一布局，或路径包含 Windows 盘符冒号时，使用与 `profiles/*.yaml` 相同的 scalar YAML profile：

```bash
python3 templates/self-learning/install.py --target . --profile-file /path/to/myagent.yaml
python3 templates/env/install.py --target . --profile-file /path/to/myagent.yaml
```

## Template Portability Rules

- Shared skill logic lives inside the skill directory.
- Agent-specific metadata stays isolated, for example `agents/openai.yaml`, `.claude/settings.json`, or a third-party hook config.
- Environment-variable rules and check scripts live under `templates/env/`; install them into the target profile rather than keeping a top-level `env/` directory.
- Entry files should contain small routing snippets and point to rule files instead of duplicating long rules.
- Generated sections must be marker-delimited or heading-delimited so scripts can update only their owned block.
- Paths stored inside templates and generated hook commands should be project-relative, not absolute.

## Operating System Rules

- Python utilities should use `pathlib` and UTF-8 reads/writes.
- Shell utilities should use `/usr/bin/env bash` only when Bash features are required.
- POSIX-compatible hooks should use `/usr/bin/env sh`.
- Avoid macOS-only commands and BSD-only flags when a Python implementation is reasonable.
- Native Windows agents should prefer Python hooks such as `read_learnings.py`; Bash scripts are expected to run in Linux, macOS, WSL, or Git Bash.
- `scripts/install.py` is the cross-platform coordinator: it uses the running Python interpreter for Python components and searches `PATH` plus common Git for Windows locations for Bash when a selected component needs it.
- `SessionStart` hook 以 Python 命令写入各 profile 的本机 settings 文件。
  bootstrap 使用当前 `sys.executable`，因此生成内容可以包含本机绝对路径；
  这些 settings 文件必须保持忽略，不能成为可移植源文件。

## Adding A New Agent

1. Choose a project-relative agent directory, such as `.my-agent`.
2. Decide the entry file, such as `INSTRUCTIONS.md`.
3. Install templates with custom profile arguments.
4. Wire copied hook scripts into that agent's hook/config mechanism.
5. Run the check/dry-run command for each installed component.
6. Document any platform-specific metadata that must not be synchronized to other profiles.

## Compatibility Checks

Useful validation commands:

```bash
python3 -m py_compile scripts/install.py templates/self-learning/install.py templates/self-learning/hooks/read_learnings.py
python3 -m py_compile templates/env/install.py
bash -n templates/cache/prompt-cache-bootstrap.sh skills/workflow-todo-state/scripts/install.sh
bash templates/cache/prompt-cache-bootstrap.sh --check --platform none --agent generic,.agent,AGENTS.md --target /path/to/project
python3 skills/sync-skill-registry/scripts/sync_skill_registry.py --profile generic --root /path/to/project --dry-run
scripts/validate.sh
```
