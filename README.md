# Agent Template Kits

用一条命令为项目配置 Codex 和 Claude Code。两个客户端共用任务、开发进度和工作流，Rulesync 从项目内的 `.ai/` 生成各端配置。还可以按需启用 CodeBuddy，或沿用支持 12 种布局的组件安装器。

当前目标版本：`v0.1.0` 发布候选。

## Source Of Truth

```text
skills/ + templates/ + profiles/ + docs source
                    │
                    ├── scripts/install.py init ──> 目标项目 .ai/ + docs/ai/ ──> Rulesync
                    ├── scripts/install.py --profile … ──> 按组件安装
                    └── scripts/sync-runtime-skills.py ──> 本机 Agent runtime
```

- `skills/`、`templates/` 和 `profiles/` 是公共 canonical source；`agent-sync.json` 明确声明共享资产、目标和生成方式。
- `.agents/skills/`、`.claude/skills/`、`.codebuddy/skills/` 是 gitignored runtime adapters，克隆后生成。
- `skills-lock.json` 中的第三方开发 skills 固定 upstream commit、许可证和内容哈希；它们不是公共 canonical packages。
- runtime 不得反向成为 canonical source，也不得通过 tracked symlink 暴露为 `skills/*`。

## 要求

新项目的初始化、同步和工作流使用 Python 3.10+ 和固定版本的 Rulesync。可直接在 PowerShell、macOS 或 Linux 终端运行。下表也列出了旧版组件和模板仓库本身的工具要求。

| 工具 | 要求 |
| --- | --- |
| Python | 3.10+ |
| Git | 建议安装；安全审计需要 |
| Bash | 旧版 Shell 组件及仓库验证需要 |
| ripgrep (`rg`) | strict env 检查需要 |
| Perl | 旧版工作流与安全检测需要 |

## 快速开始

### 初始化新项目或接入已有代码

```bash
git clone https://github.com/Treasoni/Agent-Template-Kits.git
cd Agent-Template-Kits

python3 scripts/install.py init --target ../my-project --apply --yes
```

目标目录缺失时自动创建。去掉 `--apply --yes` 可只读预览。默认启用 Codex 和 Claude Code，首次或后续初始化时加 `--with-codebuddy` 可启用第三端。仅在可信项目启用 Hooks。

初始化器优先使用 PATH 中与版本锁一致的 Rulesync 或已校验的缓存。缺失时仅在应用阶段下载[官方独立程序](https://github.com/dyoshikawa/rulesync/releases)并校验 SHA-256。可加 `--offline` 禁止下载。业务项目无需安装 Node。

在新项目根目录打开客户端。日常从 `docs/ai/tasks.md` 和 `docs/ai/progress.md` 接手任务。新克隆先运行 sync。修改 `.ai/` 后在该项目中执行以下命令。

```bash
cd ../my-project
python3 .ai/agent.py preview
python3 .ai/agent.py sync
python3 .ai/agent.py check
```

Windows PowerShell 可使用 `py -3` 或 `python` 替换 `python3`。用 `python3 .ai/agent.py doctor` 确认解释器、平台和 Rulesync 版本。参见[平台与版本维护指南](docs/PORTABILITY.md)。

移除技能、角色、Hook 或 MCP 后，默认同步保留旧资源，`check` 会提示 `[STALE]`。用 `python3 .ai/agent.py preview --prune` 核对，再用 `python3 .ai/agent.py sync --prune` 清理未修改的受管项。Git 已跟踪本机 Hook 配置时，先按[迁移说明](docs/PORTABILITY.md)处理。

遇到中断，运行 `python3 .ai/agent.py recover` 预览恢复清单，确认后追加 `--apply`。首次安装未完成可在模板仓库使用 `python3 scripts/install.py recover --target ../my-project`。

### 从需求到交接

小修复登记任务并做针对性检查。新功能和跨模块重构使用 development，明确要求发版时使用 release。完整流程通过同一任务编号恢复。示例在目标项目根目录执行。

```bash
python3 .ai/agent.py workflow open development T-01
python3 .ai/agent.py workflow start development T-01 P0
python3 .ai/agent.py workflow show development T-01
```

按 `.ai/guides/development.md` 逐阶段完成任务。审阅并配置 `.ai/verification.json` 后，使用 `python3 .ai/agent.py verify --run development T-01` 记录实际验证结果。开发 P3、发布 P2 必须取得有效验证记录或登记限时豁免后才能推进。源码或验证配置变化、验证失败后需重新验证。单独执行 verify 可验证项目。check 仅检查配置，业务检查列表为空时 verify 返回非零。

安装器在临时目录内检查差异，冲突会列出路径并阻止写入。遇到问题请查阅[详细指南](docs/USER_GUIDE.html)。

### 前端界面设计

Rulesync 项目通过 `init` 或 `update` 获得内置技能 [atk-frontend-design](docs/USER_GUIDE.html#2-9-前端界面设计)。它优先沿用项目的设计规范和组件，支持只做规划、开发界面或单独审查。

可以直接说“沿用现有组件改造订单列表，让手机用户也能筛选订单”。自动选用技能取决于客户端和模型，也可以在请求中明确指定 `atk-frontend-design`。

### 一条命令维护 Rulesync

在模板仓库中按需选择一条。省略操作默认为 check，省略 --apply 只预览。

```bash
python3 scripts/install.py rulesync check
python3 scripts/install.py rulesync upgrade --apply
python3 scripts/install.py rulesync rollback --apply
```

升级自动获取最新稳定版和五个平台的校验值，验证双端及三端配置后更新 `templates/starter/ai/rulesync.lock.json`。已创建的项目不会被批量改写。

在独立项目中使用 `python3 .ai/agent.py rulesync` 加相同操作。旧版 Rulesync 项目先从模板执行一次 `python3 scripts/install.py update --target ../my-project --apply --yes`。项目自己升级或回退后会保持独立版本。模板更新时加 `--follow-template` 可恢复跟随。详情见[版本维护指南](docs/PORTABILITY.md)。

### 原有项目按组件安装

已经使用 `agent-sync.json` 的项目继续使用原命令。两种方式分别管理各自的客户端配置。在模板仓库中执行以下命令。

```bash
export TARGET=/absolute/path/to/your-project
test -d "$TARGET"

# 自动检测，只读
python3 scripts/install.py --target "$TARGET" --detect

# 预览安装计划
python3 scripts/install.py --target "$TARGET" --use-detected

# 明确确认后安装选中的能力
python3 scripts/install.py \
  --target "$TARGET" \
  --use-detected \
  --components self-learning,env,registry \
  --apply --yes
```

安装器默认 dry-run；`--overwrite`、`--force-workflow` 和 `--force-manifest-platform` 必须显式给出。应用后先检查目标项目的 `git diff`。

## 本仓库 Runtime Bootstrap

公共 canonical core 的生成不依赖网络：

```bash
# 生成 Codex 与 Claude Code runtime adapters
python3 scripts/sync-runtime-skills.py --apply

# 检查本机 adapters
python3 scripts/sync-runtime-skills.py --check

# 可选：下载并校验锁定的第三方开发 skills
python3 scripts/sync-runtime-skills.py --apply --with-external
```

两个同步入口使用 `multi-agent-sync` 的同一个生成引擎和 `.agent-sync/local/state.json`。已有不同内容会报告冲突；额外文件始终保留。删除共享源后先预览 `--check --prune`，再用 `--apply --prune` 清理未修改的历史受管文件。旧 runtime 状态没有文件指纹，不能直接授权覆盖；迁移见 [说明](skills/multi-agent-sync/references/migration.md)。

外部 source 缓存在 `.agent-runtime/cache/`。离线重建可使用 `--with-external --offline`；缓存缺失时会明确失败。

## 功能组件

| 组件 | 用途 |
| --- | --- |
| `self-learning` | 安装经验库、digest、maintain-learnings 和会话 hook |
| `env` | 安装 `.env.example` 维护规则与 strict 检查器 |
| `prompt-cache` | 安装 prompt-cache skill、规则和可选观测合同 |
| `workflow` | 安装 recoverable workflow、routing 和 quality-gated 状态脚本 |
| `registry` | 生成并维护 skill invocation registry |
| `manifest-platform` | 安装 Agent 资产 manifest registry |
| `multi-agent-sync` | 从独立共享源安全生成跨 profile 配置，检测冲突并支持恢复 |

安全审计是独立的 canonical skill：

```bash
# 默认凭证扫描
skills/security-secret-audit/scripts/audit-secrets.sh

# PR/CI 项目风险门禁；不扫描 Git 历史
skills/security-secret-audit/scripts/audit-secrets.sh --project --strict

# 仅在泄漏调查时扫描历史
skills/security-secret-audit/scripts/audit-secrets.sh --history
```

审计输出只包含 scope、路径、行号和规则名，不输出匹配内容。`--fix` 只维护标记的本地凭证 ignore block，且必须与 `--project` 一起使用；CI 不应运行 `--fix`。

## Profile 支持级别

- Tier 1：Codex、Claude Code、CodeBuddy。执行 Ubuntu、macOS、Windows 安装与更新验证。
- Tier 2：Cursor、Gemini、GitHub Copilot、Cline、Roo Code、Windsurf、OpenCode、Qwen Code、generic。执行 profile contract 与 Linux smoke test。

所有内置布局见 [profiles/README.md](profiles/README.md)。

## 更新已有安装

统一安装器把安装选项与受管文件指纹保存在目标项目的 `.agent-template-kits/install-state.json`。在模板仓库中运行以下命令，更新时沿用已安装的模式。

```bash
python3 scripts/install.py update --target "$TARGET"
python3 scripts/install.py update --target "$TARGET" --apply --yes
```

Rulesync 项目保留已填写的记忆和经验，遇到双方同改的模板文件会停止并提示手动合并。原组件安装器支持逐项 `--accept <path>` 并在应用前备份。

## 仓库验证

```bash
scripts/validate.sh
bash .codex/scripts/check-env-template.sh --strict
bash .codex/scripts/sync-workflow-routing.sh --check
python3 scripts/validate-profiles.py
python3 scripts/sync-runtime-skills.py --validate
python3 scripts/check-docs.py
skills/security-secret-audit/scripts/audit-secrets.sh --project --strict
git diff --check
```

Workflow 最终阶段只有在 state frontmatter 设置 `quality_gate: passed` 后才能完成。临时 waiver 必须同时记录 owner 和 due date。

## 文档

- [完整功能与使用文档](docs/Agent%20Template%20Kits%20%E2%80%94%20%E5%8A%9F%E8%83%BD%E4%B8%8E%E4%BD%BF%E7%94%A8%E6%96%87%E6%A1%A3.md)
- [生成的 HTML 用户指南](docs/USER_GUIDE.html)
- [可移植性与平台差异](docs/PORTABILITY.md)
- [发布流程](RELEASING.md)
- [变更记录](CHANGELOG.md)

`docs/Agent Template Kits — 功能与使用文档.md` 是完整用户文档的 canonical source；HTML 由 `scripts/render-user-guide.py` 确定性生成。

## License

[MIT](LICENSE)
