# 公共配置维护

在项目根目录使用 Python 3.10+。先审阅公共源，仅在可信项目启用 Hooks。运行 `python3 .ai/agent.py doctor` 检查本机环境。工作流和业务验收见[开发指南](development.md)。

1. 修改 `.ai/rules/`、`.ai/skills/`、`.ai/subagents/`、`.ai/hooks.jsonc` 或 `.ai/mcp.jsonc`。客户端差异使用 Rulesync 对应端的字段。工作流、脚本、指南和项目记忆由所有客户端直接读取。
2. 用 `python3 .ai/agent.py preview` 查看差异。用 `python3 .ai/agent.py sync` 同步，首次运行可下载经校验的 Rulesync。用 `python3 .ai/agent.py check` 检查配置、索引、工作流、Manifest 和交接文档。已有缓存时可加 `--offline`。
3. 提交公共源、rulesync.jsonc、项目入口、项目文档和模板安装记录。新克隆先运行 sync，再重载客户端。保留本机设置。遇到冲突先核对来源，将有用修改移到公共源或入口生成区外，确认后再移开冲突文件并同步。重命名或移除后，普通同步保留旧资源并提示 `[STALE]`，`check` 会失败。先用 `preview --prune` 核对清单，再执行 `sync --prune` 清理指纹吻合的旧技能、角色、Hook、MCP 服务和停用端的生成区。无归属记录的私人资源保留，本机修改冲突需手动核对。
4. 增加工作流时提供 workflow.md、routing.yaml、state-template.md。运行文件保存在 workspace/workflow-runs/，每阶段读取当前状态并用状态脚本推进。新增技能使用独立目录与 SKILL.md，可声明 manifest.yaml。手写的外部技能条目会保留。
5. 环境变量使用脱敏样例，MCP 配置只写环境变量引用。需要 Codex 会话结束时显示 Git 状态，可在 hooks.jsonc 的顶层添加以下配置后同步。

```json
"codexcli": {
  "hooks": {
    "stop": [{"type": "command", "command": "python3 .ai/hooks/post_conversation.py"}]
  }
}
```

Windows PowerShell 可将 python3 替换为 py -3 或 python。共享源保留上述标准命令，sync 为两个内置 Hook 生成本机解释器和脚本路径。移动目录或更换解释器后重新同步。

## 从已跟踪的客户端设置迁移

内置 Hook 及其锁文件包含本机路径。Git 已跟踪这些文件时，初始化和同步会报告路径并停止。先备份私人设置，将要共享的 Hook 移入 `.ai/hooks.jsonc`，保留需要团队共享的其他配置副本。确认团队同意停止跟踪后，针对报错路径添加忽略规则并执行例如 `git rm --cached -- .claude/settings.json`。该命令保留本地文件，提交前检查暂存差异。已有旧电脑路径时先核对并移走失效的 Hook，再预览、同步并重载客户端。工具不会修改 Git 索引。

## 中断恢复

写入时工具会独占本机锁，临时保存恢复记录。异常退出后运行 `python3 .ai/agent.py recover`，检查清单后加 `--apply` 恢复原文件。若首次安装中断，改在模板中运行 `python3 scripts/install.py recover --target ../my-project`，同样先预览再加 `--apply`。中断后另行修改的文件会阻止恢复，先备份并人工核对。恢复后重新执行原命令。不要提交或共享 `.agent-template-kits/local/`，其中可能暂存私人配置。

## Rulesync 版本维护

在项目根目录按需执行其中一条命令。检查和预览不会切换版本。

```bash
python3 .ai/agent.py rulesync check
python3 .ai/agent.py rulesync upgrade --apply
python3 .ai/agent.py rulesync rollback --apply --offline
```

升级自动查找官方稳定版，核对五个平台的 SHA-256，缓存当前与目标程序，在临时目录验证配置。回退使用项目最近一次版本变更前的记录。缺少缓存时去掉 --offline 可下载已锁定的旧版。没有历史记录时无法回退。升级或回退后运行 check 并重载客户端。

将 .ai/rulesync.lock.json 和 .agent-template-kits/install-state.json 一起提交。项目独立切换版本后，模板更新会保留该选择。需要重新采用模板版本时，从模板仓库执行 `python3 scripts/install.py update --target ../my-project --follow-template --apply --yes`。回退仅切换工具版本并重新生成当前配置，项目代码和记忆保持原样。
