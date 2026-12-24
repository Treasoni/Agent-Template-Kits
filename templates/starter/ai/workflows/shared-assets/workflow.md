# 共享配置变更

按 routing.yaml 判断是否需要此可选流程。需要分阶段交接时，从状态模板创建具名运行文件，已有文件从当前阶段恢复。

1. P0 确认公共源、客户端和改动边界。参考 `.ai/guides/sync.md`，保留个人配置。
2. P1 修改公共源，通过 `python3 .ai/agent.py preview` 核对预期差异和冲突。
3. P2 运行 `python3 .ai/agent.py sync` 和 `python3 .ai/agent.py check`，记录结果。检查通过后将状态文件的 quality_gate 设为 passed，再完成阶段。

每阶段先读运行文件，再执行 `bash .ai/scripts/todo-state.sh <运行文件> start P0`。完成时使用 complete，按实际阶段替换 P0。
