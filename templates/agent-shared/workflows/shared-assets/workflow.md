# 共享资产维护

1. 阅读 `agent-sync.json`，确定来源、目标和受影响范围。
2. 修改 `skills/` 或 `templates/` 中的共享源；平台独立内容留在独立文件或入口共享区块之外。
3. 运行 `.agent-sync/sync_agents.py --check --scope <scope> --target {{name}}`，处理冲突后再用相同范围的 `--apply`。
4. 若涉及 hooks，在生成脚本后运行 `.agent-sync/bootstrap.py --check`，再应用并检查。
5. 若项目使用 workflow 路由注册表，用项目已有脚本刷新路由并检查；同步技能本身不会把另一平台的路由表整份覆盖。
6. 全量检查并运行项目验证。删除只通过显式 `--prune` 清理未被人工修改的历史受管内容。

命令均使用当前操作系统上的 Python 3.10+ 解释器启动。
