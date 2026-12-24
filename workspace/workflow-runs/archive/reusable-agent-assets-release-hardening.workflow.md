---
workflow_id: reusable-agent-assets
workflow_name: Reusable Agent Assets
workflow_version: 1
state_file_type: workflow-run
run_id: "reusable-agent-assets-release-hardening"
task: "修复发布审查 P1 和 P2 问题"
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
> 任务：修复发布审查 P1 和 P2 问题
> 运行标识：reusable-agent-assets-release-hardening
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
- [x] 已验证新项目生成的内置 Hook 和本机设置保护，本仓库的 Hook 未变更
- [x] 沿用现有路由与入口规则，无需修改 AGENTS.md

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

根据发布前审查修复 P1、P2 并按问题拆分本地提交。本次沿用既有分支，保留用户代码和本机设置，不合并、不推送。

| 事项 | 分发位置 | 验收要点 |
| --- | --- | --- |
| 主机配置与退役资源 | templates/starter/ai/scripts/project_sync.py、managed_settings.py | 保护 Git 索引与私人条目，显式清理未修改的受管内容 |
| 写入与中断恢复 | templates/starter/ai/scripts/project_files.py、agent.py、scripts/install.py | 写入互斥，异常回滚，进程中断后可先预览再恢复 |
| 验收证据 | templates/starter/ai/scripts/project_workflow.py、verification.py | 开发 P3 和发布 P2 校验任务证据，后续推进时重验指纹 |
| 配置自检与兼容 | templates/starter/ai/scripts/、scripts/project_starter.py、scripts/install.py | 路由、内置脚本、JSONC 注释和旧组件更新 |
| 回归与使用说明 | tests/、.github/workflows/validate.yml、scripts/validate.sh、README.md、docs/、CHANGELOG.md | 真实规则生成与跨平台检查，补充迁移及恢复操作 |

## 验证与交接

- macOS ARM64 在 Python 3.10.20 和 3.13.11 下分别执行 ./scripts/validate.sh，各 118 项通过，无跳过。使用 Rulesync 53.1.0 缓存完成双端和三端测试，旧三端示例升级后 check、sync、preview --prune 均无差异。
- 工作流路由生成与检查、环境合同、12 种布局、离线配置包、文档与 HTML 一致性、严格安全审计、Git 空白检查均通过。8 个内置技能的本机适配器一致，含外部锁定来源的 43 个包通过离线校验。没有改动技能分发源。
- 三平台 CI 增加分支和手动触发入口。本次未推送，远程矩阵尚未运行。Windows 原生 PowerShell 和 Linux 仍需实际平台确认。
- 后续提出“把规则做成模板”“把提供的工作流封装成可复用资产”等需求时，沿用 reusable-agent-assets 处理分发源、注册表、回归与交接。只读咨询继续走普通路径。
