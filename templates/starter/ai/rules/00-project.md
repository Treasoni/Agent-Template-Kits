---
root: true
targets: ["*"]
description: 项目协作、任务交接与公共配置入口
---

# 项目开发约定

## 开始工作

- 开发前先读 `docs/ai/tasks.md` 和 `docs/ai/progress.md`，核对任务负责人、修改范围、当前阻塞与下一步。在 Git 仓库中查看工作区状态，保护他人的未提交修改。
- 按需查阅 `docs/ai/overview.md`、`docs/ai/architecture.md`、`docs/ai/decisions.md` 和 `docs/ai/issues.md`。涉及历史问题时查阅 `.learnings/RULES.md`、`.learnings/ERRORS.md` 和近期学习记录。
- 只读咨询无需登记。动手前新建或接手任务行，明确范围与状态。多人同改一处时先协调。未经授权不提交、推送或回滚他人的工作。
- 规划、开发、调整或审查网页界面时，按需使用 `atk-frontend-design`，优先沿用项目设计规范。仅咨询或审查时只给方案或发现。纯后端和无界面变化的逻辑任务跳过。
- 修改文件、执行项目命令或调用外部服务前，用原始请求匹配 `.ai/guides/workflow-routing.md`。小修复和文档调整轻量处理。新功能、复杂修改、跨模块重构走 development，用户明确要求发版时走 release。只读咨询不触发。
- 命中阶段流程时先读定义和 `.ai/guides/development.md`，用 `python3 .ai/agent.py workflow open <流程> <任务编号>` 创建或恢复任务，逐阶段 start 和 complete。Windows 可用 py -3。交接前记录当前阶段。

## 配置和验证

- 公共源在 `.ai/`。入口由 `.ai/rules/00-project.md` 生成。技能列表见 `.ai/guides/common/skill-invocation.md`，提示缓存见 `.ai/guides/common/prompt-cache.md`。修改公共源后按 `.ai/guides/sync.md` 预览、同步和检查。
- check 仅检查配置。业务验证前先审阅 `.ai/verification.json`，仅在可信项目执行 verify。完整开发与发布任务用 `verify --run <流程> <任务编号>` 记录实际结果。验收依据发生变化后重新验证。未运行的检查不能标记通过。
- 维护经验库时从 `.ai/skills/`、`.ai/hooks/` 和公共入口源定位问题。提示缓存规则已安装，不要在单个客户端再次运行安装器。
- 仅在宿主支持且已获授权时委派子任务。写明范围、输入、验收条件与回传内容，主 Agent 汇总结果。

## 暂停或完成

- 重读任务与进度，只更新负责的条目。填写任务编号、改动、实际验证命令与结果、未验证项、阻塞和下一步。
- 重要决定记入 `docs/ai/decisions.md`，遗留问题记入 `docs/ai/issues.md`，用户可见的重要变化记入 `docs/ai/changelog.md`。项目定位或结构变化时更新概览和架构。
- 不在共享文档记录凭据、机器私有路径、私人数据或完整对话。
