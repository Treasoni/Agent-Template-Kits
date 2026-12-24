# 铁律

从 `LEARNINGS.md` 和 `ERRORS.md` 提炼出的最高优先级规则。

---

_最后更新：2026-07-20_

## Agent 资产边界

- **复用源优先**：用户明确“要复用、移植、跨项目共享”时，先创建或更新 canonical source（如 `skills/{skill-id}/`、`templates/`），再同步到 `.agents/skills` 等 runtime mirror；不得只交付 `.agents/` 或 `.claude/` 运行时目录。
- **职责唯一**：`maintain-learnings` 只维护 `.learnings/`。模板仓库和原有 `agent-sync.json` 项目由 `multi-agent-sync` 负责同步。通过 `init` 创建的项目由 Rulesync 生成客户端配置，直接共享脚本和工作流，避免两个同步器写入同一目标。
- **同步幂等**：涉及路径替换的同步器必须按路径长度从长到短替换，并以“`--apply` 后 `--check` 无漂移”作为回归条件。

## CI 质量门禁

- **严格检查先自证**：把检查命令纳入 CI 前，先在干净工作树运行其严格模式；扫描器必须排除自身的局部实现变量，并为真实的可配置变量提供模板说明。
