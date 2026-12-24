---
workflow_id: reusable-agent-assets
workflow_name: Reusable Agent Assets
workflow_version: 1
state_file_type: workflow-run
run_id: "study-starter"
task: "Integrate portable Rulesync project starter"
created_from: ".codex/workflows/reusable-agent-assets/state-template.md"
created_at: "2026-12-24"
last_updated: "2026-12-24"
current_phase: done
current_status: complete
mode: standard
blocked_reason: ""
quality_gate: passed
quality_gate_owner: ""
quality_gate_due: ""
---

# Reusable Agent Assets - Workflow Run

> 工作流：reusable-agent-assets
> 任务：Integrate portable Rulesync project starter
> 运行标识：study-starter
> 创建时间：2026-12-24
> 当前阶段：完成
> 状态图例：⬜ 未开始 | 🔲 进行中 | ✅ 已完成 | ⏭️ 跳过

---

## 阶段 0：Intake And Boundaries

- [x] 已读取用户原始请求和本状态文件
- [x] 已盘点用户提供或引用的所有材料
- [x] 已识别候选类型：skill、rule、workflow、template、hook、script、doc 或混合包
- [x] 已确认没有需要阻塞处理的密钥、凭证或安全问题

> [P0] ✅ 已完成 {complete}

---

## 阶段 1：Classification And Placement Plan

- [x] 每个输入项已映射到一个主要目标位置
- [x] 已检查相关现有资产，避免覆盖用户未要求修改的内容
- [x] 已决定新建、更新或跳过的文件清单
- [x] 已记录计划执行的验证命令

> [P1] ✅ 已完成 {complete}

---

## 阶段 2：Package And Normalize

- [x] 已按项目风格创建或更新目标文件
- [x] 已移除一次性路径、过期示例和不适合复用的上下文
- [x] 已保留用户意图并补足必要结构
- [x] 已让稳定说明位于动态示例和运行时数据之前

> [P2] ✅ 已完成 {complete}

---

## 阶段 3：Integrate Registries

- [x] 如涉及 workflow，已同步并检查 routing 表
- [x] 如涉及共享 skill，已运行平台 skill 同步脚本
- [x] 如涉及 hook，已检查 `.codex/hooks.json`
- [x] 如涉及早期加载规则，已最小化更新 `AGENTS.md`

> [P3] ✅ 已完成 {complete}

---

## 阶段 4：Verify

- [x] 已运行适用的语法检查或项目验证脚本
- [x] 已检查 `git diff --check`
- [x] 已确认未回退无关用户变更
- [x] 已记录任何未运行验证及原因

> [P4] ✅ 已完成 {complete}

---

## 阶段 5：Finish And Hand Off

- [x] 已记录最终产出路径
- [x] 已记录验证结果
- [x] 已列出触发该 workflow 的未来表达
- [x] 已完成或说明所有跳过、阻塞项

> [P5] ✅ 已完成 {complete}

---

## 异常记录

| 时间 | 阶段 | 问题描述 | 处理方式 |
|------|------|---------|---------|
| 2026-12-24 | P2 | Rulesync 的共享 JSON 输出遗漏已有私有 MCP 服务 | 在临时目录按服务核对归属并合并，增加回归测试 |
| 2026-12-24 | P3 | 仓库本机旧技能副本有 15 处未授权覆盖差异 | 保留原副本，在独立空目标执行生成和一致性检查 |

---

## 输入材料

- **来源路径/粘贴内容**：study-system 的 .ai、docs/ai、tools/agent-templates、rulesync.jsonc 与测试（只读）
- **用户目标**：一条命令初始化多端协作项目。
- **安全或隐私注意事项**：只移植通用能力，不引入业务、历史任务、私有设置和凭据。

## 放置计划

| 输入 | 类型 | 目标位置 | 处理方式 |
|------|------|----------|----------|
| .ai 入口与配置 | 模板 | templates/starter | 共享工作流、Hooks、技能、MCP 与检查脚本 |
| docs/ai | 文档 | templates/starter/docs/ai | 七份清空业务内容的交接文档 |
| tools/agent-templates | 脚本 | skills | 补充路由预览、索引检查和循环依赖诊断 |
| 初始化与升级体验 | 工具 | scripts | 增加 init，按模式处理 update |

## 最终产出

- **输出文件**：scripts/install.py、scripts/project_starter.py、templates/starter、分发技能、tests/test_project_starter.py、CI 与中英文说明、生成的 HTML。
- **同步/验证命令**：scripts/validate.sh（当前工作区和干净副本各 96 项通过）、路由与 profile bundle 检查、技能源验证、空目标技能生成与复检、文档检查、严格环境检查和安全审计、git diff --check。
- **完成状态**：macOS arm64 上验证 Rulesync 53.1.0 独立程序下载、固定 SHA-256、离线克隆恢复、双端与三端生成和个人配置保留。未启动实际客户端，其他操作系统由 CI 覆盖。原项目只读。
- **再次触发**：把某个项目的 Agent 规则和脚本做成复用模板。

### 文件和检查计划

- rulesync 配置、项目记忆、检查器和会话提示 → templates/starter，复用现有技能与状态脚本。
- 初始化及更新 → scripts/install.py 与 starter 实现，保护旧项目。
- 索引、路由和依赖检查 → skills/ 对应分发源。
- 真实双端、三端与失败场景 → tests，公开指南、README、生成 HTML。
- 执行 scripts/validate.sh、routing --check、同步校验、环境与审计、git diff --check。
