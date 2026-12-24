---
workflow_id: reusable-agent-assets
workflow_name: Reusable Agent Assets
workflow_version: 1
state_file_type: workflow-run
run_id: "reusable-agent-assets-portable-development"
task: "跨平台通用开发流程、验证与本机技能同步"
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
> 任务：跨平台通用开发流程、验证与本机技能同步
> 运行标识：reusable-agent-assets-portable-development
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
- [x] 已在临时项目验证三端 Hook 和本机解释器路径
- [x] 已更新新项目共享入口，核对生成的 AGENTS.md、CLAUDE.md 和 CODEBUDDY.md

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

## 输入与放置

- 用户要求将已有工程协作能力升级为跨平台开发模板。模板入口、指南、工作流与验证配置放在 templates/starter，Python 状态引擎从 skills/workflow-todo-state 分发。
- 模板仓库中“做成可复用模板”“沉淀成规则”等任务触发 reusable-agent-assets。新项目按需求选择轻量任务、development、release 或可选的 shared-assets。
- 上轮整合提交为 3bc052e。旧版副本经 Git 内容核对后备份 22 份并生成指纹清单，处理 15 处冲突、7 个退役文件，补齐 76 个缺失文件。备份和运行目录留在本机。

## 验证与交接

- macOS arm64、Python 3.13.11、Rulesync 53.1.0 独立程序。仓库及从暂存区导出的干净副本运行 scripts/validate.sh，均通过 103 项测试。环境、路由、分发、文档、严格安全审计和分支差异检查均通过。
- 验证了中文空格路径、无 Shell 工具、CRLF、离线同步和升级。旧版脚本创建的 P1 状态在新版完成，三端私人 Hook 保留。发布演练使用临时项目，未执行发布操作。
- 检查 sync-runtime-skills.py --validate、--apply、--check 后再次同步零差异。公共源包含技术栈中立的验证示例，空配置会明确提示未验收。
- 本地分支不推送。Windows 和 Linux 的实际运行待远端 CI，客户端原生交互与授权需在宿主中核实。
