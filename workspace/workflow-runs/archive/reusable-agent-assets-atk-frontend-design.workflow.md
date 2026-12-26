---
workflow_id: reusable-agent-assets
workflow_name: Reusable Agent Assets
workflow_version: 1
state_file_type: workflow-run
run_id: "atk-frontend-design"
task: "内置可复用的前端设计技能，覆盖规划、开发与审查"
created_from: ".codex/workflows/reusable-agent-assets/state-template.md"
created_at: "2026-12-26"
last_updated: "2026-12-26"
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
> 任务：内置可复用的前端设计技能，覆盖规划、开发与审查
> 运行标识：atk-frontend-design
> 创建时间：2026-12-26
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

## 实施与交接

- 用户选择轻量内置、按需调用，覆盖五类界面的规划、开发和审查。由 `skills/atk-frontend-design/` 提供入口、分场景参考、检查指南、元数据、来源和许可。视觉设计适配自 Anthropic frontend-design，独立编写的审查指南参考 Impeccable。
- 更新 `agent-sync.json` 和 `.codex/rules/common/skill-invocation.md`，已同步本仓库 Codex、Claude Code 的技能副本。下游通过 `scripts/project_starter.py` 与 `templates/starter/ai/rules/00-project.md` 分发。保留旧版按组件安装方式、现有工作流及 @Plan。使用示例见 README 和用户指南。
- 类似“将这项设计方法封装成可复用技能”的要求继续通过 reusable-agent-assets 处理。下游可以说“只审查订单页的手机布局”或显式指定 `atk-frontend-design`。
- 在 macOS 上用 Python 3.12 运行 `./scripts/validate.sh`，125 项测试全部通过。通过技能格式检查、索引检查、同步预览及应用后复查、可移植性、工作流路由、文档、严格环境模板检查、安全审计及 `git diff --check`。新增回归见 `tests/test_project_starter.py`，使用 Rulesync 53.1.0 实测三端初装、旧项目更新、保留第三方技能和重复同步。
- 使用桌面应用附带的 Codex 验证本仓库与临时项目可发现并启用技能。独立模拟 8 条自然语言请求，6 条界面任务命中，2 条后台逻辑任务跳过。Claude Code 与 CodeBuddy 核对了生成结果，未实际发起模型对话。未在 Windows 或 Linux 上实测。
- 用同一份样例需求分别生成有无技能的博客和订单页。在 Chromium 以 320、390、768、1280 像素宽度核对阅读进度、搜索、空结果、状态筛选、详情返回及横向溢出。使用技能的样例在关闭详情后恢复按钮焦点。追加博客归档页，核对页眉与标题的字体和颜色、年份筛选、文章跳转。样例仅用于验收，未放入分发包。
