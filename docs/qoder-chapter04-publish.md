# 第 04 章阶段 B：同步已审核教材

状态：2026-11-17 用户指示“开始下一步”后，由 Codex 完成十文件同步、正式路径示例验证与内容导出；未向 Qoder/Qwen 发送本任务，不将此步骤归为其开发成果。AI 面试接入与验收见 [04 接入记录](./content-reviews/04-integration-verification.md)。

以下保留原阶段 B 任务范围。

先读 [复核通过记录](./content-reviews/04-codex-review-round3.md)。本次只做文件同步和内容导出，不继续写作，不开 06，不改 UI、前置、点数或题库。

1. 从 `docs/content-drafts/model-api-structured-output/` 逐文件复制到 `content/model-api-structured-output/`：README、六节 Markdown，以及 examples 中三个 `.py` 文件，共十个文件。不要复制 `__pycache__`。
2. 复制前核对 `.superpowers/sdd/2026-11-17-chapter04-review/approved-sha256.json`；复制后验证源/目标逐字节一致。以本轮 Codex 编辑校正后的草稿为准，不恢复旧副本。若正式目标已有不同内容，先报告差异，不直接覆盖未知修改。
3. 在项目根目录运行：

```sh
python3 content/model-api-structured-output/examples/api_samples.py
python3 -m unittest discover -s content/model-api-structured-output/examples -p 'test_*.py' -v
pnpm content
```

4. 更新 `docs/content-reviews/04-qoder-handoff.md` 的阶段 B 交付状态：十文件一致性、实际命令与结果、导出章节/小节数量及任何失败。预期已发布正文由 19 增至 25 节，必须以导出结果核实。
5. 停在待 Codex 接入验收。04 AI 面试、集成测试中旧的 19 节/04 未发布断言、02→04 与 03+04→05 流程由 Codex 接着处理，不通过修改评分规则或测试期望来伪装功能完成。

不读密钥/数据库、不调用计费 API、不重启预览、不提交或推送。将来有 Git 远程任务时，本项目默认 Gitee。只保存真实开发记录，不把 Codex 的审核或网页验收称作 Qoder 开发截图。
