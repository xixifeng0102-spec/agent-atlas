# 第 03 章阶段 B：正式同步

阶段 A 已由 Codex 复核通过，见 `docs/content-reviews/03-codex-review.md` 最终结论。Qoder 负责写作和两轮修订；Codex 在 Qoder 停笔后做了报告中列明的四处末次编辑校正。请以**当前磁盘版本**为准，不恢复旧文本。

请直接完成以下已获授权的工作：

1. 将 `docs/content-drafts/prompt-design/` 中 README、五节 Markdown 和 `examples/` 三个 Python 文件，共九个文件，逐字同步到 `content/prompt-design/`。草稿保留作复核记录。不复制 `__pycache__`、`.pyc` 或其他临时产物。
2. 在正式路径运行两份示例和 29 项 unittest，再运行 `pnpm content`，确认 03 五节正文和三个示例进入网页目录。不要改导出器、产品源码或测试；Codex 正并行完成考核配置和浏览器验收。
3. 在 `docs/content-reviews/03-qoder-handoff.md` 追加阶段 B 实际同步文件与命令结果，明确教材作者/修订与 Codex 末次编辑校正的分工。网页若仅导出而未实际浏览，应如实说明，不宣称浏览器验收通过。
4. 停在阶段 B 完成，不开始 04 或 06，不调用真实模型，不改 `.env.local`、STATUS、题库和源码，不提交或推送。不要重启预览服务。

用于执行的命令：

```sh
python3 content/prompt-design/examples/prompt_testing.py
python3 content/prompt-design/examples/injection_demo.py
python3 -m unittest discover -s content/prompt-design/examples -p 'test_*.py' -v
pnpm content
```

Codex 随后独立核对九文件一致性、来源链接、阅读与 AI 面试、奖励与后续前置条件。教材离线模拟不等于真实模型评测；网页面试的真实 DeepSeek 联调另行记录。
