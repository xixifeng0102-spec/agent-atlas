"""离线测试：真实临时 Git 配置，只有最终网络命令不执行。"""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "tools/gitee_cli.py"


class GiteeCommandTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT.exists(), "缺少 gitee 命令实现")
        spec = importlib.util.spec_from_file_location("gitee_cli", SCRIPT)
        self.cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.cli)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.tmp.name)
        self.git("init", "-q", "-b", "feature/demo")

    def git(self, *args):
        return subprocess.run(["git", *args], check=True, text=True, capture_output=True).stdout.strip()

    def remote(self, name, url):
        self.git("remote", "add", name, url)

    def test_local_commands_preserve_arguments(self):
        self.assertEqual(self.cli.command(["commit", "-m", "hello $world `literal`"]),
                         ["git", "commit", "-m", "hello $world `literal`"])

    def test_gitee_remote_wins_over_github_origin(self):
        self.remote("origin", "https://github.com/example/repo.git")
        self.remote("gitee", "git@gitee.com:example/repo.git")
        self.assertEqual(self.cli.command(["push", "-u"]), ["git", "push", "-u", "gitee", "HEAD"])
        self.assertEqual(self.cli.command(["pull", "--rebase"]),
                         ["git", "pull", "--rebase", "gitee", "feature/demo"])

    def test_existing_gitee_origin_is_supported(self):
        self.remote("origin", "https://gitee.com/example/repo.git")
        self.assertEqual(self.cli.command(["fetch", "--prune"]), ["git", "fetch", "--prune", "origin"])
        self.assertEqual(self.cli.command(["push", "main"]), ["git", "push", "origin", "main"])
        self.assertEqual(self.cli.command(["push", "--tags"]), ["git", "push", "--tags", "origin"])

    def test_never_falls_back_to_github(self):
        self.remote("origin", "https://github.com/example/repo.git")
        with self.assertRaises(ValueError):
            self.cli.command(["push"])

    def test_push_urls_are_checked_not_only_fetch_url(self):
        self.remote("gitee", "https://gitee.com/example/repo.git")
        self.git("remote", "set-url", "--add", "--push", "gitee", "https://gitee.com/example/repo.git")
        self.git("remote", "set-url", "--add", "--push", "gitee", "https://github.com/example/repo.git")
        with self.assertRaises(ValueError):
            self.cli.command(["push"])

    def test_redirecting_options_are_rejected(self):
        self.remote("gitee", "https://gitee.com/example/repo.git")
        for args in (["push", "--repo=https://github.com/x/y"], ["fetch", "--all"],
                     ["fetch", "--multiple"], ["pull", "--all"]):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.cli.command(args)

    def test_custom_remote_is_project_local(self):
        self.remote("mirror", "https://gitee.com/example/repo.git")
        self.git("config", "gitee.remote", "mirror")
        self.assertEqual(self.cli.command(["fetch"]), ["git", "fetch", "mirror"])

    def test_clone_rejects_non_gitee_host(self):
        for url in ("https://github.com/x/y.git", "https://gitee.com.example.org/x/y.git"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.cli.command(["clone", url])
        self.assertEqual(self.cli.command(["clone", "https://gitee.com/x/y.git", "folder with spaces"]),
                         ["git", "clone", "https://gitee.com/x/y.git", "folder with spaces"])


if __name__ == "__main__":
    unittest.main()
