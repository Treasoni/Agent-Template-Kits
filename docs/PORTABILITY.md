# Portability Guide

本仓库的目标是让模板能迁移到不同 agent、不同仓库、不同操作系统，而不是只服务某一个本地工具。

## 新项目的跨平台使用

新项目使用 Python 3.10+。macOS 和 Linux 用 `python3`，Windows PowerShell 用 `py -3` 或 `python`。初始化、工作流、配置检查和同步不依赖 Bash、Perl 或 Node.js。业务检查的依赖由项目决定。原有按组件安装和仓库完整验证仍需相应的 Shell 工具。

| 系统 | 固定下载的 CPU 架构 | 注意事项 |
| --- | --- | --- |
| macOS | Apple Silicon、Intel | 系统 Python 可能低于 3.10，先核对版本 |
| Linux | x64、ARM64 | 用 doctor 确认二进制能在当前发行版运行 |
| Windows | x64 | ARM64 需提前在 PATH 提供可运行的同版本程序，缺失时不会下载其他架构 |

存在下载项仅表示模板有对应的固定校验值。三系统 CI 按 Python 3.10 和当前 3.x 测试，具体 CPU、客户端信任和实际 Hook 触发仍需在使用环境核对。

```powershell
py -3 scripts/install.py init --target "../我的项目 demo" --apply --yes
Set-Location "../我的项目 demo"
py -3 .ai/agent.py doctor
py -3 .ai/agent.py sync --offline
py -3 .ai/agent.py check
```

共享文本兼容 LF 和 CRLF，二进制资源仍按字节比较。内置 Hook 的绝对路径仅在本机客户端配置中生成。移动项目或更换解释器后重新运行 sync。新机器先执行一次允许下载的 sync，离线使用需预备已校验的缓存或同版本可执行文件。

## 本机配置与更新保护

- 内置 Hook 和锁文件包含解释器路径。项目在 Git 工作区内时，需要可用的 Git 检查索引，包含上级目录是仓库的情形。若客户端设置、Hook 锁或本机归属记录已被跟踪，先备份私人信息，将团队配置迁到 `.ai/`。与团队确认后仅对报错路径执行例如 `git rm --cached -- .claude/settings.json`，检查暂存差异及忽略规则，再重新预览。模板不会修改 Git 索引。
- 共享的 `rulesync.jsonc`、`.ai/hooks.jsonc` 和 `.ai/mcp.jsonc` 支持行注释、块注释与尾逗号。只在临时目录内转换格式和渲染本机命令。自检会检查内置 Hook 的脚本和工作流运行文件的命名规则。
- 删除或重命名资源后，先预览 `python3 .ai/agent.py preview --prune`，核对后运行 `python3 .ai/agent.py sync --prune` 和 `python3 .ai/agent.py check`。默认保留旧资源。旧版缺少单条指纹的自定义 Hook 需人工核对，尤其是 CodeBuddy 的原有命令。未识别的本地条目会保留。
- 初始化、同步与项目版本切换在写入前加本机锁并保存恢复记录。普通写入异常会尝试回滚。进程中断后先运行 `python3 .ai/agent.py recover`，核对后追加 `--apply`。若安装尚未完成，从模板使用 `python3 scripts/install.py recover --target ../my-project` 及其 `--apply` 模式。中断后另有改动时先备份并解决冲突。`.agent-template-kits/local/` 可能包含临时私人配置，禁止分享或提交。
- 旧组件安装器只在布局和组件涉及的目录内演练更新。业务源码、依赖或虚拟环境中的无关链接不影响更新，受管目录中的符号链接和 Windows 重解析点仍会被拒绝。

## Rulesync 升级、回退和功能扩展

模板使用 `templates/starter/ai/rulesync.lock.json`，独立项目使用 `.ai/rulesync.lock.json`。current 记录版本和五个平台的 SHA-256，history 保存历史版本。两个入口共用同一套命令，按需执行其中一条。

| 目的 | 模板仓库 | 已初始化的业务项目 |
| --- | --- | --- |
| 查看当前、最新稳定版和可回退版本 | `python3 scripts/install.py rulesync check` | `python3 .ai/agent.py rulesync check` |
| 升级到最新稳定版 | `python3 scripts/install.py rulesync upgrade --apply` | `python3 .ai/agent.py rulesync upgrade --apply` |
| 回退一个版本 | `python3 scripts/install.py rulesync rollback --apply` | `python3 .ai/agent.py rulesync rollback --apply` |

- 默认仅预览。check 联网查询[官方发布记录](https://github.com/dyoshikawa/rulesync/releases)。check --offline 仅显示本机状态。指定稳定版可在 upgrade 后追加 `--version X.Y.Z`。upgrade 拒绝降级。
- 升级从 GitHub 官方仓库读取同一 tag 的 SHA256SUMS，核对清单及五个二进制的 GitHub 摘要。下载到版本隔离的缓存后再次验证本机程序的 SHA-256 和版本。详见[官方校验说明](https://rulesync.dyoshikawa.com/getting-started/installation)。缺少资产、校验失败或同版本摘要变化都会阻止更新。普通 init 和 sync 始终使用锁定版本。
- 模板升级和回退会先在临时目录演练双端与三端生成，独立项目使用自己的配置和已启用客户端。候选程序必须通过生成、一致性检查及 doctor --strict。53.0.0 的 generate 缺少 --strict，其余版本保持严格生成。失败时保留当前锁与项目文件，已校验的下载可能保留在本机缓存。
- 回退使用 history 中最近一条记录，按当前共享源重新生成。不会撤销业务代码和记忆。没有历史时明确报错。已有缓存可加 `--offline`，缓存缺失时去掉该选项以按旧锁下载。历史只包含该项目实际切换过的版本，新项目从空历史开始。
- 模板维护者提交版本锁前运行 `./scripts/validate.sh` 和三平台 CI。升级模板不批量修改旧项目。业务项目独立升级或回退后，将版本锁、安装记录和入口变化一起提交，保留本机设置在 Git 之外。
- 早期 Rulesync 项目通过下方的 update 接入命令。已有独立版本会被保留，明确希望恢复跟随模板时在 update 后追加 `--follow-template`。采用旧版 Python 多端同步的项目继续沿用原有命令。

```bash
python3 scripts/install.py update --target ../my-project
python3 scripts/install.py update --target ../my-project --apply --yes
cd ../my-project
python3 .ai/agent.py doctor
python3 .ai/agent.py check
```

项目自己的规则、技能和角色直接维护在 .ai 下。多项目通用的合并策略、路径处理和检查优先放入模板适配层。涉及上游生成器行为时，先用无私有信息的最小项目复现，向 [Rulesync Issues](https://github.com/dyoshikawa/rulesync/issues) 提交环境、命令、预期和实际输出，必要时贡献 PR。紧急修复可以在独立 fork 维护最小补丁，使用独立版本号，显式替换下载来源、平台校验值和测试，避免与官方版本混用。上游合并并发布后切回官方版本。不要直接修改缓存程序或生成的客户端副本。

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
