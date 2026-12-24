# 公共配置维护

在项目根目录使用 Python 3.10+、Bash 和 Perl。先审阅公共源，仅在可信项目启用 Hooks。

1. 修改 `.ai/rules/`、`.ai/skills/`、`.ai/subagents/`、`.ai/hooks.jsonc` 或 `.ai/mcp.jsonc`。客户端差异使用 Rulesync 对应端的字段。工作流、脚本、指南和项目记忆由所有客户端直接读取。
2. 用 `python3 .ai/agent.py preview` 查看差异。用 `python3 .ai/agent.py sync` 同步，首次运行可下载经校验的 Rulesync。用 `python3 .ai/agent.py check` 检查配置、索引、工作流、Manifest 和交接文档。已有缓存时可加 `--offline`。
3. 提交公共源、rulesync.jsonc、项目入口、项目文档和模板安装记录。新克隆先运行 sync，再重载客户端。保留本机设置。遇到冲突先核对来源，将有用修改移到公共源或入口生成区外，确认后再移开冲突文件并同步。重命名或移除资源时单独核对旧文件归属，工具不会代删。
4. 增加工作流时提供 workflow.md、routing.yaml、state-template.md。运行文件保存在 workspace/workflow-runs/，每阶段读取当前状态并用状态脚本推进。新增技能使用独立目录与 SKILL.md，可声明 manifest.yaml。手写的外部技能条目会保留。
5. 环境变量使用脱敏样例，MCP 配置只写环境变量引用。需要 Codex 会话结束时显示 Git 状态，可在 hooks.jsonc 的顶层添加以下配置后同步。

```json
"codexcli": {
  "hooks": {
    "stop": [{"type": "command", "command": "python3 .ai/hooks/post_conversation.py"}]
  }
}
```

Windows 需提供可执行的 Python 3 命令和 Git Bash。若没有 python3 命令，将 hooks.jsonc 中的命令改为 py -3 后同步。
