# AgentAtlas 项目约定

## Git 托管平台

- 用户于 2026-11-17 指定：本项目默认使用 **Gitee** 进行远程仓库操作，包括拉取、推送及 PR 协作。只有用户明确要求使用 GitHub 时才使用 GitHub。
- 默认远程 `origin`：`https://gitee.com/PlonGuo/agent-atlas.git`，已通过 Gitee 连接核实仓库及推送权限。原 GitHub 地址为 `https://github.com/PlonGuo/agent-atlas.git`，仅作历史记录。
- 推送前检查远程地址，确保目标是已确认的 Gitee 仓库；不能因为 origin 仍指向 GitHub 就向其推送，也不要猜测 Gitee 的账号或仓库地址。
- 平台偏好不代表每轮自动提交或推送。用户要求提交、推送或发布时执行相应操作，保留工作区其他改动，不提交密钥、本地环境文件或生成产物。
- 已安装全局快捷命令 `/Users/plonguo/.local/bin/gitee`，源码为 `tools/gitee_cli.py`。本项目 `gitee.remote=origin`；日常 Gitee 远程操作可用 `gitee push/pull/fetch`，不再追加远程名称。高级参数使用原生 Git 并明确 Gitee 目标，详见 `docs/gitee-command.md`。

## Qoder 交接

- 每次复核或推进后，如果下一步需要 Qoder 接手，在同一条回复中附上可直接复制发送的完整 prompt。带上相关文件路径、任务范围、验收项和发布边界。
