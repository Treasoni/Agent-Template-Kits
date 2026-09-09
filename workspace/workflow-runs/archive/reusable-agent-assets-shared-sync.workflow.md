---
workflow_id: reusable-agent-assets
workflow_name: Reusable Agent Assets
workflow_version: 1
state_file_type: workflow-run
run_id: "shared-sync-20260909"
task: "独立共享源与安全生成同步重构"
created_from: ".codex/workflows/reusable-agent-assets/state-template.md"
created_at: "2026-09-09"
last_updated: "2026-09-09"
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
> 任务：独立共享源与安全生成同步重构
> 运行标识：shared-sync-20260909
> 创建时间：2026-09-09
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
| | | | |

---

## 输入材料

- **来源路径/粘贴内容**：
- **用户目标**：
- **安全或隐私注意事项**：

## 放置计划

| 输入 | 类型 | 目标位置 | 处理方式 |
|------|------|----------|----------|
| | | | |

## 最终产出

- **输出文件**：
- **同步/验证命令**：
- **完成状态**：

实施范围：skills/multi-agent-sync canonical package；共享引擎复用到 scripts/sync-runtime-skills.py；agent-sync.json 与 templates；测试及中英文说明。
验证：单元回归、跨入口幂等、失败恢复、validate.sh 及 AGENTS.md 所列门禁。无外发、提交或发布。

P2 验证记录：独立共享清单与六类适配已实现；双入口共用指纹/事务；旧目录仅诊断；总门禁初轮 78 tests passed，新增边界回归继续检查。

P3：注册表由 canonical skills 同步且 dry-run 无差异；profile 离线包校验通过；routing 检查通过。运行时 adapters 不作为源迁移；在隔离项目验证两入口。Codex CLI 0.149.0 原生 prompt-input 已确认共享入口及技能可见，Claude CLI 2.1.259 doctor 退出 0。未绕过 agent 信任，真实 hook 事件及 Claude 模型上下文未验证。

P4 最终验证：PYTHONPYCACHEPREFIX=/tmp/agent-shared-pycache ./scripts/validate.sh 通过（88 tests，Python 3.13，macOS）；strict env、strict secrets、profile contracts、runtime source、docs、profile bundle、routing 和 git diff --check 全通过。Python 3.10 TOML fallback 已做回归；Windows/Linux CI 矩阵保留，未在本机运行。

P5 交付：agent-sync.json、templates/agent-shared、skills/multi-agent-sync（引擎、适配器、迁移/恢复、离线 profiles/TOML）、双入口、88 项回归、注册表、AGENTS/README/迁移文档及 CHANGELOG。未来使用“同步共享资产”“检查同步漂移/冲突”“迁移旧同步配置”触发此技能；普通平台独立编辑无需触发。未提交、推送或发布；原生 hook 信任与完整 Claude 会话验证作为环境限制明确报告。
