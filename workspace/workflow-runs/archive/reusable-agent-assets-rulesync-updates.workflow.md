---
workflow_id: reusable-agent-assets
workflow_name: Reusable Agent Assets
workflow_version: 1
state_file_type: workflow-run
run_id: "reusable-agent-assets-rulesync-updates"
task: "Rulesync 官方版本检查、升级与回退"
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
> 任务：Rulesync 官方版本检查、升级与回退
> 运行标识：reusable-agent-assets-rulesync-updates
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
- [x] 未改动本机 Hook，已核对生成结果
- [x] 保留项目入口，更新安装器与独立 CLI 帮助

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

## 实施与交接

- 用户要求封装可复用的 Rulesync 版本管理命令。模板运行 scripts/install.py rulesync，独立项目运行 .ai/agent.py rulesync，默认检查，升级和回退需要 --apply。
- 新增 templates/starter/ai/rulesync.lock.json，版本、平台校验值与历史记录由工具维护。模板和业务项目可分别切换，旧版项目先用模板 update 接入。使用 --follow-template 恢复跟随。
- 在 macOS arm64、Python 3.13.11 的独立临时目录核对 GitHub 官方 API 和 SHA256SUMS。实测 53.0.0 升级至 53.1.0，双端和三端生成检查后离线回退成功。53.0.0 的 generate 不支持 --strict，仅对该版本兼容，保留 --check 和 doctor --strict。
- 运行 scripts/validate.sh，109 项通过。文档、同步、路由、环境、分发、审计与 Git 差异检查通过。未在 Windows 或 Linux 上实际运行。模板继续锁定 53.1.0，无业务项目被升级。
