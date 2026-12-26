# Agent Template Kits — 功能与使用文档

> 版本：`v0.1.0` 发布候选基线
> 适用对象：需要在 AI 编程助手中引入工程化能力的开发团队  
> 文档定位：面向客户的产品功能说明 + 快速上手指南

---

## 目录

1. [产品概述](#1-产品概述)
2. [核心功能](#2-核心功能)
3. [支持的 AI 编程助手](#3-支持的-ai-编程助手)
4. [运行环境要求](#4-运行环境要求)
5. [快速开始](#5-快速开始)
6. [统一安装器详解](#6-统一安装器详解)
7. [各功能模块详解](#7-各功能模块详解)
8. [自定义 Agent 接入](#8-自定义-agent-接入)
9. [更新已安装的模板](#9-更新已安装的模板)
10. [安全与幂等性保障](#10-安全与幂等性保障)
11. [验证与质量检查](#11-验证与质量检查)
12. [常见问题](#12-常见问题)
13. [目录结构参考](#13-目录结构参考)
14. [发布流程](#14-发布流程)

---

## 1. 产品概述

Agent Template Kits 是一组**可移植、可安装**的 AI Agent 工程模板。它不是需要部署的应用，而是一套"模板源"——你将它克隆到本地，然后通过安装器把所需能力写入你的目标项目。

### 解决什么问题

| 痛点 | 本产品提供的方案 |
|------|------------------|
| AI 编程助手每次会话从零开始，不记住历史经验 | **自学习系统**：自动读取经验库，持续积累规则与纠错记录 |
| 提示词结构混乱，LLM 缓存命中率低，调用成本高 | **提示缓存优化**：规范提示布局，降低 token 消耗和延迟 |
| 环境变量管理混乱，容易泄露密钥 | **环境变量规范**：统一 `.env.example` 维护，自动检查缺失和可疑凭证 |
| 长任务中断后无法恢复，缺乏流程管控 | **可恢复 Workflow**：基于状态机的阶段管理，支持中断恢复 |
| 技能散落各处，无法统一管理 | **技能注册表**：自动扫描和同步所有 SKILL.md 元数据 |
| 提交代码前没有密钥安全检查 | **密钥审计**：扫描 Git 工作树中的 API Key、Token、密码和私钥 |
| 多个 AI 助手之间配置不同步，手动维护易出错 | 新项目由 Rulesync 从 `.ai/` 生成，原有项目可沿用 `agent-sync.json` |
| 缺乏资产版本和权限的可验证合同 | **Manifest Platform**：为 workflow、skill、hook 建立可验证的注册表与权限合同 |

### 设计理念

- **模板源而非应用**：克隆后安装到目标项目，不改动目标项目已有结构
- **安全优先**：所有操作默认 dry-run 预览，确认后才执行
- **幂等可重复**：安装器可安全重复执行，不会覆盖已有定制内容
- **分级支持**：Codex、Claude Code、CodeBuddy 为 Tier 1；其余 profile 为 contract-tested Tier 2
- **可追溯更新**：通过 `install-state.json` 记录已安装的 profile、组件和文件指纹，安全更新时能区分模板变更与项目定制内容

---

## 2. 核心功能

本产品包含 **8 大功能模块**，可单独安装，也可组合使用：

### 2.1 自学习系统（Self-Learning）

让 AI 编程助手在每次会话开始时自动加载历史经验。

- **`digest` 技能**：记录本次任务中真实发生的学习点和错误
- **`maintain-learnings` 技能**：当经验库变长或错误反复出现时，先修源头（skill/模板/hook/规则），再归档已解决记录
- **自动加载 Hook**：会话启动时自动读取 `.learnings/RULES.md`、`ERRORS.md` 和最近的 `LEARNINGS.md`
- `maintain-learnings` 只维护经验库，不承担 profile 同步职责

### 2.2 提示缓存优化（Prompt Cache Optimizer）

审计并优化 LLM 提示缓存命中率、输入 token、延迟与调用成本。

- 安装提示缓存规则和入口文件引用
- 审计高频请求：检查稳定前缀、动态字段位置、不必要的全文件加载
- 可选可观测性：安装调用事件 schema（`/.llm/prompt-cache/`）和回归样本模板
- 提供设计原理、反例、指标与落地检查清单

### 2.3 环境变量规范（Env Template）

统一 `.env.example` 的创建、更新和审计方式。

- 安装规则文件和检查脚本到目标项目
- **默认模式**：阻止缺失变量和可疑凭证
- **严格模式**（`--strict`）：未被代码引用的模板变量也视为失败
- 保障环境变量模板最小化、项目专属、无真实密钥

### 2.4 可恢复 Workflow（Workflow Todo State）

为长任务提供基于状态机的可恢复工作流管理。

- 创建可复用的命名工作流定义（`workflow.md` + `routing.yaml`）
- 生成人类可读的 Markdown 清单 + 机器可读的 YAML 前置元数据
- 通过 `todo-state.sh` 脚本确定性更新阶段状态
- 支持阶段流转：`未开始 → 进行中 → 已完成 / 跳过 / 阻塞`
- 中断后可检查 YAML 前置元数据和当前阶段，安全恢复
- 最终阶段只有在 `quality_gate: passed` 后才能完成；临时豁免必须记录 owner 和 due date

### 2.5 技能注册表同步（Skill Registry）

自动扫描和同步所有 SKILL.md 元数据到注册表。

- 扫描 `*/SKILL.md` 的 YAML frontmatter（name, description, category）
- 自动更新 `skill-invocation.md` 中的技能表格
- 智能比较：新增、更新、删除、保留——四类操作精确处理
- 只管理受管区域，不影响手工维护的内容

### 2.6 密钥安全审计（Security Secret Audit）

在提交前扫描 Git 工作树中的暴露凭证。

- 三种扫描范围：当前文件 / staged 内容 / Git 全历史
- 检测项：API Key、Token、密码、私钥、JWT 等
- **安全输出**：报告只包含文件、行号和规则名，绝不输出凭证原文
- 退出码语义明确：`0` 通过、`2` 发现凭证、`1` 扫描器错误

### 2.7 多 Agent 同步（Multi-Agent Sync）

跨 profile 共享配置的唯一同步器。

- 按共享清单从独立源同步 skills、rules、hooks、scripts、workflows 和 MCP 配置
- 支持 6 种同步范围：`skills`、`rules`、`hooks`、`scripts`、`workflows`、`mcp`
- 先用 `--check` 审阅漂移，再只对受影响 scope 使用 `--apply`
- `bootstrap.py` 根据当前主机 Python 解释器生成本机 hook 配置（`hooks.json` / `settings.json`），这些文件被 gitignored
- `validate_portability.py` 验证交付目标平台的可移植性
- 路径安全：所有 profile 路径必须是非空、项目相对的 POSIX 路径，拒绝绝对路径、`..` 和反斜杠

### 2.8 Agent Manifest Platform

为 workflow、skill、hook 和 subagent 建立可验证的注册表与权限合同。

- 通过 `manifest-registry.py validate` 发现缺失 manifest、无效入口或不允许的权限
- 声明最窄的真实权限（manifest 请求权限，由 host 运行时强制执行）
- 支持依赖 ID 引用，但仅在被引用的 manifest 存在后才可添加
- `manifest-registry.py init` 可创建初始 manifest 供后续细化

### 2.9 前端界面设计

`atk-frontend-design` 适用于个人博客与作品集、产品官网与宣传页、管理后台与仪表盘、SaaS 与工具类应用，以及已有项目改造。它优先沿用项目的品牌、组件和技术栈。

| 任务 | 技能如何协助 |
| --- | --- |
| 只做规划 | 明确目标用户和主要操作，给出页面结构、视觉方向和验收要点 |
| 开发界面 | 复用现有组件实现页面，检查窄屏布局、键盘操作，以及加载中、无数据和出错时的界面 |
| 单独审查 | 按影响程度列出问题、依据和修复建议，注明未验证项 |

只做规划或单独审查时，技能不会修改项目代码。可以直接描述任务。若客户端或模型没有自动选用技能，可以明确说“请用 `atk-frontend-design` 只审查订单列表，检查手机上能否清除筛选条件，以及没有结果时用户能做什么”。

Rulesync 项目执行 `init` 或 `update` 时会获得 `.ai/skills/atk-frontend-design/`。模板仓库通过 `agent-sync.json` 同步这项技能，旧版组件安装器的选项保持不变。

技能使用本地 Markdown 指南，无需额外下载插件或设计数据库。视觉设计参考 [Anthropic 的 frontend-design](https://github.com/anthropics/skills/tree/main/skills/frontend-design)，界面审查借鉴 [Impeccable](https://github.com/pbakaus/impeccable)。

---

## 3. 支持的 AI 编程助手

本产品内置 **12 种** Agent Profile。Tier 1（Codex、Claude Code、CodeBuddy）执行跨系统安装与升级验证；其余 profile 属于 Tier 2，执行布局合同与 smoke test：

| Profile | Skills 目录 | Rules 目录 | Hooks | 入口文件 |
|---------|------------|-----------|-------|---------|
| `codex` | `.agents/skills` | `.codex/rules` | `.codex/hooks` | `AGENTS.md` |
| `claude` | `.claude/skills` | `.claude/rules` | `.claude/hooks` | `CLAUDE.md` |
| `codebuddy` | `.codebuddy/skills` | `.codebuddy/rules` | `.codebuddy/hooks` | `CODEBUDDY.md` |
| `cursor` | `.cursor/skills` | `.cursor/rules` | — | `AGENTS.md` |
| `gemini` | `.gemini/skills` | `.gemini/rules` | — | `GEMINI.md` |
| `github-copilot` | `.github/skills` | `.github/instructions` | — | `.github/copilot-instructions.md` |
| `cline` | `.cline/skills` | `.clinerules` | — | `AGENTS.md` |
| `roo-code` | `.roo/skills` | `.roo/rules` | — | `AGENTS.md` |
| `windsurf` | `.windsurf/skills` | `.windsurf/rules` | — | `AGENTS.md` |
| `opencode` | `.opencode/skills` | `.opencode/rules` | — | `AGENTS.md` |
| `qwen-code` | `.qwen/skills` | `.qwen/rules` | — | `QWEN.md` |
| `generic` | `.agent/skills` | `.agent/rules` | `.agent/hooks` | `AGENTS.md` |

未在列表中的 Agent 可使用 `generic` profile，或按 [第 8 节](#8-自定义-agent-接入) 创建自定义 Profile。

自动检测器会忽略仅有 `AGENTS.md` 文件的项目，因为该文件名是通用入口，不足以判断具体运行时。

---

## 4. 运行环境要求

| 工具 | 用途 | 要求 |
|------|------|------|
| **Git** | 克隆模板、密钥审计 | 建议安装 |
| **Python 3.10+** | 安装器、hooks、注册表 | 必需 |
| **Bash** | Shell 安装器和检查脚本 | Linux、macOS、WSL 或 Git Bash |
| **ripgrep (`rg`)** | 严格 env 检查 | 使用 env 检查时必需 |
| **Perl** | 旧版 workflow 状态和密钥检测 | 使用对应组件时必需 |

> **Windows 用户**可在 PowerShell 使用 `py -3` 或 `python`。新项目日常工作仅依赖 Python 3.10+ 和锁定版本的 Rulesync。旧版 Bash 组件需要 Git Bash 或 WSL。

---

## 5. 快速开始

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

### 一条命令维护 Rulesync

在模板仓库中按需选择一条。省略操作默认为 check，省略 --apply 只预览。

```bash
python3 scripts/install.py rulesync check
python3 scripts/install.py rulesync upgrade --apply
python3 scripts/install.py rulesync rollback --apply
```

升级自动获取最新稳定版和五个平台的校验值，验证双端及三端配置后更新 `templates/starter/ai/rulesync.lock.json`。已创建的项目不会被批量改写。

在独立项目中使用 `python3 .ai/agent.py rulesync` 加相同操作。旧版 Rulesync 项目先从模板执行一次 `python3 scripts/install.py update --target ../my-project --apply --yes`。项目自己升级或回退后会保持独立版本。模板更新时加 `--follow-template` 可恢复跟随。详情见[版本维护指南](PORTABILITY.md)。

### 日常协作

| 位置 | 使用方式 |
| --- | --- |
| `.ai/rules/00-project.md` | 共享入口。Rulesync 维护各端入口的标记区，手写内容放在标记外 |
| `.ai/skills/` 和 `.ai/subagents/` | 维护技能与角色。初始技能包括 atk-frontend-design、digest、maintain-learnings 和 prompt-cache-optimizer |
| `.ai/hooks.jsonc` 和 `.ai/mcp.jsonc` | 配置会话开始提醒和共享服务。可按 `.ai/guides/sync.md` 启用 Codex 会话结束时的只读 Git 提醒 |
| `.ai/workflows/` | development 管理完整功能，release 管理发版，shared-assets 用于共享配置变更 |
| `.ai/verification.json` | 显式声明项目检查，初始列表为空 |
| `docs/ai/` | tasks、progress 用于日常交接，overview、architecture、decisions、issues、changelog 按需维护 |
| `.learnings/` | 记录经验、错误和已提炼的规则 |

开发前查看任务和进度，按唯一编号登记负责人、状态和修改范围。只读咨询无需登记。暂停或完成时记录实际验证结果、未验证项、阻塞和下一步。任务状态可选待处理、进行中、阻塞、已完成。新项目允许任务表为空。

preview 在临时目录演练生成，列出变更路径。sync 同步索引、路由和客户端文件。check 检查文件差异、工作流结构、已声明 Manifest 的依赖、可移植性和项目记忆。检查出错返回非零状态。新增技能可以先不写 Manifest，已声明的依赖必须存在且不形成环。可单独运行以下只读检查。

```bash
python3 .ai/scripts/sync_skill_registry.py --check
python3 .ai/agent.py doctor
python3 .ai/agent.py preview
python3 .ai/agent.py check
```

### 清理与中断恢复

删除或改名后，普通同步会保留旧资源并显示 `[STALE]`，check 返回非零。先审阅预览清单，确认后执行清理。工具按文件、入口标记区、Hook 或 MCP 服务核对指纹，保留私人扩展。旧版本没有指纹的自定义 Hook 需单独核对。清理后重载客户端。

```bash
python3 .ai/agent.py preview --prune
python3 .ai/agent.py sync --prune
python3 .ai/agent.py check
```

写入会加锁，异常时尝试回滚。进程中断后先运行 `python3 .ai/agent.py recover`，核对清单后追加 `--apply`。首次初始化未完成可在模板仓库使用 `python3 scripts/install.py recover --target ../my-project`，确认后同样追加 `--apply`。中断后发生人工改动时先备份并核对冲突。不要提交或分享 `.agent-template-kits/local/`。

三个 JSONC 配置文件支持注释和尾逗号。check 会检查运行文件命名、内置 Hook 脚本以及本机配置是否已被 Git 跟踪。索引冲突处理见[可移植性说明](PORTABILITY.md)。

### 分级工作流与质量检查

小修复和文档调整轻量登记、验证并交接。新功能、复杂修改、跨模块重构依次完成需求确认、方案设计、开发实施、测试验证、审查验收、完成交接。仅在用户明确要求发布时启动 release，核对版本、变更、回滚与授权。流程不会自动提交、打标签、推送或部署。

```bash
python3 .ai/agent.py workflow open development T-01
python3 .ai/agent.py workflow start development T-01 P0
python3 .ai/agent.py workflow complete development T-01 P0
python3 .ai/agent.py workflow show development T-01
```

同一任务用 open 恢复。遇到阻塞可用 `workflow block development T-01 P1 "等待确认"`，恢复时 start 同一阶段。skip 要求说明原因，最终阶段不可跳过。运行文件保存在本机 workspace/workflow-runs/。同一工作区的不同客户端共用运行文件和七份项目记忆。跨机器交接时另行同步需要恢复的运行文件。

审阅 `.ai/verification.json` 后按技术栈选取适用的检查。以下各项是独立示例，平台键可用 windows、linux、darwin 和 default。

```json
{
  "checks": [
    {"name": "unit", "command": ["python", "-m", "unittest", "discover"]},
    {"name": "node", "command": {"default": ["npm", "test"], "windows": ["npm.cmd", "test"]}},
    {"name": "go", "command": ["go", "test", "./..."]}
  ]
}
```

只在可信项目运行 `python3 .ai/agent.py verify`。它先执行 check，再在项目根目录按顺序运行参数数组，默认不启用 Shell。python 和 python3 使用当前解释器。空配置、命令缺失和执行失败均返回非零。check、同步和安装不会执行这些业务命令。

完整任务使用 `python3 .ai/agent.py verify --run development T-01` 记录验证结果。发版时将 development 替换为 release。开发 P3 和发布 P2 在完成或跳过时检查质量记录，后续阶段在开始、恢复和完成时重新核对。验证失败或输入变化后需要重新运行带任务编号的验证。Git 项目比较已跟踪及未忽略的工作文件，非 Git 项目跳过常见构建、依赖和缓存目录。文档交接可以更新 `docs/ai/` 和运行记录。验证期间不要修改源码，构建产物应放在忽略目录。临时豁免须在运行文件头部写明 quality_gate 为 waived、quality_gate_owner 负责人和 quality_gate_due 截止日（YYYY-MM-DD），在正文说明原因与补验计划。配置流程 shared-assets 的最终检查使用 check。

### 安装、冲突和离线使用

- 独立程序覆盖 macOS 和 Linux 的 arm64、x64 以及 Windows x64。Windows ARM64 需预先在 PATH 提供兼容的锁定版本。用 doctor 检查本机环境。内置 Hook 根据本机解释器生成，移动目录后重新同步。
- 上游发布新版时，先在模板分支升级锁定版本与各平台校验值，回归通过后由各业务项目选择更新时机。详见[升级、回退和扩展方法](PORTABILITY.md)。
- 独立程序缓存于用户主目录的 `.cache/agent-template-kits/<版本>/`。缺少可用程序时，安装预览只列出模板和客户端，实际应用前再核对生成文件。新克隆执行 sync 时也可下载。preview 和 check 不会下载。
- 将公共源、七份记忆、项目入口、rulesync.jsonc 和 `.agent-template-kits/install-state.json` 纳入版本管理。本机生成记录、客户端配置和工作流运行文件由 .gitignore 排除。保留客户端的本地扩展，移除或改名时先核对清理预览。
- 目标已有手写入口时保留原文。遇到同名技能、已有共享源或用户修改的生成区冲突，先比对提示路径，将应共享的调整合并到公共源，把个人内容留在标记外或单独文件，再重新预览。
- 更新时从模板仓库执行 `python3 scripts/install.py update --target ../my-project`，核对后追加 `--apply --yes`。已填写的文档和经验保留，双方同时修改的模板文件需要手动合并。原 Python 多端同步项目继续使用自己的入口，不运行 init。

### 按组件安装到原有项目

以下示例从模板仓库运行，适用于独立组件和原有的 12 种布局。模板仓库自身的本地开发技能可用 `python3 scripts/sync-runtime-skills.py --apply` 生成。

```bash
# 你的目标项目目录（必须已存在）
export TARGET=/absolute/path/to/your-project
test -d "$TARGET"
```

> **Windows 用户**：以下命令中将 `python3` 替换为 `python`。脚本同时接受 `python3` 或 `python`，生成的 hooks 在 Windows 上使用 `python.exe`。

### 自动检测并安装组件

```bash
# 1. 只检测，不修改目标项目——查看自动识别结果
python3 scripts/install.py --target "$TARGET" --detect

# 2. 预览安装计划（仍不写入）
python3 scripts/install.py --target "$TARGET" --use-detected

# 3. 确认后执行安装（仅安装需要的能力）
python3 scripts/install.py \
  --target "$TARGET" \
  --use-detected \
  --components self-learning,env,registry \
  --apply --yes
```

安装完成后，建议检查目标项目的 `git diff`，确认变更内容后再提交。

---

## 6. 统一安装器详解

统一安装器（`scripts/install.py`）是跨平台的协调入口，提供以下能力：

### 6.1 可选组件

| 组件名称 | 说明 |
|----------|------|
| `self-learning` | 自学习系统（skills + hooks + 学习记录） |
| `env` | 环境变量规则和检查脚本 |
| `prompt-cache` | 提示缓存 skill 和规则 |
| `workflow` | 可恢复 workflow、routing 规则和状态脚本 |
| `registry` | 技能注册表 |
| `manifest-platform` | Agent 资产 manifest registry（显式选择） |
| `multi-agent-sync` | 跨 profile 同步 runtime（显式选择） |

默认安装前五项核心组件；后两项会额外写入 registry 或 `.agent-sync/` runtime，须显式选择。可通过 `--components` 按需组合：

```bash
python3 scripts/install.py \
  --target "$TARGET" \
  --use-detected \
  --components self-learning,env,registry \
  --apply --yes
```

统一安装器会把 `prompt-cache-optimizer`、`workflow-todo-state`、`sync-skill-registry` 和按需选择的 `manifest-platform` 复制到所选 profile 的 skills 目录。`prompt-cache`、`workflow` 与 `manifest-platform` 使用 Bash：Linux/macOS 可直接运行；Windows 下安装器会寻找 Git Bash，找不到时会明确提示。

### 6.2 安装器行为

- **默认 dry-run**：先预览将执行的命令，不修改目标项目
- **自动检测**：根据目标项目已有的 agent 目录、配置和入口文件推荐 Profile，并显示检测证据
- **手动选择**：`--profile <name>` 指定单个 Profile
- **多 Profile 支持**：可重复使用 `--profile` 安装到多个 Agent
- **确认机制**：`--apply` 时要求确认；非交互环境需显式 `--yes`
- **完整 Skill 复制**：`prompt-cache-optimizer`、`workflow-todo-state`、`sync-skill-registry` 和按需选择的 `manifest-platform` 会一并复制到目标项目
- **`--overwrite`、`--force-workflow` 和 `--force-manifest-platform`** 都需要显式给出，避免覆盖已有定制内容

### 6.3 关键参数

| 参数 | 说明 |
|------|------|
| `--target <path>` | 目标项目路径（必须已存在） |
| `--detect` | 只检测，不修改 |
| `--use-detected` | 采用所有检测到的 Profile |
| `--profile <name>` | 手动指定 Profile |
| `--components <list>` | 按需选择组件 |
| `--apply` | 执行安装（否则只预览） |
| `--yes` | 非交互环境跳过确认 |
| `--overwrite` | 覆盖已有受管内容（需显式给出） |
| `--force-workflow` | 强制覆盖不同的 workflow 文件（需显式给出） |
| `--force-manifest-platform` | 强制覆盖不同的 manifest registry 或 skill（需显式给出） |

---

## 7. 各功能模块详解

### 7.1 安装自学习系统

```bash
python3 templates/self-learning/install.py --target "$TARGET" --profile codex
```

**安装内容：**
- `digest` 和 `maintain-learnings` skills
- `.learnings/RULES.md`、`ERRORS.md`、`LEARNINGS.md`
- 会话开始读取经验库的 hook 脚本
- 对应 Agent 的 hook 配置（保留既有无关 hooks）

如不需要 hooks：
```bash
python3 templates/self-learning/install.py --target "$TARGET" --profile codex --no-hooks
```

### 7.2 安装提示缓存优化

**完整版（推荐）**——安装 skill 和规则：
```bash
bash skills/prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh \
  --apply --platform codex --with-skill --target "$TARGET"
```

**精简版**——只安装规则和入口文件引用：
```bash
bash templates/cache/prompt-cache-bootstrap.sh \
  --apply --platform codex --target "$TARGET"
```

**审计现有配置**（只读检查）：
```bash
bash templates/cache/prompt-cache-bootstrap.sh \
  --check --platform codex --target "$TARGET"
```

> 可观测性（`--with-observability`）：仅当 Agent 已接通自动 LLM usage 采集时使用。它会安装 `/.llm/prompt-cache/` 的 schema 和回归样本。直接使用 Codex 时不要加此选项，也无需手填 token 或费用。

### 7.3 安装环境变量规范

```bash
python3 templates/env/install.py --target "$TARGET" --profile codex
```

**安装后检查：**
```bash
cd "$TARGET"

# 默认模式：检查缺失变量和可疑凭证
.codex/scripts/check-env-template.sh

# 严格模式：未被代码引用的模板变量也视为失败
.codex/scripts/check-env-template.sh --strict
```

> 检查脚本不会自动创建 `.env.example`，目标项目需先准备自己的最小环境变量模板。

**本仓库自身的 `.env.example` 变量说明：**

| 变量 | 默认值 | 用途 |
|------|--------|------|
| `PYTHON` | `python3` | Python 解释器路径，Windows 下自动检测 `py -3` 或 `python.exe` |
| `PROMPT_CACHE_ASSET_DIR` | 空（使用内置资源） | 提示缓存观测 schema 与回归样本的自定义路径 |
| `PROMPT_CACHE_PROFILE_ROOT` | 空 | 独立安装器副本使用的 profile-contract 位置 |
| `WORKFLOW_PROFILE_ROOT` | 空 | 独立安装器副本使用的 workflow profile-contract 位置 |

### 7.4 安装可恢复 Workflow

```bash
bash skills/workflow-todo-state/scripts/install.sh \
  "$TARGET" \
  --profile codex \
  --with-skill \
  --init-layout \
  --update-agents
```

**安装后使用流程：**
1. 在 `.codex/workflows/<workflow-id>/` 创建 `workflow.md`、`state-template.md` 和 `routing.yaml`
2. 运行 `.codex/scripts/sync-workflow-routing.sh` 生成路由注册表
3. 从 state template 创建 `workspace/workflow-runs/<task>.workflow.md`
4. 通过 `todo-state.sh` 更新阶段状态：

```bash
# 开始阶段
.codex/scripts/todo-state.sh "${WORKFLOW_STATE_FILE}" start P1

# 完成阶段
.codex/scripts/todo-state.sh "${WORKFLOW_STATE_FILE}" complete P1

# 跳过阶段
.codex/scripts/todo-state.sh "${WORKFLOW_STATE_FILE}" skip P2 "not needed"

# 阻塞阶段
.codex/scripts/todo-state.sh "${WORKFLOW_STATE_FILE}" block P3 "waiting for user input"
```

**阶段状态流转规则：**
- `start PN`：要求前序阶段全部为"已完成"或"跳过"
- `complete PN`：要求当前阶段为"进行中"
- `skip PN`：拒绝已完成阶段，记录跳过原因
- `block PN`：标记为阻塞，记录原因
- 完成或跳过后，自动推进到下一个"未开始"阶段

### 7.5 安装技能注册表

```bash
# 预览（不写文件）
python3 skills/sync-skill-registry/scripts/sync_skill_registry.py \
  --profile codex --root "$TARGET" --create --with-skill --dry-run

# 应用
python3 skills/sync-skill-registry/scripts/sync_skill_registry.py \
  --profile codex --root "$TARGET" --create --with-skill
```

**工作原理：**
1. 扫描 `<skills-dir>/*/SKILL.md`，解析 frontmatter
2. 读取当前 `skill-invocation.md`，提取现有表格
3. 比较：新增、更新、删除（受管条目）、保留（手工条目）
4. 按分类重新生成 Markdown 表格并写入

### 7.6 密钥安全审计

从目标项目调用本仓库的审计脚本：

```bash
AUDITOR="$PWD/skills/security-secret-audit/scripts/audit-secrets.sh"

# 扫描当前已跟踪和未忽略文件
(cd "$TARGET" && "$AUDITOR")

# 提交前只扫描 staged 内容
(cd "$TARGET" && "$AUDITOR" --staged)

# 泄露排查：包含 Git 历史
(cd "$TARGET" && "$AUDITOR" --all)

# 项目安全审查：凭证泄漏 + 高置信度源码、配置和敏感文件风险
(cd "$TARGET" && "$AUDITOR" --project)

# CI 阻断模式；--strict 与 --fix 必须搭配 --project
(cd "$TARGET" && "$AUDITOR" --project --strict)

# 先预览，再仅补充受管的本地凭证忽略规则
(cd "$TARGET" && "$AUDITOR" --project --fix)
```

**退出码：**
| 退出码 | 含义 |
|--------|------|
| `0` | 无凭证发现；非严格项目风险作为待处理告警 |
| `2` | 发现潜在凭证，或 `--strict` 下发现项目风险，应阻止提交 |
| `1` | 扫描器错误，需排查 |

项目审查覆盖禁用 TLS 校验、shell 命令执行、宽松 CORS、全局可写权限、敏感数据日志、被追踪的凭证文件和缺少本地凭证忽略规则。报告只显示位置和规则名。`--fix` 仅添加幂等 `.gitignore` 块，不会删除凭证、轮换密钥、改写历史、暂存、提交或推送。

### 7.7 多 Agent 同步

`multi-agent-sync` 从独立共享源生成两端能力。`agent-sync.json` 声明要共享的
资产；`skills/` 和 `templates/` 保存源文件，公共 `profiles/` 决定输出路径。
两端运行目录中的独立功能不会自动发布。仓库运行时技能入口复用同一个引擎。

```bash
# 安装工具，保留已有清单和 profile；新清单默认不包含资产
python3 skills/multi-agent-sync/scripts/install.py "$TARGET" --dry-run
python3 skills/multi-agent-sync/scripts/install.py "$TARGET" --apply

# 将已审阅的共享源加入 agent-sync.json 后，先检查再应用
python3 "$TARGET/.agent-sync/sync_agents.py" --root "$TARGET" --check --scope skills
python3 "$TARGET/.agent-sync/sync_agents.py" --root "$TARGET" --apply --scope skills
python3 "$TARGET/.agent-sync/sync_agents.py" --root "$TARGET" --check

# 仅涉及 hooks 时，先同步脚本，再生成和检查本机配置
python3 "$TARGET/.agent-sync/sync_agents.py" --root "$TARGET" --apply --scope hooks
python3 "$TARGET/.agent-sync/bootstrap.py" --root "$TARGET" --check
python3 "$TARGET/.agent-sync/bootstrap.py" --root "$TARGET" --apply
python3 "$TARGET/.agent-sync/bootstrap.py" --root "$TARGET" --check
```

支持 `skills`、`rules`、`hooks`、`scripts`、`workflows`、`mcp` 六类范围；
`--scope` 和 `--target` 可重复指定。普通文件原样复制，显式模板只展开占位符；
入口文件仅更新共享区块，hooks/MCP 按条目维护归属。JSON/TOML 修改保留未受管
配置值，但可能统一排版并移除 TOML 注释。

同名不同内容、人工修改或配置错误会阻止本次全部写入。源删除默认只报告；
先预览 `--check --prune`，再使用 `--apply --prune` 清理未被修改的历史受管项。
额外文件保留。退出码：`0` 一致或已应用，`1` 漂移或待清理，`2` 冲突或错误。

旧项目先执行 `--migrate` 查看差异；`--from` 只允许与迁移诊断一起使用。
中断恢复使用 `--recover`。`.agent-sync/local/` 及本机 settings 必须忽略，
共享清单、源模板和公共 profiles 必须提交。详见 [迁移说明](../skills/multi-agent-sync/references/migration.md)。

可移植性检查使用 `validate_portability.py --root "$TARGET" --platform macos`，
目标可改为 `windows` 或 `linux`。Windows 将 `python3` 替换为 `py -3`。
工具要求 Python 3.10+；真实 agent 的技能发现、规则加载和 hook 事件仍需单独验证。

### 7.8 Manifest Platform

为 workflow、skill、hook 和 subagent 建立可验证的注册表与权限合同：

```bash
# 1. 安装 manifest-platform
python3 scripts/install.py \
  --target "$TARGET" \
  --profile codex \
  --components manifest-platform \
  --apply --yes

# 2. 验证 registry
python3 "$TARGET/.codex/platform/manifest-registry.py" --root "$TARGET" validate

# 3. 创建初始 manifest（可选）
python3 "$TARGET/.codex/platform/manifest-registry.py" --root "$TARGET" init
```

如 registry 或 skill 已被项目定制，先检查差异；确认可替换后才补充 `--force-manifest-platform`。

**Manifest 工作流程：**
1. 安装 registry，检查现有配置
2. 审阅 `<agent-dir>/platform/registry.yaml`，调整发现路径或 hook 注册文件
3. 为每个资产添加 `manifest.yaml`，声明能力与权限
4. 声明最窄的真实权限（manifest 请求权限，由 host 运行时强制执行）
5. 添加依赖 ID 仅在被引用的 manifest 存在之后
6. 运行 `validate` 解决所有失败项

---

## 8. 自定义 Agent 接入

如果你的 AI 编程助手不在内置列表中，可以通过以下方式接入：

### 方式一：创建 YAML Profile（推荐）

创建一个与 `profiles/*.yaml` 字段一致的 scalar YAML 文件：

```yaml
name: myagent
description: "Custom profile for MyAgent projects."
agent_dir: .my-agent
skills_dir: .my-agent/skills
rules_dir: .my-agent/rules
scripts_dir: .my-agent/scripts
hooks_dir: .my-agent/hooks
entry_file: INSTRUCTIONS.md
hook_config: ""
hook_template: ""
include_openai_yaml: false
env_template: codex
skill_registry: .my-agent/rules/common/skill-invocation.md
prompt_cache_rule: .my-agent/rules/common/prompt-cache.md
```

然后用 `--profile-file` 安装：

```bash
python3 templates/self-learning/install.py --target "$TARGET" --profile-file /path/to/myagent.yaml
python3 templates/env/install.py --target "$TARGET" --profile-file /path/to/myagent.yaml
```

### 方式二：使用命令行参数

```bash
# 自学习
python3 templates/self-learning/install.py \
  --target "$TARGET" --custom-agent myagent:.my-agent/skills:.my-agent/hooks

# 环境变量
python3 templates/env/install.py \
  --target "$TARGET" --custom-agent myagent:.my-agent:INSTRUCTIONS.md

# 提示缓存
bash skills/prompt-cache-optimizer/scripts/prompt-cache-bootstrap.sh \
  --apply --platform none \
  --agent myagent,.my-agent,INSTRUCTIONS.md \
  --with-skill --target "$TARGET"

# Workflow
bash skills/workflow-todo-state/scripts/install.sh \
  "$TARGET" \
  --agent-dir .my-agent \
  --skills-dir .my-agent/skills \
  --entry-file INSTRUCTIONS.md \
  --with-skill --init-layout --update-agents

# 技能注册表
python3 skills/sync-skill-registry/scripts/sync_skill_registry.py \
  --root "$TARGET" \
  --skills-dir .my-agent/skills \
  --registry-file .my-agent/rules/common/skill-invocation.md \
  --create --with-skill --dry-run
```

确认预览无误后，去掉 `--dry-run` 执行。

---

## 9. 更新已安装的模板

本节的备份和逐项接受冲突适用于组件安装模式。Rulesync 项目请使用第 5 节的更新流程。

通过统一安装器完成的安装会在目标项目保存 `.agent-template-kits/install-state.json`，记录已选 profile、组件和受管文件的指纹。这让更新器能区分模板变更与项目自己的定制内容。

### 9.1 选择可信版本

先在**模板仓库**中选择要发布给用户的可信版本；这一步只更新模板源，不会修改目标项目的 Git：

```bash
git fetch --tags origin
git switch --detach v1.2.3   # 替换为你准备发布的版本标签
```

### 9.2 预览更新

更新器会把目标项目复制到临时目录，在副本上用原先的 profile 和组件生成候选结果；默认不会写入目标项目：

```bash
python3 scripts/install.py update --target "$TARGET"
```

### 9.3 处理冲突

如果输出 `[CONFLICT] path`，表示该受管文件被项目修改、删除，或新模板将覆盖一个未受管的现有文件。更新会停止，直到你逐项确认：

```bash
python3 scripts/install.py update \
  --target "$TARGET" \
  --accept .agent/rules/common/env.md \
  --accept .agent/skills/prompt-cache-optimizer/SKILL.md \
  --apply --yes
```

> 不要用通配符批量接受。每个冲突路径必须显式写为一个 `--accept`。

### 9.4 应用更新

确认无误后执行：

```bash
python3 scripts/install.py update \
  --target "$TARGET" \
  --apply --yes
```

**更新器的安全行为：**
- 应用前，把所有将改动的现有文件备份到 `.agent-template-kits/backups/<UTC 时间戳>/`
- 执行安装并核对结果是否与预览一致
- 不执行 `git pull`、`fetch`，不修改目标项目的 Git 元数据
- 拒绝包含符号链接的目标目录，防止写入越过边界
- 后续补装 profile 或组件时，更新器会维护已安装的全部选择

### 9.5 首次迁移旧项目

首次使用过旧的单独安装命令的项目没有状态文件。请先使用一次 `scripts/install.py --apply` 重新安装所需组件，之后才能用安全更新命令。

### 9.6 提示缓存升级

直接调用提示缓存安装器时仍默认保留已有规则、观测资产和 skill。只有明确给出 `--apply --overwrite` 才会替换它们。

---

## 10. 安全与幂等性保障

| 保障项 | 说明 |
|--------|------|
| **默认 dry-run** | 首次操作优先使用 `--dry-run` 或 `--check` |
| **不覆盖学习记录** | `--overwrite` 不覆盖 `.learnings/` |
| **保留无关 hooks** | self-learning 的 `--overwrite` 不删除无关 hook 配置 |
| **入口文件安全** | env 的 `--overwrite` 只更新标记区块，不影响其他内容 |
| **Workflow 可重复** | 安装器可重复执行；内容不同时需显式 `--force` |
| **注册表精确管理** | 只删除上次同步标记为受管但已不存在的 skill |
| **密钥不泄露** | 审计报告只含文件、行号和规则名，不输出凭证原文 |
| **显式覆盖** | `--overwrite`、`--force-workflow` 和 `--force-manifest-platform` 必须由用户明确指定 |
| **更新前备份** | 更新器把将改动的现有文件备份到 `.agent-template-kits/backups/<时间戳>/` |
| **冲突逐项确认** | 更新器检测到冲突时停止，每个冲突路径需显式 `--accept` |
| **符号链接保护** | 安全更新拒绝包含符号链接的目标目录 |
| **路径安全** | 多 Agent 同步要求所有路径为非空、项目相对的 POSIX 路径 |
| **MCP 凭证安全** | `mcp-servers.json` 中使用环境变量引用，不直接存放凭证 |

---

## 11. 验证与质量检查

### 模板仓库自检

```bash
# 综合验证：语法检查 + 临时目录安装 smoke test + 回归测试
scripts/validate.sh

# 环境变量模板检查
.codex/scripts/check-env-template.sh --strict

# Workflow 路由注册表检查
.codex/scripts/sync-workflow-routing.sh --check

# 项目风险与凭证严格审计
skills/security-secret-audit/scripts/audit-secrets.sh --project --strict

# 空白错误检查
git diff --check
```

> GitHub Actions 会对 push 到 `main` 和 pull request 执行同类检查（覆盖 Ubuntu、macOS、Windows 三平台）。

### 辅助验证脚本

```bash
# 验证 profile YAML 合同完整性
python3 scripts/validate-profiles.py

# 验证文档覆盖所有组件
python3 scripts/check-docs.py

# 验证 canonical packages、外部来源 commit/license/hash 与 profile 合同
python3 scripts/sync-runtime-skills.py --validate

# 生成或检查本机 runtime adapters（不提交到 Git）
python3 scripts/sync-runtime-skills.py --apply
python3 scripts/sync-runtime-skills.py --check
```

### 目标项目验证

```bash
cd "$TARGET"

# 验证 env 安装（如有 .env.example）
.codex/scripts/check-env-template.sh --strict

# 验证 workflow 路由注册表
.codex/scripts/sync-workflow-routing.sh --check
```

> Claude Code 对应路径为 `.claude/scripts/`，generic profile 对应路径为 `.agent/scripts/`。

---

## 12. 常见问题

### Q: 安装器会修改我的项目代码吗？

不会。安装器只写入 agent 配置目录（如 `.codex/`、`.claude/`）、skills 目录、学习记录目录和入口规则文件的标记区块。不会改动业务代码。建议安装后先检查 `git diff` 再提交。

### Q: 我的项目已经有 hook 配置，安装会覆盖吗？

不会。self-learning 的安装器会合并 hook 配置，保留既有的无关设置。`--overwrite` 也只更新受管的 skill 和 hook 脚本。多 Agent 同步的 `bootstrap.py` 也只替换受管的 Python hook 命令。

### Q: Windows 上可以使用吗？

可以。PowerShell 中使用 `py -3 scripts/install.py init --target "../我的项目" --apply --yes`。在项目根目录用 `py -3 .ai/agent.py doctor` 检查环境。旧版 Shell 组件仍需 Git Bash 或 WSL。

### Q: 提示缓存的可观测性（`--with-observability`）什么时候用？

仅当你的 Agent 已接通能自动记录 provider usage 的 API 调用后使用。直接使用 Codex 而没有项目 API 的场景，不要加此选项，也无需手填 token 或费用。

### Q: 密钥审计能检测哪些类型的凭证？

支持检测：Provider 特定格式的 API Key、Token、密码、私钥、JWT 等。高置信度模式扫描所有文本文件；低置信度变量名检查限制在配置类文件中，避免生成代码噪声。报告绝不输出凭证原文。

### Q: 安装后如何卸载？

本产品没有专门的卸载器。删除安装时创建的目录和文件即可（如 `.codex/skills/`、`.learnings/` 等）。建议在安装前用 `--dry-run` 预览所有变更，记录将创建的文件列表。

### Q: 更新模板时我的定制内容会被覆盖吗？

不会。更新器通过 `install-state.json` 中的文件指纹区分模板变更与项目定制。如果检测到受管文件被项目修改，会标记为 `[CONFLICT]` 并停止，需要你逐个用 `--accept` 确认。应用前还会自动备份到 `.agent-template-kits/backups/`。

### Q: 多 Agent 同步的 bootstrap.py 生成的文件需要提交吗？

不需要。runtime skills、`hooks.json`、`settings.json` 和 `.agent-sync/` 都是本机生成内容，已在 `.gitignore` 中。在新机器克隆后先执行 `scripts/sync-runtime-skills.py --apply`，需要跨 Agent hooks 时再安装并运行 `.agent-sync/bootstrap.py --apply`。

---

## 13. 目录结构参考

### 安装后的目标项目（以 Codex 为例）

```text
target-project/
├── .agents/skills/
│   ├── digest/
│   ├── maintain-learnings/
│   ├── prompt-cache-optimizer/
│   ├── sync-skill-registry/
│   └── workflow-todo-state/
├── .codex/
│   ├── hooks/
│   ├── rules/
│   ├── scripts/
│   └── workflows/
├── .learnings/
├── workspace/workflow-runs/
├── .codex/hooks.json          # 由 bootstrap.py 生成（gitignored，每台主机不同）
└── AGENTS.md
```

> `.codex/hooks.json` 是受忽略的主机本地文件，由多 Agent 同步 runtime 的 `bootstrap.py` 自动生成。在克隆仓库后需先安装 `.agent-sync` 并执行 `bootstrap.py --apply` 生成该文件。

> 仅在项目已接通自动 LLM usage 采集时，才会额外出现 `/.llm/prompt-cache/`。

> 安装了 `multi-agent-sync` 的项目会额外出现 `.agent-sync/` 目录；安装了 `manifest-platform` 的项目会额外出现 `.codex/platform/` 目录。

### 本模板仓库的目录职责

```text
profiles/       内置 Agent 布局合同（12 种内置 Profile）
templates/      可安装的规则、hook 和初始文件
skills/         公共 canonical skill packages；必须是可复制的真实目录
.agents/        本机 Codex runtime adapter（gitignored，由 bootstrap 生成）
.claude/        Claude Code 配置；skills runtime adapter 由 bootstrap 生成
.codex/         本仓库自身使用的 rules、hooks 和 workflows
.agent-sync/    可选多 Agent 同步 runtime（gitignored）
.agent-runtime/ runtime skill 状态与外部 source cache（gitignored）
scripts/        仓库级验证命令（validate.sh、install.py、sync-runtime-skills.py 等）
tests/          安装、升级和状态转移回归测试
docs/           便携性说明 + 设计方案（superpowers/）+ 完整功能文档
```

---

## 14. 发布流程

本仓库使用语义化版本和 Git 标签发布。版本标签格式为 `vX.Y.Z`：

- **主版本**（X）：破坏兼容性时递增
- **次版本**（Y）：新增兼容能力时递增
- **修订版本**（Z）：修复或文档修正时递增

### 发布前

1. 将本次面向用户的变更写入 `CHANGELOG.md`，用明确的版本标题和日期替换 `Unreleased` 下对应内容
2. 在干净工作树中运行验证：

```bash
scripts/validate.sh
skills/security-secret-audit/scripts/audit-secrets.sh --project --strict
```

3. 确认两个命令均以状态码 `0` 结束，并检查 `git diff --check` 没有空白错误

### 发布

1. 提交版本、变更日志和相关文档
2. 创建带说明的标签：

```bash
git tag -a v0.1.0 -m "Release v0.1.0"
```

3. 推送提交和标签：

```bash
git push origin main --follow-tags
```

4. 在托管平台发布对应 Release，并复制该版本的变更说明

> 不要为历史提交补造版本标签；从下一次经过完整验证的公开发布开始使用此流程。

---

## 进一步阅读

| 文档 | 说明 |
|------|------|
| [README.md](../README.md) | 项目主文档（技术细节） |
| [CHANGELOG.md](../CHANGELOG.md) | 更新日志 |
| [docs/PORTABILITY.md](PORTABILITY.md) | 跨 Agent 与跨平台接入指南 |
| [RELEASING.md](../RELEASING.md) | 发布流程说明 |
| [profiles/README.md](../profiles/README.md) | Agent Profile 字段说明 |
| [templates/self-learning/README.md](../templates/self-learning/README.md) | 自学习模板详解 |
| [templates/cache/README.md](../templates/cache/README.md) | 提示缓存模板详解 |
| [templates/env/README.md](../templates/env/README.md) | 环境变量模板详解 |
| [skills/workflow-todo-state/SKILL.md](../skills/workflow-todo-state/SKILL.md) | Workflow Todo State 技能文档 |
| [skills/sync-skill-registry/SKILL.md](../skills/sync-skill-registry/SKILL.md) | 技能注册表同步文档 |
| [skills/security-secret-audit/SKILL.md](../skills/security-secret-audit/SKILL.md) | 密钥安全审计文档 |
| [skills/multi-agent-sync/SKILL.md](../skills/multi-agent-sync/SKILL.md) | 多 Agent 同步文档 |
| [skills/manifest-platform/SKILL.md](../skills/manifest-platform/SKILL.md) | Manifest Platform 文档 |

---

*本文档基于 Agent Template Kits 仓库当前版本编写。如有疑问，请参阅上述进一步阅读中的对应文档。*
