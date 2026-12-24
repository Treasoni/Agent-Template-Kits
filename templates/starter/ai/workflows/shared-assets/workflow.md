# 共享配置变更

需要分阶段交接时，参照 `.ai/guides/development.md`，执行 `python3 .ai/agent.py workflow open shared-assets T-01` 创建或恢复任务，替换实际任务编号。Windows 可用 py -3。

1. P0 确认公共源、客户端和改动边界。参考 `.ai/guides/sync.md`，保留个人配置。
2. P1 修改公共源，通过 `python3 .ai/agent.py preview` 核对预期差异和冲突。
3. P2 运行 `python3 .ai/agent.py sync`，记录结果。完成最终阶段时自动执行配置检查。

每阶段先读运行文件，再执行 `python3 .ai/agent.py workflow start shared-assets T-01 P0`。完成时使用 complete，按实际阶段替换 P0。
