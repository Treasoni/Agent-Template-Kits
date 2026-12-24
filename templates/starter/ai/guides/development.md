# 开发、验收与发布

只读咨询无需登记。小修复和文档调整在任务表中登记，做相关检查并记录交接即可。新功能、复杂修改及跨模块重构使用 development。只有用户明确要求准备或执行版本发布才选择 release。共享配置变更可选择 shared-assets。以 [路由表](workflow-routing.md) 的触发词、排除条件和原始需求共同判断。

## 接手任务

先读 [任务](../../docs/ai/tasks.md) 和 [进度](../../docs/ai/progress.md)。进入命中的工作流目录阅读 workflow.md。任务编号可用中文、字母、数字、下划线或短横线。以下以 T-01 为例，Windows 将 python3 替换为 py -3 或 python。

```bash
python3 .ai/agent.py workflow open development T-01
python3 .ai/agent.py workflow start development T-01 P0
python3 .ai/agent.py workflow complete development T-01 P0
python3 .ai/agent.py workflow show development T-01
```

open 仅在缺失时创建，已有状态会显示当前阶段。每个阶段先 start，再 complete。暂停时保留当前阶段，遇到阻塞使用 `workflow block development T-01 P1 "等待接口确认"`，解决后 start 同一阶段。用 skip 替换 block 可以说明原因跳过非最终阶段。运行文件在 workspace/workflow-runs/，只在本机保留。切换本机客户端时用 open 恢复。跨机器交接时同步七份文档和必要的运行文件，避免传递本机设置。

## 业务验证

仅在可信项目中审阅并编辑 `.ai/verification.json`。checks 是按顺序执行的检查列表。每项包含唯一名称和参数数组，从项目根目录运行。python 和 python3 使用当前解释器。请按技术栈选取示例，按需安装业务依赖。

```json
{
  "checks": [
    {"name": "unit", "command": ["python", "-m", "unittest", "discover"]},
    {"name": "node", "command": {"default": ["npm", "test"], "windows": ["npm.cmd", "test"]}},
    {"name": "go", "command": ["go", "test", "./..."]}
  ]
}
```

支持 windows、linux、darwin 和 default。请勿在参数中放入密钥。不解析管道、重定向或通配符。check 只检查配置。verify 先检查配置，再执行命令，遇到失败停止。空列表不能通过业务验收。

```bash
python3 .ai/agent.py verify
python3 .ai/agent.py verify --run development T-01
```

开发 P3、发布 P2 在完成或跳过前必须用带 `--run` 的命令取得有效验证记录。后续阶段开始、恢复与完成时都会重新核对。验证配置或源码改变、其他验证失败后，需重新运行该任务的验证。验收不会替代发布授权。

验证记录绑定工作目录内容。在 Git 项目中，记录覆盖已跟踪及未被忽略的工作文件。无 Git 项目会跳过常见依赖、缓存与构建目录。项目记忆、工作流记录和本机客户端目录不参与指纹计算，交接时可以更新。将构建产物放入被忽略的目录，验证期间若源码发生变化，请复核后重试。

shared-assets 在最终阶段完成时执行配置检查。临时豁免需在状态文件头部写明 quality_gate 为 waived，填写 quality_gate_owner 和 quality_gate_due（YYYY-MM-DD），在正文注明原因与补验计划。最终阶段不可跳过。

完成或暂停时，在进度中关联任务编号，记录当前阶段、验收条件、实际命令和结果、未验证范围、阻塞与下一步。重要决策、问题和变更按需更新。发布流程本身不会自动提交、推送或部署。
