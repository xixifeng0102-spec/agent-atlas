# 全局 gitee 快捷命令

`gitee` 是原生 Git 的快捷入口，用来明确选择当前项目的 Gitee 远程。它和 `git` 共用工作区、暂存区与提交历史，不复制仓库，也不替代 Git 安装。

2026-11-17 已安装到 `/Users/plonguo/.local/bin/gitee`。该目录已在 PATH 中，无需修改 shell 配置。需要本机 Python 3 与 Git；当前机器均已具备。源码在 [tools/gitee_cli.py](../tools/gitee_cli.py)，安装文件为独立副本，移动项目不影响已安装命令。

## 常用命令

```sh
gitee status
gitee add 文件路径
gitee commit -m "修改说明"
gitee push
gitee push -u
gitee pull --rebase
gitee fetch --prune
gitee clone https://gitee.com/用户名/仓库.git
```

`push/pull/fetch` 不用再写远程名称。`gitee push` 推送 HEAD 到所选 Gitee 远程；`-u` 同时设置上游。`gitee pull` 默认拉取远程的同名分支，若名称不同，用 `gitee pull --rebase main` 显式指定。`fetch` 使用该远程的 refspec 配置。

`gitee` 不会提交未提交的改动，不会自动同步其他平台，也不会绕过 Git 的认证要求。账户凭据和 SSH 授权继续由 Git 管理。

## 每个项目如何选择远程

选择顺序为：项目本地 `gitee.remote` 配置 → 名为 `gitee` 的远程 → `origin`。选中的地址必须全部属于 `gitee.com`；push 检查实际 push URL，包括多条地址和 Git URL 改写后的结果。没有可用远程就报错，不猜测账号、创建仓库或回退到 GitHub。

新项目可以这样配置（先把占位地址换成自己的仓库）：

```sh
git remote add gitee https://gitee.com/用户名/仓库.git
git config --local gitee.remote gitee
```

AgentAtlas 已配置 `gitee.remote=origin`，origin 为 `https://gitee.com/PlonGuo/agent-atlas.git`。

这不会改变原生 `git` 的含义：`git push origin` 仍使用 origin 地址，`git` 不固定代表 GitHub。

## 范围与维护

这是日常快捷命令，不是完整 Git 参数解析器。支持常用 push/pull/fetch 参数以及本地 status/add/commit/log/diff 等操作；`gitee --help` 查看用法。跨远程 `fetch --all/--multiple`、覆盖目标的 `push --repo`、子模块递归等高级参数不提供快捷转发，请使用原生 Git 并明确目标。现有 Git 配置、hooks 和自定义别名仍属于原生 Git 的行为，本脚本不是其安全隔离层。

源码升级后可用 Python 的 `shutil.copy2` 更新全局副本并恢复可执行权限；安装前应确认目标仍是本脚本，不覆盖其他同名工具。卸载只需删除 `/Users/plonguo/.local/bin/gitee`，不影响原生 Git 或仓库。

验证：8 项快捷命令测试通过；Python 测试合计 13 项、`pnpm test` 55 项通过。实际全局 `gitee --version`、`gitee status --short` 已运行。没有执行网络推送/拉取/克隆，没有验证远程认证，没有提交项目代码。既有 SQLite 实验性、Vite 将来的原生配置加载警告仍在。

```sh
python3 -m unittest discover -s tests -p 'test_gitee_cli.py' -v
```
