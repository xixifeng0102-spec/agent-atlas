#!/usr/bin/env python3
"""Gitee 快捷命令；本地操作交给 Git，远程操作选择当前项目的 Gitee。"""
import os
import re
import subprocess
import sys
from urllib.parse import urlsplit

HELP = """用法：gitee <命令> [参数]

  gitee status / add / commit / log / diff    与 git 相同
  gitee push [-u] [分支]                     推送到 Gitee，默认 HEAD
  gitee pull [--rebase|--ff-only] [分支]      从 Gitee 拉取，默认当前分支名
  gitee fetch [--prune|--tags]                获取 Gitee 更新
  gitee clone <Gitee URL> [目录]             克隆 Gitee 仓库

远程选择：项目 git config gitee.remote → 名为 gitee 的远程 → origin。
所选远程必须指向 gitee.com；不会自动创建仓库或切换 git 的默认远程。
push/pull/fetch 后不用再写远程名。高级 Git 参数请使用原生 git。
"""

LOCAL = set("status add commit log diff show branch switch checkout restore reset tag stash reflog rev-parse config remote init help".split())
COMMON_FLAGS = {"-v", "--verbose", "-q", "--quiet", "--progress", "--no-progress", "--dry-run"}
FLAGS = {
    "push": COMMON_FLAGS | {"-u", "--set-upstream", "-n", "--tags", "--all", "--delete", "-d", "--force", "-f", "--force-with-lease", "--atomic", "--follow-tags"},
    "pull": COMMON_FLAGS | {"--rebase", "--no-rebase", "--ff-only", "--ff", "--no-ff", "--autostash", "--no-autostash", "--prune", "--tags"},
    "fetch": COMMON_FLAGS | {"--prune", "-p", "--tags", "-t", "--no-tags", "--unshallow"},
}


def read_git(*args):
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def is_gitee(url):
    if re.fullmatch(r"(?:[^/@:\s]+@)?gitee\.com:[^\s]+", url):
        return True
    parsed = urlsplit(url)
    return parsed.scheme in {"https", "ssh"} and parsed.hostname == "gitee.com" and bool(parsed.path.strip("/"))


def selected_remote(verb):
    remotes = (read_git("remote") or "").splitlines()
    remote = read_git("config", "--local", "--get", "gitee.remote")
    remote = remote or ("gitee" if "gitee" in remotes else "origin")
    if remote not in remotes:
        raise ValueError("请先为当前项目配置 Gitee 远程：git remote add gitee <Gitee 仓库地址>")
    args = ["remote", "get-url", "--all"]
    if verb == "push":
        args.append("--push")
    urls = (read_git(*args, remote) or "").splitlines()
    if not urls or not all(is_gitee(url) for url in urls):
        raise ValueError(f"远程 {remote!r} 的目标并非全部为 Gitee；请检查 git remote -v。")
    return remote


def command(args):
    verb, *rest = args
    if verb in LOCAL or verb == "--version":
        return ["git", verb, *rest]
    if verb == "clone":
        if not 1 <= len(rest) <= 2 or not is_gitee(rest[0]) or any(arg.startswith("-") for arg in rest):
            raise ValueError("用法：gitee clone <https://gitee.com/... 或 git@gitee.com:...> [目录]")
        return ["git", "clone", *rest]
    if verb not in FLAGS:
        raise ValueError("此快捷命令不支持该用法；运行 gitee --help，或使用原生 git。")
    options, refs = [], []
    for arg in rest:
        if arg.startswith("-"):
            allowed_value = ((verb == "push" and arg.startswith("--force-with-lease="))
                             or (verb == "pull" and arg.startswith("--rebase="))
                             or (verb in {"pull", "fetch"} and arg.startswith("--depth=")))
            if arg not in FLAGS[verb] and not allowed_value:
                raise ValueError(f"不支持参数 {arg!r}；高级参数请使用 git 并明确指定远程。")
            options.append(arg)
        else:
            refs.append(arg)
    remote = selected_remote(verb)
    if not refs and verb == "push" and not set(options) & {"--all", "--tags", "--delete", "-d"}:
        refs = ["HEAD"]
    if not refs and verb == "pull":
        branch = read_git("symbolic-ref", "--quiet", "--short", "HEAD")
        if not branch:
            raise ValueError("当前没有分支；请明确指定要拉取的分支。")
        refs = [branch]
    return ["git", verb, *options, remote, *refs]


def main():
    args = sys.argv[1:]
    if not args or args == ["--help"] or args == ["-h"]:
        print(HELP)
        return
    try:
        argv = command(args)
        os.execvp("git", argv)
    except (ValueError, OSError) as exc:
        print(f"gitee：{exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
